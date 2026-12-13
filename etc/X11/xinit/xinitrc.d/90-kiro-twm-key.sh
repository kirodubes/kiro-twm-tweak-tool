#!/bin/sh
# Kiro TWM Tweak Tool: at login, ask once whether to add Ctrl+Alt+H to a Kiro X11 WM config made before that key
# existed. It shows the file and the exact lines, and writes only on Yes (kiro-twm-tweak-tool --offer-key, hotkey.py).
# The display manager's Xsession SOURCES this file: no set -e, no exit, nothing that blocks; the check runs in the
# background once the window manager is up. Listed in Kiro-HQ/TEMPLATE_EXCLUSIONS.md.
command -v kiro-twm-tweak-tool >/dev/null 2>&1 && (sleep 10; kiro-twm-tweak-tool --offer-key) >/dev/null 2>&1 &
