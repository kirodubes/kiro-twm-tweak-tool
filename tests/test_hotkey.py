"""Offline tests for hotkey.py (the Ctrl+Alt+H login offer) on each WM's real configs.

Run from the repo root: python3 -m unittest discover -s tests
"Old" configs are each kiro-<wm> config as it was just before the bind arrived on 2026-12-10 (git history of
~/KIRO/kiro-<wm>); "new" ones are the packaged skel. A WM whose repo is missing is skipped. Nothing is written.
"""

import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "usr" / "share" / "kiro-twm-tweak-tool"))

import hotkey  # noqa: E402

# wm: (package repo, the commit that added the bind, config path inside the repo)
CASES = {
    "awesome": ("kiro-awesome", "e1d2f23", "etc/skel/.config/awesome/rc.lua"),
    "bspwm": ("kiro-bspwm", "903dcfd", "etc/skel/.config/bspwm/sxhkd/sxhkdrc"),
    "chadwm": ("kiro-chadwm", "ee775c8", "etc/skel/.config/chadwm/sxhkd/sxhkdrc"),
    "dusk": ("kiro-dusk", "c86c234", "etc/skel/.config/dusk/dusk.cfg"),
    "herbstluftwm": ("kiro-hlwm", "8e7fdbc", "etc/skel/.config/herbstluftwm/autostart"),
    "i3": ("kiro-i3", "c2b3cd9", "etc/skel/.config/i3/config"),
    "leftwm": ("kiro-leftwm", "afbc924", "etc/skel/.config/leftwm/sxhkd/sxhkdrc"),
    "qtile": ("kiro-qtile", "c2c01c2", "etc/skel/.config/qtile/config.py"),
}


def _git_show(repo, rev, path):
    proc = subprocess.run(["git", "-C", str(Path.home() / "KIRO" / repo), "show", f"{rev}:{path}"],
                          capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else None


class HotkeyTest(unittest.TestCase):
    """Every WM: the packaged config already has the key, the old one gets exactly the key added."""

    def test_packaged_configs_have_the_key(self):
        for wm, (repo, _rev, path) in CASES.items():
            with self.subTest(wm=wm):
                text = _git_show(repo, "HEAD", path)
                if text is None:
                    self.skipTest(f"{repo} not found")
                self.assertEqual(hotkey.status(wm, text), hotkey.OK)
                self.assertIsNone(hotkey.change(wm, text))

    def test_old_configs_get_the_key(self):
        for wm, (repo, rev, path) in CASES.items():
            with self.subTest(wm=wm):
                old = _git_show(repo, f"{rev}^", path)
                if old is None:
                    self.skipTest(f"{repo} history not found")
                expected = hotkey.KIRO_GAPS if wm == "awesome" else hotkey.FREE
                self.assertEqual(hotkey.status(wm, old), expected)
                new, shown = hotkey.change(wm, old)
                self.assertEqual(hotkey.status(wm, new), hotkey.OK)
                self.assertIsNone(hotkey.change(wm, new), "a second run must change nothing")
                self.assertTrue(shown)
                added = [line for sign, line in shown if sign == "+"]
                removed = [line for sign, line in shown if sign == "-"]
                # Exactly the shown lines changed, nothing else.
                old_lines, new_lines = old.splitlines(), new.splitlines()
                for line in removed:
                    self.assertIn(line, old_lines)
                    self.assertNotIn(line, new_lines)
                for line in added:
                    self.assertIn(line, new_lines)
                kept = [line for line in new_lines if line not in added]
                self.assertEqual([line for line in kept if line.strip()],
                                 [line for line in old_lines if line not in removed and line.strip()])
                if wm == "qtile":
                    compile(new, "config.py", "exec")
                if wm == "awesome":
                    self.assertNotIn("useless_gaps_resize(-1)", new)
                    self.assertIn("useless_gaps_resize(1)", new)

    def test_users_own_bind_is_left_alone(self):
        own = {
            "chadwm": "ctrl + alt + h\n    thunar\n",
            "bspwm": "ctrl + alt + {h,j}\n    bspc node -f {west,south}\n",
            "i3": "bindsym Ctrl+Mod1+h exec thunar\n",
            "herbstluftwm": "hc keybind Mod1-Control-h spawn thunar\n",
            "qtile": 'keys = [Key(["mod1", "control"], "h", lazy.spawn("thunar"))]\n',
            "awesome": 'awful.key({ "Control", altkey }, "h", function () awful.spawn("thunar") end)\n',
            "dusk": 'keybindings = (\n  { modifier = "Alt+Ctrl", key = "h", function = "spawn", argument = "x" },\n)\n',
        }
        for wm, text in own.items():
            with self.subTest(wm=wm):
                self.assertEqual(hotkey.status(wm, text), hotkey.TAKEN)
                self.assertIsNone(hotkey.change(wm, text))

    def test_commented_bind_does_not_count(self):
        self.assertEqual(hotkey.status("chadwm", "#ctrl + alt + h\n#    thunar\n"), hotkey.FREE)

    def test_qtile_without_keys_list_is_not_offered(self):
        self.assertIsNone(hotkey.change("qtile", "from libqtile import bar\n"))

    def test_hlwm_line_goes_before_a_final_exec(self):
        new, _shown = hotkey.change("herbstluftwm", "hc() { herbstclient \"$@\"; }\nexec polybar\n")
        self.assertLess(new.index(hotkey._HLWM_LINE), new.index("exec polybar"))


if __name__ == "__main__":
    unittest.main()
