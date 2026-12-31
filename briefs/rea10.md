# REA toolchain + shared analysis base

Team: garminageddon-rea  ·  Seat: rea10  ·  Slug: rea-infra

## Scope

Infrastructure seat; the other nine depend on you.
1. Read `docs/REA-BRIEF.md` and the cloned REA at `~/repos/rea`. Assess honestly what REA needs
   (Ghidra/Java/MCP/binwalk) and what it can actually do against a 49 MB base-0 ARM image.
2. Produce `refs/tools/fw_index.py`: an index of every UTF-16 and ASCII string ≥6 chars in
   `fw_all.bin` with its file offset/VA, dumped to a greppable TSV under `refs/analysis/`
   (gitignored if large). Make it fast and re-runnable.
3. Produce `refs/tools/fw_xref.py`: given a VA, list candidate code references using the proven
   ADR/ADDW/SUBW PC-relative technique from `f4b_strrefs.py`, plus literal-pool hits.
4. Document in `findings/2026-12-30-rea-infra.md` how the other seats should use them, and
   whether the 14-version corpus can be re-hydrated (Wayback of gawisp.com/perry/nuvi, per
   `findings/2026-10-30-F1-firmware-hunt.md`). Do not download more than ~200 MB.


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

ONE file: `findings/2026-12-30-rea-infra.md`, following `findings/TEMPLATE.md`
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
