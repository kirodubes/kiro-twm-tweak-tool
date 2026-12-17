#!/usr/bin/env python3
"""Kiro TWM Tweak Tool Free: display, wallpaper and per-WM settings for the Kiro X11 tiling window managers."""

import codecs
import os
import shutil
import sys

# A non-UTF-8 locale (e.g. latin-1 fr_BE) makes Python crash on non-ASCII output; re-exec in UTF-8 mode once.
if codecs.lookup(sys.getfilesystemencoding()).name != "utf-8":
    os.environ["PYTHONUTF8"] = "1"
    os.execv(sys.executable, [sys.executable, "-X", "utf8", *sys.argv])

# When the premium app is installed, Ctrl+Alt+H and the menu entry open that instead; --free opens this one anyway.
# --offer-key (the login prompt for Ctrl+Alt+H) always runs here, premium or not.
OFFER_KEY = "--offer-key" in sys.argv
if "--free" in sys.argv:
    sys.argv.remove("--free")
    # kept in the environment: the language switch's Restart now re-executes without --free, and then handed over to
    # Premium (VM, 2026-12-17)
    os.environ["KIRO_TWMTT_FREE"] = "1"
elif os.environ.get("KIRO_TWMTT_FREE") == "1":
    pass
elif not OFFER_KEY and (premium := shutil.which("kiro-twm-tweak-tool-premium")):
    os.execv(premium, [premium, *sys.argv[1:]])

# Resolve the symlink in /usr/bin so the modules next to the real file are found.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, Gtk  # noqa: E402

import gui  # noqa: E402
import log  # noqa: E402


class TweakApp(Gtk.Application):
    """Single-instance GTK application: a second launch raises the open window."""

    def __init__(self):
        super().__init__(application_id="be.kiroproject.TwmTweakTool")

    def do_activate(self):
        """Show the existing window or build the first one."""
        window = self.get_active_window()
        if window:
            window.present()
            return
        log.log_section("Kiro TWM Tweak Tool Free")
        provider = Gtk.CssProvider()
        provider.load_from_path(os.path.join(os.path.dirname(os.path.realpath(__file__)), "style.css"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        gui.build(self)


if __name__ == "__main__":
    if OFFER_KEY:
        import hotkey

        sys.exit(hotkey.main())
    sys.exit(TweakApp().run(sys.argv))
