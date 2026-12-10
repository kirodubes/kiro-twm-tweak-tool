"""herbstluftwm: gap and border width in kiro-settings.sh, which autostart runs; applied live with herbstclient."""

import re
import shutil
import subprocess
from pathlib import Path

import log

CONFIG_DIR = Path.home() / ".config" / "herbstluftwm"
AUTOSTART = CONFIG_DIR / "autostart"
SETTINGS = CONFIG_DIR / "kiro-settings.sh"

# UI value -> the herbstclient settings ("set") and theme attributes ("attr") it drives.
TARGETS = {
    "gap": [("set", "window_gap"), ("set", "frame_gap")],
    "border": [("attr", "theme.border_width"), ("attr", "theme.floating.border_width")],
}
FALLBACK = {"gap": 6, "border": 3}
HEADER = ("#!/bin/sh", "# Written by kiro-twm-tweak-tool. Delete this file to use autostart's own values.")

# Run with sh, not sourced: a syntax error in a sourced file would stop the rest of autostart.
HOOK = """
# kiro-twm-tweak-tool settings (gap, border width); a missing or broken file changes nothing
[ -f "$HOME/.config/herbstluftwm/kiro-settings.sh" ] && sh "$HOME/.config/herbstluftwm/kiro-settings.sh"
"""

_LINE_RE = re.compile(r"""^\s*(?:hc|herbstclient)\s+(set|attr)\s+([\w.]+)\s+['"]?([^'"\s]+)['"]?""", re.M)
_OURS = {target for targets in TARGETS.values() for target in targets}


def available():
    """Return True when herbstluftwm is installed."""
    return shutil.which("herbstluftwm") is not None


def _values(text):
    found = {(kind, name): value for kind, name, value in _LINE_RE.findall(text)}
    return {key: int(found[targets[0]]) for key, targets in TARGETS.items()
            if found.get(targets[0], "").isdigit()}


def autostart_defaults():
    """Return the values autostart itself sets."""
    return {**FALLBACK, **(_values(AUTOSTART.read_text(encoding="utf-8")) if AUTOSTART.is_file() else {})}


def settings():
    """Return the saved values, else autostart's own."""
    return {**autostart_defaults(), **(_values(SETTINGS.read_text(encoding="utf-8")) if SETTINGS.is_file() else {})}


def has_hook():
    """Return True when autostart runs kiro-settings.sh."""
    return AUTOSTART.is_file() and "kiro-settings.sh" in AUTOSTART.read_text(encoding="utf-8")


def add_hook():
    """Insert the hook after the last theme attribute line; return True on success."""
    lines = AUTOSTART.read_text(encoding="utf-8").splitlines(keepends=True)
    last = max((i for i, line in enumerate(lines) if re.match(r"\s*hc attr theme\.", line)), default=None)
    if last is None:
        log.log_error("No `hc attr theme.` line found in autostart")
        return False
    shutil.copy2(AUTOSTART, AUTOSTART.with_name("autostart-bak"))
    lines.insert(last + 1, HOOK)
    AUTOSTART.write_text("".join(lines), encoding="utf-8")
    log.log_success("Settings hook added to autostart")
    return True


def _commands(values):
    return [["herbstclient", kind, name, str(values[key])] for key, targets in TARGETS.items() if key in values
            for kind, name in targets]


def _other_lines():
    """Lines of kiro-settings.sh this tool does not write; they are kept as they are."""
    if not SETTINGS.is_file():
        return []
    keep = []
    for line in SETTINGS.read_text(encoding="utf-8").splitlines():
        match = _LINE_RE.match(line)
        if line in HEADER or (match and (match.group(1), match.group(2)) in _OURS):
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
    ours = [f'herbstclient {kind} {name} "{value}"' for _client, kind, name, value in _commands(values)]
    _write(_other_lines() + ours)
    log.log_success(f"Saved {SETTINGS}")


def reset_settings():
    """Drop gap and border width from kiro-settings.sh so autostart's own values apply; other lines stay."""
    _write(_other_lines())
    log.log_success(f"Reset gap and border width in {SETTINGS}")


def running():
    """Return True when herbstluftwm is the running window manager."""
    return subprocess.run(["pgrep", "-x", "herbstluftwm"], capture_output=True).returncode == 0


def apply_live(values):
    """Set the values in the running herbstluftwm; return True when every herbstclient call worked."""
    ok = True
    for cmd in _commands(values):
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            log.log_error(f"{' '.join(cmd)}: {result.stderr.strip()}")
            ok = False
    return ok
