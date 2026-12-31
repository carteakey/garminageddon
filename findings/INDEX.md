# Findings index

One file per task, newest last. Generated from each file's first heading; the canonical
state of the project is [`../STATUS.md`](../STATUS.md).

| Date | File | Subject |
|---|---|---|
| 2026-10-30 | [`2026-10-30-F1-firmware-hunt.md`](2026-10-30-F1-firmware-hunt.md) | F1: Official firmware hunt — COMPLETE (14/14 versions secured) |
| 2026-10-30 | [`2026-10-30-F2-gcd-unpacker.md`](2026-10-30-F2-gcd-unpacker.md) | F2: GARMIN (GCD) container unpacked |
| 2026-10-30 | [`2026-10-30-F2b-gcd-format-solved.md`](2026-10-30-F2b-gcd-format-solved.md) | F2b: GCD format SOLVED (parser + builder proven) |
| 2026-10-30 | [`2026-10-30-F3-usb-protocol.md`](2026-10-30-F3-usb-protocol.md) | F3: Garmin USB protocol dossier + mode-switch verdict |
| 2026-10-30 | [`2026-10-30-F4-bootloader-re.md`](2026-10-30-F4-bootloader-re.md) | F4: Bootloader RE — GCD verification flow fully mapped, TRAILER VERDICT: only 4×FF checked, 256 B ignored |
| 2026-10-30 | [`2026-10-30-F4b-update-gate.md`](2026-10-30-F4b-update-gate.md) | F4b: The GUPDATE.GCD gate in GarminOS — scan is EVENT-driven (volume/media events), no version gate exists; why the device ignores the file at plain boot |
| 2026-10-30 | [`2026-10-30-F5-fuzz-kit.md`](2026-10-30-F5-fuzz-kit.md) | F5: parser-fuzzing toolkit (T1 vector) — offline-ready kit |
| 2026-10-30 | [`2026-10-30-F6-map-subfiles.md`](2026-10-30-F6-map-subfiles.md) | Map format recon: IMG subfile tables + .gma license blob |
| 2026-10-30 | [`2026-10-30-T2-flashback-test.md`](2026-10-30-T2-flashback-test.md) | T2 flash-back test: INJECTED, awaiting device apply |
| 2026-12-29 | [`2026-12-29-F11-dashboard-page-path.md`](2026-12-29-F11-dashboard-page-path.md) | F11: the custom-page path is a data file, not firmware (`gir` / DSHBv1) |
| 2026-12-30 | [`2026-12-30-deviceconfig-flags.md`](2026-12-30-deviceconfig-flags.md) | DeviceConfig feature-flag matrix |
| 2026-12-30 | [`2026-12-30-fmi-telematics.md`](2026-12-30-fmi-telematics.md) | FMI / ESLP fleet-telematics transport |
| 2026-12-30 | [`2026-12-30-html-renderer.md`](2026-12-30-html-renderer.md) | On-device HTML renderer: GarminOS ships a purpose-built GML/HTML mini-engine |
| 2026-12-30 | [`2026-12-30-rea-infra.md`](2026-12-30-rea-infra.md) | REA toolchain + shared analysis base (string index, xref, corpus status) |
| 2026-12-30 | [`2026-12-30-screenshot-oracle.md`](2026-12-30-screenshot-oracle.md) | Screenshot subsystem as a verification oracle |
| 2026-12-30 | [`2026-12-30-splash-wallpaper-render.md`](2026-12-30-splash-wallpaper-render.md) | Splash / wallpaper render path (file → pixels) |
| 2026-12-30 | [`2026-12-30-weather-subsystem.md`](2026-12-30-weather-subsystem.md) | Weather subsystem and its data path (nüvi 2595, fw 8.30) |
| 2026-12-30 | [`2026-12-30-xml-ui-surfaces.md`](2026-12-30-xml-ui-surfaces.md) | XML-driven UI surfaces: Help / Tutorials / RoadsideAssist / DeviceConfig |
