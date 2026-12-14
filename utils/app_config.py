"""
Remembered app settings (theme, folders, window size) between runs.

Stored as JSON in the user's config folder:
- Windows: %APPDATA%\\Pixelation\\settings.json
- macOS:   ~/Library/Application Support/Pixelation/settings.json
- Linux:   $XDG_CONFIG_HOME/pixelation/settings.json (~/.config by default)
PIXELATION_CONFIG_DIR overrides the folder.
"""
import json
import os
import re
import sys

CONFIG_FILENAME = "settings.json"
_GEOMETRY_RE = re.compile(r"^(\d+)x(\d+)[+-](-?\d+)[+-](-?\d+)$")


def config_dir():
    override = os.environ.get("PIXELATION_CONFIG_DIR")
    if override:
        return override
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "Pixelation")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Pixelation")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "pixelation")


def config_path():
    return os.path.join(config_dir(), CONFIG_FILENAME)


def load_config():
    """Return the saved settings, or {} if there are none or the file is broken."""
    try:
        with open(config_path(), "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_config(data):
    """Write settings atomically. Returns False (and keeps going) on failure."""
    path = config_path()
    tmp_path = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
        os.replace(tmp_path, path)
        return True
    except OSError:
        return False


def existing_dir(path):
    """`path` if it is an existing folder, else ''."""
    return path if isinstance(path, str) and path and os.path.isdir(path) else ""


def valid_geometry(geometry, min_size, screen_size):
    """
    Return a Tk geometry string that fits on screen, or None.
    The window keeps its saved size (clamped to min/screen) and is moved
    back on screen if it was saved on a monitor that is no longer there.
    """
    if not isinstance(geometry, str):
        return None
    match = _GEOMETRY_RE.match(geometry.strip())
    if not match:
        return None
    width, height = int(match.group(1)), int(match.group(2))
    x, y = int(match.group(3)), int(match.group(4))
    screen_w, screen_h = screen_size
    width = max(min_size[0], min(width, screen_w))
    height = max(min_size[1], min(height, screen_h))
    x = max(0, min(x, screen_w - width))
    y = max(0, min(y, screen_h - height))
    return f"{width}x{height}+{x}+{y}"
