"""Egészség-pontszám számítása a SMART adatokból.

A pontszám saját, dokumentált heurisztika (nem gyártói képlet), 0-100 közé esik.
Elv: 100 = új, hibátlan lemez. A függőben lévő szektorok a legveszélyesebbek
(ezeket lehet írással "megjavítani" / áthelyeztetni); az áthelyezett szektorok
tartós nyomként maradnak, ezért azok után sem áll vissza 100%-ra a pontszám.
"""
from __future__ import annotations

from ..i18n import t
from . import units
from .model import Disk

LABELS = [
    (95, "health.excellent"),
    (85, "health.good"),
    (70, "health.warning"),
    (50, "health.poor"),
    (0, "health.critical"),
]


def label_for(score: int) -> str:
    for limit, key in LABELS:
        if score >= limit:
            return t(key)
    return t("health.critical")


def _num(attrs_by_id: dict, attr_id: int) -> int:
    a = attrs_by_id.get(attr_id)
    if a is None or a.raw is None:
        return 0
    return int(a.raw)


def _score_nvme(disk: Disk, unit: str) -> tuple[int, list[str], list[str]]:
    log = disk.nvme or {}
    score = 100
    reasons: list[str] = []
    notes: list[str] = []

    used = int(log.get("percentage_used", 0) or 0)
    if used:
        score -= min(60, used)
        if used >= 80:
            reasons.append(t("health.nvme_wear", used=used))

    media_errors = int(log.get("media_errors", 0) or 0)
    if media_errors:
        score -= min(45, 8 + 4 * media_errors)
        reasons.append(t("health.nvme_media_errors", n=media_errors))

    spare = log.get("available_spare")
    spare_thresh = int(log.get("available_spare_threshold", 0) or 0)
    if isinstance(spare, int):
        if spare <= max(spare_thresh, 1):
            score = min(score, 30)
            reasons.append(t("health.nvme_spare_low", spare=spare))
        elif spare < 10:
            score -= 15
            reasons.append(t("health.nvme_spare_low2", spare=spare))

    cw = int(log.get("critical_warning", 0) or 0)
    if cw:
        score = min(score, 45)
        reasons.append(t("health.nvme_critical_warning", cw=cw))

    if disk.temp_c is not None:
        if disk.temp_c >= 75:
            score -= 25
            reasons.append(t("health.overheat", t=units.fmt_temp(disk.temp_c, unit)))
        elif disk.temp_c >= 65:
            score -= 12
            reasons.append(t("health.hot", t=units.fmt_temp(disk.temp_c, unit)))

    if disk.smart_ok is False:
        score = min(score, 20)
        reasons.append(t("health.smart_failed"))

    if disk.selftest.passed is False:
        score = min(score, 50)
        reasons.append(t("health.selftest_failed"))

    if log.get("unsafe_shutdowns") and not reasons:
        notes.append(t("note.unsafe_shutdowns", n=log["unsafe_shutdowns"]))
    if not reasons:
        notes.append(t("note.no_media_errors"))
    return max(0, min(100, int(round(score)))), reasons, notes


def _score_ata(disk: Disk, unit: str) -> tuple[int, list[str], list[str]]:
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
        reasons.append(t("health.ata_pending", n=pending))
    if realloc:
        score -= min(35, 3 * realloc)
        score = min(score, 90)
        reasons.append(t("health.ata_reallocated", n=realloc))
    if unc:
        score -= min(35, 6 * unc)
        score = min(score, 80)
        reasons.append(t("health.ata_uncorrectable", n=unc))
    if reported:
        score -= min(15, 2 * reported)
        reasons.append(t("health.ata_reported", n=reported))
    if e2e:
        score -= 10
        reasons.append(t("health.ata_e2e", n=e2e))
    if spin:
        score -= 10
        reasons.append(t("health.ata_spin", n=spin))
    if cmd_timeout:
        score -= min(10, cmd_timeout)
        reasons.append(t("health.ata_timeout", n=cmd_timeout))
    if crc:
        score -= min(10, 1 + crc)
        reasons.append(t("health.ata_crc", n=crc))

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
            reasons.append(t("health.ata_wear_high", n=wear))
        else:
            notes.append(t("note.ssd_wear", n=wear))

    if disk.temp_c is not None:
        if disk.temp_c >= 65:
            score -= 15
            reasons.append(t("health.overheat", t=units.fmt_temp(disk.temp_c, unit)))
        elif disk.temp_c >= 55:
            score -= 5
            reasons.append(t("health.hot", t=units.fmt_temp(disk.temp_c, unit)))

    if disk.smart_ok is False:
        score = min(score, 20)
        reasons.append(t("health.smart_failed"))

    if disk.selftest.passed is False:
        score = min(score, 50)
        reasons.append(t("health.selftest_failed"))

    if not reasons:
        notes.append(t("note.no_bad_sectors"))
    return max(0, min(100, int(round(score)))), reasons, notes


def evaluate(disk: Disk, unit: str | None = None) -> Disk:
    """Kitölti a disk.health, health_label, health_reasons mezőket.

    Az indoklás szövegében a hőmérséklet a megadott (vagy az aktuális)
    mértékegységben jelenik meg; a pontszám számítása mindig °C-ban történik.
    """
    u = units.unit() if unit is None else units.normalize(unit)
    if disk.is_nvme:
        score, reasons, notes = _score_nvme(disk, u)
    else:
        score, reasons, notes = _score_ata(disk, u)
    disk.health = score
    disk.health_label = label_for(score)
    disk.health_reasons = reasons
    disk.health_notes = notes
    return disk
