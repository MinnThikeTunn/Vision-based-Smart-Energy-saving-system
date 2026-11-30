import time
from pathlib import Path
import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.api.video_router import set_vision_pipeline
from app.detector.person_detector import DummyDetector
from app.detector.pipeline import VisionPipeline


def _create_test_mp4(path: Path, num_frames: int = 30, fps: float = 10.0) -> None:
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (320, 240))
    assert writer.isOpened(), "Failed to create synthetic MP4 with cv2.VideoWriter"
    for i in range(num_frames):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        cv2.putText(frame, f"F{i}", (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
        writer.write(frame)
    writer.release()


def test_pipeline_mp4_playback_controls(tmp_path):
    mp4_path = tmp_path / "sample.mp4"
    _create_test_mp4(mp4_path, num_frames=30, fps=10.0)

    def dummy_capture():
        return np.zeros((240, 320, 3), dtype=np.uint8)

    pipeline = VisionPipeline(detector=DummyDetector(), capture_func=dummy_capture)
    pipeline.start()
    try:
        assert pipeline.get_video_playback_status()["mode"] == "camera"

        status = pipeline.set_video_source(str(mp4_path), filename="sample.mp4")
        assert status["mode"] == "video"
        assert status["filename"] == "sample.mp4"
        assert status["total_frames"] == 30
        assert status["duration_sec"] == 3.0
        assert status["paused"] is False

        # Pause & seek
        status = pipeline.set_video_paused(True)
        assert status["paused"] is True

        status = pipeline.seek_video(1.5)
        assert 1.4 <= status["current_sec"] <= 1.6

        # Skip forward & backward
        status = pipeline.skip_video(0.5)
        assert 1.9 <= status["current_sec"] <= 2.1

        status = pipeline.skip_video(-1.0)
        assert 0.9 <= status["current_sec"] <= 1.1

        # Stop resets to 0 and pauses
        status = pipeline.stop_video()
        assert status["paused"] is True
        assert status["current_frame"] == 0

        # Clear returns to camera mode
        status = pipeline.clear_video_source()
        assert status["mode"] == "camera"
    finally:
        pipeline.stop()


def test_video_import_and_control_endpoints(tmp_path):
    mp4_path = tmp_path / "endpoint_test.mp4"
    _create_test_mp4(mp4_path, num_frames=20, fps=10.0)

    def dummy_capture():
        return np.zeros((240, 320, 3), dtype=np.uint8)

    pipeline = VisionPipeline(detector=DummyDetector(), capture_func=dummy_capture)
    pipeline.start()
    set_vision_pipeline(pipeline)

    client = TestClient(app)
    try:
        # 1. Reject non-mp4 extension
        bad_res = client.post(
            "/api/video/import",
            headers={"X-Filename": "clip.avi"},
            content=b"not-an-mp4",
        )
        assert bad_res.status_code == 400

        # 2. Import valid MP4
        mp4_bytes = mp4_path.read_bytes()
        res = client.post(
            "/api/video/import",
            headers={"X-Filename": "endpoint_test.mp4"},
            content=mp4_bytes,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["mode"] == "video"
        assert data["filename"] == "endpoint_test.mp4"

        # 3. Control endpoints (play, pause, seek, skip, stop)
        assert client.post("/api/video/control", json={"action": "play"}).json()["paused"] is False
        assert client.post("/api/video/control", json={"action": "pause"}).json()["paused"] is True

        seek_data = client.post("/api/video/control", json={"action": "seek", "position_sec": 1.0}).json()
        assert 0.9 <= seek_data["current_sec"] <= 1.1

        skip_data = client.post("/api/video/control", json={"action": "skip", "delta_sec": 0.5}).json()
        assert 1.4 <= skip_data["current_sec"] <= 1.6

        stop_data = client.post("/api/video/control", json={"action": "stop"}).json()
        assert stop_data["paused"] is True
        assert stop_data["current_frame"] == 0

        # 4. Status endpoint
        status_data = client.get("/api/video/status").json()
        assert status_data["mode"] == "video"

        # 5. Close endpoint restores camera mode
        close_data = client.post("/api/video/close").json()
        assert close_data["mode"] == "camera"
    finally:
        pipeline.stop()
        set_vision_pipeline(None)
