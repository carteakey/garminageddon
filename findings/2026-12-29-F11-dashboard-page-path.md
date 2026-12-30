# 2026-12-29 — F11: the custom-page path is a data file, not firmware (`gir` / DSHBv1)

**Task:** F11 (new) — "what is the minimum work to get a custom page inside the UI?"
**Agent/Run:** agent run 2026-12-29 (device attached to yeti-cachy, USB port 1-9)
**Status:** done (static analysis complete on all 7 shipped dashboards) — one empirical
test outstanding (does the device enforce the `0x10` header word?)

## Headline

The nüvi 2595 renders its **dashboard pages from `.dshb` files on the FAT32 volume**
(`/Dashboards/*.dshb`), declared by the device itself as `DSHBv1` in `GarminDevice.xml`.
Each file is a `gir\0` container holding **Garmin GUI XML** plus PNGs. Consequences:

- A custom page needs **no firmware patch, no GCD, no flash, no bootloader work**.
- The page layout is **readable, self-describing XML** with a documented `version` /
  `software_version` scheme and a `DashboardSchema.xsd` reference.
- The whole T2 flash chain (proven 2026-10-30) is **not needed** for this goal.

## What a page is, concretely

`GarminDevice.xml` (device-attested, not forum lore):

```xml
<DataType><Name>Dashboards</Name>
  <Specification><Identifier>DSHBv1</Identifier></Specification>
  <Location><Path>Dashboards</Path><FileExtension>dshb</FileExtension></Location>
  <TransferDirection>InputOutput</TransferDirection></DataType>
```

`/Dashboards/` exists on the volume and ships **7 dashboards** (hashes below), matching the
`006-D3351-xx` UpdateFile part numbers already listed in the manifest.

Every file is a `gir\0` container — **not** the `GARMIN` GCD container (a distinct format,
which is why `unpack_garmin.py` / `gcd_tool.py` do not apply).

### GIR header (little-endian, verified across all 7 files)

| Offset | Value | Meaning |
|---|---|---|
| `0x00` | `"gir\0"` | magic |
| `0x04` | `0` | version/flags |
| `0x08` | `0x14` (20) | header length |
| `0x0C` | `0x09006C70` | **constant** across all 7 files |
| `0x10` | varies | **unknown** — checksum/id candidate (see open questions) |
| `0x14` | file size | **verified 7/7** (`0x89c7` = 35271 = Digi) |
| `0x18` | `0x3C` | offset of first chunk |
| `0x1C` | e.g. `0x8E8` | offset of XML blob (confirmed: XML starts exactly here) |
| `0x20`,`0x24`,`0x28`,`0x2C` | `0x3C`,`0x58`,`0x74`,`0x90` | the four chunk offsets |
| `0x30` | e.g. `10` | **PNG count, verified** (Digi has 10 PNG signatures) |
| `0x34` | `0` | — |
| `0x38` | e.g. `0x130` | image-table offset |

Four 28-byte chunk entries follow at `0x3C`: **`girimg`**, **`girclr`**, **`girfnt`**,
**`girblob`** — each `tag(6) | u32 0x1C | u32 <offset/count>`. Then the image table,
then the XML blob, then the PNGs (first PNG at `0x4763` in Digi, file ends with PNG `IEND`).

Everything is an offset/size table, so repacking is arithmetic — the same shape of problem
as F2b, minus the crypto.

### The XML layout (the interesting part)

`GarminDigi_480x272.dshb` carries a **348-line, 15,995 B** XML dashboard:

```xml
<Dashboard xsi:noNamespaceSchemaLocation="DashboardSchema.xsd"
           id="Digi" part_number="006-D3351-03"
           software_version="1.4" version="1.5"
           screen_width="480" screen_height="272">
  <DashboardColors>  <ColorHandle id="DigiGreenId"> <DayColor r g b a/> <NightColor/> ...
  <DashboardStyles>  <DashboardStyle name="FONT_GARMIN_DIGI_DATA" ... />
  <DigitalComponent id="FirstComponent" action="customize">
      <Meta><LandscapeRect x y w h/><PortraitRect .../></Meta>
      <BackgroundDisplay><LandscapeImage normal/depressed/highlight/disabled
                          tiling_method="expand_horiz"/> ...
      <TitleDisplay style_id="TitleStyleId"> ...
      <DataDisplay default_mode="time" default_route_mode="dest_dist"
                   style_id="DataStyleId"> ...
```

Element vocabulary observed across the corpus: `Meta`, `LandscapeRect`/`PortraitRect`
(**portrait and landscape are both supported**), `LandscapeImage`/`PortraitImage`
(4-state: normal/depressed/highlight/disabled, `tiling_method`), `BackgroundDisplay`,
`ForegroundDisplay`, `ImageComponent`, `DigitalComponent` (19×), `DataDisplay` (19×),
`TitleDisplay` (16×), `LocaleSpeedLimitDisplay` (14×), `DashboardStyle`, `ColorHandle`.

Data binding is by **enumerated token**, e.g. `default_mode="time"`,
`default_route_mode="dest_dist"`, plus `default_mode`/`default_route_mode` and `locale`.
`action="customize"` is the hook the UI uses for tap-to-change: that explains
`dashboards.db`'s `Component(component_name, is_routing, component_type, usage_mode)` —
it records the **user's chosen field per component**, not the installed dashboard list.
The `Dashboard`/`CURRENT_DASH` rows track the active page only, which is why 7 installed
files coexist with a single `GARMIN_DEFAULT` row ⇒ the folder is scanned, not registered.

## What was done

1. Device finally enumerated on **yeti-cachy** `1-9` (fx505 attempts browned out — see F12 note).
2. Read-only mount (`udisksctl mount -o ro`), copied `/Dashboards`, `.System/SQLite`,
   `.System/splash.bmp`, `.System/ExtData` listing, `GarminDevice.xml`, root/`.System` listings.
3. Wrote `refs/tools/probe_dashboards.py` — one command against a mount or a copy:
   magic test, chunk walk, PNG/XML detection, `dashboards.db` dump. Read-only by design.
4. Analysed all 7 dashboards: magic, header table, chunk tags, XML extraction, element
   inventory, PNG counts, file-size field verification.

## Artifacts

| File | sha256 | Note |
|---|---|---|
| `GarminAsym_480x272.dshb` | `4ea384fbb71d4c1fad75a3ba6bbcb659c097a2c41e5d655983a3632840a9c256` | 74058 B, 12 PNG, Asym |
| `GarminCycle_480x272.dshb` | `3b11e31a2df9acd7a258b281ad3ce36169947d504a1445c52b6e4ae007a8c18e` | 40114 B |
| `GarminDigi_480x272.dshb` | `238503129478bbd9bfe19243e9f7b69cd2ec4b811cc79873f07c1ea8693450d5` | 35271 B, 10 PNG, XML 15,995 B |
| `GarminGlass_480x272.dshb` | `b3687f3ebed472d9178e90f25e4f8d347daaaba06256b13a1605079ac29307d3` | 38125 B |
| `GarminMuscle_480x272.dshb` | `58ec81caf3d0ef86e350dedaecba4df9b6fc2c4615aa548a66ca0b502d421555` | 123375 B, 20 PNG |
| `GarminNavigon_480x272.dshb` | `b72ae1caeac94f9a6ec69afee9aed478cb13198619e692e791d961e65971e0a4` | 31582 B |
| `GarminTiles_480x272.dshb` | `43b084f22024c7c2bcd40d89ee473bee3926a4a1a6e8da018d33713c16744a74` | 157878 B |
| `.System/splash.bmp` | `2ffe29adc4c8d9e5a254c5046438f2cf76dc78c5abafde96aa504c6863a992ff` | 480×272 24-bit BMP — **custom trefoil already installed** |
| `.System/SQLite/dashboards.db` | `d4e57b2bc7d4fe0de7aa1cc6d550e9c3b9958464cac2a23c1e37155b1c58d8ab` | 1 Dashboard row, 0 Component rows |

Fetch command used: `udisksctl mount -b /dev/sda -o ro` → `/run/media/kchauhan/GARMIN`.

## Bonus finding — the boot splash is a user file

`.System/splash.bmp` is a **plain 24-bit 480×272 BMP on the FAT32 volume** and it already
contains the Garminageddon trefoil. That demotes REA-brief target #1 ("boot splash bitmap —
location + format?") from a firmware-RE item to a **file replacement**: art is settable
without touching flash. The `GarminOS`-side loader that reads it is worth confirming
(whether it is read at every boot or only after an update), but no disassembly is needed to
change the picture.

Also noted: `.System/ExtData/` holds 7 `006-D0952-0X.bin` blobs (42 KB–8 MB) — unexamined.

## Minimum work for a custom page (the actual answer)

| Phase | Work | Est. |
|---|---|---|
| 0. Empirical gate | Byte-length-preserving XML edit (e.g. `red="112"`→`red="255"` in `DigiGreenId`), save as `MyDigi_480x272.dshb`, reboot, pick it in Settings → Dashboard. Settles whether `0x10` is enforced | **15 min** |
| 1. `gir_tool.py` | unpack/repack with round-trip byte-identical proof against all 7 samples (same method that closed F2b) | 1–2 h |
| 2. Author | copy a shipped dashboard, edit rects/components/styles in the XML, swap/add PNGs | 1–2 h |
| 3. Deploy | drop in `/Dashboards`, reboot, select. Rollback = delete file | 15 min |

Total to a first genuinely custom page: **half a day**, zero flash writes, fully reversible.
If phase 0 succeeds, phases 1–2 can even be done as text edits with no tool at all.

## Open questions / handoff

1. **`0x10` header word** — checksum or id? Not crc32/adler32/additive-sum over the obvious
   ranges (tested). Candidates: a range-limited CRC, a per-chunk scheme, or a random id that
   is never verified. Phase 0 above answers it empirically in one reboot; a brute-force over
   ranges × algorithms against the 7 samples is the offline equivalent.
2. **Folder scan vs registration** — 7 files + 1 `GARMIN_DEFAULT` row implies scan. Confirm
   that a new filename appears in the UI without touching `dashboards.db`.
3. **Name handling** — does the device key on the filename, the XML `id`, or `part_number`?
   Phase 0 keeps all three but the filename; a follow-up should vary each.
4. **Data-field vocabulary** — `default_mode`/`default_route_mode` tokens are only partly
   sampled (`time`, `dest_dist`). Full enumeration = grep the firmware corpus (needs the
   re-fetch) or just read them off the tap-to-change menu on device.
5. `girclr`/`girfnt`/`girblob` chunk payload semantics are unread; only their offsets are known.

## F11b test deployed (2026-12-29 23:08, owner-approved device write)

`/Dashboards/MyDigi_480x272.dshb` written, sha256
`ae387c504d8d5994ff29801423f90078609a2797b8fb600fd696c92cd3989861`, 35,271 B — identical
length to `GarminDigi_480x272.dshb`, exactly 6 bytes changed: `red="112"` → `red="255"` in
both `DayColor` and `NightColor` of `ColorHandle DigiGreenId` (green → red). Nothing else
touched, so every offset/size field in the GIR header stays valid. Host/device hashes match,
volume unmounted cleanly, all 7 Garmin originals untouched.

**Verification (owner, after reboot):** Settings → Dashboard should now offer a second
"Digi"-named entry.

- digits render **red** ⇒ the `0x10` header word is not enforced; the page format is open to
  plain text edits and phases 1–2 of the plan collapse to a text editor.
- renders **green** ⇒ the file loaded but our colour did not take (cached/other source).
- entry **absent / falls back to default** ⇒ `0x10` is likely enforced; build `gir_tool.py`
  to recompute it against the 7 samples.

Rollback: delete the file. No flash was written; the boot chain is untouched.

Ops note for future sessions: unmount the volume cleanly. An open file on a stale mount
(Gwenview holding `Pictures/Image 9.jpg`) pins the FAT superblock and every later mount
fails with `already mounted or mount point busy` even though `/proc/mounts` is empty.

## Correction (2026-12-29, F14 — after `gir_tool.py`)

The XML extent quoted above as 32,917 B / 429 lines was **wrong**: it ran from `<?xml` to the
last `>` in the file, which crosses into the PNG region. The true XML runs from `xml_off`
(0x8E8) to the first PNG (0x4763) = **15,995 B / 348 lines**. The element inventory and token
vocabulary in this finding were taken from that text and still stand.

`refs/tools/gir_tool.py` now models every byte of the container: `regions` tiles all 8
dashboards with no gap, and `verify` passes on all 8. The `0x10` header word is **not** a
crc32/adler32/byte-sum/u32-sum/md5/sha1 over the header, chunk table, dir, XML, PNGs or whole
file, and it is unchanged by a 6-byte XML edit — so it is an id (not a checksum), pending the
F11b device result.
