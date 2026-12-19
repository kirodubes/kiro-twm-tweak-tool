# Changelog

## 2026.12.19

### What Changed
- **The Premium button on Dusk opens the KiroTux Dusk Ko-fi product** (released 2026-12-19), like on the other
  editions; `PREMIUM_PRODUCTS` in `gui.py`.
- **The Premium button on herbstluftwm opens the KiroTux Herbstluftwm Ko-fi product** (released 2026-12-19,
  https://ko-fi.com/s/81705bfaec); one more `PREMIUM_PRODUCTS` line in `gui.py`.
- **Greyed Workspace labels page: "In every window manager here except i3."** Premium's page now works on
  herbstluftwm, leftwm and chadwm too (13 translations, no fuzzy).
- **dusk: the bar comes back at once after Apply** (Q, 2026-12-19; Erik: yes to the fix). After `duskc run_command
  restart` dusk's bar stayed away until the status script's next `xsetroot` (every 30 s): 3 of 4 plain restarts on
  the kirotux-dusk VM.
- **Greyed "Workspace labels" page** for the new Premium page (qtile first): text and a picture of the page, the
  Ko-fi button, after Windows in Premium's sidebar order. A YouTube viewer asked for numbers or symbols instead of the
  qtile dots; Premium now offers eight label styles.
- **The greyed Workspace labels page now names Qtile, Awesome, Bspwm and Dusk**: Premium's page works on all four
  since today (the third line read "In qtile now").

- **xmonad has its own Theme page** (the new kiro-xmonad edition): gap between windows and border width, saved to
  `~/.config/xmonad/kiro-settings` and applied by restarting xmonad in place (windows stay). The Window managers page
  lists it, the header shows its version, Ctrl+Alt+H opens the tool (kiro-xmonad ships the key).

- **xmonad: Apply shows a new gap at once** (it waited for the next login): `wm_xmonad.restart()` leaves
  `~/.cache/xmonad/kiro-reset-layouts`, so kiro-xmonad 26.12-06's xmonad.hs rebuilds the layouts with the new values.

### Technical Details
- `wm_dusk.restart()`: after a successful restart a detached `sh -c` waits 1.5 s and sends the current root
  WM_NAME again (`xprop` → `xsetroot -name`), so a GUI callback does not wait. Tested on Q: 4 of 4 restarts with
  the bar after 3 s; `restart()` returns at once. Same file in Premium (identical).
- `_premium_feature_pages`: `("tags", …, picture="tags")`; picture `previews/premium/tags.png` (640x372, Premium in
  English on the kirotux-qtile VM, `--page tags`; a little taller than 352 so the last style row is not cut off).
- 5 new strings x 13 languages (one had a wrong fuzzy match); `po/make-mo.sh` (it also rewraps long msgstr lines).
- That line: msgid + msgstr swapped in every `po/*.po` (no fuzzy), `po/make-mo.sh`.

- `wm_xmonad.py`: key = value lines written in place (every other line kept, Premium's colours too), packaged values
  from `/etc/skel/.config/xmonad/kiro-settings` for Defaults, `xmonad --restart`; running = process `xmonad-x86_64-l`
  (the compiled config, 15-character name). No Add-hook button: the tool never edits xmonad.hs (Haskell). `hotkey.py`
  only reads xmonad.hs (OK or TAKEN, never a write). 4 new strings in 13 languages (Copilot review: style only, kept
  in step with the dusk/qtile wording). `tests/test_wm.py`: XmonadTest (35 tests OK).

### Files Modified
- `usr/share/kiro-twm-tweak-tool/wm_xmonad.py` (new), `gui.py`, `hotkey.py`, `tests/test_wm.py`, `README.md`, `CLAUDE.md`,
  `po/*` + `usr/share/locale/*/LC_MESSAGES/kiro-twm-tweak-tool.mo`
- `usr/share/kiro-twm-tweak-tool/wm_dusk.py`
- `usr/share/kiro-twm-tweak-tool/gui.py`, `usr/share/kiro-twm-tweak-tool/previews/premium/tags.png` (new),
  `po/*.po`, `po/kiro-twm-tweak-tool.pot`, `usr/share/locale/*/LC_MESSAGES/kiro-twm-tweak-tool.mo`, `CHANGELOG.md`

## 2026.12.18

### What Changed
- **"Get Premium on Ko-fi" on chadwm opens KiroTux Chadwm's own product page** (https://ko-fi.com/s/47cf8ce2e9, Erik,
  2026-12-18): `PREMIUM_PRODUCTS` gained the chadwm line. Files: `usr/share/kiro-twm-tweak-tool/gui.py`.
- **Variety restart no longer hangs on the second look** (KiroTux chadwm, picard, 2026-12-18). The Variety started by a
  restart inherited the lock's fd 9 and kept `kiro-variety-restart-$UID.lock` for the whole session, so the next
  look's `flock 9` waited forever (old Variety kept running). Both starters now run `setsid -f variety 9>&-`, and
  `pm_x11.set_variety_icon` uses `flock -w 30` like `wm_chadwm`. Proven with a stand-in: lock free with `9>&-`, held
  without. Files: `pm_x11.py` (Premium), `wm_chadwm.py` (both, identical).
- **chadwm restart brings the whole tray back** (KiroTux chadwm respin on Q, 2026-12-18: nm-applet, snixembed and
  Variety gone after a look). `_start_again()` checks twice (after 3 s and 7 s more) and starts only what isn't running;
  `_tray_programs()` adds `snixembed --fork` first when it ran (run.sh starts it on its own line, not `run`; volctl's
  icon needs it). `wm_chadwm.py` stays identical in the free tool and Premium. With kiro-chadwm's run.sh `hash -r` (same
  day) a look's build in /usr/local/bin runs right after Super+Shift+R.
- **chadwm: Variety no longer covers the wallpaper after Apply** (KiroTux chadwm test round, 2026-12-18). A chadwm
  restart starts the tray programs from run.sh again; Variety came back as run.sh's `variety -n`, and `-n` shows the
  next picture, so a random download replaced the chosen wallpaper. `wm_chadwm._start_variety_again()` starts plain
  `variety`, only when none runs, under Premium's `kiro-variety-restart-$UID.lock`. `wm_chadwm.clean()` added (Premium
  uses it); the file stays identical to Premium's copy. Files: `usr/share/kiro-twm-tweak-tool/wm_chadwm.py`, `CLAUDE.md`.
- **"Get Premium on Ko-fi" opens the running window manager's own KiroTux product page** (Erik, 2026-12-18), not the
  general Ko-fi shop: Awesome, Bspwm, i3, Leftwm and Qtile each have their own product now. A window manager without a
  KiroTux edition yet (chadwm, dusk, herbstluftwm) still goes to the shop.

### Technical Details
- `PREMIUM_PRODUCTS` (WM page name → product URL) and `premium_url()` in `gui.py`, which uses `detect_wm()`; the four
  buttons and the clickable Premium picture call `premium_url()` instead of `PREMIUM_URL` (kept as the fallback).

### Files Modified
- `usr/share/kiro-twm-tweak-tool/gui.py`, `CHANGELOG.md`

## 2026.12.17

### What Changed

- **i3 stays lowercase in the window title** (Erik, 2026-12-17: "i3" is written lowercase everywhere): the title
  read "… · I3" because `gui.py` capitalised every WM name; i3 now keeps its own spelling, the others are unchanged.

- **Kiro TWM Tweak Tool Free speaks 13 languages, with a language switch at the top** (Erik): de, es, fr, hu, it, ja,
  nl, pl, pt_BR, ro, ru, tr, zh_CN, like Premium. The header has the language dropdown of the other Kiro tools
  ("System (…)" first, every language in its own name, "Restart now"). 196 texts: 128 came from Premium's catalogs
  and fish-tweak-tool's, 2 from ATT and kirotux-xfce-premium, 66 were translated new, with Premium's page names.
  `--free` now survives that restart (it handed over to Premium before). VM: Dutch system → switch to Deutsch →
  Restart now → the free tool in German.

- **VM tests get past encrypted VMs by themselves:** kirotux-awesome (and the XFCE VMs) are LUKS-encrypted; at
  boot they wait for the disk password, the guest agent stays silent and `vm_real_session.login()` failed with
  "no guest agent" (Erik had to type it, the third time). `agent_up()` now types the password after 60 s of
  silence (again at 150 s); earlier the keys could land in the boot menu. Cold boot of kirotux-awesome: logged in
  to awesome after 68 s, untouched. Test only: no user-facing change.

- **Every Premium page in the sidebar, with a picture** (Erik: "text is one thing but an image might be valuable
  to convince people"): the working pages come first (Display, Wallpaper, Theme, Window managers), then every
  Premium page greyed out in Premium's own order. New greyed pages: Seasons, Update & News and Status. Each greyed
  page now shows a real screenshot of that Premium page (framed, with a caption) above the Ko-fi button.
  Border colours is text + picture like the others: its greyed colour buttons repeated what the picture shows
  (Erik), so `PremiumPreviewPage` is gone. Short pictures end where their content ends (no empty frame).
  A click anywhere on a picture opens the Ko-fi page (hand pointer, tooltip, a pink "Premium" badge in the corner):
  people click the buttons in the picture, and a click that does nothing frustrates (Erik). VM: the click started
  Firefox on the Ko-fi shop.

- **Links open on every desktop and window manager:** the Support/Ko-fi buttons opened no browser in a bare tiling-WM session (seen on awesome). They went through
  `Gtk.UriLauncher`, which asks the xdg-desktop-portal; without a working OpenURI backend nothing opened and
  no error was shown.

- **Premium pages renamed "Desktop looks" and "App theme":** "Looks" and "Look" stood one above the other in the
  sidebar and read like a typo (Erik, 2026-12-17). Same names as Kiro TWM Tweak Tool Premium.

- **New pictures for the leftwm themes Garden and Zexanima:** the community README shots showed Manjaro and
  FreeBSD logos. Retaken on the kirotux-leftwm VM like the other new pictures: each theme's own bar on a
  different Kiro Atelier painting, no terminal or windows, 1920x1080 scaled to 800x450 (both apps share the
  files). Blood-Moon (openSUSE) and Epitaph (a placeholder) keep their old pictures: Premium lists both as
  unavailable, so neither app shows them. Garden came from its repo on the host (the VM has no internet).

- **New theme pictures for Awesome (6), i3 (21) and leftwm candy:** the old ones were 2021 ArcoLinux screenshots
  ("OS: ArcoLinux" in fastfetch). Awesome and leftwm show only the theme's bar on a Kiro Atelier painting; i3 shows
  Thunar (home folder) and an empty terminal so the border colours show. A different painting in every picture, no
  distro text, so they do not go stale (Erik, 2026-12-17). Pictures with only an Arch logo (Qtile) stay.

### Technical Details

- `_premium_picture(name)`: `previews/premium/<Premium page id>.png` (Gtk.Picture shows the file at its own size),
  in a Gtk.Frame under a dim caption. PNG, not JPEG: JPEG blurred the text (Erik). Desktop looks and Seasons show their
  grid of look cards (10 looks, the selling point) scaled to 800 px; the other pages a 1:1 640x352 crop of the content. Shots: Premium 26.12-35 in English on the kirotux-awesome VM,
  `--page <id>` per page, without Premium's own sidebar and title bar.
- The picture is pinned to its own size (`set_size_request` from the texture, `ContentFit.SCALE_DOWN`): GTK first
  gave it more room and stretched it about 2x, which made it blurry on the VM (Erik: "not that sharp").
- `_premium_feature_pages` lists the greyed pages in Premium's order; Border colours (`PremiumPreviewPage`) is added
  right after More display settings. Seasons/Update & News/Status texts checked against Premium's code.
- Checked on the VM (`--free`, Premium installed): sidebar order, Desktop looks, Border colours and Seasons pages.
- `_open_url()` no longer uses the portal: `Gio.AppInfo.launch_default_for_uri()` (the default https handler),
  else in a daemon thread `xdg-open` (a non-zero exit = failed, still running after 5 s = opened, it waits for
  the browser when there is no desktop), else the first installed browser of ATT's list. Each failure is logged.
- Tested offline with fake browsers in an isolated HOME/XDG env: default handler, broken handler → xdg-open,
  failing xdg-open → browser list, a browser that keeps running, nothing installed.

- Only the visible `_()` strings of the two greyed pages in `_premium_feature_pages()` changed; the page ids
  (`looks`, `look`) stay. README's Premium paragraph follows.

- Taken on the kirotux-awesome/-i3/-leftwm QEMU VMs at 1920x1080: each theme applied through the tool's own `wm_*`
  modules, `feh --bg-fill` a painting (deduplicated by checksum), `import -window root`, scaled to 800x450 JPG q85.

### Files Modified

- `usr/share/kiro-twm-tweak-tool/previews/premium/*.png` (15 new)
- `CLAUDE.md`
- `usr/share/kiro-twm-tweak-tool/previews/leftwm/Garden.jpg`, `Zexanima.jpg`, `SOURCES.md`
- `usr/share/kiro-twm-tweak-tool/gui.py`
- `README.md`
- `usr/share/kiro-twm-tweak-tool/previews/awesome/*.jpg`, `previews/i3/*.jpg`, `previews/leftwm/candy.jpg`, `previews/leftwm/SOURCES.md`
- `CHANGELOG.md`

## 2026.12.14

### What Changed

- **Pictures for the qtile colour themes and i3's kiro-noclue** (open since the ATT Themer move, 2026-12-13): the
  qtile Theme page had no preview at all, and i3's kiro-noclue was the one i3 theme without a picture. New real
  screenshots from the kirotux-awesome VM (Kiro look, a fastfetch terminal next to Thunar, no hostname, CPU or GPU
  shown), 800x450: `previews/qtile/<palette>.jpg` for the 8 palettes and `previews/i3/kiro-noclue.jpg`. QtilePage
  got the `_Preview` the awesome, i3 and leftwm pages have, updated on every pick. VM, qtile session: picking
  Dracula shows its picture; a palette without one (Premium's KiroPremium) says "No preview".
- **chadwm: the tray icons were gone after a theme change** (found by Kiro TWM Tweak Tool Premium's tray round on
  the kirotux-awesome VM): Apply on the chadwm Theme page rebuilds and restarts chadwm, its tray goes down with it,
  and nm-applet, Variety and Clipman quit; run.sh only starts them at login, so they stayed away. `wm_chadwm.restart()`
  now notes which of run.sh's switched-on `run` programs run before the restart and starts the ones that are gone
  3 s after it. VM: a chadwm restart, then nm-applet, Variety and Clipman back, the network icon in the tray.

- **The window fits a tiling WM's tile:** it asked for at least 754 px, while i3 often gives it a third of the
  screen (about 630 px at 1920x1080), so the right side of every page was cut off (seen in Premium on the
  kirotux-awesome VM, measured here too). Every page now scrolls sideways only when it is wider than the window;
  the window needs 463 px.
- **Greyed previews of four new Premium pages** (Erik: every WM setting we add is Premium only): Mouse & touchpad,
  Keyboard, Keys and More display settings, each a short description with the Ko-fi button. No code behind them.
  Later the same day also Windows, Startup apps, Default apps and App placement.

- **VM test: "awesome rc.lua unchanged" no longer fails when Premium is installed.** Premium adds its own colour
  hook to rc.lua, and the free tool's Defaults leave it in place on purpose. The check now sets that one block
  aside before it compares rc.lua with /etc/skel. Tested on the kirotux-awesome VM with Premium 26.12-25. Test
  script only: no user-facing change, no build.
- **VM test: "kiro theme.ron identical to skel" on leftwm** failed the same way when Premium's window colours were
  set: they are the border colour lines of theme.ron, which the free Defaults keep. The check now compares
  theme.ron without those three lines; a changed gap or border width still fails.

### Technical Details

- `same_as_skel()` removes the block from `-- kiro-twm-tweak-tool-premium:` to the first `end` in column 0
  before comparing; any other change still fails. `same_as_skel(rel, ignore)` drops the
  `default/floating/focused_border_color` lines on both sides for leftwm.

### Files Modified

- tests/vm_check.py
- usr/share/kiro-twm-tweak-tool/gui.py (`_narrow()`, four `PremiumFeaturePage`s), README.md, CLAUDE.md
- usr/share/kiro-twm-tweak-tool/wm_chadwm.py, tests/test_wm.py

## 2026.12.13

### What Changed

- **Premium pages shown in the free tool: Looks, Look and Dock** (Erik's plan of 2026-12-13: Premium gets whole
  desktop looks for every tiling WM). Each is a greyed-out description with the "Get Premium on Ko-fi" button,
  like the Border colours tab; nothing behind them reads or writes a setting.

- **Tested built 26.12-35 on the kirotux-leftwm VM:** the leftwm Theme page shows More themes greyed out with the
  note and the Ko-fi button; an installed community theme (Serika) stays in the Theme list.

- **leftwm community themes are now a Premium feature** (Erik: "Ascent, Garden, Late-Night and Ocean-night all
  become premium themes"). The leftwm page's More themes section is shown greyed out with a "Get Premium on
  Ko-fi" button, like the i3 polybar switch. Free users keep kiro and candy; a community theme installed earlier
  stays in the Theme list and keeps working (the repairs on every switch stay in the free tool).

- **leftwm: Ocean-night kept a red border** (kirotux-leftwm VM). Its `up` sends LoadTheme to
  `$XDG_RUNTIME_DIR/leftwm/commands.pipe`, which leftwm 0.5 no longer reads, so the theme's colours never
  loaded. Switching to a theme now rewrites such lines in `up` and `down` to `leftwm command`.

- **leftwm: no bar after switching to Ocean-night** (found on the kirotux-leftwm VM). That community theme
  commits its `up` and `down` scripts without the execute bit, so leftwm refused the theme ("Theme loading
  failed: Permission denied") and polybar never started. Switching to a theme now makes its `up`, `down` and
  `scripts/*` executable, which also repairs a theme that was installed before this fix.

- **Takes over ArchLinux Tweak Tool's Themer** (Erik: theming for awesome till qtile happens in this app; ATT's
  Themer page now only points here). The three things ATT could do that this tool could not yet:
  - **Theme pictures** on the awesome, i3 and leftwm Theme pages: the chosen theme shows under the settings.
  - **i3: Use polybar instead of i3bar**, a switch that changes the bar in place and restarts i3 (your windows
    stay). Greyed out with a note when polybar or `~/.config/polybar/launch.sh` is missing.
  - **leftwm: More themes**: install a community theme with leftwm-theme and switch to it, or remove it again.
    Greyed out with a note when leftwm-theme-git is not installed.
- **Tested on the kirotux-i3 and kirotux-leftwm VMs** (local builds, real logins). i3: theme pictures, the
  polybar switch on and off (config back as it was, Premium border colours kept), nested regression test 17/17.
  leftwm: the test found that More themes listed the 28 ATT names, which leftwm-theme does not know (they are
  Erik's old ArcoLinux themes), so every install would have failed. Fixed: the list now comes from leftwm-theme
  itself (8 community themes for this leftwm), each with its picture from the community repo. Installing
  Ascent (an older theme) now works too, and a theme's own uneven gap survives switching to it.

- **Ctrl+Alt+H for configs made before the key existed.** The Kiro X11 WMs bind Ctrl+Alt+H to this tool since
  2026-12-10, but a user who already had `~/.config/<wm>` never got it. At login a small window now asks, once:
  it names the file in the user's .config folder, shows the exact lines that will be added (or, for Kiro's old
  awesome config, the line that is replaced) and writes nothing unless the user says Yes. A copy of the file is
  kept next to it. Ctrl+Alt+H works right away (awesome, dusk and qtile restart; windows stay open). A key the user
  bound to something else is left alone and never asked about.
- **i3 polybar switch uses kiro-i3's own bar** in `~/.config/i3/polybar/` (Erik). Every i3 user can turn it on
  now: a user whose config is older than that folder gets it copied from `/etc/skel` at the first switch. The
  switch is greyed out only without the polybar package. Tested on the kirotux-i3 VM with such an older config.
- **The i3 polybar switch moved to Kiro TWM Tweak Tool Premium** (Erik: "putting the polybar out of the free one
  and into premium"). The free Theme page shows it greyed out, with the current bar and a Ko-fi button.
- **i3 themes are called kiro-… now** (kiro-i3 renamed its arcolinux-… themes). The pictures follow the new names;
  an i3 setup from before keeps its arcolinux-… themes and still gets their pictures.
- **Display: the whole screen is drawn after a resolution change.** Going to a bigger resolution left everything
  outside the old size black (bar included) until the compositor was restarted by hand; the tool now restarts it.
- leftwm: Kiro's own `kiro` theme has a picture now (a 1920x1080 screenshot of it, the file manager on the theme).
- **leftwm More themes tested one by one** with a new VM test script: Ascent, Garden, Late-Night, Ocean-night
  come up with their own bar; Serika now loads its own settings (its startup script asked for a file it does not
  ship) but its bar needs eww, Zexanima's needs conky + picom (neither installed, so Kiro's bar stays).
  Blood-Moon and Epitaph are left out of the list: their repositories are gone, installing always failed.
- leftwm More themes offers only the themes that work with what Kiro installs: Ascent, Garden, Late-Night,
  Ocean-night. Serika (needs eww) and Zexanima (needs conky) are in Kiro TWM Tweak Tool Premium, which installs
  what they need (Erik).
- leftwm: switching themes now always stops the old theme's bars first. Before, after a theme had been removed,
  the next switch could leave two or three bars on screen at once.
- leftwm: "More themes" shows how many themes Premium has, "More themes (31)" (Erik), and the greyed
  preview now lists all 31: the 25 Kiro themes Premium ships plus the 6 community themes.
- leftwm: the line under the greyed More themes says "31 more leftwm themes come with Kiro TWM Tweak Tool
  Premium" (it said "community themes", but 25 of the 31 are Kiro themes). Checked 26.12-36 on the VM first.
- leftwm: the greyed Premium preview lists 30 themes; kiro-sb-horror left Premium (Erik).

### Technical Details
- `PremiumFeaturePage` (title, subtitle, bullet points, insensitive) + `_premium_feature_pages()` in `gui.py`,
  added after Border colours. Text only: the looks code lives in the private premium app.

- Removed from `wm_leftwm.py`: `theme_tool`, `_theme_tool`, `parse_catalogue`, `catalogue_all`, `catalogue`,
  `_migrate`, `install`, `uninstall`, `UNAVAILABLE`, `NEEDS` (the leftwm-theme side, now only in Premium).
  `LeftwmPage._build_more_themes` builds an insensitive dropdown (`PREMIUM_LEFTWM_THEMES`, names only) + buttons
  and the Ko-fi row; its handlers are gone. `tests/vm_leftwm_themes.py` and the catalogue tests left this repo.
  Recipe: optdepend `leftwm-theme-git` dropped.

- `wm_leftwm.pipe_to_command()` / `_leftwm_command(folder)`: `echo "X" > …commands.pipe` becomes
  `leftwm command "X"` in up and down, at every `write()` (like `_runnable`, `_up_on_ron`). Test
  `test_pipe_to_command` (kiro's scripts stay as they are). VM: kiro → Ocean-night with the new module gave one
  bar and the theme's teal/blue borders.

- `wm_leftwm._runnable(folder)` adds the x bits (`mode | 0o111`) to `up`, `down` and `scripts/*` that lack them;
  `write()` calls it on every save, so `leftwm-theme install` (which keeps upstream's 100644) is covered and so is
  an already installed theme. Test `test_switch_makes_scripts_runnable`. Checked on the VM: after the fix +
  SoftReload, polybar runs and the Ocean-night bar shows.

- `_Preview` in `gui.py`: one `Gtk.Picture` per page in a non-homogeneous `Gtk.Stack` with a "No preview" label;
  the JPG is scaled to 400x225 off the main thread and `SCALE_DOWN` keeps it from growing to the page width; a
  later choice wins over a slow load. JPGs copied from ATT's `themer_data` (awesome 6/6, i3 20/21 themes, leftwm
  28 community themes); no qtile pictures (ATT's were of the old `arcolinux-*` qtile themes).
- i3 polybar: `wm_i3.set_polybar()` uncomments the `polybar/launch.sh` exec line (adds one when missing) and
  prefixes the `bar { … }` block (found by counting braces) with `#kiro-polybar# `; off strips the prefix and
  comments the exec line again, so the packaged config comes back byte for byte. ATT's way, swapping in
  `config-polybar`, is not used: that file in kiro-i3 is a stale ArcoLinux config. `write()` and the new
  `write_polybar()` share `_save()` (one-time `config.kiro-bak`, atomic replace). Off kills polybar; both restart
  i3 so `exec_always` runs.
- leftwm: `install()`/`uninstall()` run `leftwm-theme` as the user (no `su`, stdin closed) in `run_bg()`; after an
  install the theme is used through our own `write()` + SoftReload; Remove moves back to kiro first when the theme
  is in use and never offers kiro or candy (`PROTECTED`). The page's theme list refreshes afterwards.
- Recipe: optdepends `polybar` and `leftwm-theme-git`.
- Tests: polybar on/off round-trip on the packaged kiro-i3 config (byte for byte, theme swap with polybar on), and
  the exec line added when missing. 19 tests pass. Pages checked on a virtual X display (Xvfb).
- leftwm fixes from the VM test: `catalogue()`/`parse_catalogue()` read `leftwm-theme update` (repo/Name lines,
  LOCAL skipped), fetched in `run_bg` when the page opens; `install()` no longer runs `update` itself and calls
  `_migrate()` for theme.toml-only themes (`leftwm-theme migrate` + `up_loads_ron()` on the `up` script, which
  still loaded theme.toml). `_MARGIN_RE` takes `margin: N`, `[a, b]` and `[t, r, b, l]` (Garden); the margin
  is rewritten only when the gap changes (Garden's [8, 8, 9, 9] became [8, 8, 8, 8] on a plain switch). The 27
  ArcoLinux pictures are gone (candy.jpg stays), 8 community screenshots added (800x450, BSD-3 notice in
  `previews/leftwm/SOURCES.md`). Tests: margin forms, catalogue parsing, up rewrite. Real clicks on the VM:
  Install and use (Ascent: converted, applied, leftwm restarted), Remove (back to kiro, uninstalled).
  Epitaph fails to install: its repository is gone (leftwm-theme reports it, the page says so).
- Ctrl+Alt+H offer: `/etc/X11/xinit/xinitrc.d/90-kiro-twm-key.sh` (mode 755: SDDM's Xsession sources only
  executable files there) starts `kiro-twm-tweak-tool --offer-key` in the background 10 s into every X11 login;
  POSIX sh, no `set -e`, nothing blocking, because Xsession sources it. `hotkey.py` finds the WM with
  `gui.detect_wm()`, reads its key file and returns OK / FREE / TAKEN per format (sxhkd for bspwm, chadwm and
  leftwm; i3 `bindsym`; herbstluftwm `keybind`; qtile `Key([...], "h")`; awesome `awful.key({...}, "h")`; dusk
  `keybindings`). FREE appends the packaged bind (qtile: `keys.append(...)`, checked with `compile()`; awesome:
  `root.keys(gears.table.join(...))`; herbstluftwm: before a final `exec`; dusk: in front of the first entry of
  `commands` and `keybindings`, so the libconfig lists stay valid). Kiro's old awesome shrink-gaps bind is swapped
  the way kiro-awesome did it. Yes = backup `<file>.kiro-bak-ctrl-alt-h`, atomic replace, then sxhkd USR1,
  `i3-msg reload`, a live `herbstclient keybind` or the WM's own restart, in `run_bg()`. Yes or No writes
  `~/.config/kiro-twm-tweak-tool/ctrl-alt-h-<wm>.asked`; "Ask me later" writes nothing. The premium handover skips
  `--offer-key`.
- `tests/test_hotkey.py`: each WM's config from just before 2026-12-10 (git history of `~/KIRO/kiro-<wm>`) gets
  exactly the shown lines and nothing else; the packaged configs are left alone; a user's own Ctrl+Alt+H is TAKEN.
- Ctrl+Alt+H offer tested in real logins on the VMs (26.12-20, an old config put back from git): chadwm (window at login, Yes added the 3 shown lines, backup = old file, Ctrl+Alt+H opened the tool through sxhkd) and dusk (2 libconfig lines, dusk restarted in place, an open terminal stayed, key works).
- `wm_i3.py`: `SKEL_POLYBAR`, `polybar_dir()`; `polybar_ready()` = polybar installed and the launcher in the
  user folder or in skel; `write_polybar(True)` copies the skel folder first when it is missing
  (`copytree`), `set_polybar(on=True)` repoints `~/.config/polybar/launch.sh` to the i3 path. Hint text
  "Polybar needs the polybar package." Tests: old path repointed, folder copied from skel (30 pass).
- Polybar out of the free tool: `wm_i3.py` keeps only `polybar_active()` (the theme swap leaves the BAR block
  alone while polybar runs); the switch code went to Premium's `pm_polybar.py`, the four polybar tests to
  Premium's `test_premium.py` (26 tests here). I3Page: greyed switch + "works in Kiro TWM Tweak Tool Premium"
  + Get Premium on Ko-fi (`PREMIUM_URL`, `_open_url`); recipe drops the `polybar` optdepend.
  Tested 26.12-24 on the kirotux-i3 VM: `vm-nested-test.sh i3` 17/17, and the free Theme page (`--free`) shows
  the greyed switch with the Premium line and the Ko-fi button.
- i3 rename: `previews/i3/arcolinux-*.jpg` → `kiro-*.jpg`; `_Preview.show()` tries `kiro-<rest>.jpg` for an
  `arcolinux-<rest>` name; `wm_i3.defaults()` fallback `kiro-default`; tests and `vm_check.py` use `kiro-mind`,
  plus a test that old ArcoLinux names are still recognised (27 pass). VM: nested i3 test passes on kiro names.
- `display.py`: `restart_compositor()` after the `~/.fehbg` redraw in `apply()`: finds fastcompmgr/picom/xcompmgr
  of this user on this `DISPLAY` (`/proc/<pid>/environ`), stops it by PID, starts the same argv with `setsid -f`.
  Tested on the kirotux-i3 VM: 1920x1080 → 1280x800 → 1920x1080 restarted `fastcompmgr -c`, full screen drawn.
- `wm_leftwm._up_on_ron()` at every switch and after install: a theme with a `theme.ron` gets its `up` pointed
  at it (Ascent loaded the theme.toml we convert from, Serika a theme.toml it lacks). `_migrate()` only
  converts now. `UNAVAILABLE` = Blood-Moon, Epitaph, filtered in `catalogue()`. New `tests/vm_leftwm_themes.py`
  (on the VM, in the leftwm session; `TWM_LIB` to test unbuilt code): per theme install → switch → wait →
  leftwm alive, helpers started from the theme's own folder, new `leftwm-worker` journal lines (the 3 kiro
  reload lines are the baseline), screenshot, back to kiro, uninstall. Run on kirotux-leftwm: 6/6 switch
  without errors.
- `wm_leftwm.NEEDS` (Serika: eww; Zexanima: conky, picom); `catalogue_all()` = the installable themes,
  `catalogue()` = those without NEEDS (the free list). `vm_leftwm_themes.py` defaults to `catalogue_all()`.
- `wm_leftwm._stop_current()` on a theme change: runs the current theme's own `down`, drops
  `/tmp/leftwm-theme-down` (`DOWN_LINK`; it dangled after an uninstall, so no theme stopped the old bars:
  kiro's + Ocean-night's polybar under Serika's eww); `uninstall()` drops the link when it points into the
  removed theme. `_eww_own_config()`: up and down of a theme with an `eww/` folder call `eww -c
  "$SCRIPTPATH/eww"` (Serika's up opened nothing, its down killed nothing). Unit tests never run a real down
  (every down in the temp copy is emptied; it would pkill polybar/dunst). `vm_leftwm_themes.py` reports other
  themes' bars still running. VM: 6 themes, each only its own bar, none left over.
- New `tests/vm_real_session.py`: the tool in the real login of every Kiro X11 TWM (vm-nested-test.sh refuses WMs
  whose autostart kills shared helpers). 26.12-33 on kirotux-awesome (all eight kiro-<wm> installed there): awesome,
  bspwm, chadwm, dusk, herbstluftwm, i3, leftwm, qtile all pass (theme/gap/border, display + wallpaper,
  Ctrl+Alt+H).
- Built 26.12-34 (17:00, with the greyed-out leftwm More themes) and tested with `vm_real_session.py` on
  kirotux-awesome: all eight WMs pass in their real login (settings, display + wallpaper, Ctrl+Alt+H).
- `PREMIUM_LEFTWM_THEMES` = Premium's `leftwm-themes/` folder names + the 6 community names; the count is
  `f"{_('More themes')} ({n})"`, so no new string. tests: `vm_real_session.login()` split out of `test_wm`,
  reused by the new `tests/vm_gallery_shots.py` (ATT Themer gallery pictures at 1920x1080).

### Files Modified
- usr/share/kiro-twm-tweak-tool/gui.py, README.md, CLAUDE.md (Looks/Look/Dock previews)

- usr/share/kiro-twm-tweak-tool/gui.py
- usr/share/kiro-twm-tweak-tool/wm_i3.py
- usr/share/kiro-twm-tweak-tool/wm_leftwm.py
- usr/share/kiro-twm-tweak-tool/hotkey.py (new)
- usr/share/kiro-twm-tweak-tool/kiro-twm-tweak-tool.py
- etc/X11/xinit/xinitrc.d/90-kiro-twm-key.sh (new)
- tests/test_hotkey.py (new)
- usr/share/kiro-twm-tweak-tool/previews/ (new: awesome, i3, leftwm + SOURCES.md)
- tests/test_wm.py
- README.md
- CLAUDE.md
- CHANGELOG.md
- tests/vm_leftwm_themes.py (removed: moved to Premium)
- ~/KIRO-PKG-BUILD-APPS/kiro-twm-tweak-tool/PKGBUILD (optdepends, leftwm-theme-git dropped; installs the xinitrc.d file, mode 755)
- `usr/share/kiro-twm-tweak-tool/gui.py`, `tests/vm_real_session.py`, `tests/vm_gallery_shots.py`

## 2026.12.10

### What Changed

- **VM test covers Display and Wallpaper** (`vm_check.py screen`): modes largest first, a resolution switch and back,
  the login layout file, feh and `~/.fehbg`. Passes on all eight WMs; the free tool alone (Premium removed) passes
  the whole VM test on all eight too.
- leftwm: the message after a theme switch reads "Saved. leftwm restarted with the … theme." (no semicolon).
- **Named Kiro TWM Tweak Tool Free** (window, header, menu entry), next to Kiro TWM Tweak Tool Premium. The running
  WM's name moved from the Theme tab's heading into the header row ("Kiro TWM Tweak Tool Free · Qtile"); every Theme
  tab is headed "Theme". The package and the command keep their name.
- **Border colours tab, as a preview.** Every WM gets a "Border colours" tab that shows what Kiro TWM Tweak Tool
  Premium adds: the colour buttons and Apply, greyed out, and a "Get Premium on Ko-fi" button. The free tool has no
  code that reads or writes border colours.
- **When Premium is installed,** Ctrl+Alt+H and the menu entry open it instead of the free tool;
  `kiro-twm-tweak-tool --free` opens the free one.
- **Border colour becomes premium** (Erik): the bspwm, herbstluftwm and qtile pages no longer offer border colours;
  choosing them will be the first page of the premium X11 app. Gap, border width and the colour themes stay free.
  Colours a user has already set are kept: Apply and Defaults on the free pages only change gap and border width.
- **qtile: border colours** of the focused and the other windows, as on the bspwm and herbstluftwm pages. They come
  with the colour theme; a colour of your own stays, also when you change the theme (here or with Super+Shift+T),
  until Defaults gives the borders back to the theme. The page says so under the two colour buttons.
- **Tested with 26.12-13 in real logins on the VM.** chadwm: Ctrl+Alt+H, Apply tokyonight with gap 15 and border 4
  (one password prompt, chadwm rebuilt, installed and restarted, window redrawn), then back to onedark; at logout the
  bar the tool had started ended with the session. qtile: Apply and restart in the real session. All eight WMs pass
  the nested VM test. Known gap: users who already have a WM config get no Ctrl+Alt+H (skel is copied once).
- **Fix: the chadwm bar the tool restarts kept running after logout.** Apply restarts `bar.sh` detached, so it
  outlived the session (found on the VM: a `bar.sh` from an ended chadwm session still looping). It now ends with
  the X session. New dependency: `xorg-xprop`.
- The VM test passes for awesome, chadwm (Apply skipped: compile + password), dusk, i3 and qtile, run back to back
  next to a live herbstluftwm session that stayed untouched.
- **Tests.** `tests/test_wm.py` runs offline in a second: for every WM it changes and restores the packaged config
  through the tool's own functions. `tests/vm-nested-test.sh <wm>` tests one WM on the test VM in a nested X
  server next to the running session: Ctrl+Alt+H, apply, read back from the WM, defaults. First runs found a real
  gap (the installed kiro-qtile did not have Ctrl+Alt+H yet) and an i3 function that fixed its theme folder at
  start-up.
- **qtile page**, the last one: every Kiro X11 tiling WM now has its own Theme page. Colour theme (the eight
  palettes in `colors.py`), gap between windows and border width, with Defaults. The theme uses the same
  `active_theme` file as Super+Shift+T; gap and border are changed in `config.py`, checked before saving, then qtile
  restarts in place. Tested on the VM in a nested qtile: Ctrl+Alt+H, Dracula with gap 20 and border 4, windows kept,
  Defaults back to DoomOne with the packaged `config.py`. The Window managers page text says so.
- **leftwm page**: theme (kiro, candy), gap between windows and border width, with Defaults. Values go into the
  chosen theme's `theme.ron`; a gap or border change shows at once, another theme restarts leftwm in place. Tested
  on the VM in a nested leftwm: Ctrl+Alt+H, gap 12 and border 5 live, switch to candy (bar, colours, window
  kept), Defaults back to kiro with the packaged `theme.ron`.
- **i3 page**: colour theme (the 21 themes kiro-i3 ships), gap between windows and border width, with Defaults.
  Apply swaps the theme blocks the way ATT's Themer does, changes the gaps and border and reloads i3; the open
  windows get the new border at once. Tested on the VM in a nested i3: Ctrl+Alt+H, arcolinux-mind with gap 15 and
  border 4, then Defaults back to the packaged config.
- The header shows a short WM version ("i3 4.25.1" instead of i3's whole copyright line).
- **herbstluftwm page**: gap between windows, border width and the two border colours, changed at once through
  `herbstclient` (no restart) and saved to `~/.config/herbstluftwm/kiro-settings.sh`, which Kiro's `autostart` runs.
  Defaults goes back to autostart's values. Tested on the VM, nested in Xephyr: gap 20 and border 6 live and kept
  after `herbstclient reload`, a red focus border live, Defaults back to 6, 3 and the Nord colours.
- The session name now decides which WM page shows; a running WM process only counts when the session names none.
  Before, a bspwm process found first won over an herbstluftwm session.
- **dusk page**: colour theme (Kiro, Catppuccin, Dracula, Gruvbox, Nord, One Dark, Tokyo Night), gap between
  windows and border width, with Defaults. Apply changes the values in `~/.config/dusk/dusk.cfg` and restarts dusk in
  place: windows stay, nothing is compiled, no password. Tested on the VM: Ctrl+Alt+H, Dracula with gap 15 and
  border 4, then Defaults gave back the packaged `dusk.cfg` byte for byte.
- **Fix: an ohmychadwm session counted as chadwm** (the session name contains "chadwm"), so the tool showed the chadwm
  page there. Session names now match whole words.
- WM page titles start with a capital: Awesome, Bspwm, Chadwm, Dusk.
- **Fix: the window froze after chadwm Apply.** The build, install and restart all worked, but the window kept
  showing "Building chadwm…" and ignored clicks: GTK4 stops redrawing an X11 window when chadwm restarts under it.
  The tool now hides and shows its window 1.5 s after the restart (`_remap_after_wm_restart`), which brings it back.
- The sidebar shows only the page of the window manager that is running, never two at once (on chadwm only
  chadwm, on awesome only awesome), and that tab is called **Theme**, not after the WM; the header row already
  names the WM. With no supported WM running there is no Theme tab.
- **chadwm page**: colour theme (9), bar colours (6, preselects the same name), gap and border. Apply edits the
  user's `config.def.h` and `bar.sh`, rebuilds chadwm, installs it to `/usr/local/bin/chadwm` with one password
  prompt, and restarts chadwm and the bar. Learned from ohmychadwm-tweak-tool.
- **Window managers page** (last in the sidebar): the same table as the README, plus which WMs are installed and
  which one is running, and the notes on ohmychadwm and the Wayland tiling WMs.
- README: a "Tiling window managers" table (each Kiro X11 TWM, its package, own page, Ctrl+Alt+H) and what the tool
  does not cover: ohmychadwm (own tweak tool) and the Wayland tiling WMs (the KiroTux Hyprland, Niri and Wayfire
  editions have their own settings app).
- **Kiro header row**, as in the other Kiro tweak tools (alacritty, fish, fastfetch): title, the running WM and its
  version, ♥ Support (funding dialog) and Quit, above the sidebar. Styled by `style.css` (same rules as ALTT's
  `att.css`). No language dropdown yet: the tool has no translations so far.
- **bspwm page**: gap, border width and the focused/other border colours, applied live with `bspc` (no restart),
  saved to `~/.config/bspwm/kiro-settings.sh`; Defaults goes back to `bspwmrc`'s values. Users whose `bspwmrc`
  predates the hook get an "Add settings hook" button. Opens on this page in a bspwm session.
- Resolutions now sort width first, then height (Erik: "first number is decisive then second number"); by area,
  2048x1152 came after 1792x1344.
- Initial package: a free GTK4 tweak tool for the Kiro X11 tiling window managers, built WM by WM in alphabetical
  order, awesome first.
- Display page: resolutions from largest to smallest with refresh rates, a 15-second keep-or-revert dialog, and the
  kept layout saved to `~/.screenlayout/$USER.sh` for the next login.
- Wallpaper page: thumbnail grid of `/usr/share/backgrounds` and `~/Pictures`, a file picker and a fit mode, set
  with `feh` so `~/.fehbg` restores it at login. Notes when Variety is running.
- Awesome page: theme, gap between windows and border width, then an in-place awesome restart. Users whose
  `rc.lua` predates the settings hook get an "Add settings hook" button.
- Opens on the page of the running window manager.

### Technical Details
- `PremiumPreviewPage(window, title, subtitle, rows)`: an insensitive grid of `ColorDialogButton`s with fixed sample
  colours, insensitive Apply/Theme colours buttons, the note and a Ko-fi button (`PREMIUM_URL`). Tested on the VM in
  a nested qtile. Handover: `shutil.which("kiro-twm-tweak-tool-premium")` + `os.execv`, placed after the UTF-8
  re-exec so `--free` is not lost; checked with a stand-in premium command on PATH.
- Premium code never goes into this public repo (Erik): the border colour code is gone from the modules, not kept
  for a later premium package. `wm_bspwm`/`wm_hlwm` know gap and border width only; `save_settings()` and
  `reset_settings()` rewrite only their own lines in `kiro-settings.sh` and keep every other line as it is (the file
  goes when nothing else is left). `wm_qtile.write()` changes only margin and border width, so a border colour in
  config.py stays. The colour rows, the qtile note and the `_hex`/`_rgba` helpers left `gui.py`. Tests: a line or
  value the tool does not write survives the free Apply and Defaults (offline and in the VM test). The qtile colour
  buttons added earlier today (26.12-15) are gone again.
- `wm_chadwm.restart()`: `setsid -f sh -c '"bar.sh" & bar=$!; xprop -root -spy; kill $bar'`; `xprop -spy` returns when X
  goes away. Checked with a stand-in bar on a throw-away Xephyr: running with X, gone after.
- VM test: a WM counts as started when the nested X server has an EWMH check window (qtile rewrites its process
  title and with it /proc/<pid>/environ); `vm_check.py` gets the nested D-Bus address (awesome-client); a display
  counts as free only without socket and lock file, and cleanup waits for its Xephyr; the awesome gap is compared
  with `apply_dpi(17)`; i3 borders are counted on workspaces only (i3bar's dock window keeps its own).
- `wm_i3.set_values(theme_dir=None)` resolves `CONFIG_DIR` at call time; the old `theme_dir=CONFIG_DIR` default was
  fixed when the module loaded (same path for users, but untestable).
- The VM test isolates HOME, `XDG_RUNTIME_DIR` and D-Bus, and only stops processes of its own display or HOME;
  it refuses a WM whose autostart `killall`s a helper the live session uses (herbstluftwm/bspwm: polybar, leftwm:
  sxhkd + polybar, chadwm: bar.sh, dusk: dusk-status.sh) and reports a live-session helper that vanished.
- `wm_qtile.py`: palette names = top-level assignments in `colors.py` (as the rofi switcher reads them); value edits of
  `"margin"`/`"border_width"` in `layout_theme` and `border_width=` in `floating_layout`; `compile()` syntax check
  before the atomic replace (a first try with `py_compile(cfile=os.devnull)` failed on the VM: it will not replace
  /dev/null); `active_theme` is written only after config.py is safe.
- `wm_leftwm.py`: value edits of `margin: [n, n]` and `border_width` (one-time `theme.ron.kiro-bak`, atomic write);
  the `current` link is replaced through a temp symlink and `os.replace`; `LoadTheme` for the same theme,
  `SoftReload` for another one; choosing a theme in the dropdown shows that theme's own values.
- `wm_i3.py`: block swap between the `##START/STOP THEMING` markers (BAR only while polybar is not started), value
  edits of `gaps inner/outer` and `for_window [class="^.*"] border pixel`, atomic write, one-time `config.kiro-bak`;
  `i3-msg reload` plus live gaps and border commands, a `"success":false` reply counts as a failure.
- `wm_hlwm.py` has the shape of `wm_bspwm.py`: one UI value drives several targets (gap → `window_gap` and
  `frame_gap`; border → `theme.border_width` and `theme.floating.border_width`), quoted values, the file is run with
  `sh`, the hook goes after the last `hc attr theme.` line with an `autostart-bak` first.
- `wm_dusk.py`: libconfig refuses a setting defined twice, so no override file: value-only regex edits inside the
  `gaps:` and `colors:` groups plus the top-level `borderpx`, atomic write, one-time `.kiro-bak`, then
  `duskc run_command restart` (dusk re-execs itself, same PID). Each theme is a 10-colour palette mapped onto the 13
  schemes the way the shipped Kiro colours are; the current theme is recognised by its colours, else "Custom".
- `detect_wm()`: session variables are split into words and compared whole.

- chadwm: value-only regex edits of `borderpx`/`gappih`/`gappiv`/`gappoh`/`gappov` (the comments stay), exactly one
  active `#include "themes/…"` (ohmychadwm-tweak-tool's `set_theme`), the one `. …/bar_themes/<name>` line in
  `bar.sh`; one-time `.kiro-bak` of each. `make clean` then `make` as the user; a failed build shows the compiler
  output and leaves the running chadwm alone. `twm_root.py` (pkexec) only copies a file named `chadwm` atomically
  to `/usr/local/bin/chadwm`, the copy kiro-chadwm's own post_install already makes. Restart = `xdotool key
  super+shift+r`, then `bar.sh` again. New depends: `xdotool`, `polkit`.
- The planned "Back to the packaged chadwm" button was dropped: kiro-chadwm installs `/usr/local/bin/chadwm`
  itself, so the button would show for every user.
- Tested on the kiro-awesome QEMU VM after installing chadwm with ATT: onedark → dracula, gap 20, border 4; one
  polkit prompt; chadwm relaunched from the new `/usr/local/bin/chadwm`.
- bspwm settings file: plain `bspc config KEY "VALUE"` lines. Values are quoted because an unquoted `#rrggbb` is a
  shell comment (caught in testing: the colours reached bspc empty). bspwmrc **runs** it with `sh` instead of sourcing
  it, so a broken file cannot stop the rest of bspwmrc (desktops, rules); tested with missing, broken and valid files.
- Tested in the kiro-bspwm QEMU VM (live session): hook added to an old bspwmrc, gap 30 / border 6 / colour applied
  live and read back with `bspc config`, Defaults restores bspwmrc's values, Ctrl+Alt+H through sxhkd.
- Gap and border live in `~/.config/awesome/kiro-settings.lua`, loaded by a `pcall(dofile, …)` hook after the last
  `beautiful.init()`: a missing or broken file changes nothing. The hook requires `beautiful` and `apply_dpi`
  itself, so it also works when inserted into an older `rc.lua`.
- The theme is changed on the `local chosen_theme = themes[N]` line, which ATT's Themer also edits, so both tools
  agree. N is the position in the file's `themes` list, not a sorted position.
- After every resolution change `~/.fehbg` is run again: X keeps the wallpaper drawn at the old size otherwise.
- Thumbnails are scaled to cover 200x112 and centre-cropped in a background thread; a `Gtk.Picture` sizes itself
  from its texture, so larger textures stretched the grid.
- Every `xrandr`, `feh` and file write started from a button runs in a daemon thread.
- `/usr/bin/kiro-twm-tweak-tool` is a symlink to the Python entry point, which resolves it to find its modules.
- Tested in the kiro-awesome QEMU VM: resolution list, revert on timeout, keep and saved layout, wallpaper grid and
  apply, theme switch, gap and border with the hook added to an existing `rc.lua`.

### Files Modified
- `tests/test_wm.py`, `tests/vm_check.py`, `tests/vm-nested-test.sh` (new)
- `usr/share/kiro-twm-tweak-tool/wm_qtile.py` (new)
- `usr/share/kiro-twm-tweak-tool/wm_leftwm.py` (new)
- `usr/share/kiro-twm-tweak-tool/wm_i3.py` (new)
- `usr/share/kiro-twm-tweak-tool/wm_hlwm.py` (new)
- `usr/share/kiro-twm-tweak-tool/wm_dusk.py` (new)

- `usr/bin/kiro-twm-tweak-tool`
- `usr/share/applications/kiro-twm-tweak-tool.desktop`
- `usr/share/kiro-twm-tweak-tool/kiro-twm-tweak-tool.py`, `gui.py`, `display.py`, `wallpaper.py`, `wm_awesome.py`,
  `wm_bspwm.py`, `wm_chadwm.py`, `twm_root.py`, `style.css`,
  `i18n.py`, `log.py`
- `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `LICENSE`, `ruff.toml`, `.gitignore`, `setup.sh`, `up.sh`, `kiro.jpg`
