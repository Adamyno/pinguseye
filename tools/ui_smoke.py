"""UI füstteszt offscreen módban: valódi lemezadatokkal ellenőrzi a felületet.

Használat: QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python tools/ui_smoke.py
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402

from pinguseye.gui.app import create_app  # noqa: E402
from pinguseye.gui.tray import PingusEyeTray  # noqa: E402
from pinguseye.gui.widgets import make_tray_pixmap  # noqa: E402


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
    assert win.temp_badge.text().endswith("°C")
    assert win.btn_short.isEnabled() and win.btn_long.isEnabled()
    assert not win.btn_abort.isEnabled(), "megszakítás csak futó tesztnél aktív"
    assert not win.grab().isNull(), "a főablak nem rajzolódott ki"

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
          f"attrs={win.table.rowCount()} reason='{win.reason.text()[:50]}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
