"""Wallpaper: list images and set one with feh, which saves it to ~/.fehbg for the next login."""

import subprocess
from pathlib import Path

import log

SOURCES = [Path("/usr/share/backgrounds"), Path.home() / "Pictures"]
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# feh option per fit mode; ~/.fehbg remembers it.
MODES = {"fill": "--bg-fill", "max": "--bg-max", "scale": "--bg-scale", "center": "--bg-center", "tile": "--bg-tile"}


def images():
    """Return the wallpaper files found in the source folders, sorted by path."""
    found = []
    for source in SOURCES:
        if source.is_dir():
            found += [p for p in source.rglob("*") if p.suffix.lower() in EXTENSIONS and p.is_file()]
    return sorted(found)


def current():
    """Return the path ~/.fehbg points at, or None."""
    fehbg = Path.home() / ".fehbg"
    if not fehbg.is_file():
        return None
    for token in reversed(fehbg.read_text(encoding="utf-8", errors="replace").split()):
        token = token.strip("'\"")
        if token.startswith("/"):
            return Path(token)
    return None


def apply(path, mode="fill"):
    """Set path as wallpaper on every screen; return True on success."""
    log.log_info(f"feh {MODES[mode]} {path}")
    result = subprocess.run(["feh", MODES[mode], str(path)], capture_output=True, text=True)
    if result.returncode != 0:
        log.log_error(result.stderr.strip())
    return result.returncode == 0


def variety_running():
    """Return True when Variety runs, because it will replace the wallpaper again."""
    return subprocess.run(["pgrep", "-x", "variety"], capture_output=True).returncode == 0
