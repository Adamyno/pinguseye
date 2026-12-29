# Korong – lemezegészség-figyelő (SMART monitor)

HD Sentinel-jellegű asztali alkalmazás Linuxra (Manjaro, Linux Mint) és – ugyanebből a
kódbázisból – Windowsra. A nehéz munkát a `smartmontools` végzi (`smartctl -j` JSON kimenet),
a Korong a felületet, az egészség-pontszámot, az önteszteket és a tálcaikont adja.

**Állapot: 0.1.0 MVP** – működő függőleges szelet: lemezlista, SMART adatok, hőmérséklet,
egészség-pontszám, SMART öntesztek indítása/megszakítása, tálcaikon + értesítések.

## Mit tud most

| Funkció | Állapot |
|---|---|
| Lemezek felderítése (NVMe, SATA, USB híd típus) | ✅ `lsblk` + `smartctl` |
| Hőmérséklet (SMART-ból, root nélkül is: NVMe hwmon / `drivetemp`) | ✅ |
| Egészség-pontszám 0–100 + indoklás | ✅ saját, dokumentált képlet |
| SMART attribútumok (ATA) / NVMe SMART napló magyar leírásokkal | ✅ |
| Írt/olvasott adatmennyiség, üzemóra, bekapcsolási ciklusok | ✅ |
| SMART önteszt: rövid / hosszú / megszakítás + utolsó eredmény | ✅ |
| Tálcaikon: hőmérséklet számjegyekkel + egészség-sáv, tooltip, menü | ✅ (Plasma SNI) |
| Értesítés romló egészség / magas hőmérséklet esetén | ✅ (`QSystemTrayIcon.showMessage`) |
| Blokkonkénti felületi teszt (olvasás/írás/refresh/repair) térképpel | 🔜 következő mérföldkő |
| Háttér-daemon, előzmények (SQLite), szerver-kliens gyűjtés | 🔜 terv |
| RAID tömbök (mdadm/DM), partíciókezelés | 🔜 terv |

## Futtatás fejlesztőként

```bash
sudo pacman -S smartmontools            # vagy: sudo apt install smartmontools
python3 -m venv .venv && .venv/bin/pip install -e .
PYTHONPATH=src .venv/bin/python -m korong
```

Követelmények: `smartctl` (smartmontools ≥ 7.0, JSON kimenet), Linuxon `pkexec` (polkit) az
emelt jogú műveletekhez. A SMART olvasás és az önteszt indítás root jogot igényel; a program
először sima felhasználóként próbálja, és ha a `smartctl` „Permission denied”-t jelez
(exit_status & 2), `pkexec`-kel újrapróbálja (polkit jelszóablak).

Tálca nélkül / tálcába indulva: `--no-tray`, `--minimized`.

## Hogyan számolja az egészség-pontszámot?

100 = új, hibátlan lemez. Nyílt, dokumentált heurisztika (nem gyártói képlet), a
`src/korong/core/health.py`-ben:

**NVMe** (`nvme_smart_health_information_log`):

| Jel | Levonás / korlát |
|---|---|
| `percentage_used` | −1 pont / %, max −60 |
| `media_errors` | −(8 + 4×hiba), max −45 |
| `available_spare` ≤ küszöb | pontszám ≤ 30 |
| `available_spare` < 10% | −15 |
| `critical_warning` ≠ 0 | pontszám ≤ 45 |
| hőmérséklet ≥ 65 °C / ≥ 75 °C | −12 / −25 |
| SMART státusz bukott | pontszám ≤ 20 |
| utolsó önteszt bukott | pontszám ≤ 50 |

**ATA/SATA**:

| Attribútum | Szabály |
|---|---|
| 197 Current_Pending_Sector | −(8 + 6×db), pontszám ≤ 75 |
| 5 Reallocated_Sector_Ct | −3×db (max −35), pontszám ≤ 90 |
| 198 Offline_Uncorrectable | −6×db (max −35), pontszám ≤ 80 |
| 187 Reported_Uncorrect | −2×db (max −15) |
| 184 / 10 / 188 / 199 (CRC) | −10 / −10 / −max 10 / −(1+db) |
| 233 Media_Wearout_Indicator vagy 177/202 élettartam | −(100 − normalizált érték) vagy −nyers % |
| hőmérséklet ≥ 55 / ≥ 65 °C | −5 / −15 |
| SMART státusz / önteszt bukott | ≤ 20 / ≤ 50 |

Sávok: ≥95 Kiváló, ≥85 Jó, ≥70 Figyelem, ≥50 Gyenge, egyébként Kritikus.

**Függőben lévő vs. áthelyezett szektor:** a `Current_Pending_Sector` a veszélyes állapot
(olvashatatlan, de még nem áthelyezett szektor). Ha a lemez íráskor/újraíráskor áthelyezi,
a számláló átkerül a `Reallocated_Sector_Ct`-be: a pontszám emelkedik (75-ös plafonról
90-es plafonra), de nem áll vissza 100%-ra, mert az áthelyezés tartós nyom. Ez szándékos.

## Architektúra

```
src/korong/
  core/
    model.py      Disk / SmartAttr / SelftestState adatmodellek
    sysinfo.py    lemezfelderítés (lsblk Linux, smartctl --scan Windows), sysfs hőmérséklet
    smartctl.py   smartctl -j hívás, jog-emelés (pkexec), JSON → Disk, önteszt vezérlés
    attrs.py      ATA attribútum magyarázatok, állapot-besorolás, NVMe sorok
    health.py     egészség-pontszám
  gui/
    app.py        QApplication, tálca + ablak összekötése
    main_window.py  lemezlista, részletek, SMART tábla, önteszt fül
    tray.py       QSystemTrayIcon (SNI), menü, értesítés
    widgets.py    HealthRing, TempBadge, DiskCard, tálcaikon rajzolás
    theme.py      sötét téma / színek
```

- **Miért Python + PySide6?** A SMART réteg nyelvfüggetlenül `smartctl` (van Linux és Windows
  build, JSON kimenettel), a GUI pedig gyorsan iterálható, és mindkét platformon ugyanaz.
  A csomagolás PyInstallerrel történik (önálló mappa / .deb / AppImage / exe).
- **Jogosultság:** most `pkexec smartctl …` hívásonként. Következő lépés egy saját
  `korong-helper` + polkit szabály (`org.korong.smartctl`, `auth_admin_keep`), hogy ne a
  `smartctl`-t kelljen emelni, és a háttér-daemon is tudjon olvasni.
- **Háttér-daemon (terv):** `korongd` (systemd user service) 60 s-onként olvas, SQLite-ba
  menti az előzményeket, a GUI és a szerver-kliens mód ezt használja; a tálca csak kliens.

## Felületi teszt / javítás (terv, M1)

- Blokk-térkép (pl. 1–4 MiB blokkok): zöld = hibátlan, sárga = lassú (újrapróbálkozás),
  piros = olvashatatlan.
- **Olvasási teszt:** csak olvas, csatolt köteten is futhat.
- **Írási / frissítési teszt (refresh):** blokkonként olvas → visszaír, ezzel a függőben lévő
  szektorokat a lemez áthelyezi (HD Sentinel „repair”). Csak nem csatolt lemezen/partíción!
- **Javítás:** csak a hibás blokkok újraírása (nullákkal), előtte explicit figyelmeztetéssel
  (adatvesztés az érintett blokkokban).
- Linux: `O_RDWR` a blokk-eszközre emelt jogú helperben; Windows: `\\.\PhysicalDriveN`
  `FSCTL_LOCK_VOLUME` + `FSCTL_DISMOUNT_VOLUME` után nyers olvasás/írás, `FlushFileBuffers`.

## Csomagolás

```bash
# 1) önálló bundle (PySide6 beépítve) – Linux és Windows
.venv/bin/pyinstaller --noconfirm --clean packaging/pyinstaller/korong.spec

# 2) .deb a bundle-ből (dpkg nélkül is működik, tiszta Python ar-író)
.venv/bin/python packaging/make_deb.py      # → dist/korong_0.1.0_amd64.deb
```

- `packaging/linux/`: `.desktop`, AppStream `metainfo.xml`, SVG ikon
- `packaging/debian/`: natív Debian csomagolás (debhelper + pybuild, disztribúciós PySide6-tal)
- `packaging/aur/PKGBUILD`: Arch/Manjaro AUR
- `packaging/pyinstaller/korong.spec`: PyInstaller (Windowson `uac_admin=True`)

**Linux Mint 22 / Ubuntu 24.04 figyelem:** ott nincs `python3-pyside6` csomag, ezért a
disztribúciós függőséges .deb nem települ; a PySide6-ot tartalmazó önálló .deb
(`packaging/make_deb.py`) vagy AppImage a járható út. A `../debian/` csomagolás Debian
sid / Ubuntu 26.04+ célra való.

**Flathub:** SMART-hez és nyers blokk-íráshoz root helper kell, ami Flatpak sandboxban nem
megoldható tisztán → Flathubra csak korlátozott (hőmérséklet/sysfs) változat való; a
teljes funkcionalitású út .deb / PPA / AppImage / AUR.

## Windows

- `smartctl.exe` a smartmontools Windows buildből (a PyInstaller bundle mellé csomagolható,
  vagy a `C:\Program Files\smartmontools\bin\smartctl.exe`-t használja a `find_smartctl()`).
- NVMe: Windows 10 `stornvme.sys` passthrough **admin nélkül** is olvas információt;
  önteszt indításához és ATA/USB SMART-hoz admin kell → a spec `uac_admin=True`.
- Nyers szektorszintű műveletekhez **nem kell ext4/f2fs driver**: a lemezmonitor a fizikai
  eszközt (`\\.\PhysicalDriveN`) címezi, fájlrendszertől függetlenül. Fájlrendszer-driver
  csak a partíciók böngészéséhez/mountolásához kellene (ext4: pl. WSL2 vagy harmadik féltől
  származó driver; f2fs: nincs érett Windows támogatás).

## Tesztek

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v   # 16 egységteszt
PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python tools/ui_smoke.py
PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python tools/shot.py out.png
```

## Ismert korlátok (0.1.0)

- USB-híd típusok (`-d sat`, `usbjmicron`, `snt*`) kézi felülbírálata még nincs a UI-ban.
- Az önteszt százalékos készültségét a `smartctl -j` nem adja minden lemeznél → határozatlan
  folyamatjelző.
- Történelmi adat, riasztási csatorna (e-mail/Telegram), szerver-kliens még nincs.
- Az ATA SMART kiolvasás függ a `pkexec` működésétől (egyes disztribúciókon polkit szabály kell).

![Korong képernyőkép](docs/screenshot.png)
