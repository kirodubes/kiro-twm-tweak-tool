"""Display: read and set screen modes with xrandr, and save them to ~/.screenlayout/$USER.sh."""

import getpass
import re
import shutil
import subprocess
from pathlib import Path

import log

# Every Kiro X11 TWM autostart runs this file at login.
LAYOUT_FILE = Path.home() / ".screenlayout" / f"{getpass.getuser()}.sh"

_OUTPUT_RE = re.compile(r"^(\S+) connected( primary)?(?: (\d+)x(\d+)\+(\d+)\+(\d+))?")
_MODE_RE = re.compile(r"^\s+(\d+)x(\d+)(\S*)\s+(.*)$")


def _mode_sort_key(mode):
    """Widest first, then tallest: the list always reads big to small (by area, 2048x1152 fell below 1792x1344)."""
    return (-mode["width"], -mode["height"], mode["name"])


def query():
    """Return the connected outputs with their modes, largest mode first and fastest rate first."""
    result = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, check=True)
    outputs = []
    current = None
    for line in result.stdout.splitlines():
        out = _OUTPUT_RE.match(line)
        if out:
            current = {
                "name": out.group(1),
                "primary": bool(out.group(2)),
                "active": out.group(3) is not None,
                "pos": f"{out.group(5)}x{out.group(6)}" if out.group(3) else "0x0",
                "modes": [],
                "current_mode": None,
                "current_rate": None,
            }
            outputs.append(current)
            continue
        if not line.startswith(" "):
            current = None
            continue
        mode = _MODE_RE.match(line) if current else None
        if not mode:
            continue
        name = f"{mode.group(1)}x{mode.group(2)}{mode.group(3)}"
        rates = []
        for token in re.findall(r"\d+\.\d+[*+ ]*", mode.group(4)):
            rate = re.match(r"\d+\.\d+", token).group(0)
            rates.append(rate)
            if "*" in token:
                current["current_mode"], current["current_rate"] = name, rate
        existing = next((m for m in current["modes"] if m["name"] == name), None)
        if existing:
            existing["rates"].extend(r for r in rates if r not in existing["rates"])
        else:
            current["modes"].append(
                {"name": name, "width": int(mode.group(1)), "height": int(mode.group(2)), "rates": rates}
            )
    for output in outputs:
        output["modes"].sort(key=_mode_sort_key)
        for mode in output["modes"]:
            mode["rates"].sort(key=float, reverse=True)
    return outputs


def apply(output, mode, rate=None):
    """Switch one output to mode (and rate); return True on success."""
    cmd = ["xrandr", "--output", output, "--mode", mode]
    if rate:
        cmd += ["--rate", rate]
    log.log_info(" ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        log.log_error(result.stderr.strip())
        return False
    # The root window keeps the wallpaper drawn at the old size; feh redraws it at the new one.
    fehbg = Path.home() / ".fehbg"
    if fehbg.is_file():
        subprocess.run(["sh", str(fehbg)], capture_output=True)
    return True


def save_layout():
    """Write the current layout of every active output to the login layout file, keeping a .bak of the old one."""
    lines = []
    for output in query():
        if not output["active"] or not output["current_mode"]:
            continue
        line = f"xrandr --output {output['name']} --mode {output['current_mode']}"
        if output["current_rate"]:
            line += f" --rate {output['current_rate']}"
        line += f" --pos {output['pos']}"
        if output["primary"]:
            line += " --primary"
        lines.append(line)
    LAYOUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    if LAYOUT_FILE.exists():
        shutil.copy2(LAYOUT_FILE, LAYOUT_FILE.with_name(LAYOUT_FILE.name + ".bak"))
    LAYOUT_FILE.write_text("#!/bin/sh\n# Written by kiro-twm-tweak-tool\n" + "\n".join(lines) + "\n", encoding="utf-8")
    LAYOUT_FILE.chmod(0o755)
    log.log_success(f"Saved {LAYOUT_FILE}")
