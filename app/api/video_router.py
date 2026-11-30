from pathlib import Path
from typing import Optional
import contextlib
import threading
import time
import cv2
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
import numpy as np

from app.detector.pipeline import VisionPipeline

router = APIRouter(prefix="/api", tags=["video"])

_pipeline_instance: Optional[VisionPipeline] = None
_pipeline_lock = threading.Lock()
_imported_video_path: Optional[Path] = None
UPLOAD_DIR = Path("storage/uploads")


class VideoControlRequest(BaseModel):
    action: str
    position_sec: Optional[float] = None
    delta_sec: Optional[float] = None


def get_vision_pipeline() -> VisionPipeline:
    global _pipeline_instance
    with _pipeline_lock:
        if _pipeline_instance is None:
            from app.config.loader import load_settings
            from app.detector.person_detector import DummyDetector, create_detector

            settings = load_settings()
            detector_cfg = settings.detector
            camera_cfg = settings.camera

            try:
                # FIX: create_detector() (ONNX -> PyTorch -> Dummy cascade) existed but was never used here.
                detector = create_detector(
                    model_name=detector_cfg.model_name,
                    confidence_threshold=detector_cfg.confidence_threshold,
                    device=detector_cfg.device,
                    backend=detector_cfg.backend,
                    imgsz=detector_cfg.imgsz,
                    tracker=detector_cfg.tracker,
                )
                print(f"Loaded detector: {type(detector).__name__} (model {detector_cfg.model_name}, imgsz {detector_cfg.imgsz}, tracker {detector_cfg.tracker})")
            except Exception as e:
                print(f"[WARNING] Failed to load YOLO detector ({e}). Falling back to DummyDetector.")
                print("[HINT] Ensure uvicorn is started using the project virtual environment: .venv\\Scripts\\uvicorn.exe app.main:app --reload")
                detector = DummyDetector()

            _pipeline_instance = VisionPipeline(
                detector=detector,
                camera_index=camera_cfg.index,
                fps_target=camera_cfg.fps,
                anonymize_faces=settings.privacy.anonymize_faces,
                camera_width=camera_cfg.width,
                camera_height=camera_cfg.height,
            )
            _pipeline_instance.start()
        else:
            from app.config.loader import load_settings
            from app.detector.person_detector import YOLOPersonDetector
            try:
                settings = load_settings()
                if isinstance(_pipeline_instance.detector, YOLOPersonDetector):
                    _pipeline_instance.detector.confidence_threshold = settings.detector.confidence_threshold
                    _pipeline_instance.detector.device = settings.detector.device
                _pipeline_instance.anonymize_faces = settings.privacy.anonymize_faces
            except Exception:
                pass

        return _pipeline_instance


def set_vision_pipeline(pipeline: VisionPipeline) -> None:
    global _pipeline_instance
    with _pipeline_lock:
        _pipeline_instance = pipeline


@router.get("/video_feed")
def video_feed(heatmap: bool = False, window: str = "instant", alpha: float = 0.3):
    from app.config.loader import load_settings
    settings = load_settings()
    pipeline = get_vision_pipeline()

    # Headless Automation Mode: privacy interaction
    if settings.privacy.headless_mode:
        if heatmap:
            # Render Headless Dark Grid Heatmap Overlay
            acc_map = pipeline._get_accumulator_matrix(window)
            grid = np.zeros((480, 640, 3), dtype=np.uint8)
            # Add subtle grid lines for spatial reference
            for y in range(0, 480, 40):
                cv2.line(grid, (0, y), (640, y), (30, 35, 40), 1)
            for x in range(0, 640, 40):
                cv2.line(grid, (x, 0), (x, 480), (30, 35, 40), 1)

            cv2.putText(grid, "HEADLESS HEATMAP AUDIT GRID", (150, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 200), 2)

            if acc_map is not None and acc_map.size > 0:
                norm = np.clip((acc_map / pipeline.max_saturation_sec) * 255.0, 0, 255).astype(np.uint8)
                heatmap_overlay = cv2.applyColorMap(norm, cv2.COLORMAP_JET)
                grid = cv2.addWeighted(grid, 0.5, heatmap_overlay, 0.5, 0)

            _, jpeg = cv2.imencode(".jpg", grid)
            return Response(content=jpeg.tobytes(), media_type="image/jpeg")
        else:
            placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(
                placeholder,
                "Headless Mode Active",
                (170, 220),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 200),
                2,
            )
            cv2.putText(
                placeholder,
                "(Video Stream Disabled for Privacy)",
                (120, 260),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (200, 200, 200),
                1,
            )
            _, jpeg = cv2.imencode(".jpg", placeholder)
            return Response(content=jpeg.tobytes(), media_type="image/jpeg")

    return StreamingResponse(
        pipeline.generate_mjpeg_stream(draw_heatmap=heatmap, window=window, alpha=alpha),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.post("/heatmap/reset")
def reset_heatmap(window: str = "all"):
    pipeline = get_vision_pipeline()
    pipeline.reset_heatmap_accumulator(window=window)
    return {"status": "ok", "message": f"Heatmap accumulator buffer ({window}) reset successfully."}


@router.get("/heatmap/stats")
def heatmap_stats(window: str = "5m"):
    from app.config.loader import load_settings
    settings = load_settings()
    pipeline = get_vision_pipeline()
    stats = pipeline.get_zone_heatmap_stats(spatial_zones=settings.spatial_zones, window=window)
    return {"window": window, "spatial_utilization": stats}


@router.get("/heatmap/export")
def export_heatmap(window: str = "5m", include_zones: bool = True):
    from pathlib import Path
    from datetime import datetime
    from app.config.loader import load_settings
    from app.detector.heatmap_exporter import render_heatmap_export_image

    settings = load_settings()
    pipeline = get_vision_pipeline()
    acc_map = pipeline._get_accumulator_matrix(window)
    zones = settings.spatial_zones if include_zones else []
    stats = pipeline.get_zone_heatmap_stats(spatial_zones=zones, window=window)
    bg_frame, _, _ = pipeline.get_latest_processed(draw_heatmap=False)

    now = datetime.now()
    timestamp_str = now.strftime("%Y-%m-%d %H:%M:%S")
    timestamp_file = now.strftime("%Y%m%d_%H%M%S")

    exported_image = render_heatmap_export_image(
        acc_map=acc_map,
        spatial_zones=zones,
        window=window,
        max_saturation_sec=pipeline.max_saturation_sec,
        bg_frame=bg_frame,
        headless_mode=settings.privacy.headless_mode,
        zone_stats=stats,
        timestamp_str=timestamp_str,
    )

    # Save snapshot to storage/heatmaps/
    storage_dir = Path("storage/heatmaps")
    storage_dir.mkdir(parents=True, exist_ok=True)
    filename = f"heatmap_{timestamp_file}_{window}.png"
    filepath = storage_dir / filename
    cv2.imwrite(str(filepath), exported_image)

    ret, png_bytes = cv2.imencode(".png", exported_image)
    if not ret:
        return Response(content=b"", media_type="image/png")

    return Response(
        content=png_bytes.tobytes(),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _cleanup_imported_video_file() -> None:
    global _imported_video_path
    if _imported_video_path is not None:
        with contextlib.suppress(Exception):
            _imported_video_path.unlink(missing_ok=True)
        _imported_video_path = None


@router.post("/video/import")
async def import_video(request: Request):
    """Upload an MP4 file as raw stream and switch VisionPipeline to play it."""
    global _imported_video_path
    raw_name = request.headers.get("X-Filename", "imported.mp4")
    safe_name = Path(raw_name).name or "imported.mp4"
    if not safe_name.lower().endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Only .mp4 video files are supported.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target_path = UPLOAD_DIR / f"imported_{int(time.time() * 1000)}.mp4"

    total_bytes = 0
    with open(target_path, "wb") as out_file:
        async for chunk in request.stream():
            if chunk:
                out_file.write(chunk)
                total_bytes += len(chunk)

    if total_bytes == 0:
        with contextlib.suppress(Exception):
            target_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded video file is empty.")

    pipeline = get_vision_pipeline()
    try:
        status = pipeline.set_video_source(str(target_path), filename=safe_name)
    except Exception as exc:
        with contextlib.suppress(Exception):
            target_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Could not open MP4 video: {exc}")

    # Clean up any previously imported file after switching away from it
    if _imported_video_path is not None and _imported_video_path != target_path:
        with contextlib.suppress(Exception):
            _imported_video_path.unlink(missing_ok=True)
    _imported_video_path = target_path

    return {"status": "ok", **status}


@router.post("/video/control")
def control_video(req: VideoControlRequest):
    """Control imported MP4 playback: play, pause, toggle, stop, seek, skip."""
    pipeline = get_vision_pipeline()
    action = req.action.lower().strip()

    if action == "play":
        status = pipeline.set_video_paused(False)
    elif action == "pause":
        status = pipeline.set_video_paused(True)
    elif action == "toggle":
        current = pipeline.get_video_playback_status()
        status = pipeline.set_video_paused(not current.get("paused", False))
    elif action == "stop":
        status = pipeline.stop_video()
    elif action == "seek":
        if req.position_sec is None:
            raise HTTPException(status_code=400, detail="position_sec is required for seek")
        status = pipeline.seek_video(req.position_sec)
    elif action == "skip":
        delta = req.delta_sec if req.delta_sec is not None else 10.0
        status = pipeline.skip_video(delta)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported action: {req.action}")

    return {"status": "ok", **status}


@router.post("/video/close")
def close_imported_video():
    """Close the imported MP4 video and switch back to the live camera."""
    pipeline = get_vision_pipeline()
    status = pipeline.clear_video_source()
    _cleanup_imported_video_file()
    return {"status": "ok", **status}


@router.get("/video/status")
def get_video_status():
    """Return current video/camera source and playback state."""
    pipeline = get_vision_pipeline()
    return pipeline.get_video_playback_status()

