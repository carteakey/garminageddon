# 2026-12-30 — XML-driven UI surfaces: Help / Tutorials / RoadsideAssist / DeviceConfig

**Task:** rea02 — `xml-ui-surfaces` (F-pool: "XML-driven UI surfaces")
**Agent/Run:** seat rea02, vibe, team `garminageddon-rea`, 2026-12-30
**Status:** done (static, offline). Two of the four brief-named paths were wrong; corrected below.

## Headline

All four surfaces are **plain, uncompressed XML/CSS-free text files on the FAT32 volume**, and the
firmware carries an explicit path constant for each one:

| Surface | Path constant in `fw_all` | VA (== file offset) | File on volume? |
|---|---|---|---|
| Help index | `0:/Help/HelpDefTable.xml` | `0x005a34f0` | yes, 2,960 B |
| Help content | `0:/Help/` + `%s%s%s%s` + glob `*.gml\|*.html\|*.htm` | `0x005a392c`, `0x005a3940`, `0x005a3958` | 8,785 `.htm` in 35 locales |
| Tutorial slideshow | `0:/Tutorials/` (+ `%s%s%s`) | `0x008374`, `0x0029e0e8`, `0x0029e104` | 8 `.xml` + 8 `.glx` |
| New tutorial (writable) | `0:/Tutorials/NewTutorial.xml` | `0x0040800c` | **no** — write target |
| Roadside Assist | `0:/.System/RoadsideAssist/RoadsideAssist.xml` | `0x00cd23d8` | yes, 8,188 B |
| Roadside Assist images | `0:/.System/RoadsideAssist/Images/` | `0x0097a856` | yes, 24 PNG |
| GLX string catalog | `0:/Text/` + `0:/Text/*.glx` (`%s%s`) | `0x00026348`, `0x0002635c`, `0x00026368` | 59 MB / 114 files under `Text/` |
| Feature flags | 48× `0:/Garmin/DeviceConfig_<Feature>_<Enabled\|Disabled>.xml` | `0x00aaece8`–`0x00aafedc` | 21 present (24 features declared) |
| Flag master file | `0:/Garmin/UpdateDeviceConfig.xml` | `0x00aaff40` (2nd copy `0x00ccdffa`) | **no** |

Answer to the brief's core question — **yes, a user-authored file can add and alter screens**, and
there are three distinct mechanisms, ranked by how much of the screen the file controls:

1. **Tutorial slideshow** — a user-written `Tutorials/<locale>.xml` + matching `<locale>.glx`
   declares a *new* full-screen slideshow: per-slide timing, background PNG, heading, subheading,
   bullets, and colour. This is the complete "custom page" mechanism, better than the `dshb`
   dashboards in F11 because text and timing are declared too.
2. **Help pages** — any `.htm`/`.html`/`.gml` dropped into `Help/<Locale>/` is enumerated by the
   firmware's own glob and rendered by the on-device HTML renderer. `HelpDefTable.xml` can be
   rewritten to point a context-sensitive help shortcut at it.
3. **Roadside Assist** — data-only. `RoadsideAssist.xml` supplies club name, service name, phone
   numbers and an image filename keyed by locale; layout is fixed in firmware.

The DeviceConfig surface is a **file-presence flag**, not a document: 21 identical 38-byte files
whose *names* are the payload.

## Correction to the brief's inputs

- `0:/Tutorials/NewTutorial.xml` — **not present on the volume.** The firmware does contain the
  literal path (`0x0040800c`, xref `code@0x00407c30`, `code@0x00407c56` in `func~0x00407c28`), so
  this is a *write* target / template name, not a shipped file. The shipped tutorials are
  `Tutorials/en_US.xml` (root) plus 7 locale subdirectories.
- `0:/Garmin/UpdateDeviceConfig.xml` — **not present on the volume.** Firmware path constant exists
  at `0x00aaff40` (and a duplicate at `0x00ccdffa`). What actually exists is 21 ×
  `Garmin/DeviceConfig_*.xml`.

## What was done

1. Enumerated the read-only backup volume `/mnt/media/garminageddon-backups/2026-12-29/device-root/`
   (`Help/` 36 MB, `Tutorials/` 9.8 MB, `.System/RoadsideAssist/` 112 KB, `Garmin/`). No write, no
   mount — the backup is already a plain directory copy.
2. Read and structurally parsed all four surface files and every sibling instance (8 tutorial XMLs,
   8,785 help `.htm`, 22 `HelpDefTable` `<Set>`s, 24 `<Locale>` blocks).
3. Surveyed the full HTML tag/attribute inventory across all 8,785 help pages — the empirical
   dialect of the on-device renderer (relevant to seat `rea08`).
4. Located the firmware's parsing vocabulary. **Key methodological result: the XML tag and attribute
   names are stored as UTF-16LE, so a plain `strings` on `fw_all` finds none of them.** Re-scanning
   as UTF-16LE surfaced a per-surface vocabulary block for each of the four files.
5. Ran PC-relative / literal-pool xrefs (`refs/tools/f4b_strrefs.py` logic, wrapped in the new
   `rea02_xml_ui_surfaces.py`) against every path and vocabulary constant. Every path constant has
   at least one code xref with a recovered function start.
6. Cross-checked `HelpDefTable.xml`'s 22 `<Index>` tokens against the firmware's 27-entry
   `HELP_SHORTCUT_*` ASCII table, and resolved each `<FileName>` against all 35 locale directories.
7. Diffed the 24 `DeviceConfig` features declared in firmware against the 21 files on the volume.

## Artifacts

| File | sha256 / md5 | Note |
|---|---|---|
| `fw_all.bin_0x02bd_deXORed.bin` | `88056323a39a8de5d93b8b54e5101d7ee05d9f4f8e4f23ff2c524b62c07ec842` | 49,421,312 B, base 0 |
| `Help/HelpDefTable.xml` | `d2ffb4f0d1c10c030a11da7a6670da78a3977f07fd84ba09d09504fcfec9ce8c` | 2,960 B, CRLF |
| `Help/American_English/Help_File_Main.htm` | `010543cee7d67aacfe2ea408c05e5c084021646a5de9d135065ae400884cb2ab` | 948 B, help root page |
| `Tutorials/en_US.xml` | `65b2b8b914ddf16b213aae4d4b2284ca6bf2e443ab4c01d0e6df05eaa31c4471` | 2,168 B, 12 slides |
| `Tutorials/en_US.glx` | `6a94351c3afa3fd04eb777b8479ef1fd69b3ec6b2652cb39499894559c73691e` | 3,350 B, string catalog |
| `Tutorials/DE/de_DE.xml` | `12ddd0fd21ab07f00265a8d48625d76f7d928a2c88043bd05d6164db5427d748` | 9 slides |
| `Tutorials/DK/da_DK.xml` | `c3501057e51c031a308df882405d7f2ff3efe529d6276db3a1453cfbac2a1408` | 9 slides |
| `Tutorials/FI/fi_FI.xml` | `747e6e237e84e02b69a88364919cb6bb40245d31cda7312891920b8fb990bdf9` | 13 slides |
| `Tutorials/FR/fr_FR.xml` | `391fc5a459929e7c993e1b0e234cf2de5614a03d5dc93447ceb1ac4ddcac0b52` | 11 slides |
| `Tutorials/GB/en_GB.xml` | `0b73311a687c36ecbd4dd2788827065f38874c51eca6aec500d98325a69bbedf` | 14 slides |
| `Tutorials/IT/it_IT.xml` | `384626205ca75b1c223d52f3d12ddd03c50e741772556ff9ae319e7cf7fb6dd4` | 23 slides |
| `Tutorials/SE/sv_SE.xml` | `d6c3da9e4963ea792e8e3ba749a3ce5e7b289cc2dded01de94d71861ad9308b8` | 9 slides |
| `.System/RoadsideAssist/RoadsideAssist.xml` | `9d52ca6a410f127ec1f943774a813fcc7e148e9664652361dea2dd59122ee7c8` | 8,188 B, 23 locales |
| `Garmin/DeviceConfig_*.xml` (all 21) | md5 `497a7c4a0d24a62bea81640dc48a1ddd` | 38 B each, byte-identical |
| `refs/tools/rea02_xml_ui_surfaces.py` | `e34d21002e18c40dc723df11559b33399edef3edd65430661f7294b441bf8a47` | new worksheet tool |

## Results / conclusions

### 1. Where the firmware keeps its XML vocabulary — UTF-16LE, not ASCII

`strings -a fw_all.bin` returns **zero** hits for `HelpDefinitionTable`, `RoadsideAssistance`,
`LocalizedData`, `SlideProperties`, `BackgroundImage`, `SortOrder`, `SubHeading`, `Bullet`,
`display_name`, `codepage`, `catalog`, `visual`. Scanning the same image as UTF-16LE returns exactly
one hit each, grouped per surface:

| Block | VA range | Members |
|---|---|---|
| Roadside Assist | `0x00cd22ec`–`0x00cd2432` | `LocalizedData`, `DefaultData`, `RoadsideAssistance`, `ImageFile`, `ClubName`, `ServiceName`, `PhoneNumberLocal`, `PhoneNumberInternational`, **`0:/.System/RoadsideAssist/RoadsideAssist.xml`** (`0x00cd23d8`), `ContactInfo` |
| GLX catalog | `0x00cd3854`–`0x00cd3946` | `*.glx`, `speechrec`, `codepage`, `usage`, `language`, `handle`, `output-file`, `display_name`, `string`, `catalog`, `visual`, `file_version`, `pronunciation`, `direction`, `section` |
| Tutorial | `0x00cd3fd0`–`0x00cd4130` | `Slide`, `BackgroundImage`, `MinTextSize`, `MaxTextSize`, `SubHeading`, `Padding`, **`Tutorial`** `0x00cd4052`, `Duration`, `Caption`, `SortOrder`, `TextColor`, `SlideProperties`, `CaptionProperties`, `UnsupportedLocales`, `Bullet`, `Text`, `STR_TUTORIAL_NAME` |
| Help | `0x00cd436c`–`0x00cd439c` | `HelpDefinitionTable`, `Set`, `Index` |

Each block also carries the surface's own path literal, which is what makes the attribution certain
rather than inferred from name similarity.

### 2. The tutorial schema is larger than the shipped corpus

Union of elements actually used by the 8 shipped tutorial files is only 11:
`Tutorial, Name, SortOrder, SlideProperties, BackgroundImage, Slide, Time, Duration, Heading,
SubHeading, Bullet`.

Elements and values the firmware vocabulary declares but **no shipped file uses** — i.e. authoring
headroom a user file can exploit: `Caption`, `CaptionProperties`, `Padding`, `MinTextSize`,
`MaxTextSize`, `TextColor`, `Text`, `UnsupportedLocales`, and the transition names
`Dragged`, `Released`, `Pressed`, `Solid`, `Slide`.

Tutorial XML schema as observed (all 8 files agree):

```xml
<Tutorial>
  <Name>STR_&lt;handle&gt;</Name>          <!-- resolved in the sibling <locale>.glx -->
  <SortOrder>-100</SortOrder>              <!-- int; -100 in all 8 shipped files -->
  <SlideProperties><BackgroundImage>*.png</BackgroundImage></SlideProperties>
  <Slide>
    <Time>ms</Time>                        <!-- absolute offset in the timeline -->
    <Duration>ms</Duration>
    <BackgroundImage>*.png</BackgroundImage>
    <Heading>STR_&lt;handle&gt;</Heading>  <!-- optional -->
    <SubHeading>STR_&lt;handle&gt;</SubHeading> <!-- optional -->
    <Bullet>STR_&lt;handle&gt;</Bullet>    <!-- optional, repeatable -->
  </Slide>
  ...
</Tutorial>
```

Text is **never inline** — every string is a `STR_` handle resolved against the sibling `.glx`
catalog, which is itself XML on the same writable volume:

```xml
<catalog language="en_US" display_name="American English" direction="0" codepage="utf-8">
  <section name="...">
    <entry handle="STR_VOICE-ACTIVATED">
      <strings><string default="true"><visual>Voice-activated navigation</visual></string></strings>
      <usage visual="true"/>
    </entry>
  </section>
</catalog>
```

So a self-contained custom slideshow is **two text files and zero PNGs** (omit `<BackgroundImage>`
and the tutorial still parses — `FI/fi_FI.xml` and `SE/sv_SE.xml` use no `Heading`/`Bullet` at all,
proving every text element is optional).

Handles are truncated to fit a fixed field: the longest in the corpus is 25 chars
(`STR_24X5/25X5_BASE_DEMO_US`), e.g. `STR_100%_SUBSCRIPTION-FRE` (24) for "100% subscription-free",
`STR_FASTER_SEARCHING_AND` (24) for "Faster searching and routing". Treat ~25 chars as the practical
bound; the exact limit is not established (see open questions).

### 3. Help is HTML with a 17-tag dialect and a versioned content package

Tag inventory over all 8,785 `Help/*/*.htm` (exact counts):

`p` 27019, `li` 23974, `a` 21843, `b` 16666, `meta`/`html`/`head` 8785 each, `body` 8785,
`h1` 8575, `h2` 8507, `img` 4902, `ol` 4865, `br` 2345, `ul` 2030, `sup` 560, `strong` 316.

Attributes: `href` 21843, `title`/`http-equiv`/`content` 8785, `ver`/`searchable`/`gpn` 8540,
`src` 4902, `width`/`height` 138.

That is the whole dialect — no `div`, `span`, `table`, `table`-derived tags, `style`, `class`, or
inline CSS anywhere in 36 MB of help content. Page metadata is declared in `<head>`:

```html
<meta title="Playing an Audiobook" searchable="true" gpn="006-H0119-00" ver="2.50"
      http-equiv="Content-Type" content="text/html; charset=utf-8">
```

- `gpn="006-H0119-00"` on all 8,540 content pages — one versioned content package.
- `ver="2.50"` on all 8,540.
- `searchable="true|false"` drives the on-device help search (`SearchIndex` machinery exists in
  `fw_all` at `0x00ccd6ab`, ASCII).
- The remaining 245 pages carry **no** `<meta>` at all, and they are exactly the contextual
  fragments: `POPUP_Traffic_*`, `CONTEXT_*`, `ecoRoute_tips.htm` — the pages `HelpDefTable.xml`
  points its shortcut tokens at.

`HelpDefTable.xml` schema (22 `<Set>`, each `<Index>` + `<FileName>`; 20 distinct `FileName`s
because `settings_traffic.htm` and `POPUP_Traffic_searching.htm` are each referenced twice):
`<?xml version="1.0" encoding="utf-8"?><HelpDefinitionTable version="1.0"><Set><Index>…</Index><FileName>…</FileName></Set>…`

Note the firmware vocabulary block for this file contains only `HelpDefinitionTable`, `Set`, `Index`
— `FileName` is **not** in it (it exists elsewhere at `0x00ccf1cc`). Either the reader takes the
child element positionally or `FileName` is matched through shared machinery.

**Live dangling reference, verifiable:** `HELP_SHORTCUT_TRACKER_MAIN_PAGE` →
`Contents_tracker.htm` is missing in all 35 locale directories (`find Help -name
Contents_tracker.htm` = 0 hits), while its sibling `tracker_nickname.htm` is present in all 35.
The tracker help shortcut is therefore dead on every locale on this build.

`<Index>` token coverage: 22 in the XML, 27 in the firmware's ASCII `HELP_SHORTCUT_*` table
(`0x005a3990`–`0x005a3cf1`, 27 tokens). 21 overlap. XML-only: `HELP_SHORTCUT_ABOUT_DEVICE`. Firmware-only (6):
`DRIVER_INFO`, `FUEL_REPORT`, `SECURITY`, `SYSTEM`, `TRUCK_PROFILE`, `VEHICLE_PROFILE` — the
firmware table is a superset spanning the dezl/truck SKUs, not this one. This is why an
`<Index>` the firmware does not know is harmless, and why a missing `<Index>` silently falls back.

### 4. Roadside Assist is data-only; the parser also accepts a `DefaultData` sibling the shipped file never uses

`RoadsideAssist.xml` declares namespace `http://www.garmin.com/xmlschemas/RoadsideAssistance/v1` and
`PartNumber 006-D2525-00`, `Version 2.40`, then 23 `<Locale>` blocks:

```xml
<RoadsideAssistance><FileInformation><PartNumber/><Version><Major/><Minor/></Version></FileInformation>
  <LocalizedData><Locale><Name/><ISOCode/><ContactInfo>
    <ClubName/><ServiceName/><PhoneNumberLocal/><PhoneNumberInternational/><ImageFile/>
  </ContactInfo></Locale>…</LocalizedData></RoadsideAssistance>
```

`PhoneNumberLocal` is optional — present in only **7 of 23** locales (FI, FR, DE, GR, IT, SK, UK);
the other 16 carry `PhoneNumberInternational` alone. `PhoneNumberInternational` is present in
**22 of 23**; Finland is the sole locale with a local number and no international one. So the
parser must tolerate either phone child being absent, and the screen must degrade gracefully
when it is. `ImageFile` names a PNG in the sibling `Images/` directory. Verified: 23 `<Locale>`
blocks, 23 `<ImageFile>` references, **23 distinct filenames, all present**, zero duplicates —
and 24 PNG files on disk, so exactly one is unreferenced (`D_whereami_aci.png`). Presenting this
precisely because it means the shipped pair is internally consistent; a user-authored file need
only satisfy the same closure, and any missing image is the only structural hole the parser could
hit. Note the XML declaration is **CRLF**-terminated and several values are numeric character
references (`&#228;`, `&#174;`, `&#214;`) — the parser must decode entities.

The firmware block also lists `DefaultData` (`0x00cd2308`), a sibling of `LocalizedData` that the
shipped file never uses — the same "schema is wider than the corpus" pattern as the tutorial
block. Elements the file uses that are *not* in this block (`FileInformation`, `PartNumber`,
`Version`, `Major`, `Minor`, `Locale`, `Name`, `ISOCode`) are either generic or shared with the
`GarminDevice.xml` reader, and were not traced.

No XSD exists anywhere on the volume (`find <backup-root> -iname '*.xsd'` = 0 hits), and the
`xsi:schemaLocation` is malformed (one URI where two are required). Nothing enforces the schema at
runtime — the only validation is whatever the (unlocated) parser does.

### 5. DeviceConfig is a filename-encoded flag, and 3 features are undeclared on this unit

All 21 `Garmin/DeviceConfig_*.xml` files are byte-identical, 38 B:

```
This file is intentionally left empty.
```

Content is irrelevant; **the filename is the payload**. The firmware declares **24 features × 2
states = 48 paths** contiguously at `0x00aaece8`–`0x00aafedc`, plus `0:/Garmin/UpdateDeviceConfig.xml`
at `0x00aaff40`. Features declared: `3DBuildings`, `3DTerrain`, `TTSPhonetics`, `JunctionView`,
`LaneAssist`, `SpeedLimits`, `TrafficEula`, `PhotoNav`, `ASR`, `HistoricTraffic`, `CustomAvoids`,
`AdvancedDetours`, `PremiumPointAddressing`, `2DFootprints`, `CustomMainMenu`, `3DBuildingsSupp`,
`Bluetooth`, `ecoRouteHDReq`, `ecoRoutePurchaseReq`, `ecoRouteStandard`, `MP3`, `VideoPlayback`,
`PhoneLink`, `PhotoRealJcv`.

Present on the volume: 21 of 24. **Absent: `CustomMainMenu`, `PhoneLink`, `PhotoRealJcv`** — the
firmware probes for these flags but this unit has no file, so it takes whatever default the code
applies. Dropping in `DeviceConfig_CustomMainMenu_Enabled.xml` (or the `_Disabled` variant) is a
zero-cost probe for seats working the flag matrix (`rea03`). `UpdateDeviceConfig.xml` is absent
too, so whatever writes that master file never ran (or its consumer deleted it after use).

### 6. Code anchors (all VAs == file offsets; image linked at base 0)

Method: `refs/tools/rea02_xml_ui_surfaces.py xref <fw> <va…>`, which reproduces the
`f4b_strrefs.py` Thumb `LDR`-literal / `ADR` / `ADDW` / `SUBW` scan, cross-checked with seat rea10's
`refs/tools/fw_xref.py` (both agree). Function starts come from a backward scan for a Thumb
`push {…,lr}` (`B5xx`) prologue and are approximations.

| Constant | VA | Code xref(s) | `func~` |
|---|---|---|---|
| `0:/Help/HelpDefTable.xml` | `0x005a34f0` | `0x005a33be` (adr) | `0x005a33b4` |
| `0:/Help/` | `0x005a392c` | `0x005a3540`, `0x005a35fe` | `0x005a346a`, `0x005a35e8` |
| `0:/Help/` | `0x00541234` | `0x00540e44`, `0x00540ee2`, `0x00540fc0` | `0x00540e36`, `0x00540ec2`, `0x00540f14` |
| `0:/Help/` | `0x0056b520` | `0x0056b122`, `0x0056b330` | `0x0056b0ec`, `0x0056b2c0` |
| `0:/Help/` | `0x005d04c4` | `0x005d0368` | `0x005d01b8` |
| `0:/Tutorials/` | `0x00008374` | `0x000082ca` | `0x000082c0` |
| `0:/Tutorials/` | `0x0029e0e8` | `0x0029df50`, `0x0029dfc8` | `0x0029df1e` |
| `0:/Tutorials/NewTutorial.xml` | `0x0040800c` | `0x00407c30`, `0x00407c56` | `0x00407c28`, `0x00407c4e` |
| `0:/Text/` `*.glx` | `0x00026348`, `0x0002635c` | `0x0002612c`, `0x00026208` | `0x00026106` |
| `0:/.System/RoadsideAssist/…` | `0x001915c8` | `0x0019120a` | `0x00191070` |
| `*.dshb` (F11 cross-ref) | `0x00444adc` | `0x00444916`, `0x00444996` | `0x004448fe` |

`0:/.System/RoadsideAssist/Images/` (`0x0097a856`) has **no** direct pointer or PC-relative xref —
it is probably reached via a base+offset from a sibling constant. Not resolved.

Adjacent glob/format constants worth having: `%s%s%s%s` at `0x005a3940` and `0x0054124c`;
`*.gml|*.html|*.htm` at `0x005a3958` and `0x00541270`; `%s%s` at `0x0056b544`; `%s%s%s` at
`0x0029e104`; `%d` `0x00541268`, `%3d` `0x00541298`. The `*.gml` extension in the help glob is not
shipped in any locale — an undocumented, firmware-accepted help page extension.

### 7. Methodological caveat, stated plainly

The per-surface **vocabulary** blocks (`0x00cd22ec`+, `0x00cd436c`, `0x00cd4052`, `0x00aaece8`+) are
**not reached by any absolute pointer or PC-relative reference.** This is not a scan failure: in the
same UTF-16 pool, `big` @ `0x00cd3f40` is pointed at by 2 words and `entry` @ `0x00cd39c8` by 2
words, so the scanner does find live pool entries. Verified twice — first with the `f4b_strrefs.py`
logic, then re-run through seat rea10's corrected `refs/tools/fw_xref.py`, which fixes three decoding
bugs in `f4b_strrefs.py` (notably `LDR.W T2` must read from `Align(PC,4)`, and the `ADDW/SUBW` mask
is `0xFBF0` not `0xFBFF`). Both report **0 code hits** for all five tag-name VAs tested, so the
earlier result was not a false negative.

Candidate explanations, none confirmed: (a) the tag→handler dispatch uses base+index arithmetic from
a table not located, (b) tag matching is on a hash rather than a string compare, (c) the block is a
compiled-in UTF-16 mirror kept for a debug/log path while the live copy is elsewhere. What *is*
confirmed by disassembly is that this image constructs `UnicodeString`s from UTF-16 literals — so a
UTF-16 literal reached by `ADR` is the normal calling convention here, not an anomaly:

```
005a33b4  push {r4, r5, lr}          ; HelpDefTable reader
005a33bc  subs r2, r4, #1
005a33be  adr  r1, -> 0x005a34f0 '0:/Help/HelpDefTable.xml' (utf16)
005a33c0  add  r0, sp, #0x54         ; stack UnicodeString
005a33c2  bl   <UnicodeString ctor(wchar const*)>
...
005a33dc..005a33e8  blx <worker>     ; strings handed on
```

and that the tutorial path is composed at runtime, not stored whole:

```
0029df1e  push {r4-r7,lr}            ; tutorial enumeration
0029df4c  adr  r2, -> 0x0029e0e4
0029df50  adr  r2, -> 0x0029e0e8 '0:/Tutorials/' (utf16)
0029df52  adr  r1, -> 0x0029e104 '%s%s%s' (utf16)
0029df58  bl   <format/append>
0029df5e..0029df6e  bl <dir listing> ; then iterate
```

Every *path* constant in the table above has real xrefs, which is the load-bearing evidence for the
conclusions; the vocabulary blocks are supporting evidence for schema completeness, not for control
flow. Treat (a)/(b)/(c) as the top disassembly target for a follow-up seat.

## Limitations

- **The parsers were not decompiled.** A Thumb disassembler *is* available on this host —
  `/usr/sbin/llvm-objdump` via seat rea01's `refs/tools/rea01_disasm.py` — and was used for the two
  spot checks in §7. It was **not** available when this task began, and the parsers themselves were
  not walked: `capstone` is absent and uninstallable (`/usr/sbin/python3: No module named pip`), and
  `/usr/sbin/objdump` has zero ARM targets (`objdump -i | grep -c arm` = 0). Schema conclusions rest
  on the on-volume corpus plus the firmware constants, not on full disassembly. Route the tag-dispatch
  follow-up to fx505 (Ghidra at `~/garminageddon-tools/`) or to `rea01_disasm.py` here.
- The `func~` column is a heuristic (`push {…,lr}` backward scan), not a function boundary.
- Backups are read-only copies; nothing was mounted, written or rebooted, so nothing here is
  empirically confirmed on the device. In particular, no test file was deployed.
- `Help/images/` is a sibling of the 35 locale directories, not a locale. Counts above reflect that.

## Open questions / handoff

1. **`STR_` handle length bound.** Longest observed is 25 chars, and all 15 tutorial handles are
   ≤25, strongly suggesting a fixed-size handle field. A one-character test over the limit in a
   `Tutorials/*.glx` would settle both the bound and the failure mode (silent drop vs. truncated
   match). Cheap and reversible.
2. **Does the tutorial loader require a matching `.glx`?** `en_US.xml` references
   `Tutorials/en_US.glx`, and every locale directory ships both. Untested whether a `.xml` with all
   text omitted (legal per `fi_FI.xml`) still loads with **no** `.glx` present — that would make a
   text-free custom slideshow a single file.
3. **What writes `Tutorials/NewTutorial.xml`?** The path constant at `0x0040800c` inside
   `func~0x00407c28` implies a creator/editor. Is it the demo-mode "record" path, or an
   update-time template instantiation? Disassembly of `0x00407c28` on fx505 answers it.
4. **Help locale selection.** `0:/Help/` is built with `%s%s%s%s` at five distinct sites, and the
   firmware carries the locale *display names* as UTF-16 (`American_English` @ `0x00cd41ea`,
   `British_English`, `Czech`, `Turkish`, …) — the directory names are the display names, not the
   ISO codes used everywhere else on the volume (`Text/en_GB.glx` vs `Help/British_English/`). The
   mapping table itself was not located.
5. **`*.gml` pages.** Accepted by the help glob and shipped nowhere. A `.gml` file may take a
   different renderer branch than `.htm` — worth one test file.
6. **`UnsupportedLocales`** in the tutorial vocabulary has no shipped instance. Semantics unknown
   (suppress the tutorial in listed locales, presumably).
7. **The three undeclared flags** (`CustomMainMenu`, `PhoneLink`, `PhotoRealJcv`) — hand to
   `rea03`; adding the file is a zero-write-to-flash probe.
8. **`Contents_tracker.htm`** is referenced by `HelpDefTable.xml` and absent from all 35 locales.
   Either a build packaging bug on Garmin's side or a deliberately stubbed shortcut. Recording it
   because it is a free, exact oracle for "does the firmware log or trap on a missing help page?"

## Commands used

```bash
# vocabulary presence / block dumps / xrefs
python3 refs/tools/rea02_xml_ui_surfaces.py block <fw> 0xcd22e0 0x260
python3 refs/tools/rea02_xml_ui_surfaces.py block <fw> 0xcd3f00 0x300
python3 refs/tools/rea02_xml_ui_surfaces.py block <fw> 0xaaecf0 0x2b0
python3 refs/tools/rea02_xml_ui_surfaces.py xref  <fw> 0x5a34f0 0x5a392c 0x40800c ...
python3 refs/tools/fw_xref.py 0xcd436c 0xcd4052 0xcd23d8          # corrected cross-check -> 0 hits

# spot disassembly (llvm-objdump wrapper added by seat rea01)
python3 refs/tools/rea01_disasm.py <fw> 0x29df1e 0xb0

# why plain strings fails
grep -abo 'HelpDefinitionTable' <fw>            # -> no output
grep -abo 'HELP_SHORTCUT_'     <fw>            # -> 0x5a3990 (ASCII, has xrefs)
```

`<fw>` = `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin`.
