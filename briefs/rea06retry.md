# DASHBOARD / gir (`dshb`) runtime in fw_all

Team: garminageddon-rea  ·  Seat: rea06  ·  Slug: dshb-runtime

## Scope

`refs/tools/gir_tool.py` and `findings/2026-12-29-F11-*` document the `gir` container (magic
`gir\0`, chunks girimg/girclr/girfnt/girblob, GUI XML, PNGs) and the unknown u32 at header
offset 0x10, which is not any common checksum. Find the loader: where `0:/Dashboards/*.dshb` is
scanned, where the container is parsed, whether `0x10` is validated at all, and how
`dashboards.db` `Component`/`CURRENT_DASH` rows interact with the XML `DigitalComponent`
`action="customize"` slots. This decides whether dashboards can be authored freely.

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

ONE file: `findings/2026-12-30-dshb-runtime.md`, following `findings/TEMPLATE.md`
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

## RETRY NOTICE — read this first

Your previous turn on this task completed **without writing a findings file and with an empty
result body**, so the work was lost. Do not repeat that.

1. The FIRST thing you do is create `findings/2026-12-30-<slug>.md` with the TEMPLATE headings,
   even if every section is still "pending".
2. Work in slices and append to that file as you go, so an interruption loses nothing.
3. Your final action before reporting must be a `git add` + `git commit` of that file (local
   only — do not push) and a `done` report that names the file, the commit SHA and what is
   still unproven.
