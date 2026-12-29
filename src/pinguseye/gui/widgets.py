"""Saját rajzolt és összetett widgetek."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar,
                               QSizePolicy, QVBoxLayout, QWidget)

from ..core import units
from ..core.model import Disk, human_bytes
from . import theme


class HealthRing(QWidget):
    """Kör alakú egészség-jelző 0-100 pontszámmal."""

    def __init__(self, size: int = 108, parent: QWidget | None = None):
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self._score: int | None = None
        self._label = ""

    def set_value(self, score: int | None, label: str = "") -> None:
        self._score = score
        self._label = label
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        pen_w = max(7.0, w * 0.085)
        rect = QRectF(pen_w / 2 + 1, pen_w / 2 + 1, w - pen_w - 2, w - pen_w - 2)

        pen = QPen(QColor("#242c35"), pen_w, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 225 * 16, -270 * 16)

        color = theme.health_color(self._score)
        if self._score is not None:
            pen.setColor(QColor(color))
            p.setPen(pen)
            p.drawArc(rect, 225 * 16, int(-270 * 16 * max(0, min(100, self._score)) / 100))

        f = QFont(self.font())
        f.setPointSizeF(w * 0.23)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(color))
        num_rect = QRectF(0, rect.top() + w * 0.02, w, rect.height() * 0.68)
        p.drawText(num_rect, Qt.AlignCenter, "–" if self._score is None else str(self._score))

        if self._label:
            f2 = QFont(self.font())
            f2.setPointSizeF(max(6.8, w * 0.088))
            f2.setBold(True)
            fm = QFontMetricsF(f2)
            max_w = w * 0.56
            while f2.pointSizeF() > 5.4 and fm.horizontalAdvance(self._label) > max_w:
                f2.setPointSizeF(f2.pointSizeF() - 0.4)
                fm = QFontMetricsF(f2)
            p.setFont(f2)
            p.setPen(QColor(theme.MUTED))
            lbl_rect = QRectF(0, rect.center().y() + w * 0.13, w, w * 0.22)
            p.drawText(lbl_rect, Qt.AlignHCenter | Qt.AlignTop, self._label)
        p.end()


class StatBox(QFrame):
    """Statisztika-kártya: a típus (címke) felül, az érték középen."""

    def __init__(self, label: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("statBox")
        self.setMinimumHeight(86)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(2)
        self.caption = QLabel(label)
        self.caption.setObjectName("statLabel")
        self.caption.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.value_label = QLabel("–")
        self.value_label.setObjectName("statValue")
        self.value_label.setAlignment(Qt.AlignCenter)
        self.value_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        lay.addWidget(self.caption)
        lay.addWidget(self.value_label, 1)

    def set_caption(self, text: str) -> None:
        self.caption.setText(text)

    def set_value(self, text: str, tooltip: str = "") -> None:
        self.value_label.setText(text)
        self.setToolTip(tooltip or text)


class TempBadge(QLabel):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)

    def set_temp(self, temp: float | None) -> None:
        color = theme.temp_color(temp)
        c = QColor(color)
        bg = QColor(c)
        bg.setAlpha(32)
        self.setText(units.fmt_temp(temp))
        self.setStyleSheet(
            f"QLabel {{ color: {color}; background: rgba({bg.red()},{bg.green()},{bg.blue()},{bg.alpha()});"
            f" border-radius: 13px; padding: 5px 12px; font-weight: 700; font-size: 11pt; }}"
        )


class DiskCard(QFrame):
    """Kattintható lemezkártya a bal oldali listában."""

    clicked = Signal(str)

    def __init__(self, disk: Disk, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("diskCard")
        self.setProperty("selected", "false")
        self.setCursor(Qt.PointingHandCursor)
        self.device = disk.device
        self._selected = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(13, 11, 13, 11)
        lay.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.title = QLabel()
        self.title.setObjectName("cardTitle")
        self.temp = QLabel()
        self.temp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(self.title, 1)
        top.addWidget(self.temp, 0)
        lay.addLayout(top)

        self.sub = QLabel()
        self.sub.setObjectName("cardSub")
        lay.addWidget(self.sub)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.bar = QProgressBar()
        self.bar.setObjectName("cardBar")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 100)
        self.bar.setFixedHeight(6)
        self.bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.health = QLabel()
        self.health.setObjectName("cardHealth")
        row.addWidget(self.bar, 1)
        row.addWidget(self.health, 0)
        lay.addLayout(row)

        self.warn = QLabel()
        self.warn.setObjectName("cardWarn")
        self.warn.setWordWrap(True)
        lay.addWidget(self.warn)

        self.set_disk(disk)

    def set_disk(self, disk: Disk) -> None:
        self.device = disk.device
        name = disk.model or disk.name
        self.title.setText(name[:34] + ("…" if len(name) > 34 else ""))
        self.title.setToolTip(f"{disk.model}\n{disk.serial}")
        temp_txt = units.fmt_temp(disk.temp_c)
        self.temp.setText(temp_txt)
        self.temp.setStyleSheet(f"color: {theme.temp_color(disk.temp_c)}; font-weight: 700; font-size: 11pt;")
        tport = (disk.transport or "").upper() or "?"
        self.sub.setText(f"{disk.name} · {disk.kind_label} · {human_bytes(disk.size_bytes)} · {tport}")

        score = disk.health
        self.bar.setValue(score or 0)
        color = theme.health_color(score)
        self.bar.setStyleSheet(
            f"QProgressBar#cardBar::chunk {{ background: {color}; border-radius: 3px; }}"
        )
        self.health.setText("–" if score is None else f"{score}% · {disk.health_label}")
        self.health.setStyleSheet(f"color: {color};")

        if disk.error and not disk.attrs:
            self.warn.setText("⚠ " + disk.error[:90])
        elif disk.health_reasons:
            self.warn.setText("⚠ " + " · ".join(disk.health_reasons[:2]))
        elif disk.health_notes:
            self.warn.setText(disk.health_notes[0])
            self.warn.setStyleSheet(f"color: {theme.MUTED}; font-size: 8.5pt;")
            return
        else:
            self.warn.setText("")
        self.warn.setStyleSheet(f"color: {theme.AMBER}; font-size: 8.5pt;")

    def set_selected(self, selected: bool) -> None:
        if selected == self._selected:
            return
        self._selected = selected
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.device)
        super().mousePressEvent(event)


def make_tray_pixmap(temp: float | None, score: int | None, size: int = 64,
                     unit: str | None = None) -> QPixmap:
    """Tálcaikon: hőmérséklet számjegyekkel (fokjel nélkül) + egészség-sáv.

    A ``temp`` Celsius-fokban értendő; a megjelenítés a ``unit`` (alapból az
    aktuális beállítás) szerint történik.
    """
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)

    bg = QRectF(1.5, 1.5, size - 3, size - 3)
    p.setBrush(QColor(theme.TRAY_BG))
    p.setPen(QPen(QColor(theme.TRAY_BORDER), 2))
    p.drawRoundedRect(bg, size * 0.22, size * 0.22)

    tcolor = theme.temp_color(temp)
    f = QFont("DejaVu Sans")
    text = "–" if temp is None else units.fmt_temp(temp, unit, with_unit=False)
    f.setPixelSize(int(size * (0.34 if len(text) >= 3 else 0.40)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(tcolor))
    p.drawText(QRectF(0, size * 0.10, size, size * 0.50), Qt.AlignCenter, text)

    # egészség-sáv
    bar_x, bar_w = size * 0.16, size * 0.68
    bar_y, bar_h = size * 0.70, size * 0.13
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(theme.TRAY_TRACK))
    p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), bar_h / 2, bar_h / 2)
    if score is not None:
        p.setBrush(QColor(theme.health_color(score)))
        filled = max(bar_h, bar_w * max(0, min(100, score)) / 100)
        p.drawRoundedRect(QRectF(bar_x, bar_y, filled, bar_h), bar_h / 2, bar_h / 2)
    p.end()
    return pm


def make_tray_icon(temp: float | None, score: int | None, unit: str | None = None) -> QIcon:
    icon = QIcon()
    for s in (32, 48, 64, 96):
        icon.addPixmap(make_tray_pixmap(temp, score, s, unit))
    return icon
