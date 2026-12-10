"""bspwm: gap and border width in kiro-settings.sh, which bspwmrc runs; applied live with bspc."""

import re
import shutil
import subprocess
from pathlib import Path

import log

CONFIG_DIR = Path.home() / ".config" / "bspwm"
RC = CONFIG_DIR / "bspwmrc"
SETTINGS = CONFIG_DIR / "kiro-settings.sh"

KEYS = ("window_gap", "border_width")
FALLBACK = {"window_gap": 10, "border_width": 2}
HEADER = ("#!/bin/sh", "# Written by kiro-twm-tweak-tool. Delete this file to use bspwmrc's own values.")

# Run with sh, not sourced: in POSIX sh a syntax error in a sourced file would stop the rest of bspwmrc.
HOOK = """
# kiro-twm-tweak-tool settings (gap, border width); a missing or broken file changes nothing
[ -f "$HOME/.config/bspwm/kiro-settings.sh" ] && sh "$HOME/.config/bspwm/kiro-settings.sh"
"""

_LINE_RE = re.compile(r'^\s*bspc config\s+(\w+)\s+"?([^"\s]+)"?', re.M)


def available():
    """Return True when bspwm is installed."""
    return shutil.which("bspwm") is not None


def _values(text):
    return {k: int(v) for k, v in _LINE_RE.findall(text) if k in KEYS and v.isdigit()}


def rc_defaults():
    """Return the values bspwmrc itself sets."""
    return {**FALLBACK, **(_values(RC.read_text(encoding="utf-8")) if RC.is_file() else {})}


def settings():
    """Return the saved values, else bspwmrc's own."""
    return {**rc_defaults(), **(_values(SETTINGS.read_text(encoding="utf-8")) if SETTINGS.is_file() else {})}


def has_hook():
    """Return True when bspwmrc runs kiro-settings.sh."""
    return RC.is_file() and "kiro-settings.sh" in RC.read_text(encoding="utf-8")


def add_hook():
    """Insert the hook after the last active `bspc config` line; return True on success."""
    lines = RC.read_text(encoding="utf-8").splitlines(keepends=True)
    last = max((i for i, line in enumerate(lines) if line.lstrip().startswith("bspc config ")), default=None)
    if last is None:
        log.log_error("No bspc config line found in bspwmrc")
        return False
    shutil.copy2(RC, RC.with_name("bspwmrc-bak"))
    lines.insert(last + 1, HOOK)
    RC.write_text("".join(lines), encoding="utf-8")
    log.log_success("Settings hook added to bspwmrc")
    return True


def _other_lines():
    """Lines of kiro-settings.sh this tool does not write; they are kept as they are."""
    if not SETTINGS.is_file():
        return []
    keep = []
    for line in SETTINGS.read_text(encoding="utf-8").splitlines():
        match = _LINE_RE.match(line)
        if line in HEADER or (match and match.group(1) in KEYS):
            continue
        keep.append(line)
    return keep


def _write(lines):
    if not any(line.strip() and not line.lstrip().startswith("#") for line in lines):
        SETTINGS.unlink(missing_ok=True)
        return
    SETTINGS.write_text("\n".join([*HEADER, *lines]) + "\n", encoding="utf-8")


def save_settings(values):
    """Write gap and border width to kiro-settings.sh; any other line in it stays."""
    ours = [f'bspc config {key} "{values[key]}"' for key in KEYS if key in values]
    _write(_other_lines() + ours)
    log.log_success(f"Saved {SETTINGS}")


def reset_settings():
    """Drop gap and border width from kiro-settings.sh so bspwmrc's own values apply; other lines stay."""
    _write(_other_lines())
    log.log_success(f"Reset gap and border width in {SETTINGS}")


def running():
    """Return True when bspwm is the running window manager."""
    return subprocess.run(["pgrep", "-x", "bspwm"], capture_output=True).returncode == 0


def apply_live(values):
    """Set the values in the running bspwm; return True when every bspc call worked."""
    ok = True
    for key in KEYS:
        if key not in values:
            continue
        result = subprocess.run(["bspc", "config", key, str(values[key])], capture_output=True, text=True)
        if result.returncode != 0:
            log.log_error(f"bspc config {key}: {result.stderr.strip()}")
            ok = False
    return ok
