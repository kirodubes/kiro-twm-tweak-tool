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
# In leftwm-theme's list for this leftwm, but their repositories are gone: installing asks for a GitHub login and
# fails (tests/vm_leftwm_themes.py, 2026-12-13). Left out so nobody gets an error for picking them.
UNAVAILABLE = ("Blood-Moon", "Epitaph")
# Their bars need packages leftwm-theme does not install (tests/vm_leftwm_themes.py, 2026-12-13: without them the
# theme comes up with Kiro's bar). Not in the free list (Erik); Kiro TWM Tweak Tool Premium offers them and installs
# what they need.
NEEDS = {"Serika": ("eww",), "Zexanima": ("conky", "picom")}

_BORDER_RE = re.compile(r"^(\s*border_width\s*:\s*)(\d+)(\s*,)", re.M)
# margin is [all], [vertical, horizontal] or [top, right, bottom, left] (community themes), or a bare number.
_MARGIN_RE = re.compile(r"^(\s*margin\s*:\s*)(\[[\d\s,]+\]|\d+)(\s*,)", re.M)
# `leftwm-theme update` prints one "  <repo>/<Name>: <description>" line per theme this leftwm can use.
# The previous theme's down script, linked by each theme's up (leftwm theme convention).
DOWN_LINK = Path("/tmp/leftwm-theme-down")
# `eww daemon` / `eww open-many …` at the start of a line, without -c.
_EWW_RE = re.compile(r"^(\s*)eww (?!-c)", re.M)
_UP_TOML_RE = re.compile(r"(LoadTheme\s+\S*?)theme\.toml")
# Pre-0.5 themes write commands into $XDG_RUNTIME_DIR/leftwm/commands.pipe, which leftwm 0.5 no longer reads.
_PIPE_RE = re.compile(r"""echo\s+(["'])(.+?)\1\s*>>?\s*\S*commands\.pipe""")
_CATALOGUE_RE = re.compile(r"^\s*(?:Current:\s*)?([\w.-]+)/([^:]+):", re.M)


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
    gap = int(re.search(r"\d+", margin.group(2)).group()) if margin else 4
    return (gap, int(border.group(2)) if border else 2)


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
    # Only a new gap rewrites the margin: a theme's own uneven margin ([8, 8, 9, 9]) stays as long as it is kept.
    if values(text)[0] != gap:
        text = _MARGIN_RE.sub(lambda m: m.group(1) + re.sub(r"\d+", str(gap), m.group(2)) + m.group(3), text, count=1)
    return _BORDER_RE.sub(lambda m: f"{m.group(1)}{border}{m.group(3)}", text, count=1)


def _runnable(folder):
    # Some community themes (Ocean-night) commit up and down as 100644: leftwm then refuses the theme ("Theme loading
    # failed: Permission denied"), so its up script never starts polybar. Fixed at every switch, so themes installed
    # before this fix are repaired too.
    for path in (folder / "up", folder / "down", *(folder / "scripts").glob("*")):
        if path.is_file() and not os.access(path, os.X_OK):
            path.chmod(path.stat().st_mode | 0o111)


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
    _runnable(THEMES / name)
    _up_on_ron(THEMES / name)
    _eww_own_config(THEMES / name)
    _leftwm_command(THEMES / name)
    moved = current() != name
    if moved:
        _stop_current()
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


def parse_catalogue(text):
    """Return the theme names in `leftwm-theme update` output, without the local ones."""
    return sorted({name.strip() for repo, name in _CATALOGUE_RE.findall(text) if repo != "LOCAL"}, key=str.lower)


def catalogue_all():
    """Fetch the theme list (network): every theme this leftwm can use that installs, or [] when that fails."""
    result = subprocess.run(["leftwm-theme", "update"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        log.log_error(f"leftwm-theme update: {(result.stdout + result.stderr).strip()}")
        return []
    return [name for name in parse_catalogue(result.stdout) if name not in UNAVAILABLE]


def catalogue():
    """Return the themes the More themes list offers: those that work with what Kiro installs (no NEEDS)."""
    return [name for name in catalogue_all() if name not in NEEDS]


def up_loads_ron(text):
    """Return an up script that loads theme.ron where it loaded theme.toml."""
    return _UP_TOML_RE.sub(r"\1theme.ron", text)


def _stop_current():
    # Themes stop the previous theme through /tmp/leftwm-theme-down, a link the previous up left behind: when that
    # theme was removed since, the link dangles and its bars keep running next to the new ones (2026-12-13: kiro's
    # and Ocean-night's polybar under Serika's eww bar). So run the current theme's own down here and drop the link.
    old = current()
    down = THEMES / old / "down" if old else None
    if down and down.is_file() and os.access(down, os.X_OK):
        subprocess.run([str(down)], capture_output=True, timeout=20)
    DOWN_LINK.unlink(missing_ok=True)


def _eww_own_config(folder):
    # Serika keeps its eww configuration in the theme's eww/ folder but its up starts `eww daemon` without -c (eww then
    # looks in ~/.config/eww and opens nothing), and its down runs `eww kill` without -c (the daemon kept running under
    # every next theme). Both scripts get -c "$SCRIPTPATH/eww".
    if not (folder / "eww").is_dir():
        return
    for script in (folder / "up", folder / "down"):
        if not script.is_file():
            continue
        text = script.read_text(encoding="utf-8")
        new = _EWW_RE.sub(lambda m: m.group(1) + 'eww -c "$SCRIPTPATH/eww" ', text)
        if new != text:
            script.write_text(new, encoding="utf-8")
            log.log_info(f"leftwm theme {folder.name}: {script.name} uses the theme's own eww folder")


def pipe_to_command(text):
    """Return a theme script that sends its commands with `leftwm command` where it wrote them to commands.pipe."""
    return _PIPE_RE.sub(lambda m: f'leftwm command {m.group(1)}{m.group(2)}{m.group(1)}', text)


def _leftwm_command(folder):
    # Ocean-night's up sends LoadTheme to commands.pipe: leftwm 0.5 listens on command-<n>.pipe, so the theme's
    # colours never loaded and the border stayed leftwm's default red (2026-12-13). Its down's UnloadTheme too.
    for script in (folder / "up", folder / "down"):
        if not script.is_file():
            continue
        text = script.read_text(encoding="utf-8")
        if pipe_to_command(text) != text:
            script.write_text(pipe_to_command(text), encoding="utf-8")
            log.log_info(f"leftwm theme {folder.name}: {script.name} uses leftwm command")


def _up_on_ron(folder):
    # A theme with a theme.ron must load it from its up script: Ascent's up loads the theme.toml we convert from (our
    # gap and border would never load), Serika's loads a theme.toml it does not even ship (leftwm then keeps the old
    # theme's bars). Fixed at every switch, so themes installed before this fix are repaired too.
    up = folder / "up"
    if not (folder / "theme.ron").is_file() or not up.is_file():
        return
    text = up.read_text(encoding="utf-8")
    if up_loads_ron(text) != text:
        up.write_text(up_loads_ron(text), encoding="utf-8")
        log.log_info(f"leftwm theme {folder.name}: up now loads theme.ron")


def _migrate(name):
    # Older community themes (Ascent) ship only theme.toml: convert it with leftwm-theme.
    folder = THEMES / name
    if not (folder / "theme.ron").is_file() and (folder / "theme.toml").is_file():
        _theme_tool("migrate", str(folder / "theme.toml"))
    _up_on_ron(folder)


def install(name):
    """Install name with leftwm-theme (theme.toml converted); return True when its folder with a theme.ron is there."""
    _theme_tool("install", name)
    if (THEMES / name).is_dir():
        _migrate(name)
    return name in themes()


def uninstall(name):
    """Remove a theme leftwm-theme installed; return True when its folder is gone."""
    if name in PROTECTED:
        return False
    if DOWN_LINK.is_symlink() and Path(os.readlink(DOWN_LINK)).parent.name == name:
        DOWN_LINK.unlink(missing_ok=True)
    _theme_tool("uninstall", name, "--noconfirm")
    return name not in themes()


def soft_reload():
    """Restart leftwm in place so the new theme's up script runs; return True on success."""
    return subprocess.run(["leftwm", "command", "SoftReload"], capture_output=True).returncode == 0
