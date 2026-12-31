# 2026-12-30 — Splash / wallpaper render path (file → pixels)

**Task:** REA wave seat `rea04`, slug `splash-wallpaper-render` (roadmap: REA open target #1
"boot splash bitmap" + foundation for custom pages). Team `garminageddon-rea`, dispatch
`disp-d7f93d50ad0a`.
**Agent/Run:** seat rea04, 2026-12-30, offline static analysis on yeti-cachy.
**Status:** done (static). Three items explicitly left open (see the end); no empirical test
was run — the device is on another host and the brief forbids touching it.

## Headline

`splash.bmp`, `wallpaper.bmp` and `oem_wallpaper.bmp` are read by **GarminOS (the GUI), not by
the bootloader**, and the pixels go through the GUI's generic image pipeline into a widget
surface that the GUI composites — there is no fixed framebuffer address written by these
loaders. The retained splash file format the device both **writes and reads** is a plain
**24-bpp BI_RGB 480×272 Windows BMP** (14-byte BITMAPFILEHEADER + 40-byte BITMAPINFOHEADER).
The JPEG decoder (IJG jpeg-6b) exists in the image but is on the **input/change** path
(browse `*.jpg|*.jpeg` in /Pictures, then re-encode), not on the boot read path.

## What was done

All offsets below are **file offsets == VAs** (image is linked at base 0).

1. `01-DOSSIER.md`, `02-RECON.md`, `03-ATTACK-SURFACE.md`, `04-ROADMAP.md`,
   `docs/REA-BRIEF.md`, `findings/*.md` read first; nothing here re-derives F1–F11/F13/F14.
2. String hunt in `fw_all.bin_0x02bd_deXORed.bin` for `splash`, `wallpaper`,
   `Attribution`, `VERSPLSCRN`, `Splash Screen`, `*.jpg`, `gui_bkgd`, both ASCII and
   UTF-16LE. (`grep` on ASCII `splash` returns **0 hits** — every path literal in this image
   is UTF-16LE, which is why earlier passes missed them.)
3. Code xrefs with the proven `refs/tools/f4b_strrefs.py` (ADR/ADDW + literal-pool
   resolution) for each path VA.
4. Targeted Thumb disassembly with capstone 5.0.7 (`uv run --with capstone`; `pip` is absent
   on this host) via the new helper `refs/tools/rea04_scan.py` (`str|dis|xref|lit|imm|callers`), plus
   a BL-caller scanner used to bind modules together.
5. Format evidence: IJG version strings, the firmware's MIME/format table, the BMP `'BM'`
   literal pools in the image-export module, and the bootloader's own extension table.
6. Byte-level check of the live `splash.bmp` from the 2026-12-29 backup to pin the accepted
   BMP variant.

## Artifacts

| File | sha256 | Source |
|---|---|---|
| `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin` | `88056323a39a8de5d93b8b54e5101d7ee05d9f4f8e4f23ff2c524b62c07ec842` | GARMIN container 0x02BD, deXORed (F1/F2b) |
| `refs/firmware/006-B1371-00_8.30/streams/boot.bin_0x0008_deXORed.bin` | `7296b3eb4ad0a4b1669ad95e34433883412e4e25fc51635d4e441054fe5b7509` | container 0x0008 (F4) |
| `.System/splash.bmp` (device backup 2026-12-29) | `2ffe29adc4c8d9e5a254c5046438f2cf76dc78c5abafde96aa504c6863a992ff` | `/mnt/media/garminageddon-backups/2026-12-29/device-root/.System/splash.bmp`, 391,734 B |
| `refs/tools/rea04_scan.py` (new) | — | this task; capstone `str\|dis\|xref\|lit\|imm\|callers` helper (run under `uv run --with capstone`; this host's x86 `objdump` cannot disassemble ARM, `pip`/`capstone` are not installed system-wide) |

Reference commands actually run (repeatable):

```
python3 refs/tools/f4b_strrefs.py <fw> 3d32f0 226274 2262ac 574d78 574dac 574d94 13220c 5f1328 6227c8
uv run --with capstone python3 refs/tools/rea04_scan.py dis <fw> 3d2f50 3d32f0 thumb
uv run --with capstone python3 refs/tools/rea04_scan.py dis <fw> 225f00 0x225fb0 thumb
uv run --with capstone python3 refs/tools/rea04_scan.py callers <fw> 3d31aa 225e80 3dad2a
  -> 0x3d31aa: 0x2e98d2, 0x37adb2, 0x627006 | 0x225e80: 0x2e98da, 0x37adb6 | 0x3dad2a: 0x225f50
```

## Results / conclusions

### 1. Path literals (UTF-16LE, exact VAs)

| String | VA | Where used |
|---|---|---|
| `0:/.System/splash.bmp` | **0x003d32f0** | the only splash path literal in the whole 49,421,312-byte image |
| `0:/.System/wallpaper.bmp` | **0x00226274** | returned by getter at **0x00225e80** |
| `0:/.System/wallpaper.bmp` (2nd copy) | **0x006227c8** | theme/settings module, code @0x00622734 |
| `0:/.System/oem_wallpaper.bmp` | **0x002262ac** | OEM fallback in the same getter cluster |
| `0:/.System/Attribution_Logos/` | 0x0013220c, 0x005f1328 | two independent logo modules |
| `%s%u_%s_%s_%s_%u%s` | 0x00132248 | logo file-name printf (with `.png` @0x00132200) |
| `%s_S_%s_V_%s%s` / `%s%s_S_%u_V_%u%s` | 0x005f1308 / 0x005f1368 | second logo naming scheme (`.png` @0x005f12ec) |
| `VERSPLSCRN Splash Screen Missing` | 0x0094fa38 | with the VER* log table + peripheral part numbers 0x0094f946..0x0094fa7c |
| `VERSPLSCRN -%02d %s %0.2f` | 0x00047b14 | same table family (`VERAUD`, `VERTZMAP`, `VER3DMAP`…) |
| `To change your splash screen, load a JPEG file to the internal memory or memory card.` | 0x009fddac | help text |
| `Splash Screen` (settings item) | 0x00a22554 | also 0x005e4422 |
| `Set as Wallpaper` / `Adjust Wallpaper` | 0x00a0593a / 0x009fbde2 | user-facing wallpaper flow |
| `*.jpg\|*.jpeg` / `%s/` / `gui_bkgd` | 0x00574d78 / 0x00574d94 / 0x00574dac | file-browse filter + default background resource |
| RTTI: `N3GUI17PageStartupSplashE` | 0x00c0d61c | splash page class |
| RTTI: `N3GUI17SplashScreenImageE` | 0x00c0d7bc | the image widget class |
| RTTI: `N3GUI23PageSplashScreenPreviewE` | 0x00c0f287 | settings preview page |
| RTTI: `N3GUI19PagePowerDownSplashE` | 0x00c0e0b6 | power-down splash page |
| RTTI: `N3GUI14PageLockScreenE` | 0x00c0c80c | lock-screen page (wallpaper consumer) |

### 2. Who reads `splash.bmp` — one module, five sites

`f4b_strrefs.py 0x3d32f0` → **five** ADR-T1 references, all inside one contiguous module
`0x003d2ef0..0x003d32ea`:

| Ref site | Containing function | Reading |
|---|---|---|
| 0x003d2f78 | **0x003d2f58** | `PageStartupSplash`/`SplashScreenImage` construction: builds the UTF-16 path (`String` ctor 0x405aa2 + join 0x405fc0), then a service-vtable call (via 0x3d7ba2 → `[vtbl+0xc0][+0x18]`) whose result selects the branch; on success calls image-widget `vtbl[+0x10](path)` on the object at `this+0xd4`; on failure it falls through to a placeholder sized from 0x3bd368 / 0x3bd37a (two dimension getters) |
| 0x003d312c | 0x003d3122 | same sequence, setter form (caller 0x0034f58a) |
| 0x003d31be | 0x003d31aa | **delete custom splash**: `if (f(0x3d63ee)(path)) f2(0x3d616c)(path)` — 0x3d63ee has 108 and 0x3d616c 130 call sites image-wide, i.e. the generic FileExists/DeleteFile pair; then clears settings key `0x137` through 0x3771f8/0x37730e. Callers: 0x002e98d2, 0x0037adb2, 0x00627006 |
| 0x003d31c8 | 0x003d31aa | same function |
| 0x003d3280 | 0x003d3244 | **write/refresh splash.bmp**: builds the path then calls the image-export dispatcher **0x0049cc04** (caller 0x00626ff6). 0x49cc04 switches on a format byte `[obj+0x10]` (0 → 0x49c97e, 1 → 0x49cb50) inside the 0x49c000 export module that carries `.png`/`.txt`/`bmp`/`%s%d%s`/`0:/Screenshot/*.png*.bmp` |

So the same module both *reads* and *deletes/rewrites* the custom splash, and the object created
by the shared factory 0x3dabf2 gets its first field set to the literal `L".png"` (0x00cd29f8) —
the image objects are format-agnostic, the extension/format is per file.

Related marker: ASCII `BOOT_SPLASHSCREEN` occurs twice — **0x00216314** (the literal word
0x00e08108 sits at 0x00216310, just before it; the tiny helper 0x00216300 loads it and stores 0
to that byte global, `ldr r1,=0x00e08108 / movs r0,#0 / strb r0,[r1]`, and two ARM veneers
`EA08923A`/`EA182B42` follow the tag at 0x0021632c) and **0x003d3320**, which the splash page loads
at 0x003d3026 (`ldr r1,=0x003d3320`) only to read its first byte, `ldrb r1,[r1]` → 0x42, and pass
it as a stack argument to the vtable call at 0x003d303c. Reading a tag string's first byte as an
integer is odd, so treat this as an unresolved marker rather than a decoded flag. Around
0x003d3046..0x003d3064 the splash page also calls 0x3416d6(0x10), 0x21625e, 0x3b6d2e(0x10, 0)
and 0x216264 — a display/backlight-style enable whose exact meaning is unverified.

### 3. Wallpaper path — read, fallback, and the decode entry point

`f4b_strrefs.py 0x226274` → 0x00225e80 (the getter itself) and 0x00225f26;
`0x2262ac` → 0x00225f38.

- **0x00225e80** `GetWallpaperPath()` = `adr r0, L"0:/.System/wallpaper.bmp"` + `String` ctor +
  return. Callers: **0x002e98da** and **0x0037adb6** — the same two modules that call the
  splash-delete function 0x3d31aa, i.e. one shared "restore/reset visual customization" flow.
- **0x00225f00** `WallpaperManager::Load()`:
  1. releases the previous image at `this+0xC80+0x14` (`[vtbl+4]()`), clears the slot;
  2. resolves `0:/.System/wallpaper.bmp`; if that fails, resolves `0:/.System/oem_wallpaper.bmp`
     (0x225f38) — OEM wallpaper fallback;
  3. on success: arena/allocator thunk `0x408440` with 0x15c, then
     **`0x3dad2a(path, 2, 2)` → the decoded image,** stored back at `this+0xC80+0x14`.
- **0x003dad2a** is the "load an image file into an image object" entry point and it has
  **exactly one BL caller in the whole image: 0x00225f50** (the wallpaper loader). It builds the
  object (0x3fb5d4) and calls **0x003dac56**, which reads the *source surface geometry* from the
  decoded image — width `[src+0x68]`, height `[src+0x6c]`, stride/format `[src+0x78]` — configures
  the destination surface and then blits through `[vtbl+0xc]`. **That is the proven file→pixels
  step: a GUI surface copy, not a framebuffer write.**
- Change flow: `*.jpg|*.jpeg` filter (0x574d78) + `gui_bkgd` (0x574dac) in module 0x00574970 /
  0x00574a7c, plus `Set as Wallpaper` (0x00a0593a) / `Adjust Wallpaper` (0x009fbde2) and the help
  text (0x009fddac) — the device *ingests a JPEG* and produces the retained BMP.
- Neither `wallpaper.bmp` nor `oem_wallpaper.bmp` exists in the 2026-12-29 device backup (only
  `splash.bmp` is there, 391,734 B), consistent with the fallback branch never being satisfied
  on this unit.

### 4. Decoders present in this exact image

| Codec | Evidence (VA) |
|---|---|
| **BMP** | MIME/format table entry `bmp` / `image/bmp` **0x00bcd024 / 0x00bcd02c** (codes in that table: png, jpg/jpeg/jpg, **bmp=03**, gif=04, xbm=05, wbmp=06, 0x00bccfd8..0x00bcd088); extension tables `.SRF/.PNG/.BMP` at **0x003148bc/0x003148c8/0x003148d4**; BMP *encoder* magic `'BM'` (u32 0x00004D42) literal pools at **0x0049c3fc** and **0x0049cc38** in the image-export module; every `splash.bmp`/`wallpaper.bmp` on the volume is a plain BMP |
| **JPEG (IJG jpeg-6b)** | version stamp `6b  27-Mar-1998` @**0x00cc58f5**, `Thomas G. Lane` @**0x00cc61c7**, 20+ IJG error strings 0x00cc58d6..0x00cc6100 (`Invalid JPEG file structure: SOS before SOF`, `Unsupported JPEG data precision %d`, `JPEG datastream contains no image`, …), IDCT/Huffman constant tables at 0x00beec00..0x00bef300 (contains 0xffd8/0xfff6 words, the two `0xFFD8` literal pools in the image are 0x00beed20/0x00beed30) |
| **PNG** | `L".png"` @0x00cd29f8 (default extension of the shared image object), `png`/`image/png` @0x00bccfdc/0x00bccfe4, dashboards ship PNG art (F11), `zlib`-style tables present |

**Which one runs for the splash:** BMP. The path is the file on the volume
(`0:/.System/splash.bmp`), that file is a 24-bpp BMP, and no JPEG marker check exists anywhere on
the splash read path — the JPEG codec is reached from the browse/`*.jpg` input side.

### 5. Exact accepted format and dimensions (verified byte-exactly)

`.System/splash.bmp` from the device backup:

```
offset 0x00: 42 4D            "BM"
offset 0x02: 36 FA 05 00      file size 0x0005FA36 = 391,734
offset 0x0A: 36 00 00 00      bfOffBits  = 54
offset 0x0E: 28 00 00 00      biSize     = 40 (BITMAPINFOHEADER)
offset 0x12: E0 01 00 00      biWidth    = 480
offset 0x16: 10 01 00 00      biHeight   = 272 (+272 → bottom-up)
offset 0x1A: 01 00            biPlanes   = 1
offset 0x1C: 18 00            biBitCount = 24
offset 0x1E: 00 00 00 00      biCompression = BI_RGB
offset 0x22: 00 FA 05 00      biSizeImage   = 391,680 = 480*272*3
```

`391,734 = 54 + 480*272*3` exactly — uncompressed, no row padding (480 is a multiple of 4),
bottom-up, BGR, no palette, no alpha. 480×272 is the panel size the GUI also uses for its
dashboards (`screen_width="480" screen_height="272"`, F11). The splash page draws at native size
and has no scaler; it derives the *placeholder* rectangle from the dimension getters
0x003bd368/0x003bd37a.

### 6. When it is read

| Trigger | Evidence |
|---|---|
| **GarminOS start-up** (app/GUI page stack) | `PageStartupSplash` ctor 0x003d2f58 is instantiated from two page-factory sites, 0x002f34ec and 0x0034ed40; the path is resolved during construction (existence query then `SetSource`) |
| **Shutdown** | `PagePowerDownSplash` (RTTI 0x00c0e0b6) |
| **Settings → preview / change** | `PageSplashScreenPreview` (RTTI 0x00c0f287), `Splash Screen` settings label 0x00a22554, `*.jpg\|*.jpeg` browse filter 0x00574d78, write path 0x003d3244 → 0x0049cc04, delete path 0x003d31aa |
| Failure logging | `VERSPLSCRN Splash Screen Missing` 0x0094fa38, `VERSPLSCRN -%02d %s %0.2f` 0x00047b14 |
| **NOT at bootloader time** | `boot.bin_0x0008_deXORed.bin` contains **zero** occurrences of `splash`, `wallpaper`, or any UTF-16 path to them; it has its own image subsystem (extension table `.SRF/.PNG/.BMP` at 0x000848e8/0x000848f4/0x00084900, and a bitmap-cache dump format `Collages:` @0x00027b57 with `id, sourceType, w, h, totalSize,  bmpUseCount, bmpSize, ` @0x00027b60 and `referringImageEntries` @0x00080100) that serves the update/logo records, not `0:/.System/*` |

Consequence: a custom `splash.bmp` is visible **only after GarminOS reaches its start-up page**;
the pre-GarminOS screen (bootloader/update logo) cannot be changed through this file.

### 7. Where the decoded pixels go

Not to a framebuffer address. The decoded image becomes a GUI image object and is drawn by the
GUI:

- splash: stored in the `SplashScreenImage` widget at `PageStartupSplash+0xd4`
  (`vtbl[+0x10]` = set source, `vtbl[+0x3c]`/`[+0x70]`/`[+0x74]` = state/present calls around
  0x003d303e..0x003d30f6);
- wallpaper: stored at `WallpaperManager+0xC80+0x14` and blitted from there
  (0x003dac56 → `vtbl[+0xc]`, `vtbl[+0x24]`, `vtbl[+0x34]`, `vtbl[+0x3c]`);
- the blit takes the geometry from the decoded surface (`+0x68` w, `+0x6c` h, `+0x78` stride),
  so the GUI composites at the image's own size.

No write of decoded pixels to a fixed RAM/framebuffer VA was found on either path.

### 8. `Attribution_Logos/`

Two independent modules format PNG names under `0:/.System/Attribution_Logos/`:
`%s%u_%s_%s_%s_%u%s` (code @0x00131f7e, function ~0x00131f30) and
`%s%s_S_%u_V_%u%s` (code @0x005f0ff6 and 0x005f10fe). The directory does **not** exist in the
2026-12-29 device backup — nothing was ever downloaded for this unit, so no sample file exists to
test against. The logos are the traffic/content-attribution images
(`CSM.Proto.Auth.ContentAttributionResponse.AttributionRecord.AttributionImage`, 0x00b9e64a).

## Practical consequences for the custom-splash / custom-page goal

- To change the boot splash: write a **480×272, 24-bpp, BI_RGB, uncompressed BMP** to
  `0:/.System/splash.bmp`. No GCD, no Checksum/`.sum` sidecar, no signature — the file is read
  straight from FAT32 by the GUI. (Consistent with F11: the custom-page layer is data, not
  firmware.)
- Keep the file at exactly `54 + 480*272*3 = 391,734` bytes or, at minimum, keep the header
  consistent; the fallback branch (0x003d2fd0 → placeholder) and the `VERSPLSCRN` log lines are
  what a rejected file looks like.
- `wallpaper.bmp` (lock screen) follows the same rules with the `oem_wallpaper.bmp` fallback; the
  device's own "Set as Wallpaper" flow starts from a JPEG in `/Pictures`.
- Nothing on either path touches the pre-GarminOS screen, so a "splash before boot" needs the
  bootloader/logo-record work (REA target #3), not this path.

## Open questions / handoff

1. **BMP pixel-order conversion not located.** The decoder itself (BITMAPINFOHEADER → surface) is
   reached through the generic image-object vtable (`+0x10`) and was not traced to a leaf
   function; `0x003dac56` copies from an *already decoded* source surface. So "24-bpp bottom-up
   BGR is converted to the GUI's internal pixel format" is inferred from the file that works plus
   the copy geometry, not from the conversion loop. Next step: break the image-object vtable
   (factory 0x003dabf2, 158 call sites) and follow `vtbl[+0x10]`.
2. **Encoder parameters.** 0x003d3244 → 0x0049cc04 writes the retained splash file (via the
   0x49c000 export module, `'BM'` pool 0x0049cc38), but which bpp/palette it emits, and whether it
   rescales an arbitrary source JPEG, is not verified. A hexdump of a device-written
   `splash.bmp` after one "Splash Screen → change" cycle would settle it in one boot.
3. **`BOOT_SPLASHSCREEN` semantics.** The two ARM veneers after the ASCII marker at 0x00216314 and
   the byte global 0x00e08108 touched by 0x003d32fc suggest a boot-stage task/flag, not a file.
   Worth one pass with the F4b scanner over 0x00216200..0x00216400 if anyone needs the
   pre-GUI screen.
