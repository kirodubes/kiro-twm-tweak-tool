"""Offline tests for the wm_*.py modules: read, write and write back each WM's packaged config in a temp folder.

Run from the repo root: python3 -m unittest discover -s tests
The packaged configs come from ~/KIRO/kiro-<wm>/etc/skel (or /etc/skel when that is missing); a WM whose config
is found nowhere is skipped. Nothing outside the temp folder is touched and no WM is started.
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "usr" / "share" / "kiro-twm-tweak-tool"))

import wm_awesome  # noqa: E402
import wm_bspwm  # noqa: E402
import wm_chadwm  # noqa: E402
import wm_dusk  # noqa: E402
import wm_hlwm  # noqa: E402
import wm_i3  # noqa: E402
import wm_leftwm  # noqa: E402
import wm_qtile  # noqa: E402
import wm_xmonad  # noqa: E402


def packaged(package, folder):
    """Return the packaged ~/.config/<folder> of a kiro-<wm> package, or None."""
    for root in (Path.home() / "KIRO" / package / "etc" / "skel", Path("/etc/skel")):
        path = root / ".config" / folder
        if path.is_dir():
            return path
    return None


class WmTest(unittest.TestCase):
    """Copy one packaged config folder into a temp dir for each test."""

    package = folder = None

    def setUp(self):
        src = packaged(self.package, self.folder)
        if src is None:
            self.skipTest(f"no packaged ~/.config/{self.folder} found")
        self.tmp = Path(tempfile.mkdtemp(prefix="twmtt-test-"))
        self.dir = self.tmp / self.folder
        shutil.copytree(src, self.dir, symlinks=True)
        self.src = src

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class AwesomeTest(WmTest):
    package, folder = "kiro-awesome", "awesome"

    def setUp(self):
        super().setUp()
        wm_awesome.CONFIG_DIR, wm_awesome.RC = self.dir, self.dir / "rc.lua"
        wm_awesome.SETTINGS = self.dir / "kiro-settings.lua"

    def test_theme_line(self):
        names = wm_awesome.themes()
        self.assertTrue(names)
        start = wm_awesome.chosen_index()
        other = 1 if start != 1 else 2
        wm_awesome.set_theme(other)
        self.assertEqual(wm_awesome.chosen_index(), other)
        wm_awesome.set_theme(start)
        self.assertEqual(wm_awesome.RC.read_text(), (self.src / "rc.lua").read_text())

    def test_settings_file(self):
        self.assertTrue(wm_awesome.has_hook())
        theme = wm_awesome.themes()[wm_awesome.chosen_index() - 1]
        own = wm_awesome.settings(theme)
        wm_awesome.save_settings(17, 5)
        self.assertEqual(wm_awesome.settings(theme), (17, 5))
        wm_awesome.reset_settings()
        self.assertEqual(wm_awesome.settings(theme), own)


class BspwmTest(WmTest):
    package, folder = "kiro-bspwm", "bspwm"

    def setUp(self):
        super().setUp()
        wm_bspwm.CONFIG_DIR, wm_bspwm.RC = self.dir, self.dir / "bspwmrc"
        wm_bspwm.SETTINGS = self.dir / "kiro-settings.sh"

    def test_settings_roundtrip(self):
        self.assertTrue(wm_bspwm.has_hook())
        own = wm_bspwm.rc_defaults()
        values = {"window_gap": 22, "border_width": 6}
        wm_bspwm.save_settings(values)
        self.assertEqual(wm_bspwm.settings(), values)
        self.assertEqual(os.system(f"sh -n '{wm_bspwm.SETTINGS}'"), 0)
        wm_bspwm.reset_settings()
        self.assertEqual(wm_bspwm.settings(), own)

    def test_other_lines_are_kept(self):
        other = 'bspc config focused_border_color "#ff0000"'  # a line this tool does not write
        wm_bspwm.SETTINGS.write_text(f"#!/bin/sh\n{other}\n")
        wm_bspwm.save_settings({"window_gap": 22, "border_width": 6})
        self.assertIn(other, wm_bspwm.SETTINGS.read_text())
        self.assertEqual(wm_bspwm.settings()["window_gap"], 22)
        wm_bspwm.reset_settings()
        self.assertIn(other, wm_bspwm.SETTINGS.read_text())
        self.assertEqual(wm_bspwm.settings(), wm_bspwm.rc_defaults())

    def test_hook_on_old_rc(self):
        rc = wm_bspwm.RC.read_text()
        old = "".join(line for line in rc.splitlines(keepends=True) if "kiro-settings.sh" not in line)
        wm_bspwm.RC.write_text(old)
        self.assertFalse(wm_bspwm.has_hook())
        self.assertTrue(wm_bspwm.add_hook())
        self.assertTrue(wm_bspwm.has_hook())


class ChadwmTest(WmTest):
    package, folder = "kiro-chadwm", "chadwm"

    def setUp(self):
        super().setUp()
        wm_chadwm.CHADWM_DIR, wm_chadwm.SRC = self.dir, self.dir / "chadwm"
        wm_chadwm.CONFIG = wm_chadwm.SRC / "config.def.h"
        wm_chadwm.BAR = self.dir / "scripts" / "bar.sh"
        wm_chadwm.BAR_THEMES = self.dir / "scripts" / "bar_themes"

    def test_write_roundtrip(self):
        theme, bar = wm_chadwm.active_theme(), wm_chadwm.bar_theme()
        gap, border = wm_chadwm.values()
        other = next(t for t in wm_chadwm.themes() if t != theme)
        other_bar = next(b for b in wm_chadwm.bar_themes() if b != bar)
        wm_chadwm.write(other, other_bar, gap + 7, border + 3)
        self.assertEqual(wm_chadwm.active_theme(), other)
        self.assertEqual(wm_chadwm.bar_theme(), other_bar)
        self.assertEqual(wm_chadwm.values(), (gap + 7, border + 3))
        active = [line for line in wm_chadwm.CONFIG.read_text().splitlines()
                  if line.startswith('#include "themes/')]
        self.assertEqual(active, [f'#include "themes/{other}.h"'])
        wm_chadwm.write(theme, bar, gap, border)
        self.assertEqual(wm_chadwm.CONFIG.read_text(), (self.src / "chadwm" / "config.def.h").read_text())
        self.assertEqual(wm_chadwm.BAR.read_text(), (self.src / "scripts" / "bar.sh").read_text())


class DuskTest(WmTest):
    package, folder = "kiro-dusk", "dusk"

    def setUp(self):
        super().setUp()
        wm_dusk.CONFIG = self.dir / "dusk.cfg"

    def test_every_theme(self):
        text = wm_dusk.CONFIG.read_text()
        for name in wm_dusk.THEMES:
            self.assertEqual(wm_dusk.theme(wm_dusk.set_values(text, name, 5, 2)), name)

    def test_write_roundtrip(self):
        start = wm_dusk.read()
        self.assertEqual(start[0], "Kiro")
        wm_dusk.write("Dracula", 15, 4)
        self.assertEqual(wm_dusk.read(), ("Dracula", 15, 4))
        wm_dusk.write(*start)
        self.assertEqual(wm_dusk.CONFIG.read_text(), (self.src / "dusk.cfg").read_text())


class HlwmTest(WmTest):
    package, folder = "kiro-hlwm", "herbstluftwm"

    def setUp(self):
        super().setUp()
        wm_hlwm.CONFIG_DIR, wm_hlwm.AUTOSTART = self.dir, self.dir / "autostart"
        wm_hlwm.SETTINGS = self.dir / "kiro-settings.sh"

    def test_settings_roundtrip(self):
        self.assertTrue(wm_hlwm.has_hook())
        own = wm_hlwm.autostart_defaults()
        values = {"gap": 20, "border": 6}
        wm_hlwm.save_settings(values)
        self.assertEqual(wm_hlwm.settings(), values)
        self.assertEqual(os.system(f"sh -n '{wm_hlwm.SETTINGS}'"), 0)
        wm_hlwm.reset_settings()
        self.assertEqual(wm_hlwm.settings(), own)

    def test_other_lines_are_kept(self):
        other = 'herbstclient attr theme.active.color "#ff0000"'  # a line this tool does not write
        wm_hlwm.SETTINGS.write_text(f"#!/bin/sh\n{other}\n")
        wm_hlwm.save_settings({"gap": 20, "border": 6})
        self.assertIn(other, wm_hlwm.SETTINGS.read_text())
        self.assertEqual(wm_hlwm.settings()["gap"], 20)
        wm_hlwm.reset_settings()
        self.assertIn(other, wm_hlwm.SETTINGS.read_text())
        self.assertEqual(wm_hlwm.settings(), wm_hlwm.autostart_defaults())

    def test_hook_on_old_autostart(self):
        text = wm_hlwm.AUTOSTART.read_text()
        old = "".join(line for line in text.splitlines(keepends=True) if "kiro-settings.sh" not in line)
        wm_hlwm.AUTOSTART.write_text(old)
        self.assertTrue(wm_hlwm.add_hook())
        self.assertTrue(wm_hlwm.has_hook())
        self.assertEqual(os.system(f"bash -n '{wm_hlwm.AUTOSTART}'"), 0)


class I3Test(WmTest):
    package, folder = "kiro-i3", "i3"

    def setUp(self):
        super().setUp()
        wm_i3.CONFIG_DIR, wm_i3.CONFIG = self.dir, self.dir / "config"

    def test_every_theme_is_recognised(self):
        text = wm_i3.CONFIG.read_text()
        for name in wm_i3.themes():
            self.assertEqual(wm_i3.theme(wm_i3.set_values(text, name, 5, 2, self.dir)), name)

    def test_old_arcolinux_names_still_recognised(self):
        # Configs from before 2026-12-13 keep arcolinux-*.theme files and "ArcoLinux …" Theme name lines.
        old = ["arcolinux-default", "arcolinux-mind", "arcolinux-pinky"]
        for line, name in (("ArcoLinux Mind", "arcolinux-mind"),
                           ("ArcoLinux Pinky from ArcoLinux Coritani", "arcolinux-pinky")):
            text = f"##START THEMING WM\n#Theme name : {line}\n##STOP THEMING WM\n"
            self.assertEqual(wm_i3.theme(text, old), name)

    def test_write_roundtrip(self):
        start = wm_i3.read()
        wm_i3.write("kiro-mind", 15, 4)
        self.assertEqual(wm_i3.read(), ("kiro-mind", 15, 4))
        wm_i3.write(*start)
        # The shipped config writes "# Theme name", the theme files "#Theme name": only those lines may differ.
        new = wm_i3.CONFIG.read_text().replace("#Theme name", "# Theme name")
        self.assertEqual(new, (self.src / "config").read_text())


class LeftwmTest(WmTest):
    package, folder = "kiro-leftwm", "leftwm"

    def setUp(self):
        super().setUp()
        wm_leftwm.THEMES = self.dir / "themes"
        wm_leftwm.CURRENT = wm_leftwm.THEMES / "current"
        # A switch runs the old theme's down script: the packaged ones pkill polybar/dunst and set the wallpaper, so
        # in this temp copy every down does nothing, and the down link lives in the temp folder too.
        wm_leftwm.DOWN_LINK = self.tmp / "leftwm-theme-down"
        for down in wm_leftwm.THEMES.glob("*/down"):
            if not down.parent.is_symlink():
                down.write_text("#!/bin/sh\n")
                down.chmod(0o755)

    def test_values_and_theme_switch(self):
        name, gap, border = wm_leftwm.read()
        other = next(t for t in wm_leftwm.themes() if t != name)
        self.assertFalse(wm_leftwm.write(name, gap + 8, border + 3))
        self.assertEqual(wm_leftwm.read(), (name, gap + 8, border + 3))
        self.assertTrue(wm_leftwm.write(other, 8, 2))
        self.assertEqual(wm_leftwm.current(), other)
        self.assertTrue(wm_leftwm.CURRENT.is_symlink())
        self.assertTrue(wm_leftwm.write(name, gap, border))
        ron = Path("themes") / name / "theme.ron"
        self.assertEqual((self.dir / ron).read_text(), (self.src / ron).read_text())

    def test_switch_makes_scripts_runnable(self):
        # Ocean-night (2026-12-13) ships up, down and scripts/picom-toggle.sh as 100644: no bar after the switch.
        folder = wm_leftwm.THEMES / "plain"
        (folder / "scripts").mkdir(parents=True)
        (folder / "theme.ron").write_text("border_width: 2,\nmargin: [8, 8],\n")
        for rel in ("up", "down", "scripts/picom-toggle.sh"):
            (folder / rel).write_text("#!/bin/bash\n")
            (folder / rel).chmod(0o644)
        wm_leftwm.write("plain", 8, 2)
        for rel in ("up", "down", "scripts/picom-toggle.sh"):
            self.assertTrue(os.access(folder / rel, os.X_OK), rel)

    def test_community_margin_forms(self):
        # Community themes (e.g. Garden) write four margins; a bare number is valid RON too.
        for margin, gap in (("[8, 8, 9, 9]", 8), ("6", 6), ("[4, 4]", 4)):
            text = f"border_width: 2,\nmargin: {margin},\n"
            self.assertEqual(wm_leftwm.values(text), (gap, 2))
            self.assertEqual(wm_leftwm.values(wm_leftwm.set_values(text, 11, 3)), (11, 3))
            self.assertEqual(wm_leftwm.set_values(text, gap, 2), text)

    def test_up_loads_ron(self):
        # Ascent's up script (2026-12-13); kiro's already loads theme.ron and must stay as it is.
        self.assertEqual(wm_leftwm.up_loads_ron('leftwm-command "LoadTheme $SCRIPTPATH/theme.toml"\n'),
                         'leftwm-command "LoadTheme $SCRIPTPATH/theme.ron"\n')
        kiro = (self.dir / "themes" / "kiro" / "up").read_text()
        self.assertEqual(wm_leftwm.up_loads_ron(kiro), kiro)

    def test_eww_uses_the_themes_own_config(self):
        folder = self.dir / "themes" / "Serika"
        (folder / "eww").mkdir(parents=True)
        (folder / "up").write_text("eww daemon &\n# eww --debug daemon &\neww open-many left tags right\n")
        (folder / "down").write_text('leftwm command "UnloadTheme"\n  eww kill\n')
        wm_leftwm._eww_own_config(folder)
        self.assertEqual((folder / "down").read_text(), 'leftwm command "UnloadTheme"\n  eww -c "$SCRIPTPATH/eww" kill\n')
        self.assertEqual((folder / "up").read_text(), 'eww -c "$SCRIPTPATH/eww" daemon &\n# eww --debug daemon &\n'
                         'eww -c "$SCRIPTPATH/eww" open-many left tags right\n')

    def test_switch_runs_old_down_and_drops_the_link(self):
        link = wm_leftwm.DOWN_LINK
        link.symlink_to(self.tmp / "gone" / "down")
        marker = self.tmp / "down-ran"
        down = wm_leftwm.THEMES / wm_leftwm.current() / "down"
        down.write_text(f"#!/bin/sh\ntouch {marker}\n")
        down.chmod(0o755)
        other = next(n for n in wm_leftwm.themes() if n != wm_leftwm.current())
        wm_leftwm.write(other, 4, 2)
        self.assertTrue(marker.exists())
        self.assertFalse(link.is_symlink())

    def test_pipe_to_command(self):
        # Ocean-night's up and down (2026-12-13); kiro's already use leftwm command and must stay as they are.
        self.assertEqual(wm_leftwm.pipe_to_command('echo "LoadTheme $SCRIPTPATH/theme.ron" > '
                                                   '$XDG_RUNTIME_DIR/leftwm/commands.pipe\n'),
                         'leftwm command "LoadTheme $SCRIPTPATH/theme.ron"\n')
        self.assertEqual(wm_leftwm.pipe_to_command("echo 'UnloadTheme' > $XDG_RUNTIME_DIR/leftwm/commands.pipe"),
                         "leftwm command 'UnloadTheme'")
        for script in ("up", "down"):
            kiro = (self.dir / "themes" / "kiro" / script).read_text()
            self.assertEqual(wm_leftwm.pipe_to_command(kiro), kiro)


class QtileTest(WmTest):
    package, folder = "kiro-qtile", "qtile"

    def setUp(self):
        super().setUp()
        wm_qtile.QTILE_DIR, wm_qtile.CONFIG = self.dir, self.dir / "config.py"
        wm_qtile.COLORS, wm_qtile.ACTIVE = self.dir / "colors.py", self.dir / "active_theme"

    def test_write_roundtrip(self):
        start = wm_qtile.read()
        self.assertEqual(start[0], wm_qtile.DEFAULT_THEME)
        wm_qtile.write("Dracula", 20, 4)
        self.assertEqual(wm_qtile.read(), ("Dracula", 20, 4))
        compile(wm_qtile.CONFIG.read_text(), "config.py", "exec")
        wm_qtile.write(*start)
        self.assertFalse(wm_qtile.ACTIVE.exists())
        self.assertEqual(wm_qtile.CONFIG.read_text(), (self.src / "config.py").read_text())

    def test_other_lines_are_kept(self):
        text = wm_qtile.CONFIG.read_text().replace('"border_focus": colors[8]', '"border_focus": "#ff0000"', 1)
        wm_qtile.CONFIG.write_text(text)  # a value this tool does not write
        wm_qtile.write("Nord", 20, 4)
        wm_qtile.write(*wm_qtile.defaults())
        self.assertIn('"border_focus": "#ff0000"', wm_qtile.CONFIG.read_text())

    def test_broken_config_is_not_written(self):
        original = wm_qtile.CONFIG.read_text()
        broken = mock.patch.object(wm_qtile, "set_values", lambda text, gap, border: text + "\n  broken(\n")
        with broken, self.assertRaises(ValueError):
            wm_qtile.write("Dracula", 20, 4)
        self.assertEqual((self.dir / "config.py").read_text(), original)
        self.assertFalse((self.dir / "active_theme").exists())


class XmonadTest(WmTest):
    package, folder = "kiro-xmonad", "xmonad"

    def setUp(self):
        super().setUp()
        wm_xmonad.CONFIG_DIR, wm_xmonad.CONFIG = self.dir, self.dir / "xmonad.hs"
        wm_xmonad.SETTINGS = self.dir / "kiro-settings"
        wm_xmonad.PACKAGED = self.src / "kiro-settings"

    def test_settings_roundtrip(self):
        self.assertTrue(wm_xmonad.has_hook())
        own = wm_xmonad.packaged_defaults()
        wm_xmonad.save_settings({"gap": 20, "border": 6})
        self.assertEqual(wm_xmonad.settings(), {"gap": 20, "border": 6})
        wm_xmonad.reset_settings()
        self.assertEqual(wm_xmonad.settings(), own)
        self.assertEqual(wm_xmonad.SETTINGS.read_text(), (self.src / "kiro-settings").read_text())

    def test_other_lines_are_kept(self):
        wm_xmonad.set_values({"focused_border": "#ff0000"})  # a line Premium writes
        wm_xmonad.save_settings({"gap": 20, "border": 6})
        text = wm_xmonad.SETTINGS.read_text()
        self.assertIn("focused_border = #ff0000", text)
        self.assertIn("terminal = alacritty", text)
        self.assertEqual(text.count("gap ="), 1)

    def test_missing_file(self):
        wm_xmonad.SETTINGS.unlink()
        self.assertEqual(wm_xmonad.settings(), wm_xmonad.packaged_defaults())
        wm_xmonad.save_settings({"gap": 4, "border": 2})
        self.assertEqual(wm_xmonad.settings(), {"gap": 4, "border": 2})


if __name__ == "__main__":
    unittest.main()


class ChadwmRestartTest(unittest.TestCase):
    """A chadwm restart starts again the run.sh programs it took down (nm-applet quits with the tray)."""

    def test_run_lines_of_the_packaged_run_sh(self):
        src = Path.home() / "KIRO" / "kiro-chadwm" / "etc/skel/.config/chadwm/scripts/run.sh"
        if not src.is_file():
            self.skipTest("no kiro-chadwm source tree")
        found = wm_chadwm._RUN_LINE.findall(src.read_text(encoding="utf-8"))
        self.assertIn("nm-applet", found)
        self.assertIn("volctl", found)
        self.assertNotIn("pamac-tray", found)  # switched off (#run) in the packaged file
        self.assertFalse(any(cmd.startswith(("(", "{")) or "#" in cmd for cmd in found))

    def test_program_name_as_pgrep_sees_it(self):
        self.assertEqual(wm_chadwm._program("/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1"),
                         "polkit-gnome-au")
        self.assertEqual(wm_chadwm._program("variety -n"), "variety")
