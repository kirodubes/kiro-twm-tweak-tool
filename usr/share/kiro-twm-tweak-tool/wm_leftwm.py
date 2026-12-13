"""leftwm: theme folder (the themes/current link), gap and border width in that theme's theme.ron; applied live."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import log

THEMES = Path.home() / ".config" / "leftwm" / "themes"
CURRENT = THEMES / "current"
SKEL_THEMES = Path("/etc/skel/.config/leftwm/themes")
# kiro-leftwm ships these two; the Remove button never offers them.
PROTECTED = ("kiro", "candy")

_BORDER_RE = re.compile(r"^(\s*border_width\s*:\s*)(\d+)(\s*,)", re.M)
_MARGIN_RE = re.compile(r"^(\s*margin\s*:\s*\[\s*)(\d+)(\s*,\s*)(\d+)(\s*\]\s*,)", re.M)


def available():
    """Return True when leftwm is installed."""
    return shutil.which("leftwm") is not None


def ready():
    """Return True when the user has a leftwm themes folder with at least one theme."""
    return bool(themes())


def themes():
    """Return the theme folder names that hold a theme.ron (the current link left out)."""
    if not THEMES.is_dir():
        return []
    return sorted(p.name for p in THEMES.iterdir()
                  if p.name != "current" and not p.is_symlink() and (p / "theme.ron").is_file())


def current():
    """Return the theme name the current link points at, or None."""
    return Path(os.readlink(CURRENT)).name if CURRENT.is_symlink() else None


def values(text):
    """Return (gap, border) as a theme.ron sets them (gap = the first margin value)."""
    margin = _MARGIN_RE.search(text)
    border = _BORDER_RE.search(text)
    return (int(margin.group(2)) if margin else 4, int(border.group(2)) if border else 2)


def read():
    """Return (theme or None, gap, border) for the current theme."""
    name = current()
    ron = THEMES / name / "theme.ron" if name else None
    if not ron or not ron.is_file():
        return (name, 4, 2)
    return (name, *values(ron.read_text(encoding="utf-8")))


def defaults():
    """Return ("kiro", gap, border) as kiro-leftwm ships its kiro theme."""
    ron = SKEL_THEMES / "kiro" / "theme.ron"
    return ("kiro", *(values(ron.read_text(encoding="utf-8")) if ron.is_file() else (4, 2)))


def set_values(text, gap, border):
    """Return theme.ron text with margin [gap, gap] and border_width; the rest of each line is kept."""
    text = _MARGIN_RE.sub(lambda m: f"{m.group(1)}{gap}{m.group(3)}{gap}{m.group(5)}", text, count=1)
    return _BORDER_RE.sub(lambda m: f"{m.group(1)}{border}{m.group(3)}", text, count=1)


def write(name, gap, border):
    """Write gap and border into the theme's theme.ron and point the current link at it; return True if it moved."""
    ron = THEMES / name / "theme.ron"
    text = ron.read_text(encoding="utf-8")
    new = set_values(text, gap, border)
    if new != text:
        bak = ron.with_name("theme.ron.kiro-bak")
        if not bak.exists():
            shutil.copy2(ron, bak)
        tmp = ron.with_name("theme.ron.twm-tmp")
        tmp.write_text(new, encoding="utf-8")
        os.replace(tmp, ron)
    moved = current() != name
    if moved:
        link = THEMES / "current.twm-tmp"
        link.unlink(missing_ok=True)
        link.symlink_to(name)
        os.replace(link, CURRENT)
    log.log_success(f"leftwm theme {name}: gap {gap}, border {border}")
    return moved


def running():
    """Return True when leftwm is the running window manager."""
    return subprocess.run(["pgrep", "-x", "leftwm"], capture_output=True).returncode == 0


def load(name):
    """Load the theme's theme.ron into the running leftwm (no restart); return True on success."""
    ron = THEMES / name / "theme.ron"
    return subprocess.run(["leftwm", "command", f"LoadTheme {ron}"], capture_output=True).returncode == 0


def theme_tool():
    """Return True when leftwm-theme (leftwm-theme-git) is installed to fetch more themes."""
    return shutil.which("leftwm-theme") is not None


def _theme_tool(*args):
    result = subprocess.run(["leftwm-theme", *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        log.log_error(f"leftwm-theme {' '.join(args)}: {(result.stdout + result.stderr).strip()}")
    return result.returncode == 0


def install(name):
    """Fetch the theme list and install name with leftwm-theme; return True when its folder is there."""
    if not (_theme_tool("update") and _theme_tool("install", name)):
        return False
    return name in themes()


def uninstall(name):
    """Remove a theme leftwm-theme installed; return True when its folder is gone."""
    if name in PROTECTED:
        return False
    _theme_tool("uninstall", name, "--noconfirm")
    return name not in themes()


def soft_reload():
    """Restart leftwm in place so the new theme's up script runs; return True on success."""
    return subprocess.run(["leftwm", "command", "SoftReload"], capture_output=True).returncode == 0
