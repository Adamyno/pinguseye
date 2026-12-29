"""Többnyelvűség: JSON szótárak a locales/ mappában, kulcs alapú fordítás.

Az angol (en.json) a forrás-nyelv és egyben tartalék minden hiányzó kulcsra.
Új nyelv hozzáadása: másold az en.json-t, fordítsd le, tedd a locales/ mappába,
és vedd fel a LANGUAGES szótárba.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

# A nyelvek natív nevei (a választóban így jelennek meg).
LANGUAGES: dict[str, str] = {
    "en": "English",
    "de": "Deutsch",
    "ru": "Русский",
    "zh": "中文",
    "fr": "Français",
    "es": "Español",
    "it": "Italiano",
    "hu": "Magyar",
}

DEFAULT_LANG = "en"
# Ezekben a nyelvekben tizedesvesszőt használunk.
DECIMAL_COMMA = {"hu", "de", "fr", "es", "it", "ru"}

_LOCALES_DIR = Path(__file__).resolve().parent / "locales"
_catalogs: dict[str, dict[str, str]] = {}
_current = DEFAULT_LANG


def available_languages() -> list[tuple[str, str]]:
    return list(LANGUAGES.items())


def normalize(code: str | None) -> str:
    """'hu_HU.UTF-8' / 'de-AT' / 'zh_CN' -> 'hu' / 'de' / 'zh'; ismeretlen -> en."""
    if not code:
        return DEFAULT_LANG
    c = str(code).split(".")[0].split("@")[0].split("_")[0].split("-")[0].lower()
    return c if c in LANGUAGES else DEFAULT_LANG


def _load(code: str) -> dict[str, str]:
    cat = _catalogs.get(code)
    if cat is not None:
        return cat
    cat = {}
    try:
        raw = json.loads((_LOCALES_DIR / f"{code}.json").read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cat = {k: v for k, v in raw.items() if isinstance(v, str)}
    except (OSError, json.JSONDecodeError):
        cat = {}
    _catalogs[code] = cat
    return cat


def system_language() -> str:
    """A rendszer nyelvének kitalálása környezeti változókból, majd Qt-tól."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var)
        if val:
            code = normalize(val)
            if code in LANGUAGES:
                return code
    try:
        from PySide6.QtCore import QLocale
        return normalize(QLocale.system().name())
    except Exception:
        return DEFAULT_LANG


def set_language(code: str | None) -> str:
    """Nyelv beállítása; visszaadja a ténylegesen érvénybe lépett kódot."""
    global _current
    c = normalize(code)
    _load(c)
    _load(DEFAULT_LANG)
    _current = c
    return c


def language() -> str:
    return _current


def decimal_sep() -> str:
    return "," if _current in DECIMAL_COMMA else "."


def t(key: str, **fmt) -> str:
    """Fordítás kulcs alapján; hiányzó kulcsnál az angol, majd maga a kulcs."""
    text = _load(_current).get(key)
    if text is None:
        text = _load(DEFAULT_LANG).get(key, key)
    if fmt:
        try:
            text = text.format(**fmt)
        except (KeyError, IndexError, ValueError):
            pass
    return text


def all_keys() -> set[str]:
    """Az angol katalógus összes kulcsa (tesztekhez)."""
    return set(_load(DEFAULT_LANG).keys())
