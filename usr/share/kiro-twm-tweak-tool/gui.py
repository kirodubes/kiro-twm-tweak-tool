"""GTK4 pages: Display, Wallpaper and one page per X11 tiling WM."""

import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

import display
import log
import wallpaper
import wm_awesome
import wm_bspwm
import wm_chadwm
import wm_dusk
import wm_hlwm
import wm_i3
import wm_leftwm
import wm_qtile
import wm_xmonad
import i18n
from i18n import _

REVERT_SECONDS = 15
THUMB_W, THUMB_H = 200, 112
PREVIEW_W, PREVIEW_H = 400, 225
PREVIEWS = Path(__file__).resolve().parent / "previews"


def run_bg(func, *args, done=None):
    """Run func(*args) in a daemon thread, then done(result) on the GTK main loop."""

    def worker():
        try:
            result = func(*args)
        except Exception as error:  # a failed xrandr/feh/file write must not kill the thread silently
            log.log_error(str(error))
            result = None
        if done:
            GLib.idle_add(done, result)

    threading.Thread(target=worker, daemon=True).start()


def _cover_thumb(path):
    """Load path scaled to cover THUMB_W x THUMB_H and crop the centre, so every thumbnail has the same size."""
    _fmt, width, height = GdkPixbuf.Pixbuf.get_file_info(str(path))
    scale = max(THUMB_W / width, THUMB_H / height)
    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
        str(path), max(THUMB_W, round(width * scale)), max(THUMB_H, round(height * scale)), False
    )
    x = (pixbuf.get_width() - THUMB_W) // 2
    y = (pixbuf.get_height() - THUMB_H) // 2
    return pixbuf.new_subpixbuf(x, y, THUMB_W, THUMB_H).copy()


def _remap_after_wm_restart(window):
    # GTK4 stops redrawing an X11 window when chadwm restarts under it: the app keeps running but the window stays
    # frozen until it is mapped again (seen 2026-12-10 on the VM). Hide and show it once the new WM is up.
    def remap():
        window.set_visible(False)
        window.present()
        return GLib.SOURCE_REMOVE

    GLib.timeout_add(1500, remap)


def _page_box():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    for side in ("top", "bottom", "start", "end"):
        getattr(box, f"set_margin_{side}")(18)
    return box


def _title(text, subtitle):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    label = Gtk.Label(label=text, xalign=0)
    label.add_css_class("title-2")
    box.append(label)
    sub = Gtk.Label(label=subtitle, xalign=0, wrap=True)
    sub.add_css_class("dim-label")
    box.append(sub)
    return box


class _Preview:
    """A picture of the theme chosen in a dropdown, from previews/<wm>/<theme>.jpg; a label when there is none."""

    def __init__(self, wm):
        self.dir = PREVIEWS / wm
        self.wanted = None
        # SCALE_DOWN: CONTAIN would blow the picture up to the full page width.
        self.picture = Gtk.Picture(content_fit=Gtk.ContentFit.SCALE_DOWN, halign=Gtk.Align.START)
        self.picture.set_size_request(PREVIEW_W, PREVIEW_H)
        self.none = Gtk.Label(label=_("No preview for this theme."), xalign=0)
        self.none.add_css_class("dim-label")
        self.widget = Gtk.Stack(halign=Gtk.Align.START, hhomogeneous=False, vhomogeneous=False)
        self.widget.add_child(self.picture)
        self.widget.add_child(self.none)

    def show(self, name):
        path = self.dir / f"{name}.jpg" if name else None
        if path and not path.is_file() and name.startswith("arcolinux-"):
            # i3 configs from before 2026-12-13 keep their arcolinux-*.theme files; the pictures are named kiro-*.
            path = self.dir / f"kiro-{name[len('arcolinux-'):]}.jpg"
        self.wanted = path
        if not path or not path.is_file():
            self.widget.set_visible_child(self.none)
            return
        threading.Thread(target=self._load, args=(path,), daemon=True).start()

    def _load(self, path):
        try:
            # Scaled to the fixed size first: Gtk.Picture would ask for the JPG's own 800 px otherwise.
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), PREVIEW_W, PREVIEW_H, True)
            _ok, data = pixbuf.save_to_bufferv("png", [], [])
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
        except GLib.Error as error:
            log.log_warn(f"No preview {path}: {error.message}")
            return
        GLib.idle_add(self._set, path, texture)

    def _set(self, path, texture):
        if path == self.wanted:  # a later choice wins over a slow load
            self.picture.set_paintable(texture)
            self.widget.set_visible_child(self.picture)


# ── Display ──────────────────────────────────────────────────────────────────


class DisplayPage:
    """One row per connected output: resolution (largest first), refresh rate, Apply with a timed revert."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Display"), _("Changes are kept for the next login in ~/.screenlayout.")))
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.box.append(self.rows)
        self.status = Gtk.Label(xalign=0)
        self.box.append(self.status)
        self.reload()

    def reload(self):
        """Rebuild the rows from xrandr."""
        while child := self.rows.get_first_child():
            self.rows.remove(child)
        try:
            outputs = display.query()
        except Exception as error:
            self.status.set_text(_("Could not read the screens: {error}").format(error=error))
            return
        for output in outputs:
            if output["modes"]:
                self.rows.append(self._row(output))

    def _row(self, output):
        grid = Gtk.Grid(column_spacing=12, row_spacing=6)
        name = output["name"] + (_(" (primary)") if output["primary"] else "")
        grid.attach(Gtk.Label(label=name, xalign=0, width_chars=16), 0, 0, 1, 1)

        modes = output["modes"]
        mode_dd = Gtk.DropDown.new_from_strings([m["name"] for m in modes])
        current = next((i for i, m in enumerate(modes) if m["name"] == output["current_mode"]), 0)
        mode_dd.set_selected(current)
        grid.attach(mode_dd, 1, 0, 1, 1)

        rate_list = Gtk.StringList()
        rate_dd = Gtk.DropDown(model=rate_list)
        grid.attach(rate_dd, 2, 0, 1, 1)

        def fill_rates(_widget=None, _pspec=None):
            rates = modes[mode_dd.get_selected()]["rates"]
            rate_list.splice(0, rate_list.get_n_items(), [f"{r} Hz" for r in rates])
            pick = rates.index(output["current_rate"]) if output["current_rate"] in rates else 0
            rate_dd.set_selected(pick)

        fill_rates()
        mode_dd.connect("notify::selected", fill_rates)

        apply_btn = Gtk.Button(label=_("Apply"))
        apply_btn.connect("clicked", self._on_apply, output, mode_dd, rate_dd)
        grid.attach(apply_btn, 3, 0, 1, 1)
        return grid

    def _on_apply(self, _widget, output, mode_dd, rate_dd):
        mode = output["modes"][mode_dd.get_selected()]
        rates = mode["rates"]
        rate = rates[rate_dd.get_selected()] if rates else None
        previous = (output["current_mode"], output["current_rate"])

        def done(ok):
            if ok:
                self._confirm(output["name"], previous)
            else:
                self.status.set_text(_("xrandr refused {mode} on {output}.").format(mode=mode["name"], output=output["name"]))

        run_bg(display.apply, output["name"], mode["name"], rate, done=done)

    def _confirm(self, output_name, previous):
        dialog = Gtk.Window(transient_for=self.window, modal=True, title=_("Keep this resolution?"))
        dialog.set_default_size(380, -1)
        box = _page_box()
        label = Gtk.Label(wrap=True)
        box.append(label)
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
        revert_btn = Gtk.Button(label=_("Revert"))
        keep_btn = Gtk.Button(label=_("Keep"))
        keep_btn.add_css_class("suggested-action")
        buttons.append(revert_btn)
        buttons.append(keep_btn)
        box.append(buttons)
        dialog.set_child(box)

        state = {"left": REVERT_SECONDS, "done": False}

        def finish(keep):
            if state["done"]:
                return
            state["done"] = True
            dialog.destroy()
            if keep:
                run_bg(display.save_layout, done=lambda _r: self._after(_("Resolution saved for the next login.")))
            else:
                run_bg(display.apply, output_name, *previous, done=lambda _r: self._after(_("Resolution reverted.")))

        def tick():
            if state["done"]:
                return False
            if state["left"] <= 0:
                finish(False)
                return False
            label.set_text(_("Reverting in {n} seconds unless you keep it.").format(n=state["left"]))
            state["left"] -= 1
            return True

        revert_btn.connect("clicked", lambda _widget: finish(False))
        keep_btn.connect("clicked", lambda _widget: finish(True))
        dialog.connect("close-request", lambda _widget: finish(False) or False)
        tick()
        GLib.timeout_add_seconds(1, tick)
        dialog.present()

    def _after(self, message):
        self.status.set_text(message)
        self.reload()


# ── Wallpaper ────────────────────────────────────────────────────────────────


class WallpaperPage:
    """Thumbnail grid of the installed wallpapers; a click sets one with feh."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Wallpaper"), _("Click a picture to set it. It comes back at the next login.")))

        bar = Gtk.Box(spacing=12)
        bar.append(Gtk.Label(label=_("Fit")))
        self.mode_keys = list(wallpaper.MODES)
        self.mode_dd = Gtk.DropDown.new_from_strings(self.mode_keys)
        bar.append(self.mode_dd)
        choose = Gtk.Button(label=_("Choose file…"))
        choose.connect("clicked", self._on_choose)
        bar.append(choose)
        self.box.append(bar)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.box.append(self.status)
        if wallpaper.variety_running():
            note = Gtk.Label(xalign=0, wrap=True, label=_("Variety is running and will change the wallpaper again."))
            note.add_css_class("dim-label")
            self.box.append(note)

        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, max_children_per_line=12)
        self.flow.set_valign(Gtk.Align.START)
        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_child(self.flow)
        self.box.append(scroll)

        self._show_current()
        self._fill()

    def _show_current(self):
        path = wallpaper.current()
        self.status.set_text(_("Current: {name}").format(name=path.name) if path else "")

    def _fill(self):
        pictures = []
        for path in wallpaper.images():
            picture = Gtk.Picture(content_fit=Gtk.ContentFit.COVER)
            picture.set_size_request(THUMB_W, THUMB_H)
            button = Gtk.Button(child=picture, tooltip_text=str(path), halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
            button.connect("clicked", lambda _widget, p=path: self._apply(p))
            self.flow.append(button)
            pictures.append((path, picture))
        threading.Thread(target=self._load_thumbs, args=(pictures,), daemon=True).start()

    @staticmethod
    def _load_thumbs(pictures):
        for path, picture in pictures:
            try:
                pixbuf = _cover_thumb(path)
                _ok, data = pixbuf.save_to_bufferv("png", [], [])
                texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
            except GLib.Error as error:
                log.log_warn(f"No thumbnail for {path}: {error.message}")
                continue
            GLib.idle_add(picture.set_paintable, texture)

    def _apply(self, path):
        mode = self.mode_keys[self.mode_dd.get_selected()]

        def done(ok):
            if ok:
                self._show_current()
            else:
                self.status.set_text(_("feh could not set {name}.").format(name=path.name))

        run_bg(wallpaper.apply, path, mode, done=done)

    def _on_choose(self, _widget):
        dialog = Gtk.FileDialog(title=_("Choose a wallpaper"))
        filt = Gtk.FileFilter()
        filt.set_name(_("Images"))
        filt.add_pixbuf_formats()
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filt)
        dialog.set_filters(filters)

        def picked(dlg, result):
            try:
                file = dlg.open_finish(result)
            except GLib.Error:
                return
            if file and file.get_path():
                self._apply(Path(file.get_path()))

        dialog.open(self.window, None, picked)


# ── Awesome ──────────────────────────────────────────────────────────────────


class AwesomePage:
    """Theme, useless gap and border width for awesome."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Theme, gaps and borders. Awesome restarts to show them.")))
        self.status = Gtk.Label(xalign=0, wrap=True)

        if not wm_awesome.RC.is_file():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/awesome/rc.lua found.")))
            return

        self.theme_names = wm_awesome.themes()
        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Theme"), xalign=0), 0, 0, 1, 1)
        self.theme_dd = Gtk.DropDown.new_from_strings(self.theme_names)
        index = wm_awesome.chosen_index()
        if index and 0 < index <= len(self.theme_names):
            self.theme_dd.set_selected(index - 1)
        self.theme_dd.connect("notify::selected", self._on_theme_changed)
        grid.attach(self.theme_dd, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 1, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 30, 1)
        grid.attach(self.gap, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 2, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 2, 1, 1)
        self.box.append(grid)
        self.preview = _Preview("awesome")
        self.box.append(self.preview.widget)
        self.preview.show(self._theme())

        self.hook_bar = Gtk.Box(spacing=12)
        self.hook_bar.append(
            Gtk.Label(wrap=True, xalign=0, hexpand=True, label=_("Your rc.lua does not load the gap and border settings yet."))
        )
        hook_btn = Gtk.Button(label=_("Add settings hook"))
        hook_btn.connect("clicked", self._on_add_hook)
        self.hook_bar.append(hook_btn)
        self.box.append(self.hook_bar)

        buttons = Gtk.Box(spacing=12)
        apply_btn = Gtk.Button(label=_("Apply"))
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", self._on_apply)
        reset_btn = Gtk.Button(label=_("Theme defaults"))
        reset_btn.connect("clicked", self._on_reset)
        buttons.append(apply_btn)
        buttons.append(reset_btn)
        self.box.append(buttons)
        self.box.append(self.status)

        self._load_values()
        self._update_hook_state()

    def _theme(self):
        return self.theme_names[self.theme_dd.get_selected()] if self.theme_names else ""

    def _load_values(self):
        gap, border = wm_awesome.settings(self._theme())
        self.gap.set_value(gap)
        self.border.set_value(border)

    def _update_hook_state(self):
        hooked = wm_awesome.has_hook()
        self.hook_bar.set_visible(not hooked)
        self.gap.set_sensitive(hooked)
        self.border.set_sensitive(hooked)

    def _on_theme_changed(self, _widget, _pspec):
        self.preview.show(self._theme())
        if not wm_awesome.SETTINGS.is_file():
            self._load_values()

    def _on_add_hook(self, _widget):
        if wm_awesome.add_hook():
            self.status.set_text(_("Hook added. A backup is in rc.lua-bak."))
        self._update_hook_state()

    def _restart(self):
        if not wm_awesome.running():
            return _("Saved. You see it the next time you log in to awesome.")
        if wm_awesome.restart():
            return _("Saved. Awesome restarted.")
        return _("Saved. Restart awesome to see it (awesome-client is missing).")

    def _on_apply(self, _widget):
        index = self.theme_dd.get_selected() + 1
        gap, border = self.gap.get_value_as_int(), self.border.get_value_as_int()
        hooked = wm_awesome.has_hook()

        def work():
            wm_awesome.set_theme(index)
            if hooked:
                wm_awesome.save_settings(gap, border)
            return self._restart()

        run_bg(work, done=lambda msg: self.status.set_text(msg or _("Something went wrong, see the terminal.")))

    def _on_reset(self, _widget):
        wm_awesome.reset_settings()
        self._load_values()
        run_bg(self._restart, done=lambda msg: self.status.set_text(msg or ""))


# ── bspwm ────────────────────────────────────────────────────────────────────


class BspwmPage:
    """Gap and border width for bspwm, applied live with bspc."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Gap between windows and border width. They change at once, no restart.")))
        self.status = Gtk.Label(xalign=0, wrap=True)

        if not wm_bspwm.RC.is_file():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/bspwm/bspwmrc found.")))
            return

        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 0, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 1, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 1, 1, 1)
        self.box.append(grid)

        self.hook_bar = Gtk.Box(spacing=12)
        self.hook_bar.append(
            Gtk.Label(wrap=True, xalign=0, hexpand=True, label=_("Your bspwmrc does not load these settings at login yet."))
        )
        hook_btn = Gtk.Button(label=_("Add settings hook"))
        hook_btn.connect("clicked", self._on_add_hook)
        self.hook_bar.append(hook_btn)
        self.box.append(self.hook_bar)

        buttons = Gtk.Box(spacing=12)
        apply_btn = Gtk.Button(label=_("Apply"))
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", self._on_apply)
        reset_btn = Gtk.Button(label=_("Defaults"))
        reset_btn.connect("clicked", self._on_reset)
        buttons.append(apply_btn)
        buttons.append(reset_btn)
        self.box.append(buttons)
        self.box.append(self.status)

        self._show(wm_bspwm.settings())
        self.hook_bar.set_visible(not wm_bspwm.has_hook())

    def _show(self, values):
        self.gap.set_value(values["window_gap"])
        self.border.set_value(values["border_width"])

    def _values(self):
        return {
            "window_gap": self.gap.get_value_as_int(),
            "border_width": self.border.get_value_as_int(),
        }

    def _on_add_hook(self, _widget):
        if wm_bspwm.add_hook():
            self.status.set_text(_("Hook added. A backup is in bspwmrc-bak."))
        self.hook_bar.set_visible(not wm_bspwm.has_hook())

    @staticmethod
    def _live(values):
        if not wm_bspwm.running():
            return _("Saved. You see it the next time you log in to bspwm.")
        if wm_bspwm.apply_live(values):
            return _("Saved and applied.")
        return _("Saved, but bspc refused a value; see the terminal.")

    def _on_apply(self, _widget):
        values = self._values()

        def work():
            wm_bspwm.save_settings(values)
            return self._live(values)

        run_bg(work, done=lambda msg: self.status.set_text(msg or _("Something went wrong, see the terminal.")))

    def _on_reset(self, _widget):
        wm_bspwm.reset_settings()
        values = wm_bspwm.rc_defaults()
        self._show(values)
        run_bg(self._live, values, done=lambda msg: self.status.set_text(msg or ""))


# ── chadwm ───────────────────────────────────────────────────────────────────


class ChadwmPage:
    """Colour theme, bar colours, gaps and border for chadwm: edit config.def.h, compile, install, restart."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Colour theme, bar colours, gaps and border. chadwm is rebuilt and restarts; "
                                           "installing it asks for your password once.")))
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)

        if not wm_chadwm.ready():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/chadwm found. Log in to chadwm once first.")))
            return

        self.themes = wm_chadwm.themes()
        self.bars = wm_chadwm.bar_themes()
        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Colour theme"), xalign=0), 0, 0, 1, 1)
        self.theme_dd = Gtk.DropDown.new_from_strings(self.themes)
        grid.attach(self.theme_dd, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Bar colours"), xalign=0), 0, 1, 1, 1)
        self.bar_dd = Gtk.DropDown.new_from_strings(self.bars)
        grid.attach(self.bar_dd, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 2, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 2, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 3, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 3, 1, 1)
        self.box.append(grid)

        buttons = Gtk.Box(spacing=12)
        self.apply_btn = Gtk.Button(label=_("Apply"))
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.connect("clicked", self._on_apply)
        self.spinner = Gtk.Spinner()
        buttons.append(self.apply_btn)
        buttons.append(self.spinner)
        self.box.append(buttons)
        self.box.append(self.status)

        self._load()
        self.theme_dd.connect("notify::selected", self._on_theme_changed)

    def _load(self):
        theme = wm_chadwm.active_theme()
        if theme in self.themes:
            self.theme_dd.set_selected(self.themes.index(theme))
        bar = wm_chadwm.bar_theme()
        if bar in self.bars:
            self.bar_dd.set_selected(self.bars.index(bar))
        gap, border = wm_chadwm.values()
        self.gap.set_value(gap)
        self.border.set_value(border)

    def _on_theme_changed(self, _widget, _pspec):
        name = self.themes[self.theme_dd.get_selected()]
        if name in self.bars:
            self.bar_dd.set_selected(self.bars.index(name))

    def _busy(self, busy, message=""):
        self.apply_btn.set_sensitive(not busy)
        self.spinner.set_spinning(busy)
        if message:
            self.status.set_text(message)

    def _on_apply(self, _widget):
        theme = self.themes[self.theme_dd.get_selected()]
        bar = self.bars[self.bar_dd.get_selected()] if self.bars else wm_chadwm.bar_theme()
        gap, border = self.gap.get_value_as_int(), self.border.get_value_as_int()
        self._busy(True, _("Building chadwm…"))

        def work():
            wm_chadwm.write(theme, bar, gap, border)
            ok, out = wm_chadwm.compile_wm()
            if not ok:
                return _("The build failed, your running chadwm is unchanged:") + "\n" + out
            ok, out = wm_chadwm.install()
            if not ok:
                return _("Not installed (password refused?). Your running chadwm is unchanged.") + "\n" + out
            if not wm_chadwm.running():
                return _("Saved and installed. You see it the next time you log in to chadwm.")
            if wm_chadwm.restart():
                return _("Saved, installed and restarted.")
            return _("Saved and installed. Press Super+Shift+R to restart chadwm (xdotool is missing).")

        def done(msg):
            self._busy(False, msg or _("Something went wrong, see the terminal."))
            _remap_after_wm_restart(self.window)

        run_bg(work, done=done)


class DuskPage:
    """Colour theme, gaps and border for dusk: edit dusk.cfg in place, then restart dusk (no compile)."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Colour theme, gaps and border. dusk restarts in place; your windows stay.")))
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)

        if not wm_dusk.ready():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/dusk/dusk.cfg found. Log in to dusk once first.")))
            return

        self.themes = list(wm_dusk.THEMES)
        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Colour theme"), xalign=0), 0, 0, 1, 1)
        self.theme_dd = Gtk.DropDown.new_from_strings(self.themes + [_("Custom (keep my colours)")])
        grid.attach(self.theme_dd, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 1, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 2, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 2, 1, 1)
        self.box.append(grid)

        buttons = Gtk.Box(spacing=12)
        self.apply_btn = Gtk.Button(label=_("Apply"))
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.connect("clicked", self._on_apply)
        defaults = Gtk.Button(label=_("Defaults"))
        defaults.connect("clicked", self._on_defaults)
        buttons.append(self.apply_btn)
        buttons.append(defaults)
        self.box.append(buttons)
        self.box.append(self.status)
        self._show(*wm_dusk.read())

    def _show(self, theme, gap, border):
        self.theme_dd.set_selected(self.themes.index(theme) if theme in self.themes else len(self.themes))
        self.gap.set_value(gap)
        self.border.set_value(border)

    def _on_defaults(self, _widget):
        self._show(*wm_dusk.defaults())
        self.status.set_text(_("Packaged values filled in; press Apply to use them."))

    def _on_apply(self, _widget):
        selected = self.theme_dd.get_selected()
        theme = self.themes[selected] if selected < len(self.themes) else None
        gap, border = self.gap.get_value_as_int(), self.border.get_value_as_int()
        self.apply_btn.set_sensitive(False)

        def work():
            wm_dusk.write(theme, gap, border)
            if not wm_dusk.running():
                return _("Saved. You see it the next time you log in to dusk.")
            if wm_dusk.restart():
                return _("Saved and restarted.")
            return _("Saved. Press Super+Shift+R to restart dusk.")

        def done(msg):
            self.apply_btn.set_sensitive(True)
            self.status.set_text(msg or _("Something went wrong, see the terminal."))
            _remap_after_wm_restart(self.window)

        run_bg(work, done=done)


class HlwmPage:
    """Gap and border width for herbstluftwm, applied live with herbstclient."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Gap between windows and border width. They change at once, no restart.")))
        self.status = Gtk.Label(xalign=0, wrap=True)

        if not wm_hlwm.AUTOSTART.is_file():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/herbstluftwm/autostart found.")))
            return

        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 0, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 1, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 1, 1, 1)
        self.box.append(grid)

        self.hook_bar = Gtk.Box(spacing=12)
        self.hook_bar.append(
            Gtk.Label(wrap=True, xalign=0, hexpand=True, label=_("Your autostart does not load these settings at login yet."))
        )
        hook_btn = Gtk.Button(label=_("Add settings hook"))
        hook_btn.connect("clicked", self._on_add_hook)
        self.hook_bar.append(hook_btn)
        self.box.append(self.hook_bar)

        buttons = Gtk.Box(spacing=12)
        apply_btn = Gtk.Button(label=_("Apply"))
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", self._on_apply)
        reset_btn = Gtk.Button(label=_("Defaults"))
        reset_btn.connect("clicked", self._on_reset)
        buttons.append(apply_btn)
        buttons.append(reset_btn)
        self.box.append(buttons)
        self.box.append(self.status)

        self._show(wm_hlwm.settings())
        self.hook_bar.set_visible(not wm_hlwm.has_hook())

    def _show(self, values):
        self.gap.set_value(values["gap"])
        self.border.set_value(values["border"])

    def _values(self):
        return {
            "gap": self.gap.get_value_as_int(),
            "border": self.border.get_value_as_int(),
        }

    def _on_add_hook(self, _widget):
        if wm_hlwm.add_hook():
            self.status.set_text(_("Hook added. A backup is in autostart-bak."))
        self.hook_bar.set_visible(not wm_hlwm.has_hook())

    @staticmethod
    def _live(values):
        if not wm_hlwm.running():
            return _("Saved. You see it the next time you log in to herbstluftwm.")
        if wm_hlwm.apply_live(values):
            return _("Saved and applied.")
        return _("Saved, but herbstclient refused a value; see the terminal.")

    def _on_apply(self, _widget):
        values = self._values()

        def work():
            wm_hlwm.save_settings(values)
            return self._live(values)

        run_bg(work, done=lambda msg: self.status.set_text(msg or _("Something went wrong, see the terminal.")))

    def _on_reset(self, _widget):
        wm_hlwm.reset_settings()
        values = wm_hlwm.autostart_defaults()
        self._show(values)
        run_bg(self._live, values, done=lambda msg: self.status.set_text(msg or ""))


class XmonadPage:
    """Gap and border width for xmonad: kiro-settings, then xmonad --restart (windows stay)."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Gap between windows and border width. xmonad restarts in place; your "
                                             "windows stay.")))
        self.status = Gtk.Label(xalign=0, wrap=True)

        if not wm_xmonad.has_hook():
            self.box.append(Gtk.Label(xalign=0, wrap=True,
                                      label=_("No ~/.config/xmonad/kiro-settings found. Log in to xmonad once first.")))
            return

        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 0, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 1, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 1, 1, 1)
        self.box.append(grid)

        buttons = Gtk.Box(spacing=12)
        apply_btn = Gtk.Button(label=_("Apply"))
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", self._on_apply)
        reset_btn = Gtk.Button(label=_("Defaults"))
        reset_btn.connect("clicked", self._on_reset)
        buttons.append(apply_btn)
        buttons.append(reset_btn)
        self.box.append(buttons)
        self.box.append(self.status)

        self._show(wm_xmonad.settings())

    def _show(self, values):
        self.gap.set_value(values["gap"])
        self.border.set_value(values["border"])

    def _values(self):
        return {"gap": self.gap.get_value_as_int(), "border": self.border.get_value_as_int()}

    @staticmethod
    def _live():
        if not wm_xmonad.running():
            return _("Saved. You see it the next time you log in to xmonad.")
        if wm_xmonad.restart():
            return _("Saved and restarted.")
        return _("Saved, but xmonad did not restart; press Super+Shift+R.")

    def _done(self, msg):
        self.status.set_text(msg or _("Something went wrong, see the terminal."))
        _remap_after_wm_restart(self.window)

    def _on_apply(self, _widget):
        values = self._values()

        def work():
            wm_xmonad.save_settings(values)
            return self._live()

        run_bg(work, done=self._done)

    def _on_reset(self, _widget):
        values = wm_xmonad.packaged_defaults()
        self._show(values)

        def work():
            wm_xmonad.reset_settings()
            return self._live()

        run_bg(work, done=self._done)


class I3Page:
    """Colour theme, gaps and border for i3: edit ~/.config/i3/config (the ATT theme blocks), then reload i3."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Colour theme, gaps and border. i3 reloads its config; your windows stay.")))
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)

        if not wm_i3.ready():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/i3/config found. Log in to i3 once first.")))
            return

        self.themes = wm_i3.themes()
        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Colour theme"), xalign=0), 0, 0, 1, 1)
        self.theme_dd = Gtk.DropDown.new_from_strings(self.themes + [_("Custom (keep my colours)")])
        grid.attach(self.theme_dd, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 1, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 2, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 2, 1, 1)
        # Premium preview (Erik, 2026-12-13: polybar is premium): the switch only shows the current bar, greyed out.
        grid.attach(Gtk.Label(label=_("Use polybar instead of i3bar"), xalign=0, sensitive=False), 0, 3, 1, 1)
        polybar = Gtk.Switch(halign=Gtk.Align.START, sensitive=False)
        polybar.set_active(wm_i3.polybar_active(wm_i3.CONFIG.read_text(encoding="utf-8")))
        grid.attach(polybar, 1, 3, 1, 1)
        self.box.append(grid)
        premium = Gtk.Box(spacing=12)
        note = Gtk.Label(xalign=0, wrap=True, hexpand=True,
                         label=_("Polybar in the place of i3bar works in Kiro TWM Tweak Tool Premium."))
        note.add_css_class("dim-label")
        premium.append(note)
        get = Gtk.Button(label=_("Get Premium on Ko-fi"), valign=Gtk.Align.CENTER)
        get.add_css_class("support-button")
        get.connect("clicked", lambda _widget: _open_url(window, premium_url()))
        premium.append(get)
        self.box.append(premium)
        self.preview = _Preview("i3")
        self.box.append(self.preview.widget)

        buttons = Gtk.Box(spacing=12)
        self.apply_btn = Gtk.Button(label=_("Apply"))
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.connect("clicked", self._on_apply)
        defaults = Gtk.Button(label=_("Defaults"))
        defaults.connect("clicked", self._on_defaults)
        buttons.append(self.apply_btn)
        buttons.append(defaults)
        self.box.append(buttons)
        self.box.append(self.status)
        self._show(*wm_i3.read())
        self.theme_dd.connect("notify::selected", self._on_theme_changed)

    def _show(self, theme, gap, border):
        self.theme_dd.set_selected(self.themes.index(theme) if theme in self.themes else len(self.themes))
        self.preview.show(theme)
        self.gap.set_value(gap)
        self.border.set_value(border)

    def _on_theme_changed(self, _widget, _pspec):
        selected = self.theme_dd.get_selected()
        self.preview.show(self.themes[selected] if selected < len(self.themes) else None)

    def _on_defaults(self, _widget):
        self._show(*wm_i3.defaults())
        self.status.set_text(_("Packaged values filled in; press Apply to use them."))

    def _on_apply(self, _widget):
        selected = self.theme_dd.get_selected()
        theme = self.themes[selected] if selected < len(self.themes) else None
        gap, border = self.gap.get_value_as_int(), self.border.get_value_as_int()
        self.apply_btn.set_sensitive(False)

        def work():
            wm_i3.write(theme, gap, border)
            if not wm_i3.running():
                return _("Saved. You see it the next time you log in to i3.")
            if wm_i3.reload(gap, border):
                return _("Saved and reloaded.")
            return _("Saved, but i3 refused part of it; see the terminal. Super+Shift+C reloads i3.")

        def done(msg):
            self.apply_btn.set_sensitive(True)
            self.status.set_text(msg or _("Something went wrong, see the terminal."))

        run_bg(work, done=done)


class LeftwmPage:
    """Theme, gap and border for leftwm: the themes/current link and that theme's theme.ron."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Theme, gaps and border. A gap or border change shows at once; "
                                           "another theme restarts leftwm in place, your windows stay.")))
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)

        if not wm_leftwm.ready():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/leftwm/themes found. Log in to leftwm once first.")))
            return

        self.themes = wm_leftwm.themes()
        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Theme"), xalign=0), 0, 0, 1, 1)
        self.theme_dd = Gtk.DropDown.new_from_strings(self.themes)
        grid.attach(self.theme_dd, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 1, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 2, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 2, 1, 1)
        self.box.append(grid)
        self.preview = _Preview("leftwm")
        self.box.append(self.preview.widget)

        buttons = Gtk.Box(spacing=12)
        self.apply_btn = Gtk.Button(label=_("Apply"))
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.connect("clicked", self._on_apply)
        defaults = Gtk.Button(label=_("Defaults"))
        defaults.connect("clicked", self._on_defaults)
        buttons.append(self.apply_btn)
        buttons.append(defaults)
        self.box.append(buttons)
        self.box.append(self.status)
        self._build_more_themes()
        self._show(*wm_leftwm.read())
        self.theme_dd.connect("notify::selected", self._on_theme_changed)

    def _build_more_themes(self):
        # Premium preview (Erik, 2026-12-13: every leftwm community theme is premium): layout only, greyed out.
        more = Gtk.Label(label=f"{_('More themes')} ({len(PREMIUM_LEFTWM_THEMES)})", xalign=0, margin_top=12,
                         sensitive=False)
        more.add_css_class("title-4")
        self.box.append(more)
        row = Gtk.Box(spacing=12)
        row.append(Gtk.DropDown.new_from_strings(list(PREMIUM_LEFTWM_THEMES)))
        row.append(Gtk.Button(label=_("Install and use")))
        row.append(Gtk.Button(label=_("Remove")))
        row.set_sensitive(False)
        self.box.append(row)
        premium = Gtk.Box(spacing=12)
        note = Gtk.Label(xalign=0, wrap=True, hexpand=True,
                         label=_("{count} more leftwm themes come with Kiro TWM Tweak Tool Premium.").format(
                             count=len(PREMIUM_LEFTWM_THEMES)))
        note.add_css_class("dim-label")
        premium.append(note)
        get = Gtk.Button(label=_("Get Premium on Ko-fi"), valign=Gtk.Align.CENTER)
        get.add_css_class("support-button")
        get.connect("clicked", lambda _widget: _open_url(self.window, premium_url()))
        premium.append(get)
        self.box.append(premium)

    def _show(self, theme, gap, border):
        if theme in self.themes:
            self.theme_dd.set_selected(self.themes.index(theme))
        self.preview.show(theme)
        self.gap.set_value(gap)
        self.border.set_value(border)

    def _on_theme_changed(self, _widget, _pspec):
        if not self.themes:
            return
        name = self.themes[self.theme_dd.get_selected()]
        self.preview.show(name)
        ron = wm_leftwm.THEMES / name / "theme.ron"
        gap, border = wm_leftwm.values(ron.read_text(encoding="utf-8"))
        self.gap.set_value(gap)
        self.border.set_value(border)

    def _on_defaults(self, _widget):
        self._show(*wm_leftwm.defaults())
        self.status.set_text(_("Packaged values filled in; press Apply to use them."))

    def _on_apply(self, _widget):
        name = self.themes[self.theme_dd.get_selected()]
        gap, border = self.gap.get_value_as_int(), self.border.get_value_as_int()
        self.apply_btn.set_sensitive(False)
        restarted = []

        def work():
            moved = wm_leftwm.write(name, gap, border)
            if not wm_leftwm.running():
                return _("Saved. You see it the next time you log in to leftwm.")
            if moved:
                restarted.append(True)
                if wm_leftwm.soft_reload():
                    return _("Saved. leftwm restarted with the {name} theme.").format(name=name)
            elif wm_leftwm.load(name):
                return _("Saved and applied.")
            return _("Saved, but leftwm did not take it; press Super+Shift+R.")

        def done(msg):
            self.apply_btn.set_sensitive(True)
            self.status.set_text(msg or _("Something went wrong, see the terminal."))
            if restarted:
                _remap_after_wm_restart(self.window)

        run_bg(work, done=done)


class QtilePage:
    """Colour palette, gaps and border width for qtile: active_theme + config.py values, then a qtile restart."""

    def __init__(self, window):
        self.window = window
        self.box = _page_box()
        self.box.append(_title(_("Theme"), _("Colour theme, gaps and border width. qtile restarts in place; your "
                                          "windows stay. Super+Shift+T picks the same colour themes.")))
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)

        if not wm_qtile.ready():
            self.box.append(Gtk.Label(xalign=0, label=_("No ~/.config/qtile/config.py found. Log in to qtile once first.")))
            return

        self.themes = wm_qtile.themes()
        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.attach(Gtk.Label(label=_("Colour theme"), xalign=0), 0, 0, 1, 1)
        self.theme_dd = Gtk.DropDown.new_from_strings(self.themes)
        grid.attach(self.theme_dd, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_("Gap between windows"), xalign=0), 0, 1, 1, 1)
        self.gap = Gtk.SpinButton.new_with_range(0, 60, 1)
        grid.attach(self.gap, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label=_("Border width"), xalign=0), 0, 2, 1, 1)
        self.border = Gtk.SpinButton.new_with_range(0, 10, 1)
        grid.attach(self.border, 1, 2, 1, 1)
        self.box.append(grid)
        self.preview = _Preview("qtile")
        self.box.append(self.preview.widget)
        self.theme_dd.connect("notify::selected", self._on_theme_changed)

        buttons = Gtk.Box(spacing=12)
        self.apply_btn = Gtk.Button(label=_("Apply"))
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.connect("clicked", self._on_apply)
        defaults = Gtk.Button(label=_("Defaults"))
        defaults.connect("clicked", self._on_defaults)
        buttons.append(self.apply_btn)
        buttons.append(defaults)
        self.box.append(buttons)
        self.box.append(self.status)
        self._show(*wm_qtile.read())
        self._on_theme_changed(None, None)

    def _on_theme_changed(self, _widget, _pspec):
        index = self.theme_dd.get_selected()
        self.preview.show(self.themes[index] if 0 <= index < len(self.themes) else "")

    def _show(self, theme, gap, border):
        if theme in self.themes:
            self.theme_dd.set_selected(self.themes.index(theme))
        self.gap.set_value(gap)
        self.border.set_value(border)

    def _on_defaults(self, _widget):
        self._show(*wm_qtile.defaults())
        self.status.set_text(_("Packaged values filled in; press Apply to use them."))

    def _on_apply(self, _widget):
        theme = self.themes[self.theme_dd.get_selected()]
        gap, border = self.gap.get_value_as_int(), self.border.get_value_as_int()
        self.apply_btn.set_sensitive(False)
        restarted = []

        def work():
            try:
                wm_qtile.write(theme, gap, border)
            except ValueError as error:
                return _("Not saved: the changed config.py would not load. Nothing was changed.") + "\n" + str(error)
            if not wm_qtile.running():
                return _("Saved. You see it the next time you log in to qtile.")
            restarted.append(True)
            if wm_qtile.restart():
                return _("Saved and restarted.")
            return _("Saved. Press Super+Shift+R to restart qtile.")

        def done(msg):
            self.apply_btn.set_sensitive(True)
            self.status.set_text(msg or _("Something went wrong, see the terminal."))
            if restarted:
                _remap_after_wm_restart(self.window)

        run_bg(work, done=done)


# Where people get the premium app: the running WM's KiroTux product page (Erik, 2026-12-18), the shop for a WM that
# has no KiroTux edition yet.
PREMIUM_URL = "https://ko-fi.com/erikdubois/shop"
PREMIUM_PRODUCTS = {
    "awesome": "https://ko-fi.com/s/55d455f9ea",
    "bspwm": "https://ko-fi.com/s/495fed0637",
    "chadwm": "https://ko-fi.com/s/47cf8ce2e9",
    "dusk": "https://ko-fi.com/s/37b52d39f1",
    "herbstluftwm": "https://ko-fi.com/s/81705bfaec",
    "i3": "https://ko-fi.com/s/68b8a55411",
    "leftwm": "https://ko-fi.com/s/a6422f8387",
    "qtile": "https://ko-fi.com/s/be5994c992",
    "xmonad": "https://ko-fi.com/s/5ae9f3e0fb",
}


def premium_url():
    """Return the Ko-fi page that sells Premium for the running WM."""
    return PREMIUM_PRODUCTS.get(detect_wm(), PREMIUM_URL)
# Shown greyed out on the free leftwm page; Premium installs them (names only, no code).
# The Premium leftwm list: the Kiro themes it ships, then the community themes (leftwm-theme)
PREMIUM_LEFTWM_THEMES = (
    "kiro-arise", "kiro-db", "kiro-db-color-dev", "kiro-db-comic", "kiro-db-nemesis", "kiro-db-scifi",
    "kiro-db-scifi-star", "kiro-docky", "kiro-doublebar", "kiro-eden", "kiro-fancy", "kiro-forest",
    "kiro-grayblocks", "kiro-greyblocks", "kiro-halo", "kiro-material", "kiro-matrix", "kiro-mesh",
    "kiro-parker", "kiro-pi", "kiro-shades", "kiro-smooth", "kiro-space", "kiro-starwars", "Ascent", "Garden",
    "Late-Night", "Ocean-night", "Serika", "Zexanima",
)
# A screenshot of each Premium page (Premium's page id), so people see what they get, not only read it (Erik,
# 2026-12-17). PNG at 1:1 (JPEG blurred the text; Gtk.Picture shows the file at its own size); Desktop looks and
# Seasons show their grid of look cards (the selling point), scaled to 800 px. Pictures only, no Premium code.
PREMIUM_PICTURES = Path(__file__).resolve().parent / "previews" / "premium"


def _premium_picture(window, name):
    """Return the screenshot of Premium's page name (a click opens the Ko-fi page), or None when there is none."""
    path = PREMIUM_PICTURES / f"{name}.png"
    if not path.is_file():
        return None
    texture = Gdk.Texture.new_from_filename(str(path))
    picture = Gtk.Picture.new_for_paintable(texture)
    # 1:1, never stretched: the page gave it more room than its size and GTK scaled it up, blurring it (VM, 2026-12-17)
    picture.set_content_fit(Gtk.ContentFit.SCALE_DOWN)
    picture.set_can_shrink(False)
    picture.set_size_request(texture.get_width(), texture.get_height())
    # People click the buttons in the picture; a click that does nothing frustrates, so the whole picture is a link
    # to Ko-fi, with a hand pointer, a tooltip and a badge that say so (Erik, 2026-12-17).
    badge = Gtk.Label(label=_("Premium"), halign=Gtk.Align.END, valign=Gtk.Align.START, margin_top=8, margin_end=8)
    badge.add_css_class("premium-badge")
    overlay = Gtk.Overlay(child=picture)
    overlay.add_overlay(badge)
    overlay.set_cursor_from_name("pointer")
    overlay.set_tooltip_text(_("A picture of Kiro TWM Tweak Tool Premium. Click to get it on Ko-fi."))
    click = Gtk.GestureClick()
    click.connect("released", lambda *_args: _open_url(window, premium_url()))
    overlay.add_controller(click)
    # a frame and a caption: without them the picture's own sidebar looks like part of this window
    frame = Gtk.Frame(child=overlay, halign=Gtk.Align.START, valign=Gtk.Align.START, hexpand=False, vexpand=False)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    caption = Gtk.Label(label=_("This page in Kiro TWM Tweak Tool Premium:"), xalign=0)
    caption.add_css_class("dim-label")
    box.append(caption)
    box.append(frame)
    return box


class PremiumFeaturePage:
    """A premium page described in words, greyed out, with the Ko-fi button. Nothing here reads or writes settings."""

    def __init__(self, window, title, subtitle, points, picture=None):
        self.box = _page_box()
        self.box.append(_title(title, subtitle))
        items = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, sensitive=False)
        for point in points:
            items.append(Gtk.Label(label="•  " + point, xalign=0, wrap=True, max_width_chars=90))
        self.box.append(items)
        shot = _premium_picture(window, picture) if picture else None
        if shot:
            self.box.append(shot)
        note = Gtk.Label(xalign=0, wrap=True, max_width_chars=90)
        note.set_markup("<b>" + GLib.markup_escape_text(_("This page works in Kiro TWM Tweak Tool Premium.")) + "</b> "
                        + GLib.markup_escape_text(_("This free tool only shows what it adds.")))
        self.box.append(note)
        get = Gtk.Button(label=_("Get Premium on Ko-fi"), halign=Gtk.Align.START)
        get.add_css_class("support-button")
        get.connect("clicked", lambda _widget: _open_url(window, premium_url()))
        self.box.append(get)


def _narrow(widget):
    """Wrap a page so the window fits a tiling WM's tile: a horizontal scrollbar only when the page is wider."""
    # the widest page asked 754 px with the sidebar; i3 often gives the window a third of the screen (~630 px) and
    # the right side of every page was cut off (kirotux-awesome VM, 2026-12-14)
    scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC, vscrollbar_policy=Gtk.PolicyType.NEVER,
                                  hexpand=True, vexpand=True)
    scroller.set_child(widget)
    return scroller


def _premium_feature_pages(window):
    """Return [(name, title, page)] of the Premium pages this free tool only describes."""
    return [
        ("looks", _("Desktop looks"), PremiumFeaturePage(window, _("Desktop looks"),
                                                         _("A whole desktop look in one click."), [
            _("More than 200 ready-made looks: the theme of your apps, window colours, icons, cursor, wallpaper, "
              "terminal colours and a dock, all at once."),
            _("Looks for every season and holiday."),
            _("Save your own look, export it to a file and import it on another computer; back to your previous "
              "look with one click."),
            _("Mix looks, find a look for any picture, and a look for the day and another for the evening."),
        ], picture="themes")),
        ("seasons", _("Seasons"), PremiumFeaturePage(window, _("Seasons"), _("A look for every season and holiday."), [
            _("Winter, Valentine, Carnival, Easter, spring, summer, autumn, Halloween and Christmas each bring new "
              "ready-made looks, each with its own painting."),
            _("One click sets the whole look, the login screen too; save a look you like to keep it after the "
              "season."),
        ], picture="seasons")),
        ("look", _("App theme"), PremiumFeaturePage(window, _("App theme"),
                                                    _("Theme, icons, cursor and font for every app."), [
            _("Pick the theme, icons, cursor and font of every app, light or dark, with previews."),
            _("Open apps change at once, no logging out."),
            _("Window colours of your window manager taken from a theme with one click."),
        ], picture="look")),
        ("displays-more", _("More display settings"), PremiumFeaturePage(
            window, _("More display settings"), _("Several screens, arranged the way they stand on your desk."), [
                _("Turn a screen on or off and pick the primary one."),
                _("Drag the screens into their places; Identify shows each screen's number on it."),
            ], picture="display")),
        ("dock", _("Dock"), PremiumFeaturePage(window, _("Dock"), _("A dock at the edge of your screen."), [
            _("A Plank dock at the bottom or on the left, with hundreds of dock themes; it starts at every login."),
        ], picture="dock")),
        ("windows", _("Windows"), PremiumFeaturePage(window, _("Windows"), _("How windows behave."), [
            _("Focus follows the mouse, or click a window first."),
            _("No gaps or border when a window is alone on its workspace."),
            _("The bar at the top or the bottom of the screen."),
        ], picture="windows")),
        ("tags", _("Workspace labels"), PremiumFeaturePage(window, _("Workspace labels"),
                                                           _("How the bar names your workspaces."), [
            _("Dots, numbers, Roman or Japanese numerals, letters, shapes, icons or words."),
            _("The keys stay the same, and one click brings your own labels back."),
            _("In every window manager here except i3."),
        ], picture="tags")),
        ("input", _("Mouse & touchpad"), PremiumFeaturePage(window, _("Mouse & touchpad"),
                                                            _("Pointer speed, tap to click and scrolling."), [
            _("Pointer speed, natural scrolling and left-handed buttons for the mouse."),
            _("Tap to click, natural scrolling and off while typing for the touchpad."),
            _("Used at once and kept for every login."),
        ], picture="input")),
        ("keyboard", _("Keyboard"), PremiumFeaturePage(window, _("Keyboard"), _("One or two keyboard layouts."), [
            _("Pick the layout you type with, and a second one to switch to with Alt+Shift."),
            _("Saved for the whole computer, the login screen too."),
        ], picture="keyboard")),
        ("startup", _("Startup apps"), PremiumFeaturePage(window, _("Startup apps"),
                                                          _("The programs that start when you log in."), [
            _("Switch each program your window manager starts at login on or off, by its plain name."),
            _("Add your own program, and remove it again."),
        ], picture="startup")),
        ("apps", _("Default apps"), PremiumFeaturePage(window, _("Default apps"),
                                                       _("Your terminal, file manager and browser."), [
            _("Pick the terminal and file manager that Super+Enter and Super+Shift+Enter open."),
            _("Pick the app for links, folders, text, pictures, video, music, PDF and mail."),
        ], picture="apps")),
        ("placement", _("App placement"), PremiumFeaturePage(window, _("App placement"),
                                                             _("Every app on its own workspace."), [
            _("Pick an app and the workspace it opens on, tiled, floating or centred."),
            _("On awesome and chadwm also the screen; it can start at login too."),
        ], picture="placement")),
        ("keys", _("Keys"), PremiumFeaturePage(window, _("Keys"), _("Every key of your window manager."), [
            _("All keys of your window manager in one list, grouped and searchable."),
        ], picture="keys")),
        ("update", _("Update & News"), PremiumFeaturePage(window, _("Update & News"),
                                                          _("Updates and news in the app."), [
            _("See when an update is ready and install it with one button; a terminal shows every step."),
            _("KiroTux News and Kiro News, newest first, in the app."),
        ], picture="update")),
        ("status", _("Status"), PremiumFeaturePage(window, _("Status"), _("Your desktop at a glance."), [
            _("Window manager, window colours, wallpaper, dock and whether open apps follow a look, in one list."),
            _("Which tools a look needs, found or missing."),
        ], picture="status")),
    ]

# ── Window managers ──────────────────────────────────────────────────────────

# One row per Kiro X11 tiling WM, alphabetical: (name, package, binary, has its own page). Keep in step with the
# README "Tiling window managers" table; a WM with its own page also has Ctrl+Alt+H.
TWMS = [
    ("awesome", "kiro-awesome", "awesome", True),
    ("bspwm", "kiro-bspwm", "bspwm", True),
    ("chadwm", "kiro-chadwm", "chadwm", True),
    ("dusk", "kiro-dusk", "dusk", True),
    ("herbstluftwm", "kiro-hlwm", "herbstluftwm", True),
    ("i3", "kiro-i3", "i3", True),
    ("leftwm", "kiro-leftwm", "leftwm", True),
    ("qtile", "kiro-qtile", "qtile", True),
    ("xmonad", "kiro-xmonad", "xmonad", True),
]


class WindowManagersPage:
    """Which Kiro X11 tiling WMs this tool covers, and which have their own tool."""

    def __init__(self, running):
        self.box = _page_box()
        self.box.append(
            _title(_("Window managers"), _("Display and Wallpaper work on every Kiro X11 tiling window manager, "
                                           "and each one has its own Theme page."))
        )
        grid = Gtk.Grid(column_spacing=24, row_spacing=8)
        heads = [_("Window manager"), _("Kiro package"), _("Own page"), _("Ctrl+Alt+H"), _("Installed")]
        for col, text in enumerate(heads):
            label = Gtk.Label(xalign=0)
            label.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
            grid.attach(label, col, 0, 1, 1)
        yes, no = _("yes"), _("not yet")
        for row, (name, package, binary, has_page) in enumerate(TWMS, start=1):
            installed = shutil.which(binary) is not None
            shown = name + (_(" (running)") if name == running else "")
            cells = [shown, package, yes if has_page else no, yes if has_page else no, _("yes") if installed else "—"]
            for col, text in enumerate(cells):
                label = Gtk.Label(label=text, xalign=0)
                if col == 0 and name == running:
                    label.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
                if col in (2, 3) and not has_page:
                    label.add_css_class("dim-label")
                grid.attach(label, col, row, 1, 1)
        self.box.append(grid)

        notes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=12)
        heading = Gtk.Label(xalign=0)
        heading.set_markup(f"<b>{GLib.markup_escape_text(_('Not covered here'))}</b>")
        notes.append(heading)
        for text in (
            _("ohmychadwm has its own app: ohmychadwm-tweak-tool."),
            _("Wayland tiling window managers are not X11, so this tool does not handle them. "
              "The KiroTux editions for Hyprland, Niri and Wayfire come with their own settings app."),
        ):
            notes.append(Gtk.Label(label="• " + text, xalign=0, wrap=True))
        self.box.append(notes)


# ── Window ───────────────────────────────────────────────────────────────────

_FUNDING = [
    ("GitHub Sponsors", "https://github.com/sponsors/erikdubois", _("best value — almost all goes to the project")),
    ("Ko-fi", "https://ko-fi.com/erikdubois", _("buy a coffee — one-off tip")),
    ("Patreon", "https://www.patreon.com/kiroproject", _("membership tiers + perks")),
    (_("YouTube membership"), "https://www.youtube.com/@ErikDubois/join", _("join on YouTube")),
    ("PayPal", "https://www.paypal.me/erikdubois", _("direct one-off")),
]

# Version command per WM; the first line of its output is shown in the header.
_WM_VERSION = {"awesome": ["awesome", "--version"], "bspwm": ["bspwm", "-v"], "chadwm": ["chadwm", "-v"],
               "dusk": ["dusk", "-v"],
               "herbstluftwm": ["herbstluftwm", "--version"],
               "i3": ["i3", "--version"],
               "leftwm": ["leftwm", "--version"],
               "qtile": ["qtile", "--version"],
               "xmonad": ["xmonad", "--version"]}


# Last resort when neither the default handler nor xdg-open opens a URL (same list as ATT's _KNOWN_BROWSERS).
_BROWSERS = ("firefox", "chromium", "brave", "librewolf", "vivaldi", "opera", "google-chrome-stable", "falkon",
             "qutebrowser", "epiphany", "thorium-browser")


def _open_url(_parent, url):
    # Not Gtk.UriLauncher: it asks the xdg-desktop-portal, which in a bare X11 WM session often has no working
    # OpenURI backend, and then nothing opens and nothing is reported (2026-12-17, Get Premium on Ko-fi on awesome).
    try:
        if Gio.AppInfo.launch_default_for_uri(url, None):
            return
    except GLib.Error as error:
        log.log_warn(f"No default browser opened {url}: {error.message}")
    threading.Thread(target=_open_url_fallback, args=(url,), daemon=True).start()


def _open_url_fallback(url):
    # xdg-open without a desktop waits for the browser it starts: still running after 5 s means it opened.
    for command in (["xdg-open", url], *([browser, url] for browser in _BROWSERS)):
        if not shutil.which(command[0]):
            continue
        try:
            process = subprocess.Popen(command, start_new_session=True, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if process.wait(timeout=5) == 0:
                return
        except subprocess.TimeoutExpired:
            return
        except OSError as error:
            log.log_warn(f"{command[0]} failed for {url}: {error}")
            continue
        log.log_warn(f"{command[0]} could not open {url}")
    log.log_error(f"No browser found to open {url}")


def _show_support_dialog(window):
    support_title = _("Support {product}").format(product="Kiro")
    dlg = Gtk.Window(title=support_title, transient_for=window, modal=True)
    dlg.set_default_size(440, -1)
    box = _page_box()

    heading = Gtk.Label(xalign=0)
    heading.set_markup(f"<b>{GLib.markup_escape_text(support_title)}</b>")
    box.append(heading)

    intro = Gtk.Label(xalign=0, wrap=True, max_width_chars=52)
    intro.add_css_class("info-label")
    intro.set_label(
        _("Our tools are built by one person, for the community — and kept free. "
          "If {product} saves you time, a little support keeps the work going. "
          "Thank you for being here.").format(product=APP_NAME)
    )
    box.append(intro)

    for name, url, note in _FUNDING:
        btn = Gtk.Button()
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        label = Gtk.Label(xalign=0)
        label.set_markup(f"<b>{name}</b>")
        sub = Gtk.Label(label=note, xalign=0)
        sub.add_css_class("info-label")
        content.append(label)
        content.append(sub)
        btn.set_child(content)
        btn.connect("clicked", lambda _w, u=url: _open_url(dlg, u))
        box.append(btn)

    close = Gtk.Button(label=_("Close"), halign=Gtk.Align.END)
    close.connect("clicked", lambda _w: dlg.close())
    box.append(close)
    dlg.set_child(box)
    dlg.present()


def _wm_version(wm):
    """Return e.g. "bspwm 0.9.12" for the running WM, or ""."""
    cmd = _WM_VERSION.get(wm)
    if not cmd:
        return ""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        out = (proc.stdout or proc.stderr).strip().splitlines()  # chadwm -v prints to stderr
    except (OSError, subprocess.TimeoutExpired):
        return ""
    first = (out[0] if out else "").replace(f"{wm}-", f"{wm} ", 1).replace(f"{wm} version ", f"{wm} ", 1)
    # "i3 version 4.25.1 © 2009 Michael …" -> "i3 4.25.1"
    first = re.split(r"\s+(?:©|\()", first, maxsplit=1)[0]
    return first if first.lower().startswith(wm) else f"{wm} {first}".strip()


APP_NAME = "Kiro TWM Tweak Tool Free"


def _language_controls():
    """Build the header-row language dropdown, its Restart now button and the saved note."""
    codes = [None, *i18n.available()]
    labels = [_("System ({language})").format(language=i18n.name(i18n.SYSTEM))]
    labels.extend(i18n.name(code) for code in codes[1:])
    dropdown = Gtk.DropDown.new_from_strings(labels)
    dropdown.set_tooltip_text(_("Language"))
    dropdown.set_valign(Gtk.Align.CENTER)
    dropdown.set_selected(codes.index(i18n.chosen()))
    note = Gtk.Label(xalign=1, wrap=True, visible=False)
    note.set_margin_end(12)
    restart = Gtk.Button(label=_("Restart now"), visible=False)
    restart.set_valign(Gtk.Align.CENTER)

    def on_language_changed(_dropdown, _pspec):
        code = codes[dropdown.get_selected()]
        i18n.save_choice(code)
        changed = (code or i18n.SYSTEM) != (i18n.ACTIVE or i18n.SYSTEM)
        note.set_text(_("Saved. The app shows the new language when it starts again.") if changed else "")
        note.set_visible(changed)
        restart.set_visible(changed)

    def on_restart(_widget):
        argv = [sys.executable, os.path.abspath(sys.argv[0]), *sys.argv[1:]]
        i18n.restore_environment()
        os.execv(sys.executable, argv)

    dropdown.connect("notify::selected", on_language_changed)
    restart.connect("clicked", on_restart)
    return dropdown, note, restart


def _header(window, wm):
    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    header.set_margin_start(12)
    header.set_margin_end(12)
    header.set_margin_top(10)
    header.set_margin_bottom(8)
    # The running WM's name sits here, not in the page titles (Erik, 2026-12-10).
    # i3 writes itself lowercase (Erik, 2026-12-17); every other WM name gets a capital.
    wm_name = wm if wm == "i3" else wm.capitalize()
    title = Gtk.Label(label=f"{APP_NAME} · {wm_name}" if wm else APP_NAME, xalign=0, hexpand=True)
    title.set_name("title")
    lbl_version = Gtk.Label(label=_wm_version(wm), valign=Gtk.Align.CENTER)
    lbl_version.add_css_class("info-label")
    btn_support = Gtk.Button(label=_("♥ Support"), tooltip_text=_("Support Kiro's development"))
    btn_support.add_css_class("support-button")
    btn_support.connect("clicked", lambda _w: _show_support_dialog(window))
    btn_quit = Gtk.Button(label=_("Quit"))
    btn_quit.connect("clicked", lambda _w: window.close())
    language, note, restart = _language_controls()
    for widget in (title, note, restart, lbl_version, language, btn_support, btn_quit):
        header.append(widget)
    return header



def detect_wm():
    """Return the running X11 WM's page name, or None."""
    # Whole names only: "chadwm" is part of "ohmychadwm", which has its own tool.
    session = set()
    for key in ("DESKTOP_SESSION", "XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP"):
        session.update(re.split(r"[:\s]+", os.environ.get(key, "").lower()))
    wms = (("awesome", wm_awesome), ("bspwm", wm_bspwm), ("chadwm", wm_chadwm), ("dusk", wm_dusk),
           ("herbstluftwm", wm_hlwm), ("i3", wm_i3), ("leftwm", wm_leftwm),
           ("qtile", wm_qtile), ("xmonad", wm_xmonad))
    # The session name decides; a running process only when the session names none of them.
    for name, _module in wms:
        if name in session:
            return name
    for name, module in wms:
        if module.running():
            return name
    return None


def build(app):
    """Create and show the main window."""
    window = Gtk.ApplicationWindow(application=app, title=APP_NAME)
    window.set_default_size(1000, 680)

    stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, hexpand=True)
    stack.add_titled(_narrow(DisplayPage(window).box), "display", _("Display"))
    stack.add_titled(_narrow(WallpaperPage(window).box), "wallpaper", _("Wallpaper"))
    # Only the running WM's page, never two at once (Erik, 2026-12-10).
    start = detect_wm()
    if wm_awesome.available() and start == "awesome":
        stack.add_titled(_narrow(AwesomePage(window).box), "awesome", _("Theme"))
    if wm_bspwm.available() and start == "bspwm":
        stack.add_titled(_narrow(BspwmPage(window).box), "bspwm", _("Theme"))
    if wm_chadwm.available() and start == "chadwm":
        stack.add_titled(_narrow(ChadwmPage(window).box), "chadwm", _("Theme"))
    if wm_dusk.available() and start == "dusk":
        stack.add_titled(_narrow(DuskPage(window).box), "dusk", _("Theme"))
    if wm_hlwm.available() and start == "herbstluftwm":
        stack.add_titled(_narrow(HlwmPage(window).box), "herbstluftwm", _("Theme"))
    if wm_i3.available() and start == "i3":
        stack.add_titled(_narrow(I3Page(window).box), "i3", _("Theme"))
    if wm_leftwm.available() and start == "leftwm":
        stack.add_titled(_narrow(LeftwmPage(window).box), "leftwm", _("Theme"))
    if wm_qtile.available() and start == "qtile":
        stack.add_titled(_narrow(QtilePage(window).box), "qtile", _("Theme"))
    if wm_xmonad.available() and start == "xmonad":
        stack.add_titled(_narrow(XmonadPage(window).box), "xmonad", _("Theme"))
    stack.add_titled(_narrow(WindowManagersPage(start).box), "window-managers", _("Window managers"))
    # The working pages above, then every Premium page greyed out in Premium's own sidebar order (Erik, 2026-12-17).
    for name, title, page in _premium_feature_pages(window):
        stack.add_titled(_narrow(page.box), name, title)
        if name == "displays-more" and start:
            preview = PremiumFeaturePage(window, _("Border colours"), _("The border colour of the focused window and "
                                                                        "of the other windows."), [
                _("Pick the border colour of the focused window and of the other windows, in every Kiro tiling WM."),
                _("Your own colours stay, also when you choose another colour theme on the Theme tab."),
            ], picture="border-colours")
            stack.add_titled(_narrow(preview.box), "border-colours", _("Border colours"))
    if start and stack.get_child_by_name(start):
        stack.set_visible_child_name(start)

    sidebar = Gtk.StackSidebar(stack=stack)
    sidebar.set_size_request(180, -1)
    pane = Gtk.Box(vexpand=True)
    pane.append(sidebar)
    pane.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    pane.append(stack)

    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    root.append(_header(window, start))
    root.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
    root.append(pane)
    window.set_child(root)
    window.present()
