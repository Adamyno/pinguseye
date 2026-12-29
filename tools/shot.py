"""Képernyőkép készítése a felületről offscreen módban (fejlesztői eszköz).

Használat: QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python tools/shot.py out.png
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402

from pinguseye.gui.app import create_app  # noqa: E402


def _spin(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main() -> int:
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/pinguseye.png"
    app, win = create_app([sys.argv[0], "--no-tray"])
    win.show()

    loop = QEventLoop()
    got = {"ok": False}

    def on_disks(_disks):
        got["ok"] = True
        loop.quit()

    win.disksChanged.connect(on_disks)
    QTimer.singleShot(20000, loop.quit)
    loop.exec()
    _spin(700)

    base = os.path.splitext(out)[0]
    pix = win.grab()
    pix.save(out)
    print(f"saved {out} {pix.width()}x{pix.height()} refresh_ok={got['ok']}")

    for i, name in enumerate(("smart", "tests", "surface")):
        win.tabs.setCurrentIndex(i)
        _spin(350)
        p = win.grab()
        path = f"{base}_{name}.png"
        p.save(path)
        print(f"saved {path}")

    # tálcaikon nagyítva (sötét téma, °C)
    from pinguseye.gui.widgets import make_tray_pixmap
    d = win.disks[0] if win.disks else None
    pm = make_tray_pixmap(d.temp_c if d else None, d.health if d else None, 128)
    icon_path = f"{base}_tray.png"
    pm.save(icon_path)
    print(f"saved {icon_path}")

    # világos téma
    win.tabs.setCurrentIndex(0)
    win.set_theme("light")
    _spin(500)
    p = win.grab()
    p.save(f"{base}_light.png")
    print(f"saved {base}_light.png")

    # világos téma + Fahrenheit
    win.set_unit("F")
    _spin(1500)
    win.tabs.setCurrentIndex(0)
    _spin(200)
    p = win.grab()
    p.save(f"{base}_light_f.png")
    print(f"saved {base}_light_f.png")
    pm = make_tray_pixmap(d.temp_c if d else None, d.health if d else None, 128)
    pm.save(f"{base}_tray_f.png")
    print(f"saved {base}_tray_f.png")

    # visszaállítás (a mentett beállítás ne szivárogjon a következő futásba)
    win.set_unit("C")
    win.set_theme("dark")
    _spin(800)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
