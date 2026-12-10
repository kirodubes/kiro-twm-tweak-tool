"""qtile: colour palette (active_theme, as Kiro's Super+Shift+T switcher writes it), gap and border in config.py.

The palette choice uses the same `~/.config/qtile/active_theme` file as `scripts/theme-switcher.sh`, so the rofi
switcher and the tool always agree; DoomOne, the shipped default, is "no file". Gap and border are value edits in
the `layout_theme` dict and the floating layout of the user's config.py.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import log

QTILE_DIR = Path.home() / ".config" / "qtile"
CONFIG = QTILE_DIR / "config.py"
COLORS = QTILE_DIR / "colors.py"
ACTIVE = QTILE_DIR / "active_theme"
SKEL_CONFIG = Path("/etc/skel/.config/qtile/config.py")
DEFAULT_THEME = "DoomOne"

_PALETTE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=", re.M)
_MARGIN_RE = re.compile(r'("margin"\s*:\s*)(\d+)')
_BORDER_RE = re.compile(r'("border_width"\s*:\s*)(\d+)')
_FLOAT_BORDER_RE = re.compile(r"(floating_layout\s*=\s*layout\.Floating\((?:[^()]|\([^()]*\))*?\bborder_width\s*=\s*)(\d+)")

def available():
    """Return True when qtile is installed."""
    return shutil.which("qtile") is not None


def ready():
    """Return True when the user's qtile config and palettes are there."""
    return CONFIG.is_file() and COLORS.is_file()


def themes():
    """Return the palette names in colors.py (its top-level assignments), sorted like the rofi switcher."""
    return sorted(_PALETTE_RE.findall(COLORS.read_text(encoding="utf-8")))


def current_theme():
    """Return the palette active_theme names, else the default."""
    if ACTIVE.is_file():
        name = ACTIVE.read_text(encoding="utf-8").strip()
        if name in themes():
            return name
    return DEFAULT_THEME


def values(text):
    """Return (gap, border) as config.py's layout_theme sets them."""
    margin = _MARGIN_RE.search(text)
    border = _BORDER_RE.search(text)
    return (int(margin.group(2)) if margin else 12, int(border.group(2)) if border else 2)


def read():
    """Return (theme, gap, border) from the user's files."""
    return (current_theme(), *values(CONFIG.read_text(encoding="utf-8")))


def defaults():
    """Return the shipped (DoomOne, gap, border)."""
    text = SKEL_CONFIG.read_text(encoding="utf-8") if SKEL_CONFIG.is_file() else ""
    return (DEFAULT_THEME, *values(text))


def set_values(text, gap, border):
    """Return config.py text with layout_theme margin/border_width and the floating border_width set."""
    text = _MARGIN_RE.sub(lambda m: f"{m.group(1)}{gap}", text, count=1)
    text = _BORDER_RE.sub(lambda m: f"{m.group(1)}{border}", text, count=1)
    return _FLOAT_BORDER_RE.sub(lambda m: f"{m.group(1)}{border}", text, count=1)


def write(name, gap, border):
    """Write palette, gap and border width (other config.py lines stay); raise ValueError if it would not compile."""
    text = CONFIG.read_text(encoding="utf-8")
    new = set_values(text, gap, border)
    if new != text:
        try:
            compile(new, str(CONFIG), "exec")  # syntax check only; writes no .pyc
        except SyntaxError as error:
            raise ValueError(str(error)) from error
        tmp = CONFIG.with_name("config.py.twm-tmp")
        tmp.write_text(new, encoding="utf-8")
        bak = CONFIG.with_name("config.py.kiro-bak")
        if not bak.exists():
            shutil.copy2(CONFIG, bak)
        os.replace(tmp, CONFIG)
    if name == DEFAULT_THEME:
        ACTIVE.unlink(missing_ok=True)
    else:
        ACTIVE.write_text(name + "\n", encoding="utf-8")
    log.log_success(f"qtile: palette {name}, gap {gap}, border {border}")


def running():
    """Return True when qtile is the running window manager."""
    return subprocess.run(["pgrep", "-x", "qtile"], capture_output=True).returncode == 0


def restart():
    """Restart qtile in place, as the Super+Shift+T switcher does; return True on success."""
    return subprocess.run(["qtile", "cmd-obj", "-o", "cmd", "-f", "restart"], capture_output=True).returncode == 0
