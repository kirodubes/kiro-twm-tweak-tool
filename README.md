# Kiro TWM Tweak Tool Free (kiro-twm-tweak-tool)

A small GTK4 settings app for the Kiro X11 tiling window managers. It changes the things people most often want
to change without editing their window manager's config code.

## What it does

- **Display**: lists every connected screen with its resolutions from big to small (width first, then height), plus
  the refresh rates.
  After Apply you have 15 seconds to keep the new resolution, otherwise it goes back by itself. A kept resolution
  is saved to `~/.screenlayout/$USER.sh`, which every Kiro X11 tiling WM runs at login.
- **Wallpaper**: thumbnails of the wallpapers in `/usr/share/backgrounds` and `~/Pictures`, or any file you pick.
  It is set with `feh`, which saves it to `~/.fehbg` for the next login.
- **Awesome**: theme, gap between windows and border width. The theme is the `chosen_theme` line in `rc.lua`
  (the same line ArchLinux Tweak Tool's Themer changes). Gap and border go to `~/.config/awesome/kiro-settings.lua`,
  which the Kiro `rc.lua` loads; delete that file to get the theme's own values back. Awesome restarts to show them.
  A picture of the chosen theme shows under the settings.
- **bspwm**: gap between windows and border width. They change at once, without a restart, and are saved to `~/.config/bspwm/kiro-settings.sh`, which the Kiro `bspwmrc`
  runs at login; Defaults gives `bspwmrc`'s own values back.
- **chadwm**: colour theme (9), bar colours (6), gap between windows and border width. chadwm is configured in C,
  so Apply edits your `~/.config/chadwm/chadwm/config.def.h` and `scripts/bar.sh`, rebuilds chadwm, installs it to
  `/usr/local/bin/chadwm` (one password prompt) and restarts it. The first change of each file keeps a `.kiro-bak`.
- **dusk**: colour theme (Kiro, Catppuccin, Dracula, Gruvbox, Nord, One Dark, Tokyo Night), gap between windows
  and border width. dusk reads `~/.config/dusk/dusk.cfg` at runtime, so Apply changes the values in that file and
  restarts dusk in place (your windows stay); nothing is compiled. Defaults fills in the packaged values. The first
  change keeps a `dusk.cfg.kiro-bak`.
- **herbstluftwm**: gap between windows and border width. They change at once through `herbstclient`, no restart, and are saved to `~/.config/herbstluftwm/kiro-settings.sh`,
  which Kiro's `autostart` runs at every login and reload. Users whose `autostart` predates that get an "Add
  settings hook" button.
- **i3**: colour theme (the themes in `~/.config/i3/*.theme`), gap between windows and border width. Apply swaps
  the theme blocks in `~/.config/i3/config` the same way ATT's Themer does, changes the gaps and border values,
  and reloads i3 (your windows stay). Defaults fills in the packaged values. The first change keeps a
  `config.kiro-bak`.
  A picture of the chosen theme shows under the settings. Polybar in the place of i3bar is a Kiro TWM Tweak Tool
  Premium feature: this page shows that switch greyed out.
- **leftwm**: theme (the folders in `~/.config/leftwm/themes`, kiro and candy), gap between windows and border
  width, written into that theme's `theme.ron`. A gap or border change shows at once; another theme moves the
  `themes/current` link and restarts leftwm in place (your windows stay). Defaults fills in the kiro theme's
  packaged values.
  The leftwm community themes (**More themes**) are a Kiro TWM Tweak Tool Premium feature: this page shows that
  section greyed out. A community theme you installed earlier stays in the Theme list and keeps working. Pictures:
  [leftwm-community-themes](https://github.com/leftwm/leftwm-community-themes) (BSD-3-Clause, see
  `previews/leftwm/SOURCES.md`).
- **qtile**: colour theme (the palettes in `~/.config/qtile/colors.py`), gap between windows and border width.
  The theme goes through the same `active_theme` file as Super+Shift+T, so both always agree; gap and border are
  changed in `config.py` (checked before it is saved). qtile then restarts in place, your windows stay.- **xmonad**: gap between windows and border width. xmonad's config is Haskell, so the tool never edits it: Apply
  writes `~/.config/xmonad/kiro-settings`, which Kiro's `xmonad.hs` reads at every start, and restarts xmonad in
  place (your windows stay). Defaults puts the packaged values back.


The app opens on the page of the window manager you are running.

Choosing border **colours** is not part of this free tool: it is the first tab of **Kiro TWM Tweak Tool Premium**.
The free tool shows that tab greyed out, so you can see what it adds, with a button to get Premium on Ko-fi. When
Premium is installed, Ctrl+Alt+H and the menu entry open Premium instead (`kiro-twm-tweak-tool --free` still opens
this one).
Premium also adds **Desktop looks** (more than 200 ready-made desktop looks in one click, your own saved looks, seasons),
an **App theme** page (theme, icons, cursor and font of every app, changed at once), a **Dock**, **Mouse & touchpad**,
**Keyboard** layouts, **Windows** (focus follows the mouse, smart gaps, bar position), **Startup apps**, **Default
apps**, **App placement** (an app on its own workspace), a searchable list of all **Keys** and more display settings
(screens on/off, primary, arranged by dragging); the free tool shows those pages greyed out with a short description.
Border colours you have already set (in `kiro-settings.sh` or qtile's `config.py`) are kept; the free tool never
resets them.

## Tiling window managers

Display and Wallpaper work on every Kiro X11 tiling WM, and every one of them has its own Theme page. You see the
page of the WM you are running, never two at once.

| Window manager | Kiro package   | Own page | Ctrl+Alt+H opens the tool |
|----------------|----------------|----------|---------------------------|
| awesome        | `kiro-awesome` | yes      | yes                       |
| bspwm          | `kiro-bspwm`   | yes      | yes                       |
| chadwm         | `kiro-chadwm`  | yes      | yes                       |
| dusk           | `kiro-dusk`    | yes      | yes                       |
| herbstluftwm   | `kiro-hlwm`    | yes      | yes                       |
| i3             | `kiro-i3`      | yes      | yes                       |
| leftwm         | `kiro-leftwm`  | yes      | yes                       |
| qtile          | `kiro-qtile`   | yes      | yes                       |
| xmonad         | `kiro-xmonad`  | yes      | yes                       |

Ctrl+Alt+H came to these configs on 2026-12-10. If your config is older, a small window asks once at login whether
to add the key: it shows the file in your .config folder and the exact lines, and changes nothing unless you say
Yes. A copy of the file is kept next to it (`<file>.kiro-bak-ctrl-alt-h`).

**Not covered here:**

- **ohmychadwm** has its own app, `ohmychadwm-tweak-tool`.
- **Wayland tiling window managers** are not X11, so this tool does not handle them (`xrandr` and `feh` are X11
  tools). The KiroTux editions for Hyprland, Niri and Wayfire come with their own settings app.

## Install

```
sudo pacman -S kiro-twm-tweak-tool
```

Then start it from the menu or run `kiro-twm-tweak-tool`. It runs as your own user and never asks for a password.

## Requirements

Python 3, GTK4 with PyGObject, `xrandr`, `feh`, and the window manager whose page you use.

<!-- KIRO-FUNDING-FOOTER:START — managed by Kiro-HQ/cascade-readme-footer.sh -->
## Help fund Kiro

Everything I build here stays free and open — always. If Kiro or any of these
tools have ever saved you time or taught you something, a small monthly
contribution helps keep the work going. Donations target break-even, nothing
more — the core always stays free for everyone.

- GitHub Sponsors: https://github.com/sponsors/erikdubois
- Patreon: https://www.patreon.com/c/kiroproject
- YouTube memberships: https://www.youtube.com/@ErikDubois/join
- Ko-fi: https://ko-fi.com/erikdubois
- PayPal: https://www.paypal.me/erikdubois
<!-- KIRO-FUNDING-FOOTER:END -->
