# ☢️ Operation GARMINAGEDDON

> Giving a 2012 Garmin nüvi 2595 both a new life (weather station / RPi kiosk) and a second career as an exploit-mining target.
> Motto: *It's not obsolete, it's vintage attack surface.*

## Mission

1. **New life:** OSM maps installed (done), weather-station kiosk mode (planned), RPi-in-the-shell gut job (optional phase 2).
2. **The quest:** full firmware recon → RE → exploitation of GarminOS, prioritizing **no-solder vectors** (USB protocol, mass-storage file parsers, Bluetooth). Hardware phase (UART/JTAG) only when software vectors are exhausted or need it.

## Status board

**Live state lives in [`STATUS.md`](STATUS.md) — that file wins over anything here.**
Wave history: [`docs/WAVE-2026-12-31.md`](docs/WAVE-2026-12-31.md) (10 seats, closed).

| Track | Status |
|---|---|
| Device identity, filesystem recon, map `.sum` scheme | ✅ done (F13) |
| GCD container format + builder | ✅ solved, byte-identical rebuild (F2b) |
| Custom firmware delivery on hardware | ✅ proven end-to-end (T2 flashback) |
| Bootloader RE, update trigger, gates | ✅ done (F4, F4b) |
| **Dashboard pages = data files** (`gir` + GUI XML) | ✅ solved + tooling (F11, F14) — *device verification pending* |
| Full device backup | ✅ verified four ways (F13) |
| GML/HTML engine + Help index | ✅ mapped (rea02, rea08) — *custom page unproven on device* |
| splash / wallpaper render path | ✅ BMP 24-bpp, read by the GUI (rea04) |
| DeviceConfig flags, screenshots, weather, FMI | ✅ mapped (rea03, rea05, rea07, rea01) |
| **Custom `.htm` help page on device** | 🔄 tool ready, **blocked: device unplugged** |
| Smartphone Link (CSM/PL2) live-data protocol | ⬜ open — the only live-data route |
| `dshb` runtime loader / `GUPDATE.zip` exec chain | ⬜ **unresearched** (seat persistence failure, STATUS §7) |
| 14-version firmware corpus | ⬜ 8.30 re-verified; rest blocked on egress |
| Parser fuzzing loop / BT fuzzing / UART+JTAG | ⬜ pending, need device sessions |

## Agent briefing — READ THIS FIRST

- `STATUS.md` — **single source of truth for current state**: what is proven, what is
  open, what is blocked and on whom, where every artifact lives, and the operational
  gotchas (brownout, FAT `EBUSY`, UTF-16 strings, no capstone/Ghidra on yeti). Read it first.
- `01-DOSSIER.md` — device identity, state, all identifiers. Everything you cite should match this.
- `02-RECON.md` — findings so far (filesystem, logs, blobs). Don't re-discover what's here.
- `03-ATTACK-SURFACE.md` — ranked vectors + what each needs.
- `04-ROADMAP.md` — open work items. Claim one, say so in your findings file.
- `findings/` — **agents append one file per task**: `YYYY-MM-DD-<topic>.md`. Use `findings/TEMPLATE.md`.
- `refs/` — links, downloaded artifacts, source material.

### Ground rules

1. **The device is read-only by default.** Mount ro. Never write/flash to the nüvi without the user's explicit approval for that exact action.
2. **Record hashes** for every artifact downloaded or copied (md5/sha256).
3. **Cite paths** — device paths as `/run/media/.../GARMIN/...`, host paths absolute.
4. This is the user's own device; RE/attack work is authorized. No third-party targets.
5. Battery warning: 14-year-old pack, deep-discharged since 2021. Do not leave device powered unattended; check for swelling before ANY case opening.
