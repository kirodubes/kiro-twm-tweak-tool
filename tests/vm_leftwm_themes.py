"""Try every leftwm community theme in a real leftwm session, the way the More themes buttons do, and report.

Run on a test VM as the user, inside the leftwm session (DISPLAY/XAUTHORITY of that session), after the
kiro-twm-tweak-tool package is installed:
    python3 vm_leftwm_themes.py [theme ...]      (no names: every theme `leftwm-theme update` offers)
For each theme: install (leftwm-theme + the tool's conversion), switch to it with the tool's own write() and a
SoftReload, wait, then check leftwm still runs, which bar/helper processes the theme started, and which new
leftwm-worker journal lines appeared; take a screenshot to /tmp/lwthemes/<theme>.png; switch back to kiro and
uninstall what this run installed. Prints one result line per theme and a table at the end.
Changes the session's theme while it runs: never on Erik's screen, only on a test VM.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

# TWM_LIB: test a copy of usr/share/kiro-twm-tweak-tool (code not built yet) instead of the installed package.
sys.path.insert(0, os.environ.get("TWM_LIB", "/usr/share/kiro-twm-tweak-tool"))

import wm_leftwm  # noqa: E402

SHOTS = Path("/tmp/lwthemes")
SETTLE = 10
# Processes a theme's up script may start; their presence is what "the theme came up" means here.
BARS = ("polybar", "lemonbar", "eww", "xmobar", "dzen2")
HELPERS = ("polybar", "lemonbar", "eww", "xmobar", "dzen2", "conky", "dunst", "picom", "fastcompmgr", "feh")
# Logged by leftwm on every reload, also with Kiro's own theme: not a finding.
BASELINE = ("Global up script failed", "Cannot open old state", "theme.toml: No theme file found")


def other_bars(name):
    """Return bars still running from another theme's folder (a previous theme that was not stopped)."""
    out = subprocess.run(["ps", "-u", str(os.getuid()), "-o", "comm=,args="], capture_output=True, text=True).stdout
    found = set()
    for line in out.splitlines():
        comm, _, args = line.strip().partition(" ")
        if comm in BARS and "/themes/" in args and f"/themes/{name}/" not in args:
            found.add(args.split("/themes/")[1].split("/")[0])
    return sorted(found)


def own_procs(name):
    """Return the helper processes started from the theme's own folder (kiro's bar left running does not count)."""
    out = subprocess.run(["ps", "-u", str(os.getuid()), "-o", "comm=,args="], capture_output=True, text=True).stdout
    found = set()
    for line in out.splitlines():
        comm, _, args = line.strip().partition(" ")
        if comm in HELPERS and f"/themes/{name}/" in args:
            found.add(comm)
    return sorted(found)


def journal_since(stamp):
    """Return leftwm-worker journal messages since the epoch time stamp, baseline lines left out."""
    out = subprocess.run(["journalctl", "--no-pager", "-o", "cat", "-t", "leftwm-worker", f"--since=@{int(stamp)}"],
                         capture_output=True, text=True).stdout.splitlines()
    return [line for line in out if line.strip() and not any(b in line for b in BASELINE)]


def switch(name):
    """Use theme name with its own gap and border (the tool's write()) and SoftReload; return True when reloaded."""
    ron = wm_leftwm.THEMES / name / "theme.ron"
    wm_leftwm.write(name, *wm_leftwm.values(ron.read_text(encoding="utf-8")))
    return wm_leftwm.soft_reload()


def try_theme(name):
    """Return a result dict for one theme."""
    result = {"theme": name, "install": "", "reload": "", "leftwm": "", "helpers": "", "leftover": "", "errors": []}
    had = name in wm_leftwm.themes()
    if not had:
        ok = wm_leftwm.install(name)
        result["install"] = "ok" if ok else "FAIL"
        if not ok:
            return result
    else:
        result["install"] = "had"
    stamp = time.time()
    result["reload"] = "ok" if switch(name) else "FAIL"
    time.sleep(SETTLE)
    result["leftwm"] = "ok" if subprocess.run(["pgrep", "-x", "leftwm"], capture_output=True).returncode == 0 \
        else "GONE"
    result["helpers"] = ",".join(own_procs(name)) or "NONE"
    result["leftover"] = ",".join(other_bars(name)) or "-"
    result["errors"] = journal_since(stamp)
    SHOTS.mkdir(exist_ok=True)
    subprocess.run(["import", "-window", "root", str(SHOTS / f"{name}.png")], capture_output=True)
    switch("kiro")
    time.sleep(3)
    if not had:
        wm_leftwm.uninstall(name)
    return result


def main():
    if not wm_leftwm.theme_tool():
        sys.exit("leftwm-theme (leftwm-theme-git) is not installed")
    names = sys.argv[1:] or wm_leftwm.catalogue_all()
    print(f"themes: {' '.join(names)}", flush=True)
    if not names:
        sys.exit("no themes: leftwm-theme update gave none (network?)")
    start = wm_leftwm.current()
    results = []
    for name in names:
        r = try_theme(name)
        print(f"{r['theme']:<14} install {r['install']:<5} reload {r['reload']:<4} leftwm {r['leftwm']:<4} "
              f"helpers {r['helpers']}  leftover bars {r['leftover']}  errors {len(r['errors'])}", flush=True)
        results.append(r)
    if start and start != wm_leftwm.current() and start in wm_leftwm.themes():
        switch(start)
    print("\n| Theme | Install | leftwm | Own helpers | Other themes' bars | New errors |\n|---|---|---|---|---|---|")
    for r in results:
        errs = "; ".join(sorted(set(r["errors"])))[:200] or "-"
        print(f"| {r['theme']} | {r['install']} | {r['leftwm'] or '-'} | {r['helpers'] or '-'} | "
              f"{r['leftover'] or '-'} | {errs} |")
    print(f"\nScreenshots: {SHOTS}/")


if __name__ == "__main__":
    main()
