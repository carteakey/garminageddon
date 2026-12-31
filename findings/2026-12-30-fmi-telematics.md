# 2026-12-30 — FMI / ESLP fleet-telematics transport

**Task:** REA seat rea01, slug `fmi-telematics` (dispatch `disp-95aea93b5047`) — is the FMI/ESLP
lead a usable external-device control channel on the nüvi 2595?
**Agent/Run:** rea01 (Mistral Vibe), static analysis only, offline.
**Status:** done (with two explicitly unresolved items: FMI wire protocol grammar and FMI transport
binding — both blocked on the image's index-addressed string/constant tables, see Open questions).

## TL;DR

- **The lead conflates two unrelated subsystems.** `AT+ESLP` is *not* an FMI command. It is one of
  four Garmin-proprietary AT extensions in the **phone-messaging (Bluetooth MAP / OBEX-SMS)**
  module's AT table (VA `0x8501f0`–`0x850274`), next to `m-obex/sms/send` (`0x84fdb8`) and
  `X-IRMC-BOX:INBOX%c` (`0x8415d8`). It has nothing to do with `0:/POI//fmipoi.gpi`.
- **FMI is real, complete, and compiled in**: thread `FMI main` (`0x2ed338`), semaphores
  `fmi_tx_smphr` (`0x2ed421`) / `fmi_nv_smphr` (`0x2ed435`), store `fmi.db` with an `inbox` table
  (`0x383888`, `0x38383c`), six C++ GUI pages, a full dispatch/message/stop UI string set, and a
  `/POI/` file contract (`fmipoi.gpi`, `fmipoi.tmp`, `aobrd.bin`, `aobrd_tx.bin`).
- **The gate is hardware, not a config flag.** `DeviceConfig_*` appears **0 times** in `fw_all.bin`
  and `boot.bin`. The enabling evidence points at the mount-accessory controller (`MAC:` logs):
  a byte compared against `1` → *"MAC: Mount Type - Smart FMI Dev"* and `2` → *"MAC: Mount Type -
  Smart FMI"* in `FUN_0x49f34`. "Smart FMI" is a **dock/accessory identity detected over the mount
  connector**, not a settable preference.
- **Answer to Q4 (Tailscale): no, not live.** The FMI design pairs the unit with a short-range
  "communication device" on the mount; this model has no Wi-Fi and its USB is MSC-only (F3). A
  tailnet host can only do store-and-forward via the FAT volume, and even that path is unproven
  (see Q4).

## What was done

All work is offline on the 8.30 stream. `VA == file offset` throughout (image is linked at base 0),
so every address below is both.

1. Read the prior corpus first: `01-DOSSIER.md`, `03-ATTACK-SURFACE.md`, `docs/REA-BRIEF.md`,
   `findings/TEMPLATE.md`, `04-ROADMAP.md`, and `findings/*` (F1–F6, F11). Not re-derived here:
   GCD container, bootloader verifier, USB = MSC-only single interface (F3), update-trigger via
   `GUPDATE.GCD` (T2), dashboard `.dshb`/`gir` container (F11).
2. Wrote two throwaway scanners over the whole image (ASCII, and UTF-16LE runs) and indexed every
   occurrence of `ESLP`, `FMI`/`fmi`, `aobrd`, `fmipoi`, `0:/POI/`, `Mount Type`, `Dispatch`,
   `DeviceConfig`, `accessory`, `rfcomm`/`SPP`/`DUN`.
3. Ran `refs/tools/f4b_strrefs.py` (ADR/ADDW + literal-pool xref scanner) on 13 candidate VAs.
4. Added `refs/tools/rea01_disasm.py` (new, unique to this seat) — an annotating Thumb disassembler
   that slices a raw base-0 image, builds an ELF via `llvm-objcopy`, disassembles with
   `llvm-objdump --triple=thumbv7`, and resolves every `ADR` / `LDR [pc,#imm]` operand back to the
   string or word it points at. (No `capstone` on this host and no `pip`; `llvm-objdump` 23.1.7 has
   the `arm`/`thumbv7` targets and works. This is the recommended pattern for later seats.)
5. Disassembled three xref sites (`FUN_0x49f34` mount-type dispatcher, `FUN_0x355c4a` FMI page
   registration, `FUN_0x69c28c` FMI disconnected-confirmation page).
6. Read the 2026-12-29 device backup read-only: 21 `DeviceConfig_*.xml`, `.System/SQLite/*`,
   `GarminDevice.xml`, and searched for `POI/`, `fmi.db`, `*.gpi`, `aobrd`.

## Artifacts

| File | sha256/md5 | Source |
|---|---|---|
| `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin` (49,421,312 B) | `88056323a39a8de5d93b8b54e5101d7ee05d9f4f8e4f23ff2c524b62c07ec842` | 8.30 stream, deXORed |
| `refs/firmware/006-B1371-00_8.30/streams/boot.bin_0x0008_deXORed.bin` (772,408 B) | `7296b3eb4ad0a4b1669ad95e34433883412e4e25fc51635d4e441054fe5b7509` | bootloader stream |
| `refs/firmware/nuvi830.gcd` (50,201,232 B) | `0cd5f029712b0fcf1b14393002201bc79a30ac91cc9c6ce2e35aaa13b69e3017` | official GCD |
| `<backup>/Garmin/GarminDevice.xml` (40,509 B) | `937902f3fef05fe3584d50568ae26f43948329beca2361a9fcbe030ff614fa97` | device-root 2026-12-29 |
| `refs/tools/rea01_disasm.py` (new) | `313369af020c9758876652409d189e168a10652f29d27aeee79d6f328fa29b65` | this seat |

Scratch dumps used for grepping (regenerable, not committed):
`/tmp/seat_rea01_ascii_all.txt` (all ≥6-char ASCII strings with VA, 162,316 rows),
`/tmp/seat_rea01_fmi_region.txt`, `/tmp/seat_rea01_fleet_ui.txt`, `/tmp/seat_rea01_mount.txt`,
`/tmp/seat_rea01_fmidb.txt`.

## Results / conclusions

### 1. `AT+ESLP` is the Bluetooth phone-messaging (MAP/OBEX SMS) AT table — not FMI

The complete table, ends of each NUL-terminated ASCII string (VA = string start):

| VA | string |
|---|---|
| 0x8501f0 | `AT+CMEE=` |
| 0x8501fc | `AT+CMEE=1\r` |
| 0x850208 | `AT+CMEE=2\r` |
| 0x850214 | `KG300` |
| 0x850220 | `AT+EFSR\r` |
| **0x85022c** | **`AT+ESLP`** |
| **0x850234** | **`AT+ESLP=0\r`** |
| 0x850240 | `AT+CMGF` |
| 0x850248 | `AT+CMGF=0\r` |
| 0x850254 | `AT+EFSW` |
| 0x85025c | `AT+EFSW?\r` |
| 0x850268 | `AT+EQUERY` |
| 0x850274 | `AT+EQUERY=0\r` |

Evidence that this table belongs to the phone/SMS side, not the fleet side:

- The same string pool contains `m-obex/sms/send` (0x84fdb8), `m-obex/sms/get_sent` (0x84fdc8) —
  Bluetooth **MAP** OBEX SMS folder paths.
- Image-wide there is an IrMC/OBEX inbox header `X-IRMC-BOX:INBOX%c` (0x8415d8).
- `AT+CMEE` (error reporting) and `AT+CMGF=0` (SMS **PDU** mode) are GSM 07.07/07.05 commands.
  `AT+EFSR` / `AT+ESLP` / `AT+EFSW` / `AT+EQUERY` are Garmin-proprietary `AT+E*` extensions and
  occur in **exactly one of the five** `AT+CMEE`-bearing tables in the image (the other four pools:
  0x836568, 0x836eb8, 0x8380b8, 0x84dc80 — none has any `AT+E*` string).
- The Bluetooth stacks that could carry such a session are all present: `btm_spp_start_service():`
  SPP-not-supported / `Opening SPP via normal port number %d` / `via SyncML port number` /
  `via HF port number` (0x11194c–0x111a3c), `btm_dun_start_service(): DUN not supported` 0x14aad0 / DUNP-DT (0x14aae6+),
  HFP `HFRE_event_callback(): HFP_UNIT_CMEE_IND` 0x159480 / `..._CMEE_CNF` 0x1594ac,
  `HFRE_rfcomm_callback: received %d bytes` (0x158424).

**Conclusion:** the `AT+ESLP` handshake — if it is a handshake at all — is an exchange with a
**paired phone over Bluetooth RFCOMM**, in the messaging profile stack. It is not the FMI link and
gives no path from a host to the nüvi's display. The exact meaning of `ESLP` was **not** determined
(see open questions); no other `ESLP` occurrence exists in the image (2 total, both in this table).

### 2. FMI is a complete, compiled-in subsystem

| Kind | Evidence (VA) |
|---|---|
| Thread | `FMI main` UTF-16 `0x2ed338`; name loaded by `adr` at `0x2ed2b8`, function ≈ `0x2ecd7a` |
| Semaphores | `fmi_tx_smphr` `0x2ed421`, `fmi_nv_smphr` `0x2ed435` (ThreadX-style names; `tx` = transmit queue, `nv` = non-volatile) |
| Persistent store | `fmi.db` `0x383888`; `SELECT status FROM inbox` `0x38383c` |
| Message type | RTTI/bind signatures name the enum `FMI_inbox_msg_type` (e.g. `0xc165dd`, `0xc234f9`) |
| POI file contract | `0:/POI//fmipoi.gpi` `0xba69c4`, `0:/POI//fmipoi.tmp` `0xba6bcc` **and** `0xba71ec`, `0:/POI//aobrd.bin` `0xba6fe4`, `0:/POI//aobrd_tx.bin` `0xba73f4`; directory constant `/POI/` `0xcd28a6` |
| GUI classes | `N3GUI11PageFmiMenuE` `0xc0bdf9`, `N3GUI11PageFmiListE` `0xc0bde5`, `N3GUI13FmiListButtonE` `0xc0c2e3`, `N3GUI13PageFmiReviewE` `0xc0c3a9`, `N3GUI15PageFmiMessagesE` `0xc0cc1b`, `N3GUI17PageFmiDriverInfoE` `0xc0d4d1` |
| GUI runtime names | `PageFmiMenu` `0x355d04`, `FmiConfirmationDisconnectedPage` `0x69c52c` (code ≈ `0x69c28c`) |
| Container types | bind signatures name `PageFmiMenu::FmiMenuItem` (`0xc39d35`), `PageFmiMessages::FmiMessageItem` (`0xc39e45`) |

Two `fmipoi.tmp` at different VAs plus `aobrd_tx.bin` show a write-then-rename pattern for the map
POI file and a separate transmit-side AOBRD buffer — i.e. the module owns an outbound file queue.
`$AT4` (`0xba69a6`, UTF-16) sits immediately before the first `fmipoi.gpi` path in the same pool;
its role is unexplained (not a string I can attach to a subsystem).

### 3. Which host→device traffic actually reaches the screen

The UI's own vocabulary (all UTF-16, `findings`-grade addresses) names the inbound content classes.
Everything in this list is content the device *renders* after the "communication device" delivers it:

| Content class | Strings (VA) |
|---|---|
| Dispatch messages | `New Message` 0x9f71ec, `Inbox` 0x9f7550, `Inbox (%1)` 0x9f7568, `Messages` 0x9f768c, `Reply` 0x9f7890, `Select a Reply` 0x9f78a8, `Send message?` 0x9f7928, `Cannot delete messages that require a response.` 0x9f7180, `Delete all messages?` 0x9f7234 |
| Stops / jobs (turn-by-turn destinations) | `My Stops` 0x9f76d8, `My Stops (%1)` 0x9f76f8, `Edit Stop` 0x9f7508, `Find Location` 0x9f7528, `Start navigation to the next stop?` 0x9f7950, `Mark as Done` 0x9f758c, `Mark this stop as done?` 0x9f760c, `Delete this stop?` 0x9f72d4, `You have arrived at ` 0x9f79fc |
| Server-initiated cancels/acks | `The active stop was deleted.` +LF+`Navigation was canceled.` 0x9f6f58 (0x9f6f92), `The active stop was marked as done by the server.` +LF+`Navigation was canceled.` 0x9f6fd0 (0x9f7034), `Navigation to the active stop was canceled by the server.` 0x9f7074 |
| Quick-message list | `Quick Message` 0x9f77f8, `Use Quick Message` 0x9f79cc, `No quick messages were received from the server.` 0x9f7820 |
| Driver status list | `Driver Status` 0x9f7458, `Select Driver Status` 0x9f78d4, `No driver statuses were received from the server.` 0x9f7480 |
| Driver authentication | `Driver ID` 0x9f7324, `<Enter Driver ID>` 0x9f73d0, `<Enter Password>` 0x9f77c8, `Failed to log in. Check driver ID and password, and try again.` 0x9f7344, `Enter a valid ID.` 0x9f7740, `Enter a valid password.` 0x9f7770 |
| Driver/vehicle page | `Driver Info` 0x9f7400, `Driver Information` 0x9f7424 |
| POI / map content | the `/POI/` file contract above (`fmipoi.gpi`) |
| Link supervision | `Communication device is not responding.  Check the connections.` 0x9f70f4 |

Direction, from the wording: *"...received from the server"*, *"...by the server"*, *"Failed to log
in"*, *`<Enter Message>`/`Outbox`/`Sending`* → the unit is the **client/terminal**; the external device
is the server side. Device→host traffic is the reverse of the same set: `Outbox` 0x9f77ac,
`Sending` 0x9f790c, `Send message?`, `Mark as Done`/`Mark as Not Done` acks, driver login, and the
vehicle telemetry labels that appear in the same string page — `Battery Voltage` 0x9f7b0c/0x9f7b38,
`Coolant Temp` 0x9f7b64/0x9f7b8c, `Fuel Pressure` 0x9f7bb4/0x9f7bdc, `Fuel Cost:` 0x9f7aa8,
`Fuel Economy` 0x9f7acc, `Friendly Name` 0x9f7a80.

**Not** established: the wire grammar (command letters/IDs, framing, checksums, sequence numbers).
No FMI command table or framing constant was located — see open questions. So I can state *what
appears on screen*, not *which byte sequence makes it appear*.

### 4. Enabler: a "Smart FMI" mount, not a `DeviceConfig_*` flag

- `DeviceConfig` occurs **0 times** in `fw_all.bin` and **0 times** in `boot.bin`. The 21 files in
  `<backup>/Garmin/DeviceConfig_*.xml` are 38-byte placeholders whose entire content is
  `This file is intentionally left empty.` — the filename is the message. None of the 21 names
  relate to FMI, AOBRD, ELD or telematics (they cover 3D buildings/terrain, ASR, Bluetooth,
  ecoRoute, junction view, lane assist, MP3, photoNav, speed limits, traffic, TTS, video).
- The mount-accessory controller ("MAC") classifies what it is sitting in. `FUN_0x49f34`:
  ```
  0x49fb2  ldrb r0, [r5, #0x15]      ; r5 = mount obj+2
  0x49fb4  cmp  r0, #0
  0x49fb6  bne  0x49fee              ; flag set -> skip classification + logging
  0x49fb8  cmp  r6, #1               ; r6 = ldrb [r5,#4] = detected mount type
  0x49fba  beq  0x49fc0
  0x49fbc  cmp  r6, #2
  0x49fbe  bne  0x49fcc
  0x49fc0  adr  r0, #208  -> 0x4a094  "MAC: Mount Type - Smart FMI Dev"
  0x49fc8  adr  r0, #232  -> 0x4a0b4  "MAC: Mount Type - Smart FMI"
  0x49fce  adr  r0, #256  -> 0x4a0d0  "MAC: Mount Type - Unknown %d"
  0x49fd8  strb r6, [r5, #0x17]      ; persist mount type in the mount object
  0x49fda  ldr  r1, [r0, r4]         ; r0 = 0x1fc -> callback slot at obj+0x1FC
  0x49fe2  blx  r1                   ; on-detect hook
  ```
  So mount type **1** = *Smart FMI Dev*, **2** = *Smart FMI*, anything else = *Unknown %d*, and the
  identified mount gets a callback invoked. Neighbouring MAC strings in the same block:
  `MAC: GCD file missing` 0x49db8, `MAC: ping timeout` 0x49dd4, `MAC: Fault 0x%08x%08x` 0x4a0f0;
  image-wide: `Pinging accessory` 0x579878, `Accessory pwrdn` 0x57bde8. MAC therefore **pings a
  smart accessory over the mount connector and can push a GCD to it** — the mount is an active,
  addressable device, not a passive cradle.
- The same string image also carries an interface/accessory catalogue that includes a literal
  `FMI` member (UTF-16), bracketed by hardware-port names:

  `GXM30` 0xcd3548, `Reserved 3` 0xcd3554, `Reserved 6` 0xcd356a, `USB Type-A` 0xcd3580,
  `USB Type-B` 0xcd3596, `VIB` 0xcd35ac, `Mini-USB` 0xcd35b4, `Micro-USB` 0xcd35c6,
  **`FMI` 0xcd35da**, `Traffic Antenna` 0xcd35e2, `Not Used` 0xcd3602, `Power Cable` 0xcd3614,
  `Generic Serial` 0xcd362c, `10-pin` 0xcd364a, `USB Audio` 0xcd3658, `Traffic Rcvr` 0xcd366c,
  `USB Ethernet` 0xcd3686, `Serial Host` 0xcd36a0, `USB Factory` 0xcd36b8; plus `Garmin Mount`
  0xcd3746 / `No Mount` 0xcd3760 immediately after the HWM thread-name cluster.

  This is the multi-function-port vocabulary of the mini-USB connector: GXM 30 XM antenna, traffic
  receiver, generic serial, *and FMI*. The `Reserved N` entries indicate indexed slots.
- The GUI is **not** build-time-gated: the static page-registration routine at `FUN_0x355c4a`
  registers `PageFmiMenu` unconditionally alongside its neighbours —
  `0x355c60 adr r1 -> 0x355cdc 'PageTools'`, `0x355c6a -> 0x355ce8 'PageSettingsMainMenu'`,
  **`0x355c74 -> 0x355d04 'PageFmiMenu'`**, `0x355c7e -> 0x355d14 'PageWhereTo'`,
  `0x355c88 -> 0x355d24 'PageEcoRouteESP'`, `0x355c92 -> 0x355d38 'PageEcoRouteWizardStep'`,
  each followed by `bl 0xb3624` (register: class-descriptor, name, -1).

**Conclusion (Q3):** the most likely gate is the mount/accessory handshake that produces mount type
1/2 (`MAC:`), i.e. a *Smart FMI* dock that answers the MAC ping. No software flag or settings file
path was found. A menu item may additionally appear once the module reports a live link — the FMI
page set includes `FmiConfirmationDisconnectedPage` (0x69c52c), so "disconnected" is a modelled UI
state, but I did not find the condition that inserts the FMI entry into the Settings menu.

### 5. The device has never run FMI

Read-only check of `<backup>/device-root/` (2026-12-29 full FAT32 volume):
`ls -d .../POI` → *No such file or directory*; `find ... -name fmi.db -o -name '*.gpi'` → **0 hits**;
no `aobrd.bin`; `.System/SQLite/` holds 11 databases (`system.db`, `dashboards.db`, `local_poi.db`,
`recent_searches.db`, `RecentStops.db`, `custom_where_to.db`, `quick_search_list.db`,
`user_strings.db`, `mlg_history.db`, `mycamera.db`, `D3397080A.db`) — **no `fmi.db`**.
`GarminDevice.xml` contains no `fmi`/`eslp`/`fleet`/`serial`/`telemat` token at all.

### 6. Q4 — could a Tailscale-connected host push live data this way? **No.**

- The FMI transport is a short-range, wired "communication device" (fleet computer / AOBRD) hanging
  off the mount or the mini-USB serial function. `Communication device is not responding. Check the
  connections.` (0x9f70f4) describes exactly that link, and the AOBRD file contract points at an
  on-vehicle recorder, not a network peer.
- This model has no IP bearer of its own. The string `wifi`/`wi-fi` occurs **0 times** in
  `fw_all.bin` (162,316-row ASCII index) and **0 times** in `GarminDevice.xml`; USB is
  mass-storage-only with no vendor interface in either enumeration state (F3, 2026-10-30); the
  only RF data path is Bluetooth to a paired *phone* (HFP/SPP/DUN/MAP).
- Therefore a tailnet host can at best do **store-and-forward through the FAT volume** — write
  `*.gpi` / `*.gpx` while the unit is plugged into a USB host that is on the tailnet, and let the
  device import on next boot/scan. That is not "live", and the FMI-specific files
  (`0:/POI//fmipoi.gpi`, `aobrd.bin`) are unproven as an import path: the strings exist, but nothing
  in this pass confirms the loader picks them up, and no `/POI/` directory exists on the device yet.
- Second, the device cannot *read back* anything over FMI without a peer at the other end.

## Open questions / handoff

1. **FMI wire protocol grammar is still unknown.** No command table, framing byte, checksum or port
   number was located. The UI strings are in an *index-addressed* pool (see 3), and the protocol
   constants are probably built at run time or stored as `u16` offsets, not as 32-bit VAs.
   Next step: find the pointer/index table for the pool at `0xba6xxx` (structure observed:
   `$AT4` UTF-16, then a `u16` array `11 02 01 02 04 08 11 08 21 08 60 02 33 01`, then two `u32`
   ids `0x0032609d`, `0x003260a7`, then the `0:/POI/...` paths) and the pool owning the
   `FMI_inbox_msg_type` enum.
2. **Xref gap to fix.** `f4b_strrefs.py` found **zero** references for all six `/POI/` path strings
   and all thirteen AT-table strings (no `ADR`, no literal pool within ±0x1100). I re-checked with a
   manual `u32` LE sweep of every cited VA over the whole file — also zero — so this is not a
   scanner-window artefact: these strings must be addressed through an **index/offset table**.
   (Peer seat rea10 landed `refs/tools/fw_index.py` + `refs/tools/fw_xref.py` in parallel; those
   cover the same three mechanisms, not the missing index-table decoder.) Cracking that table format
   would unblock every string-xref task on this image, not just FMI.
3. **MAC accessory protocol.** What the ping/handshake looks like, where the mount-type byte comes
   from (GPIO/ADC on the mount pins vs a serial reply), and whether mount type 1 (*Smart FMI Dev*)
   can be induced — that is the shortest route to activating FMI without a real dock.
4. **`AT+ESLP` semantics.** Grouped with `AT+EFSR`/`AT+EFSW`/`AT+EQUERY`, likely a Garmin
   `AT+E*` extension trio for its own phones/handsets; I could not map it to a handler because the
   table has no xrefs (item 2).
5. **Is FMI reachable with no mount at all?** `PageFmiMenu` is registered unconditionally, so the
   question is which condition inserts the entry into Settings; check the page's constructor and
   `FmiEventHandler` state machine (bind targets at `0xc18e0a`, `0xc2345f`).
6. **Alternative live-feed route** (out of scope here, for the roadmap): the dashboard page path
   proved in F11 (`/Dashboards/*.dshb`, `gir_tool.py`) is a file-level, offline path with a working
   toolchain, and is the only "push content at the device" mechanism currently *proven end to end*.
   If the goal is a live-ish feed, that is a better lead than FMI.
