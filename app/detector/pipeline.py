from collections.abc import Callable
import contextlib
import sys
import threading
import time
import cv2
import numpy as np
from app.detector.person_detector import BaseDetector, DummyDetector


class VisionPipeline:
    def __init__(
        self,
        detector: BaseDetector | None = None,
        camera_index: int = 0,
        capture_func: Callable[[], np.ndarray | None] | None = None,
        fps_target: int = 30,
        anonymize_faces: bool = False,
        camera_width: int | None = None,
        camera_height: int | None = None,
        jpeg_quality: int = 80,
    ):
        self.detector = detector or DummyDetector()
        self.camera_index = camera_index
        self.custom_capture_func = capture_func
        self.fps_target = fps_target
        self.anonymize_faces = anonymize_faces
        self.camera_width = camera_width
        self.camera_height = camera_height
        self.jpeg_quality = jpeg_quality

        self._lock = threading.Lock()
        # FIX: inference used to poll with time.sleep(1/fps) AFTER every inference, adding
        # ~33 ms of dead time per frame and often processing the same frame twice.
        # Now the inference thread sleeps on this Condition and wakes the instant a NEW frame arrives.
        self._frame_cond = threading.Condition()
        self._raw_frame_id: int = 0
        self._processed_frame_id: int = 0
        self._last_splat_time: float | None = None
        self._zones_cache: list = []
        self._zones_cache_time: float = 0.0
        self.measured_fps: float = 0.0
        self.last_inference_ms: float = 0.0
        self._raw_frame: np.ndarray | None = None
        self._processed_frame: np.ndarray | None = None
        self._occupant_count: int = 0
        self._boxes: list = []
        self._active_zones: list[str] = []

        # Multi-Channel Heatmap Accumulator Buffers & Config
        self._acc_instant: np.ndarray | None = None
        self._acc_5m: np.ndarray | None = None
        self._acc_session: np.ndarray | None = None
        self.max_saturation_sec: float = 300.0

        # Temporal Decay Factors (per frame tick at ~30 FPS)
        self.alpha_instant: float = 0.95
        self.alpha_5m: float = 0.998
        self.alpha_session: float = 0.9999

        self.is_running: bool = False
        self._capture_thread: threading.Thread | None = None
        self._inference_thread: threading.Thread | None = None
        self._camera_cap: cv2.VideoCapture | None = None
        self._video_cap: cv2.VideoCapture | None = None
        self._source_lock = threading.Lock()
        self._source_event = threading.Event()

        # Imported MP4 video playback state
        self._video_path: str | None = None
        self._video_filename: str | None = None
        self._video_paused: bool = False
        self._video_fps: float = 30.0
        self._video_total_frames: int = 0
        self._video_current_frame: int = 0

        # Pre-Allocated Static Zero-Copy Frame Buffers
        self._raw_buf: np.ndarray | None = None
        self._processed_buf: np.ndarray | None = None
        self._infer_buf: np.ndarray | None = None
        self._anonymize_buf: np.ndarray | None = None
        self._out_buf: np.ndarray | None = None

    def _create_camera_capture(self) -> cv2.VideoCapture | None:
        """Create and configure a low-latency webcam VideoCapture without holding locks."""
        backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
        with contextlib.suppress(Exception):
            cap = cv2.VideoCapture(self.camera_index, backend)
            # FIX: camera.width/height/fps from settings.yaml were never applied, so the webcam
            # could run at its default (often 1280x720 or higher) and MJPEG-compress on the camera.
            # BUFFERSIZE=1 stops OpenCV from handing us old queued frames (this is the main
            # cause of "the video is delayed / motion looks slow").
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
            if self.camera_width:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.camera_width)
            if self.camera_height:
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.camera_height)
            cap.set(cv2.CAP_PROP_FPS, self.fps_target)
            return cap
        return None

    def _open_camera(self) -> None:
        """Open the webcam with low-latency settings."""
        self._camera_cap = self._create_camera_capture()

    def start(self) -> None:
        if self.is_running:
            return

        self.is_running = True
        self._source_event.clear()
        if self.custom_capture_func is None:
            self._open_camera()

        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._inference_thread = threading.Thread(target=self._inference_loop, daemon=True)

        self._capture_thread.start()
        self._inference_thread.start()

    def stop(self) -> None:
        self.is_running = False
        self._source_event.set()
        with self._frame_cond:
            self._frame_cond.notify_all()
        with self._source_lock:
            if self._video_cap is not None:
                with contextlib.suppress(Exception):
                    self._video_cap.release()
                self._video_cap = None
            if self._camera_cap is not None:
                with contextlib.suppress(Exception):
                    self._camera_cap.release()
                self._camera_cap = None

    def _downscale_if_large(self, frame: np.ndarray, max_width: int = 960) -> np.ndarray:
        """Cap imported video frame width to reduce CPU, RAM, and MJPEG bandwidth on laptops."""
        h, w = frame.shape[:2]
        if w <= max_width:
            return frame
        scale = max_width / float(w)
        new_h = max(2, int(round(h * scale)))
        return cv2.resize(frame, (max_width, new_h), interpolation=cv2.INTER_AREA)

    def _publish_raw_frame(self, frame: np.ndarray) -> None:
        """Copy frame into static raw buffer and wake inference/MJPEG consumers."""
        with self._lock:
            self._raw_buf = self._ensure_buffer(self._raw_buf, frame.shape)
            np.copyto(self._raw_buf, frame)
            self._raw_frame = self._raw_buf
            self._raw_frame_id += 1
        with self._frame_cond:
            self._frame_cond.notify_all()

    def set_video_source(self, video_path: str, filename: str | None = None) -> dict:
        """Switch capture source from live camera to an imported MP4 video file (keeping camera warm)."""
        from pathlib import Path

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            cap.release()
            raise RuntimeError(f"Failed to open video file: {video_path}")

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if not np.isfinite(fps) or fps <= 0.0 or fps > 240.0:
            fps = 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        ret, first_frame = cap.read()
        old_video_cap = None
        with self._source_lock:
            old_video_cap = self._video_cap
            self._video_cap = cap
            self._video_path = str(video_path)
            self._video_filename = filename or Path(video_path).name
            self._video_paused = False
            self._video_fps = fps
            self._video_total_frames = max(0, total_frames)
            self._video_current_frame = 1 if ret else 0
        self._source_event.set()

        if old_video_cap is not None:
            with contextlib.suppress(Exception):
                old_video_cap.release()

        self.reset_heatmap_accumulator(window="all")
        if ret and first_frame is not None and first_frame.size > 0:
            self._publish_raw_frame(self._downscale_if_large(first_frame))

        return self.get_video_playback_status()

    def clear_video_source(self) -> dict:
        """Stop MP4 playback and switch immediately back to the warm live camera."""
        old_video_cap = None
        cam_cap = None
        with self._source_lock:
            old_video_cap = self._video_cap
            self._video_cap = None
            self._video_path = None
            self._video_filename = None
            self._video_paused = False
            self._video_fps = 30.0
            self._video_total_frames = 0
            self._video_current_frame = 0
            cam_cap = self._camera_cap

        if old_video_cap is not None:
            with contextlib.suppress(Exception):
                old_video_cap.release()

        # Clear stale MP4 frame & detections so they never bleed into live camera mode
        with self._lock:
            self._raw_frame = None
            self._processed_frame = None
            self._boxes = []
            self._occupant_count = 0
            self._active_zones = []
        with self._frame_cond:
            self._frame_cond.notify_all()

        self.reset_heatmap_accumulator(window="all")

        # Flush stale buffered frame from warm camera handle if already open; otherwise
        # wake _capture_loop to open it asynchronously without blocking this request.
        if self.custom_capture_func is None and cam_cap is not None and cam_cap.isOpened():
            with contextlib.suppress(Exception):
                cam_cap.grab()
                ret, frm = cam_cap.read()
                if ret and frm is not None and frm.size > 0:
                    self._publish_raw_frame(frm)
        self._source_event.set()

        return self.get_video_playback_status()

    def _seek_frame_locked(self, target_frame: int) -> None:
        """Seek to target_frame while holding _source_lock and publish the frame."""
        if self._video_cap is None or self._video_path is None:
            return
        max_idx = max(0, self._video_total_frames - 1) if self._video_total_frames > 0 else 0
        clamped = max(0, min(target_frame, max_idx)) if self._video_total_frames > 0 else max(0, target_frame)
        self._video_cap.set(cv2.CAP_PROP_POS_FRAMES, clamped)
        ret, frame = self._video_cap.read()
        self._video_current_frame = clamped
        if ret and frame is not None and frame.size > 0:
            self._publish_raw_frame(self._downscale_if_large(frame))

    def set_video_paused(self, paused: bool) -> dict:
        with self._source_lock:
            if self._video_path is None:
                return self.get_video_playback_status()
            if not paused and self._video_total_frames > 0 and self._video_current_frame >= self._video_total_frames - 1:
                self._seek_frame_locked(0)
            self._video_paused = bool(paused)
        return self.get_video_playback_status()

    def stop_video(self) -> dict:
        with self._source_lock:
            if self._video_path is not None:
                self._video_paused = True
                self._seek_frame_locked(0)
        return self.get_video_playback_status()

    def seek_video(self, position_sec: float) -> dict:
        with self._source_lock:
            if self._video_path is not None:
                fps = self._video_fps if self._video_fps > 0 else 30.0
                target_frame = int(round(max(0.0, float(position_sec)) * fps))
                self._seek_frame_locked(target_frame)
        return self.get_video_playback_status()

    def skip_video(self, delta_sec: float) -> dict:
        with self._source_lock:
            if self._video_path is not None:
                fps = self._video_fps if self._video_fps > 0 else 30.0
                current_sec = self._video_current_frame / fps
                target_frame = int(round(max(0.0, current_sec + float(delta_sec)) * fps))
                self._seek_frame_locked(target_frame)
        return self.get_video_playback_status()

    def get_video_playback_status(self) -> dict:
        with self._source_lock:
            if self._video_path is None:
                return {
                    "mode": "camera",
                    "filename": None,
                    "paused": False,
                    "current_sec": 0.0,
                    "duration_sec": 0.0,
                    "current_frame": 0,
                    "total_frames": 0,
                    "fps": float(self.fps_target),
                }
            fps = self._video_fps if self._video_fps > 0 else 30.0
            duration_sec = (self._video_total_frames / fps) if self._video_total_frames > 0 else 0.0
            current_sec = self._video_current_frame / fps
            return {
                "mode": "video",
                "filename": self._video_filename,
                "paused": self._video_paused,
                "current_sec": round(current_sec, 2),
                "duration_sec": round(duration_sec, 2),
                "current_frame": self._video_current_frame,
                "total_frames": self._video_total_frames,
                "fps": round(fps, 2),
            }

    def _ensure_buffer(self, buf: np.ndarray | None, shape: tuple[int, ...], dtype=np.uint8) -> np.ndarray:
        """Ensure static pre-allocated buffer matches required shape without dynamic GC churn."""
        if buf is None or buf.shape != shape or buf.dtype != dtype:
            return np.zeros(shape, dtype=dtype)
        return buf

    def _capture_loop(self) -> None:
        frame_interval = 1.0 / self.fps_target
        consecutive_drops = 0

        while self.is_running:
            start_time = time.time()
            frame = None

            # Handle imported MP4 playback mode
            with self._source_lock:
                is_video_mode = self._video_path is not None
                is_paused = self._video_paused
                video_fps = self._video_fps
                cam_cap = self._camera_cap

            if is_video_mode:
                if is_paused:
                    self._source_event.wait(timeout=0.05)
                    self._source_event.clear()
                    continue

                ret = False
                raw_frame = None
                with self._source_lock:
                    if self._video_path is not None and self._video_cap is not None and not self._video_paused:
                        ret, raw_frame = self._video_cap.read()
                        if ret and raw_frame is not None and raw_frame.size > 0:
                            pos = int(self._video_cap.get(cv2.CAP_PROP_POS_FRAMES) or 0)
                            self._video_current_frame = pos if pos > 0 else (self._video_current_frame + 1)
                        else:
                            # Reached EOF: pause at last frame
                            self._video_paused = True

                if ret and raw_frame is not None and raw_frame.size > 0:
                    self._publish_raw_frame(self._downscale_if_large(raw_frame))
                    elapsed = time.time() - start_time
                    sleep_sec = max(0.001, (1.0 / max(1.0, video_fps)) - elapsed)
                    self._source_event.wait(timeout=sleep_sec)
                    self._source_event.clear()
                else:
                    self._source_event.wait(timeout=0.05)
                    self._source_event.clear()
                continue

            if self.custom_capture_func is not None:
                frame = self.custom_capture_func()
            elif cam_cap is not None and cam_cap.isOpened():
                try:
                    # Read outside _source_lock so mode switches never block on camera driver I/O
                    ret, raw_frame = cam_cap.read()
                    if ret and raw_frame is not None and raw_frame.size > 0:
                        frame = raw_frame
                        consecutive_drops = 0
                    else:
                        frame = None
                except Exception:
                    frame = None

            # If a video was imported while camera read was in flight, skip publishing stale camera frame
            with self._source_lock:
                if self._video_path is not None:
                    continue

            # Camera Resilience Watchdog: handle disconnects with exponential backoff & auto-reconnect
            if frame is None and self.custom_capture_func is None:
                consecutive_drops += 1
                if consecutive_drops <= 3 and cam_cap is not None and cam_cap.isOpened():
                    self._source_event.wait(timeout=0.05)
                    self._source_event.clear()
                    continue

                synthetic_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                msg = f"Camera Reconnecting (Attempt {consecutive_drops})..."
                cv2.putText(synthetic_frame, msg, (120, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (50, 180, 255), 2)
                cv2.circle(synthetic_frame, (320, 280), 8, (0, 200, 255), -1)

                self._publish_raw_frame(synthetic_frame)

                # Interruptible exponential backoff auto-reconnect attempt
                backoff = min(5.0, 0.5 * (1.4 ** min(8, consecutive_drops)))
                self._source_event.clear()
                if self._source_event.wait(timeout=backoff):
                    self._source_event.clear()
                    continue

                new_cap = self._create_camera_capture()
                with self._source_lock:
                    if not self.is_running:
                        if new_cap is not None:
                            with contextlib.suppress(Exception):
                                new_cap.release()
                        continue
                    if self._camera_cap is not None:
                        with contextlib.suppress(Exception):
                            self._camera_cap.release()
                    self._camera_cap = new_cap
                continue

            elif frame is None:
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(frame, "No Camera Feed", (200, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            self._publish_raw_frame(frame)

            if self.custom_capture_func is not None:
                elapsed = time.time() - start_time
                time.sleep(max(0.001, frame_interval - elapsed))
            else:
                # FIX (video delay): a real webcam read() already blocks until the next frame.
                # Sleeping here made us consume frames exactly as fast as they arrive, so any frames
                # queued in the Windows driver were NEVER drained and the video stayed permanently late.
                # Reading without throttling lets us drain the queue and always hold the newest frame.
                time.sleep(0.002)

    def _apply_anonymization(self, frame: np.ndarray, boxes: list) -> np.ndarray:
        """Apply Gaussian blur over detected person regions for privacy canvas anonymization using static buffer."""
        h, w = frame.shape[:2]
        self._anonymize_buf = self._ensure_buffer(self._anonymize_buf, frame.shape)
        np.copyto(self._anonymize_buf, frame)

        for box in boxes:
            b = box.get("bbox") if isinstance(box, dict) else box
            if b and len(b) >= 4:
                x1, y1, x2, y2 = map(int, b[:4])
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                if x2 > x1 and y2 > y1:
                    roi = self._anonymize_buf[y1:y2, x1:x2]
                    ksize = (max(31, (x2 - x1) // 2 | 1), max(31, (y2 - y1) // 2 | 1))
                    self._anonymize_buf[y1:y2, x1:x2] = cv2.GaussianBlur(roi, ksize, 30)
        return self._anonymize_buf

    def _splat_footprints(self, frame_shape: tuple[int, int], boxes: list) -> None:
        """Splat Gaussian density at person footprint centers (x_c, y_max) into multi-channel accumulators."""
        h, w = frame_shape[:2]
        if self._acc_instant is None or self._acc_instant.shape != (h, w):
            self._acc_instant = np.zeros((h, w), dtype=np.float32)
            self._acc_5m = np.zeros((h, w), dtype=np.float32)
            self._acc_session = np.zeros((h, w), dtype=np.float32)

        # 1. Temporal decay on all channels.
        # FIX: decay used to be applied once per inference tick, so heatmap fade speed changed with
        # the FPS. It is now scaled by real elapsed time (alphas are defined "per 1/30 s").
        now = time.time()
        dt = (now - self._last_splat_time) if self._last_splat_time is not None else (1.0 / 30.0)
        self._last_splat_time = now
        ticks = max(0.0, min(dt * 30.0, 90.0))
        self._acc_instant *= self.alpha_instant ** ticks
        self._acc_5m *= self.alpha_5m ** ticks
        self._acc_session *= self.alpha_session ** ticks

        # 2. Gaussian splatting per detected footprint center
        sigma = 25
        for box in boxes:
            b = box.get("bbox") if isinstance(box, dict) else box
            if b and len(b) >= 4:
                x1, y1, x2, y2 = map(int, b[:4])
                cx = (x1 + x2) // 2
                cy = y2  # Floor footprint center

                x_min, x_max = max(0, cx - 3 * sigma), min(w, cx + 3 * sigma + 1)
                y_min, y_max = max(0, cy - 3 * sigma), min(h, cy + 3 * sigma + 1)

                if x_max > x_min and y_max > y_min:
                    y_grid, x_grid = np.ogrid[y_min:y_max, x_min:x_max]
                    gaussian = np.exp(-((x_grid - cx) ** 2 + (y_grid - cy) ** 2) / (2 * sigma ** 2))

                    self._acc_instant[y_min:y_max, x_min:x_max] += gaussian
                    self._acc_5m[y_min:y_max, x_min:x_max] += gaussian
                    self._acc_session[y_min:y_max, x_min:x_max] += gaussian

    def _get_spatial_zones(self) -> list:
        """Zones from settings, refreshed at most once per second (was: YAML parsed every frame)."""
        now = time.time()
        if now - self._zones_cache_time > 1.0:
            try:
                from app.config.loader import load_settings
                self._zones_cache = load_settings().spatial_zones
            except Exception:
                pass
            self._zones_cache_time = now
        return self._zones_cache

    def _inference_loop(self) -> None:
        last_seen_id = 0
        fps_window_start = time.time()
        fps_frames = 0

        while self.is_running:
            # Sleep until the capture thread publishes a frame we have not processed yet.
            with self._frame_cond:
                self._frame_cond.wait_for(
                    lambda: (not self.is_running) or self._raw_frame_id != last_seen_id,
                    timeout=0.5,
                )
            if not self.is_running:
                break

            frame_to_process = None
            with self._lock:
                if self._raw_frame is not None and self._raw_frame_id != last_seen_id:
                    self._infer_buf = self._ensure_buffer(self._infer_buf, self._raw_frame.shape)
                    np.copyto(self._infer_buf, self._raw_frame)
                    frame_to_process = self._infer_buf
                    last_seen_id = self._raw_frame_id

            if frame_to_process is None:
                continue

            t0 = time.time()
            try:
                boxes, count, annotated = self.detector.detect(
                    frame_to_process, spatial_zones=self._get_spatial_zones()
                )
            except Exception as exc:
                print(f"[WARNING] Detector error: {exc}")
                time.sleep(0.05)
                continue

            if self.anonymize_faces and len(boxes) > 0:
                annotated = self._apply_anonymization(annotated, boxes)

            active_zones = list(set(b["zone"] for b in boxes if isinstance(b, dict) and b.get("zone")))

            with self._lock:
                self._splat_footprints(frame_to_process.shape, boxes)
                self._processed_buf = self._ensure_buffer(self._processed_buf, annotated.shape)
                np.copyto(self._processed_buf, annotated)
                self._processed_frame = self._processed_buf
                self._processed_frame_id += 1
                self._occupant_count = count
                self._boxes = boxes
                self._active_zones = active_zones

            with self._frame_cond:
                self._frame_cond.notify_all()

            self.last_inference_ms = (time.time() - t0) * 1000.0
            fps_frames += 1
            if time.time() - fps_window_start >= 2.0:
                self.measured_fps = fps_frames / (time.time() - fps_window_start)
                fps_frames = 0
                fps_window_start = time.time()

    def _get_accumulator_matrix(self, window: str = "instant") -> np.ndarray | None:
        if window == "5m":
            return self._acc_5m
        elif window == "session":
            return self._acc_session
        return self._acc_instant

    def get_status(self) -> tuple[int, list[str]]:
        """Occupant count + active zones WITHOUT copying the video frame (used by the websocket)."""
        with self._lock:
            return self._occupant_count, list(self._active_zones)

    def get_latest_processed(
        self,
        draw_heatmap: bool = False,
        window: str = "instant",
        alpha: float = 0.3,
    ) -> tuple[np.ndarray | None, int, list[str]]:
        with self._lock:
            frame = None
            if self._processed_frame is not None:
                self._out_buf = self._ensure_buffer(self._out_buf, self._processed_frame.shape)
                np.copyto(self._out_buf, self._processed_frame)
                frame = self._out_buf

            if frame is not None and draw_heatmap:
                acc_map = self._get_accumulator_matrix(window)
                if acc_map is not None:
                    norm = np.clip((acc_map / self.max_saturation_sec) * 255.0, 0, 255).astype(np.uint8)
                    heatmap_overlay = cv2.applyColorMap(norm, cv2.COLORMAP_JET)
                    frame_alpha = max(0.0, min(1.0, 1.0 - alpha))
                    overlay_alpha = max(0.0, min(1.0, alpha))
                    frame = cv2.addWeighted(frame, frame_alpha, heatmap_overlay, overlay_alpha, 0)
            return frame, self._occupant_count, list(self._active_zones)

    def get_zone_heatmap_stats(
        self,
        spatial_zones: list | None = None,
        window: str = "5m",
        density_threshold: float = 0.1,
    ) -> dict[str, float]:
        """Calculate spatial utilization rate (% of zone area with active heat) for each spatial zone."""
        with self._lock:
            acc_map = self._get_accumulator_matrix(window)
            if acc_map is None:
                return {}

            h, w = acc_map.shape[:2]
            stats = {}
            if not spatial_zones:
                active_pixels = np.sum(acc_map > density_threshold)
                stats["overall"] = round(float((active_pixels / (h * w)) * 100.0), 2)
                return stats

            for idx, zone in enumerate(spatial_zones):
                z_name = getattr(zone, "name", None) or (zone.get("name") if isinstance(zone, dict) else f"Zone {idx+1}")
                points = getattr(zone, "points", None) or (zone.get("points") if isinstance(zone, dict) else None)
                bbox = getattr(zone, "bbox", None) or (zone.get("bbox") if isinstance(zone, dict) else None)

                if points and len(points) >= 3:
                    pts = np.array(points, dtype=np.int32)
                    mask = np.zeros((h, w), dtype=np.uint8)
                    cv2.fillPoly(mask, [pts], 255)
                    zone_area = np.sum(mask > 0)
                    if zone_area > 0:
                        active_in_zone = np.sum((acc_map > density_threshold) & (mask > 0))
                        stats[z_name] = round(float((active_in_zone / zone_area) * 100.0), 2)
                    else:
                        stats[z_name] = 0.0
                elif bbox and len(bbox) >= 4:
                    if max(bbox) <= 1.0:
                        x1, y1 = int(bbox[0] * w), int(bbox[1] * h)
                        x2, y2 = int(bbox[2] * w), int(bbox[3] * h)
                    else:
                        x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
                    x1, y1 = max(0, min(w, x1)), max(0, min(h, y1))
                    x2, y2 = max(0, min(w, x2)), max(0, min(h, y2))
                    if x2 > x1 and y2 > y1:
                        zone_acc = acc_map[y1:y2, x1:x2]
                        zone_area = (y2 - y1) * (x2 - x1)
                        active_in_zone = np.sum(zone_acc > density_threshold)
                        stats[z_name] = round(float((active_in_zone / zone_area) * 100.0), 2)
                    else:
                        stats[z_name] = 0.0
                else:
                    stats[z_name] = 0.0

            active_pixels = np.sum(acc_map > density_threshold)
            stats["overall"] = round(float((active_pixels / (h * w)) * 100.0), 2)
            return stats

    def reset_heatmap_accumulator(self, window: str = "all") -> None:
        with self._lock:
            if self._acc_instant is not None:
                if window in ("instant", "all"):
                    self._acc_instant.fill(0)
                if window in ("5m", "all") and self._acc_5m is not None:
                    self._acc_5m.fill(0)
                if window in ("session", "all") and self._acc_session is not None:
                    self._acc_session.fill(0)

    def get_live_display(
        self,
        draw_heatmap: bool = False,
        window: str = "instant",
        alpha: float = 0.3,
    ) -> np.ndarray | None:
        """
        Low-latency display frame: the NEWEST camera frame with the LATEST boxes drawn on top.

        FIX (video delay): the stream used to show the frame AFTER YOLO finished with it, so the
        picture always trailed the camera by the full inference time. Now the video runs at camera
        speed and only the boxes are a few milliseconds behind.
        Falls back to the processed frame when face anonymization is on (a lagging blur could
        reveal a moving person).
        """
        if self.anonymize_faces:
            frame, _, _ = self.get_latest_processed(draw_heatmap=draw_heatmap, window=window, alpha=alpha)
            return frame

        with self._lock:
            if self._raw_frame is None:
                return None
            live = self._raw_frame.copy()
            boxes = list(self._boxes)
            count = self._occupant_count

        from app.detector.person_detector import draw_spatial_zones

        frame = draw_spatial_zones(live, spatial_zones=self._get_spatial_zones())
        for b in boxes:
            x1, y1, x2, y2 = b["bbox"]
            label = f"ID #{b.get('id')}" + (f" [{b['zone']}]" if b.get("zone") else "")
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, label, (x1, max(15, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        cv2.putText(
            frame, f"Occupants: {count}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
            (0, 255, 0) if count > 0 else (0, 0, 255), 2,
        )

        if draw_heatmap:
            with self._lock:
                acc_map = self._get_accumulator_matrix(window)
                norm = None
                if acc_map is not None:
                    norm = np.clip((acc_map / self.max_saturation_sec) * 255.0, 0, 255).astype(np.uint8)
            if norm is not None and norm.shape[:2] == frame.shape[:2]:
                overlay = cv2.applyColorMap(norm, cv2.COLORMAP_JET)
                a_ = max(0.0, min(1.0, alpha))
                frame = cv2.addWeighted(frame, 1.0 - a_, overlay, a_, 0)
        return frame

    def generate_mjpeg_stream(
        self,
        draw_heatmap: bool = False,
        window: str = "instant",
        alpha: float = 0.3,
    ):
        # Encodes only when a NEW camera frame exists, at JPEG quality 80.
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), int(self.jpeg_quality)]
        last_sent_id = -1
        while self.is_running:
            with self._frame_cond:
                self._frame_cond.wait_for(
                    lambda: (not self.is_running) or self._raw_frame_id != last_sent_id,
                    timeout=0.5,
                )
            if not self.is_running:
                break

            frame = self.get_live_display(draw_heatmap=draw_heatmap, window=window, alpha=alpha)
            if frame is None:
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(
                    frame, "Connecting Camera...", (180, 240),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2,
                )
                time.sleep(0.1)
            else:
                last_sent_id = self._raw_frame_id

            ret, jpeg = cv2.imencode(".jpg", frame, encode_params)
            if ret:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n"
                )
