from pathlib import Path
import threading
import yaml
from app.config.schema import SystemConfiguration

DEFAULT_CONFIG_PATH = Path(__file__).parent / "settings.yaml"

# FIX: load_settings() used to read + parse + validate the YAML file on EVERY call.
# It was called once per video frame (inference loop) and once per websocket tick.
# We now cache the parsed config and only re-read when the file actually changes.
_cache: dict[str, tuple[tuple[int, int], SystemConfiguration]] = {}
_cache_lock = threading.Lock()


def _signature(path: Path) -> tuple[int, int]:
    st = path.stat()
    return (st.st_mtime_ns, st.st_size)


def load_settings(path: Path = DEFAULT_CONFIG_PATH) -> SystemConfiguration:
    if not path.exists():
        default_config = SystemConfiguration()
        save_settings(default_config, path)
        return default_config

    key = str(path)
    sig = _signature(path)
    with _cache_lock:
        cached = _cache.get(key)
        if cached is not None and cached[0] == sig:
            return cached[1].model_copy(deep=True)

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    config = SystemConfiguration.model_validate(data)

    with _cache_lock:
        _cache[key] = (sig, config)
    return config.model_copy(deep=True)


def save_settings(config: SystemConfiguration, path: Path = DEFAULT_CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(config.model_dump(), f, default_flow_style=False)
    with _cache_lock:
        _cache.pop(str(path), None)
