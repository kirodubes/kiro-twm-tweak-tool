"""Awesome: theme choice in rc.lua, gaps and borders in kiro-settings.lua, which rc.lua loads."""

import re
import shutil
import subprocess
from pathlib import Path

import log

CONFIG_DIR = Path.home() / ".config" / "awesome"
RC = CONFIG_DIR / "rc.lua"
SETTINGS = CONFIG_DIR / "kiro-settings.lua"

# Same block as kiro-awesome's rc.lua; inserted after the last beautiful.init() for users whose rc.lua predates it.
HOOK = """
-- kiro-twm-tweak-tool settings (gaps, borders); a missing or broken file changes nothing
local kiro_ok, kiro_settings = pcall(dofile, os.getenv("HOME") .. "/.config/awesome/kiro-settings.lua")
if kiro_ok and type(kiro_settings) == "table" then
    local kiro_beautiful = require("beautiful")
    local kiro_dpi = require("beautiful.xresources").apply_dpi
    if tonumber(kiro_settings.useless_gap) then
        kiro_beautiful.useless_gap = kiro_dpi(kiro_settings.useless_gap)
    end
    if tonumber(kiro_settings.border_width) then
        kiro_beautiful.border_width = kiro_dpi(kiro_settings.border_width)
    end
end
"""

_CHOSEN_RE = re.compile(r"^(local chosen_theme\s*=\s*themes\[)(\d+)(\])", re.M)


def available():
    """Return True when awesome is installed."""
    return shutil.which("awesome") is not None


def _rc_text():
    return RC.read_text(encoding="utf-8")


def _backup():
    shutil.copy2(RC, RC.with_name("rc.lua-bak"))


def themes():
    """Return the theme names in the order of rc.lua's themes list (index 1 = first)."""
    block = re.search(r"local themes = \{(.*?)\}", _rc_text(), re.S)
    return re.findall(r'"([^"]+)"', block.group(1)) if block else []


def chosen_index():
    """Return the 1-based index of the chosen theme, or None."""
    match = _CHOSEN_RE.search(_rc_text())
    return int(match.group(2)) if match else None


def set_theme(index):
    """Point chosen_theme at themes[index], the same line ATT's Themer edits."""
    text = _rc_text()
    new = _CHOSEN_RE.sub(lambda m: f"{m.group(1)}{index}{m.group(3)}", text, count=1)
    if new != text:
        _backup()
        RC.write_text(new, encoding="utf-8")
        log.log_success(f"Theme set to themes[{index}]")


def has_hook():
    """Return True when rc.lua loads kiro-settings.lua."""
    return "kiro-settings.lua" in _rc_text()


def add_hook():
    """Insert the settings hook after the last beautiful.init() line; return True on success."""
    lines = _rc_text().splitlines(keepends=True)
    last = max((i for i, line in enumerate(lines) if line.lstrip().startswith("beautiful.init(")), default=None)
    if last is None:
        log.log_error("No beautiful.init() line found in rc.lua")
        return False
    _backup()
    lines.insert(last + 1, HOOK)
    RC.write_text("".join(lines), encoding="utf-8")
    log.log_success("Settings hook added to rc.lua")
    return True


def _theme_value(theme, key):
    """Return the number a theme sets for key (dpi() stripped), or None."""
    path = CONFIG_DIR / "themes" / theme / "theme.lua"
    if not path.is_file():
        return None
    match = re.search(rf"^theme\.{key}\s*=\s*(?:dpi\()?(\d+)", path.read_text(encoding="utf-8"), re.M)
    return int(match.group(1)) if match else None


def settings(theme):
    """Return (gap, border): the saved values, else the theme's own."""
    saved = SETTINGS.read_text(encoding="utf-8") if SETTINGS.is_file() else ""
    values = []
    for key in ("useless_gap", "border_width"):
        match = re.search(rf"{key}\s*=\s*(\d+)", saved)
        values.append(int(match.group(1)) if match else (_theme_value(theme, key) or 0))
    return tuple(values)


def save_settings(gap, border):
    """Write gap and border width to kiro-settings.lua."""
    SETTINGS.write_text(
        "-- Written by kiro-twm-tweak-tool. Delete this file to use the theme's own values.\n"
        f"return {{\n    useless_gap = {gap},\n    border_width = {border},\n}}\n",
        encoding="utf-8",
    )
    log.log_success(f"Saved {SETTINGS}")


def reset_settings():
    """Remove kiro-settings.lua so the theme's own gap and border apply."""
    SETTINGS.unlink(missing_ok=True)
    log.log_success(f"Removed {SETTINGS}")


def running():
    """Return True when awesome is the running window manager."""
    return subprocess.run(["pgrep", "-x", "awesome"], capture_output=True).returncode == 0


def restart():
    """Restart awesome in place so it reloads rc.lua; return False when awesome-client is missing."""
    if not shutil.which("awesome-client"):
        return False
    # awesome re-executes itself, so the D-Bus call often reports an error even when the restart worked.
    subprocess.Popen(["awesome-client", "awesome.restart()"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True
