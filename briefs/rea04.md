# Splash / wallpaper render path

Team: garminageddon-rea  ·  Seat: rea04  ·  Slug: splash-wallpaper-render

## Scope

Trace the code that reads `0:/.System/splash.bmp`, `0:/.System/wallpaper.bmp`,
`0:/.System/oem_wallpaper.bmp` and `0:/.System/Attribution_Logos/`. The firmware also contains
`To change your splash screen, load a JPEG file to the internal memory or memory card.` and
`VERSPLSCRN Splash Screen Missing`, plus `PageStartupSplash` / `PageSplashScreenPreview`.
Answer: which decoder (BMP? JPEG?), exact accepted format/dimensions, when it is read (boot /
menu / wallpaper change), and where the decoded pixels go (framebuffer? UI widget?). This is
the proven file→pixels path and the foundation for any custom page.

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

ONE file: `findings/2026-12-30-splash-wallpaper-render.md`, following `findings/TEMPLATE.md`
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
