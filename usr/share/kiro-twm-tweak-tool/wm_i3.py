"""i3: colour theme (the *.theme files), gaps and border in ~/.config/i3/config, then `i3-msg reload`.

Themes are swapped the way ATT's Themer does it: the block between `##START THEMING WM` and `##STOP THEMING WM`
(and the BAR block while i3bar is the bar) is replaced by the same block from `<name>.theme`, so both tools agree.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import log

CONFIG_DIR = Path.home() / ".config" / "i3"
CONFIG = CONFIG_DIR / "config"
SKEL = Path("/etc/skel/.config/i3/config")

_GAP_RE = {k: re.compile(rf"^(gaps\s+{k}\s+)(\d+)(\s*)$", re.M) for k in ("inner", "outer")}
_BORDER_RE = re.compile(r'^(for_window\s+\[class="\^\.\*"\]\s+border\s+pixel\s+)(\d+)(\s*)$', re.M)
_THEME_NAME_RE = re.compile(r"#\s*Theme name\s*:\s*(.+)")
_POLYBAR_RE = re.compile(r"^\s*exec(_always)?\s.*polybar/launch\.sh", re.M)
_POLYBAR_OFF_RE = re.compile(r"^(\s*)#\s*(exec(?:_always)?\s.*polybar/launch\.sh.*)$", re.M)
_POLYBAR_ON_RE = re.compile(r"^(\s*)(exec(?:_always)?\s.*polybar/launch\.sh.*)$", re.M)
_BAR_START_RE = re.compile(r"^\s*bar\s*\{")
# kiro-i3 ships its own polybar in ~/.config/i3/polybar (2026-12-13); configs made before that still point at the
# shared ~/.config/polybar of kiro-polybar, which existing users never got.
SKEL_POLYBAR = Path("/etc/skel/.config/i3/polybar")
POLYBAR_LINE = "exec_always --no-startup-id ~/.config/i3/polybar/launch.sh &"
_OLD_POLYBAR_PATH = "~/.config/polybar/launch.sh"
# Prefix of the i3bar block lines while polybar is the bar; taking it off gives the block back unchanged.
BAR_MARK = "#kiro-polybar# "


def available():
    """Return True when i3 is installed."""
    return shutil.which("i3") is not None


def ready():
    """Return True when the user's i3 config is there to edit."""
    return CONFIG.is_file()


def themes():
    """Return the theme names (file names without .theme) in ~/.config/i3."""
    return sorted(p.stem for p in CONFIG_DIR.glob("*.theme"))


def _block(lines, kind):
    """Return (start, stop) line indexes of the ##START/##STOP THEMING <kind> block, or None."""
    start = next((i for i, line in enumerate(lines) if f"##START THEMING {kind}" in line), None)
    stop = next((i for i, line in enumerate(lines) if f"##STOP THEMING {kind}" in line), None)
    return (start, stop) if start is not None and stop is not None and start < stop else None


def theme(text, names=None):
    """Return the theme file name the WM block comes from ("ArcoLinux Mind" -> arcolinux-mind), or None."""
    lines = text.splitlines()
    span = _block(lines, "WM")
    if not span:
        return None
    for line in lines[span[0]:span[1]]:
        m = _THEME_NAME_RE.search(line)
        if m:
            slug = m.group(1).strip().lower().replace(" ", "-")
            names = themes() if names is None else names
            if slug in names:
                return slug
            # "ArcoLinux Pinky from ArcoLinux Coritani" lives in arcolinux-pinky.theme: longest matching prefix.
            matches = [n for n in names if slug.startswith(n + "-")]
            return max(matches, key=len) if matches else None
    return None


def values(text):
    """Return (gap, border) as the text sets them (gap = gaps inner)."""
    gap = _GAP_RE["inner"].search(text)
    border = _BORDER_RE.search(text)
    return (int(gap.group(2)) if gap else 5, int(border.group(2)) if border else 2)


def read():
    """Return (theme or None, gap, border) from the user's config."""
    text = CONFIG.read_text(encoding="utf-8")
    return (theme(text), *values(text))


def defaults():
    """Return (theme or None, gap, border) as the packaged config ships them."""
    if not SKEL.is_file():
        return ("arcolinux-default", 5, 2)
    text = SKEL.read_text(encoding="utf-8")
    return (theme(text), *values(text))


def polybar_active(text):
    """Return True when the config starts polybar (then the i3bar colours are left alone, as ATT does)."""
    return bool(_POLYBAR_RE.search(text))


def polybar_dir():
    """Return the user's ~/.config/i3/polybar folder."""
    return CONFIG_DIR / "polybar"


def polybar_ready():
    """Return True when polybar is installed and its i3 launcher is there or can be copied from skel."""
    have = (polybar_dir() / "launch.sh").is_file() or (SKEL_POLYBAR / "launch.sh").is_file()
    return shutil.which("polybar") is not None and have


def _bar_span(lines):
    """Return (first, last) line indexes of the active `bar { … }` block, or None."""
    start = next((i for i, line in enumerate(lines) if _BAR_START_RE.match(line)), None)
    if start is None:
        return None
    depth = 0
    for i in range(start, len(lines)):
        code = lines[i].split("#", 1)[0]
        depth += code.count("{") - code.count("}")
        if depth == 0:
            return (start, i)
    return None


def set_polybar(text, on):
    """Return text with polybar as the bar (launch line active, i3bar block marked out) or i3bar back."""
    if on == polybar_active(text):
        return text
    lines = text.splitlines(keepends=True)
    if on:
        span = _bar_span(lines)
        if span:
            for i in range(span[0], span[1] + 1):
                lines[i] = BAR_MARK + lines[i]
        text = "".join(lines)
        if _POLYBAR_OFF_RE.search(text):
            text = _POLYBAR_OFF_RE.sub(lambda m: m.group(1) + m.group(2), text, count=1)
            return _POLYBAR_ON_RE.sub(lambda m: m.group(0).replace(_OLD_POLYBAR_PATH, "~/.config/i3/polybar/launch.sh"),
                                      text, count=1)
        return text + ("" if text.endswith("\n") else "\n") + f"\n# Polybar\n{POLYBAR_LINE}\n"
    lines = [line[len(BAR_MARK):] if line.startswith(BAR_MARK) else line for line in lines]
    return _POLYBAR_ON_RE.sub(lambda m: f"{m.group(1)}# {m.group(2)}", "".join(lines))


def write_polybar(on):
    """Switch the user's config between polybar and i3bar (same backup and atomic replace as write())."""
    if on and not (polybar_dir() / "launch.sh").is_file() and SKEL_POLYBAR.is_dir():
        # A config made before kiro-i3 shipped the folder: skel copies once, so bring it over like a settings hook.
        shutil.copytree(SKEL_POLYBAR, polybar_dir(), dirs_exist_ok=True)
        log.log_info(f"i3 polybar: copied {SKEL_POLYBAR} to {polybar_dir()}")
    text = CONFIG.read_text(encoding="utf-8")
    _save(text, set_polybar(text, on))
    log.log_success(f"i3 bar: {'polybar' if on else 'i3bar'}")


def restart_bar(on):
    """Restart i3 in place so the new bar starts (exec_always runs again); stop polybar when going back."""
    if not on:
        subprocess.run(["pkill", "-x", "polybar"], capture_output=True)
    return subprocess.run(["i3-msg", "restart"], capture_output=True).returncode == 0


def _swap(text, theme_text, kind):
    lines = text.splitlines(keepends=True)
    new = theme_text.splitlines(keepends=True)
    span, src = _block(lines, kind), _block(new, kind)
    if not span or not src:
        return text
    lines[span[0]:span[1] + 1] = new[src[0]:src[1] + 1]
    return "".join(lines)


def set_values(text, name, gap, border, theme_dir=None):
    """Return text with the theme's blocks (name None = keep), both gaps and the border width."""
    if name:
        theme_text = ((theme_dir or CONFIG_DIR) / f"{name}.theme").read_text(encoding="utf-8")
        text = _swap(text, theme_text, "WM")
        if not polybar_active(text):
            text = _swap(text, theme_text, "BAR")
    for pattern in _GAP_RE.values():
        text = pattern.sub(lambda m: f"{m.group(1)}{gap}{m.group(3)}", text, count=1)
    return _BORDER_RE.sub(lambda m: f"{m.group(1)}{border}{m.group(3)}", text, count=1)


def write(name, gap, border):
    """Write theme, gaps and border to the user's config (one-time config.kiro-bak, atomic replace)."""
    text = CONFIG.read_text(encoding="utf-8")
    if _save(text, set_values(text, name, gap, border)):
        log.log_success(f"i3 config: theme {name or 'kept'}, gap {gap}, border {border}")


def _save(text, new):
    if new == text:
        return False
    bak = CONFIG.with_name("config.kiro-bak")
    if not bak.exists():
        shutil.copy2(CONFIG, bak)
    tmp = CONFIG.with_name("config.twm-tmp")
    tmp.write_text(new, encoding="utf-8")
    os.replace(tmp, CONFIG)
    return True


def running():
    """Return True when i3 is the running window manager."""
    return subprocess.run(["pgrep", "-x", "i3"], capture_output=True).returncode == 0


def reload(gap, border):
    """Reload i3 and set gaps and border on the open windows too; return True when i3-msg accepted it all."""
    ok = True
    for cmd in (["reload"], ["gaps", "inner", "all", "set", str(gap)], ["gaps", "outer", "all", "set", str(gap)],
                ['[class=".*"]', "border", "pixel", str(border)]):
        result = subprocess.run(["i3-msg", *cmd], capture_output=True, text=True)
        if result.returncode != 0 or '"success":false' in result.stdout:
            log.log_error(f"i3-msg {' '.join(cmd)}: {(result.stdout + result.stderr).strip()}")
            ok = False
    return ok
