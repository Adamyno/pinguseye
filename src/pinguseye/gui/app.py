"""Alkalmazás belépési pont (Qt alkalmazás, tálcaikon, főablak, nyelv)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .. import i18n
from ..core import units
from . import theme
from .main_window import MainWindow
from .tray import PingusEyeTray


def _extract_lang(argv: list[str]) -> tuple[list[str], str | None]:
    """--lang xx / --lang=xx kiemelése az argv-ből."""
    out: list[str] = []
    lang: str | None = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--lang" and i + 1 < len(argv):
            lang = argv[i + 1]
            i += 2
            continue
        if a.startswith("--lang="):
            lang = a.split("=", 1)[1]
            i += 1
            continue
        out.append(a)
        i += 1
    return out, lang


def initial_language(argv_lang: str | None) -> str:
    """Elsőbbség: --lang > PINGUSEYE_LANG > mentett beállítás > rendszernyelv."""
    if argv_lang:
        return i18n.set_language(argv_lang)
    env = os.environ.get("PINGUSEYE_LANG")
    if env:
        return i18n.set_language(env)
    saved = QSettings().value("language")
    if saved:
        return i18n.set_language(str(saved))
    return i18n.set_language(i18n.system_language())


def _app_icon() -> QIcon:
    png = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
    if png.exists():
        return QIcon(str(png))
    from .widgets import make_tray_icon
    return make_tray_icon(None, None)


def create_app(argv: list[str] | None = None) -> tuple[QApplication, MainWindow]:
    raw_argv = list(argv if argv is not None else sys.argv)
    argv, lang_arg = _extract_lang(raw_argv)
    app = QApplication(argv)
    app.setApplicationName("PingusEye")
    app.setOrganizationName("PingusEye")
    app.setDesktopFileName("io.github.Adamyno.PingusEye")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    # mentett megjelenés és mértékegység – még a főablak felépítése előtt
    theme.set_mode(str(QSettings().value("theme", "dark")))
    units.set_unit(str(QSettings().value("unit", "C")))
    app.setStyleSheet(theme.stylesheet())
    initial_language(lang_arg)
    app.setWindowIcon(_app_icon())

    win = MainWindow()
    if QSystemTrayIcon.isSystemTrayAvailable() and "--no-tray" not in argv:
        tray = PingusEyeTray(win)
        win.tray = tray
        tray.show()
        win.disksChanged.connect(tray.set_disks)
    return app, win


def _run_selftest(app: QApplication, win: MainWindow) -> int:
    """--selftest: valódi lemezadatokkal felépül-e a felület? (CI / csomag-ellenőrzés)"""
    state = {"ok": False, "msg": "időtúllépés: nem érkezett lemezadat"}

    def on_disks(disks: list) -> None:
        d = disks[0] if disks else None
        state["ok"] = bool(disks) and win.table.rowCount() > 0
        state["msg"] = (f"lang={i18n.language()} disks={len(disks)} "
                        f"attrs={win.table.rowCount()} "
                        f"title={win.title.text()!r} "
                        f"health={d.health if d else None} "
                        f"temp={d.temp_c if d else None}")
        app.quit()

    win.disksChanged.connect(on_disks)
    QTimer.singleShot(20_000, app.quit)
    win.show()
    app.exec()
    print(state["msg"])
    return 0 if state["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    argv = list(argv if argv is not None else sys.argv)
    app, win = create_app(argv)
    if "--selftest" in argv:
        return _run_selftest(app, win)
    if "--minimized" not in argv:
        win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
