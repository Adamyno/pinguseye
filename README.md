# PingusEye

<img src="packaging/linux/io.github.Adamyno.PingusEye.svg" width="96" align="right" alt="PingusEye icon">

Disk health monitor for Linux (and later Windows): SMART attributes, temperature, a
transparent 0–100 health score, SMART self-tests, and a tray icon that shows the hottest
drive's temperature. Built on `smartmontools` (`smartctl -j` JSON output) and PySide6.

> **Magyarul:** PingusEye – lemezegészség-figyelő (HD Sentinel-jellegű) asztali alkalmazás
> tálcaikonnal, egészség-pontszámmal, SMART adatokkal és öntesztekkel. 8 nyelv
> (English, Deutsch, Русский, 中文, Français, Español, Italiano, Magyar) – a ☰ menüben
> (Nyelv) váltható. A részletes magyar leírás a fájl végén van.

![PingusEye screenshot](docs/screenshot.png)

*Light theme, Fahrenheit:* ![PingusEye light theme](docs/screenshot_light.png)

**Status: 0.2.0** – working vertical slice: disk list, SMART data, temperature,
health score, start/abort SMART self-tests, tray icon + notifications, light/dark theme,
°C/°F units, hamburger settings menu, 8 languages.

## Features

| Feature | Status |
|---|---|
| Disk discovery (NVMe, SATA, USB bridge type) | ✅ `lsblk` + `smartctl` |
| Temperature (from SMART; without root via NVMe hwmon / `drivetemp`) | ✅ |
| 0–100 health score with reasons | ✅ own, documented formula |
| ATA SMART attributes / NVMe SMART log with explanations | ✅ |
| Data read/written, power-on hours, power cycles | ✅ |
| SMART self-test: short / long / abort + last result | ✅ |
| Tray icon: temperature digits (no ° sign) + health bar, tooltip, menu | ✅ (StatusNotifierItem) |
| Notification on degrading health / high temperature | ✅ |
| Light / dark theme (☰ → Appearance; saved in settings) | ✅ |
| Temperature unit °C / °F (badge, cards, tray, reasons, alerts; saved) | ✅ |
| Hamburger settings menu (appearance, units, language) | ✅ |
| Block-by-block surface test (read/write/refresh/repair) with a map | 🔜 next milestone |
| Background daemon, history (SQLite), server-client collection | 🔜 planned |
| RAID arrays (mdadm/DM), partition management | 🔜 planned |

## Install / run

**AppImage (no installation, any distro):**

```bash
chmod +x PingusEye-0.2.0-x86_64.AppImage
./PingusEye-0.2.0-x86_64.AppImage            # add --no-tray or --minimized if you like
sudo apt install smartmontools               # dependency (or: sudo pacman -S smartmontools)
```

**Debian/Ubuntu/Mint package (bundles PySide6, works on Mint 22 / Ubuntu 24.04):**

```bash
sudo apt install ./pinguseye_0.2.0_amd64.deb   # needs smartmontools; recommends pkexec
pinguseye
```

**From source:**

```bash
sudo pacman -S smartmontools                  # or: sudo apt install smartmontools
python3 -m venv .venv && .venv/bin/pip install -e .
PYTHONPATH=src .venv/bin/python -m pinguseye
```

Requirements: `smartctl` (smartmontools ≥ 7.0), and on Linux `pkexec` (polkit) for elevated
operations. Reading SMART and starting self-tests needs root; the app first tries as a normal
user and, if `smartctl` reports `Permission denied` (`exit_status & 2`), retries via `pkexec`
(a polkit password dialog appears).

**Command line flags:** `--lang xx` (en, de, ru, zh, fr, es, it, hu), `--minimized`,
`--no-tray`, `--selftest` (loads real disk data, prints a summary and exits – used for
packaging checks and CI). The language can also be set with `PINGUSEYE_LANG=de`.
Appearance, temperature unit and language chosen in the ☰ menu are saved and restored on
the next start.

## Languages

The UI is translated into **English, German, Russian, Chinese (Simplified), French, Spanish,
Italian and Hungarian**. Pick the language from the **☰ menu → Language**; it applies
immediately (the tray menu and tooltip too) and is saved. The same ☰ menu holds the
**Appearance** (dark / light) and **Temperature unit** (°C / °F) switches.

Adding a language: copy `src/pinguseye/locales/en.json` to `<code>.json`, translate the
values (keep the `{placeholders}`), add the code + native name to `LANGUAGES` in
`src/pinguseye/i18n.py`, and run the tests — `tests/test_core.py::I18nTests` checks that every
locale has exactly the same keys as English and no empty strings.

## How the health score works

100 = new, healthy drive. An open, documented heuristic (not a vendor formula), implemented in
`src/pinguseye/core/health.py`:

**NVMe** (`nvme_smart_health_information_log`):

| Signal | Penalty / cap |
|---|---|
| `percentage_used` | −1 point per %, max −60 |
| `media_errors` | −(8 + 4×errors), max −45 |
| `available_spare` ≤ threshold | score ≤ 30 |
| `available_spare` < 10% | −15 |
| `critical_warning` ≠ 0 | score ≤ 45 |
| temperature ≥ 65 °C / ≥ 75 °C | −12 / −25 |
| SMART status failed | score ≤ 20 |
| last self-test failed | score ≤ 50 |

**ATA/SATA:**

| Attribute | Rule |
|---|---|
| 197 Current_Pending_Sector | −(8 + 6×count), score ≤ 75 |
| 5 Reallocated_Sector_Ct | −3×count (max −35), score ≤ 90 |
| 198 Offline_Uncorrectable | −6×count (max −35), score ≤ 80 |
| 187 Reported_Uncorrect | −2×count (max −15) |
| 184 / 10 / 188 / 199 (CRC) | −10 / −10 / −max 10 / −(1+count) |
| 233 Media_Wearout_Indicator or 177/202 wear | −(100 − normalised value) or −raw % |
| temperature ≥ 55 / ≥ 65 °C | −5 / −15 |
| SMART status / self-test failed | ≤ 20 / ≤ 50 |

Bands: ≥95 Excellent, ≥85 Good, ≥70 Attention, ≥50 Poor, otherwise Critical.

**Pending vs. reallocated sectors:** `Current_Pending_Sector` is the dangerous state
(unreadable, not yet reallocated). When the drive reallocates such a sector on write, the
counter moves to `Reallocated_Sector_Ct`: the score rises (from the 75 cap to the 90 cap) but
does not return to 100%, because a reallocation is a permanent scar. This is intentional.

## Architecture

```
src/pinguseye/
  core/
    model.py      Disk / SmartAttr / SelftestState data models
    sysinfo.py    disk enumeration (lsblk Linux, smartctl --scan Windows), sysfs temperature
    smartctl.py   smartctl -j invocation, elevation (pkexec), JSON -> Disk, self-test control
    attrs.py      ATA attribute descriptions, status classification, NVMe rows
    health.py     health score
  gui/
    app.py          QApplication, language selection, tray <-> window wiring, --selftest
    main_window.py  disk list, details, SMART table, self-test tab, language selector
    tray.py         QSystemTrayIcon (SNI), menu, notifications
    widgets.py      HealthRing, TempBadge, DiskCard, tray icon painter
    theme.py        dark theme / colours
  i18n.py           key-based translator (JSON catalogs in locales/)
  locales/          en, de, ru, zh, fr, es, it, hu
```

- **Why Python + PySide6?** The SMART layer is language-independent: `smartctl` has Linux and
  Windows builds and emits JSON. The GUI is fast to iterate and identical on both platforms.
  Packaging uses PyInstaller (self-contained folder / .deb / AppImage / exe).
- **Privileges:** currently `pkexec smartctl …` per call. Next step is a dedicated
  `pinguseye-helper` + polkit action (`org.pinguseye.smartctl`, `auth_admin_keep`) so we do not
  elevate `smartctl` itself and a background daemon can read too.
- **Background daemon (planned):** `pinguseyed` (systemd user service) polls every 60 s, stores
  history in SQLite; GUI and the server-client mode use it; the tray is only a client.

## Surface test / repair (planned, M1)

- Block map (e.g. 1–4 MiB blocks): green = OK, yellow = slow (retried), red = unreadable.
- **Read test:** read-only, safe on mounted volumes.
- **Write / refresh test:** read then write back each block, so the drive reallocates pending
  sectors (HD Sentinel "repair"). **Unmounted disks/partitions only.**
- **Repair:** rewrite only the bad blocks (zeros), with an explicit data-loss warning first.
- Linux: `O_RDWR` on the block device inside the elevated helper; Windows:
  `\\.\PhysicalDriveN` after `FSCTL_LOCK_VOLUME` + `FSCTL_DISMOUNT_VOLUME`, then
  `FlushFileBuffers`.

## Packaging

```bash
pip install PySide6 pyinstaller

# 1) self-contained bundle (PySide6 included) – Linux and Windows
.venv/bin/pyinstaller --noconfirm --clean packaging/pyinstaller/pinguseye.spec

# 2) AppImage
sh packaging/build_appimage.sh               # → dist/PingusEye-0.2.0-x86_64.AppImage

# 3) .deb from the bundle (libre ar writer, no dpkg needed)
.venv/bin/python packaging/make_deb.py       # → dist/pinguseye_0.2.0_amd64.deb
```

- `packaging/linux/`: `.desktop`, AppStream `metainfo.xml`, SVG + PNG icon, `AppRun`
- `packaging/debian/`: native Debian packaging (debhelper + pybuild, distro PySide6) for
  Debian sid / Ubuntu 26.04+
- `packaging/aur/PKGBUILD`: Arch/Manjaro AUR
- `packaging/pyinstaller/pinguseye.spec`: PyInstaller (`uac_admin=True` on Windows)
- `.github/workflows/ci.yml`: unit tests + AppImage artifact

**Linux Mint 22 / Ubuntu 24.04 note:** there is no `python3-pyside6` package there, so the
dependency-based `debian/` package will not install. Use the self-contained `.deb`
(`packaging/make_deb.py`) or the AppImage instead.

**Flathub:** SMART and raw block I/O need a root helper, which does not work cleanly inside
the Flatpak sandbox → only a reduced (sysfs temperature) variant would fit Flathub; the full
app is best shipped as .deb / PPA / AppImage / AUR.

## Windows

- `smartctl.exe` from the smartmontools Windows build (can be bundled next to the app, or
  `find_smartctl()` picks up `C:\Program Files\smartmontools\bin\smartctl.exe`).
- NVMe: Windows 10 `stornvme.sys` passthrough reports info **without admin**; self-tests and
  ATA/USB SMART need admin → the spec sets `uac_admin=True`.
- Raw sector-level work needs **no ext4/f2fs driver**: the monitor addresses the physical
  device (`\\.\PhysicalDriveN`), independent of any filesystem. A filesystem driver would
  only be needed to browse/mount partitions (ext4: e.g. WSL2 or third-party drivers; f2fs:
  no mature Windows support). That is a separate project.

## Tests

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v   # 21 unit tests
PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python tools/ui_smoke.py
QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python -m pinguseye --selftest --no-tray
PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python tools/shot.py out.png
PINGUSEYE_LANG=de ... tools/shot.py out.png                          # screenshot in another language
```

## Known limitations (0.2.0)

- Manual override of USB bridge types (`-d sat`, `usbjmicron`, `snt*`) is not in the UI yet.
- `smartctl -j` does not report self-test completion percentage on every drive → indeterminate
  progress bar.
- No history, no alert channels (e-mail/Telegram), no server-client yet.
- ATA SMART reading depends on `pkexec` working (some distributions need a polkit rule).

## License

MIT – see [LICENSE](LICENSE).

---

## Magyar összefoglaló

A **PingusEye** HD Sentinel-jellegű lemezfigyelő asztali app Linuxra (Manjaro, Linux Mint) –
később Windowsra is. A SMART adatokat a `smartmontools` (`smartctl -j`) adja, az app a
felületet, az egészség-pontszámot, az önteszteket és a tálcaikont.

- **Telepítés:** AppImage (`chmod +x` majd futtatás) vagy `.deb` (`sudo apt install
  ./pinguseye_0.2.0_amd64.deb`); kell hozzá `smartmontools`. Forrásból:
  `python3 -m venv .venv && .venv/bin/pip install -e .` majd
  `PYTHONPATH=src .venv/bin/python -m pinguseye`.
- **Nyelvek:** English, Deutsch, Русский, 中文, Français, Español, Italiano, Magyar – a jobb
  felső ☰ (hamburger) menüben, azonnal vált, menti. Ugyanott: **Megjelenés** (sötét/világos
  téma) és **Hőmérséklet egysége** (°C/°F – minden kijelzésre, a tálcaikonra és az
  indoklásokra is hat). Új nyelv: `locales/en.json` másolása, fordítás, felvétel az `i18n.py`
  `LANGUAGES` szótárába; a tesztek ellenőrzik a kulcsok teljességét.
- **Kártyák:** a felső statisztika-kártyákon a típus (felirat) felül, az érték középen jelenik
  meg. A tálcaikonon csak a hőmérséklet számjegyei látszanak (fokjel nélkül) + egészség-sáv.
- **Egészség-pontszám:** 0–100, nyílt képlet (`core/health.py`). A függőben lévő szektor
  (197) a legveszélyesebb (plafon 75); áthelyezés után az áthelyezett számláló (5) marad
  (plafon 90) – a pontszám emelkedik, de nem áll vissza 100-ra. Részletes táblázat fent.
- **Jogosultság:** SMART olvasás és önteszt root jogot igényel; a program előbb sima
  felhasználóként próbálja, majd `pkexec`-kel (polkit jelszóablak) újrapróbálja.
- **Következő lépések:** felületi teszt/refresh/repair blokk-térképpel (csak nem csatolt
  köteten!), háttér-daemon + előzmények, szerver-kliens, RAID, partíciókezelés.
- **Csomagolás:** `packaging/pyinstaller/pinguseye.spec` (PyInstaller),
  `packaging/build_appimage.sh` (AppImage), `packaging/make_deb.py` (.deb),
  `packaging/aur/PKGBUILD` (AUR), `packaging/debian/` (Debian/Ubuntu 26.04+).
  Linux Mint 22 / Ubuntu 24.04 alatt nincs `python3-pyside6` → az önálló .deb vagy az
  AppImage a járható út.
