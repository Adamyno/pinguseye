"""Rendszertálca-ikon: hőmérséklet + egészség, menü, értesítések."""
from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from ..i18n import t
from . import theme
from .widgets import make_tray_icon

MENU_QSS = f"""
QMenu {{
    background: {theme.CARD};
    border: 1px solid {theme.BORDER};
    padding: 5px;
}}
QMenu::item {{
    padding: 6px 20px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{ background: #253242; }}
QMenu::item:disabled {{ color: {theme.MUTED}; }}
QMenu::separator {{ height: 1px; background: {theme.BORDER}; margin: 5px 8px; }}
"""


class PingusEyeTray(QSystemTrayIcon):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self._disks = []
        self._menu = QMenu()
        self._menu.setStyleSheet(MENU_QSS)
        self.setContextMenu(self._menu)
        self.setIcon(make_tray_icon(None, None))
        self.setToolTip(t("tray.no_disks"))
        self.activated.connect(self._on_activated)
        self._rebuild_menu()

    # --- értesítés
    def notify(self, title: str, text: str, warning: bool = False) -> None:
        icon = (QSystemTrayIcon.MessageIcon.Warning if warning
                else QSystemTrayIcon.MessageIcon.Information)
        self.showMessage(title, text, icon, 9000)

    # --- adatfrissítés
    def set_disks(self, disks: list) -> None:
        self._disks = disks
        if not disks:
            self.setIcon(make_tray_icon(None, None))
            self.setToolTip(t("tray.no_disks"))
            self._rebuild_menu()
            return

        temps = [d.temp_c for d in disks if d.temp_c is not None]
        hottest = max(temps) if temps else None
        scores = [d.health for d in disks if d.health is not None]
        worst = min(scores) if scores else None

        self.setIcon(make_tray_icon(hottest, worst))
        lines = [t("tray.tooltip_title")]
        for d in disks:
            temp = "–" if d.temp_c is None else f"{d.temp_c:.0f} °C"
            health = "–" if d.health is None else f"{d.health}% ({d.health_label})"
            lines.append(f"{d.name}: {temp}, {health}")
        self.setToolTip("\n".join(lines))
        self._rebuild_menu()

    def retranslate(self) -> None:
        """Nyelvváltás: menü és tooltip újrafordítása."""
        self.set_disks(self._disks)

    def _rebuild_menu(self) -> None:
        self._menu.clear()
        open_act = QAction(t("tray.open"), self._menu)
        open_act.triggered.connect(self.window.toggle_visibility)
        self._menu.addAction(open_act)

        if self._disks:
            self._menu.addSeparator()
            for d in self._disks:
                temp = "–" if d.temp_c is None else f"{d.temp_c:.0f} °C"
                health = "–" if d.health is None else f"{d.health}%"
                act = QAction(f"{d.name}   ·   {temp}   ·   {health}", self._menu)
                act.setEnabled(False)
                self._menu.addAction(act)

        self._menu.addSeparator()
        ref_act = QAction(t("tray.refresh"), self._menu)
        ref_act.triggered.connect(self.window.refresh)
        self._menu.addAction(ref_act)

        self._menu.addSeparator()
        quit_act = QAction(t("tray.quit"), self._menu)
        quit_act.triggered.connect(self._quit)
        self._menu.addAction(quit_act)

    def _quit(self) -> None:
        self.hide()
        self.window.tray = None
        self.window.close()
        QApplication.quit()

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.window.toggle_visibility()
