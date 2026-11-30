import cv2  # type: ignore[import-untyped,reportMissingImports]
import numpy as np
from app.detector.tracker import CentroidTracker

try:
    from ultralytics import YOLO  # type: ignore[import-untyped,reportMissingImports]
except ImportError:
    YOLO = None


class BaseDetector:
    def detect(self, frame: np.ndarray, spatial_zones: list | None = None) -> tuple[list[dict], int, np.ndarray]:
        """
        Returns:
            boxes: List of dicts [{'bbox': [x1, y1, x2, y2], 'confidence': float, 'id': int, 'zone': str | None}]
            count: Number of persons detected
            annotated_frame: Frame with rendered overlays (spatial zones & tracking IDs)
        """
        raise NotImplementedError


def draw_spatial_zones(frame: np.ndarray, spatial_zones: list | None = None) -> np.ndarray:
    """Draw custom spatial zones on the video frame."""
    annotated = frame.copy()
    h, w = annotated.shape[:2]

    if spatial_zones and len(spatial_zones) > 0:
        colors = [(255, 200, 0), (255, 0, 200), (0, 220, 255), (100, 255, 100)]
        for idx, zone in enumerate(spatial_zones):
            b = zone.bbox if hasattr(zone, "bbox") else zone.get("bbox", [0, 0, 1, 1])
            name = zone.name if hasattr(zone, "name") else zone.get("name", f"Zone {idx+1}")
            x1, y1 = int(b[0] * w), int(b[1] * h)
            x2, y2 = int(b[2] * w), int(b[3] * h)
            color = colors[idx % len(colors)]

            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                annotated,
                name,
                (x1 + 10, max(20, y1 + 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                2,
            )

    return annotated


def match_box_to_zone(
    bbox: list[float],
    w: int,
    h: int,
    spatial_zones: list | None,
    min_overlap_ratio: float = 0.3,
) -> str | None:
    """
    Find which spatial zone contains at least min_overlap_ratio (default 30%) of the person's bounding box area.
    If multiple zones satisfy min_overlap_ratio, returns the zone with the highest overlap ratio.
    """
    if not spatial_zones or not bbox or len(bbox) < 4:
        return None

    px1, py1, px2, py2 = bbox[:4]
    person_area = max(0.0, px2 - px1) * max(0.0, py2 - py1)
    if person_area <= 0:
        return None

    best_zone_name = None
    best_overlap_ratio = 0.0

    for zone in spatial_zones:
        b = zone.bbox if hasattr(zone, "bbox") else zone.get("bbox", [0, 0, 1, 1])
        name = zone.name if hasattr(zone, "name") else zone.get("name", "Zone")
        if len(b) >= 4:
            zx1, zy1 = b[0] * w, b[1] * h
            zx2, zy2 = b[2] * w, b[3] * h

            ix1 = max(px1, zx1)
            iy1 = max(py1, zy1)
            ix2 = min(px2, zx2)
            iy2 = min(py2, zy2)

            inter_area = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
            overlap_ratio = inter_area / person_area

            if overlap_ratio >= min_overlap_ratio and overlap_ratio > best_overlap_ratio:
                best_overlap_ratio = overlap_ratio
                best_zone_name = name

    return best_zone_name


def match_point_to_zone(cx: int, cy: int, w: int, h: int, spatial_zones: list | None) -> str | None:
    """Legacy wrapper maintained for backwards compatibility."""
    return match_box_to_zone([cx - 5, cy - 5, cx + 5, cy + 5], w, h, spatial_zones, min_overlap_ratio=0.01)


class DummyDetector(BaseDetector):
    def __init__(self, fake_count: int = 1):
        self.fake_count = fake_count
        self.tracker = CentroidTracker()

    def detect(self, frame: np.ndarray, spatial_zones: list | None = None) -> tuple[list[dict], int, np.ndarray]:
        annotated = draw_spatial_zones(frame, spatial_zones=spatial_zones)
        h, w = frame.shape[:2]
        raw_rects = []
        if self.fake_count > 0:
            x1, y1, x2, y2 = int(w * 0.2), int(h * 0.2), int(w * 0.6), int(h * 0.8)
            raw_rects.append([float(x1), float(y1), float(x2), float(y2)])

        tracked_objects = self.tracker.update(raw_rects)

        boxes = []
        for obj_id, data in tracked_objects.items():
            x1, y1, x2, y2, cx, cy = map(int, data)
            zone = match_box_to_zone([x1, y1, x2, y2], w, h, spatial_zones, min_overlap_ratio=0.3)
            label = f"ID #{obj_id} [{zone}]" if zone else f"ID #{obj_id}"
            cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.circle(annotated, (cx, cy), 4, (0, 255, 255), -1)
            cv2.putText(
                annotated,
                label,
                (x1, y1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                2,
            )
            boxes.append({"bbox": [x1, y1, x2, y2], "confidence": 0.95, "id": obj_id, "zone": zone})

        count = len(tracked_objects)
        cv2.putText(
            annotated,
            f"Occupants: {count}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (0, 255, 0) if count > 0 else (0, 0, 255),
            2,
        )
        return boxes, count, annotated


def _render_tracked(annotated, tracked_objects, w, h, spatial_zones, confidence=0.90):
    """Draw boxes/labels for tracked people and build the boxes list. Shared by all detectors."""
    boxes = []
    for obj_id, data in tracked_objects.items():
        x1, y1, x2, y2, cx, cy = map(int, data[:6])
        zone = match_box_to_zone([x1, y1, x2, y2], w, h, spatial_zones, min_overlap_ratio=0.3)
        label = f"ID #{obj_id} [{zone}]" if zone else f"ID #{obj_id}"
        cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.circle(annotated, (cx, cy), 4, (0, 255, 255), -1)
        cv2.putText(annotated, label, (x1, max(15, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        boxes.append({"bbox": [x1, y1, x2, y2], "confidence": confidence, "id": obj_id, "zone": zone})
    count = len(boxes)
    cv2.putText(
        annotated,
        f"Occupants: {count}",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (0, 255, 0) if count > 0 else (0, 0, 255),
        2,
    )
    return boxes, count


class YOLOPersonDetector(BaseDetector):
    """
    YOLOv8 person detector.

    Speed/accuracy changes vs the original:
    * classes=[0]      -> NMS only looks at people (faster, no wasted boxes)
    * imgsz=320        -> far fewer pixels for the CPU to chew through (default was 640)
    * half precision   -> only on CUDA
    * warm-up pass     -> first real frame is no longer slow
    * ByteTrack        -> Kalman-filter motion model + uses LOW-confidence boxes to keep
                          tracks alive (partially hidden person at a desk is NOT lost).
                          Falls back to the old CentroidTracker if ByteTrack is unavailable.
    """

    def __init__(
        self,
        model_name: str = "yolov8n.pt",
        confidence_threshold: float = 0.5,
        device: str = "cpu",
        imgsz: int = 320,
        tracker: str = "bytetrack",
    ):
        if YOLO is None:
            raise RuntimeError("ultralytics package is required for YOLOPersonDetector")
        self.model_name = model_name
        self.model = YOLO(model_name, task="detect") if model_name.endswith(".onnx") else YOLO(model_name)
        self.confidence_threshold = confidence_threshold
        self.device = device
        self.imgsz = imgsz
        self.tracker_name = tracker.lower()
        self.tracker = CentroidTracker()  # fallback tracker
        self._use_builtin_tracker = self.tracker_name in ("bytetrack", "botsort")
        self._warm_up()

    @property
    def _half(self) -> bool:
        return str(self.device).startswith(("cuda", "0"))

    def _warm_up(self) -> None:
        try:
            dummy = np.zeros((self.imgsz, self.imgsz, 3), dtype=np.uint8)
            self.model.predict(dummy, verbose=False, device=self.device, imgsz=self.imgsz, classes=[0])
        except Exception:
            pass

    def _infer_with_builtin_tracker(self, frame: np.ndarray):
        """Returns {id: [x1,y1,x2,y2,cx,cy]} using ultralytics ByteTrack/BoT-SORT."""
        kwargs = dict(
            persist=True,
            tracker=f"{self.tracker_name}.yaml",
            verbose=False,
            device=self.device,
            conf=self.confidence_threshold,
            imgsz=self.imgsz,
            classes=[0],
        )
        if self._half:
            kwargs["quantize"] = True
        results = self.model.track(frame, **kwargs)
        tracked = {}
        if results and results[0].boxes is not None and results[0].boxes.id is not None:
            xyxy = results[0].boxes.xyxy.cpu().numpy().astype(float)
            ids = results[0].boxes.id.cpu().numpy().astype(int)
            for (x1, y1, x2, y2), tid in zip(xyxy, ids):
                tracked[int(tid)] = [x1, y1, x2, y2, (x1 + x2) / 2.0, (y1 + y2) / 2.0]
        return tracked

    def _infer_with_centroid_tracker(self, frame: np.ndarray):
        kwargs = dict(
            verbose=False,
            device=self.device,
            conf=self.confidence_threshold,
            imgsz=self.imgsz,
            classes=[0],
        )
        if self._half:
            kwargs["quantize"] = True
        results = self.model.predict(frame, **kwargs)
        raw_rects = []
        if len(results) > 0 and results[0].boxes is not None:
            for box in results[0].boxes:
                if int(box.cls[0].item()) == 0:
                    xyxy = box.xyxy[0].cpu().numpy().astype(float)
                    raw_rects.append([xyxy[0], xyxy[1], xyxy[2], xyxy[3]])
        return self.tracker.update(raw_rects)

    def detect(self, frame: np.ndarray, spatial_zones: list | None = None) -> tuple[list[dict], int, np.ndarray]:
        tracked_objects = None
        if self._use_builtin_tracker:
            try:
                tracked_objects = self._infer_with_builtin_tracker(frame)
            except Exception as exc:  # e.g. missing 'lap' package -> fall back, don't crash
                print(f"[WARNING] {self.tracker_name} unavailable ({exc}); using CentroidTracker fallback.")
                self._use_builtin_tracker = False
        if tracked_objects is None:
            tracked_objects = self._infer_with_centroid_tracker(frame)

        annotated = draw_spatial_zones(frame, spatial_zones=spatial_zones)
        h, w = frame.shape[:2]
        boxes, count = _render_tracked(annotated, tracked_objects, w, h, spatial_zones)
        return boxes, count, annotated


class ONNXPersonDetector(YOLOPersonDetector):
    """
    ONNX Runtime-accelerated Person Detector.
    Inherits inference and tracking logic from YOLOPersonDetector using ONNX weights.
    """
    def __init__(
        self,
        model_name: str = "yolov8n.onnx",
        confidence_threshold: float = 0.5,
        device: str = "cpu",
        imgsz: int = 320,
        tracker: str = "bytetrack",
    ):
        super().__init__(
            model_name=model_name,
            confidence_threshold=confidence_threshold,
            device=device,
            imgsz=imgsz,
            tracker=tracker,
        )


def create_detector(
    model_name: str = "yolov8n.pt",
    confidence_threshold: float = 0.5,
    device: str = "cpu",
    backend: str = "auto",
    imgsz: int = 320,
    tracker: str = "bytetrack",
) -> BaseDetector:
    """
    Inference Backend Cascade Factory.
    Attempts hardware-accelerated execution:
    1. ONNX Runtime (if backend in ('auto', 'onnx') and onnx weights available)
    2. PyTorch YOLO (if backend in ('auto', 'pytorch') and torch/ultralytics available)
    3. DummyDetector fallback
    """
    import os
    from pathlib import Path

    backend_lower = backend.lower()

    if backend_lower == "dummy":
        return DummyDetector()

    # 1. Attempt ONNX Cascade
    if backend_lower in ("auto", "onnx") and YOLO is not None:
        onnx_candidate = model_name if model_name.endswith(".onnx") else str(Path(model_name).with_suffix(".onnx"))
        if Path(onnx_candidate).exists():
            try:
                return ONNXPersonDetector(
                    model_name=onnx_candidate,
                    confidence_threshold=confidence_threshold,
                    device=device,
                    imgsz=imgsz,
                    tracker=tracker,
                )
            except Exception:
                if backend_lower == "onnx":
                    raise

    # 2. Attempt PyTorch YOLO
    if backend_lower in ("auto", "pytorch") and YOLO is not None:
        pt_candidate = model_name if model_name.endswith(".pt") else str(Path(model_name).with_suffix(".pt"))
        if Path(pt_candidate).exists():
            try:
                return YOLOPersonDetector(
                    model_name=pt_candidate,
                    confidence_threshold=confidence_threshold,
                    device=device,
                    imgsz=imgsz,
                    tracker=tracker,
                )
            except Exception:
                if backend_lower == "pytorch":
                    raise

    # 3. Safe fallback to DummyDetector
    return DummyDetector()

