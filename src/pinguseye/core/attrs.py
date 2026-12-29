"""SMART attribútumok értelmezése (leírások a nyelvi katalógusból, állapot-besorolás)."""
from __future__ import annotations

from ..i18n import t
from .model import SmartAttr

# Azok az ATA SMART attribútum-ID-k, amelyekhez van leírás a locales/*.json-ban.
SATA_ATTR_IDS = {
    1, 3, 4, 5, 7, 9, 10, 12, 160, 177, 179, 181, 182, 183, 184, 187, 188,
    190, 191, 192, 193, 194, 195, 196, 197, 198, 199, 200, 231, 233, 241,
    242, 246, 250, 254,
}

# Ezeknél a nyers érték > 0 közvetlenül hibát jelent.
FLAG_ATTRS = {5: "fail", 197: "fail", 198: "fail", 187: "warn", 184: "warn",
              196: "warn", 10: "warn", 188: "warn", 199: "warn", 200: "warn",
              183: "warn", 191: "warn", 160: "warn"}

CRITICAL_WARNING_BITS = (1, 2, 4, 8, 16, 32)

# Az NVMe SMART napló mezői, a megjelenítés sorrendjében.
NVME_ORDER = [
    "critical_warning", "temperature", "available_spare",
    "available_spare_threshold", "percentage_used",
    "media_errors", "num_err_log_entries", "unsafe_shutdowns",
    "power_cycles", "power_on_hours", "controller_busy_time",
    "warning_temp_time", "critical_comp_time",
    "data_units_read", "data_units_written",
    "host_reads", "host_writes",
]


def describe_attr(attr_id: int, name: str) -> str:
    """Magyarázat a nyelvi katalógusból; ha nincs, az angol attribútum-név."""
    if attr_id in SATA_ATTR_IDS:
        return t(f"attr.{attr_id}")
    return name.replace("_", " ")


def classify_attr(attr_id: int, value: int | None, thresh: int | None,
                  raw: int | None) -> str:
    """ok / warn / fail besorolás egy ATA attribútumhoz."""
    level = FLAG_ATTRS.get(attr_id)
    if level and raw:
        # 188 (parancs-időtúllépés) és 199 (CRC): nem feltétlenül médiahiba,
        # de figyelmeztetésre érdemes.
        return level
    if value is not None and thresh and thresh > 0 and value <= thresh:
        return "fail"
    return "ok"


def nvme_rows(log: dict) -> list[SmartAttr]:
    """NVMe SMART naplóból egységes táblázatsorok."""
    rows: list[SmartAttr] = []
    for key in NVME_ORDER:
        if key not in log:
            continue
        raw = log[key]
        label = t(f"nvme.label.{key}")
        status = "ok"
        raw_str = str(raw)
        if key == "critical_warning" and raw:
            status = "fail"
            flags = [t(f"nvme.cw.{bit}") for bit in CRITICAL_WARNING_BITS if raw & bit]
            raw_str = f"0x{raw:02x}" + (" – " + "; ".join(flags) if flags else "")
        elif key == "media_errors" and raw:
            status = "fail"
        elif key == "percentage_used" and isinstance(raw, int) and raw >= 80:
            status = "fail" if raw >= 100 else "warn"
        elif key == "available_spare" and isinstance(raw, int):
            thresh = log.get("available_spare_threshold", 0) or 0
            if raw <= max(thresh, 1):
                status = "fail"
            elif raw < 10:
                status = "warn"
        elif key == "temperature" and isinstance(raw, (int, float)) and raw >= 70:
            status = "warn" if raw < 80 else "fail"
        rows.append(SmartAttr(
            id=len(rows) + 1, name=label, raw=raw if isinstance(raw, int) else None,
            raw_str=raw_str, status=status, desc=t("attr.nvme_log"),
        ))
    return rows
