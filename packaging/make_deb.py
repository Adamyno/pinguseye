#!/usr/bin/env python3
"""Önálló .deb készítése a PyInstaller bundle-ből – dpkg nélkül is működik.

A .deb három tagból álló `ar` archívum: debian-binary, control.tar.gz, data.tar.gz.
Előfeltétel:  .venv/bin/pyinstaller --noconfirm --clean packaging/pyinstaller/pinguseye.spec
Használat:    .venv/bin/python packaging/make_deb.py
"""
from __future__ import annotations

import gzip
import io
import os
import stat
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "0.2.0"
for line in (ROOT / "pyproject.toml").read_text().splitlines():
    if line.startswith("version = "):
        VERSION = line.split('"')[1]
        break
ARCH = os.environ.get("DEB_ARCH", "amd64")
BUNDLE = ROOT / "dist" / "pinguseye"
OUT = ROOT / "dist" / f"pinguseye_{VERSION}_{ARCH}.deb"


def _ar_member(name: str, data: bytes, mtime: int) -> bytes:
    hdr = (f"{name:<16}{mtime:<12}{'0':<6}{'0':<6}{'100644':<8}{len(data):<10}`\n").encode()
    out = hdr + data
    if len(data) % 2:
        out += b"\n"
    return out


def _tar_gz(entries: list[tuple[str, bytes, int, str]]) -> bytes:
    """entries: (arcname, content, mode, kind) – kind: file|dir|symlink."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for arcname, content, mode, kind in entries:
            ti = tarfile.TarInfo(arcname)
            ti.mtime = int(time.time())
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = "root"
            ti.mode = mode
            if kind == "dir":
                ti.type = tarfile.DIRTYPE
                tf.addfile(ti)
            elif kind == "symlink":
                ti.type = tarfile.SYMTYPE
                ti.linkname = content.decode()
                tf.addfile(ti)
            else:
                ti.size = len(content)
                tf.addfile(ti, io.BytesIO(content))
    return gzip.compress(buf.getvalue(), mtime=0)


def build() -> Path:
    if not (BUNDLE / "pinguseye").exists():
        sys.exit(f"Hiányzik a PyInstaller bundle: {BUNDLE}\n"
                 "Futtasd előbb: .venv/bin/pyinstaller --noconfirm --clean packaging/pyinstaller/pinguseye.spec")

    # --- data.tar.gz
    data: list[tuple[str, bytes, int, str]] = []
    dirs: set[str] = set()

    def add_dir(path: str) -> None:
        parts = path.strip("/").split("/")
        for i in range(1, len(parts) + 1):
            d = "./" + "/".join(parts[:i]) + "/"
            if d not in dirs:
                dirs.add(d)
                data.append((d, b"", 0o755, "dir"))

    for base, dnames, fnames in os.walk(BUNDLE):
        rel = os.path.relpath(base, BUNDLE)
        prefix = "opt/pinguseye" if rel == "." else f"opt/pinguseye/{rel}"
        add_dir(prefix)
        for f in fnames:
            src = Path(base) / f
            arc = f"./{prefix}/{f}"
            data.append((arc, src.read_bytes(), 0o755, "file"))
        for d in dnames:
            add_dir(f"{prefix}/{d}")

    add_dir("usr/bin")
    # /usr/bin/pinguseye -> /opt/pinguseye/pinguseye
    data.append(("./usr/bin/pinguseye", b"/opt/pinguseye/pinguseye", 0o777, "symlink"))

    add_dir("usr/share/applications")
    data.append(("./usr/share/applications/io.github.Adamyno.PingusEye.desktop",
                 (ROOT / "packaging/linux/io.github.Adamyno.PingusEye.desktop").read_bytes(), 0o644, "file"))
    add_dir("usr/share/icons/hicolor/scalable/apps")
    data.append(("./usr/share/icons/hicolor/scalable/apps/io.github.Adamyno.PingusEye.svg",
                 (ROOT / "packaging/linux/io.github.Adamyno.PingusEye.svg").read_bytes(), 0o644, "file"))
    add_dir("usr/share/metainfo")
    data.append(("./usr/share/metainfo/io.github.Adamyno.PingusEye.metainfo.xml",
                 (ROOT / "packaging/linux/io.github.Adamyno.PingusEye.metainfo.xml").read_bytes(), 0o644, "file"))

    data_tar = _tar_gz(data)

    # --- control
    installed_kb = sum(len(e[1]) for e in data if e[3] == "file") // 1024
    control = (
        f"Package: pinguseye\n"
        f"Version: {VERSION}\n"
        f"Section: utils\n"
        f"Priority: optional\n"
        f"Architecture: {ARCH}\n"
        f"Installed-Size: {installed_kb}\n"
        f"Depends: smartmontools, pkexec | policykit-1, libgl1, libegl1, libxkbcommon-x11-0, "
        f"libxcb-cursor0, libxcb-xinerama0, libfontconfig1, libdbus-1-3\n"
        f"Maintainer: Adam <adam@example.invalid>\n"
        f"Description: Lemezegeszseg-figyelo (SMART monitor) talcaikonnal\n"
        f" PingusEye: SMART attributumok, homerseklet, 0-100-as egeszseg-pontszam,\n"
        f" SMART ontetsztek es talcaikon. Onallo csomag (PySide6 beepitve).\n"
    ).encode()
    md5 = "".join(
        f"{_md5(e[1])}  {e[0].lstrip('./')}\n"
        for e in data if e[3] == "file"
    ).encode()
    control_tar = _tar_gz([
        ("./", b"", 0o755, "dir"),
        ("./control", control, 0o644, "file"),
        ("./md5sums", md5, 0o644, "file"),
    ])

    # --- ar archívum
    now = int(time.time())
    out = b"!<arch>\n"
    out += _ar_member("debian-binary", b"2.0\n", now)
    out += _ar_member("control.tar.gz", control_tar, now)
    out += _ar_member("data.tar.gz", data_tar, now)
    OUT.write_bytes(out)
    os.chmod(OUT, 0o644)
    return OUT


def _md5(data: bytes) -> str:
    import hashlib
    return hashlib.md5(data).hexdigest()


if __name__ == "__main__":
    p = build()
    print(f"Kész: {p} ({p.stat().st_size / 1e6:.1f} MB)")
