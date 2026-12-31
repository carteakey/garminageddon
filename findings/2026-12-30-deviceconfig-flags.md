# 2026-12-30 — DeviceConfig feature-flag matrix

**Task:** DeviceConfig feature-flag matrix (REA wave, slug `deviceconfig-flags`, seat `rea03`)
**Agent/Run:** Mistral Vibe, seat rea03 (Orcherd team `garminageddon-rea`)
**Status:** done (static analysis only; device untouched)

## What was done

1. Located every `DeviceConfig_*` path in the 8.30 application image and enumerated the
   complete set: **24 features × {Enabled, Disabled} = 48 path strings**, plus
   `0:/Garmin/UpdateDeviceConfig.xml`. All are **UTF-16LE**, not ASCII — this is why a naive
   `grep`/`strings` pass finds nothing (an ASCII-only scan returns 0 hits for
   `DeviceConfig`, `Enabled`, `Disabled`, `CustomMainMenu`, `VideoPlayback`).
2. Read all 21 `DeviceConfig_*.xml` files present in the verified device backup.
3. Found the firmware's own *consumer* of this state: the generated diagnostics page
   `/ .System/Diag/html/supported_features.html`, its header/format strings and its
   **feature-label table** in the image — and the real generated page on the device.
4. Cross-checked marker-file presence against that page: **13/13 exact match** (see below).
5. Attempted code-level xref of the 48 paths (pointer scan, Thumb ADR/ADDW/SUBW/PC-rel,
   MOVW/MOVT, offset-index scan). All negative — recorded as a hard negative result with the
   method used, so the next pass does not repeat it.

## Artifacts

| File | sha256/md5 | Source |
|---|---|---|
| `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin` | `88056323a39a8de5d93b8b54e5101d7ee05d9f4f8e4f23ff2c524b62c07ec842` | GCD stream `0x02bd`, deXORed (49,421,312 B, base 0) |
| `refs/firmware/006-B1371-00_8.30/streams/boot.bin_0x0008_deXORed.bin` | `7296b3eb4ad0a4b1669ad95e34433883412e4e25fc51635d4e441054fe5b7509` | GCD stream `0x0008` (772,408 B, base 0) |
| `refs/tools/rea03_dcflags.py` (new) | `f7d1893134e653fbaaf0cad29241fbcf6f47e21fad6e7b01a43afb4b178f52fe` | this task: `ptrscan` / `disasm` / `findrefs` / `movwrefs` |
| device backup `Garmin/DeviceConfig_*.xml` (21 files) | `497a7c4a0d24a62bea81640dc48a1ddd` (all 21 identical, 38 B) | `/mnt/media/garminageddon-backups/2026-12-29/device-root/` (read-only) |
| device backup `.System/Diag/html/supported_features.html` | 630 B, UTF-16LE, mtime 2022-02-16 | same backup |

Commands (all offline, no device access):

```
python3 refs/tools/rea03_dcflags.py ptrscan   <fw> 0x00aad000 0x00ab2000
python3 refs/tools/rea03_dcflags.py findrefs  <fw> 0x00aaece8 0x00aaff60
python3 refs/tools/rea03_dcflags.py movwrefs  <fw> 0x00aaece8 0x00aaff60
/tmp/rea03cap/bin/python refs/tools/rea03_dcflags.py disasm <fw> 0x00aae840 0x00aaed10
```

## Results / conclusions

### 1. The flag mechanism: presence-based marker files, not XML content

Every `DeviceConfig_*.xml` on the device is a **byte-identical 38-byte stub**:

```
This file is intentionally left empty.      (38 B, no newline; md5 497a7c4a…; FAT mtime 1979-12-31 = pre-RTC clock)
```

* The stub text does **not** exist in the firmware image, nor in `boot.bin`, nor in the `.gcd`
  (searched ASCII, UTF-16LE, UTF-16BE). The files are pure markers: **the state is encoded in
  which of the two filenames exists**, and the payload is a human note, never parsed.
* The device ships `_Enabled` **xor** `_Disabled` per feature — never both, never neither for
  the 21 features it has decided on. 3 features have **neither** file (see table).
* Absence of both ⇒ the firmware never asserted the feature at all on this unit.

### 2. The matrix (VA = file offset; device state from the 2026-12-29 backup)

Evidence codes: **[S]** the string/label is in the image at the quoted offset ·
**[P]** proven by the generated diag page (state → page content) · **[D]** device data on disk ·
**[I]** inference, not proven.

| # | Feature | `_Enabled` path VA | `_Disabled` path VA | Diag label VA | On this unit | What the flag gates |
|---|---|---|---|---|---|---|
| 1 | 3DBuildings | `0x00aaece8` | `0x00aaed48` | `0x003d7f54` "3D Buildings" | DISABLED | 3D landmark-building rendering on the map [I] from label [S]; no 3D-building data in the backup [D] |
| 2 | 3DTerrain | `0x00aaeda8` | `0x00aaee04` | `0x003d7f78` "3D Terrain" | DISABLED | Shaded 3D terrain [I]; no `gmapdem*.img` on the unit [D] |
| 3 | TTSPhonetics | `0x00aaee60` | `0x00aaeec0` | `0x003d7f98` "TTS Phonetics" | **ENABLED** [P] | Phonetic (name-pronunciation) TTS; `Voice/*.vpm` present [D] |
| 4 | JunctionView | `0x00aaef24` | `0x00aaef84` | `0x003d7fbc` "Junction View" | **ENABLED** [P] | Junction-view imagery; `.System/JCV/D3191090A.JCV` present [D] |
| 5 | LaneAssist | `0x00aaefe8` | `0x00aaf044` | `0x003d7fe0` "Lane Assist" | **ENABLED** [P] | Lane guidance on motorway exits |
| 6 | SpeedLimits | `0x00aaf0a4` | `0x00aaf104` | `0x003d8000` "Speed Limits" | **ENABLED** [P] | Posted speed-limit display from map data |
| 7 | TrafficEula | `0x00aaf164` | `0x00aaf1c4` | `0x003d8024` "Traffic EULA" | **ENABLED** [P] | Traffic subscription already accepted; `.System/FCD` + `GtmData.xml` present [D] |
| 8 | PhotoNav | `0x00aaf224` | `0x00aaf27c` | `0x003d8048` "Photo Nav" | **ENABLED** [P] | Navigate-to-photo / geotagged-picture entry points; `/Pictures/*.jpg` present [D] |
| 9 | ASR | `0x00aaf2d8` | `0x00aaf328` | `0x003d8064` "ASR" | **ENABLED** [P] | Voice command; `.System/ASR/` (~930 MB models `.ASR`/`.SRX`) present [D] |
| 10 | HistoricTraffic | `0x00aaf378` | `0x00aaf3e0` | `0x003d8074` "Historic Traffic" | **ENABLED** [P] | Traffic-trends data use [I] |
| 11 | CustomAvoids | `0x00aaf448` | `0x00aaf4a8` | `0x003d80a0` "Custom Avoidances" | **ENABLED** [P] | User-defined road/area avoidances |
| 12 | AdvancedDetours | `0x00aaf50c` | `0x00aaf574` | `0x003d80cc` "Advanced Detours" | **ENABLED** [P] | Advanced detour UI [I] |
| 13 | PremiumPointAddressing | `0x00aaf5dc` | `0x00aaf650` | `0x003d80f8` "Premium Point Addressing" | **ENABLED** [P] | House-number-level address lookup |
| 14 | 2DFootprints | `0x00aaf6c8` | `0x00aaf728` | `0x003d8134` "2D Footprints" | **ENABLED** [P] | "Footprints" breadcrumb trail on the map |
| 15 | **CustomMainMenu** | `0x00aaf78c` | `0x00aaf7f0` | `0x003d8530` "Custom Main Menu" | **ABSENT (no file of either kind)** | Custom main-menu page. `Dashboards/` holds 8 stock `.dshb` (incl. `MyDigi_480x272.dshb`), but the flag is never asserted ⇒ page not offered. Matches F11/F14: the custom-page path is a *data* file gated by this flag, not firmware [D] |
| 16 | 3DBuildingsSupp | `0x00aaf858` | `0x00aaf8c0` | `0x003d855c` "3D Buildings Supplementary" | DISABLED | Supplementary 3D building set [I] |
| 17 | Bluetooth | `0x00aaf928` | `0x00aaf984` | `0x003d859c` "Bluetooth" | **ENABLED** [P] | BT stack/hands-free; `.System/BTM/006-D1283-*.bin` module fw present [D]; UI strings "Enables Bluetooth technology" `0x00a6ba50`, "Connects to a Bluetooth phone" `0x009f184c` [S] |
| 18 | ecoRouteHDReq | `0x00aaf9e0` | `0x00aafa44` | *(none)* | **ENABLED** | ecoRoute gated on the **HD accessory**. Strings: "ecoRoute™ HD requires Bluetooth to connect. Enable Bluetooth now?" `0x009f23e8`, "This feature requires an ecoRoute™ HD accessory." `0x009f3082` [S] |
| 19 | ecoRoutePurchaseReq | `0x00aafaa8` | `0x00aafb18` | *(none)* | **ENABLED** | ecoRoute gated on **purchase**: "To purchase ecoRoute™, go to www.garmin.com/ecorouteunlock" `0x009f39dc` [S] |
| 20 | ecoRouteStandard | `0x00aafb88` | `0x00aafbf0` | *(none)* | DISABLED | The **free/built-in** ecoRoute. Disabled ⇒ on this unit ecoRoute is accessory- or purchase-gated only (rows 18–19) [S]+[P] |
| 21 | **MP3** | `0x00aafc5c` | `0x00aafcac` | `0x003d85b8` "MP3" | DISABLED | MP3 media player not offered. Note `/Audible/*.aax` audiobooks exist but are a different player path [D] |
| 22 | **VideoPlayback** | `0x00aafcfc` | `0x00aafd60` | `0x003d85c8` "Video Playback" | DISABLED | Video player not offered on this model [I from label + state] |
| 23 | PhoneLink | `0x00aafdc4` | `0x00aafe20` | `0x003d85f0` "PhoneLink" | **ABSENT (no file of either kind)** | Phone-link feature never asserted. BT itself *is* enabled (row 17) ⇒ PhoneLink is a separate licence/UI layer, not the BT stack |
| 24 | PhotoRealJcv | `0x00aafe7c` | `0x00aafedc` | `0x003d860c` "Photo Real JCV" | **ABSENT (no file of either kind)** | Photorealistic junction views; the unit has plain JCV only (`D3191090A.JCV`) [D]. Matches: no PhotoRealJcv marker |

Totals: **15 ENABLED, 6 DISABLED, 3 never asserted** = 24 features, 21 files on disk.

Reading the table honestly: the feature *names* and the *state* columns are proven (label string
offset + marker file on disk). For rows where the gate text carries only a label and no `[S]`/`[D]`
corroboration, the "what it gates" wording is the label's own wording plus engineering inference
(`[I]`) — this build shows no per-feature UI text for those names outside the label table, so
the mapping from flag to concrete UI behaviour is **not** proven for them. Also note
`.System/` contains no DEM and no 3D-building data file at all (only `gmapbmap`/`gmapprom`/
`gmaptz`), which is consistent with rows 1/2/16 being DISABLED.

### 3. "Is the flag honoured?" — yes, and it is proven behaviourally, not by xref

The firmware contains a *reporter* for exactly this state, and the device has already run it:

* Page path `0:/.System/Diag/html/supported_features.html` — UTF-16LE at `0x00aaec34`.
* Page header `"<html><br><b>Supported Features</b><br><br>"` — `0x00aaec90`.
* Line formats `"Part Number: %s<br>"` `0x003d7f08`, `"Rev: %s<br><br>"` `0x003d7f30`.
* Feature-label table (`"<name><br>"`, UTF-16LE): `0x003d7f54 … 0x003d8634`, 21 labels in
  the **same order as the path pool** (rows 1–18, 21–24 above; the three `ecoRoute*` rows have
  no label, i.e. they are licence keys, not user-visible features).
* The **actual generated page on the unit** (630 B, UTF-16LE, mtime 2022-02-16):

```
<html><br><b>Supported Features</b><br><br>Part Number: 006-D2617-00<br>Rev: 0A<br><br>
TTS Phonetics<br>Junction View<br>Lane Assist<br>Speed Limits<br>Traffic EULA<br>Photo Nav<br>
ASR<br>Historic Traffic<br>Custom Avoidances<br>Advanced Detours<br>Premium Point Addressing<br>
2D Footprints<br>Bluetooth<br></html>
```

Correlation with the marker files: the page lists **exactly the 13 features whose `_Enabled.xml`
exists** and omits every `_Disabled` feature (3DBuildings, 3DTerrain, 3DBuildingsSupp, MP3,
VideoPlayback, ecoRouteStandard) and every never-asserted one (CustomMainMenu, PhoneLink,
PhotoRealJcv). **13 hits, 0 false positives, 0 omissions.** The two `ecoRoute*` Enabled flags are
the only enabled markers absent from the page, and they are the two with no label string — so the
page's feature list is exactly "marker present AND has a label".

That is the strongest available proof short of running firmware: **the marker filename is the
authoritative flag; creating/removing `DeviceConfig_<F>_Enabled.xml` / `_Disabled.xml` is what
changes the reported state**, and the reporter reads it at runtime.

### 4. `UpdateDeviceConfig.xml` — the update hook, never used on this unit

* `0:/Garmin/UpdateDeviceConfig.xml` — UTF-16LE at `0x00aaff40` (fw stream `0x02bd`).
* **Also in bootloader stream `0x0008`** at `0x000b398e` and `0x000ba066`, inside a token list
  `… "test_image" "UpdateDeviceConfig" ".img" ".png" "oempoi" ".gpi" ".xml"` — i.e. the update
  path *recognises that filename* among extension/filename tokens.
* The file **does not exist** on the device ⇒ no config update was ever applied.
* Its content schema is unknown (nothing on the unit, no template in the image — the only XML
  strings near the pool are the `<?xml version="1.0" encoding="UTF-8"?>` prologue at
  `0x00aaeb68` and the HTML page above).

### 5. Hard negative: the 48 path strings are not referenced by code in stream `0x02bd`

Methods run over the whole image (base 0), none produced a single genuine reference:

| Method | Scope | Result |
|---|---|---|
| 32-bit pointer scan (`ptrscan`) | any dword in `[0x00aad000,0x00ab2000)` | only unaligned values inside high-entropy blobs; the 2 that land in the pool (`0x011c49e4`, `0x011ff5d4`) point *into the middle* of strings and sit in encrypted/compressed data ⇒ coincidence |
| Thumb `ADR`/`ADDW`/`SUBW` + PC-rel `LDR` (`findrefs`) | all instructions → pool | 0 |
| `MOVW`/`MOVT` pair reconstruction (`movwrefs`) | all instructions → pool | 0 |
| ascending offset-index table | `0x009a0000–0x00aaece8` | 0 runs ≥ 12 entries |
| `f4b_strrefs.py` on 6 pool VAs | ±4 KB per VA | only 1 hit, at `0x00aae960` → `0x00aaec90`, but that address disassembles as data ⇒ false positive |

Implication for the next pass: the code that probes/writes the markers is **not reachable by
static xref of these path literals from this stream**. Either it consumes the paths through an
indirection we have not resolved (runtime-built or table-of-relative-offsets), or the writer
lives in another GCD stream / the bootloader. Do not re-run the same scans; start from the
*reporter* (label table at `0x003d7f54` and page header `0x00aaec90` are the best anchors,
since the page demonstrably renders at runtime) or from a memory-mapped dump of the running
device.

### 6. Practical consequence (for the roadmap, not acted on)

Creating a marker file is a **write of 38 bytes with no checksum, no signature and no CRC**
(the `.sum`/CheckPoint schemes documented in F5/F6 do not cover `/Garmin/*.xml`). Therefore the
reported feature set is user-forgeable from mass-storage mode — subject to the *consumer* being
where we think it is. Two candidate experiments for a later hardware phase (not run here, device
is read-only/absent): (a) add `DeviceConfig_CustomMainMenu_Enabled.xml` alone and re-read the
diag page to see whether the reporter flips; (b) add `UpdateDeviceConfig.xml` and observe
whether bootloader/update-log handling changes. Neither proves a *functional* unlock; both are
cheap disambiguators of "flag honoured" vs "flag reported".

## Open questions / handoff

1. **Who writes the markers?** Not proven. The stub text is absent from fw/boot/gcd, so the
   writer is plausibly Garmin Express (PC side) — but the FAT mtime 1979-12-31 (pre-RTC clock)
   suggests the **device** wrote them during a format/first-boot with the clock unset. Resolve
   with (b)-style experiment or a live-device write test.
2. **Consumer code location** — see §5. Best anchors: `0x00aaec90` (page header, must be
   loaded by the reporter), `0x003d7f54` (label table).
3. **`UpdateDeviceConfig.xml` schema** — unknown; obtain by capturing a Garmin Express feature
   change (e.g. buying a feature) or by comparing two units with different marker sets.
4. **`Part Number: 006-D2617-00` Rev 0A** in the diag page is the device's *display/board* part
   number, not the firmware part (`006-B1371-00`). Confirm before using it as an identifier.
5. `CustomMainMenu` being absent (not merely Disabled) is the key finding for the custom-page
   attack surface: on this unit the firmware never even asserts the flag, so the `/Dashboards/`
   path stays data-only (consistent with F11/F14).
