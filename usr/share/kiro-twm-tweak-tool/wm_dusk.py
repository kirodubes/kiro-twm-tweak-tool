"""dusk: colour theme, gaps and border in the user's ~/.config/dusk/dusk.cfg, then an in-place restart.

dusk reads dusk.cfg (libconfig) at start and at every restart, so nothing is compiled. libconfig refuses a setting
defined twice, so the tool edits the values in place (the rest of each line and every comment stay) instead of
adding an override file.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import log

CONFIG = Path.home() / ".config" / "dusk" / "dusk.cfg"
SKEL = Path("/etc/skel/.config/dusk/dusk.cfg")

GAP_KEYS = ("ih", "iv", "oh", "ov")

# Each theme is a small palette mapped onto dusk's 13 colour schemes the way the shipped Kiro colours are.
# Keys: bg, bg_alt, bg_dark, fg, fg_dim, accent (focus), accent2 (scratchpads), sel_fg (text on accent),
# urgent, marked.
THEMES = {
    "Kiro": ("#0F172A", "#1E293B", "#020617", "#D6E4F0", "#8DA2B5", "#0195F7", "#0245B7", "#FFFFFF", "#E0483D",
             "#2FC328"),
    "Catppuccin": ("#1E1E2E", "#313244", "#11111B", "#CDD6F4", "#7F849C", "#89B4FA", "#CBA6F7", "#1E1E2E",
                   "#F38BA8", "#A6E3A1"),
    "Dracula": ("#282A36", "#44475A", "#191A21", "#F8F8F2", "#6272A4", "#BD93F9", "#FF79C6", "#282A36", "#FF5555",
                "#50FA7B"),
    "Gruvbox": ("#282828", "#3C3836", "#1D2021", "#EBDBB2", "#928374", "#D79921", "#458588", "#282828", "#CC241D",
                "#98971A"),
    "Nord": ("#2E3440", "#3B4252", "#242933", "#ECEFF4", "#616E88", "#88C0D0", "#5E81AC", "#2E3440", "#BF616A",
             "#A3BE8C"),
    "One Dark": ("#282C34", "#3E4451", "#1E2127", "#ABB2BF", "#5C6370", "#61AFEF", "#C678DD", "#282C34", "#E06C75",
                 "#98C379"),
    "Tokyo Night": ("#1A1B26", "#292E42", "#16161E", "#C0CAF5", "#565F89", "#7AA2F7", "#BB9AF7", "#1A1B26",
                    "#F7768E", "#9ECE6A"),
}
_KEYS = ("bg", "bg_alt", "bg_dark", "fg", "fg_dim", "accent", "accent2", "sel_fg", "urgent", "marked")

# scheme: (fg, bg, border) as palette keys
_SCHEMES = {
    "SchemeNorm": ("fg", "bg", "bg"),
    "SchemeTitleNorm": ("fg", "bg", "bg_alt"),
    "SchemeTitleSel": ("sel_fg", "accent", "accent"),
    "SchemeScratchNorm": ("fg", "bg", "bg_alt"),
    "SchemeScratchSel": ("sel_fg", "accent2", "accent2"),
    "SchemeHidNorm": ("fg_dim", "bg", "bg_dark"),
    "SchemeHidSel": ("fg", "accent2", "bg_dark"),
    "SchemeUrg": ("sel_fg", "urgent", "urgent"),
    "SchemeMarked": ("bg", "marked", "marked"),
    "SchemeWsNorm": ("fg_dim", "bg", "bg_dark"),
    "SchemeWsVisible": ("fg", "bg_alt", "bg_dark"),
    "SchemeWsSel": ("sel_fg", "accent", "bg_dark"),
    "SchemeWsOcc": ("accent", "bg", "bg_dark"),
}

_COLOR = r'"(#[0-9A-Fa-f]{6})"'
_SCHEME_RE = re.compile(
    rf"^(\s*(Scheme\w+)\s*=\s*\{{\s*fg\s*=\s*){_COLOR}(\s*,\s*bg\s*=\s*){_COLOR}(\s*,\s*border\s*=\s*){_COLOR}", re.M
)
_BORDER_RE = re.compile(r"^(borderpx\s*=\s*)(\d+)(\s*;)", re.M)


def _gap_re(key):
    return re.compile(rf"^(\s+{key}\s*=\s*)(\d+)(\s*;)", re.M)


def available():
    """Return True when dusk is installed."""
    return shutil.which("dusk") is not None


def ready():
    """Return True when the user's dusk.cfg is there to edit."""
    return CONFIG.is_file()


def _group(text, name):
    """Return (start, end) of the top-level `name:` group, up to its closing brace at column 0."""
    m = re.search(rf"^{name}\s*:\s*\n?\{{", text, re.M)
    if not m:
        return None
    end = re.compile(r"^\}", re.M).search(text, m.end())
    return (m.start(), end.end() if end else len(text))


def _sub_in_group(text, name, pattern, repl):
    span = _group(text, name)
    if not span:
        return text
    start, end = span
    return text[:start] + pattern.sub(repl, text[start:end]) + text[end:]


def theme(text):
    """Return the theme name whose colours the colors group matches, or None (custom colours)."""
    span = _group(text, "colors")
    if not span:
        return None
    found = {m.group(2): (m.group(3).upper(), m.group(5).upper(), m.group(7).upper())
             for m in _SCHEME_RE.finditer(text[span[0]:span[1]])}
    for name, palette in THEMES.items():
        colors = dict(zip(_KEYS, palette))
        if all(found.get(s) == tuple(colors[k] for k in keys) for s, keys in _SCHEMES.items()):
            return name
    return None


def values(text):
    """Return (gap, border) as the text sets them (gap = gaps.ih)."""
    span = _group(text, "gaps")
    gap = _gap_re("ih").search(text, *span) if span else None
    border = _BORDER_RE.search(text)
    return (int(gap.group(2)) if gap else 5, int(border.group(2)) if border else 2)


def read():
    """Return (theme or None, gap, border) from the user's dusk.cfg."""
    text = CONFIG.read_text(encoding="utf-8")
    return (theme(text), *values(text))


def defaults():
    """Return (theme or None, gap, border) as the packaged dusk.cfg ships them."""
    if not SKEL.is_file():
        return ("Kiro", 5, 2)
    text = SKEL.read_text(encoding="utf-8")
    return (theme(text), *values(text))


def set_values(text, name, gap, border):
    """Return text with the theme's colours (name None = keep), the four gaps and borderpx; comments are kept."""
    text = _BORDER_RE.sub(lambda m: f"{m.group(1)}{border}{m.group(3)}", text, count=1)
    for key in GAP_KEYS:
        text = _sub_in_group(text, "gaps", _gap_re(key), lambda m: f"{m.group(1)}{gap}{m.group(3)}")
    if name in THEMES:
        colors = dict(zip(_KEYS, THEMES[name]))

        def repl(m):
            keys = _SCHEMES.get(m.group(2))
            if not keys:
                return m.group(0)
            fg, bg, border_col = (colors[k] for k in keys)
            return f'{m.group(1)}"{fg}"{m.group(4)}"{bg}"{m.group(6)}"{border_col}"'

        text = _sub_in_group(text, "colors", _SCHEME_RE, repl)
    return text


def write(name, gap, border):
    """Write theme colours, gaps and border to the user's dusk.cfg (one-time .kiro-bak, atomic replace)."""
    text = CONFIG.read_text(encoding="utf-8")
    new = set_values(text, name, gap, border)
    if new == text:
        return
    bak = CONFIG.with_name(CONFIG.name + ".kiro-bak")
    if not bak.exists():
        shutil.copy2(CONFIG, bak)
    tmp = CONFIG.with_name(CONFIG.name + ".twm-tmp")
    tmp.write_text(new, encoding="utf-8")
    os.replace(tmp, CONFIG)
    log.log_success(f"dusk.cfg: theme {name or 'custom'}, gap {gap}, border {border}")


def running():
    """Return True when dusk is the running window manager."""
    return subprocess.run(["pgrep", "-x", "dusk"], capture_output=True).returncode == 0


def restart():
    """Restart dusk in place (it re-reads dusk.cfg; windows and workspaces stay); False when duskc fails."""
    if not shutil.which("duskc"):
        return False
    if subprocess.run(["duskc", "run_command", "restart"], capture_output=True).returncode != 0:
        return False
    # The restarted bar stays away until the status script's next xsetroot (every 30 s; Q, 2026-12-19: 3 of 4
    # restarts). Send the current status text again in the background, so the bar draws at once without the
    # caller (a GUI callback) waiting.
    subprocess.Popen(["sh", "-c", "sleep 1.5; n=$(xprop -root WM_NAME | sed -n 's/^[^\"]*\"\\(.*\\)\"$/\\1/p'); "
                      "xsetroot -name \"${n:- }\""], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True
