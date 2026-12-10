"""Translations: gettext catalogs from usr/share/locale, else English."""

import gettext
from pathlib import Path

DOMAIN = "kiro-twm-tweak-tool"
LOCALE_DIR = Path(__file__).resolve().parent.parent / "locale"

_ = gettext.translation(DOMAIN, localedir=str(LOCALE_DIR), fallback=True).gettext
