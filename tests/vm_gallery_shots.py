"""Screenshots of Kiro TWM Tweak Tool's Theme page in every Kiro X11 tiling WM, for galleries (ATT's Themer page).

    TEST_PW=<VM user's password> python3 tests/vm_gallery_shots.py [--vm kirotux-awesome] [--out DIR] [wm ...]

Per WM (default: all eight), on a QEMU VM: log in to the WM (vm_real_session.login), switch the screen to 1920x1080
through the tool's own display.apply() (it also restarts the compositor, so the whole screen is drawn), open the
free tool (--free, it opens on the Theme page), wait, take a full-screen PNG and copy it to OUT/<wm>.png (default
/tmp/twm-gallery). The VM's previous resolution is put back at the end. Only on test VMs.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import vm_real_session as vr  # noqa: E402

SHOT = """
cd /tmp
python3 - <<'PY'
import sys
sys.path.insert(0, "/usr/share/kiro-twm-tweak-tool")
import display
out = next(o for o in display.query() if o["active"])
print("OUTPUT", out["name"])
display.apply(out["name"], "1920x1080")
PY
sleep 4
for p in $(pgrep -f '^python3 /usr/bin/kiro-twm-tweak-tool'); do kill "$p"; done
sleep 1
# A file manager first, so the WM tiles the tool beside it: the picture shows the WM's own look, not only the tool.
before=$(pgrep -u "$(id -u)" -x thunar | tr '\n' ' ')
setsid -f thunar "$HOME" >/dev/null 2>&1
sleep 3
setsid -f kiro-twm-tweak-tool --free >/dev/null 2>&1
sleep 9
import -window root /tmp/twm-gallery-shot.png
for p in $(pgrep -f '^python3 /usr/bin/kiro-twm-tweak-tool'); do kill "$p"; done
for p in $(pgrep -u "$(id -u)" -x thunar); do case " $before " in *" $p "*) ;; *) kill "$p";; esac; done
"""

RESTORE = """
python3 - <<'PY'
import sys
sys.path.insert(0, "/usr/share/kiro-twm-tweak-tool")
import display
out = next(o for o in display.query() if o["active"])
display.apply(out["name"], "{mode}")
PY
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vm", default="kirotux-awesome", help="VM with every kiro-<wm> installed")
    parser.add_argument("--out", type=Path, default=Path("/tmp/twm-gallery"))
    parser.add_argument("--restore-mode", default="1280x800", help="resolution to put back at the end")
    parser.add_argument("wms", nargs="*", default=sorted(vr.WMS), choices=sorted(vr.WMS))
    args = parser.parse_args()
    password = os.environ.get("TEST_PW") or sys.exit("set TEST_PW to the VM user's password")
    args.out.mkdir(parents=True, exist_ok=True)
    ip = env = ""
    for wm in args.wms:
        _vm, ip, env, _started, error = vr.login(wm, args.vm)
        if error:
            print(f"{wm:<13} login {error}", flush=True)
            continue
        res = vr.ssh(ip, password, env + SHOT)
        get = ["sshpass", "-p", password, "scp", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
               "-q", f"{vr.USER}@{ip}:/tmp/twm-gallery-shot.png", str(args.out / f"{wm}.png")]
        ok = subprocess.run(get, capture_output=True).returncode == 0
        print(f"{wm:<13} {'ok' if ok else 'FAIL'}  {res.stdout.strip().splitlines()[0] if res.stdout.strip() else ''}",
              flush=True)
        vr.root(args.vm, f"rm -f {vr.DROPIN}")
    if ip and env:
        vr.ssh(ip, password, env + RESTORE.format(mode=args.restore_mode))
    print(f"Pictures: {args.out}/")


if __name__ == "__main__":
    main()
