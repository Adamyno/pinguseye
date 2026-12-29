"""Egységtesztek a PingusEye magjához (hálózat és valódi lemez nélkül)."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from pinguseye import i18n  # noqa: E402
from pinguseye.core import health  # noqa: E402
from pinguseye.gui import theme  # noqa: E402
from pinguseye.core.model import Disk, SelftestState, SmartAttr  # noqa: E402
from pinguseye.core.smartctl import parse_disk  # noqa: E402
from pinguseye.core.sysinfo import RawDisk  # noqa: E402

i18n.set_language("en")  # a tesztek angol katalógussal futnak


def ata_attr(aid: int, name: str, value: int, worst: int, thresh: int, raw: int) -> dict:
    return {"id": aid, "name": name, "value": value, "worst": worst,
            "thresh": thresh, "raw": {"value": raw, "string": str(raw)}}


def ata_data(attrs: list[dict], self_test_status: str = "completed without error") -> dict:
    return {
        "model_name": "WDC WD40EFRX-68N32N0",
        "serial_number": "WD-TEST-0001",
        "firmware_version": "82.00A82",
        "device": {"name": "/dev/sda", "type": "sat", "protocol": "ATA"},
        "user_capacity": {"bytes": 4_000_787_030_016},
        "smart_status": {"passed": True},
        "ata_smart_attributes": {"table": attrs},
        "ata_smart_data": {"self_test": {"status": {"value": 0, "string": self_test_status}}},
        "power_on_time": {"hours": 1234},
        "power_cycle_count": 55,
    }


def nvme_data(**log_overrides) -> dict:
    log = {
        "critical_warning": 0, "temperature": 38, "available_spare": 100,
        "available_spare_threshold": 1, "percentage_used": 2,
        "data_units_read": 1000, "data_units_written": 2000,
        "power_cycles": 1012, "power_on_hours": 240,
        "unsafe_shutdowns": 3, "media_errors": 0, "num_err_log_entries": 0,
    }
    log.update(log_overrides)
    return {
        "model_name": "G932EM 512G",
        "serial_number": "Y4NW004814T",
        "firmware_version": "SN14835",
        "device": {"name": "/dev/nvme0n1", "type": "nvme", "protocol": "NVMe"},
        "user_capacity": {"bytes": 512_110_190_592},
        "smart_status": {"passed": True},
        "temperature": {"current": log["temperature"], "critical_limit_max": 95},
        "power_on_time": {"hours": log["power_on_hours"]},
        "power_cycle_count": log["power_cycles"],
        "nvme_smart_health_information_log": log,
        "nvme_self_test_log": {
            "current_self_test_operation": {"value": 0, "string": "No self-test in progress"},
            "table": [{
                "self_test_code": {"value": 1, "string": "Short"},
                "self_test_result": {"value": 0, "string": "Completed without error"},
                "power_on_hours": 240,
            }],
        },
    }


RAW_NVME = RawDisk("/dev/nvme0n1", "nvme0n1", 512_110_190_592, "nvme")
RAW_SATA = RawDisk("/dev/sda", "sda", 4_000_787_030_016, "sata", rotation=1)


class NvmeTests(unittest.TestCase):
    def test_healthy_parse(self):
        d = parse_disk(RAW_NVME, nvme_data())
        self.assertTrue(d.is_nvme)
        self.assertEqual(d.health, 98)  # 100 - 2% elhasználtság
        self.assertEqual(d.health_label, "Excellent")
        self.assertEqual(d.temp_c, 38.0)
        self.assertEqual(d.power_on_hours, 240)
        self.assertEqual(d.data_written_bytes, 2000 * 512000)
        self.assertEqual(d.selftest.passed, True)
        self.assertIn("Short", d.selftest.last_result)
        self.assertTrue(any(a.name.startswith("Percentage used") for a in d.attrs))
        self.assertEqual(d.health_reasons, [])

    def test_media_errors_lower_score(self):
        d = parse_disk(RAW_NVME, nvme_data(media_errors=3))
        self.assertEqual(d.health, 100 - 2 - 8 - 12)  # kopás 2% + médiahiba penalty
        self.assertTrue(any("media error" in r for r in d.health_reasons))

    def test_critical_warning_caps_score(self):
        d = parse_disk(RAW_NVME, nvme_data(critical_warning=0x04, percentage_used=60))
        self.assertLessEqual(d.health, 45)
        self.assertEqual(d.health_label, "Critical")

    def test_high_wear(self):
        d = parse_disk(RAW_NVME, nvme_data(percentage_used=90))
        self.assertEqual(d.health, 40)  # a kopás-penalty maximum 60 pont
        self.assertEqual(d.health_label, "Critical")
        self.assertTrue(any("used" in r for r in d.health_reasons))

    def test_selftest_running(self):
        data = nvme_data()
        data["nvme_self_test_log"]["current_self_test_operation"] = {
            "value": 1, "string": "Short self-test in progress"}
        d = parse_disk(RAW_NVME, data)
        self.assertTrue(d.selftest.running)
        self.assertEqual(d.selftest.kind, "short")


class AtaTests(unittest.TestCase):
    def base_attrs(self):
        return [
            ata_attr(5, "Reallocated_Sector_Ct", 100, 100, 10, 0),
            ata_attr(9, "Power_On_Hours", 70, 70, 0, 1234),
            ata_attr(12, "Power_Cycle_Count", 99, 99, 0, 55),
            ata_attr(194, "Temperature_Celsius", 60, 40, 0, 36),
            ata_attr(197, "Current_Pending_Sector", 100, 100, 0, 0),
            ata_attr(198, "Offline_Uncorrectable", 100, 100, 0, 0),
            ata_attr(199, "UDMA_CRC_Error_Count", 200, 200, 0, 0),
        ]

    def test_healthy_hdd(self):
        d = parse_disk(RAW_SATA, ata_data(self.base_attrs()))
        self.assertFalse(d.is_nvme)
        self.assertEqual(d.health, 100)
        self.assertEqual(d.temp_c, 36.0)
        self.assertEqual(d.power_on_hours, 1234)
        self.assertEqual(d.power_cycles, 55)
        self.assertTrue(d.smart_ok)

    def test_pending_sectors_cap_at_75(self):
        attrs = self.base_attrs()
        attrs[4] = ata_attr(197, "Current_Pending_Sector", 90, 90, 0, 2)
        d = parse_disk(RAW_SATA, ata_data(attrs))
        self.assertEqual(d.health, 75)
        self.assertTrue(any("pending" in r for r in d.health_reasons))
        pending = [a for a in d.attrs if a.id == 197][0]
        self.assertEqual(pending.status, "fail")

    def test_repair_moves_pending_to_reallocated(self):
        # 2 függőben lévő szektor áthelyezése után: pending=0, reallocated=2
        attrs = self.base_attrs()
        attrs[0] = ata_attr(5, "Reallocated_Sector_Ct", 98, 98, 10, 2)
        d = parse_disk(RAW_SATA, ata_data(attrs))
        self.assertEqual(d.health, 90)  # 100 - 6 = 94, de cap 90
        self.assertEqual(d.health_label, "Good")
        self.assertTrue(any("reallocated" in r for r in d.health_reasons))

    def test_reallocated_only(self):
        attrs = self.base_attrs()
        attrs[0] = ata_attr(5, "Reallocated_Sector_Ct", 95, 95, 10, 10)
        d = parse_disk(RAW_SATA, ata_data(attrs))
        self.assertEqual(d.health, 70)

    def test_ssd_wearout(self):
        attrs = self.base_attrs()
        attrs.append(ata_attr(233, "Media_Wearout_Indicator", 92, 92, 0, 0))
        d = parse_disk(RAW_SATA, ata_data(attrs))
        self.assertEqual(d.health, 92)

    def test_crc_error_warns(self):
        attrs = self.base_attrs()
        attrs[6] = ata_attr(199, "UDMA_CRC_Error_Count", 200, 200, 0, 4)
        d = parse_disk(RAW_SATA, ata_data(attrs))
        self.assertEqual(d.health, 95)
        self.assertTrue(any("CRC" in r for r in d.health_reasons))

    def test_selftest_running(self):
        d = parse_disk(RAW_SATA, ata_data(self.base_attrs(),
                                         self_test_status="in progress"))
        self.assertTrue(d.selftest.running)

    def test_selftest_failed(self):
        data = ata_data(self.base_attrs(), self_test_status="completed: read failure")
        d = parse_disk(RAW_SATA, data)
        self.assertIs(d.selftest.passed, False)
        self.assertLessEqual(d.health, 50)


class RobustnessTests(unittest.TestCase):
    def test_error_data(self):
        d = parse_disk(RAW_NVME, {"_error": "boom"})
        self.assertEqual(d.error, "boom")
        self.assertIsNone(d.health)

    def test_health_labels(self):
        self.assertEqual(health.label_for(100), "Excellent")
        self.assertEqual(health.label_for(85), "Good")
        self.assertEqual(health.label_for(70), "Attention")
        self.assertEqual(health.label_for(50), "Poor")
        self.assertEqual(health.label_for(0), "Critical")

    def test_empty_disk_evaluate(self):
        d = health.evaluate(Disk(device="/dev/x", name="x"))
        self.assertEqual(d.health, 100)


class I18nTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_all_locales_complete(self):
        keys = i18n.all_keys()
        self.assertGreater(len(keys), 100)
        for code, _native in i18n.available_languages():
            cat = i18n._load(code)
            self.assertEqual(set(cat), keys, f"{code}: hiányzó/többlet kulcsok")
            for k, v in cat.items():
                self.assertTrue(str(v).strip(), f"{code}:{k} üres")

    def test_switch_language(self):
        self.assertEqual(i18n.set_language("hu"), "hu")
        self.assertEqual(health.label_for(100), "Kiváló")
        self.assertIn("függőben", i18n.t("health.ata_pending", n=2))
        self.assertEqual(i18n.set_language("de"), "de")
        self.assertEqual(health.label_for(100), "Sehr gut")
        self.assertEqual(i18n.set_language("zh"), "zh")
        self.assertEqual(health.label_for(100), "优秀")

    def test_normalize(self):
        self.assertEqual(i18n.normalize("hu_HU.UTF-8"), "hu")
        self.assertEqual(i18n.normalize("de-AT"), "de")
        self.assertEqual(i18n.normalize("zh_CN"), "zh")
        self.assertEqual(i18n.normalize("xx_YY"), "en")
        self.assertEqual(i18n.normalize(None), "en")

    def test_decimal_separator_and_units(self):
        from pinguseye.core.model import human_bytes, human_hours
        i18n.set_language("en")
        self.assertEqual(human_bytes(1500), "1.5 KB")
        self.assertEqual(human_hours(30), "1 d 6 h")
        self.assertEqual(human_hours(5), "5 h")
        i18n.set_language("hu")
        self.assertEqual(human_bytes(1500), "1,5 KB")
        self.assertEqual(human_hours(30), "1 nap 6 óra")
        self.assertEqual(human_hours(5), "5 óra")

    def test_missing_key_returns_key(self):
        i18n.set_language("hu")
        self.assertEqual(i18n.t("nincs.ilyen.kulcs"), "nincs.ilyen.kulcs")
        self.assertEqual(i18n.t("health.ata_pending", n=1), "1 függőben lévő szektor")


class UnitsAndThemeTests(unittest.TestCase):
    def tearDown(self):
        from pinguseye.core import units
        units.set_unit("C")
        theme.set_mode("dark")
        i18n.set_language("en")

    def test_units_conversion(self):
        from pinguseye.core import units
        units.set_unit("C")
        self.assertEqual(units.fmt_temp(38.0), "38 °C")
        self.assertEqual(units.fmt_temp(None), "–")
        self.assertEqual(units.fmt_temp(36.5, with_unit=False), "36")
        self.assertEqual(units.set_unit("F"), "F")
        self.assertEqual(units.fmt_temp(100.0), "212 °F")
        self.assertEqual(units.fmt_temp(38.0), "100 °F")
        self.assertEqual(units.fmt_temp(38.0, with_unit=False), "100")
        self.assertEqual(units.normalize("°F"), "F")
        self.assertEqual(units.normalize("fahrenheit"), "F")
        self.assertEqual(units.normalize("celsius"), "C")
        self.assertEqual(units.set_unit("C"), "C")
        self.assertEqual(units.symbol(), "°C")

    def test_health_reason_uses_unit(self):
        from pinguseye.core import units
        i18n.set_language("en")
        d = Disk(device="/dev/sda", name="sda", temp_c=60.0)
        health.evaluate(d, unit="C")
        self.assertEqual(d.health, 95)  # 60 °C >= 55 °C -> -5
        self.assertTrue(any("60 °C" in r for r in d.health_reasons), d.health_reasons)
        health.evaluate(d, unit="F")
        self.assertEqual(d.health, 95)
        self.assertTrue(any("140 °F" in r for r in d.health_reasons), d.health_reasons)
        # az aktuális egység (globális) szerint is működik
        units.set_unit("F")
        health.evaluate(d)
        self.assertTrue(any("140 °F" in r for r in d.health_reasons))

    def test_theme_switch(self):
        self.assertEqual(theme.set_mode("light"), "light")
        self.assertEqual(theme.mode(), "light")
        self.assertEqual(theme.BG, theme.LIGHT["bg"])
        qss_light = theme.stylesheet()
        self.assertIn(theme.LIGHT["bg"], qss_light)
        self.assertIn(theme.LIGHT["card"], qss_light)
        self.assertNotIn(theme.DARK["bg"], qss_light)
        self.assertEqual(theme.set_mode("dark"), "dark")
        self.assertEqual(theme.BG, theme.DARK["bg"])
        self.assertIn(theme.DARK["bg"], theme.stylesheet())
        self.assertEqual(theme.toggle(), "light")
        self.assertEqual(theme.toggle(), "dark")
        # ismeretlen érték -> sötét
        self.assertEqual(theme.set_mode("barmi"), "dark")

    def test_health_color_differs_by_theme(self):
        theme.set_mode("dark")
        dark_green = theme.health_color(100)
        theme.set_mode("light")
        light_green = theme.health_color(100)
        self.assertNotEqual(dark_green, light_green)
        self.assertTrue(light_green.startswith("#"))


if __name__ == "__main__":
    unittest.main()
