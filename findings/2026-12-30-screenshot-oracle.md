# 2026-12-30 — Screenshot subsystem as a verification oracle

**Task:** REA `screenshot-oracle` (dispatch `disp-8edc8abe8e30`, seat rea05)
**Agent/Run:** orcherd seat `rea05` — static analysis only, no device access
**Status:** done (writer/format/volume solved; the enable-gate and the filename counter stay open)

## What was done

1. **String sweep** of `fw_all.bin` (both byte-orders), `boot.bin` and `nuvi830.gcd`.
   `Screenshot` appears **0 times as ASCII** and **7 times as UTF-16LE** in `fw_all.bin`
   (0 in `boot.bin`; the 7 `nuvi830.gcd` hits are the same bytes, the GCD embeds the XORed
   `fw_all` stream). All 7 hits are accounted for below.
2. **Xref scan** with `refs/tools/f4b_strrefs.py` (ADR/ADDW PC-relative + literal-pool) for
   every hit, then a **whole-image caller scan** for `BL` (Thumb T1/T2 and ARM `cond 1011`)
   plus `MOVW/MOVT` materialisation scans. The image is base-0, so every address below is
   `VA == file offset` (confirmed: 6 independent `adr` hits land exactly on UTF-16 string
   starts in `fw_all.bin`).
3. **Targeted disassembly** of the writer, its caller, and the directory reader.
   `capstone` is unavailable on this host (`python3 -m pip` → *No module named pip*, no `pip`
   on PATH), so disassembly was done with **LLVM 23.1.7** (`llvm-mc --disassemble
   --triple=thumbv7` / `llvm-objcopy -I binary -O elf32-littlearm` + `llvm-objdump -d`).
4. **Device backup check** (read-only): `/mnt/media/garminageddon-backups/2026-12-29/device-root/`
   has **no `Screenshot/` and no `Garmin/Screenshot/` directory**, and `Garmin/GarminDevice.xml`
   (40,509 B) contains no `Screenshot` feature tag or folder entry — the feature has never been
   used on this unit, so there is no sample file to inspect.
5. Wrote `refs/tools/screenshot_watch.py` (see Artifacts) and exercised it against synthetic
   fixtures (PNG 480×272 RGB8, BMP 480×272 24bpp).

## Artifacts

| File | sha256 | Source |
|---|---|---|
| `refs/tools/screenshot_watch.py` (new, 361 lines) | `72ffa90b8ad2d8769d4f4937cb64dc699184370dd28991eece16235df067fc83` | this task |
| `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin` | `88056323a39a8de5d93b8b54e5101d7ee05d9f4f8e4f23ff2c524b62c07ec842` | F1 extraction (input) |
| `refs/firmware/006-B1371-00_8.30/streams/boot.bin_0x0008_deXORed.bin` | `7296b3eb4ad0a4b1669ad95e34433883412e4e25fc51635d4e441054fe5b7509` | F1 extraction (input) |
| `refs/firmware/nuvi830.gcd` | `0cd5f029712b0fcf1b14393002201bc79a30ac91cc9c6ce2e35aaa13b69e3017` | Garmin CDN (input) |

## Results / conclusions

### 1. Strings (UTF-16LE, `fw_all.bin`, VA == file offset)

| VA | String | Role |
|---|---|---|
| `0x0044c2a8` | `.png` | writer: file extension |
| `0x0044c2b4` | `1:/Garmin/Screenshot/` | writer: destination on volume 1 |
| `0x0044c2e0` | `%s%d%s` | writer: name template = dir + decimal + ext |
| `0x0044c2f0` | `0:/Screenshot/` | writer: destination on volume 0 |
| `0x0049c868` | `.txt` | reader helper `0x49c44e` |
| `0x0049c874` | `.bmp` | reader helper `0x49c44e` |
| `0x0049c880` | `0:/Screenshot/` | reader: directory |
| `0x0049c8a0` | `*.png` | reader: pattern 1 |
| `0x0049c8ac` | `*.bmp` | reader: pattern 2 |
| `0x0049c8c0` | `%s%s` | reader: dir + filename |
| `0x0049c8cc` | `Screenshot` | string-keyed resource looked up lazily by `0x49c67e` |
| `0x00a04f64` | `Screenshot` | help-topic label |
| `0x00a04f88` | `Touch the camera button to save a screenshot to the Screenshot folder on the Garmin drive.` | help text — **names the trigger** |
| `0x00a219d8` | `Screenshot` | UI string-table entry (alphabetical neighbours `Scrub`, `Sea`) |

### 2. Trigger: an on-screen camera button

`0xa04f88` is the only user-facing instruction in the whole image and it names the trigger
explicitly: *"Touch the camera button to save a screenshot to the Screenshot folder on the
Garmin drive."* Nothing else in the image mentions a screenshot trigger (no key chord or
long-press text, and `GarminDevice.xml` exposes no such command over USB). The `Screenshot`
label at `0xa04f64` sits immediately before that sentence and at `0xa219d8` in the UI string
table, i.e. the button/topic is a normal UI string, not a diag-mode string.

### 3. Writer: `0x0044c1b0` (Thumb), the only code that builds a `Screenshot/` write path

`f4b_strrefs.py` shows exactly six `adr` hits, all inside `0x44c1b0`:

```
adr@0x44c1d6 -> 0x44c2a8  ".png"
adr@0x44c1dc -> 0x44c2b4  "1:/Garmin/Screenshot/"
adr@0x44c1de -> 0x44c2e0  "%s%d%s"
adr@0x44c1f0 -> 0x44c2a8  ".png"
adr@0x44c1f6 -> 0x44c2f0  "0:/Screenshot/"
adr@0x44c1f8 -> 0x44c2e0  "%s%d%s"
```

Disassembly (absolute branch targets resolved):

```
0x0044c1b0  push {r4,r5,r6,r7,lr} ; sub sp,#0x2c
0x0044c1b4  mov r4,r0            ; this
0x0044c1b8  mov r7,r1            ; arg1 = "use card" flag
0x0044c1ba  mov r5,r2            ; arg2 = "notify/beep" flag
0x0044c1ca  cmp r7,#0
0x0044c1cc  beq 0x0044c1e8       ; -- internal volume branch --
   [card] 0x0044c1ce blx 0x00582210 ; 0x0044c1d2 blx 0x0026e5d8   (decimal taken from r1)
           0x0044c1d6 adr r2,".png" ; str r2,[sp]
           0x0044c1dc adr r2,"1:/Garmin/Screenshot/"
           0x0044c1de adr r1,"%s%d%s"
           0x0044c1e2 bl  0x00405c56     ; format(buf,"%s%d%s",dir,n,ext)
   [internal] 0x0044c1e8 blx 0x00582210 ; 0x0044c1ec blx 0x0026e5d8
           0x0044c1f0 adr r2,".png" ; str r2,[sp]
           0x0044c1f6 adr r2,"0:/Screenshot/"
           0x0044c1f8 adr r1,"%s%d%s"
           0x0044c1fc bl  0x00405c56
0x0044c200  bl 0x00405b02 ; bl 0x003d5cda   ; open/create + write path
0x0044c224  bl 0x005c84e0                   ; data-source call on this+0x54
0x0044c23a  bl 0x0049bff0 ; bl 0x0049cc04   ; buffer plumbing
0x0044c254  cmp r5,#0
0x0044c25a  blne 0x003e1472(1)              ; post-save notify when arg2 != 0
```

Conclusions from the code:

- **The name is `<dir><decimal><ext>`**, i.e. `%s%d%s` with `dir ∈ {0:/Screenshot/,
  1:/Garmin/Screenshot/}` and `ext = ".png"`. Both branches use the *same* `.png` literal;
  the branches differ **only** in destination volume.
- **The destination is volume-selective**: `ldrb r1,[this,#0x5]` decides card (`1:`) vs
  internal (`0:`) — the object carries a "prefer card" byte, so this is a destination policy,
  not a format switch.
- **Format is PNG.** `<dir><n>.png`; and the image really does contain a PNG encoder:
  1,104 × PNG signature (`0x2b30b4`, `0x5881f8`, …), libpng error strings
  (`Incompatible libpng version in application and library`,
  `png_write_info was never called before png_write_row.`,
  `Unknown filter heuristic method` — 0x57f0xx–0x582xxx) and zlib (`zlib error` @ `0x58821c`,
  `Unknown compression type`). So the writer hand-off at `0x44c224` feeds libpng.
- Only caller: `bl@0x0044c292`, inside the tiny wrapper `0x0044c274`, which flushes a
  *pending* byte and passes `ldrb r1,[this,#0x5]` + `ldrb r2,[this,#0x2c]`.
  `0x44c274` itself has **no `BL`/`BLX`-immediate caller anywhere in the 49,421,312 B image**
  (Thumb and ARM scans), i.e. the screenshot object is dispatched indirectly.

### 4. Reader: the device also consumes `0:/Screenshot/*.png` and `*.bmp`

`0x0049c550` opens the directory `0:/Screenshot/` (`adr@0x49c558`), enumerates `*.png`
(`adr@0x49c578`, again `adr@0x49c5b4`) and `*.bmp` (`adr@0x49c610`, again `adr@0x49c66a`),
caps the list at 100 entries (`cmp r4,#0x64`), builds `%s%s` full paths
(`adr@0x49c62e` dir, `adr@0x49c630` -> `%s%s`) and calls `0x0049c44e` per entry.
`0x49c44e` derives `.txt` (`adr@0x49c468` -> `0x49c868`) and `.bmp` (`adr@0x49c474` ->
`0x49c874`) names from that path. `0x0049c67e` lazily resolves a string-keyed resource named
`Screenshot` (`adr@0x49c696` -> `0x49c8cc`; 0xa0-byte alloc via `0x408440`; name lookup via
`0x43f4b6`; called from `0x406f58`, `0x49c04c`, `0x49cbea`).

Meaning for us: the firmware can **read back** `0:/Screenshot/*.png|*.bmp` (and treats a
`.txt` sidecar and `.bmp` as related names), so a screenshot placed there by the host is
consumable by the device — useful both as an oracle and as an input-injection vector.
Note the reader only ever scans **volume 0**, while the writer can pick `1:`. Like the
writer, `0x49c550` has no `BL`/`BLX`-immediate caller.

### 5. It writes to the visible FAT volume

The path is volume-rooted (`0:/…`, `1:/…`), i.e. the same FAT32 volume the host sees over USB
MSC — not `.System` internals. Volume mapping is confirmed from the image itself:
`0:/Garmin/GarminDevice.xml` @ `0x008dc70` and `0:/Garmin/DeviceConfig_*.xml` @ `0xaaece8…`
exist at the **internal** volume root in the backup (`Garmin/GarminDevice.xml`,
`Garmin/DeviceConfig_*.xml`), while `1:/Garmin/GMAPSUPP.UNL` @ `0xac418c` and
`1:/Garmin/JCV/` @ `0x951208` are card-only artifacts. So `0:` = internal ("the Garmin
drive"), `1:` = SD card.

Combined with the help text ("…the Screenshot folder on the Garmin drive"), the expected
result of a button press is **`<internal>:\Screenshot\<n>.png`**, and the card variant is
**`<card>:\Garmin\Screenshot\<n>.png`**.

### 6. Gating: not resolved (no evidence either way)

- There is **no string-keyed enable switch**: 0 ASCII/UTF-16 occurrences of any
  `screenshot*` identifier other than the 7 accounted for above, and `GarminDevice.xml`
  advertises no `Screenshot` feature/`<Folder>`, so the device does not expose it over USB.
- The writer has no direct caller, so the "who may call it" gate lives in an indirect
  dispatch table that this image does not let us resolve by pointer value.
- **Do not assume it is always available.** The operational test is one button press plus
  `screenshot_watch.py --list`.

### 7. Negative results (so nobody re-derives them)

- ASCII `.BMP`/`.PNG` at `0x003148d4` belong to the resource-bitmap loader
  (`ldr`/`entry` table `SRF`/`PNG`/`BMP` next to code at `0x3148xx`), **not** screenshots.
- `boot.bin` contains no screenshot strings at all; the subsystem is in `fw_all.bin` only.
- The camera strings at `0x60d6bc…0xcde2xx` (`mycamera.db`, `camera_metadata`, …) are
  **traffic cameras**, unrelated.

### 8. Procedure — using the screenshots as a verification oracle

1. Mount the device (or the card) read-write; note the mount point.
2. `python3 refs/tools/screenshot_watch.py --root <mount> --list`
   → shows what exists. Empty/absent `Screenshot/` means no capture has happened yet.
3. On the device, press the camera button (per `0xa04f88`). If no camera icon is visible,
   look for a `Screenshot` entry in the settings/help pages (labels `0xa04f64`, `0xa219d8`);
   the gate is **not** characterised by this task — record what you see.
4. `python3 refs/tools/screenshot_watch.py --root <mount> --watch --copy-to ./caps`
   (or `--snapshot base.json` before the change and `--diff base.json` after it).
   It prints one line per new file: name, bytes, format, `WxH`, sha256 prefix; `--json`
   gives machine-readable records; `--copy-to` stashes a byte-exact copy.
   A file is reported only once its size has been stable for `--settle` seconds **and** the
   container parses to completion (PNG chunk walk to `IEND`, BMP `bfSize` match), so a
   half-written capture is never used as evidence.
5. Keep the receipt (`<name> <sha256> <WxH>`) with the finding that motivated the capture:
   that pair — hash plus geometry — is the proof of exactly what was on the panel.

Verified locally: fixtures PNG 480×272 RGB8 and BMP 480×272 24bpp are reported as
`480x272`; a truncated PNG (missing `IEND`) is **not** reported; a file written in 300-byte
trickles is reported once complete and its copy is byte-identical (`cmp` clean).

## Open questions / handoff

1. **Filename counter.** The decimal in `%s%d%s` comes from `r1` after the two `blx` calls
   (`0x44c1ce`/`0x44c1d2`). Both resolve into an interworking/library area, and the veneer
   literal is not decodable under the base-0 assumption:
   `0x00582210` = `e51ff004` (`ldr pc,[pc,#-4]`) → word at `0x00582214` = `0xffff1035`
   (invalid address), while the veneer immediately before it (`0x00582208`, same `e51ff004`
   marker) holds a valid Thumb pointer `0x001b6401` -> `0x001b6400`. That looks like
   **runtime-patched veneers** (or a non-base-0 section for cross-region calls). Worth its
   own finding — it blocks *any* cross-region callee resolution, not just this task. Practical consequence: whether the first file is `1.png`
   or something else is unknown until the first real capture; the watcher records it.
2. **Enable gate.** Not found (see §6). Candidates to test on-device: a settings toggle
   labelled `Screenshot`, or the camera button appearing only on certain pages. One
   `--list` before/after settles it empirically.
3. **Directory creation.** Unknown whether `0:/Screenshot/` is created on demand by the
   writer or must pre-exist. If a capture produces no file, pre-creating `Screenshot/` is the
   obvious next experiment.
4. **`.txt` companion.** `0x49c44e` appends `.txt` and `.bmp` to each enumerated name; the
   `.txt` sidecar's role for PNG captures is unexplained (metadata? a different, older
   `.bmp`+`.txt` screenshot format?).
5. **Direct-write path.** `0x44c200` → `0x003d5cda` is the generic file open/write used here;
   the framebuffer read is behind `0x005c84e0` on `this+0x54`. Not traced further — the
   pixels-per-row / rotation handling would be needed only to predict PNG dimensions.
