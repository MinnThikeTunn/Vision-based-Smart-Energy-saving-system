# Project Context: Vision-Based Smart Energy Saving System (v2.0)

> Technical reference map for AI agents and developers: architecture, runtime data flow, module responsibilities, state/concurrency, endpoints, and gotchas.

---

## 1. High-Level Architecture & Runtime Flow

FastAPI monolith (`app/main.py`) combining:
1. **Vision Ingestion & Inference (`VisionPipeline`)**: Two background threads (`_capture_loop` -> `_inference_loop`) decouple camera I/O from YOLOv8/ONNX person detection + tracking + spatial heatmap splatting.
2. **Telemetry & Automation Loop (`/ws/status`)**: Every `0.2s` (5 Hz), `build_telemetry_payload()` polls `pipeline.get_status()`, runs `OccupancyStateMachine` -> `DeviceControlMatrix` -> `SimulationController` (or custom `BaseDeviceController`), updates `EnergyCalculator` + `EnergyLogger` + `MetricsRegistry`, and pushes JSON to connected dashboard clients.
3. **Config & Analytics APIs**: YAML-backed `SystemConfiguration` (`app/config/settings.yaml`), CSV-backed 24h/weekly energy analytics (`data/logs/`), heatmap export (`storage/heatmaps/`), and Prometheus `/metrics`.

```text
[Camera / capture_func]
   └─(_capture_loop)──▶ _raw_buf + _frame_cond.notify_all()
                          │
                          ▼ (_inference_loop)
                  detector.detect(frame, spatial_zones)
                     ├─▶ _boxes, _occupant_count, _active_zones
                     └─▶ _splat_footprints() -> _acc_{instant,5m,session}
                          │
[WS /ws/status (0.2s)] ◀──┴── pipeline.get_status() (count, active_zones)
   ├─▶ OccupancyStateMachine.update(count, now) -> RoomState + empty_duration_sec
   ├─▶ DeviceControlMatrix.evaluate(...) -> TURN_ON / TURN_OFF actions
   ├─▶ BaseDeviceController.set_device_state(...) -> async ramp + event_logs
   ├─▶ EnergyCalculator.update(...) -> kWh, $, CO2, schedule & TOU tariff
   ├─▶ EnergyLogger.log_snapshot(...) -> data/logs/energy_YYYY-MM-DD.csv
   └─▶ MetricsRegistry.update_telemetry(...) -> /metrics
```

---

## 2. Module Map

| Area | File | Key Symbols & Role |
| :--- | :--- | :--- |
| **App Entry** | `app/main.py` | `app` (FastAPI), mounts `/static`, routes `/` (`landing.html`), `/dashboard` & `/app` (`index.html`), `/health`, `/metrics`. |
| **Config** | `app/config/schema.py` | Pydantic models: `SystemConfiguration`, `CameraConfig`, `DetectorConfig`, `PrivacyConfig`, `SimulationConfig`, `OccupancyConfig`, `DeviceRuleConfig`, `SpatialZoneConfig`, `AnalyticsConfig`, `OperatingScheduleConfig`, `TOUTariffConfig`. |
| | `app/config/loader.py` | `load_settings()` (cached by `(mtime_ns, size)`), `save_settings()` (writes `app/config/settings.yaml` & invalidates cache). |
| **Vision** | `app/detector/pipeline.py` | `VisionPipeline`: capture/inference threads, camera reconnect watchdog (exponential backoff), zero-copy static buffers, Gaussian anonymization, 3-channel footprint heatmap (`instant`, `5m`, `session`), `get_status()`, `get_live_display()`, `generate_mjpeg_stream()`. |
| | `app/detector/person_detector.py` | `create_detector()` cascade (`ONNXPersonDetector` -> `YOLOPersonDetector` -> `DummyDetector`), `draw_spatial_zones()`, `match_box_to_zone()` (requires >= 30% bbox overlap). |
| | `app/detector/tracker.py` | `CentroidTracker`: Hungarian (`scipy.optimize.linear_sum_assignment`) or greedy fallback using `dist * (1 - 0.5 * iou)`. Used by `DummyDetector` and as fallback if `bytetrack`/`botsort` fails. |
| | `app/detector/heatmap_exporter.py` | `render_heatmap_export_image()`: renders zone overlays, colorbar, stats badge for PNG export. |
| **Decision** | `app/decision_engine/state_machine.py` | `OccupancyStateMachine`, `RoomState` (`Occupied` / `Empty`), `OccupancySnapshot`. Debounces flicker with `persistence_window_sec` before counting `empty_timeout_sec`. |
| | `app/decision_engine/device_matrix.py` | `DeviceControlMatrix.evaluate()`: maps `active_zones` -> `zone_device_map` + per-device `empty_shutdown_timeout_sec` into `TURN_ON` / `TURN_OFF` actions. |
| **Devices** | `app/device_controller/base.py` | `BaseDeviceController`: abstract hardware adapter (`set_device_state`, `get_device_states`, `get_device_telemetry`, `get_event_logs`). |
| | `app/device_controller/simulation.py` | `SimulationController`: tri-state (`ON`/`OFF`/`DIM`), async `latency_ms` + 5-step `power_ramp_sec`, `deque(maxlen=100)` + dict index for `PENDING` -> `CONFIRMED`/`CANCELLED` logs. |
| **Analytics** | `app/analytics/energy_calculator.py` | `EnergyCalculator.update()`: integrates baseline (masked by `_is_within_schedule()`) vs actual (`device_wattages * power_pct + edge_compute_watts`), applies flat or `tou_tariff` rate. |
| | `app/analytics/energy_logger.py` | `EnergyLogger`: appends snapshots to `data/logs/energy_YYYY-MM-DD.csv` and `deque(maxlen=2016)`; `recover_todays_energy()` restores today's cumulative kWh on startup. |
| | `app/analytics/energy_engine.py` | `EnergyAnalyticsEngine`: aggregates CSV logs into 24h hourly buckets, daily summary, and 7-day weekly trend. |
| | `app/analytics/occupancy_forecast.py` | `OccupancyForecaster.predict_next_hour()`: static `hourly_probability_map` lookup recommending pre-warm when `prob >= 0.70`. |
| | `app/analytics/report_generator.py` | `FacilitiesReportGenerator` (CSV) & `IoTHandoffReportGenerator` (MD/PDF). |
| **API** | `app/api/ws_router.py` | Module-level singletons (`_device_controller`, `_state_machine`, `_device_matrix`, `_energy_calculator`, `_energy_logger`, `_analytics_engine`, `_forecaster`), `build_telemetry_payload()`, `/ws/status`. |
| | `app/api/video_router.py` | Lazy `_pipeline_instance` via `get_vision_pipeline()`, `/api/video_feed`, `/api/heatmap/{reset,stats,export}`. |
| | `app/api/config_router.py` | `/api/config` (GET/POST), `/api/config/audit_logs`, `/api/reports/{download,iot_handoff,iot_handoff/pdf}`. |
| | `app/api/analytics_router.py` | `/api/analytics/{hourly,daily,weekly,export/csv}`. |
| **Telemetry** | `app/telemetry/metrics.py` | `MetricsRegistry`: Prometheus Counters/Gauges/Histograms exposed at `/metrics`. |
| **Frontend** | `app/static/` | `index.html` (dashboard), `landing.html`, `js/app.js`, `js/ws-client.js` (`RobustWebSocket`), `js/components/device-list.js`, `js/utils/projection.js`. |

---

## 3. Key Implementation Details & Gotchas

- **Singleton State Lives in `ws_router.py` & `video_router.py`**:
  - `ws_router.py` holds global `_device_controller`, `_state_machine`, `_device_matrix`, `_energy_calculator`, `_energy_logger`, `_analytics_engine`, `_forecaster`.
  - `video_router.py` holds global `_pipeline_instance`, initialized lazily on first `/api/video_feed` or `/ws/status` call.
  - `build_telemetry_payload()` is serialized across WS clients via `_telemetry_lock` and run in a thread executor (`loop.run_in_executor`).
- **Device ID Normalization**: `ws_router.py` and `SimulationController` lowercase `device_id` (`device_name.lower()`). `DeviceControlMatrix` compares `device_id` against lowercased `zone_device_map` entries. Keep IDs consistent/lowercase when adding features.
- **Hot Config Reloading**: `build_telemetry_payload()` calls `load_settings()` every tick (fast due to `mtime_ns`/`size` cache in `loader.py`) and syncs `devices`, `spatial_zones`, `occupancy`, and `analytics` into the live singletons. Unregistered/deleted devices are removed via `unregister_device()`.
  - *Caveat*: `VisionPipeline` caches `spatial_zones` for 1s (`_zones_cache`), and `get_vision_pipeline()` updates `confidence_threshold`, `device`, and `anonymize_faces` when called, but changing `camera.*` or `detector.model_name`/`imgsz`/`backend` requires restarting or recreating `_pipeline_instance`.
- **Headless & Privacy Modes**:
  - `privacy.headless_mode = true`: `/api/video_feed` returns a single JPEG placeholder (or dark heatmap grid if `heatmap=true`) instead of an MJPEG stream.
  - `privacy.anonymize_faces = true`: `get_live_display()` falls back to `get_latest_processed()` so blurred frames never lag behind boxes.
- **Startup Energy Recovery**: On import of `ws_router.py`, `_energy_logger.recover_todays_energy()` loads `data/logs/energy_YYYY-MM-DD.csv` so cumulative baseline/actual kWh survives restarts.
- **Energy Logger Interval**: `EnergyLogger` defaults to `log_interval_sec=5.0` in code, while `EnergyAnalyticsEngine.get_hourly_summary()` computes `interval_hours = log_interval_sec / 3600.0`.
- **Tests**: Located in `tests/` (run with `python -m pytest`).

---

## 4. Domain Glossary

* **Occupant**: Detected person inside camera field of view (`classes=[0]`).
* **Room Occupancy Status**: Real-time operational state of space (`Occupied` | `Empty`).
* **Unoccupied Auto-Off Delay (`empty_timeout_sec`)**: Configurable duration without detected occupants before space transitions to `Empty`.
* **Presence Verification Delay (`persistence_window_sec`)**: Required continuous buffer period (e.g., 2s of zero detections) before confirming space is empty, absorbing transient detection flickers.
* **Occupancy State Machine**: Transitions to `Occupied` immediately on `occupant_count > 0`; `Empty` requires `persistence_window_sec` + `empty_timeout_sec`.
* **Decoupled Device Control Matrix**: Per-device rule map defining independent shutdown delays (`empty_shutdown_timeout_sec`) and spatial zone assignments.
* **Net Saved Energy Formula**: $\text{Net Saved kWh} = \text{Baseline Appliance kWh} - \text{Actual Appliance kWh} - \text{Edge Compute Overhead kWh}$.
* **Edge Compute Overhead**: Continuous power draw (`edge_compute_watts`, default 30W) consumed by local hardware running inference 24/7.
* **Business Operating Schedule**: Configurable operational window mask (`operating_days`, `start_hour`..`end_hour`) during which baseline energy accumulation occurs.
* **Headless Privacy Mode**: Runs analytics without streaming raw camera frames.
* **Cumulative Spatial Occupancy Heatmap**: 2D float32 density matrix accumulating Gaussian footprint splats at $(x_c, y_{\max})$ across three temporal channels (`instant`, `5m`, `session`).
* **Inference Backend Cascade**: `ONNXPersonDetector` -> `YOLOPersonDetector` -> `DummyDetector`.
* **Dynamic Time-of-Use (TOU) Tariff**: Multi-tier electricity pricing schedule (`PEAK`, `MID_PEAK`, `OFF_PEAK`) vs flat `electricity_rate_kwh`.
* **Camera Resilience Watchdog**: Non-blocking auto-reconnection loop with exponential backoff on camera read failures.
