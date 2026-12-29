"""Egészség-pontszám számítása a SMART adatokból.

A pontszám saját, dokumentált heurisztika (nem gyártói képlet), 0-100 közé esik.
Elv: 100 = új, hibátlan lemez. A függőben lévő szektorok a legveszélyesebbek
(ezeket lehet írással "megjavítani" / áthelyeztetni); az áthelyezett szektorok
tartós nyomként maradnak, ezért azok után sem áll vissza 100%-ra a pontszám.
"""
from __future__ import annotations

from .model import Disk

LABELS = [
    (95, "Kiváló"),
    (85, "Jó"),
    (70, "Figyelem"),
    (50, "Gyenge"),
    (0, "Kritikus"),
]


def label_for(score: int) -> str:
    for limit, text in LABELS:
        if score >= limit:
            return text
    return "Kritikus"


def _num(attrs_by_id: dict, attr_id: int) -> int:
    a = attrs_by_id.get(attr_id)
    if a is None or a.raw is None:
        return 0
    return int(a.raw)


def _score_nvme(disk: Disk) -> tuple[int, list[str], list[str]]:
    log = disk.nvme or {}
    score = 100
    reasons: list[str] = []
    notes: list[str] = []

    used = int(log.get("percentage_used", 0) or 0)
    if used:
        score -= min(60, used)
        if used >= 80:
            reasons.append(f"Élettartam {used}%-a elhasználva")

    media_errors = int(log.get("media_errors", 0) or 0)
    if media_errors:
        score -= min(45, 8 + 4 * media_errors)
        reasons.append(f"{media_errors} médiahiba (olvashatatlan szektor)")

    spare = log.get("available_spare")
    spare_thresh = int(log.get("available_spare_threshold", 0) or 0)
    if isinstance(spare, int):
        if spare <= max(spare_thresh, 1):
            score = min(score, 30)
            reasons.append(f"Tartalék blokk a küszöb alatt ({spare}%)")
        elif spare < 10:
            score -= 15
            reasons.append(f"Kevés tartalék blokk ({spare}%)")

    cw = int(log.get("critical_warning", 0) or 0)
    if cw:
        score = min(score, 45)
        reasons.append(f"Kritikus figyelmeztetés (0x{cw:02x})")

    if disk.temp_c is not None:
        if disk.temp_c >= 75:
            score -= 25
            reasons.append(f"Túlmelegedés ({disk.temp_c:.0f} °C)")
        elif disk.temp_c >= 65:
            score -= 12
            reasons.append(f"Magas hőmérséklet ({disk.temp_c:.0f} °C)")

    if disk.smart_ok is False:
        score = min(score, 20)
        reasons.append("A lemez SMART önellenőrzése sikertelen")

    if disk.selftest.passed is False:
        score = min(score, 50)
        reasons.append("Az utolsó önteszt hibával zárult")

    if log.get("unsafe_shutdowns") and not reasons:
        notes.append(f"{log['unsafe_shutdowns']} nem biztonságos leállítás")
    if not reasons:
        notes.append("Nincs médiahiba")
    return max(0, min(100, int(round(score)))), reasons, notes


def _score_ata(disk: Disk) -> tuple[int, list[str], list[str]]:
    by_id = {a.id: a for a in disk.attrs}
    score = 100
    reasons: list[str] = []
    notes: list[str] = []

    pending = _num(by_id, 197)
    realloc = _num(by_id, 5)
    unc = _num(by_id, 198)
    reported = _num(by_id, 187)
    e2e = _num(by_id, 184)
    cmd_timeout = _num(by_id, 188)
    crc = _num(by_id, 199)
    spin = _num(by_id, 10)

    if pending:
        score -= min(45, 8 + 6 * pending)
        score = min(score, 75)
        reasons.append(f"{pending} függőben lévő szektor")
    if realloc:
        score -= min(35, 3 * realloc)
        score = min(score, 90)
        reasons.append(f"{realloc} áthelyezett szektor")
    if unc:
        score -= min(35, 6 * unc)
        score = min(score, 80)
        reasons.append(f"{unc} javíthatatlan szektor")
    if reported:
        score -= min(15, 2 * reported)
        reasons.append(f"{reported} jelentett olvasási hiba")
    if e2e:
        score -= 10
        reasons.append(f"{e2e} végpontok közötti hiba")
    if spin:
        score -= 10
        reasons.append(f"{spin} orsó-újrapróbálkozás")
    if cmd_timeout:
        score -= min(10, cmd_timeout)
        reasons.append(f"{cmd_timeout} parancs-időtúllépés")
    if crc:
        score -= min(10, 1 + crc)
        reasons.append(f"{crc} UDMA CRC hiba (kábel?)")

    # SSD kopás: 233 (Media_Wearout_Indicator) vagy 177/202 (élettartam)
    wear = None
    a233 = by_id.get(233)
    a177 = by_id.get(177)
    a202 = by_id.get(202)
    if a233 is not None and a233.value is not None:
        wear = max(0, 100 - a233.value)
    elif a177 is not None:
        if a177.raw is not None and "Percent_Lifetime_Used" in a177.name:
            wear = int(a177.raw)
        elif a177.value is not None:
            wear = max(0, 100 - a177.value)
    elif a202 is not None:
        if a202.raw is not None and "Used" in a202.name:
            wear = int(a202.raw)
        elif a202.value is not None:
            wear = max(0, 100 - a202.value)
    if wear is not None and wear > 0:
        score -= min(60, wear)
        if wear >= 80:
            reasons.append(f"SSD élettartam {wear}%-ban elhasználva")
        else:
            notes.append(f"SSD kopás: {wear}%")

    if disk.temp_c is not None:
        if disk.temp_c >= 65:
            score -= 15
            reasons.append(f"Túlmelegedés ({disk.temp_c:.0f} °C)")
        elif disk.temp_c >= 55:
            score -= 5
            reasons.append(f"Magas hőmérséklet ({disk.temp_c:.0f} °C)")

    if disk.smart_ok is False:
        score = min(score, 20)
        reasons.append("A lemez SMART önellenőrzése sikertelen")

    if disk.selftest.passed is False:
        score = min(score, 50)
        reasons.append("Az utolsó önteszt hibával zárult")

    if not reasons:
        notes.append("Nincs hibás szektor")
    return max(0, min(100, int(round(score)))), reasons, notes


def evaluate(disk: Disk) -> Disk:
    """Kitölti a disk.health, health_label, health_reasons mezőket."""
    if disk.is_nvme:
        score, reasons, notes = _score_nvme(disk)
    else:
        score, reasons, notes = _score_ata(disk)
    disk.health = score
    disk.health_label = label_for(score)
    disk.health_reasons = reasons
    disk.health_notes = notes
    return disk
