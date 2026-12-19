# CLAUDE.md: kiro-twm-tweak-tool

## Project overview

Free GTK4 Python tweak tool for the Kiro X11 tiling window managers. See [README.md](./README.md). Runs as the
normal user. The one root step is `twm_root.py`, run through pkexec, and it only installs the rebuilt chadwm to
`/usr/local/bin/chadwm` (the ohmychadwm-tweak-tool `ott_root.py` pattern); never add other root escalation. Package recipe: `~/KIRO-PKG-BUILD-APPS/kiro-twm-tweak-tool`.

## Layout

```
usr/bin/kiro-twm-tweak-tool          symlink → ../share/kiro-twm-tweak-tool/kiro-twm-tweak-tool.py
usr/share/kiro-twm-tweak-tool/
├── kiro-twm-tweak-tool.py           entry point: UTF-8 guard, Gtk.Application (single instance)
├── gui.py                           window, sidebar, one page class per page
├── display.py                       xrandr query/apply, ~/.screenlayout/$USER.sh
├── wallpaper.py                     image list, feh apply, ~/.fehbg
├── wm_awesome.py                    awesome: theme line, kiro-settings.lua, hook, restart
├── wm_bspwm.py                      bspwm: kiro-settings.sh (run by bspwmrc), live bspc apply
├── wm_chadwm.py                     chadwm: config.def.h theme/gaps/border + bar.sh bar theme, make, install, restart
├── wm_hlwm.py                       herbstluftwm: kiro-settings.sh (run by autostart), live herbstclient apply
├── wm_i3.py                         i3: ATT theme blocks from *.theme, gaps/border values, i3-msg reload
├── wm_leftwm.py                     leftwm: themes/current link + theme.ron margin/border_width, LoadTheme or SoftReload
├── wm_qtile.py                      qtile: active_theme (same file as Super+Shift+T) + config.py margin/border_width
├── wm_dusk.py                       dusk: dusk.cfg colour schemes/gaps/borderpx values, `duskc run_command restart`
├── wm_xmonad.py                     xmonad: kiro-settings (read by xmonad.hs at start), `xmonad --restart`
├── hotkey.py                        Ctrl+Alt+H offer at login (`--offer-key`): per-WM check, shown change, write on Yes
├── twm_root.py                      pkexec helper: install the built chadwm to /usr/local/bin/chadwm, nothing else
├── style.css                        header look, same rules as alacritty-tweak-tool att.css
├── previews/<wm>/<theme>.jpg        theme pictures (awesome, i3, leftwm), taken over from ATT's Themer (2026-12-13)
├── i18n.py, log.py
etc/X11/xinit/xinitrc.d/90-kiro-twm-key.sh   starts `--offer-key` at login (sourced by Xsession; mode 755)
```

## Adding a WM (all nine Kiro X11 TWMs have a page: awesome, bspwm, chadwm, dusk, herbstluftwm, i3, leftwm, qtile
## since 2026-12-10, xmonad since 2026-12-19)

- One `wm_<name>.py` with the same shape as `wm_awesome.py` (`available()`, read/write, `running()`, reload), one
  page class in `gui.py`, one entry in `detect_wm()` and `build()`.
- Settings the tool writes go into a small file the WM config **loads**; the tool never rewrites the user's own
  config beyond a single line that ATT also edits (e.g. awesome's `chosen_theme`). The load hook ships in the
  `kiro-<wm>` package (and its `-nemesis` twin) first; existing users get an "Add settings hook" button.
- Update the README "Tiling window managers" table and `TWMS` in `gui.py` (the in-app Window managers page) in
  the same commit.
- Bind Ctrl+Alt+H to `kiro-twm-tweak-tool` in that WM (check for a clash first), update its `keybindings.txt` in
  the same commit, and add `kiro-twm-tweak-tool` to the `kiro-<wm>` PKGBUILD depends.

## Do not revert

- Display and Wallpaper rely on the shared Kiro X11 autostart conventions: `~/.screenlayout/$(whoami).sh` and
  `~/.fehbg`. Do not invent per-WM storage for them.
- `display.apply()` re-runs `~/.fehbg` after a mode change: without it the wallpaper stays drawn at the old size.
- `display.apply()` also restarts the running compositor (fastcompmgr, picom, xcompmgr) with its own arguments:
  a compositor keeps painting only the size it started with, so the rest of a bigger screen stayed black
  (2026-12-13, kirotux-i3 VM). Only the one on this `DISPLAY` (a nested Xephyr test runs under the same user),
  by PID, never `pkill` by name.
- Thumbnails must be exactly `THUMB_W x THUMB_H` (`_cover_thumb`): `Gtk.Picture` sizes itself from the texture.
- Resolutions sort width first, then height, both descending (Erik, 2026-12-10: "first number is decisive then
  second number"). Sorting by area put 2048x1152 below 1792x1344.
- Shell settings files (bspwm) quote every value: an unquoted `#5e81ac` is a comment. The WM config **runs** them
  (`sh file`), never sources them: a syntax error in a sourced file stops the rest of a POSIX sh config.
- Every `kiro-<wm>` recipe (and twin) depends on `kiro-twm-tweak-tool`; ohmychadwm does not (it has its own tool).
- No subprocess calls on the GTK main thread from a callback: use `run_bg()`.
- chadwm (learned from ohmychadwm-tweak-tool): edit the user's `~/.config/chadwm/chadwm/config.def.h` (one active
  theme include; `borderpx` and the four `gapp*` value lines only), `make clean` first (config.h is regenerated only
  when missing), install through `twm_root.py`, restart with `xdotool key super+shift+r` (the run.sh loop relaunches
  chadwm) and restart `bar.sh`. `/usr/local/bin/chadwm` is the user's own build: the first Apply puts it there
  (kiro-chadwm's post_install no longer seeds a copy, 2026-12-18, since that copy hid every later /usr/bin/chadwm
  update), so never offer to "remove the self-built chadwm". After a restart Variety is started again without `-n`.
- pkexec needs the session's polkit agent: test chadwm Apply from a process started inside the session
  (Ctrl+Alt+H via sxhkd), not over SSH ("Error creating textual authentication agent").
- After a WM restart that the tool triggers (chadwm), call `_remap_after_wm_restart(window)`: GTK4 stops
  redrawing the window when the WM under it restarts, and only a remap brings it back.
- dusk is runtime-configured (libconfig `dusk.cfg`), and libconfig refuses a setting defined twice, so the tool
  edits values in place (borderpx, gaps ih/iv/oh/ov, the fg/bg/border of the 13 `Scheme*` lines) and restarts with
  `duskc run_command restart`. Themes are palettes in `wm_dusk.THEMES` mapped onto the schemes like the shipped Kiro
  colours; applying Kiro must give back the packaged file byte for byte.
- `detect_wm()` matches whole session names ("chadwm" is part of "ohmychadwm", which has its own tool), and the
  session name wins over a running process: process checks only run when the session names no supported WM.
- xmonad (2026-12-19): the config is compiled Haskell, so the tool only writes key = value lines in
  `kiro-settings` (in place, every other line kept: Premium's colours, terminal, …) and runs `xmonad --restart`. The
  hook ships in kiro-xmonad; there is no Add-hook button (the tool never edits xmonad.hs). hotkey.py only reads
  xmonad.hs (OK or TAKEN), never writes it. The running WM is `xmonad-x86_64-l` (15-character process name).
- herbstluftwm follows the bspwm pattern (settings file run by `autostart` with `sh`, live `herbstclient`). Test it
  nested in Xephyr on the VM (`DISPLAY=:1`, `DESKTOP_SESSION=herbstluftwm`) when Erik is using the VM's session.
- i3 swaps the `##START/STOP THEMING WM` (and BAR, unless polybar runs) blocks from `<name>.theme` exactly like
  ATT's Themer, so the two tools agree; the theme is recognised by its `Theme name :` line (longest file-name
  prefix for older names like "ArcoLinux Pinky from ArcoLinux Coritani"). Since 2026-12-13 kiro-i3 ships `kiro-*.theme`;
  older configs keep `arcolinux-*.theme`, and `_Preview` falls back from `arcolinux-<x>` to the `kiro-<x>.jpg` picture. `for_window` only touches new windows, so
  Apply also sends `i3-msg [class=".*"] border pixel N` and `gaps … all set N`.
- **i3 polybar switch is premium** (Erik, 2026-12-13: "putting the polybar out of the free one and into premium").
  The free I3Page shows it greyed out (current state) with a Ko-fi button; the code (`pm_polybar.py`) lives only
  in Premium. Here `wm_i3.polybar_active()` stays: the theme swap must leave the i3bar BAR block alone while
  polybar runs. Never put the switch code back in this repo.
- **ATT's Themer page only points here** since 2026-12-13 (Erik): theming for awesome, chadwm, i3, leftwm and
  qtile lives in this tool; previews (`_Preview`, scaled to `PREVIEW_W x PREVIEW_H`, `SCALE_DOWN`) came along.
- Nested test on the VM when Erik uses its session: Xephyr `:1`, a separate `HOME` under /tmp and
  `dbus-run-session` (else the single-instance tool just raises Erik's window); clean up by `DISPLAY=:1` PIDs only.
- leftwm: values live per theme in `themes/<name>/theme.ron`; same theme → `leftwm command "LoadTheme …"` (live),
  other theme → repoint `themes/current` atomically + `leftwm command SoftReload` (re-runs the theme's `up`) and
  `_remap_after_wm_restart`. Every switch (`write()`) first runs the old theme's `down` (`_stop_current`) and
  repairs the new theme's scripts the way older community themes need it (executable bits, `up` loads
  `theme.ron`, `commands.pipe` → `leftwm command`, eww `-c`): users who installed a community theme before it went
  premium keep a working theme. `margin` may hold 1, 2 or 4 values; it is only rewritten when the gap changes, so a
  theme's uneven margin survives a switch. Pictures: the community README screenshots (BSD-3, notice in
  `previews/leftwm/SOURCES.md`).
- **leftwm community themes are premium** (Erik, 2026-12-13: "Ascent, Garden, Late-Night and Ocean-night all
  become premium themes"). The free LeftwmPage shows More themes greyed out (`PREMIUM_LEFTWM_THEMES`, names only)
  with a Ko-fi button; the catalogue/install/remove code (leftwm-theme) lives only in Premium's `pm_leftwm.py`.
  Never put it back in this repo. `wm_leftwm.py` stays identical in both apps.
- qtile: the palette goes through `~/.config/qtile/active_theme` (DoomOne = no file), exactly like
  `scripts/theme-switcher.sh`; config.py value edits are syntax-checked with `compile()` before the atomic replace
  (never `py_compile` with `cfile=os.devnull`: it refuses to replace /dev/null); restart
  `qtile cmd-obj -o cmd -f restart` + `_remap_after_wm_restart`. Border colours: `border_focus`/`border_normal` are
  `colors[8]`/`colors[0]` (follow the palette) or a fixed `"#rrggbb"`; the page stores a colour equal to the theme's
  own as "follow", and the page text explains that a fixed colour survives theme changes until Defaults.
- The app is called **Kiro TWM Tweak Tool Free** (`APP_NAME`; package and command stay `kiro-twm-tweak-tool`). The
  running WM's name is in the header row (`APP_NAME · Qtile`), never in a page: the Theme tab's heading is "Theme"
  (Erik, 2026-12-10).
- **Border colour is premium** (Erik, 2026-12-10: the first element of the premium X11 app, which keeps gaining
  elements). Free pages offer theme, gap and border width only, never a colour picker. They must also never reset a
  colour a user already has: bspwm/herbstluftwm rewrite only their own lines in `kiro-settings.sh` and keep every
  other line; qtile's `write()` changes only margin and border width.
- **Premium tabs here are text + a picture only** (Erik, 2026-12-10: "give the layout of the app but none of the .py
  files to process the code"; 2026-12-17: Border colours' greyed colour buttons dropped, the picture shows them):
  `PremiumFeaturePage` (description, screenshot, "Get Premium on Ko-fi" button to `PREMIUM_URL`, the Ko-fi shop
  until the product page exists). No greyed widgets, no reading or writing.
- **Every Premium tab has a greyed page here, with a picture** (Erik, 2026-12-17: "make sure we add new tabs to
  the free one to sell the app; text is one thing but an image might be valuable to convince people").
  Sidebar: the working pages first (Display, Wallpaper, Theme, Window managers), then every Premium page in
  Premium's own sidebar order (`_premium_feature_pages`; Border colours after More display settings). A new
  Premium tab gets its `PremiumFeaturePage` entry and its screenshot `previews/premium/<premium page id>.png`
  (PNG, a 1:1 640x352 crop of the page content; Desktop looks and Seasons: their look cards scaled to 800 px wide; Premium in English on the kirotux-awesome VM, `--page <id>`) in the same change. Welcome
  is the only Premium page without one (it greets buyers). Pictures only, never Premium code.
  A click on a picture opens Ko-fi (`_premium_picture`: hand pointer, tooltip, `.premium-badge`): people click the
  buttons in it, and a dead click frustrates. Pictures are PNG, shown 1:1 (pinned size, `ContentFit.SCALE_DOWN`).
- **Looks, Look and Dock are Premium pages** (2026-12-13): `PremiumFeaturePage` describes them in words with the
  Ko-fi button. Never add look, theme-pack, GTK/icon/cursor or dock code here. Since 2026-12-14 also Mouse &
  touchpad, Keyboard, Keys, More display settings, Windows, Startup apps, Default apps and App placement (Erik:
  every WM setting we add is Premium only); never add the code behind them here.
- **Every page sits in `_narrow()`** (a horizontal scrollbar only when needed): a tiling WM gives the window its
  tile, often a third of the screen, and the right side of every page was cut off (2026-12-14). Keep new pages
  inside it.
- **Handover:** `kiro-twm-tweak-tool.py` execs `kiro-twm-tweak-tool-premium` when it is on PATH (after the UTF-8
  re-exec, so `--free` survives); `--free` opens the free tool anyway.
- **No premium code in this repo, ever** (Erik, 2026-12-10: "the code that goes on the github can not contain any
  premium code"). Premium features live only in the private premium package; no colour pickers, no colour
  functions "for later", no unlock switches here. Mentioning the premium app in text is fine.
- Only the running WM's page is added to the sidebar, never two at once, and its tab is `_("Theme")`, never the WM
  name (Erik, 2026-12-10).
- **Ctrl+Alt+H offer** (Erik, 2026-12-13: "tell user we will write into their .config folder and ask permission
  to do so - show in code what will happen"): `hotkey.py` never writes without the user's Yes in a window that names
  the file and shows the exact lines (`+` added, `-` replaced). A Ctrl+Alt+H the user bound to something else is
  never touched or asked about; the only swap is Kiro's own old awesome shrink-gaps bind. Changing a WM's packaged
  bind means updating its formatter in `hotkey.py` and `tests/test_hotkey.py` too. The xinitrc.d file is sourced
  by Xsession: POSIX sh, no `set -e`, never block or exit (Kiro-HQ/TEMPLATE_EXCLUSIONS.md).
- Keep the Kiro header row (title, WM version, ♥ Support, Quit) like the other tweak tools; a new WM adds its
  version command to `_WM_VERSION` in `gui.py`.

## Translations (since 2026-12-17)

- 13 languages like Premium (`po/LINGUAS`); `po/make-mo.sh` extracts gui.py, hotkey.py and the entry point, merges
  and compiles `usr/share/locale/<lang>/LC_MESSAGES/kiro-twm-tweak-tool.mo` (committed, shipped as is). A new or
  changed `_()` string needs its 13 translations in the same change: first merge every local catalog as a
  compendium (Premium's, fish-tweak-tool's, ATT's …), then translate the rest with Premium's page names.
- `i18n.py`: saved choice in `~/.config/kiro-twm-tweak-tool/prefs.json` (`TWMTT_LANGUAGE` pins one for tests) >
  system language > English; `_language_controls()` in `gui.py` is the header dropdown (same code in Premium, whose
  `i18n.py` passes `pm_i18n` through). `--free` is also kept in `KIRO_TWMTT_FREE` so Restart now stays free.

## Checks

`ruff check usr/ tests/`, `codespell` on changed files and `python3 -m unittest discover -s tests` before a
commit. Test GUI changes on a VM, never on Erik's screens.

- `tests/test_wm.py` (offline, a second): every `wm_*.py` reads, writes and writes back the packaged config from
  `~/KIRO/kiro-<wm>/etc/skel` (else `/etc/skel`) in a temp folder, through the real `write()` functions. A new WM
  module gets a test class here in the same commit.
- `TEST_PW=… tests/vm_real_session.py --pkg <built package> [--vm <VM>] <wm>…` (on the host): each WM in its real
  login on a QEMU VM (SDDM autologin drop-in, removed again), `vm_check.py` apply/defaults/screen in the session,
  Ctrl+Alt+H, screenshot to /tmp/twmtt-real/. kirotux-awesome has all eight kiro-<wm> since 2026-12-13: `--vm
  kirotux-awesome awesome bspwm chadwm dusk herbstluftwm i3 leftwm qtile`. Session env = `DISPLAY=:0` + the user's
  newest `/tmp/xauth_*` (qtile's own environ has no DISPLAY after it restarts itself).
- `tests/vm-nested-test.sh <wm>` (on the test VM, as the user, in a terminal): the WM's real login entry in Xephyr
  with a throw-away HOME and D-Bus session, Ctrl+Alt+H, then `tests/vm_check.py` sets values through the modules
  and reads them back from the running WM, and puts the packaged ones back. It refuses a WM whose autostart kills
  a helper (polybar, sxhkd, bar.sh, dusk-status.sh) that the live session runs: those `killall`s are not
  per-display. It checks the *installed* packages, so run it after the build is installed.
- Anything the tool starts detached (`setsid -f`) must end with the X session (`xprop -root -spy` wrapper), or it
  outlives the logout.
