"""Hőmérséklet-mértékegység (°C / °F) kezelése.

A belső adatmodell mindig °C-ban tárol (Disk.temp_c); a megjelenítés a
felhasználó által választott mértékegységben történik.
"""
from __future__ import annotations

UNITS = ("C", "F")
_current = "C"


def normalize(code: str | None) -> str:
    """'f', '°F', 'Fahrenheit' -> 'F'; minden más -> 'C'."""
    if not code:
        return _current
    s = str(code).strip().upper().lstrip("°")
    return "F" if s in ("F", "FAHRENHEIT") else "C"


def set_unit(code: str | None) -> str:
    """Mértékegység beállítása; visszaadja az érvényes kódot ('C' vagy 'F')."""
    global _current
    _current = normalize(code)
    return _current


def unit() -> str:
    return _current


def symbol(code: str | None = None) -> str:
    return "°F" if (code or _current) == "F" else "°C"


def from_celsius(celsius: float, code: str | None = None) -> float:
    if (code or _current) == "F":
        return celsius * 9.0 / 5.0 + 32.0
    return celsius


def fmt_temp(celsius: float | None, code: str | None = None,
             with_unit: bool = True) -> str:
    """Pl. 38.0 -> '38 °C' / '100 °F' (None -> '–')."""
    if celsius is None:
        return "–"
    value = from_celsius(celsius, code)
    text = f"{value:.0f}"
    return f"{text} {symbol(code)}" if with_unit else text
