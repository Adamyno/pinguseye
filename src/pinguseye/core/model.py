"""Adatmodellek a PingusEye alkalmazáshoz."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..i18n import decimal_sep, t


@dataclass
class SmartAttr:
    """Egy SMART attribútum (ATA) vagy szintetikus NVMe sor."""

    id: int
    name: str
    value: int | None = None
    worst: int | None = None
    thresh: int | None = None
    raw: int | None = None
    raw_str: str = ""
    status: str = "ok"  # ok | warn | fail
    desc: str = ""


@dataclass
class SelftestState:
    running: bool = False
    kind: str = ""  # short | long | extended | conveyance
    status_text: str = ""
    passed: bool | None = None
    percent: float | None = None
    eta_minutes: int | None = None
    last_result: str = ""


@dataclass
class Disk:
    device: str  # /dev/nvme0n1  vagy  \\.\PhysicalDrive0
    name: str  # nvme0n1
    model: str = ""
    serial: str = ""
    firmware: str = ""
    transport: str = ""  # nvme | sata | usb | sas | unknown
    protocol: str = ""
    size_bytes: int = 0
    rotation: int | None = None  # 0 = SSD, 1 = HDD, None = ismeretlen
    smart_ok: bool | None = None
    temp_c: float | None = None
    temp_max_c: float | None = None
    health: int | None = None
    health_label: str = ""
    health_reasons: list[str] = field(default_factory=list)  # figyelmeztetések
    health_notes: list[str] = field(default_factory=list)  # semleges infók
    power_on_hours: int | None = None
    power_cycles: int | None = None
    data_read_bytes: int | None = None
    data_written_bytes: int | None = None
    attrs: list[SmartAttr] = field(default_factory=list)
    nvme: dict = field(default_factory=dict)
    selftest: SelftestState = field(default_factory=SelftestState)
    error: str = ""
    source: str = "smartctl"
    host: str = ""  # kitöltve, ha távoli (szerver-kliens) lemezről jön

    @property
    def is_nvme(self) -> bool:
        return self.transport == "nvme" or self.protocol.upper() == "NVME"

    @property
    def is_ssd(self) -> bool:
        return self.rotation == 0 or self.is_nvme

    @property
    def kind_label(self) -> str:
        if self.is_nvme:
            return t("kind.nvme")
        if self.rotation == 1:
            return t("kind.hdd")
        if self.rotation == 0:
            return t("kind.ssd")
        return t("kind.disk")


def human_bytes(n: float | int | None) -> str:
    """Emberi formátum: 1.2 TB, 476.9 GB ... (nyelv szerinti tizedesjel)"""
    if n is None:
        return "–"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if abs(n) < 1000 or unit == "PB":
            if unit == "B":
                return f"{int(n)} B"
            return f"{n:.1f} {unit}".replace(".", decimal_sep())
        n /= 1000.0
    return f"{n:.1f} PB"


def human_hours(h: int | None) -> str:
    if h is None:
        return "–"
    d, rest = divmod(int(h), 24)
    if d == 0:
        return t("time.hours", h=rest)
    return t("time.days_hours", d=d, h=rest)
