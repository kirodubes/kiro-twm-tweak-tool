"""Ctrl+Alt+H for WM configs made before the key existed: show the exact change, write it only on the user's Yes.

The kiro-<wm> packages bind Ctrl+Alt+H since 2026-12-10, but skel is copied once, so older configs never got it.
/etc/X11/xinit/xinitrc.d/90-kiro-twm-key.sh starts `kiro-twm-tweak-tool --offer-key` at login. A key the user
bound to something else is never touched; the one exception is Kiro's own old awesome bind (shrink gaps), which the
kiro-awesome package itself swapped for the tool.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import log
from i18n import _

TOOL = "kiro-twm-tweak-tool"
MARKER_DIR = Path.home() / ".config" / "kiro-twm-tweak-tool"
BACKUP_SUFFIX = ".kiro-bak-ctrl-alt-h"
CONFIG = Path.home() / ".config"

LABELS = {"awesome": "awesome", "bspwm": "bspwm", "chadwm": "chadwm", "dusk": "dusk",
          "herbstluftwm": "herbstluftwm", "i3": "i3", "leftwm": "leftwm", "qtile": "qtile",
          "xmonad": "xmonad"}

PATHS = {
    "awesome": CONFIG / "awesome" / "rc.lua",
    "bspwm": CONFIG / "bspwm" / "sxhkd" / "sxhkdrc",
    "chadwm": CONFIG / "chadwm" / "sxhkd" / "sxhkdrc",
    "dusk": CONFIG / "dusk" / "dusk.cfg",
    "herbstluftwm": CONFIG / "herbstluftwm" / "autostart",
    "i3": CONFIG / "i3" / "config",
    "leftwm": CONFIG / "leftwm" / "sxhkd" / "sxhkdrc",
    "qtile": CONFIG / "qtile" / "config.py",
    "xmonad": CONFIG / "xmonad" / "xmonad.hs",
}

# The WM restarts to load the key (windows stay open); the others pick it up live.
RESTARTS = {"awesome", "dusk", "qtile"}

OK, TAKEN, FREE, KIRO_GAPS = "ok", "taken", "free", "kiro-gaps"

_ALIASES = {"ctrl": "control", "alt": "mod1"}


def _norm(keys):
    return {_ALIASES.get(k, k) for k in (k.strip().strip("\"'").lower() for k in keys) if k}


CTRL_ALT_H = {"control", "mod1", "h"}


# ── sxhkd (bspwm, chadwm, leftwm) ───────────────────────────────────


def _sxhkd_status(text):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.strip() or line[0] in "# \t":
            continue
        parts = [p.strip() for p in line.split("+")]
        last = parts[-1]
        # `ctrl + alt + {h,j}` binds h too
        options = last[1:-1].split(",") if last.startswith("{") and last.endswith("}") else [last]
        if any(_norm(parts[:-1] + [o]) == CTRL_ALT_H for o in options):
            command = next((c for c in lines[i + 1:] if c.strip()), "")
            return OK if TOOL in command else TAKEN
    return FREE


def _sxhkd_add(text):
    block = ["#Kiro TWM Tweak Tool (resolution, wallpaper, theme, gaps, borders)", "ctrl + alt + h", f"    {TOOL}"]
    sep = "" if text.endswith("\n") or not text else "\n"
    return text + sep + "\n" + "\n".join(block) + "\n", [("+", line) for line in block]


# ── i3 ───────────────────────────────────────────────────────────────

_I3_BIND = re.compile(r"^\s*bindsym\s+(?:--\S+\s+)*(\S+)", re.M)


def _i3_status(text):
    for m in _I3_BIND.finditer(text):
        if _norm(m.group(1).split("+")) == CTRL_ALT_H:
            line = text[m.start():text.find("\n", m.start()) if "\n" in text[m.start():] else len(text)]
            return OK if TOOL in line else TAKEN
    return FREE


def _i3_add(text):
    block = ["# kiro-twm-tweak-tool (resolution, wallpaper, theme, gaps)",
             f"bindsym control+mod1+h exec --no-startup-id {TOOL}"]
    sep = "" if text.endswith("\n") or not text else "\n"
    return text + sep + "\n" + "\n".join(block) + "\n", [("+", line) for line in block]


# ── herbstluftwm ─────────────────────────────────────────────────────

_HLWM_BIND = re.compile(r"^\s*(?:hc|herbstclient)\s+keybind\s+(\S+)", re.M)
_HLWM_LINE = f"herbstclient keybind Control-Mod1-h spawn {TOOL}"


def _hlwm_status(text):
    for m in _HLWM_BIND.finditer(text):
        if _norm(m.group(1).split("-")) == CTRL_ALT_H:
            end = text.find("\n", m.start())
            return OK if TOOL in text[m.start():end if end >= 0 else len(text)] else TAKEN
    return FREE


def _hlwm_add(text):
    block = ["# kiro-twm-tweak-tool (resolution, wallpaper, theme, gaps)", _HLWM_LINE]
    lines = text.splitlines(keepends=True)
    # A top-level exec ends the script: lines after it never run.
    at = next((i for i, line in enumerate(lines) if line.startswith("exec ")), len(lines))
    if at == len(lines) and lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    lines[at:at] = ["\n"] + [line + "\n" for line in block]
    return "".join(lines), [("+", line) for line in block]


# ── qtile ────────────────────────────────────────────────────────────

_QTILE_KEY = re.compile(r"Key\(\s*\[([^\]]*)\]\s*,\s*[\"']h[\"']")


def _qtile_status(text):
    for m in _QTILE_KEY.finditer(text):
        if _norm(m.group(1).split(",")) | {"h"} == CTRL_ALT_H and len(m.group(1).split(",")) == 2:
            end = text.find("\n", m.start())
            return OK if TOOL in text[m.start():end if end >= 0 else len(text)] else TAKEN
    return FREE


def _qtile_add(text):
    # qtile reads the module-level `keys` list after config.py has run, so an append at the end counts.
    if not (re.search(r"^keys\s*=", text, re.M) and re.search(r"\bKey\b", text) and re.search(r"\blazy\b", text)):
        return None
    block = ["# kiro-twm-tweak-tool (resolution, wallpaper, theme, gaps)",
             f'keys.append(Key(["control", "mod1"], "h", lazy.spawn("{TOOL}")))']
    sep = "" if text.endswith("\n") or not text else "\n"
    new = text + sep + "\n" + "\n".join(block) + "\n"
    try:
        compile(new, "config.py", "exec")
    except SyntaxError:
        return None
    return new, [("+", line) for line in block]


# ── awesome ──────────────────────────────────────────────────────────

_AWESOME_KEY = re.compile(r"awful\.key\(\s*\{([^}]*)\}\s*,\s*\"h\"")
_AWESOME_DESC = '{description = "Kiro TWM Tweak Tool (gaps, theme, wallpaper, resolution)", group = "Kiro"}'


def _awesome_mods(raw):
    return _norm(m.replace("altkey", "mod1") for m in raw.split(","))


def _awesome_line(text, m):
    start = text.rfind("\n", 0, m.start()) + 1
    end = text.find("\n", m.start())
    return start, end if end >= 0 else len(text)


def _awesome_status(text):
    for m in _AWESOME_KEY.finditer(text):
        if _awesome_mods(m.group(1)) == {"control", "mod1"}:
            start, end = _awesome_line(text, m)
            line = text[start:end]
            if TOOL in line:
                return OK
            if "useless_gaps_resize(-1)" in line:
                return KIRO_GAPS
            return TAKEN
    return FREE


def _awesome_add(text):
    if not (re.search(r"^local\s+gears\b", text, re.M) and re.search(r"^local\s+awful\b", text, re.M)):
        return None
    block = ["-- kiro-twm-tweak-tool: Ctrl+Alt+H (resolution, wallpaper, theme, gaps)",
             "root.keys(gears.table.join(root.keys(),",
             f'    awful.key({{ "Mod1", "Control" }}, "h", function () awful.spawn("{TOOL}") end,',
             f"              {_AWESOME_DESC})))"]
    sep = "" if text.endswith("\n") or not text else "\n"
    return text + sep + "\n" + "\n".join(block) + "\n", [("+", line) for line in block]


def _awesome_swap(text):
    """Swap Kiro's old shrink-gaps bind for the tool, as kiro-awesome did on 2026-12-10."""
    m = next(m for m in _AWESOME_KEY.finditer(text) if _awesome_mods(m.group(1)) == {"control", "mod1"})
    start, end = _awesome_line(text, m)
    old = [text[start:end]]
    new = [old[0].replace("lain.util.useless_gaps_resize(-1)", f'awful.spawn("{TOOL}")')]
    nxt_end = text.find("\n", end + 1)
    nxt = text[end + 1:nxt_end if nxt_end >= 0 else len(text)]
    desc = re.search(r"\{\s*description\s*=[^}]*\}", nxt)
    if desc:
        old.append(nxt)
        new.append(nxt[:desc.start()] + _AWESOME_DESC + nxt[desc.end():])
        end = nxt_end if nxt_end >= 0 else len(text)
    shown = [("-", line) for line in old] + [("+", line) for line in new]
    return text[:start] + "\n".join(new) + text[end:], shown


# ── dusk ─────────────────────────────────────────────────────────────

_DUSK_KEY = re.compile(r'\{\s*modifier\s*=\s*"([^"]+)"\s*,\s*key\s*=\s*"h"[^}]*?argument\s*=\s*"([^"]*)"')


def _dusk_status(text):
    for m in _DUSK_KEY.finditer(text):
        if _norm(m.group(1).split("+")) | {"h"} == CTRL_ALT_H and len(m.group(1).split("+")) == 2:
            cmd = re.search(r'name\s*=\s*"' + re.escape(m.group(2)) + r'"\s*,\s*command\s*=\s*\[([^\]]*)\]', text)
            return OK if TOOL in m.group(2) or (cmd and TOOL in cmd.group(1)) else TAKEN
    return FREE


def _dusk_first_entry(lines, header, entry):
    head = next((i for i, line in enumerate(lines) if re.match(header, line)), None)
    if head is None:
        return None
    return next((i for i in range(head + 1, len(lines)) if re.match(entry, lines[i])), None)


def _dusk_add(text):
    # libconfig lists: insert in front of the first entry, ending in a comma, so the list stays valid.
    lines = text.splitlines(keepends=True)
    key_at = _dusk_first_entry(lines, r"^keybindings\s*=\s*\(", r"^\s*\{\s*modifier\s*=")
    if key_at is None:
        return None
    key_line = '  { modifier = "Ctrl+Alt", key = "h", function = "spawn", argument = "twmtweak" },  # kiro-twm-tweak-tool'
    shown = []
    if not re.search(r'name\s*=\s*"twmtweak"', text):
        cmd_at = _dusk_first_entry(lines, r"^commands\s*=\s*\(", r"^\s*\{\s*name\s*=")
        if cmd_at is None:
            return None
        cmd_line = f'  {{ name = "twmtweak", command = [ "{TOOL}" ] }},'
        lines.insert(cmd_at, cmd_line + "\n")
        shown.append(("+", cmd_line))
        key_at += 1
    lines.insert(key_at, key_line + "\n")
    shown.append(("+", key_line))
    return "".join(lines), shown


# ── xmonad ───────────────────────────────────────────────────────────
# kiro-xmonad ships the key; xmonad.hs is Haskell that the user compiles, so this tool never writes it: a config
# without the key counts as the user's own choice and is never asked about.

def _xmonad_status(text):
    return OK if re.search(rf'"C-M1-h",\s*spawn\s+"{TOOL}"', text) else TAKEN


def _xmonad_add(_text):
    return None


# ── plan / write ─────────────────────────────────────────────────────

_FORMATS = {
    "awesome": (_awesome_status, _awesome_add),
    "bspwm": (_sxhkd_status, _sxhkd_add),
    "chadwm": (_sxhkd_status, _sxhkd_add),
    "dusk": (_dusk_status, _dusk_add),
    "herbstluftwm": (_hlwm_status, _hlwm_add),
    "i3": (_i3_status, _i3_add),
    "leftwm": (_sxhkd_status, _sxhkd_add),
    "qtile": (_qtile_status, _qtile_add),
    "xmonad": (_xmonad_status, _xmonad_add),
}


def status(wm, text):
    """Return OK (Ctrl+Alt+H opens the tool), FREE, TAKEN (the user's own bind) or KIRO_GAPS (old awesome)."""
    return _FORMATS[wm][0](text)


def change(wm, text):
    """Return (new_text, shown_lines) that add the key, or None when there is nothing safe to do."""
    state = status(wm, text)
    if state == FREE:
        return _FORMATS[wm][1](text)
    if state == KIRO_GAPS:
        return _awesome_swap(text)
    return None


def marker(wm):
    """Return the file that records the user's answer for this WM."""
    return MARKER_DIR / f"ctrl-alt-h-{wm}.asked"


def remember(wm, answer):
    """Write the user's answer, so the question is never asked again for this WM."""
    MARKER_DIR.mkdir(parents=True, exist_ok=True)
    marker(wm).write_text(answer + "\n", encoding="utf-8")


def plan(wm):
    """Return (path, new_text, shown_lines, state) to offer, or None."""
    path = PATHS.get(wm)
    if not path or marker(wm).exists() or not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    result = change(wm, text)
    if result is None:
        return None
    return path, result[0], result[1], status(wm, text)


def write(path, new_text):
    """Back up the file next to it, then replace it atomically; return the backup path."""
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    shutil.copy2(path, backup)
    tmp = path.with_name(path.name + ".kiro-tmp")
    tmp.write_text(new_text, encoding="utf-8")
    os.chmod(tmp, path.stat().st_mode)
    os.replace(tmp, path)
    log.log_success(f"Ctrl+Alt+H added to {path} (backup {backup})")
    return backup


def apply_live(wm):
    """Make the new key work in the running session."""
    import wm_awesome
    import wm_dusk
    import wm_qtile

    def run(*cmd):
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if wm in ("bspwm", "chadwm", "leftwm"):
        run("pkill", "-USR1", "-x", "sxhkd")
    elif wm == "i3":
        run("i3-msg", "reload")
    elif wm == "herbstluftwm":
        run(*_HLWM_LINE.split())
    elif wm == "awesome":
        wm_awesome.restart()
    elif wm == "qtile":
        wm_qtile.restart()
    elif wm == "dusk":
        wm_dusk.restart()


# ── dialog ───────────────────────────────────────────────────────────


def _home(path):
    return "~/" + str(path.relative_to(Path.home())) if path.is_relative_to(Path.home()) else str(path)


def main():
    """Run at login: offer Ctrl+Alt+H once when the running WM's config lacks it; return an exit code."""
    import gui

    wm = gui.detect_wm()
    offer = plan(wm) if wm else None
    if offer is None:
        log.log_info(f"Ctrl+Alt+H: nothing to offer ({wm or 'no Kiro X11 WM'})")
        return 0

    from gi.repository import Gio, Gtk

    path, new_text, shown, state = offer
    label = LABELS[wm]
    app = Gtk.Application(application_id="be.kiroproject.TwmTweakTool.Key", flags=Gio.ApplicationFlags.NON_UNIQUE)

    def build(application):
        window = Gtk.ApplicationWindow(application=application, title="Kiro TWM Tweak Tool")
        window.set_default_size(760, -1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(18)

        title = Gtk.Label(xalign=0)
        title.set_markup("<b>" + _("Open Kiro TWM Tweak Tool with Ctrl + Alt + H?") + "</b>")
        box.append(title)

        intro = Gtk.Label(xalign=0, wrap=True)
        intro.set_text(_("Your {wm} configuration was made before Ctrl + Alt + H opened Kiro TWM Tweak Tool. "
                         "With your permission, the change below is written into your .config folder, in this "
                         "file:").format(wm=label))
        box.append(intro)

        file_label = Gtk.Label(xalign=0)
        file_label.set_markup("<tt><b>" + _home(path) + "</b></tt>")
        box.append(file_label)

        code = Gtk.TextView(editable=False, cursor_visible=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        code.set_top_margin(8)
        code.set_bottom_margin(8)
        code.set_left_margin(8)
        code.set_right_margin(8)
        # Shown without the indentation the lines share, so long awesome lines fit; the file keeps it.
        indent = min(len(line) - len(line.lstrip()) for _sign, line in shown)
        code.get_buffer().set_text("\n".join(f"{sign} {line[indent:]}" for sign, line in shown))
        frame = Gtk.Frame()
        frame.set_child(code)
        box.append(frame)

        legend = _("Lines with + are added.") if state != KIRO_GAPS else _(
            "The lines with - are replaced by the lines with +.")
        notes = [legend]
        if state == KIRO_GAPS:
            notes.append(_("Today Ctrl + Alt + H shrinks the gap between windows. It will open the tool instead, "
                           "as in the current Kiro awesome; Ctrl + Alt + J still grows the gap."))
        notes.append(_("A copy of the file is kept as {backup}. Nothing is written if you choose No.").format(
            backup=_home(path) + BACKUP_SUFFIX))
        if wm in RESTARTS:
            notes.append(_("{wm} restarts to load the key; your windows stay open.").format(wm=label))
        note = Gtk.Label(xalign=0, wrap=True)
        note.set_text("\n".join(notes))
        box.append(note)

        result = Gtk.Label(xalign=0, wrap=True)
        box.append(result)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, halign=Gtk.Align.END)
        later = Gtk.Button(label=_("Ask me later"))
        never = Gtk.Button(label=_("No, don't ask again"))
        yes = Gtk.Button(label=_("Yes, add the key"))
        yes.add_css_class("suggested-action")
        close = Gtk.Button(label=_("Close"), visible=False)
        for button in (later, never, yes, close):
            buttons.append(button)
        box.append(buttons)

        def on_later(_button):
            log.log_info(f"Ctrl+Alt+H for {wm}: ask later")
            window.close()

        def on_never(_button):
            remember(wm, "no")
            log.log_info(f"Ctrl+Alt+H for {wm}: declined, not asked again")
            window.close()

        def on_yes(_button):
            try:
                write(path, new_text)
            except OSError as error:
                log.log_error(f"Ctrl+Alt+H for {wm}: {error}")
                result.set_text(_("The file could not be changed: {error}").format(error=error))
                return
            remember(wm, "yes")
            result.set_markup("<b>" + _("Done. Ctrl + Alt + H now opens Kiro TWM Tweak Tool.") + "</b>")
            for button in (later, never, yes):
                button.set_visible(False)
            close.set_visible(True)

            def reloaded(_result):
                if wm in RESTARTS:
                    gui._remap_after_wm_restart(window)

            gui.run_bg(apply_live, wm, done=reloaded)

        later.connect("clicked", on_later)
        never.connect("clicked", on_never)
        yes.connect("clicked", on_yes)
        close.connect("clicked", lambda _button: window.close())

        window.set_child(box)
        window.present()
        # Focus on the harmless choice: Enter must never write.
        later.grab_focus()

    app.connect("activate", build)
    return app.run([])
