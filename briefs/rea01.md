# FMI / ESLP fleet-telematics transport

Team: garminageddon-rea  ·  Seat: rea01  ·  Slug: fmi-telematics

## Scope

Highest-value lead. The image contains `AT+ESLP`, `AT+ESLP=0`, `MAC: Mount Type - Smart FMI`,
`MAC: Mount Type - Smart FMI Dev`, `0:/POI//fmipoi.gpi`, `0:/POI//aobrd.bin`, plus Garmin fleet
strings. Determine whether this unit can be driven by an external device:
1. What is the ESLP/FMI handshake, and over which link (BT serial/SPP? USB? a "Smart FMI" dock)?
2. Which commands from the host cause **content to appear on screen** (text lines, POIs, icons),
   and which only read data out.
3. What enables it (a `DeviceConfig_*` flag? a dock detect? a menu item?).
4. Judge honestly whether a Tailscale-connected host could push live data this way.
Use `f4b_strrefs.py` on the UTF-16 strings to find the consuming code.

## Workspace & inputs (all read-only unless stated)

- **fw image**: `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin`
  (49,421,312 B, ARM32 LE + Thumb, linked at base 0, ThreadX-style RTOS "GarminOS")
- **bootloader**: `.../boot.bin_0x0008_deXORed.bin` (772,408 B, base 0) — already partly RE'd in
  `findings/2026-10-30-F4-bootloader-re.md`
- **.gcd**: `refs/firmware/nuvi830.gcd` (50,201,232 B, sha256 0cd5f029712b0fcf…)
- **live device backup** (read-only): `/mnt/media/garminageddon-backups/2026-12-29/device-root/`
  — full FAT32 volume incl. `.System/`, `/Dashboards/`, `GarminDevice.xml`, user data
- **prior findings**: read `01-DOSSIER.md`, `02-RECON.md`, `03-ATTACK-SURFACE.md`,
  `04-ROADMAP.md`, `docs/REA-BRIEF.md` and every file in `findings/` BEFORE starting. Do not
  re-derive what is already recorded; cite it.
- **toolchain**: `refs/tools/gcd_tool.py` (GCD parse/rebuild), `gir_tool.py` (dashboard `gir`
  containers), `f4b_strrefs.py` (ADR/ADDW PC-relative string xref scanner — this is the
  proven way to find code that references a string in this image), `parse_garmin_img.py`.
  `capstone` is NOT installed system-wide; use `pip install --user capstone` if you need it.
  Ghidra is NOT on this host (it is on fx505 under `~/garminageddon-tools/`); prefer
  capstone + targeted disassembly over a full 49 MB import.

## Deliverable

ONE file: `findings/2026-12-30-fmi-telematics.md`, following `findings/TEMPLATE.md`
(Task / What was done / Artifacts with sha256 / Results / Open questions).
Facts only, every claim tied to an offset, a string address or a command you ran.
Record the byte offset and the VA (VA == file offset, this image is base-0) for every hit.

## Constraints

- **Offline static analysis only.** Do NOT touch the physical device; it is attached to another
  host and may be absent. Do not attempt to mount or write it.
- Do not modify files outside your own findings file and any scripts you add under
  `refs/tools/` with a name unique to your task.
- **Branch/commit policy: do not push.** Make commits locally only if you must; the supervisor
  pushes. Never force-push, never touch another seat's files.
- Keep total work bounded: aim to finish within ~40 minutes of tool use. If you run out of
  budget, write what is verified and report partial.
