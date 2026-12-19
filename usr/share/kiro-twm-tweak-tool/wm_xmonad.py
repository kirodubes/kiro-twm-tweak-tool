"""xmonad: gap and border width in ~/.config/xmonad/kiro-settings, which xmonad.hs reads at start; xmonad --restart."""

import re
import shutil
import subprocess
from pathlib import Path

import log

CONFIG_DIR = Path.home() / ".config" / "xmonad"
CONFIG = CONFIG_DIR / "xmonad.hs"
SETTINGS = CONFIG_DIR / "kiro-settings"
PACKAGED = Path("/etc/skel/.config/xmonad/kiro-settings")
# xmonad.hs rebuilds every workspace layout at start when this exists: gap and smart borders live in the layout,
# which `xmonad --restart` would otherwise carry over unchanged (kiro-xmonad 26.12-06+)
RESET_MARKER = Path.home() / ".cache" / "xmonad" / "kiro-reset-layouts"

# UI value -> key in kiro-settings
KEYS = {"gap": "gap", "border": "border_width"}
FALLBACK = {"gap": 6, "border": 3}

_LINE_RE = re.compile(r"^\s*([\w-]+)\s*=\s*(.*?)\s*$")
# The compiled config runs as xmonad-x86_64-linux; the kernel keeps 15 characters of a process name.
PROCESS = "xmonad-x86_64-l"


def available():
    """Return True when xmonad is installed."""
    return shutil.which("xmonad") is not None


def _pairs(path):
    if not path.is_file():
        return {}
    pairs = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _LINE_RE.match(line)
        if match and not line.lstrip().startswith("#"):
            pairs[match.group(1)] = match.group(2)
    return pairs


def _values(path):
    pairs = _pairs(path)
    return {ui: int(pairs[key]) for ui, key in KEYS.items() if pairs.get(key, "").isdigit()}


def packaged_defaults():
    """Return the values kiro-xmonad ships."""
    return {**FALLBACK, **_values(PACKAGED)}


def settings():
    """Return the saved values, else the packaged ones."""
    return {**packaged_defaults(), **_values(SETTINGS)}


def has_hook():
    """Return True when xmonad.hs reads kiro-settings."""
    return CONFIG.is_file() and "kiro-settings" in CONFIG.read_text(encoding="utf-8")


def set_values(updates):
    """Write key = value lines into kiro-settings, in place where the key exists; every other line stays."""
    lines = SETTINGS.read_text(encoding="utf-8").splitlines() if SETTINGS.is_file() else []
    todo = dict(updates)
    for i, line in enumerate(lines):
        match = _LINE_RE.match(line)
        if match and not line.lstrip().startswith("#") and match.group(1) in todo:
            lines[i] = f"{match.group(1)} = {todo.pop(match.group(1))}"
    lines += [f"{key} = {value}" for key, value in todo.items()]
    tmp = SETTINGS.with_name(SETTINGS.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(SETTINGS)


def save_settings(values):
    """Write gap and border width to kiro-settings; any other line in it stays."""
    set_values({KEYS[ui]: values[ui] for ui in KEYS if ui in values})
    log.log_success(f"Saved {SETTINGS}")


def reset_settings():
    """Put the packaged gap and border width back into kiro-settings; other lines stay."""
    save_settings(packaged_defaults())
    log.log_success(f"Reset gap and border width in {SETTINGS}")


def running():
    """Return True when xmonad is the running window manager."""
    return subprocess.run(["pgrep", "-x", PROCESS], capture_output=True).returncode == 0


def restart():
    """Restart xmonad in place (windows stay) so it reads kiro-settings again; return True on success."""
    RESET_MARKER.parent.mkdir(parents=True, exist_ok=True)
    RESET_MARKER.touch()
    result = subprocess.run(["xmonad", "--restart"], capture_output=True, text=True)
    if result.returncode != 0:
        log.log_error(f"xmonad --restart: {result.stderr.strip()}")
        return False
    return True
