"""Főablak: lemezlista, részletes SMART nézet, öntesztek, nyelvválasztó."""
from __future__ import annotations

import time

from PySide6.QtCore import QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFrame, QHBoxLayout,
                               QHeaderView, QLabel, QMainWindow, QMenu, QPushButton,
                               QProgressBar, QScrollArea, QStatusBar, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from .. import i18n
from ..core import units
from ..core.model import Disk, human_bytes, human_hours
from ..core.smartctl import abort_selftest, collect_disks, start_selftest
from ..i18n import t
from . import theme
from .widgets import DiskCard, HealthRing, StatBox, TempBadge

STATUS_ICON = {"ok": "✓", "warn": "⚠", "fail": "✕"}


def _kind_label(kind: str) -> str:
    """Önteszt-típus neve a katalógusból (short/long/conveyance/extended)."""
    if not kind:
        return ""
    return t(f"test.kind.{kind}")


class RefreshWorker(QThread):
    done = Signal(list, str)

    def run(self) -> None:  # noqa: D401
        try:
            disks = collect_disks()
            self.done.emit(disks, "")
        except Exception as e:  # pragma: no cover - védelem
            self.done.emit([], f"{type(e).__name__}: {e}")


class FuncWorker(QThread):
    done = Signal(object)

    def __init__(self, fn, *args):
        super().__init__()
        self._fn = fn
        self._args = args

    def run(self) -> None:
        try:
            res = self._fn(*self._args)
        except Exception as e:  # pragma: no cover
            res = (False, f"{type(e).__name__}: {e}")
        self.done.emit(res)


class MainWindow(QMainWindow):
    disksChanged = Signal(list)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(t("app.window_title"))
        self.resize(1200, 780)
        self.setMinimumSize(1000, 660)

        self.disks: list[Disk] = []
        self.cards: dict[str, DiskCard] = {}
        self.selected_device: str | None = None
        self.tray = None
        self.unit = units.unit()
        self._menu: QMenu | None = None
        self._refresh_worker: RefreshWorker | None = None
        self._action_workers: list[FuncWorker] = []
        self._alert_state: dict[str, tuple] = {}
        self._last_update: float | None = None
        self._test_msg_until = 0.0

        self._build_ui()

        self._timer = QTimer(self)
        self._timer.setInterval(60_000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

        self._fast_timer = QTimer(self)
        self._fast_timer.setInterval(4_000)
        self._fast_timer.timeout.connect(self.refresh)

        QTimer.singleShot(100, self.refresh)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # --- bal oldal: lemezlista + nyelvválasztó
        left = QWidget()
        left.setFixedWidth(345)
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(18, 18, 8, 14)
        left_lay.setSpacing(10)

        head = QHBoxLayout()
        self.lbl_disks = QLabel(t("ui.disks"))
        self.lbl_disks.setObjectName("sectionTitle")
        head.addWidget(self.lbl_disks)
        head.addStretch(1)
        self.btn_refresh = QPushButton(t("ui.refresh"))
        self.btn_refresh.setObjectName("flat")
        self.btn_refresh.setToolTip(t("ui.refresh_tooltip"))
        self.btn_refresh.clicked.connect(self.refresh)
        head.addWidget(self.btn_refresh)
        left_lay.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cards_host = QWidget()
        self.cards_lay = QVBoxLayout(self.cards_host)
        self.cards_lay.setContentsMargins(0, 0, 6, 0)
        self.cards_lay.setSpacing(10)
        self.cards_lay.addStretch(1)
        self.scroll.setWidget(self.cards_host)
        left_lay.addWidget(self.scroll, 1)

        self.empty_label = QLabel(t("ui.searching"))
        self.empty_label.setStyleSheet(f"color: {theme.MUTED}; padding: 12px;")
        self.cards_lay.insertWidget(0, self.empty_label)

        outer.addWidget(left)

        # --- jobb oldal: részletek
        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(14, 18, 20, 10)
        right_lay.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(14)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.title = QLabel("–")
        self.title.setObjectName("title")
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("subtitle")
        self.subtitle.setWordWrap(True)
        self.reason = QLabel("")
        self.reason.setObjectName("reason")
        self.reason.setWordWrap(True)
        title_col.addWidget(self.title)
        title_col.addWidget(self.subtitle)
        title_col.addWidget(self.reason)
        title_col.addStretch(1)
        header.addLayout(title_col, 1)

        self.ring = HealthRing(112)
        header.addWidget(self.ring, 0, Qt.AlignVCenter)
        self.temp_badge = TempBadge()
        self.temp_badge.setFixedWidth(112)
        tv = QVBoxLayout()
        tv.setSpacing(4)
        tv.addStretch(1)
        self.temp_caption = QLabel(t("ui.temperature"))
        self.temp_caption.setObjectName("statLabel")
        self.temp_caption.setAlignment(Qt.AlignHCenter)
        tv.addWidget(self.temp_caption)
        tv.addWidget(self.temp_badge, 0, Qt.AlignHCenter)
        tv.addStretch(1)
        header.addLayout(tv)

        # hamburger menü: beállítások (megjelenés, mértékegység, nyelv)
        self.btn_menu = QPushButton("☰")
        self.btn_menu.setObjectName("hamburger")
        self.btn_menu.setFixedSize(40, 36)
        self.btn_menu.setCursor(Qt.PointingHandCursor)
        self.btn_menu.setToolTip(t("ui.settings"))
        self.btn_menu.clicked.connect(self._show_menu)
        header.addWidget(self.btn_menu, 0, Qt.AlignTop)
        right_lay.addLayout(header)

        # statisztika dobozok
        stats = QHBoxLayout()
        stats.setSpacing(8)
        self.stat_temp = StatBox(t("ui.stat_temp"))
        self.stat_poh = StatBox(t("ui.stat_poh"))
        self.stat_written = StatBox(t("ui.stat_written"))
        self.stat_read = StatBox(t("ui.stat_read"))
        self.stat_cycles = StatBox(t("ui.stat_cycles"))
        for s in (self.stat_temp, self.stat_poh, self.stat_written,
                  self.stat_read, self.stat_cycles):
            stats.addWidget(s, 1)
        right_lay.addLayout(stats)

        # tabok
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_smart_tab(), t("tab.smart"))
        self.tabs.addTab(self._build_test_tab(), t("tab.tests"))
        self.tabs.addTab(self._build_surface_tab(), t("tab.surface"))
        right_lay.addWidget(self.tabs, 1)

        outer.addWidget(right, 1)

        self.status = QStatusBar()
        self.status.setSizeGripEnabled(False)
        self.setStatusBar(self.status)
        self.status_label = QLabel(t("status.loading"))
        self.status.addWidget(self.status_label)

    def _build_smart_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(self._table_headers())
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setDefaultSectionSize(31)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setHighlightSections(False)
        lay.addWidget(self.table)

        self.attr_note = QLabel("")
        self.attr_note.setObjectName("statLabel")
        self.attr_note.setWordWrap(True)
        lay.addWidget(self.attr_note)
        return tab

    @staticmethod
    def _table_headers() -> list[str]:
        return [t("table.idx"), t("table.attr"), t("table.value"), t("table.worst"),
                t("table.thresh"), t("table.raw"), t("table.status")]

    def _build_test_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        self.test_heading = QLabel(t("test.heading"))
        self.test_heading.setObjectName("testHeading")
        lay.addWidget(self.test_heading)
        self.test_intro = QLabel(t("test.intro"))
        self.test_intro.setObjectName("testText")
        self.test_intro.setWordWrap(True)
        lay.addWidget(self.test_intro)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        self.btn_short = QPushButton(t("test.short"))
        self.btn_short.setObjectName("primary")
        self.btn_short.clicked.connect(lambda: self._start_test("short"))
        self.btn_long = QPushButton(t("test.long"))
        self.btn_long.clicked.connect(lambda: self._start_test("long"))
        self.btn_abort = QPushButton(t("test.abort"))
        self.btn_abort.setObjectName("danger")
        self.btn_abort.clicked.connect(self._abort_test)
        btns.addWidget(self.btn_short)
        btns.addWidget(self.btn_long)
        btns.addWidget(self.btn_abort)
        btns.addStretch(1)
        lay.addLayout(btns)

        card = QFrame()
        card.setObjectName("testCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(8)
        self.test_status = QLabel(t("test.idle"))
        self.test_status.setStyleSheet("font-weight: 600; font-size: 11pt;")
        self.test_bar = QProgressBar()
        self.test_bar.setObjectName("testBar")
        self.test_bar.setTextVisible(False)
        self.test_bar.setRange(0, 100)
        self.test_bar.setValue(0)
        self.test_bar.setVisible(False)
        self.test_result = QLabel("")
        self.test_result.setObjectName("testText")
        self.test_result.setWordWrap(True)
        cl.addWidget(self.test_status)
        cl.addWidget(self.test_bar)
        cl.addWidget(self.test_result)
        lay.addWidget(card)

        self.test_msg = QLabel("")
        self.test_msg.setWordWrap(True)
        lay.addWidget(self.test_msg)

        self.test_hint = QLabel(t("test.hint"))
        self.test_hint.setObjectName("statLabel")
        self.test_hint.setWordWrap(True)
        lay.addWidget(self.test_hint)
        lay.addStretch(1)
        return tab

    def _build_surface_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)

        self.surface_heading = QLabel(t("surface.heading"))
        self.surface_heading.setObjectName("testHeading")
        lay.addWidget(self.surface_heading)

        self.surface_body = QLabel(t("surface.body"))
        self.surface_body.setWordWrap(True)
        self.surface_body.setObjectName("testText")
        lay.addWidget(self.surface_body)
        lay.addStretch(1)
        return tab

    # -------------------------------------------------------------- beállítások
    def _show_menu(self) -> None:
        """Hamburger menü megnyitása a ☰ gomb alatt."""
        menu = self._rebuild_menu()
        pos = self.btn_menu.mapToGlobal(self.btn_menu.rect().bottomLeft())
        menu.popup(pos)

    def _rebuild_menu(self) -> QMenu:
        """Beállítások menü: megjelenés, mértékegység, nyelv."""
        menu = QMenu(self)
        self._menu = menu

        # Megjelenés (sötét / világos)
        theme_menu = menu.addMenu(t("ui.theme"))
        theme_group = QActionGroup(theme_menu)
        theme_group.setExclusive(True)
        for mode, key in (("dark", "ui.theme_dark"), ("light", "ui.theme_light")):
            act = QAction(t(key), theme_menu)
            act.setCheckable(True)
            act.setChecked(theme.mode() == mode)
            act.triggered.connect(lambda _checked=False, md=mode: self.set_theme(md))
            theme_group.addAction(act)
            theme_menu.addAction(act)

        # Hőmérséklet mértékegysége (°C / °F)
        unit_menu = menu.addMenu(t("ui.units"))
        unit_group = QActionGroup(unit_menu)
        unit_group.setExclusive(True)
        for code, key in (("C", "ui.unit_c"), ("F", "ui.unit_f")):
            act = QAction(t(key), unit_menu)
            act.setCheckable(True)
            act.setChecked(units.unit() == code)
            act.triggered.connect(lambda _checked=False, c=code: self.set_unit(c))
            unit_group.addAction(act)
            unit_menu.addAction(act)

        # Nyelv
        lang_menu = menu.addMenu(t("ui.language"))
        lang_group = QActionGroup(lang_menu)
        lang_group.setExclusive(True)
        for code, native_name in i18n.available_languages():
            act = QAction(native_name, lang_menu)
            act.setCheckable(True)
            act.setChecked(code == i18n.language())
            act.triggered.connect(lambda _checked=False, c=code: self.set_language(c))
            lang_group.addAction(act)
            lang_menu.addAction(act)

        return menu

    def set_language(self, code: str) -> None:
        """Nyelv váltása futás közben: mentés, felület újrafordítása."""
        code = i18n.set_language(code)
        QSettings().setValue("language", code)
        self.retranslate()
        if self.tray is not None:
            self.tray.retranslate()
        self.disksChanged.emit(self.disks)

    def set_theme(self, mode: str) -> None:
        """Sötét / világos megjelenés váltása futás közben."""
        mode = theme.set_mode(mode)
        QSettings().setValue("theme", mode)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(theme.stylesheet())
        self.empty_label.setStyleSheet(f"color: {theme.MUTED}; padding: 12px;")
        self.retranslate()
        if self.tray is not None:
            self.tray.retranslate()
        self.disksChanged.emit(self.disks)

    def set_unit(self, code: str) -> None:
        """Hőmérséklet-mértékegység (°C / °F) váltása: mentés + frissítés."""
        self.unit = units.set_unit(code)
        QSettings().setValue("unit", self.unit)
        self.retranslate()
        if self.tray is not None:
            self.tray.retranslate()
        self.refresh()

    def retranslate(self) -> None:
        """Minden statikus felirat újrafordítása (nyelvváltás után)."""
        self.setWindowTitle(t("app.window_title"))
        self.lbl_disks.setText(t("ui.disks"))
        self.btn_refresh.setText(t("ui.refresh"))
        self.btn_refresh.setToolTip(t("ui.refresh_tooltip"))
        self.empty_label.setText(t("ui.no_disks") if not self.disks else t("ui.searching"))
        self.temp_caption.setText(t("ui.temperature"))
        self.btn_menu.setToolTip(t("ui.settings"))
        self.stat_temp.set_caption(t("ui.stat_temp"))
        self.stat_poh.set_caption(t("ui.stat_poh"))
        self.stat_written.set_caption(t("ui.stat_written"))
        self.stat_read.set_caption(t("ui.stat_read"))
        self.stat_cycles.set_caption(t("ui.stat_cycles"))
        self.tabs.setTabText(0, t("tab.smart"))
        self.tabs.setTabText(1, t("tab.tests"))
        self.tabs.setTabText(2, t("tab.surface"))
        self.table.setHorizontalHeaderLabels(self._table_headers())
        self.test_heading.setText(t("test.heading"))
        self.test_intro.setText(t("test.intro"))
        self.btn_short.setText(t("test.short"))
        self.btn_long.setText(t("test.long"))
        self.btn_abort.setText(t("test.abort"))
        self.test_hint.setText(t("test.hint"))
        self.surface_heading.setText(t("surface.heading"))
        self.surface_body.setText(t("surface.body"))
        self._rebuild_cards(self.disks)
        self._update_detail()
        self._update_status()

    # --------------------------------------------------------------- adatfolyam
    def refresh(self) -> None:
        if self._refresh_worker is not None and self._refresh_worker.isRunning():
            return
        self.btn_refresh.setEnabled(False)
        w = RefreshWorker()
        w.done.connect(self._on_refresh_done)
        w.finished.connect(lambda: self.btn_refresh.setEnabled(True))
        self._refresh_worker = w
        w.start()

    def _on_refresh_done(self, disks: list, err: str) -> None:
        self.btn_refresh.setEnabled(True)
        if err:
            self.status_label.setText(t("status.error", err=err))
            return
        self._last_update = time.time()
        self.disks = disks
        self._rebuild_cards(disks)
        if self.selected_device not in {d.device for d in disks}:
            self.selected_device = disks[0].device if disks else None
        self._apply_selection()
        self._update_detail()
        self._check_alerts(disks)
        self._update_status()
        self.disksChanged.emit(disks)

        running = any(d.selftest.running for d in disks)
        if running and not self._fast_timer.isActive():
            self._fast_timer.start()
        elif not running and self._fast_timer.isActive():
            self._fast_timer.stop()

    def _update_status(self) -> None:
        if self._last_update is None:
            self.status_label.setText(t("status.loading"))
            return
        self.status_label.setText(t(
            "status.last_update",
            time=time.strftime("%H:%M:%S", time.localtime(self._last_update)),
            n=len(self.disks),
            src="smartctl",
        ))

    def _rebuild_cards(self, disks: list[Disk]) -> None:
        bar_pos = self.scroll.verticalScrollBar().value()
        for c in self.cards.values():
            self.cards_lay.removeWidget(c)
            c.deleteLater()
        self.cards.clear()
        self.empty_label.setVisible(not disks)
        self.empty_label.setText(t("ui.no_disks") if not disks else t("ui.searching"))
        for d in disks:
            card = DiskCard(d)
            card.clicked.connect(self._select_device)
            self.cards_lay.insertWidget(self.cards_lay.count() - 1, card)
            self.cards[d.device] = card
        self.scroll.verticalScrollBar().setValue(bar_pos)

    def _select_device(self, device: str) -> None:
        self.selected_device = device
        self._apply_selection()
        self._update_detail()

    def _apply_selection(self) -> None:
        for dev, card in self.cards.items():
            card.set_selected(dev == self.selected_device)

    def _current_disk(self) -> Disk | None:
        for d in self.disks:
            if d.device == self.selected_device:
                return d
        return None

    def _update_detail(self) -> None:
        disk = self._current_disk()
        if disk is None:
            self.title.setText(t("ui.no_disk"))
            self.subtitle.setText("")
            self.reason.setText("")
            self.ring.set_value(None, "")
            self.temp_badge.set_temp(None)
            self.table.setRowCount(0)
            return

        self.title.setText(disk.model or disk.name)
        tport = (disk.transport or "?").upper()
        parts = [disk.name, disk.kind_label, human_bytes(disk.size_bytes), tport]
        if disk.serial:
            parts.append(f"S/N {disk.serial}")
        if disk.firmware:
            parts.append(f"FW {disk.firmware}")
        if disk.host:
            parts.append(t("ui.host", host=disk.host))
        self.subtitle.setText("  ·  ".join(parts))
        self.ring.set_value(disk.health, disk.health_label)
        self.temp_badge.set_temp(disk.temp_c)

        if disk.error and not disk.attrs:
            self.reason.setText("⚠ " + disk.error)
            self.reason.setObjectName("reason")
        elif disk.health_reasons:
            self.reason.setText("⚠ " + "   ·   ".join(disk.health_reasons))
            self.reason.setObjectName("reason")
        elif disk.health_notes:
            self.reason.setText("ℹ " + "   ·   ".join(disk.health_notes))
            self.reason.setObjectName("reasonNote")
        else:
            self.reason.setText("")
        self.reason.style().unpolish(self.reason)
        self.reason.style().polish(self.reason)

        self.stat_temp.set_value(units.fmt_temp(disk.temp_c), t("tip.temp"))
        self.stat_poh.set_value(human_hours(disk.power_on_hours), t("tip.poh"))
        self.stat_written.set_value(human_bytes(disk.data_written_bytes), t("tip.written"))
        self.stat_read.set_value(human_bytes(disk.data_read_bytes), t("tip.read"))
        self.stat_cycles.set_value("–" if disk.power_cycles is None else str(disk.power_cycles),
                                   t("tip.cycles"))

        self._fill_table(disk)
        self._update_test_tab(disk)

    def _fill_table(self, disk: Disk) -> None:
        self.table.setRowCount(0)
        self.table.setRowCount(len(disk.attrs))
        # NVMe-nél nincs normalizált Érték/Worst/Küszöb – elrejtjük a három oszlopot
        for col in (2, 3, 4):
            self.table.setColumnHidden(col, disk.is_nvme)
        bg_warn = QBrush(QColor(251, 191, 36, 30))
        bg_fail = QBrush(QColor(248, 113, 113, 40))
        fg_warn = QBrush(QColor(theme.AMBER))
        fg_fail = QBrush(QColor(theme.RED))
        fg_ok = QBrush(QColor(theme.GREEN))
        right = Qt.AlignRight | Qt.AlignVCenter
        center = Qt.AlignCenter

        for row, a in enumerate(disk.attrs):
            vals = [
                str(a.id),
                a.name,
                "" if a.value is None else str(a.value),
                "" if a.worst is None else str(a.worst),
                "" if a.thresh is None else str(a.thresh),
                a.raw_str,
                STATUS_ICON.get(a.status, "✓"),
            ]
            brush = bg_fail if a.status == "fail" else (bg_warn if a.status == "warn" else None)
            for col, text in enumerate(vals):
                it = QTableWidgetItem(text)
                if col == 0:
                    it.setTextAlignment(center)
                elif col in (2, 3, 4):
                    it.setTextAlignment(right)
                elif col == 6:
                    it.setTextAlignment(center)
                    it.setForeground(fg_fail if a.status == "fail" else (fg_warn if a.status == "warn" else fg_ok))
                if col == 1:
                    it.setToolTip(a.desc or a.name)
                if brush is not None:
                    it.setBackground(brush)
                self.table.setItem(row, col, it)

        self.attr_note.setText(t("note.table_nvme") if disk.is_nvme else t("note.table_ata"))

    def _update_test_tab(self, disk: Disk) -> None:
        st = disk.selftest
        has_smart = bool(disk.attrs) or disk.is_nvme
        self.btn_short.setEnabled(has_smart and not st.running)
        self.btn_long.setEnabled(has_smart and not st.running)
        self.btn_abort.setEnabled(st.running)

        if st.running:
            kind = _kind_label(st.kind)
            self.test_status.setText(t("test.running", kind=kind))
            self.test_status.setStyleSheet(f"font-weight: 600; font-size: 11pt; color: {theme.ACCENT};")
            self.test_bar.setVisible(True)
            self.test_bar.setRange(0, 0)  # határozatlan: a smartctl nem ad százalékot
            if st.status_text and st.status_text != t("selftest.running"):
                self.test_result.setText(st.status_text)
            else:
                self.test_result.setText(t("test.running_detail"))
        else:
            self.test_status.setText(t("test.idle"))
            self.test_status.setStyleSheet("font-weight: 600; font-size: 11pt;")
            self.test_bar.setVisible(False)
            self.test_bar.setRange(0, 100)
            self.test_bar.setValue(0)
            if st.last_result:
                mark = "✓" if st.passed else ("✕" if st.passed is False else "•")
                color = theme.GREEN if st.passed else (theme.RED if st.passed is False else theme.MUTED)
                self.test_result.setText(
                    f"<span style='color:{color}'>{mark}</span>  "
                    + t("test.last_result", r=st.last_result))
            elif disk.error:
                self.test_result.setText(disk.error)
            else:
                self.test_result.setText(t("test.no_history"))
        if time.time() > self._test_msg_until:
            self.test_msg.setText("")

    # ------------------------------------------------------------------ műveletek
    def _start_test(self, kind: str) -> None:
        disk = self._current_disk()
        if disk is None:
            return
        self._set_test_msg(t("test.starting", kind=_kind_label(kind).lower()), theme.MUTED)
        self._run_action(start_selftest, disk.device, kind)

    def _abort_test(self) -> None:
        disk = self._current_disk()
        if disk is None:
            return
        self._set_test_msg(t("test.aborting"), theme.MUTED)
        self._run_action(abort_selftest, disk.device)

    def _run_action(self, fn, *args) -> None:
        w = FuncWorker(fn, *args)
        w.done.connect(self._on_action_done)
        self._action_workers.append(w)
        w.finished.connect(lambda w=w: self._action_workers.remove(w) if w in self._action_workers else None)
        w.start()

    def _on_action_done(self, result) -> None:
        ok, msg = (False, str(result))
        if isinstance(result, tuple) and len(result) == 2:
            ok, msg = bool(result[0]), str(result[1])
        self._set_test_msg(("✓  " if ok else "✕  ") + msg, theme.GREEN if ok else theme.RED)
        QTimer.singleShot(500, self.refresh)

    def _set_test_msg(self, text: str, color: str) -> None:
        self.test_msg.setText(text)
        self.test_msg.setStyleSheet(f"color: {color}; font-weight: 600;")
        self._test_msg_until = time.time() + 8

    # ---------------------------------------------------------------- riasztások
    def _check_alerts(self, disks: list[Disk]) -> None:
        for d in disks:
            sig = (d.health, tuple(d.health_reasons), round(d.temp_c or 0))
            prev = self._alert_state.get(d.device)
            self._alert_state[d.device] = sig
            if prev is None or sig == prev:
                continue
            problems: list[str] = []
            if d.health is not None and d.health < 70 and (prev[0] is None or d.health < prev[0]):
                problems.append(t("alert.health", health=d.health, label=d.health_label))
            if len(d.health_reasons) > len(prev[1]):
                new = [r for r in d.health_reasons if r not in prev[1]]
                problems.extend(new)
            if d.temp_c is not None and d.temp_c >= 65 and d.temp_c > prev[2] + 2:
                problems.append(t("alert.temp", t=units.fmt_temp(d.temp_c)))
            if problems and self.tray is not None:
                self.tray.notify(t("alert.title", model=d.model or d.name),
                                 " · ".join(problems), warning=True)

    # ------------------------------------------------------------------ ablak
    def toggle_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.tray is not None and self.tray.isVisible():
            event.ignore()
            self.hide()
            self.tray.notify(t("notify.still_running_title"),
                             t("notify.still_running_body"), warning=False)
        else:
            event.accept()
