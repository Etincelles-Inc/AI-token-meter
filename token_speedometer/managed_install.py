"""Per-user installer identity; distinct from MSIX and portable preferences."""
import json
import os
from pathlib import Path
import sys

OWNER = "etincelles-token-meter-installer-v1"
MARKER = "distribution.json"

def identity():
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return None
    root = Path(sys.executable).absolute().parent
    marker = root / MARKER
    try:
        if marker.is_symlink():
            return None
        value = json.loads(marker.read_text(encoding="utf-8"))
        if value.get("owner") != OWNER or type(value.get("test_only")) is not bool:
            return None
        from .windows_paths import known_folder
        name = "Etincelles Token Meter Test" if value["test_only"] else "Etincelles Token Meter"
        expected = known_folder("local") / "Programs" / name
        if root != expected.absolute() or root.resolve() != root or root.is_symlink():
            return None
        return {**value, "root": root}
    except (OSError, ValueError, TypeError):
        return None

def settings_dir(info):
    from .windows_paths import known_folder
    name = "TokenMeterTest" if info["test_only"] else "TokenMeter"
    return known_folder("local") / "Etincelles" / name / "Settings"

def integration_home(info):
    # Test installers cannot touch a customer's real AI configuration or shortcuts.
    return settings_dir(info) / "integration-home" if info["test_only"] else None

def shortcut_path(info):
    from .windows_paths import known_folder
    name = "Etincelles Token Meter Test" if info["test_only"] else "Etincelles Token Meter"
    return known_folder("roaming") / "Microsoft/Windows/Start Menu/Programs/Etincelles" / (name + ".lnk")
