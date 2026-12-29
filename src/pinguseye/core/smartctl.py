"""smartctl hívás (JSON mód) és az adatok lefordítása Disk objektummá."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys

from ..i18n import t
from . import attrs as attrs_mod
from . import health
from .model import Disk, SelftestState, SmartAttr
from .sysinfo import RawDisk, sysfs_temperature

IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"

_SMARTCTL: str | None = None
SELFTEST_TIMEOUT = 90  # mp – ha a lemez nem válaszol


def find_smartctl() -> str | None:
    """smartctl bináris megkeresése (env, PATH, /usr/sbin, Windows mellett)."""
    global _SMARTCTL
    if _SMARTCTL:
        return _SMARTCTL
    env = os.environ.get("PINGUSEYE_SMARTCTL")
    cands: list[str] = []
    if env:
        cands.append(env)
    if IS_WINDOWS:
        exe = shutil.which("smartctl")
        if exe:
            cands.append(exe)
        here = os.path.dirname(sys.executable)
        cands += [os.path.join(here, "smartctl.exe"),
                  os.path.join(os.path.dirname(here), "smartctl.exe"),
                  r"C:\Program Files\smartmontools\bin\smartctl.exe",
                  r"C:\Program Files (x86)\smartmontools\bin\smartctl.exe"]
    else:
        w = shutil.which("smartctl")
        if w:
            cands.append(w)
        cands += ["/usr/sbin/smartctl", "/usr/bin/smartctl", "/sbin/smartctl"]
    for c in cands:
        if c and os.path.exists(c):
            _SMARTCTL = c
            return c
    return None


def _needs_elevation() -> bool:
    if IS_WINDOWS:
        try:
            import ctypes
            return not ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return False
    return os.geteuid() != 0


def _exec(cmd: list[str], timeout: int = 40) -> dict | None:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"_error": t("smartctl.timeout", t=timeout)}
    except OSError as e:
        return {"_error": str(e)}
    out = (p.stdout or "").strip()
    if out:
        try:
            data = json.loads(out)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    return {"_error": (p.stderr or out or t("selftest.smartctl_error", code=p.returncode)).strip()[:400]}


def _elevated_cmd(args: list[str]) -> list[str] | None:
    """Emelt jogú futtatás: jelszó nélküli sudo -n, ha működik; különben pkexec."""
    if IS_WINDOWS:
        return None
    if _sudo_nopasswd():
        return ["sudo", "-n"] + args
    if shutil.which("pkexec"):
        return ["pkexec"] + args
    return None


_SUDO_NOPASSWD: bool | None = None


def _sudo_nopasswd() -> bool:
    """Van-e jelszó nélkül működő sudo? (gyorsítótárazva, 5 s timeouttal)"""
    global _SUDO_NOPASSWD
    if _SUDO_NOPASSWD is None:
        ok = False
        if shutil.which("sudo"):
            try:
                ok = subprocess.run(["sudo", "-n", "true"], capture_output=True,
                                    timeout=5).returncode == 0
            except Exception:
                ok = False
        _SUDO_NOPASSWD = ok
    return _SUDO_NOPASSWD


def run_smartctl(args: list[str], allow_elevate: bool = True, timeout: int = 40) -> dict | None:
    """smartctl -j <args> futtatása; szükség esetén pkexec-kel újrapróbálja."""
    sc = find_smartctl()
    if not sc:
        return {"_error": t("smartctl.not_found")}
    cmd = [sc, "-j"] + args
    data = _exec(cmd, timeout=timeout)
    if data is None:
        return None
    exit_status = int((data.get("smartctl") or {}).get("exit_status", 0) or 0)
    if exit_status & 2 and allow_elevate and _needs_elevation():
        elev = _elevated_cmd(cmd)
        if elev:
            data2 = _exec(elev, timeout=timeout)
            if data2 is not None:
                data = data2
    return data


def _messages(data: dict) -> str:
    msgs = (data.get("smartctl") or {}).get("messages") or []
    errs = [m.get("string", "") for m in msgs if m.get("severity") in ("error", "fatal")]
    return "; ".join(errs)


def _ata_temp(table: dict[int, SmartAttr]) -> float | None:
    for aid in (194, 190):
        a = table.get(aid)
        if a is not None and a.raw is not None:
            t = a.raw & 0xFF
            if 0 < t < 120:
                return float(t)
    return None


def _parse_ata_attrs(table_json: list[dict]) -> list[SmartAttr]:
    out: list[SmartAttr] = []
    for row in table_json:
        aid = int(row.get("id", 0))
        name = row.get("name", f"attr_{aid}")
        raw = row.get("raw") or {}
        raw_val = raw.get("value")
        raw_str = str(raw.get("string", raw_val if raw_val is not None else ""))
        value = row.get("value")
        thresh = row.get("thresh")
        status = attrs_mod.classify_attr(aid, value, thresh, raw_val)
        out.append(SmartAttr(
            id=aid, name=name, value=value, worst=row.get("worst"), thresh=thresh,
            raw=raw_val, raw_str=raw_str, status=status,
            desc=attrs_mod.describe_attr(aid, name),
        ))
    out.sort(key=lambda a: a.id)
    return out


def _parse_ata_selftest(data: dict) -> SelftestState:
    st = SelftestState()
    status = ((data.get("ata_smart_data") or {}).get("self_test") or {}).get("status") or {}
    s = (status.get("string") or "").strip()
    low = s.lower()
    if "in progress" in low:
        st.running = True
        st.status_text = t("selftest.running")
        if "short" in low:
            st.kind = "short"
        elif "extended" in low or "long" in low:
            st.kind = "long"
        elif "conveyance" in low:
            st.kind = "conveyance"
    elif s:
        st.status_text = s
        st.passed = "without error" in low or "no error" in low

    table = ((data.get("ata_smart_self_test_log") or {}).get("standard") or {}).get("table") or []
    if table:
        last = table[0]
        tstr = (last.get("type") or {}).get("string", "")
        rstr = (last.get("status") or {}).get("string", "")
        hrs = last.get("lifetime_hours")
        st.last_result = f"{tstr}: {rstr}" + (f" ({t('time.hours', h=hrs)})" if hrs is not None else "")
        if not st.running and st.passed is None:
            st.passed = "without error" in rstr.lower()
    return st


def _parse_nvme_selftest(data: dict) -> SelftestState:
    st = SelftestState()
    log = data.get("nvme_self_test_log") or {}
    cur = log.get("current_self_test_operation") or {}
    cur_str = str(cur.get("string") or "").lower()
    if cur_str and cur_str not in ("no self-test in progress", "unknown"):
        st.running = True
        st.kind = "long" if "extended" in cur_str else "short"
        st.status_text = t("selftest.running_kind", kind=cur_str)
    table = log.get("table") or []
    if table:
        last = table[0]
        code = (last.get("self_test_code") or {}).get("string", "")
        res = (last.get("self_test_result") or {})
        rstr = str(res.get("string", ""))
        hrs = last.get("power_on_hours")
        st.last_result = f"{code}: {rstr}" + (f" ({t('time.hours', h=hrs)})" if hrs is not None else "")
        if not st.running and res.get("value") is not None:
            st.passed = int(res.get("value")) == 0
    if not st.running and not st.status_text:
        # a felső szintű összesítés (ha van)
        top = log.get("self_test_result") or {}
        if top.get("string"):
            st.status_text = str(top["string"])
            if top.get("value") is not None and not table:
                st.passed = int(top["value"]) == 0
    return st


def parse_disk(raw: RawDisk, data: dict | None) -> Disk:
    """smartctl JSON + lsblk adat -> Disk (egészség-pontszámmal)."""
    disk = Disk(device=raw.device, name=raw.name,
                size_bytes=raw.size_bytes, transport=raw.transport or "unknown",
                rotation=raw.rotation, model=raw.model, serial=raw.serial,
                firmware=raw.rev)
    if not data or data.get("_error"):
        disk.error = (data or {}).get("_error", t("smartctl.no_data"))
        disk.temp_c = sysfs_temperature(raw.device)
        return disk

    err = _messages(data)
    dev = data.get("device") or {}
    protocol = str(dev.get("protocol") or "")
    if protocol:
        disk.protocol = protocol
    if protocol.upper() == "NVME" or "nvme_smart_health_information_log" in data:
        disk.transport = "nvme"
    elif disk.transport == "unknown":
        dtype = str(dev.get("type") or "").lower()
        if "usb" in dtype:
            disk.transport = "usb"
        elif "sat" in dtype or "ata" in dtype or "scsi" in dtype:
            disk.transport = "sata"

    disk.model = data.get("model_name") or data.get("scsi_model_name") or disk.model
    disk.serial = data.get("serial_number") or disk.serial
    disk.firmware = data.get("firmware_version") or disk.firmware
    cap = data.get("user_capacity") or {}
    if cap.get("bytes"):
        disk.size_bytes = int(cap["bytes"])
    ss = data.get("smart_status")
    if isinstance(ss, dict) and "passed" in ss:
        disk.smart_ok = bool(ss["passed"])

    temp_info = data.get("temperature") or {}
    power_on = data.get("power_on_time") or {}
    if power_on.get("hours") is not None:
        disk.power_on_hours = int(power_on["hours"])
    if data.get("power_cycle_count") is not None:
        disk.power_cycles = int(data["power_cycle_count"])

    if disk.is_nvme or "nvme_smart_health_information_log" in data:
        log = data.get("nvme_smart_health_information_log") or {}
        disk.nvme = log
        if log.get("temperature") is not None:
            disk.temp_c = float(log["temperature"])
        elif temp_info.get("current") is not None:
            disk.temp_c = float(temp_info["current"])
        if temp_info.get("critical_limit_max") is not None:
            disk.temp_max_c = float(temp_info["critical_limit_max"])
        if disk.power_on_hours is None and log.get("power_on_hours") is not None:
            disk.power_on_hours = int(log["power_on_hours"])
        if disk.power_cycles is None and log.get("power_cycles") is not None:
            disk.power_cycles = int(log["power_cycles"])
        if log.get("data_units_read") is not None:
            disk.data_read_bytes = int(log["data_units_read"]) * 512000
        if log.get("data_units_written") is not None:
            disk.data_written_bytes = int(log["data_units_written"]) * 512000
        disk.attrs = attrs_mod.nvme_rows(log)
        disk.selftest = _parse_nvme_selftest(data)
    else:
        table_json = ((data.get("ata_smart_attributes") or {}).get("table")) or []
        disk.attrs = _parse_ata_attrs(table_json)
        by_id = {a.id: a for a in disk.attrs}
        disk.temp_c = _ata_temp(by_id)
        if disk.temp_c is None and temp_info.get("current") is not None:
            disk.temp_c = float(temp_info["current"])
        if disk.power_on_hours is None and by_id.get(9) and by_id[9].raw is not None:
            disk.power_on_hours = int(by_id[9].raw)
        if disk.power_cycles is None and by_id.get(12) and by_id[12].raw is not None:
            disk.power_cycles = int(by_id[12].raw)
        a241, a242 = by_id.get(241), by_id.get(242)
        if a241 is not None and a241.raw:
            disk.data_written_bytes = int(a241.raw) * 512
        if a242 is not None and a242.raw:
            disk.data_read_bytes = int(a242.raw) * 512
        disk.selftest = _parse_ata_selftest(data)

    if disk.temp_c is None:
        disk.temp_c = sysfs_temperature(raw.device)
    disk.error = err
    health.evaluate(disk)
    return disk


def read_disk(raw: RawDisk) -> Disk:
    """Teljes SMART kiolvasás egy lemezhez (szükség esetén emelt joggal)."""
    args = ["-a"]
    if IS_WINDOWS and raw.smartctl_type:
        args += ["-d", raw.smartctl_type]
    args.append(raw.device)
    data = run_smartctl(args)
    return parse_disk(raw, data)


def collect_disks() -> list[Disk]:
    from .sysinfo import list_disks
    return [read_disk(r) for r in list_disks()]


def start_selftest(device: str, kind: str = "short") -> tuple[bool, str]:
    """Önteszt indítása. kind: short | long | conveyance."""
    kind = kind.lower()
    if kind not in ("short", "long", "conveyance"):
        return False, t("selftest.unknown_kind", kind=kind)
    data = run_smartctl(["-t", kind, device], allow_elevate=True, timeout=SELFTEST_TIMEOUT)
    if data is None:
        return False, t("selftest.no_response")
    if data.get("_error"):
        return False, str(data["_error"])
    msgs = _messages(data)
    exit_status = int((data.get("smartctl") or {}).get("exit_status", 0) or 0)
    if exit_status & 3:
        return False, msgs or t("selftest.smartctl_error", code=exit_status)
    return True, t("selftest.started", kind=t(f"selftest.kind.{kind}"))


def abort_selftest(device: str) -> tuple[bool, str]:
    data = run_smartctl(["-X", device], allow_elevate=True, timeout=SELFTEST_TIMEOUT)
    if data is None:
        return False, t("selftest.no_response_abort")
    if data.get("_error"):
        return False, str(data["_error"])
    exit_status = int((data.get("smartctl") or {}).get("exit_status", 0) or 0)
    if exit_status & 3:
        return False, _messages(data) or t("selftest.smartctl_error", code=exit_status)
    return True, t("selftest.aborted")
