import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from .registry import backend_choices
from .session import MODES
from .package_identity import package_family

APP_ID = "com.etincelles.TokenMeter"
OWNER = "etincelles-token-meter-install-v1"

def data_dir():
    from .managed_install import identity, settings_dir
    managed = identity()
    if managed:
        return settings_dir(managed)
    if os.name == "nt":
        family = package_family()
        if family:
            from .windows_paths import known_folder
            return known_folder('local') / 'Packages' / family / 'LocalState'
        from .package_identity import has_msix_marker
        if has_msix_marker():
            raise RuntimeError("This MSIX edition must be launched as an installed Windows package.")
    if os.environ.get("ETINCELLES_TOKEN_METER_HOME"):
        return Path(os.environ["ETINCELLES_TOKEN_METER_HOME"]).expanduser().resolve()
    if os.name == "nt":
        return Path.home() / ".etincelles-token-meter"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "etincelles-token-meter"

def validate_url(value):
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password or parsed.fragment or parsed.query:
        raise ValueError("Use an HTTP(S) server URL without embedded credentials or a fragment.")
    return value.rstrip("/")

DEFAULTS = {"backend": "auto", "upstream": "http://127.0.0.1:8000", "model": "",
            "proxy_port": 18630, "always_on_top": True, "auth_env": "", "appearance": "system",
            "summary_mode": "peak", "automatic_setup": None}

def load_config():
    result = dict(DEFAULTS)
    path = data_dir() / "config.json"
    if path.is_file():
        result.update(json.loads(path.read_text(encoding="utf-8")))
    return validate_config(result)

def validate_config(value):
    result = {**DEFAULTS, **value}
    if result["backend"] not in backend_choices():
        raise ValueError("Unknown engine adapter.")
    if result["automatic_setup"] is not None and type(result["automatic_setup"]) is not bool:
        raise ValueError("Automatic setup must be enabled, disabled, or awaiting consent.")
    if result["summary_mode"] not in MODES:
        raise ValueError("Session summary must be peak or average.")
    if result["appearance"] not in ("system", "light", "dark"):
        raise ValueError("Appearance must be system, light or dark.")
    result["upstream"] = validate_url(result["upstream"])
    result["proxy_port"] = int(result["proxy_port"])
    if not 1024 <= result["proxy_port"] <= 65535:
        raise ValueError("Proxy port must be between 1024 and 65535.")
    if not isinstance(result["model"], str):
        raise ValueError("Model must be a string; empty selects the latest model.")
    return result

def save_config(value):
    value = validate_config(value)
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    marker = folder / ".owner"
    if marker.exists() and marker.read_text().strip() != OWNER:
        raise RuntimeError("Settings folder belongs to another application.")
    marker.write_text(OWNER, encoding="utf-8")
    temporary = folder / "config.tmp"
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(folder / "config.json")

def auth_headers(config):
    value = os.environ.get(config.get("auth_env", ""), "")
    return {"Authorization": "Bearer " + value} if value else {}
