# 2026-12-30 — On-device HTML renderer: GarminOS ships a purpose-built GML/HTML mini-engine

**Task:** HTML-renderer seat (Orcherd `rea08`, dispatch `disp-d80bf5506300`, task `task-1c0b19b91fed`) —
does GarminOS contain an HTML/rich-text engine, what triggers it, can arbitrary local HTML reach the screen?
**Agent/Run:** rea08 / vibe, static analysis only, 2026-12-31 (device not touched).
**Status:** done for the engine + input-path question; **not** settled whether a *new* page can be reached
without hijacking a pre-bound help shortcut (see Open questions).

## Headline

1. **Yes — there is a real markup engine in `fw_all.bin` 8.30.** Garmin-proprietary, hand-rolled, HTML-shaped.
   Two independent evidence classes, kept separate:
   - **compiled vocabulary** (UTF-16 token tables): `gml` (document root), `html`, `head`, `meta`, `title`,
     `body`, `h1`–`h6`, `br`, `li`, `ul`, `strong`, `center`, `blockquote`, `indent`, `ins`, `sup`, `sub`,
     `strike`, `big`, `small`, `font`+`size`, `td` + `border`/`bordercolor`/`cellpadding`/`width`, `alt`,
     `embed`, `deprimg`, plus ~20 named entities;
   - **what the renderer is actually fed on this device**: the 251 shipped English help pages use
     `p` (771), `li` (684), `a`+`href` (624), `b` (473), `h1` (245), `h2` (242), `img`+`src` (139), `ol` (139),
     `br` (67), `ul` (58), `sup` (16), `strong` (9) — so those are handled too, even where the token lives
     outside the two tables I mapped.

   Its native document root is **`gml`** (the help-file glob is `*.gml|*.html|*.htm`). Caveat: I found `td` and
   the table *attributes* but **no bare `table` element token** — see §1.
2. **It is not WebKit / not libhtml / not a browser.** Zero hits for `webkit`, `WebKit`, `libhtml`, `text/html`,
   `Content-Type: text/html`. This is a fixed-vocabulary renderer, not an HTML5 parser.
3. **The engine is fed from the user-writable FAT32 volume** — `0:/Help/HelpDefTable.xml`, `0:/Help/<Language>/`,
   and `0:/Tutorials/` — with **no integrity sidecar** (no `.sum`, no manifest) anywhere under `Help/` or
   `Tutorials/`. Replacing or repointing a help page is therefore a *data-file* operation, in the same class as
   F11's dashboards.
4. A **second, unrelated markup vocabulary** (WML/WTAI + CSS2 property names + SVG 1.1 attributes) also lives in
   the image at `0xcb0000–0xd00000`. It is a different string module from the help renderer and I could not tie
   it to a UI entry point inside budget. Do not conflate the two.

## What was done

- Read `01-DOSSIER.md`, `02-RECON.md`, `03-ATTACK-SURFACE.md`, `04-ROADMAP.md`, `docs/REA-BRIEF.md`,
  `findings/2026-12-29-F11-dashboard-page-path.md`, `findings/2026-10-30-F5-fuzz-kit.md` before starting.
- Inventoried the on-device markup corpus from the 2026-12-29 backup (read-only).
- Swept `fw_all.bin_0x02bd_deXORed.bin` for ASCII **and UTF-16LE** markup tokens. All hits below are
  `VA == file offset` (image is base-0).
- Xref'd candidate strings with `refs/tools/f4b_strrefs.py` (ADR/ADDW + literal pools) and, because that tool
  misses these tables, with two ad-hoc scanners written for this seat: a MOVW/MOVT pair reconstructor (found
  **nothing** — see negative results) and a raw UTF-16 null-terminated token scanner (found the tables).
- Disassembled the help module with `capstone` (5.0.7 via `uv run --with capstone`; no system-wide install).

## Artifacts

| File | sha256 | Source |
|---|---|---|
| `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin` (49,421,312 B) | `88056323a39a8de5d93b8b54e5101d7ee05d9f4f8e4f23ff2c524b62c07ec842` | 8.30 GCD stream 0x02bd, deXORed |
| `.System/Diag/html/supported_features.html` (630 B) | `e080c2d3f2e7c8328ae77181f962dc52fae5510e4183d78f5b32f49a6b64b845` | device backup 2026-12-29 |
| `Help/HelpDefTable.xml` (2,960 B) | `d2ffb4f0d1c10c030a11da7a6670da78a3977f07fd84ba09d09504fcfec9ce8c` | device backup 2026-12-29 |
| `Tutorials/en_US.xml` (2,168 B) | `65b2b8b914ddf16b213aae4d4b2284ca6bf2e443ab4c01d0e6df05eaa31c4471` | device backup 2026-12-29 |
| `Help/American_English/audio_books_play.htm` (1,642 B) | `9affbbf8969d32ee421b22cec304b265358c1cbeacf58a5182a75f3b72e1c2b9` | device backup 2026-12-29 |

No new tool scripts were committed; the two ad-hoc scanners are inline in the commands recorded below.

## Results

### 1. The engine's table of element/attribute names (UTF-16LE, contiguous)

`0xcda552–0xcda81e` — one null-separated block, the parser's token vocabulary:

```
0xcda552 gml      0xcda55a h1     0xcda560 h2     0xcda566 h3     0xcda56c h4
0xcda572 h5       0xcda578 h6     0xcda57e frac12; 0xcda58e frac14; 0xcda59e frac34;
0xcda5ae pound;   0xcda5bc divide; 0xcda5cc yen;   0xcda5d6 micro; 0xcda5e4 nbsp;
0xcda5f0 cent;    0xcda5fc embed   0xcda608 td     0xcda60e deprimg 0xcda61e cellpadding
0xcda636 strong   0xcda644 width   0xcda650 li     0xcda656 label  0xcda662 control
0xcda672 ul       0xcda678 iconbutton 0xcda68e colorbutton 0xcda6a6 br 0xcda6ac border
0xcda6ba bordercolor 0xcda6d2 alt  0xcda6da index  0xcda6e6 body
```

A second block at `0xcda6f4–0xcda81e` (`system_kbd`, `predefined`, `highlighted`, `lang_id`, `keyboard`,
`code_page`, `display_style`, `trans_name`, `layout_type`, `level`, `group`, `header`, `diacritics`,
`keyboards`, `levels`, `bit`, `col_count`) is the soft-keyboard / language-table vocabulary, i.e. the same
translation module — not markup.

Companion vocabulary (same UTF-16 table style, other offsets):

```
0xcd3ede meta    0xcd3ee8 sub      0xcd3ef0 strike   0xcd3efe searchable 0xcd3f14 title
0xcd3f20 blockquote 0xcd3f36 size  0xcd3f40 big      0xcd3f48 small      0xcd3f54 html
0xcd3f5e sup     0xcd3f66 center   0xcd3f74 ins      0xcd3f7c indent     0xcd3f8a font
0xcd3f94 lnst
0xcd3e0e raquo;  0xcd3e1c ldquo;   0xcd3e2a rdquo;   0xcd3e38 lsquo;     0xcd3e46 rsquo;
0xcd3e54 hellip; 0xcd3e64 &ellipsis; 0xcd3e7a &plusminus; 0xcd3e92 &dot; 0xcd3e9e middot;
0xcd3eae iquest; 0xcd3ebe &pilcrow; 0xcd3ed2 copy;   0xcd3e00 laquo;     0xcd3df0 plusmn;
```

Reading. The two blocks together give a text-formatting vocabulary (headings to `h6`, `p`, `br`, bold/strong,
`sup`/`sub`/`strike`/`ins`, `center`/`blockquote`/`indent`, relative `font size`/`big`/`small`, `ul`/`li`,
`href`, `img`-family `deprimg`/`embed`/`alt`), a table vocabulary (`td` at `0xcda608` plus `border`,
`bordercolor`, `cellpadding`, `width`, `col_count`), and a Garmin widget vocabulary (`control`, `label`,
`iconbutton`, `colorbutton`, `index`) — i.e. `gml` is a single document format carrying both document text and
UI widgets. Entities are a fixed literal list (`&nbsp;` `&amp;` `&gt;` `&quot;` `&copy;` `&laquo;` `&raquo;`
`&ldquo;` `&rdquo;` `&lsquo;` `&rsquo;` `&hellip;` `&middot;` `&iquest;` `&pilcrow;` `&plusmn;` `&frac12;`
`&frac14;` `&frac34;` `&pound;` `&divide;` `&yen;` `&micro;` `&cent;`), not an SGML entity processor.
There is **no** `div`, `script`, `form`, `input`, `select`, `span`, `marquee`, or CSS property in either block.

**Coincidence control.** A naive whole-image UTF-16 token grep also "hits" `href` at `0xccf684`, `src` at
`0xccf4b4`, `text` at `0xccfb9c` and `table` at `0xcd5468`. Dumping their neighbourhoods shows they belong to
other tables and are **not** markup: `0xccf4b4`/`0xccf684` sit in the **GPX** key table (`desc`, `ele`, `time`,
`link`, `trk`, `rte`, `groundspeak:*`), `0xccfb9c` is `groundspeak:text`, and `0xcd5468` is the tail of
`icon_table` followed by an `INSERT INTO %s ( position, type, index_attribute, text_attribute )` statement.
The `<table>` element token is therefore **not** evidenced in the compiled vocabulary; only cells/attributes are.
`href` is real for the renderer via the shipped corpus (624 uses) but its token was not located.

### 2. The help subsystem that drives it (code sites + data paths)

String pool of the help module, `0x5a3433–0x5a3cd4`:

```
0x5a34f0 '0:/Help/HelpDefTable.xml'
0x5a392c '0:/Help/'          0x5a3940 '%s%s%s%s'     0x5a3958 '*.gml|*.html|*.htm'
0x5a3990.. 'HELP_SHORTCUT_TRAFFIC_NA', _TRAFFIC_ATL, _SYSTEM, _SECURITY, _NAVIGATION, _TIME,
           _LANGUAGE, _DISPLAY, _MAP, _PROXIMITY, _BLUETOOTH, _DRIVER_INFO, _TRUCK_PROFILE,
           _FUEL_REPORT, _VEHICLE_PROFILE, _TRF_TRAFFIC_TIPS, _TRF_DISCONNECTED,
           _TRF_LAST_UPDATED, _TRF_POOR_RECEPTION, _TRF_SEARCHING, _TRF_NO_SUBSCRIPTION,
           _TRF_DISABLED, _TRF_WAITING_FOR_DATA, _SEARCH_TIPS, _SMARTPHONE_LINK,
           _TRACKER_MAIN_PAGE, _TRACKER_PROFILE   (ASCII, 0x5a3990–0x5a3cf4)
```

Those `HELP_SHORTCUT_*` names are the `<Index>` keys of the on-device `Help/HelpDefTable.xml`. The mapping is
`<Index>HELP_SHORTCUT_X</Index> → <FileName>some_page.htm</FileName>`, e.g.
`HELP_SHORTCUT_TIME → settings_units_time.htm`, `HELP_SHORTCUT_TRF_POOR_RECEPTION →
POPUP_Traffic_poor_reception.htm`. Counts measured: the XML holds **22 `<Set>` entries / 22 distinct `<Index>`
/ 20 distinct `<FileName>`** (two pairs share a filename); the firmware's own pool holds **27 distinct
`HELP_SHORTCUT_*` names in the whole 49 MB image**. They do not match exactly:

- in firmware, absent from this `HelpDefTable.xml` (6): `_SYSTEM`, `_SECURITY`, `_DRIVER_INFO`, `_TRUCK_PROFILE`,
  `_FUEL_REPORT`, `_VEHICLE_PROFILE`;
- in `HelpDefTable.xml`, absent from the firmware (1): `HELP_SHORTCUT_ABOUT_DEVICE` — zero occurrences in 8.30,
  so that index is either newer than this build or resolved elsewhere.

Code (Thumb, disassembled with capstone):

| VA | What it is |
|---|---|
| `0x5a33b4` | `push {r4,r5,lr}; sub sp,#0x5c` — ctor of the help-definition object. `adr r1,#0x130` at `0x5a33be` → **`0x5a34f0` = `"0:/Help/HelpDefTable.xml"`**, passed to `bl 0x405aa2` (a `std::string`-ctor-shaped helper: `(dst, src, -1)`; the module is C++-style, every buffer goes through 0x405aa2/0x405a2a/0x405a72/0x405ade). Then `bl 0x46c1fa` (load file into buffer), `bl 0x5b5ca4` (XML parse), `bl 0x5755e8` (post-load hook). |
| `0x5a35e8` | builds the page path: `bl 0x51fe0c`, `adr r1,#0x340` → **`0x5a392c` = `"0:/Help/"`**, fmt string `0x5a3940` = `"%s%s%s%s"`, then `adr r1,#0x33c` → **`0x5a3958` = `"*.gml\|*.html\|*.htm"`**, `bl 0x3d6b64` (open/stat, return `==1` checked). |
| `0x5a346a`, `0x5a35c8` | further `0:/Help/` and ctor call sites in the same module |
| `0x540e36`, `0x540ec2`, `0x540f14` | second cluster of `0:/Help/` referrers (help UI / navigation) |
| `0x56b0ec`, `0x56b2c0` | third cluster (`0:/Help/`, plus `Help_File_Main.htm`) |
| `0x5d01b8` | `0x5d04c4` = `"0:/Help/"`, a `0:/Help/<lang>/Help_File_Main.htm` builder |
| `0x4557ce`, `0x48ff36` | `"Help_File_Main.htm"` (UTF-16, two sites) |
| `0x6b8d02` | help-file **metadata** parser. `0x6b8de2 adr r1,#0xac` → **`0x6b8e90` = `"*.html\|*.htm"`**, passed to `bl 0x3d655a` (directory glob); on a hit it calls `bl 0x3d6242` then `bl 0x3d655a` with `0x6b8e14` = `="` — i.e. it greps `attr="value"` out of the file's `<meta>` line. |
| `0x6b8a8a`, `0x6b8ad6` | read the metadata keys: `0x6b8e20` = `ver`, `0x6b8e28` = `VersUnknown`, `0x6b8e40` = `gpn`, `0x6b8e48` = `PartUnknown`, and `0x6b8e68` = `American_English` (fallback language dir) |

Language directory names are a table too, `0xcd4154–0xcd42c0` (30 entries): `Arabic`, `Japanese`, `Taiwanese`,
`Chinese`, `Portuguese`, `Czech`, `Turkish`, `British_English`, `American_English`, `Polish`, `Danish`,
`Finnish`, `Thai`, `Greek`, `Korean`, `Norwegian`, `Slovakian`, `Italian`, `Romanian`, `Lithuanian`,
`Slovenian`, `Ukrainian`, `Estonian`, `Bulgarian`, `Hungarian`, `Russian`, `Croatian`, `Latvian`, `German`,
`Hebrew`. The volume carries **35** language dirs under `Help/`, so they are not a 1:1 set: 6 directories have no
compiled name (`Afrikaans`, `Brazilian_Portuguese`, `Dutch`, `French`, `Spanish`, `Swedish`) and `Thai` is
compiled with no directory — the two sets are simply not reconciled. The Tutorial element
vocabulary is in the same table (`0xcd4052 Tutorial`, `0xcd3fd0 Slide`,
`0xcd3fdc BackgroundImage`, `0xcd402c SubHeading`, `0xcd4064 Duration`, `0xcd4042 Padding`,
`0xcd3ffc MinTextSize`, `0xcd4014 MaxTextSize`, `0xcd40ae SlideProperties`, `0xcd4118 Bullet`,
`0xcd4130 STR_TUTORIAL_NAME`, `0xcd4076 Caption`, `0xcd4086 SortOrder`, `0xcd409a TextColor`,
`0xcd40f2 UnsupportedLocales`) — i.e. **the same renderer draws the /Tutorials slide deck**, whose on-device
XML I read (`Tutorials/en_US.xml`: `Heading`/`SubHeading`/`Bullet`/`BackgroundImage`/`Time`/`Duration`).

### 3. What the volume actually feeds it

| Path | Size | Content |
|---|---|---|
| `Help/` | 36 MB | `HelpDefTable.xml` + **35 language dirs × 251 `.htm`** + `images/` (57 PNG). 9,021 `*.htm*` files on the volume. |
| `Tutorials/` | 9.8 MB | `en_US.xml` + 21 PNG slides + 35 `*.glx` language files + 7 locale dirs (`DE DK FI FR GB IT SE`) |
| `.System/Diag/html/supported_features.html` | 630 B | UTF-16LE, `<html><br><b>Supported Features</b><br><br>Part Number: 006-D2617-00…`, no CSS, no table |

Measured tag vocabulary of the 251 English help pages (so this is what the renderer is *proven* to be fed):

```
tags   : p 771, li 684, a 624, b 473, html/head/meta/body 251 each, h1 245, h2 242,
         img 139, ol 139, br 67, ul 58, sup 16, strong 9
attrs  : href 624, title 251, http-equiv 251, content 251, searchable 244, gpn 244, ver 244,
         src 139, width 2, height 2
entities: &nbsp; 260, &gt; 182, &quot; 14, &amp; 5
```

and the files are real HTML: UTF-8-with-BOM, CRLF, e.g. `audio_books_play.htm`
`<h1>…</h1><p>…<a href="audio_books_load.htm">…</a><ol><li>Select <b>Apps &gt; Audible</b>` +
`<img src="../images/audible_play.png">`. Files carry `gpn`/`ver`/`searchable` in the `<meta>` tag — read by the
`0x6b8d02` parser above.

**Integrity:** `find Help Tutorials -name '*.sum'` → nothing. There is no checksum, no manifest, no signature
over the help or tutorial corpus. (Contrast: `Voice/*.sum` = u32 additive sum, F5; dashboards carry the unknown
`0x10` header word, F11.) So `Help/` and `Tutorials/` are plain text data on a FAT32 volume the host can write.

### 4. What *writes* markup (so markup is a first-class internal format)

Firmware also **emits** HTML/GML, which is why the tokens appear in emitter templates rather than only in
parser tables:

| VA | Template |
|---|---|
| `0x415c` | `<html>%s</html>` |
| `0x4638` | `<br/>` `<b>` `&apos;` `'` `&amp;` `&` `<html>` `</b></html>` `<big>` `</big>` |
| `0x11835c` | `<html>` `</b>` `<br /><br /><b>` `</b><br /><br />` `</html>` |
| `0x12f3ac` | `<html><right>` `<html>` `</font></b><br/>` `<b><font size=+3>` `%s%s%s%s` `</font>` `<font size=+1>` `</right></html>` |
| `0x154c80` | `<html><b>%s</b></html>` |
| `0x5267d4` | `</font><br><br>` `<ul>` `%d` `<li><a href="#` |
| `0x60877a` | `</a>` `<a` ` href="template.` ` href="replacement` `</span></html>` |
| `0x714360` | `<columns>` `</columns>` `&nbsp;&nbsp;&nbsp;`, then `0:/Garmin/LEX_PKG/`, `Bilingual Dictionary`, `.bdlgnd` — the **language-guide** page, same renderer |
| `0xaaec34` | `0:/.System/Diag/html/supported_features.html` then `<html><br><b>Supported Features</b><br><br>` then a run of `0:/Garmin/DeviceConfig_*.xml` paths — the **Diag menu writes** that page; it is a *writer* path, not proof of on-screen display |

### 5. The unrelated WML/CSS/SVG vocabulary (do not confuse)

`0xcb0000–0xd00000` holds a distinct, dense module (6,621 printable runs / ~6,100 tokens) with
WAP/WAE material: `-//WAPFORUM//DTD`, `WML`, `wta-wml`, `wtai://`, `wtaev-cdma`, `EVENTTABLE`,
`application/vnd.wap.wmlc`, `sys:bindFromHref`, `sys:bindToHref`, `sys:dataIf`, `sys:flowLayout`,
`sys:layoutDirection`, `xlink:href`, `onenterbackward`, `no-cache`, `iname`/`ivalue`/`emptyok`/`maxlength`
(WML input), **CSS2 property names** (`font-family`, `letter-spacing`, `word-spacing`, `line-through`,
`image-rendering`, `clip-path`, `inline-table`, `table-row-group`…), and **SVG 1.1** attributes
(`gradientTransform`, `text-anchor`, `animateTransform`, `arabic-form`, `dvs:stroke-font`) plus
`http-equiv`, `Content-Type`, `tabindex`, `accesskey`, `mousemove`, `nowrap`, `columns`.
This is a second markup vocabulary with no located UI entry point in this budget. It is recorded, not claimed.

### Negative results (worth recording so nobody re-derives them)

- No `webkit` / `WebKit` / `libhtml` / `text/html` / `Content-Type: text/html` anywhere in `fw_all.bin`.
- `searchable`, `HelpDefTable`, `.htm`, `gpn`, `&nbsp;`, `<html>` have **zero ASCII** occurrences; they exist
  only as **UTF-16LE**. `strings`/ASCII sweeps of this image will silently miss the entire markup subsystem.
- **No absolute pointer in the whole image points at any of these strings** (searched u32 LE for 11 of them:
  zero hits) and no MOVW/MOVT pair reconstructs them either. The tag tables are addressed as
  `base + index` off a single base register, so `f4b_strrefs.py` — the tool that works for the ASCII string
  pool elsewhere in this image — finds only the *help module* strings (ADR at `0x5a33be`, `0x5a35fe`, `0x5a3618`,
  `0x6b8de2`, `0x6b8a98`) and misses the parser tables at `0xcda5xx` / `0xcd3exx` entirely.

## Answer to the dispatch question

**Engine: yes.** A Garmin-proprietary GML/HTML mini-renderer, fed by a fixed tag/entity vocabulary
(`0xcda552`, `0xcd3ede`), driven by a C++ help module (`0x5a33b4` … `0x5a3cd4`) that loads
`0:/Help/HelpDefTable.xml`, resolves a `HELP_SHORTCUT_*` index to a filename, builds
`0:/Help/<Language>/<FileName>` from `"%s%s%s%s"`, globs `*.gml|*.html|*.htm`, and parses `gpn`/`ver`/`searchable`
out of `<meta>`. Same engine draws the `/Tutorials` slide deck and the `/Garmin/LEX_PKG` language guide.

**Trigger: a help-shortcut binding.** The device maps a UI context (settings pages, traffic popups, tracker
pages — 27 `HELP_SHORTCUT_*` names compiled into the image, of which 21 are bound in the shipped
`HelpDefTable.xml`) to a help filename; pressing the help affordance on that screen renders that file. Tutorials are a second trigger (slide deck playback, i.e. demo
mode). Neither is a user-editable "open this file" path.

**Arbitrary local HTML: yes in principle, and it is a zero-firmware data path — with one unproven step.**

- The corpus lives on writable FAT32 with no checksum, manifest or signature (verified by `find … -name '*.sum'`).
- Every page address is composed from `HelpDefTable.xml` + language-dir name + filename, all plain data.
- Therefore the cheap move is: keep a shipped `FileName` and replace *its contents*
  (`Help/American_English/<existing>.htm`) with custom markup, or repoint `<FileName>` at a new `.htm` inside a
  language dir. Either way the firmware renders it unchanged and nothing is patched, flashed, or GCD'd.
- The unproven step is only *reachability of a page nobody bound*: a brand-new page with no `HELP_SHORTCUT_*`
  index needs an existing binding reassigned, or a click-through from a page that is already bound
  (links work: `href` is in the vocabulary and shipped pages link to each other, and the shipped corpus is a
  self-linked graph of `Contents_*.htm` hubs and per-feature articles). So: reachable, but via a hijacked
  shipped entry, not via a menu entry of its own.

Ranking against F11: **F11 (dashboards) remains the better custom-page path** — `.dshb` is one self-contained
file with images baked in, whereas this path needs a `HelpDefTable.xml` edit *and* leaves 250 sibling pages in
place. This engine's real value is (a) a second, independent, checksum-free renderer to fuzz, and (b) rich text
inside a Help page, which is more expressive than a dashboard XML for prose.

## Open questions / handoff

1. **Reachability test (device, 10 min).** Copy `Help/American_English/brightness.htm` aside, replace its body
   with `<h1>Hi</h1><b>bold</b><ul><li>one</li></ul>`, reboot, press Help on
   the matching settings screen. That single test settles (a) no integrity gate, (b) `h1`/`b`/`ul` render without
the shipped styling, (c) whether an unknown/unexpected tag silently drops or corrupts layout. Needs a charged pack / powered hub (F12).
2. **Which `HELP_SHORTCUT_*` is reachable with the fewest taps** and gives the most screen area — the traffic
   popups (`_TRF_*`) are probably easier than a settings page. Only 20 filenames are distinct across the 22
   `<Set>` entries in `HelpDefTable.xml`, so 22 bindings total cover the whole addressable help surface of this
   build; 6 firmware-side names (`_SYSTEM`, `_SECURITY`, `_DRIVER_INFO`, `_TRUCK_PROFILE`, `_FUEL_REPORT`,
   `_VEHICLE_PROFILE`) have **no** binding and therefore no page.
3. **Layout engine limits**: I have the token set, not the line-breaking/measurement code. Is there a
   `MinTextSize`/`MaxTextSize` clamp for help pages the way there is for Tutorial slides (`0xcd3ffc`)? That
   determines whether a custom page can use full 480×272 and arbitrary font sizes.
4. **The `*.gml` extension**: no `.gml` file exists on the volume, yet it is first in the glob. Find what ships
   `.gml` (probably a firmware-embedded or Garmin-Express-only guide) — it is the native format and may expose
   tags the `.htm` corpus never uses.
5. **WML/CSS/SVG module (`0xcb0000–0xd00000`)**: identify its consumer. If it is a live browser engine reachable
   from any UI, it is a much bigger attack surface than the fixed help renderer. Not started.
6. **Parser fuzz target**: this is a second, checksum-free, `RTL_Trap`-observable input path (F5 oracle). A
   500-line mutator over `.htm` tokens with the device as oracle is a cheap follow-up.
