Implementation Plan: MP4 Video Import & Playback Controls
Goal Description

Allow users to import a local .mp4 video via an Import button beside the Heatmap toggle, replacing the live webcam feed with the selected video. All existing backend computer vision features—YOLOv8 person detection, tracking, spatial zone occupancy checks, device automation, energy analytics, and multi-channel heatmaps—will run directly on the imported video. A dedicated playback bar (Play, Pause/Stop, -10s / +10s skips, and a seek slider) will control playback, and an X button on the top-right of the video viewport will close the video and restore the live camera.

Proposed Changes
1. Vision Pipeline (app/detector/pipeline.py)
[MODIFY] pipeline.py

Extend VisionPipeline to support switching between live camera capture and an MP4 video file with thread-safe playback controls:

State fields in __init__:
_video_path: str | None = None
_video_paused: bool = False
_video_fps: float = 30.0
_video_total_frames: int = 0
_video_current_frame: int = 0
_pending_source_change: bool = False / _source_lock = threading.Lock()
Source switching methods:
set_video_source(video_path: str) -> dict: Releases the current _cap (webcam or previous MP4), opens cv2.VideoCapture(video_path), reads CAP_PROP_FPS (defaulting to 30.0 if invalid) and CAP_PROP_FRAME_COUNT, resets heatmap accumulators so previous session heat doesn't mix with the imported video, sets _video_paused = False, and immediately decodes/publishes frame 0.
clear_video_source() -> None: Releases the MP4 _cap, clears _video_path, resets heatmap accumulators, and re-opens the live webcam via _open_camera().
Playback control methods:
set_video_paused(paused: bool) -> None: Pauses or resumes playback. If unpausing at EOF (_video_current_frame >= _video_total_frames - 1), seeks back to frame 0 first.
stop_video() -> None: Pauses playback and seeks to frame 0 (publishing frame 0 so the UI updates immediately).
seek_video(position_sec: float) -> None: Clamps position_sec to [0, duration_sec], sets CAP_PROP_POS_FRAMES, reads 1 frame immediately, and publishes it to _raw_buf + _frame_cond.notify_all() so scrubbing/skipping updates boxes & zones even while paused.
skip_video(delta_sec: float) -> None: Computes target time from current frame/FPS + delta_sec and delegates to seek_video().
get_video_playback_status() -> dict: Returns { "mode": "video" | "camera", "filename": str | None, "paused": bool, "current_sec": float, "duration_sec": float, "current_frame": int, "total_frames": int, "fps": float }.
_capture_loop updates:
When _video_path is active and _video_paused is True, sleep 0.05s without advancing frames.
When _video_path is active and cap.read() reaches EOF (ret == False), set _video_paused = True at the final frame instead of triggering the camera reconnect watchdog.
Pace MP4 reading using 1.0 / _video_fps so the video plays at 1x real-time speed.
2. Video & WebSocket API (app/api/video_router.py, app/api/ws_router.py)
[MODIFY] video_router.py

Add endpoints for MP4 import, playback control, and returning to live camera (streaming raw request body bytes to storage/uploads/ so no extra python-multipart dependency is needed):

POST /api/video/import: Reads raw .mp4 bytes from Request.stream() (validating .mp4 extension via X-Filename header and non-empty payload), saves to storage/uploads/imported_<timestamp>.mp4, calls pipeline.set_video_source(...), and returns the playback status JSON.
POST /api/video/control: Accepts { "action": "play" | "pause" | "toggle" | "stop" | "seek" | "skip", "position_sec": float, "delta_sec": float } and invokes the corresponding VisionPipeline method, returning updated playback status.
POST /api/video/close: Calls pipeline.clear_video_source(), deletes the temporary uploaded MP4 file, and returns { "status": "ok", "mode": "camera" }.
GET /api/video/status: Returns pipeline.get_video_playback_status().
[MODIFY] ws_router.py
Include "video_playback": pipeline.get_video_playback_status() in build_telemetry_payload() when pipeline is not None so the dashboard slider and Play/Pause icon stay synchronized in real time at 5 Hz without extra HTTP polling.
3. Dashboard UI (app/static/index.html)
[MODIFY] index.html
Toolbar (beside #btn-toggle-heatmap):
Add <button id="btn-import-video" onclick="triggerVideoImport()"> ("Import MP4") and a hidden <input type="file" id="input-import-video" accept="video/mp4,.mp4" onchange="handleVideoFileSelected(event)" />.
Update the header badge (LIVE -> MP4 VIDEO) when an imported video is active.
Top-right 'X' button inside #video-container:
Add <button id="btn-close-imported-video" onclick="closeImportedVideo()"> at top-3 right-3 (hidden by default; visible when in video mode) to close the MP4 and switch back to the live camera.
Shift #btn-overlay-fullscreen to right-14 when #btn-close-imported-video is visible so the two buttons never overlap.
Video Playback Control Bar (directly below #video-container, hidden in camera mode):
Play / Pause toggle button
Stop button (resets to 00:00 and pauses)
Skip -10s and Skip +10s buttons
Seek Slider (<input type="range" id="video-seek-slider">) with oninput/onchange debouncing so dragging doesn't fight incoming WebSocket telemetry updates
Time readout (00:00 / 00:00) and active filename label
Verification Plan
Automated Tests

Run existing and new tests in Vision-based-Smart-Energy-saving-system:

powershell
.\.venv\Scripts\python.exe -m pytest tests/test_video_import.py tests/test_camera_watchdog.py -v

tests/test_video_import.py [NEW] will generate a short synthetic .mp4 via cv2.VideoWriter and verify:

VisionPipeline.set_video_source() switches from camera to video mode and reads frames/FPS/total_frames.
seek_video(), skip_video(), set_video_paused(), and stop_video() update frame position and pause state.
clear_video_source() returns mode == "camera".
/api/video/import, /api/video/control, /api/video/status, and /api/video/close endpoints return HTTP 200 and expected JSON.
Manual Verification
Start the server (.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000) and open http://127.0.0.1:8000/dashboard.
Click Import MP4 beside Heatmap OFF, select an .mp4 video, and confirm:
The video replaces the live camera feed with bounding boxes and spatial zones active.
Play, Pause, Stop, -10s, +10s, and the seek slider control the video.
Toggling Heatmap ON renders the dwell heatmap over the imported video.
Clicking X at the top-right of the video viewport closes the MP4 and restores the live webcam.