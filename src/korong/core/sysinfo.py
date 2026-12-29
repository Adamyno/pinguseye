"""Rendszerszintű lemezkiosztás: lsblk (Linux) / smartctl --scan (Windows)."""
from __future__ import annotations

import glob
import json
import os
import platform
import subprocess
from dataclasses import dataclass

IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"


@dataclass
class RawDisk:
    device: str
    name: str
    size_bytes: int = 0
    transport: str = ""
    model: str = ""
    serial: str = ""
    rotation: int | None = None
    rev: str = ""
    smartctl_type: str = ""  # pl. "sat", "nvme", "ata" – ha ismert


def _run(cmd: list[str], timeout: int = 10) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout
    except Exception:
        return ""


def list_disks() -> list[RawDisk]:
    if IS_WINDOWS:
        return _list_windows()
    return _list_linux()


def _list_linux() -> list[RawDisk]:
    out = _run(["lsblk", "-J", "-b", "-d", "-o",
                "NAME,PATH,SIZE,TYPE,TRAN,MODEL,SERIAL,ROTA,REV"])
    disks: list[RawDisk] = []
    try:
        data = json.loads(out or "{}")
    except json.JSONDecodeError:
        data = {}
    for d in data.get("blockdevices", []):
        name = d.get("name") or ""
        if d.get("type") != "disk":
            continue
        if name.startswith(("zram", "ram", "loop", "sr", "fd")):
            continue
        rota = d.get("rota")
        rotation = None
        if rota is not None:
            rotation = 1 if rota in (True, 1, "1") else 0
        tran = (d.get("tran") or "").lower()
        if not tran:
            if name.startswith("nvme"):
                tran = "nvme"
            elif name.startswith("sd"):
                tran = "sata"
        disks.append(RawDisk(
            device=d.get("path") or f"/dev/{name}",
            name=name,
            size_bytes=int(d.get("size") or 0),
            transport=tran or "unknown",
            model=(d.get("model") or "").strip(),
            serial=(d.get("serial") or "").strip(),
            rotation=rotation,
            rev=(d.get("rev") or "").strip(),
        ))
    disks.sort(key=lambda x: x.name)
    return disks


def _list_windows() -> list[RawDisk]:
    """Windows: smartctl --scan adja az eszközöket és a -d típust."""
    disks: list[RawDisk] = []
    out = _run(["smartctl", "--scan"], timeout=15)
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        dev = parts[0]
        stype = ""
        for i, tok in enumerate(parts):
            if tok == "-d" and i + 1 < len(parts):
                stype = parts[i + 1]
        name = dev.split("PhysicalDrive")[-1]
        name = f"PhysicalDrive{name}" if name.isdigit() else os.path.basename(dev)
        transport = "nvme" if "nvme" in stype else ("usb" if "usb" in stype else "sata")
        disks.append(RawDisk(device=dev, name=name, transport=transport,
                             smartctl_type=stype))
    return disks


def sysfs_temperature(device: str) -> float | None:
    """Root nélküli hőmérséklet-olvasás Linuxon (NVMe hwmon / drivetemp)."""
    if not IS_LINUX:
        return None
    name = os.path.basename(device)
    try:
        if name.startswith("nvme"):
            ctrl = name.split("n")[0] if "n" in name else name
            for p in glob.glob(f"/sys/class/nvme/{ctrl}/hwmon*/temp1_input"):
                with open(p) as f:
                    return int(f.read().strip()) / 1000.0
        # SATA: drivetemp hwmon – a hwmon/device a blokk-eszköz device-ára mutat
        blk_dev = os.path.realpath(f"/sys/block/{name}/device")
        for hw in glob.glob("/sys/class/hwmon/hwmon*"):
            try:
                with open(os.path.join(hw, "name")) as f:
                    if f.read().strip() != "drivetemp":
                        continue
                if os.path.realpath(os.path.join(hw, "device")) == blk_dev:
                    with open(os.path.join(hw, "temp1_input")) as f:
                        return int(f.read().strip()) / 1000.0
            except OSError:
                continue
    except OSError:
        return None
    return None
