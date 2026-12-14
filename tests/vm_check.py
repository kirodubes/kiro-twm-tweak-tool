"""Inside a nested test session: change one WM's settings through the tool's modules, check the running WM, undo.

Called by vm-nested-test.sh with HOME/DISPLAY already pointing at the test session:
    python3 vm_check.py <wm> apply      set test values, apply them live, read them back from the WM
    python3 vm_check.py <wm> defaults   back to the packaged values, compare the files with /etc/skel
Prints one PASS/FAIL/SKIP line per check and exits 1 when any check failed.
"""

import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "/usr/share/kiro-twm-tweak-tool")

FAILED = []


def check(name, ok, detail=""):
    """Print one result line; remember failures."""
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  (' + detail + ')' if detail else ''}")
    if not ok:
        FAILED.append(name)


def skip(name, why):
    """Print a skipped check."""
    print(f"SKIP  {name}  ({why})")


def out(*cmd):
    """Return the stripped stdout of a command, or "" when it fails."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def alive(proc):
    """Return True when a process with this exact name runs."""
    return subprocess.run(["pgrep", "-x", proc], capture_output=True).returncode == 0


# Kiro TWM Tweak Tool Premium adds its own colour hook to rc.lua: a block that starts with this comment line and
# ends at the first "end" in column 0. It belongs to Premium, so the free tool's Defaults keep it.
PREMIUM_HOOK = re.compile(rb"\n-- kiro-twm-tweak-tool-premium:.*?\nend\n", re.S)


# Premium's window colours on leftwm are the border colour lines of theme.ron: the free Defaults keep them too.
BORDER_COLOURS = re.compile(rb"^(default|floating|focused)_border_color:.*\n", re.M)


def same_as_skel(rel, ignore=None):
    """Return True when ~/.config/<rel> equals /etc/skel/.config/<rel>, apart from a Premium hook block (and ignore)."""
    mine, skel = Path.home() / ".config" / rel, Path("/etc/skel/.config") / rel
    mine, skel = PREMIUM_HOOK.sub(b"", mine.read_bytes()), skel.read_bytes()
    if ignore is not None:
        mine, skel = ignore.sub(b"", mine), ignore.sub(b"", skel)
    return mine == skel


# ── per WM ────────────────────────────────────────────────────────────────────


def awesome(mode):
    import wm_awesome as w
    theme = w.themes()[w.chosen_index() - 1]
    if mode == "apply":
        w.save_settings(17, 5)
        w.restart()
        time.sleep(4)
        check("awesome settings saved", w.settings(theme) == (17, 5))
        # The hook passes the value through apply_dpi, so compare with that, not with a bare 17.
        reply = out("awesome-client", "return require('beautiful').useless_gap == "
                                      "require('beautiful.xresources').apply_dpi(17)")
        check("awesome live gap = apply_dpi(17)", reply.endswith("true"), reply)
    else:
        w.reset_settings()
        w.restart()
        time.sleep(4)
        check("awesome settings file removed", not w.SETTINGS.exists())
        check("awesome rc.lua unchanged", same_as_skel("awesome/rc.lua"))


def bspwm(mode):
    import wm_bspwm as w
    other = 'bspc config focused_border_color "#ff0000"'  # a line this tool does not write
    if mode == "apply":
        w.SETTINGS.write_text(f"#!/bin/sh\n{other}\n")
        values = {"window_gap": 22, "border_width": 6}
        w.save_settings(values)
    else:
        w.reset_settings()
        values = w.rc_defaults()
    check(f"bspwm apply_live ({mode})", w.apply_live(values))
    check(f"bspwm live gap = {values['window_gap']}", out("bspc", "config", "window_gap") == str(values["window_gap"]))
    check(f"bspwm live border = {values['border_width']}",
          out("bspc", "config", "border_width") == str(values["border_width"]))
    check(f"bspwm other line kept ({mode})", other in w.SETTINGS.read_text())
    if mode == "defaults":
        w.SETTINGS.unlink()


def chadwm(mode):
    import wm_chadwm as w
    check(f"chadwm config readable ({mode})", w.active_theme() is not None and w.bar_theme() is not None)
    skip("chadwm apply", "needs a compile and the password prompt; test it by hand with Ctrl+Alt+H")


def dusk(mode):
    import wm_dusk as w
    target = ("Dracula", 15, 4) if mode == "apply" else w.defaults()
    w.write(*target)
    check(f"dusk restart ({mode})", w.restart())
    time.sleep(3)
    check("dusk still running", alive("dusk"))
    check(f"dusk.cfg = {target}", w.read() == target)
    if mode == "defaults":
        check("dusk.cfg identical to skel", same_as_skel("dusk/dusk.cfg"))


def herbstluftwm(mode):
    import wm_hlwm as w
    other = 'herbstclient attr theme.active.color "#ff0000"'  # a line this tool does not write
    if mode == "apply":
        w.SETTINGS.write_text(f"#!/bin/sh\n{other}\n")
        values = {"gap": 20, "border": 6}
        w.save_settings(values)
    else:
        w.reset_settings()
        values = w.autostart_defaults()
    check(f"herbstluftwm apply_live ({mode})", w.apply_live(values))
    check(f"herbstluftwm live gap = {values['gap']}", out("herbstclient", "get", "window_gap") == str(values["gap"]))
    check(f"herbstluftwm other line kept ({mode})", other in w.SETTINGS.read_text())
    if mode == "apply":
        subprocess.run(["herbstclient", "reload"], capture_output=True)
        time.sleep(3)
        check("herbstluftwm gap kept after reload", out("herbstclient", "get", "window_gap") == "20")
        check("herbstluftwm other line ran at reload",
              out("herbstclient", "attr", "theme.active.color").lower() == "#ff0000")
    else:
        w.SETTINGS.unlink()


def i3(mode):
    import json
    import wm_i3 as w
    target = ("kiro-mind", 15, 4) if mode == "apply" else w.defaults()
    w.write(*target)
    check(f"i3 reload ({mode})", w.reload(target[1], target[2]))
    time.sleep(2)
    check(f"i3 config = {target}", w.read() == target)
    workspaces = json.loads(out("i3-msg", "-t", "get_tree") or "{}")

    def windows(node):
        if node.get("window"):
            yield node
        for child in node.get("nodes", []) + node.get("floating_nodes", []):
            yield from windows(child)

    def workspaces_of(node):
        if node.get("type") == "workspace":
            yield node
        for child in node.get("nodes", []):
            yield from workspaces_of(child)

    # i3bar's dock window keeps its own border; only windows on workspaces count.
    borders = {n["current_border_width"] for ws in workspaces_of(workspaces) for n in windows(ws)}
    check(f"i3 open windows have border {target[2]}", not borders or borders == {target[2]}, str(borders))


def leftwm(mode):
    import wm_leftwm as w
    target = (w.current(), 12, 5) if mode == "apply" else w.defaults()
    moved = w.write(*target)
    check(f"leftwm {'SoftReload' if moved else 'LoadTheme'} ({mode})", w.soft_reload() if moved else w.load(target[0]))
    time.sleep(3)
    check("leftwm still running", alive("leftwm"))
    check(f"leftwm theme.ron = {target}", w.read() == target)
    if mode == "defaults":
        check("kiro theme.ron identical to skel (border colours aside)",
              same_as_skel("leftwm/themes/kiro/theme.ron", BORDER_COLOURS))


def qtile(mode):
    import wm_qtile as w
    target = ("Dracula", 20, 4) if mode == "apply" else w.defaults()
    other = ('"border_focus": colors[8]', '"border_focus": "#ff0000"')  # a value this tool does not write
    if mode == "apply":
        w.CONFIG.write_text(w.CONFIG.read_text().replace(*other, 1))
    w.write(*target)
    check(f"qtile restart ({mode})", w.restart())
    time.sleep(5)
    check("qtile still running", alive("qtile"))
    check(f"qtile files = {target}", w.read() == target)
    check(f"qtile other value kept ({mode})", other[1] in w.CONFIG.read_text())
    if mode == "defaults":
        w.CONFIG.write_text(w.CONFIG.read_text().replace(other[1], other[0], 1))
        check("config.py identical to skel", same_as_skel("qtile/config.py"))
        check("active_theme removed", not w.ACTIVE.exists())


def screen():
    """Display and Wallpaper pages: modes, a switch and back, the login layout file, feh and ~/.fehbg."""
    import display
    import wallpaper
    outputs = [o for o in display.query() if o["active"]]
    check("display: an active output with modes", bool(outputs) and bool(outputs[0]["modes"]))
    if outputs:
        out_ = outputs[0]
        names = [m["name"] for m in out_["modes"]]
        widths = [m["width"] * 10000 + m["height"] for m in out_["modes"]]
        check("display: modes largest first", widths == sorted(widths, reverse=True))
        other = next((n for n in names if n != out_["current_mode"]), None)
        if other:
            start = out_["current_mode"]
            check(f"display: switch to {other}", display.apply(out_["name"], other))
            now = next(o for o in display.query() if o["name"] == out_["name"])["current_mode"]
            check(f"display: running at {other}", now == other, now)
            check(f"display: back to {start}", display.apply(out_["name"], start))
        else:
            skip("display: switch", "this X server offers one mode")
        display.save_layout()
        layout = display.LAYOUT_FILE
        check("display: layout file written and valid", layout.is_file()
              and subprocess.run(["sh", "-n", str(layout)]).returncode == 0 and "xrandr --output" in layout.read_text())
    pictures = wallpaper.images()
    check("wallpaper: pictures found", bool(pictures))
    if pictures:
        check("wallpaper: feh sets it", wallpaper.apply(pictures[0], "fill"))
        check("wallpaper: ~/.fehbg points at it", wallpaper.current() == pictures[0], str(wallpaper.current()))
        check("wallpaper: root window has the picture", "_XROOTPMAP_ID" in out("xprop", "-root", "_XROOTPMAP_ID")
              and "not found" not in out("xprop", "-root", "_XROOTPMAP_ID"))


WMS = {"awesome": awesome, "bspwm": bspwm, "chadwm": chadwm, "dusk": dusk, "herbstluftwm": herbstluftwm,
       "i3": i3, "leftwm": leftwm, "qtile": qtile}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in WMS or sys.argv[2] not in ("apply", "defaults", "screen"):
        sys.exit(f"usage: {sys.argv[0]} <{'|'.join(WMS)}> apply|defaults|screen")
    if sys.argv[2] == "screen":
        screen()
    else:
        WMS[sys.argv[1]](sys.argv[2])
    sys.exit(1 if FAILED else 0)
