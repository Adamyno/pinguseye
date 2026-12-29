"""Színek és stíluslap a PingusEye felületéhez."""
from __future__ import annotations

BG = "#0f1216"
CARD = "#171c22"
CARD_HOVER = "#1d242c"
CARD_SEL = "#1c2836"
BORDER = "#2a333d"
TEXT = "#e6edf3"
MUTED = "#8b98a5"
ACCENT = "#4ea1ff"
GREEN = "#34d399"
LIME = "#a3e635"
AMBER = "#fbbf24"
ORANGE = "#fb923c"
RED = "#f87171"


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


STYLESHEET = f"""
* {{
    color: {TEXT};
    font-family: "Noto Sans", "DejaVu Sans", "Segoe UI", sans-serif;
    font-size: 10pt;
}}
QMainWindow, QWidget#root {{
    background: {BG};
}}
QSplitter::handle {{
    background: {BG};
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
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame#diskCard:hover {{
    background: {CARD_HOVER};
}}
QFrame#diskCard[selected="true"] {{
    background: {CARD_SEL};
    border: 1px solid {ACCENT};
}}
QLabel#cardTitle {{ font-size: 10.5pt; font-weight: 600; }}
QLabel#cardSub {{ color: {MUTED}; font-size: 8.5pt; }}
QLabel#cardHealth {{ font-size: 9.5pt; font-weight: 600; }}
QLabel#cardWarn {{ color: {AMBER}; font-size: 8.5pt; }}
QProgressBar#cardBar {{
    background: #242c35;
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
QLabel#subtitle {{ color: {MUTED}; font-size: 10pt; }}
QLabel#sectionTitle {{ font-size: 10pt; font-weight: 700; color: {MUTED};
    letter-spacing: 0.5px; }}
QFrame#statBox {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QLabel#statValue {{ font-size: 11pt; font-weight: 600; }}
QLabel#statLabel {{ color: {MUTED}; font-size: 8pt; }}
QLabel#reason {{
    color: {AMBER};
    font-size: 9.5pt;
}}
QLabel#reasonNote {{
    color: {MUTED};
    font-size: 9.5pt;
}}

/* Tabok */
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 8px;
    background: {CARD};
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 16px;
    border: none;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover {{ color: {TEXT}; }}

/* Táblázat */
QTableWidget {{
    background: transparent;
    border: none;
    gridline-color: transparent;
    alternate-background-color: #1b2129;
    selection-background-color: #24374d;
    selection-color: {TEXT};
    outline: 0;
}}
QHeaderView::section {{
    background: {CARD};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 7px 8px;
    font-size: 8.5pt;
    font-weight: 600;
}}
QTableWidget::item {{
    padding: 6px 8px;
    border-bottom: 1px solid #202830;
}}

/* Gombok */
QPushButton {{
    background: #243040;
    border: 1px solid #33455c;
    border-radius: 7px;
    padding: 8px 16px;
    font-weight: 600;
}}
QPushButton:hover {{ background: #2c3b50; }}
QPushButton:pressed {{ background: #1c2836; }}
QPushButton:disabled {{ color: #5b6774; background: #1a2028; border-color: #232b34; }}
QPushButton#primary {{ background: #1f4f86; border-color: #2e6cb5; }}
QPushButton#primary:hover {{ background: #265da0; }}
QPushButton#danger {{ background: #4a2323; border-color: #6b3232; }}
QPushButton#danger:hover {{ background: #5a2a2a; }}
QPushButton#flat {{
    background: transparent;
    border: 1px solid {BORDER};
    padding: 6px 12px;
    color: {MUTED};
}}
QPushButton#flat:hover {{ color: {TEXT}; background: {CARD_HOVER}; }}

QToolTip {{
    background: #222a33;
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 4px 6px;
}}

/* Nyelvválasztó */
QComboBox {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
    color: {TEXT};
}}
QComboBox:hover {{ border-color: #3a4757; background: {CARD_HOVER}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background: {CARD};
    border: 1px solid {BORDER};
    selection-background-color: #253242;
    selection-color: {TEXT};
    outline: 0;
}}

/* Görgetősávok */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px 0 2px 2px;
}}
QScrollBar::handle:vertical {{
    background: #33414f;
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: #465a70; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px 0 2px 2px;
}}
QScrollBar::handle:horizontal {{
    background: #33414f;
    border-radius: 4px;
    min-width: 32px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}
QStatusBar {{
    color: {MUTED};
    font-size: 9pt;
}}
QStatusBar::item {{ border: none; }}

/* Teszt oldal */
QLabel#testHeading {{ font-size: 12pt; font-weight: 700; }}
QLabel#testText {{ color: {MUTED}; }}
QFrame#testCard {{
    background: #1a2027;
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QProgressBar#testBar {{
    background: #242c35;
    border: none;
    border-radius: 4px;
    height: 10px;
    max-height: 10px;
    text-align: center;
    font-size: 8pt;
}}
QProgressBar#testBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}
"""
