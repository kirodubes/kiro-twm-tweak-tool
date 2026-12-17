"""Test kiro-twm-tweak-tool in the real login of each Kiro X11 tiling WM on its kirotux-<wm> QEMU VM (run on the host).

    TEST_PW=<VM user's password> python3 tests/vm_real_session.py --pkg <kiro-twm-tweak-tool-*.pkg.tar.zst> \
        [--shutdown] [--vm <one VM with every kiro-<wm>>] <wm> [<wm> ...]          wm: awesome bspwm chadwm dusk herbstluftwm i3 leftwm qtile

Per WM: start its VM if it is off (libvirt qemu:///system, guest agent), start sshd, log the user in to the WM with a
temporary SDDM autologin drop-in when no session of it runs, install the package, then inside that session run
tests/vm_check.py (apply, defaults, screen), press Ctrl+Alt+H and check the tool (or Premium) opens, and save a
screenshot to /tmp/twmtt-real/<wm>.png on the host. The drop-in is removed again at the end; --shutdown powers off
a VM this run started. Complements vm-nested-test.sh, which refuses WMs whose autostart kills shared helpers.
Only on test VMs, never on Erik's screens.
"""

import argparse
import base64
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHOTS = Path("/tmp/twmtt-real")
USER = "erik"
# wm: (VM, session .desktop names to try in this order, process name). The Kiro session first: its launcher seeds
# the config (kiro-seed-config); kiro-chadwm and kiro-dusk ship chadwm.desktop / dusk.desktop.
WMS = {
    "awesome": ("kirotux-awesome", ("kiro-awesome", "awesome"), "awesome"),
    "bspwm": ("kirotux-bspwm", ("kiro-bspwm", "bspwm"), "bspwm"),
    "chadwm": ("kirotux-chadwm", ("kiro-chadwm", "chadwm"), "chadwm"),
    "dusk": ("kirotux-dusk", ("kiro-dusk", "dusk"), "dusk"),
    "herbstluftwm": ("kirotux-hlwm", ("kiro-herbstluftwm", "kiro-hlwm", "herbstluftwm"), "herbstluftwm"),
    "i3": ("kirotux-i3", ("kiro-i3", "i3"), "i3"),
    "leftwm": ("kirotux-leftwm", ("kiro-leftwm", "leftwm"), "leftwm"),
    "qtile": ("kirotux-qtile", ("kiro-qtile", "qtile"), "qtile"),
}
DROPIN = "/etc/sddm.conf.d/zz-twmtt-test-autologin.conf"


def virsh(*args):
    return subprocess.run(["virsh", "-c", "qemu:///system", *args], capture_output=True, text=True)


def root(vm, cmd, timeout=300):
    """Run cmd as root in the VM through the guest agent; return (exit code, output)."""
    req = {"execute": "guest-exec", "arguments": {"path": "/bin/bash", "arg": ["-c", cmd], "capture-output": True}}
    out = virsh("qemu-agent-command", vm, json.dumps(req))
    if out.returncode != 0:
        return 1, out.stderr
    pid = json.loads(out.stdout)["return"]["pid"]
    for _ in range(timeout):
        st = virsh("qemu-agent-command", vm, json.dumps({"execute": "guest-exec-status", "arguments": {"pid": pid}}))
        r = json.loads(st.stdout)["return"]
        if r["exited"]:
            text = "".join(base64.b64decode(r[k]).decode(errors="replace") for k in ("out-data", "err-data") if k in r)
            return r.get("exitcode", 0), text
        time.sleep(1)
    return 124, "timeout"


# Encrypted test VMs (LUKS, e.g. kirotux-awesome) wait at boot for the disk password, so the guest agent stays silent
# and the run failed with "no guest agent" (third time on 2026-12-17). Erik: type it yourself. Only after 60 s of
# silence: earlier, the keys could land in the boot menu (GRUB's "e" edits the entry).
DISK_PASSWORD_KEYS = ("KEY_E", "KEY_R", "KEY_I", "KEY_K", "KEY_ENTER")
DISK_PASSWORD_AFTER = (60, 150)


def agent_up(vm, wait=240):
    start = time.monotonic()
    typed = set()
    while time.monotonic() - start < wait:
        if virsh("qemu-agent-command", vm, '{"execute":"guest-ping"}').returncode == 0:
            return True
        for after in DISK_PASSWORD_AFTER:
            if after not in typed and time.monotonic() - start >= after:
                typed.add(after)
                virsh("send-key", vm, *DISK_PASSWORD_KEYS)
                print(f"{vm}: no guest agent after {after} s, typed the disk password", flush=True)
        time.sleep(3)
    return False


def ssh(ip, password, script, timeout=900):
    """Run bash code on the VM as the user (login shell may be fish, so bash reads it on stdin)."""
    cmd = ["sshpass", "-p", password, "ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
           "-o", "LogLevel=ERROR", f"{USER}@{ip}", "bash -s"]
    return subprocess.run(cmd, input=script, capture_output=True, text=True, timeout=timeout)


def scp(ip, password, files, dest="/tmp/"):
    cmd = ["sshpass", "-p", password, "scp", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
           "-q", *map(str, files), f"{USER}@{ip}:{dest}"]
    return subprocess.run(cmd, capture_output=True, text=True).returncode == 0


def session_env(vm, proc):
    """Return 'export …' lines for the user's X session when proc runs in it, or ''."""
    # Not from a process's environ: qtile restarts itself without DISPLAY/XAUTHORITY, and processes left over from
    # the previous login carry an old XAUTHORITY (2026-12-13). SDDM's newest auth file of the user is the session's.
    code, out = root(vm, f"pgrep -xu {USER} {proc} >/dev/null || exit 1; "
                         f"a=$(find /tmp -maxdepth 1 -name 'xauth_*' -user {USER} -printf '%T@ %p\\n' | sort -n | "
                         "tail -1 | cut -d' ' -f2); [ -n \"$a\" ] || exit 1; "
                         f"echo \"DISPLAY=:0\"; echo \"XAUTHORITY=$a\"; "
                         f"echo \"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u {USER})/bus\"")
    lines = [ln for ln in out.splitlines() if "=" in ln]
    return "".join(f"export {shlex.quote(ln)}\n" for ln in lines) if code == 0 and lines else ""


def login(wm, vm_override=None):
    """Start the WM's VM if needed and log the user in to the WM; return (vm, ip, env lines, started, error)."""
    vm, desktops, proc = WMS[wm]
    vm = vm_override or vm
    started = False
    if virsh("domstate", vm).stdout.strip() != "running":
        virsh("start", vm)
        started = True
    if not agent_up(vm):
        return vm, "", "", started, "no guest agent"
    root(vm, "systemctl start sshd")
    _code, ip = root(vm, "ip -4 -o addr show scope global | awk '{print $4}' | cut -d/ -f1 | head -1")
    ip = ip.strip()
    env = session_env(vm, proc)
    if not env:
        _code, have = root(vm, "ls /usr/share/xsessions/")
        desktop = next((d for d in desktops if f"{d}.desktop" in have.split()), None)
        if not desktop:
            return vm, ip, "", started, "no session"
        # another WM's session is logged in (one VM for all WMs): the sddm restart ends it
        root(vm, f"printf '[Autologin]\\nUser={USER}\\nSession={desktop}\\n' > {DROPIN} && systemctl restart sddm")
        for _ in range(40):
            time.sleep(3)
            env = session_env(vm, proc)
            if env:
                break
        time.sleep(8)
    if not env:
        root(vm, f"rm -f {DROPIN}")
        return vm, ip, "", started, "FAIL"
    return vm, ip, env, started, ""


def test_wm(wm, pkg, password, vm_override=None):
    r = {"wm": wm, "vm": "", "login": "", "install": "", "apply": "", "defaults": "", "screen": "", "hotkey": "",
         "started": False}
    vm, ip, env, r["started"], error = login(wm, vm_override)
    r["vm"] = vm
    r["login"] = error or "ok"
    if error:
        return r
    if not scp(ip, password, [pkg, HERE / "vm_check.py"]):
        r["install"] = "scp FAIL"
        return r
    code, out = root(vm, f"pacman -U --noconfirm /tmp/{pkg.name} >/dev/null 2>&1; pacman -Qkk kiro-twm-tweak-tool")
    r["install"] = "ok" if code == 0 and " 0 altered" in out else "FAIL"
    for mode in ("apply", "defaults", "screen"):
        res = ssh(ip, password, env + f"cd /tmp && python3 vm_check.py {wm} {mode} 2>&1\n")
        fails = [ln for ln in res.stdout.splitlines() if ln.startswith("FAIL")]
        passes = sum(ln.startswith("PASS") for ln in res.stdout.splitlines())
        r[mode] = f"{passes} pass" if not fails and passes else ("FAIL: " + "; ".join(fails)[:160] if fails else "?")
    res = ssh(ip, password, env + "pkill -f '^python3 /usr/bin/kiro-twm-tweak-tool' ; sleep 1; "
                               "xdotool key --clearmodifiers ctrl+alt+h; sleep 8; "
                               "pgrep -af '^python3 /usr/bin/kiro-twm-tweak-tool' | head -1; "
                               "import -window root /tmp/twmtt-real.png\n")
    r["hotkey"] = "ok" if "kiro-twm-tweak-tool" in res.stdout else "FAIL"
    SHOTS.mkdir(exist_ok=True)
    scp_back = ["sshpass", "-p", password, "scp", "-o", "StrictHostKeyChecking=no", "-o",
                "UserKnownHostsFile=/dev/null", "-q", f"{USER}@{ip}:/tmp/twmtt-real.png", str(SHOTS / f"{wm}.png")]
    subprocess.run(scp_back, capture_output=True)
    root(vm, f"rm -f {DROPIN}")
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pkg", required=True, type=Path, help="kiro-twm-tweak-tool package to install")
    parser.add_argument("--shutdown", action="store_true", help="power off VMs this run started")
    parser.add_argument("--vm", help="test every WM on this one VM (all kiro-<wm> packages installed there)")
    parser.add_argument("wms", nargs="+", choices=sorted(WMS))
    args = parser.parse_args()
    password = os.environ.get("TEST_PW") or sys.exit("set TEST_PW to the VM user's password")
    results = []
    for wm in args.wms:
        r = test_wm(wm, args.pkg.resolve(), password, args.vm)
        print(f"{wm:<13} login {r['login']:<5} install {r['install']:<5} apply {r['apply']}  defaults "
              f"{r['defaults']}  screen {r['screen']}  Ctrl+Alt+H {r['hotkey']}", flush=True)
        results.append(r)
        if args.shutdown and r["started"]:
            virsh("shutdown", r["vm"])
    print("\n| WM | Login | Install | Apply | Defaults | Display + wallpaper | Ctrl+Alt+H |\n|---|---|---|---|---|---|---|")
    for r in results:
        print(f"| {r['wm']} | {r['login']} | {r['install'] or '-'} | {r['apply'] or '-'} | {r['defaults'] or '-'} | "
              f"{r['screen'] or '-'} | {r['hotkey'] or '-'} |")
    print(f"\nScreenshots: {SHOTS}/")


if __name__ == "__main__":
    main()
