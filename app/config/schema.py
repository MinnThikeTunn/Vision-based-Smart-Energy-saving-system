from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class CameraConfig(BaseModel):
    index: int = Field(default=0, description="Camera index or device path")
    width: int = Field(default=640, description="Capture width")
    height: int = Field(default=480, description="Capture height")
    fps: int = Field(default=30, description="Target capture FPS")


class DetectorConfig(BaseModel):
    model_name: str = Field(default="yolov8n.pt", description="YOLO model variant")
    confidence_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    device: str = Field(default="cpu", description="Inference device (cpu, cuda)")
    backend: str = Field(default="auto", description="Inference runtime backend: auto, onnx, pytorch, dummy")
    imgsz: int = Field(default=320, ge=160, le=1280, description="YOLO input size. Smaller = faster (320 is ~4x faster than 640)")
    tracker: str = Field(default="bytetrack", description="Tracker: bytetrack, botsort, centroid")


class PrivacyConfig(BaseModel):
    headless_mode: bool = Field(default=False, description="Disable video stream for privacy")
    anonymize_faces: bool = Field(default=False, description="Blur persons/faces in video stream")


class SimulationConfig(BaseModel):
    latency_ms: int = Field(default=300, ge=0, description="Startup/shutdown latency delay in ms")
    power_ramp_sec: float = Field(default=1.5, ge=0.0, description="Duration for non-instant power ramp")


class SpatialZoneConfig(BaseModel):
    name: str = Field(..., description="Zone identifier")
    # Normalized bounding box [x_min, y_min, x_max, y_max] from 0.0 to 1.0
    bbox: List[float] = Field(default_factory=lambda: [0.0, 0.0, 1.0, 1.0])
    assigned_devices: List[str] = Field(default_factory=list)


class OccupancyConfig(BaseModel):
    persistence_window_sec: int = Field(default=2, ge=0)
    empty_timeout_sec: int = Field(default=10, ge=0)


class DeviceRuleConfig(BaseModel):
    enabled: bool = Field(default=True)
    name: str = Field(default="", description="Display name for custom device")
    category: str = Field(default="custom", description="Category: light, fan, ac, electronics, custom")
    empty_shutdown_timeout_sec: int = Field(default=10, ge=0)
    rated_wattage: float = Field(default=50.0, ge=0.0, description="Power rating in Watts")
    power_ramp_sec: float = Field(default=1.5, ge=0.0, description="Custom power ramp duration in seconds")
    assigned_zone: Optional[str] = Field(default=None, description="Assigned spatial zone identifier (None for global room-wide)")


class OperatingScheduleConfig(BaseModel):
    enabled: bool = Field(default=True, description="Enable operating schedule mask")
    operating_days: List[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4], description="Operating days 0=Mon..6=Sun")
    start_hour: int = Field(default=8, ge=0, le=23, description="Day start hour 0..23")
    end_hour: int = Field(default=19, ge=0, le=23, description="Day end hour 0..23")


class TOUTierConfig(BaseModel):
    name: str = Field(default="PEAK", description="Tier name: PEAK, MID_PEAK, OFF_PEAK")
    rate_kwh: float = Field(default=900.0, ge=0.0, description="Cost per kWh in MMK for this tier")
    start_hour: int = Field(default=14, ge=0, le=23)
    end_hour: int = Field(default=19, ge=0, le=23)
    days: List[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])


class TOUTariffConfig(BaseModel):
    enabled: bool = Field(default=False, description="Enable dynamic Time-of-Use tariff pricing")
    off_peak_rate_kwh: float = Field(default=300.0, ge=0.0, description="Default off-peak rate in MMK")
    tiers: List[TOUTierConfig] = Field(
        default_factory=lambda: [
            TOUTierConfig(name="PEAK", rate_kwh=900.0, start_hour=14, end_hour=19, days=[0, 1, 2, 3, 4]),
            TOUTierConfig(name="MID_PEAK", rate_kwh=500.0, start_hour=8, end_hour=14, days=[0, 1, 2, 3, 4]),
        ]
    )


class AnalyticsConfig(BaseModel):
    currency: str = Field(default="MMK", description="Display currency code (e.g. MMK)")
    electricity_rate_kwh: float = Field(default=300.0, ge=0.0, description="Cost per kWh in MMK")
    co2_per_kwh_kg: float = Field(default=0.42, ge=0.0, description="CO2 emission factor kg/kWh")
    edge_compute_watts: float = Field(default=30.0, ge=0.0, description="Continuous power draw of edge server in Watts")
    schedule: OperatingScheduleConfig = Field(default_factory=OperatingScheduleConfig)
    tou_tariff: TOUTariffConfig = Field(default_factory=TOUTariffConfig)


class SystemConfiguration(BaseModel):
    camera: CameraConfig = Field(default_factory=CameraConfig)
    detector: DetectorConfig = Field(default_factory=DetectorConfig)
    privacy: PrivacyConfig = Field(default_factory=PrivacyConfig)
    simulation: SimulationConfig = Field(default_factory=SimulationConfig)
    occupancy: OccupancyConfig = Field(default_factory=OccupancyConfig)
    analytics: AnalyticsConfig = Field(default_factory=AnalyticsConfig)
    spatial_zones: List[SpatialZoneConfig] = Field(default_factory=list)
    devices: Dict[str, DeviceRuleConfig] = Field(default_factory=dict)

