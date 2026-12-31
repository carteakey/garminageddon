# STATUS — single source of truth

Last updated 2026-12-31, after the first REA wave (10 parallel seats) and the F11/F13/F14 line.
**The wave is closed and all seats are stopped** — operational record in
[`docs/WAVE-2026-12-31.md`](docs/WAVE-2026-12-31.md). Nothing is running; no work is in flight.
This file supersedes the status board in `README.md` and the "current focus" claims in
`03-ATTACK-SURFACE.md` and `docs/REA-BRIEF.md`. If they disagree with this file, this file wins.

**Read this first, then `01-DOSSIER.md`.** Prior findings are in `findings/` and are cited by
tag (F1, F2b, F4, F4b, F11, F13, F14, rea01…).

---

## 1. The device, right now

| | |
|---|---|
| Model | Garmin nüvi 2595 (2012), 480×272 resistive, BT handsfree, FM traffic |
| Software part | `006-B1371-00`, HWID **1371** |
| **Running firmware** | **8.20** (device has never been updated in this project) |
| Firmware in hand | **8.30** `nuvi24x5and25x5_GCDFile__830.gcd`, 50,201,232 B, sha256 `0cd5f029712b0fcf…e3017` — hashes identical to the copy F1 recorded 2026-10-30 |
| Serial / iSerial | `0000e7436c43` (`<UNIT_ID>` redacted in the dossier) |
| OS | GarminOS — proprietary RTOS, ARM32 LE + Thumb, linked at **base 0** (so VA == file offset) |
| Networking | **None.** No Wi-Fi, no Ethernet, no IP stack. The manifest declares zero network data types. USB is mass-storage only (F3) |
| Battery | 14 years old, deep-discharged since 2021. **Browns out on laptop-port current** |
| State | **Currently unplugged** from the host |
| **Non-stock file on the device** | `/Dashboards/MyDigi_480x272.dshb` — the F11b probe (6 bytes differ from `GarminDigi`). Deleting it restores a factory set; the pristine copy is in the backup |

---

## 2. What is proven (with evidence)

| # | Result | Evidence |
|---|---|---|
| 1 | **GCD container solved** — records framed `u16 id \| u16 len`, CheckPoint = additive byte-sum incl. 8-byte header, HWID gate, `END`. Our builder reproduces Garmin's own 8.20 file **byte-for-byte** | F2b, `refs/tools/gcd_tool.py` |
| 2 | **Custom firmware delivery proven on hardware** — a v900-claimed GCD was accepted, the preboot erased region 14, wrote it, consumed the file, and booted normally | T2 flashback test |
| 3 | **Bootloader RE'd** — verifier `FUN_00000814`, 4×FF tail check, no cryptography anywhere; only 4 bytes past `END` are inspected | F4 |
| 4 | **The GUPDATE scan is event-driven, not boot-time** — a plain power cycle never fires it; there is **no version comparison** in the apply path | F4b |
| 5 | **Dashboard pages are data files** — `/Dashboards/*.dshb` are `gir\0` containers of Garmin GUI XML + PNGs; the device declares the format as `DSHBv1` and scans the folder | F11 |
| 6 | **Dashboard tooling works** — `gir_tool.py` accounts for every byte of all 8 files, and a length-preserving PNG swap + XML recolour are proven | F14, `refs/tools/gir_tool.py` |
| 7 | **Map integrity oracle** — `.System/*.sum` = additive byte-sum, stored big-endian. All 3 maps verify | F13, §6 of `02-RECON.md` |
| 8 | **Full device backup taken and verified four ways** (manifest, rsync dry-run, sha256 spot checks, map `.sum`) | F13, backup `VERIFICATION.txt` |
| 9 | **The device has a real markup engine** — Garmin "GML": `gml/html/head/body/h1–h6/img/a/table/font/td` + entities; 251 shipped help pages prove `p/li/a/b/ol` render | rea08 |
| 10 | **Help is an index of shortcut ids → files** — `/Help/HelpDefTable.xml`, 22 shortcuts, over 8,785 `.htm` in 35 locales | rea02 |
| 11 | **Splash/wallpaper are plain BMPs read by the GUI**, not the bootloader; format is 24-bpp BI_RGB 480×272 | rea04 |
| 12 | **Screenshots are written as PNG to volume 1** (`1:/Garmin/Screenshot/`) — volume 1 is the SD card, which is absent on this unit | rea05 |
| 13 | **DeviceConfig is 48 UTF-16LE path strings with file-presence semantics**, 13/13 verified against the device's own generated diagnostics page | rea03 |
| 14 | **The live data transport is Smartphone Link (CSM/PL2) over Bluetooth SPP** — not FM/RDS | rea07 |

### The one-line summary

A **custom page needs no firmware change** (dashboard `.dshb`, or a `.htm` in `/Help/`), and
**live data cannot come from the device's own networking** because it has none — it must arrive
over Bluetooth (Smartphone Link) or be staged on the FAT volume.

---

## 3. Open, ranked by value

| Rank | Item | State |
|---|---|---|
| 1 | **Prove a custom `.htm` renders** — `/Help/American_English/radpage.htm` + repoint `HELP_SHORTCUT_DISPLAY` and `..._ABOUT_DEVICE` | **Tool ready and tested offline; waiting for the device to be plugged in.** `refs/tools/help_page_test.py --check / --apply / --revert` (rea02 + rea08) |
| 2 | **Smartphone Link (CSM/PL2) protocol grammar over BT SPP** | Not started. This is the only route to genuinely live data. rea07 identified the transport and the UI, not the wire format |
| 3 | **`dshb` runtime loader** — where `/Dashboards/*.dshb` is parsed, whether the `0x10` header word is validated at all | **Unpublished** — seat rea06 was dispatched twice and produced no findings either time (§7) |
| 4 | **`GUPDATE.zip` → exec chain** — the remaining gates between a patched `fw_all` and our code | **Unpublished** — seat rea09, same double failure |
| 5 | **Screenshot enable gate + filename counter** | Writer solved, gate open (rea05). Needs an SD card inserted (behind the battery cover) |
| 6 | **14-version firmware corpus** | Lost with the old checkout; 8.30 re-fetched and verified. Re-hydration **blocked on egress** from this host (rea10) |
| 7 | **Parser fuzzing loop** (GPX/JPEG/vpm) | Kit built 2026-10-30, never run — needs a device session |

---

## 4. Blocked, and on whom

| Blocker | Owner | Unblocks |
|---|---|---|
| **Device is unplugged** | user | every device write: the `/Help` page test, the F11b dashboard verification, screenshot captures |
| **Forgejo access** (repo URL or token) | user | the 14-version corpus. The instance answers on `:3100` but `repos/search` returns 0 hits without auth |
| **SD card** | user (case must be opened; battery out first — swelling risk) | screenshot oracle, SD-based updates |
| **Battery / powered USB hub** | user | sustained USB sessions without a brownout |

---

## 5. Where everything lives

| What | Path |
|---|---|
| This repo (working checkout) | `~/repos/garminageddon` on **yeti-cachy** |
| Firmware, gcd + extracted streams | `refs/firmware/` (gitignored, 144 MB) |
| String + xref indexes | `refs/analysis/` (gitignored, 72 MB: 178K strings, 1.34M PC-relative sites) |
| Verified device backup | `/mnt/media/garminageddon-backups/2026-12-29/` (4.9 GB + `MANIFEST.md` + `VERIFICATION.txt`) |
| Device tooling | `refs/tools/`: `gcd_tool.py`, `gir_tool.py`, `help_page_test.py`, `fw_index.py`, `fw_xref.py`, `screenshot_watch.py`, `f4b_strrefs.py` |
| REA toolchain | `~/repos/rea` (morluto/rea, HEAD `ec47190`) — **not yet useful**: it wants Ghidra/Java, and neither is installed on yeti |
| Orcherd team | `garminageddon-rea` (`team-452562aed0c4`), briefs in `briefs/` |
| Ghidra (if needed) | **fx505** only, `~/garminageddon-tools/ghidra_11.4.2_PUBLIC` + JDK 21 |

---

## 6. Operational gotchas — read before touching hardware

1. **Brownout is the normal failure.** The unit enumerates as `091e:455b` (preboot, real strings) for a few seconds, then `091e:255b` (GarminOS) — and can drop mid-copy. Use a charged pack or a powered hub for sustained sessions. `rsync --partial` and retries are the answer.
2. **A stale open file pins the FAT superblock.** If a file manager or image viewer still holds a file, every later mount fails with `already mounted or mount point busy` while `/proc/mounts` looks empty. Close the viewer; then mount.
3. **Strings in the image are mostly UTF-16LE.** A naive ASCII `strings | grep` finds **nothing** — this produced a false negative in the first DeviceConfig pass. Use `refs/analysis/fw_all_830.strings.tsv` or decode UTF-16.
4. **There is no `capstone`, no `pip`, and no Ghidra on yeti.** The working recipe the seats used: `llvm-objcopy -I binary -O elf32-littlearm` then `llvm-objdump --triple=thumbv7` with target resolution.
5. **`git add -A` is dangerous here.** `refs/firmware/` (144 MB) and `refs/analysis/` (72 MB) are gitignored as of `4df71fc`; keep it that way.
6. **Never leave the device powered and unattended** (battery age), and mount read-only for analysis.

---

## 7. Known failure: seat persistence

Seats `rea06` (dshb runtime) and `rea09` (update→exec) each completed **twice** with an **empty
result body**, **no findings file, and no commit** — four rounds, zero durable output. The retry
carried an explicit RETRY NOTICE instructing them to create the findings file first and commit
before reporting; it changed nothing.

Treat both topics as **unresearched**, not as "done". If they are needed, do them inline rather
than via a seat, or dispatch with a mandatory-verification gate that fails the task when
`findings/<slug>.md` does not exist. Full timeline and per-seat outcome table:
[`docs/WAVE-2026-12-31.md`](docs/WAVE-2026-12-31.md).

The other eight seats all produced committed findings, so this is not a systemic Orcherd failure
— it is specific to those two briefs.

---

## 8. Next actions, in order

1. **Plug the nüvi in** → `python3 refs/tools/help_page_test.py --check` then `--apply`, reboot,
   open **Settings → Display → Help**. This is the cheapest, highest-information action available.
2. Verify the F11b dashboard test while the device is attached (second "Digi" entry; are the
   digits red or green?).
3. Start the **Smartphone Link / CSM-PL2** wire-protocol work — the only path to live data.
4. Decide whether the dshb runtime and the exec chain get done inline rather than by seat.
