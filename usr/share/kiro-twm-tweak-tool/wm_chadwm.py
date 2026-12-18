"""chadwm: colour theme, gaps and border in the user's config.def.h, bar colours in bar.sh; rebuild, install, restart.

The ohmychadwm-tweak-tool way: edit the user's own copy, compile as the user, install the binary through the one
pkexec helper (twm_root.py) to /usr/local/bin/chadwm, restart with Super+Shift+R (the run.sh loop relaunches it).
/usr/local/bin/chadwm is the user's own build only; kiro-chadwm ships /usr/bin/chadwm (its post_install no longer
puts a copy there, 2026-12-18), so the first Apply makes the /usr/local/bin copy that then shadows it on PATH.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import log

CHADWM_DIR = Path.home() / ".config" / "chadwm"
SRC = CHADWM_DIR / "chadwm"
CONFIG = SRC / "config.def.h"
BAR = CHADWM_DIR / "scripts" / "bar.sh"
BAR_THEMES = CHADWM_DIR / "scripts" / "bar_themes"
BUILT = SRC / "chadwm"
ROOT_HELPER = Path(__file__).resolve().parent / "twm_root.py"

GAP_KEYS = ("gappih", "gappiv", "gappoh", "gappov")
_INCLUDE_RE = re.compile(r'^(\s*)(//\s*)?#include\s+"themes/([^"/]+)\.h"')
_BAR_RE = re.compile(r"^(\s*\.\s+\S*/bar_themes/)([\w.-]+)(\s*)$", re.M)


def _value_re(key):
    return re.compile(rf"^(\s*static const unsigned int\s+{key}\s*=\s*)(\d+)(\s*;)", re.M)


def available():
    """Return True when chadwm is installed."""
    return shutil.which("chadwm") is not None


def ready():
    """Return True when the user's chadwm tree is there to edit and compile."""
    return CONFIG.is_file() and BAR.is_file()


def themes():
    """Return the colour theme names in the user's chadwm/themes folder."""
    return sorted(p.stem for p in (SRC / "themes").glob("*.h"))


def bar_themes():
    """Return the bar colour theme names in scripts/bar_themes."""
    return sorted(p.name for p in BAR_THEMES.iterdir() if p.is_file()) if BAR_THEMES.is_dir() else []


def _config():
    return CONFIG.read_text(encoding="utf-8")


def active_theme(text=None):
    """Return the name of the uncommented theme include, or None."""
    for line in (text if text is not None else _config()).splitlines():
        m = _INCLUDE_RE.match(line)
        if m and not m.group(2):
            return m.group(3)
    return None


def set_theme(text, name):
    """Return text with exactly one theme include active: the one called name (ohmychadwm-tweak-tool logic)."""
    lines = text.splitlines(keepends=True)
    seen = False
    last = -1
    for i, line in enumerate(lines):
        m = _INCLUDE_RE.match(line)
        if not m:
            continue
        last = i
        indent, _comment, stem = m.groups()
        eol = "\n" if line.endswith("\n") else ""
        lines[i] = f'{indent}{"" if stem == name else "//"}#include "themes/{stem}.h"{eol}'
        seen = seen or stem == name
    if not seen:
        if last < 0:
            raise ValueError("no theme #include lines found in config.def.h")
        lines.insert(last + 1, f'#include "themes/{name}.h"\n')
    return "".join(lines)


def values(text=None):
    """Return (gap, border) as config.def.h sets them (gap = gappih)."""
    text = text if text is not None else _config()
    gap = _value_re("gappih").search(text)
    border = _value_re("borderpx").search(text)
    return (int(gap.group(2)) if gap else 10, int(border.group(2)) if border else 2)


def set_values(text, gap, border):
    """Return text with borderpx and the four gaps set; the rest of each line is kept."""
    for key, value in [("borderpx", border)] + [(k, gap) for k in GAP_KEYS]:
        text = _value_re(key).sub(lambda m, v=value: f"{m.group(1)}{v}{m.group(3)}", text, count=1)
    return text


def bar_theme():
    """Return the bar theme bar.sh loads, or None."""
    m = _BAR_RE.search(BAR.read_text(encoding="utf-8"))
    return m.group(2) if m else None


def _backup_once(path):
    bak = path.with_name(path.name + ".kiro-bak")
    if not bak.exists():
        shutil.copy2(path, bak)


def write(theme, bar, gap, border):
    """Write the theme include, gaps and border to config.def.h and the bar theme to bar.sh."""
    text = _config()
    new = set_values(set_theme(text, theme), gap, border)
    if new != text:
        _backup_once(CONFIG)
        CONFIG.write_text(new, encoding="utf-8")
    bar_text = BAR.read_text(encoding="utf-8")
    new_bar = _BAR_RE.sub(lambda m: f"{m.group(1)}{bar}{m.group(3)}", bar_text, count=1)
    if new_bar != bar_text:
        _backup_once(BAR)
        BAR.write_text(new_bar, encoding="utf-8")
    log.log_success(f"chadwm config: theme {theme}, bar {bar}, gap {gap}, border {border}")


def _make(*args):
    proc = subprocess.run(["make", *args], cwd=SRC, capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def compile_wm():
    """Compile chadwm as the user; return (ok, message). config.h is only regenerated when missing, so clean first."""
    _make("clean")
    rc, out = _make()
    if rc != 0:
        _make("clean")
        return False, out[-1500:]
    return True, ""


def _root(*args):
    proc = subprocess.run(["pkexec", sys.executable, str(ROOT_HELPER), *args], capture_output=True, text=True)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def install():
    """Install the built binary to /usr/local/bin/chadwm (one password prompt), then clean; return (ok, message)."""
    ok, msg = _root("--install-chadwm", str(BUILT))
    clean()
    return ok, msg


def clean():
    """Remove the build output from the user's chadwm folder."""
    _make("clean")


def running():
    """Return True when chadwm is the running window manager."""
    return subprocess.run(["pgrep", "-x", "chadwm"], capture_output=True).returncode == 0


RUN_SH = CHADWM_DIR / "scripts" / "run.sh"
_RUN_LINE = re.compile(r"^\s*run\s+([^#\n]+?)\s*(?:#.*)?$", re.M)


def _program(command):
    return Path(command.split()[0]).name[:15]


def _running(name):
    return subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0


def _tray_programs():
    """Return the commands of run.sh's switched-on `run` lines whose program runs now (snixembed first)."""
    try:
        text = RUN_SH.read_text(encoding="utf-8")
    except OSError:
        return []
    commands = [cmd for cmd in _RUN_LINE.findall(text) if "xrandr" not in cmd and _running(_program(cmd))]
    # run.sh starts snixembed on its own line (not `run`); volctl's tray icon needs it, so it comes back first
    if _running("snixembed"):
        commands.insert(0, "snixembed --fork")
    return commands


def _start_again(commands):
    # a chadwm restart takes its tray down and nm-applet and the like quit with it (kirotux-awesome VM, 2026-12-14):
    # start again what ran before and is gone now; run.sh only starts them at login
    # Two passes: some quit only after the first look (KiroTux chadwm respin on Q, 2026-12-18: nm-applet, the volume
    # icon's snixembed and Variety were gone after a look); each pass starts only what isn't running.
    import time  # noqa: PLC0415
    for wait in (3, 7):
        time.sleep(wait)
        for cmd in commands:
            if _program(cmd) == "variety":
                _start_variety_again()
            elif not _running(_program(cmd)):
                subprocess.Popen(["setsid", "-f", "sh", "-c", cmd], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                log.log_info(f"chadwm restart: started {cmd} again")


def _start_variety_again():
    # Plain `variety`, never run.sh's old `variety -n`: -n shows the next picture, so after a look's rebuild a random
    # download covered the look's wallpaper (KiroTux chadwm test round, 2026-12-18). A look may be restarting Variety
    # for its tray icon at this moment (Premium, same lock): wait for that, then start it only when it isn't running.
    lock = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / f"kiro-variety-restart-{os.getuid()}.lock"
    script = (f"exec 9>'{lock}'; flock -w 30 9; "
              "pgrep -f '^/usr/bin/python.* /usr/bin/variety' >/dev/null || setsid -f variety 9>&- >/dev/null 2>&1 </dev/null")
    subprocess.Popen(["setsid", "-f", "sh", "-c", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     stdin=subprocess.DEVNULL)
    log.log_info("chadwm restart: Variety started again (without -n)")


def restart():
    """Restart chadwm (Super+Shift+R; the run.sh loop relaunches the binary) and the bar; False without xdotool."""
    if not shutil.which("xdotool"):
        return False
    tray = _tray_programs()
    subprocess.run(["xdotool", "key", "--clearmodifiers", "super+shift+r"])
    subprocess.run(["pkill", "-x", "bar.sh"])
    # Detached, so it outlives this tool, but tied to X: `xprop -spy` returns when the X session ends, and the bar
    # with it (without that, the loop kept running after logout).
    watch = f'"{BAR}" & bar=$!; xprop -root -spy >/dev/null 2>&1; kill "$bar" 2>/dev/null'
    subprocess.Popen(["setsid", "-f", "sh", "-c", watch], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _start_again(tray)
    return True
