"""UI füstteszt offscreen módban: valódi lemezadatokkal ellenőrzi a felületet.

Használat: QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python tools/ui_smoke.py
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402

from pinguseye.core import units  # noqa: E402
from pinguseye.gui import theme  # noqa: E402
from pinguseye.gui.app import create_app  # noqa: E402
from pinguseye.gui.tray import PingusEyeTray  # noqa: E402
from pinguseye.gui.widgets import make_tray_pixmap  # noqa: E402


def _wait_refresh(win, timeout_ms: int = 15000) -> bool:
    """Megvárja a következő disksChanged jelet (pl. mértékegység-váltás után)."""
    loop = QEventLoop()
    got = {"ok": False}

    def on_disks(_d):
        got["ok"] = True
        loop.quit()

    win.disksChanged.connect(on_disks)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    win.disksChanged.disconnect(on_disks)
    return got["ok"]


def main() -> int:
    app, win = create_app([sys.argv[0], "--no-tray"])
    win.show()

    loop = QEventLoop()
    win.disksChanged.connect(lambda _d: loop.quit())
    QTimer.singleShot(20000, loop.quit)
    loop.exec()

    assert win.disks, "nem töltődött be egyetlen lemez sem"
    d = win.disks[0]
    assert win.table.rowCount() == len(d.attrs) > 0, "SMART tábla üres"
    if d.is_nvme:
        assert win.table.isColumnHidden(2), "NVMe-nél rejtve kell lennie az Érték oszlopnak"
        assert not win.table.isColumnHidden(1)
    assert win.title.text() == (d.model or d.name)
    assert win.ring._score == d.health
    assert win.temp_badge.text().endswith("°C"), win.temp_badge.text()
    expected_c = "–" if d.temp_c is None else f"{d.temp_c:.0f} °C"
    assert win.stat_temp.value_label.text() == expected_c, win.stat_temp.value_label.text()
    assert win.btn_short.isEnabled() and win.btn_long.isEnabled()
    assert not win.btn_abort.isEnabled(), "megszakítás csak futó tesztnél aktív"
    assert not win.grab().isNull(), "a főablak nem rajzolódott ki"

    # hamburger menü: megjelenés, mértékegység, nyelv almenük
    menu = win._rebuild_menu()
    subs = [a.text() for a in menu.actions() if a.menu() is not None]
    assert len(subs) == 3, f"3 almenü kellene, van: {subs}"
    assert any(a.text() == "Magyar" for a in menu.actions()[2].menu().actions())
    assert win.btn_menu.text() == "☰"

    # --- világos / sötét téma váltás futásidőben
    win.set_theme("light")
    assert theme.mode() == "light" and theme.BG == theme.LIGHT["bg"]
    assert theme.LIGHT["bg"] in app.styleSheet()
    assert not win.grab().isNull()
    win.set_theme("dark")
    assert theme.mode() == "dark" and theme.DARK["bg"] in app.styleSheet()

    # --- °C -> °F váltás: minden hőmérséklet-kiírás Fahrenheitben
    win.set_unit("F")
    assert units.unit() == "F"
    assert win.temp_badge.text().endswith("°F"), win.temp_badge.text()
    assert win.stat_temp.value_label.text().endswith("°F")
    assert win.cards[d.device].temp.text().endswith("°F")
    ok = _wait_refresh(win)  # az indoklás-szöveg is újraértékelődik
    assert ok, "nem érkezett frissítés mértékegység-váltás után"
    if d.temp_c is not None and d.temp_c >= 65:
        assert "°F" in win.reason.text()
    win.set_unit("C")
    assert win.temp_badge.text().endswith("°C")
    _wait_refresh(win)

    pm = make_tray_pixmap(d.temp_c, d.health, 64)
    assert not pm.isNull() and pm.width() == 64

    tray = PingusEyeTray(win)
    tray.set_disks(win.disks)
    assert tray.toolTip().startswith("PingusEye")
    assert len(tray._menu.actions()) >= 4
    tray.hide()

    # tesztek fül: állapotüzenet
    win.tabs.setCurrentIndex(1)
    assert "önteszt" in win.test_status.text().lower()

    print(f"UI smoke OK: {d.name} health={d.health} temp={d.temp_c} "
          f"attrs={win.table.rowCount()} theme={theme.mode()} unit={units.unit()} "
          f"reason='{win.reason.text()[:50]}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
