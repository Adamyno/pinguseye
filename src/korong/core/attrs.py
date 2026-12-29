"""SMART attribútumok értelmezése (magyar leírások, állapot-besorolás)."""
from __future__ import annotations

from .model import SmartAttr

# ATA SMART attribútumok rövid magyar magyarázata (ID -> leírás).
SATA_DESC: dict[int, str] = {
    1: "Nyers olvasási hibaarány – a vezérlő olvasási újrapróbálkozásai",
    3: "Orsó felpörgési ideje",
    4: "Ki-/bekapcsolások száma",
    5: "Áthelyezett szektorok – tartósan kiselejtezett, rossz szektorok",
    7: "Pozicionálási hibaarány",
    9: "Bekapcsolt órák száma",
    10: "Orsó újrapróbálkozások (spin retry) – mechanikai probléma jele",
    12: "Bekapcsolási ciklusok száma",
    160: "Javíthatatlan hibák száma (uncorrectable)",
    177: "Kopásértékelés / százalékos élettartam-felhasználás (SSD)",
    179: "Felhasznált tartalék blokkok",
    181: "Programozási hibák száma",
    182: "Törlési hibák száma",
    183: "Futásidejű hibás blokkok (bad block)",
    184: "Végpontok közötti (adatút) hibák",
    187: "Jelentett, javíthatatlan hibák",
    188: "Parancs-időtúllépések",
    190: "Levegőhőmérséklet (belső)",
    191: "Gyorsulásérzékelő (G-sense) hibák – ütődés, esés",
    192: "Power-off retract count",
    193: "Load/unload ciklusok (parkolás)",
    194: "Hőmérséklet",
    195: "Hardveres ECC helyreállítások",
    196: "Áthelyezési események száma",
    197: "Függőben lévő szektorok – olvashatatlan, még nem áthelyezett",
    198: "Offline javíthatatlan szektorok",
    199: "UDMA CRC hibák – kábel / adatút problémák",
    200: "Többzónás írási hibák",
    231: "SSD élettartam (hátralévő %)",
    233: "Media wearout indicator (kimerülésjelző)",
    241: "Összes írt LBA (szektor)",
    242: "Összes olvasott LBA (szektor)",
    246: "Összes gazdagép által írt szektor",
    250: "Olvasási újrapróbálkozások",
    254: "Szabadesés érzékelő",
}

# Ezeknél a nyers érték > 0 közvetlenül hibát jelent.
FLAG_ATTRS = {5: "fail", 197: "fail", 198: "fail", 187: "warn", 184: "warn",
              196: "warn", 10: "warn", 188: "warn", 199: "warn", 200: "warn",
              183: "warn", 191: "warn", 160: "warn"}

# NVMe SMART mezők magyar címkéi a részletes táblázathoz.
NVME_LABELS = {
    "critical_warning": "Kritikus figyelmeztetés (bitmező)",
    "temperature": "Hőmérséklet (°C)",
    "available_spare": "Elérhető tartalék blokk (%)",
    "available_spare_threshold": "Tartalék küszöb (%)",
    "percentage_used": "Élettartam-felhasználás (%)",
    "data_units_read": "Olvasott adat (512B-os egységek)",
    "data_units_written": "Írt adat (512B-os egységek)",
    "host_reads": "Gazdagép olvasási parancsok",
    "host_writes": "Gazdagép írási parancsok",
    "controller_busy_time": "Vezérlő foglalt ideje (perc)",
    "power_cycles": "Bekapcsolási ciklusok",
    "power_on_hours": "Bekapcsolt órák",
    "unsafe_shutdowns": "Nem biztonságos leállások",
    "media_errors": "Média (olvashatatlan) hibák",
    "num_err_log_entries": "Hibalista bejegyzések",
    "warning_temp_time": "Figyelmeztetési hőmérséklet felett (perc)",
    "critical_comp_time": "Kritikus hőmérséklet felett (perc)",
}

CRITICAL_WARNING_BITS = {
    0x01: "tartalék blokk a küszöb alatt",
    0x02: "hőmérséklet a figyelmeztetési határ felett",
    0x04: "megbízhatóság romlott (NVM alrendszer)",
    0x08: "a lemez írásvédett (read-only) módban",
    0x10: "volatile memória mentése sikertelen",
    0x20: "persistent memória csak olvasható",
}


def describe_attr(attr_id: int, name: str) -> str:
    if attr_id in SATA_DESC:
        return SATA_DESC[attr_id]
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
    order = [
        "critical_warning", "temperature", "available_spare",
        "available_spare_threshold", "percentage_used",
        "media_errors", "num_err_log_entries", "unsafe_shutdowns",
        "power_cycles", "power_on_hours", "controller_busy_time",
        "warning_temp_time", "critical_comp_time",
        "data_units_read", "data_units_written",
        "host_reads", "host_writes",
    ]
    for key in order:
        if key not in log:
            continue
        raw = log[key]
        label = NVME_LABELS.get(key, key)
        status = "ok"
        raw_str = str(raw)
        if key == "critical_warning" and raw:
            status = "fail"
            flags = [txt for bit, txt in CRITICAL_WARNING_BITS.items() if raw & bit]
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
            raw_str=raw_str, status=status, desc="NVMe SMART napló",
        ))
    return rows
