# REA Brief — full RE of the nüvi 24x5/25x5 firmware corpus

Mission: complete RE of the GarminOS image (`fw_all.bin`, ~49.4 MB, ARM32 LE + Thumb, ThreadX-style RTOS)
using the [REA toolchain](https://github.com/morluto/rea) (MCP: Binwalk/Unblob → Ghidra/IDA handoffs).

## Update 2026-12-31 — read `STATUS.md` before this file

The corpus situation changed and two traps below cost real time in the first wave:

- **The 14-version corpus is gone** from every host. **8.30 is re-fetched and verified**
  (`refs/firmware/nuvi830.gcd`, sha256 `0cd5f029712b0fcf…`, extracted streams alongside it).
  Re-hydration of the older versions is **blocked on egress** from yeti.
- **Strings are mostly UTF-16LE.** An ASCII `strings|grep` returns zero hits for real symbols
  (this produced a false "DeviceConfig does not exist" conclusion). Use
  `refs/analysis/fw_all_830.strings.tsv` (178K entries) or `refs/tools/fw_index.py`.
- **PC-relative xref index already exists**: `refs/analysis/fw_all_830.pcrel_sites.tsv`
  (1.34M sites) plus `refs/tools/fw_xref.py`. Start there, not from a fresh scanner.
- **No `capstone`, no `pip`, no Ghidra on yeti.** The working recipe is
  `llvm-objcopy -I binary -O elf32-littlearm` then `llvm-objdump --triple=thumbv7`.
  Ghidra exists only on fx505 (`~/garminageddon-tools/`).
- **REA itself is not yet useful here** — it wants Ghidra/Java. See
  `findings/2026-12-30-rea-infra.md`.
- **Already solved, do not re-derive:** GCD container + builder (F2b), bootloader and update
  gates (F4/F4b), flash delivery on hardware (T2), dashboards `gir` + GUI XML + tooling
  (F11/F14), map `.sum` (F13), GML/HTML engine and Help index (rea02/rea08), splash/wallpaper
  (rea04), screenshots (rea05), DeviceConfig semantics (rea03), Smartphone Link transport (rea07),
  FMI is dock-gated (rea01).

## What's already known (do NOT re-derive — see findings/)

- **GCD container**: fully solved (u16 ID + u16 len records; CheckPoint = additive byte-sum
  incl. 8-B header; 4×FF trailer rule; HWID gate 1371). Tool: `refs/tools/gcd_tool.py`.
- **Bootloader** (`boot.bin`, 772,408 B, base 0x0): verifier FUN_00000814, trailer check
  FUN_000007cc, apply flow (erase region 14 → deXOR → write), no crypto anywhere.
- **Update trigger is EVENT-driven** (USB session / volume events), not boot-time (F4b).
- fw_all contains: embedded DSKIMG basemap (~0xAEA84E in 8.20), resource-type string tables
  ("GARMIN BITMAP 01"/"GBITMAP"/"GDEMO") in boot.bin @0x50C98+0xA8D18.

## Open targets (priority order)

1. **Boot splash bitmap** — location + format of the power-on logo (Garmin Bitmap variant?
   raw framebuffer? RLE?). Key question for the custom-splash patch.
2. **sys_log1.bin format** (2 MB binary RAM/log dump) — structure for live triage.
3. **GCD record 0x0510 ("logo")** — preboot handler: destination flash address for logos.
4. **File parser functions** (GPX/JPEG/.vpm) — entry points for the fuzz harness feedback loop.
5. **ASR engine** (.System/ASR ~930 MB acoustic models) — format + patchability.
6. **Protobuf services** — fw_all embeds protobuf runtime; enumerate message schemas.

## Assets

- Firmware corpus (14 versions, per-version extracted boot.bin/fw_all.bin): sibling repo
  `garmin-firmware/` (private/Forgejo) — ask the operator for access.
- Working tools in `refs/tools/` (gcd_tool.py parse/roundtrip/bump-version/extract,
  verify_gcd.py, f4b_strrefs.py PC-relative xref scanner).
- The device is live and update-delivery is PROVEN end-to-end (see
  findings/2026-10-30-T2-flashback-test.md) — payload patches ship via GUPDATE.GCD.

## Ground rules

Owner's own device; lawful interoperability research. No redistribution of Garmin binaries.
