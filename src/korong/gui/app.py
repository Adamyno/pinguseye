"""Alkalmazás belépési pont (Qt alkalmazás, tálcaikon, főablak)."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from . import theme
from .main_window import MainWindow
from .tray import KorongTray


def create_app(argv: list[str] | None = None) -> tuple[QApplication, MainWindow]:
    argv = list(argv if argv is not None else sys.argv)
    app = QApplication(argv)
    app.setApplicationName("Korong")
    app.setOrganizationName("Korong")
    app.setDesktopFileName("korong")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet(theme.STYLESHEET)
    from .widgets import make_tray_icon
    app.setWindowIcon(make_tray_icon(None, None))

    win = MainWindow()
    if QSystemTrayIcon.isSystemTrayAvailable() and "--no-tray" not in argv:
        tray = KorongTray(win)
        win.tray = tray
        tray.show()
        win.disksChanged.connect(tray.set_disks)
    return app, win


def main(argv: list[str] | None = None) -> int:
    argv = list(argv if argv is not None else sys.argv)
    app, win = create_app(argv)
    if "--minimized" not in argv:
        win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
