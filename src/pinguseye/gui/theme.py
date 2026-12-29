"""Színek, világos/sötét paletta és stíluslap a PingusEye felületéhez.

A modul szintű színnevek (BG, CARD, TEXT, MUTED, ACCENT, ...) mindig az aktuális
palettát tükrözik – a widgetek futásidőben ezeket olvassák, ezért a témaváltás
után elég a stíluslapot újra alkalmazni és a nézetet újrarajzoltatni.
"""
from __future__ import annotations

DARK: dict[str, str] = {
    "bg": "#0f1216", "card": "#171c22", "card_hover": "#1d242c", "card_sel": "#1c2836",
    "border": "#2a333d", "text": "#e6edf3", "muted": "#8b98a5", "accent": "#4ea1ff",
    "green": "#34d399", "lime": "#a3e635", "amber": "#fbbf24", "orange": "#fb923c",
    "red": "#f87171",
    "track": "#242c35", "alt_row": "#1b2129", "row_line": "#202830", "sel_row": "#24374d",
    "btn": "#243040", "btn_border": "#33455c", "btn_hover": "#2c3b50", "btn_press": "#1c2836",
    "primary": "#1f4f86", "primary_border": "#2e6cb5", "primary_hover": "#265da0",
    "danger": "#4a2323", "danger_border": "#6b3232", "danger_hover": "#5a2a2a",
    "tooltip": "#222a33", "menu_sel": "#253242", "testcard": "#1a2027",
    "disabled_fg": "#5b6774", "disabled_bg": "#1a2028", "disabled_border": "#232b34",
    "scroll": "#33414f", "scroll_hover": "#465a70",
    "tray_bg": "#11171e", "tray_border": "#33414f", "tray_track": "#26303b",
    "card_warn_bg": "rgba(251, 191, 36, 30)", "card_fail_bg": "rgba(248, 113, 113, 40)",
}

LIGHT: dict[str, str] = {
    "bg": "#eef1f5", "card": "#ffffff", "card_hover": "#f4f7fb", "card_sel": "#e2eefc",
    "border": "#d3dae2", "text": "#16202a", "muted": "#5b6b7c", "accent": "#1f6fd0",
    "green": "#0f8a5f", "lime": "#5b8c00", "amber": "#b26a00", "orange": "#c2410c",
    "red": "#c62828",
    "track": "#e4e9f0", "alt_row": "#f4f7fa", "row_line": "#e6ebf1", "sel_row": "#d5e6fa",
    "btn": "#e8eef6", "btn_border": "#c3cfdd", "btn_hover": "#dce6f2", "btn_press": "#cddcec",
    "primary": "#1d5fa8", "primary_border": "#14498a", "primary_hover": "#226cb9",
    "danger": "#b3261e", "danger_border": "#8c1d16", "danger_hover": "#c5322a",
    "tooltip": "#ffffff", "menu_sel": "#dbe9fa", "testcard": "#f7f9fc",
    "disabled_fg": "#9aa8b6", "disabled_bg": "#f0f3f7", "disabled_border": "#dde3ea",
    "scroll": "#b9c5d2", "scroll_hover": "#98a7b7",
    "tray_bg": "#ffffff", "tray_border": "#c3cfdd", "tray_track": "#dbe3ec",
    "card_warn_bg": "rgba(226, 140, 0, 26)", "card_fail_bg": "rgba(198, 40, 40, 26)",
}

PALETTES = {"dark": DARK, "light": LIGHT}
_mode = "dark"

# --- nyilvános színnevek (a modul betöltésekor a sötét paletta) -------------
BG = CARD = CARD_HOVER = CARD_SEL = BORDER = TEXT = MUTED = ACCENT = ""
GREEN = LIME = AMBER = ORANGE = RED = ""
TRACK = TRAY_BG = TRAY_BORDER = TRAY_TRACK = ""

_NAMES = ("bg", "card", "card_hover", "card_sel", "border", "text", "muted", "accent",
          "green", "lime", "amber", "orange", "red", "track", "tray_bg", "tray_border",
          "tray_track")


def _apply(p: dict[str, str]) -> None:
    g = globals()
    for name in _NAMES:
        g[name.upper()] = p[name]


_apply(DARK)


def mode() -> str:
    return _mode


def palette() -> dict[str, str]:
    return PALETTES[_mode]


def set_mode(new_mode: str) -> str:
    """'light' / 'dark' beállítása; visszaadja az érvényes módot."""
    global _mode
    m = str(new_mode or "").strip().lower()
    _mode = "light" if m in ("light", "nappali", "vilagos", "világos", "white") else "dark"
    _apply(PALETTES[_mode])
    return _mode


def toggle() -> str:
    return set_mode("light" if _mode == "dark" else "dark")


def health_color(score: int | None) -> str:
    if score is None:
        return MUTED
    if score >= 95:
        return GREEN
    if score >= 85:
        return LIME
    if score >= 70:
        return AMBER
    if score >= 50:
        return ORANGE
    return RED


def temp_color(temp: float | None) -> str:
    """Szín a Celsius-fokban megadott hőmérséklethez (a küszöbök °C-ban értendők)."""
    if temp is None:
        return MUTED
    if temp >= 65:
        return RED
    if temp >= 55:
        return AMBER
    if temp >= 45:
        return LIME
    return GREEN


def temp_color_for_tray(temp: float | None) -> str:
    return temp_color(temp)


def stylesheet() -> str:
    """A teljes alkalmazás stíluslapja az aktuális palettából."""
    P = palette()
    return f"""
* {{
    color: {P['text']};
    font-family: "Noto Sans", "DejaVu Sans", "Segoe UI", sans-serif;
    font-size: 10pt;
}}
QMainWindow, QWidget#root {{
    background: {P['bg']};
}}
QSplitter::handle {{
    background: {P['bg']};
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}

/* Bal oldali lemezkártyák */
QFrame#diskCard {{
    background: {P['card']};
    border: 1px solid {P['border']};
    border-radius: 10px;
}}
QFrame#diskCard:hover {{
    background: {P['card_hover']};
}}
QFrame#diskCard[selected="true"] {{
    background: {P['card_sel']};
    border: 1px solid {P['accent']};
}}
QLabel#cardTitle {{ font-size: 10.5pt; font-weight: 600; }}
QLabel#cardSub {{ color: {P['muted']}; font-size: 8.5pt; }}
QLabel#cardHealth {{ font-size: 9.5pt; font-weight: 600; }}
QLabel#cardWarn {{ color: {P['amber']}; font-size: 8.5pt; }}
QProgressBar#cardBar {{
    background: {P['track']};
    border: none;
    border-radius: 3px;
    height: 6px;
    max-height: 6px;
}}
QProgressBar#cardBar::chunk {{
    border-radius: 3px;
}}

/* Fejléc */
QLabel#title {{ font-size: 19pt; font-weight: 700; }}
QLabel#subtitle {{ color: {P['muted']}; font-size: 10pt; }}
QLabel#sectionTitle {{ font-size: 10pt; font-weight: 700; color: {P['muted']};
    letter-spacing: 0.5px; }}
QFrame#statBox {{
    background: {P['card']};
    border: 1px solid {P['border']};
    border-radius: 8px;
}}
QLabel#statLabel {{ color: {P['muted']}; font-size: 8pt; font-weight: 600;
    letter-spacing: 0.4px; }}
QLabel#statValue {{ font-size: 15pt; font-weight: 700; }}
QLabel#reason {{
    color: {P['amber']};
    font-size: 9.5pt;
}}
QLabel#reasonNote {{
    color: {P['muted']};
    font-size: 9.5pt;
}}
QPushButton#hamburger {{
    background: transparent;
    border: 1px solid {P['border']};
    border-radius: 8px;
    padding: 0;
    font-size: 15pt;
    color: {P['muted']};
}}
QPushButton#hamburger:hover {{ color: {P['text']}; background: {P['card_hover']}; }}
QPushButton#hamburger:pressed {{ background: {P['card_sel']}; }}

/* Tabok */
QTabWidget::pane {{
    border: 1px solid {P['border']};
    border-radius: 8px;
    background: {P['card']};
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {P['muted']};
    padding: 8px 16px;
    border: none;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    color: {P['text']};
    border-bottom: 2px solid {P['accent']};
}}
QTabBar::tab:hover {{ color: {P['text']}; }}

/* Táblázat */
QTableWidget {{
    background: transparent;
    border: none;
    gridline-color: transparent;
    alternate-background-color: {P['alt_row']};
    selection-background-color: {P['sel_row']};
    selection-color: {P['text']};
    outline: 0;
}}
QHeaderView::section {{
    background: {P['card']};
    color: {P['muted']};
    border: none;
    border-bottom: 1px solid {P['border']};
    padding: 7px 8px;
    font-size: 8.5pt;
    font-weight: 600;
}}
QTableWidget::item {{
    padding: 6px 8px;
    border-bottom: 1px solid {P['row_line']};
}}

/* Gombok */
QPushButton {{
    background: {P['btn']};
    border: 1px solid {P['btn_border']};
    border-radius: 7px;
    padding: 8px 16px;
    font-weight: 600;
}}
QPushButton:hover {{ background: {P['btn_hover']}; }}
QPushButton:pressed {{ background: {P['btn_press']}; }}
QPushButton:disabled {{ color: {P['disabled_fg']}; background: {P['disabled_bg']};
    border-color: {P['disabled_border']}; }}
QPushButton#primary {{ background: {P['primary']}; border-color: {P['primary_border']};
    color: #ffffff; }}
QPushButton#primary:hover {{ background: {P['primary_hover']}; }}
QPushButton#danger {{ background: {P['danger']}; border-color: {P['danger_border']};
    color: #ffffff; }}
QPushButton#danger:hover {{ background: {P['danger_hover']}; }}
QPushButton#flat {{
    background: transparent;
    border: 1px solid {P['border']};
    padding: 6px 12px;
    color: {P['muted']};
}}
QPushButton#flat:hover {{ color: {P['text']}; background: {P['card_hover']}; }}

QToolTip {{
    background: {P['tooltip']};
    color: {P['text']};
    border: 1px solid {P['border']};
    padding: 4px 6px;
}}

/* Menük (hamburger menü és tálcamenü) */
QMenu {{
    background: {P['card']};
    border: 1px solid {P['border']};
    padding: 5px;
}}
QMenu::item {{
    padding: 6px 22px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{ background: {P['menu_sel']}; }}
QMenu::item:disabled {{ color: {P['muted']}; }}
QMenu::separator {{ height: 1px; background: {P['border']}; margin: 5px 8px; }}
QMenu::indicator:checked {{ background: {P['accent']}; border-radius: 4px; }}

/* Görgetősávok */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px 0 2px 2px;
}}
QScrollBar::handle:vertical {{
    background: {P['scroll']};
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: {P['scroll_hover']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px 0 2px 2px;
}}
QScrollBar::handle:horizontal {{
    background: {P['scroll']};
    border-radius: 4px;
    min-width: 32px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}
QStatusBar {{
    color: {P['muted']};
    font-size: 9pt;
}}
QStatusBar::item {{ border: none; }}

/* Teszt oldal */
QLabel#testHeading {{ font-size: 12pt; font-weight: 700; }}
QLabel#testText {{ color: {P['muted']}; }}
QFrame#testCard {{
    background: {P['testcard']};
    border: 1px solid {P['border']};
    border-radius: 8px;
}}
QProgressBar#testBar {{
    background: {P['track']};
    border: none;
    border-radius: 4px;
    height: 10px;
    max-height: 10px;
    text-align: center;
    font-size: 8pt;
}}
QProgressBar#testBar::chunk {{
    background: {P['accent']};
    border-radius: 4px;
}}
"""


# Visszafelé kompatibilis név (a modul betöltésekor érvényes sötét stíluslap).
STYLESHEET = stylesheet()
