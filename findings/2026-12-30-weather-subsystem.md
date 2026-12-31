# 2026-12-30 — Weather subsystem and its data path (nüvi 2595, fw 8.30)

**Task:** REA wave, seat `rea07` — weather subsystem: is there a weather UI, what feeds it
(FM RDS / GTM / phone link), and can it be fed from an external source?
**Agent/Run:** rea07 (vibe), offline static analysis only, 2026-12-30/31
**Status:** done (static); one empirical test deferred to the device owner

---

## What was done

1. Read prior record first and cited rather than re-derived it: `01-DOSSIER.md`, `02-RECON.md`
   (GTM brick identification), `03-ATTACK-SURFACE.md`, `findings/2026-10-30-F2b-gcd-format-solved.md`
   (the 4× `0x0401` GCD streams carry GTM FM-traffic-receiver firmware), `findings/2026-12-29-F11-dashboard-page-path.md`
   (`.dshb` custom pages), `docs/REA-BRIEF.md`.
2. Inventoried the live backup (read-only, never mounted rw):
   `/mnt/media/garminageddon-backups/2026-12-29/device-root/` — `.System/SQLite/` (11 DBs),
   `.System/GtmData.xml`, `.System/TrafficProvider.xml`, `.System/fm_sub.bin`,
   `.System/RemoteSW/` (GTM `006B048201.BIN` + 4 GCDs), `Garmin/DeviceConfig_*.xml`,
   `Garmin/GarminDevice.xml`.
3. String-inventoried `fw_all.bin` **twice**: ASCII (`strings -n 4`, 356,302 lines) and UTF-16LE.
   **This matters:** `0:/.System/SQLite/weather_zones.db` does **not** exist as ASCII anywhere in
   the image (0 hits in fw_all, boot.bin, nuvi830.gcd, and every file on the volume) — it exists
   **only as UTF-16LE at VA 0xcd58bc**. Any ASCII-only sweep (including my own first pass) reports
   a false negative here.
4. Xref'd candidates with the proven tool `refs/tools/f4b_strrefs.py` (ADR/ADDW + LDR-literal).
   Also wrote and ran a MOVW/MOVT sweep to cover Thumb-2 constant loads; it produced **zero** hits
   on the UTF-16 pool addresses and **zero** 32-bit literals pointing into that pool (see Open
   questions), so the pool is reached indirectly.
5. Added one reusable tool (UTF-16-aware scanner) — see Artifacts.
6. Targeted capstone disassembly (venv in `/tmp`, `capstone 5.0.9`) of the three xrefs that
   resolved: proto-descriptor literal, radar-overlay literal, GTM model-name literal.

## Artifacts

| File | sha256 (or size) | Source |
|---|---|---|
| `refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin` | `88056323a39a8de5d93b8b54e5101d7ee05d9f4f8e4f23ff2c524b62c07ec842` (49,421,312 B) | fw 8.30, base 0, VA == file offset |
| `refs/tools/rea07_utf16_scan.py` | `81ed77e62a0dda94d025320ebdc661f5c017ca330a3c1087e269b9f42f7b07e2` | **written this run** — UTF-16LE + ASCII string scanner/xref aid (read-only) |
| `/mnt/.../2026-12-29/device-root/.System/GtmData.xml` | `1ed818e91d0c32d21c457a79b45d32bea861eeaab387e9b241cdbab6d8ef001e` (366 B) | device backup |
| `.../.System/TrafficProvider.xml` | `49ed345186ea3726a024f6ca78e59163395ed5bff07b98d47ea95d105c21846e` (280,011 B) | device backup |
| `.../.System/fm_sub.bin` | `870189ecb2de3bc31df4a28beadebc3c661030c177b95d964aa8e3516c27cff8` (144 B) | device backup |
| `.../.System/RemoteSW/006B048201.BIN` | `f53af86484d3829cf543ca01a71b506367b63a377bd8cd8727f552c19942b8da` (32,768 B) | device backup |
| `.../Garmin/GarminDevice.xml` | 40,509 B | device backup |

Reproduce any hit below with:

```
python3 refs/tools/rea07_utf16_scan.py refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin --grep 'weather_zones'
```

---

## Results / conclusions

### 0. Short answer

- **There is a full weather UI in 8.30**, not a stub: 5 weather pages + 2 legends + a forecast
  button + an alerts notification provider, 3 map overlays, a dedicated theme colour set, and 53
  `STR_TXT_Forecast_*` + 21 `STR_TXT_Wind*` localised tokens.
- **It is fed by the phone link, not by FM/RDS.** Weather is one of the CSM cloud services
  (`CSM.Proto.Weather.*`, 42 message descriptors) carried by `CSM::PhoneLink` — the "Smartphone
  Link" stack — over Bluetooth SPP. The product text shipped in the image says the data arrives
  "from your phone"; the service is marketed as **"Advanced Weather"** with its own icon handle
  (`IMG_PHONELINK_SERVICE_ADVANCED_WEATHER_HNDL`).
- **The GTM/FM receiver path in 8.30 is traffic only.** Every weather string in the image sits in
  the proto / GUI / map-overlay / resource pools; there is **no** weather string in the traffic
  receiver, RDS or modem code regions (see §6).
- **External feed is plausible without a patch** but needs one of two doors: (a) speak CSM/PL2
  weather over BT SPP to the unit, or (b) write the on-volume weather caches
  (`0:/.System/SQLite/weather_zones.db`, `CsmRad/*.wxd`) — both are referenced by the firmware and
  both are absent from this device today.

### 1. The weather GUI surface (what the user would see)

RTTI class names, all ASCII in the C++ RTTI blob (VA == file offset):

| VA | RTTI name | Role |
|---|---|---|
| 0x00c0e1ce | `N3GUI19PageWeatherForecastE` | 5-day/hourly forecast page |
| 0x00c0fdf1 | `N3GUI28PageWeatherCurrentConditionsE` | current conditions page |
| 0x00c0e1b2 | `N3GUI19PageWeatherCityListE` | saved-city list (search result + checklist flavours bound) |
| 0x00c0d200 | `N3GUI16PageWeatherAlertE` | alert detail page |
| 0x00c0c823 | `N3GUI14PageMapWeatherE` | map weather page |
| 0x00c0c5b8 | `N3GUI13WeatherLegendE` | precip legend |
| 0x00c0e2c7 | `N3GUI19WeatherAlertsLegendE` | alert legend |
| 0x00c0ce37 | `N3GUI15WeatherForecastE` | forecast widget |
| 0x00c0ec4d | `N3GUI21WeatherForecastButtonE` | entry button |
| 0x00c0f577 | `N3GUI25CSMWeatherAlertReviewItemE` | alert review list item |
| 0x00c0fbe3 | `N3GUI27WeatherAlertsProviderActionE` | alerts provider action |
| 0x00c1e5b5 | `…mf0IvN3GUI33WeatherAlertsNotificationProviderE…` | notification provider (bind RTTI; class reached only via the thunk name) |
| 0x00c2bbcf…0x00c2bdb0 | `N3GUI23GraphicalWeatherManager…` (4 boost::bind thunks) | decodes `CSM::GraphicalWeather::{Radar,Zones,Alerts,RoadCond}` into map overlays |

Boost `bind` RTTI names show the page handlers are wired (e.g. `…mf0IvN3GUI19PageWeatherForecast…`
at 0x00c1b627, `…mf1IvN3GUI28PageWeatherCurrentConditionsENS4_16WeatherPointTypeE…` at 0x00c2e5e0 —
i.e. the page takes a *weather point type* argument).

Map overlays (registered by name; the code that builds each name string is at the referenced offset):

| VA | String | Code that loads it |
|---|---|---|
| 0x00731bd8 | `map_weather_radar_overlay` | `adr` @ 0x007317d8, function 0x007317cc (builds the name, calls 0x0056a9a0) |
| 0x00732a2c | `map_weather_alerts_overlay` | — |
| 0x0073448c | `map_weather_road_conditions_overlay` | — |

Theme/style handles consumed by those pages: `WEATHER_LABEL_COLOR_HNDL` 0x00550ab4,
`WEATHER_BACKGROUND_COLOR_HNDL` 0x00550f80 and 0x00669024, `WEATHER_FONT_COLOR_HNDL` 0x00697f90,
radar legend scales 0x00731ca4–0x00731dac (`WEATHER_LEGEND_{LIGHT,MEDIUM,HEAVY}_{RAIN,MIX,SNOW}_COLOR_HNDL`),
alert classes 0x00732b00–0x00732fbc (`WEATHER_ALERT_{WATCH,STORM_WARNING,WIND_WARNING,FLOOD_WARNING,WINTER_WARNING,OTHER_WARNING}_COLOR_HNDL`).

User-visible text, (a) localisation tokens (ASCII): `STR_TXT_Weather_STR_M` 0x00c72ee6,
`STR_TXT_Weather_for_STR` 0x00caec25, `STR_TXT_Weather_Bulletin_STR` 0x00cada89,
`STR_TXT_Weather_Alert_STR` 0x00cb098e, `STR_TXT_Humidity__STR` 0x00ca93a3,
`STR_TXT_Radar_reference_line_STR` 0x00caae0b, plus 53 `STR_TXT_Forecast_*`, 21 `STR_TXT_Wind*`
and 8 `STR_TXT_TRF_…WEATHER…` tokens; (b) rendered English text (UTF-16):
`Weather` 0x009ed95c, `Weather Alerts` 0x009ed978 / 0x009ef330, `Weather Radar` 0x009ed9a4 /
0x009ef51c / 0x00a6c780, `Road Conditions` 0x009ed9cc / 0x009eea74, `Radar Animation` 0x009ef544,
`Weather Boxes` 0x00a6c820, `Weather Watch` 0x00a6c848, `National Weather Service` 0x00a1dfb4,
`National Weather Service Bulletin` 0x00a1d950, `Radar Reference Line` 0x00a204d4,
`Severe Weather` 0x00a1094c, `Forecast` 0x00a1851c.

Weather alerts are also a **search-result type** in the same enumeration as traffic and fuel:
UTF-16 at 0x00121e0 `WeatherAlertPoi`, neighbours `TrafficPoi` 0x0012158, `DynamicParkingPoi`
0x00121b8, `PhoneLinkPoi` 0x0012230, `WhitePagePoi` 0x0012250, `LocalSearchPoi`, `FuelPricesPoi`.

### 2. The data model: CSM protobuf weather service

Source path string `gpk\protobuf\Proto\weather.pb.cc` at 0x0036259c (ASCII) — the weather proto
is compiled into this build. 42 `CSM.Proto.Weather.*` descriptors, 0x0036aa54–0x0036fb08:

Requests/responses (each pair = one CSM RPC): `WeatherRequest` 0x0036aa54 / `WeatherResponse`
0x0036ca4c · `HourlyForecastRequest` 0x0036ca74 / `…Response` 0x0036cf48 · `TemperatureRequest`
0x0036cf7c / `…Response` 0x0036cfa8 · `ConditionsRequest` 0x0036cfd4 / `ConditionsResponse`
0x0036d4d8 (with `…Response.CurrentWeather` 0x0036d45c, `…Response.ForecastWeather` 0x0036d498) ·
`AlertsRequest` 0x0036d94c / `AlertsResponse` 0x0036de68 (with `SevereWeatherReport`
0x0036de28) · `ZoneRequest` 0x0036de90 / `ZoneResponse` 0x0036deb4 · `InterestingAlertsRequest`
0x0036e2ac · `InterestingRadarRequest` 0x0036e31c / `InterestingRadarResponse` 0x0036e34c ·
`RadarRequest` 0x0036e7d0 / `RadarResponse` 0x0036e7f4 · `RadarTileRequest` 0x0036ec80 /
`RadarTileResponse` 0x0036eca8 · `RoadConditionRequest` 0x0036f150 / `…Response` 0x0036f17c ·
`PartialDayForecastRequest` 0x0036faa0 / `…Response` 0x0036fad0.

Payload types: `WeatherZone` 0x0036e380, `AdhocZone` 0x0036e7ac, `GraphicalWeather…` see §3,
`RadarData` 0x0036ec28, `RadarTile` 0x0036f108, `RadarTile.Image` 0x0036ecd4,
`RadarCoordinate` 0x0036f128, `GridMetaData` 0x0036fa7c, `RoadConditionData` 0x0036f600,
`HighWindData` 0x0036f628, `VisibilityData` 0x0036f64c, `SizedText` 0x0036d924,
`DataProvider` 0x0036d508.

Two facts worth carrying forward: **`RadarTile.Image`** means animated radar arrives as images
inside the response (so the channel can carry arbitrary bitmaps), and **`DataProvider`** exists as
an explicit provider tag in the model — the service is designed to have more than one provider.

One xref confirms the descriptor literal is used by code: `WeatherRequest` at 0x0036aa54 is loaded
by `adr` at 0x0036a79a (function start 0x0036a796) — the runtime descriptor-table builder.

### 3. Graphical weather: CSM object model → map overlays

| VA | Name |
|---|---|
| 0x00c0b680 | `N3CSM16GraphicalWeather5RadarE` |
| 0x00c0b69f | `N3CSM16GraphicalWeather5ZonesE` |
| 0x00c0b6be | `N3CSM16GraphicalWeather6AlertsE` |
| 0x00c0b6de | `N3CSM16GraphicalWeather8RoadCondE` |
| 0x00c0b818 | `N3CSM23InterestingWeatherRadarE` |
| 0x00c0b858 | `N3CSM24InterestingWeatherAlertsE` |
| 0x00c0ba0b | `N3CSM7WeatherE` |
| 0x00c109d8 | `N3Map9Providers18WDBWeatherProviderE` (source name string `Map::Providers::WDBWeatherProvider` @ 0x00939f78) |

`GraphicalWeatherManager` (0x00c2bbcf…) has one binder per graphical type, so the pipeline is:
CSM graphical weather object → `GraphicalWeatherManager` → the `map_weather_*_overlay`
(0x00731bd8 / 0x00732a2c / 0x0073448c) plus `WDBWeatherProvider` for the map provider side.
`WDB` also exists as a subsystem name in the firmware's name pool: `WDB main` UTF-16 @ 0x00cd5a10
(neighbours `INITIAL` 0x00cd5a00, `PWR main` 0x00cd5a62, `SYC_manifest_main` 0x00cd5a74).

Dedicated weather tasks (RTOS thread-name strings, UTF-16):
`CSM::Weather` @ 0x00697070, `CSM main` @ 0x00129eb0, `CSM Settings` @ 0x004fc774,
`CSM::FuelPrices %d %d` @ 0x00781130, `CSM::LocalSearch %s` @ 0x0078f39c,
`CSM::WhitePagesReverseLookup %s` @ 0x0079cce8, `CSM::WhitePages …` @ 0x00ac17a8,
`CsmRad` @ 0x00699a80, `CSM Log` @ 0x00a13978.
Weather therefore has its own CSM client thread, exactly like Fuel Prices / Local Search / White
Pages — all of which are Smartphone Link services.

### 4. The transport: Smartphone Link (`CSM::PhoneLink`) over Bluetooth SPP

Evidence chain, all offsets citable:

1. **Class**: `N3CSM9PhoneLinkE` @ 0x00c0ba2a; `N3CSM11AuthManagerERKNS_10shared_ptrINS4_9PhoneLinkEE…`
   @ 0x00c1f201; `N3GUI17RemotePoisManager…PhoneLinkRequest…` @ 0x00c260ed;
   `…PhoneLinkService11ServiceType…` @ 0x00c39864.
2. **Phone-link GUI**: `N3GUI24PagePhoneLinkServiceListE` @ 0x00c0f490 (with a
   `SettingsListCheckBoxButton` binder @ 0x00c2c74e — per-service on/off toggles),
   `PagePhoneLinkServiceDetails` @ 0x00c0fb2f, `PagePhoneLinkIntroList` @ 0x00c0eeb8,
   `PageMenuSmartphoneLinkStatus` @ 0x00c0fd13.
3. **BT SPP is the carrier**: `btm_spp_start_service(): Opening SPP via normal port number %d`
   @ 0x00111988, `SPP_event_callback(): SPP_ACCEPT: Notify PL2 is connected` @ 0x00111c94,
   `SPP_event_callback(): CLOSE/RESET: Notify PL2 is disconnected` @ 0x00112140 — "PL2" =
   PhoneLink 2, i.e. this SPP instance *is* the phone link.
4. **The service catalogue ships in the image** (UTF-16 service icons, 0x00ac2650–0x00ac2a3c):
   `IMG_PHONELINK_SERVICE_TRAFFIC_HNDL`, **`IMG_PHONELINK_SERVICE_ADVANCED_WEATHER_HNDL`
   @ 0x00ac2698**, `…_RT_SAFETY_CAMERAS_US/_EU`, `…_DYNAMIC_PARKING`, `…_PHOTOLIVE`, `…_CURRENCY`,
   `…_FLIGHT_STATS`, `…_FUEL_PRICES_US/_EU`, `…_LIVE_SEARCH`, `…_WHITE_PAGES`,
   `…_ROAD_SAFETY_ALERTS` (13 handles).
5. **Product text** (UTF-16) in the same service-description pool: `Location-Based Live Info`
   0x009ff6d4 with *"Wondering what the weather is like today? Looking for the cheapest fuel or a
   place to park? … You will receive up-to-date information about where you are every time a data
   connection is established on your device."* @ 0x009ff714; **`Advanced Weather`** 0x009ffe74 with
   *"Receive severe weather alerts and view animated radar images on a map…"* 0x009ffea4 and
   *"Weather alerts are only available in certain areas."* 0x00a00030; `Premium Traffic` 0x009ffaf8;
   *"Makes Your Smartphone the Best Thing Next to Your Garmin Navigator"* 0x009ff98c;
   *"No services are available."* 0x009ffab4; and — the direct receipt statement —
   **`%1 locations` 0x009ffd78 + `were received from your phone.` 0x009ffd92** and
   `was received from your phone.` 0x009ffde2.
6. **`CSM::Weather` runs as its own thread** (0x00697070) alongside the other PL services (§3).

Conclusion: on this model the weather content is produced **off-device by the phone app** and
delivered as CSM protobufs (radar tiles as images) to the handset-side CSM client; the unit's
contribution is the UI, the overlay renderer and a small on-volume cache.

### 5. On-device storage the weather code names (both absent today)

UTF-16 string pool adjacent to the SQLite statements (0x00cd5002–0x00cd5a22) — the DB-path cluster:

| VA | String | Note |
|---|---|---|
| 0x00cd5414 | `0:/.System/SQLite/custom_where_to.db` | present on device |
| 0x00cd582a | `0:/.System/SQLite/user_strings.db` | present on device |
| 0x00cd586e | `0:/.System/SQLite/quick_search_list.db` | present on device |
| **0x00cd58bc** | **`0:/.System/SQLite/weather_zones.db`** | **NOT present on device** |
| 0x00cd5902 | `zoneDataTable` | table name inside weather_zones.db |
| 0x00cd591e | `polygonDataTable` | table name inside weather_zones.db |
| 0x00cd5940 | `scposnDataTable` | table name inside weather_zones.db |
| 0x00cd5a22 | `0:/.System/SQLite/db_tracker.db` | not present on device |

Immediately after `scposnDataTable` the pool continues `NetworkConnection`, `Accept-Encoding:`,
`protocol:`, `proto`, `Content-Encoding:`, `gzip` (0x00cd5960–0x00cd59f6) — an HTTP client's string
set, so HTTP is at least one CSM transport in this build (which layer proxies to the phone is not
proven here; state as a competent hypothesis, not fact).

Radar cache: `CsmRad` 0x00699a80, `.wxd` 0x00699a90, path builder `%d:/%s/%s%s` 0x00699a9c,
`q.wxd` 0x0069a332, `.wxd` 0x0069a650, `qWX` 0x0069a65e — a `q.wxd`-style radar cache file under a
`CsmRad` directory on the volume. **No `*.wxd` file exists anywhere in the backup** (`find -iname
'*.wxd'`: 0 hits), consistent with weather never having been provisioned on this unit.

Also absent: `weather_zones.db` in `.System/SQLite` (the dir holds only `custom_where_to.db`,
`D3397080A.db`, `dashboards.db`, `local_poi.db`, `mlg_history.db`, `mycamera.db`,
`quick_search_list.db`, `recent_searches.db`, `RecentStops.db`, `system.db`, `user_strings.db`,
plus `temp/`).

### 6. FM / RDS / GTM: what 8.30 actually has (traffic, not weather)

The traffic-receiver subsystem is present and healthy, and it contains **no weather strings**.

- Receiver identity building: FUN 0x002b1352 composes a GTM part number from `006-B0%03d-01`
  (format string @ 0x002b15b8) and the model name `GTM25 RDS-TMC Receiver` (0x002b15c8, loaded by
  `adr` @ 0x002b13a6). The neighbouring FUN 0x002b13de walks a 40-byte-stride model table based at
  0x00a38d48 (base literal @ 0x002b15e0). Same table: `Rev: %s, OEM: %s, Desc: %s` 0x002b1570,
  `Rev: %s` 0x002b158c, `???-?????-??` 0x002b1594, `Missing` 0x002b15a4.
- Diagnostics/control vocabulary (ASCII): `Bounce GTM` 0x000a606c and 0x001fff5c, `Kill GTM`
  0x000a6090 and 0x001fff90, `Connect 4G/HD` 0x000a60a0, `Contact Failure` 0x000a60b8 and
  0x001fffb0, `Prod ID %d` 0x000a60c8 / 0x001fffd0, `SYS Ver %d` 0x000a60d4 / 0x001fffdc,
  `BB Ver  %d` 0x000a60e0, `PVN Mismatch Timeout` 0x000a6104 / 0x0020042c, `Power Down`
  0x000a611c / 0x00200470, `RDS gtm4g` 0x000a6128, `Init 4G %d/%d` 0x000a6138,
  `Line Ref %d` 0x000a614c / 0x002005a0, `RDS gtmxx` 0x00200480 / 0x00200580.
- Tuner capabilities: `Auto Tune` 0x001feda4, `SID Lock Req %d/%d/%d` 0x001fedb0,
  `DAB tune unsupported` 0x001fedec, `HD tune unsupported` 0x001fee04 — the host drives DAB (EU)
  and HD Radio (US) subcarrier tuning, i.e. this is the digital-traffic receiver path.
- RDS driver plumbing: `&rds_intf_smphr` 0x0032adb8 (user FUN 0x0032ab1e), `&my_rds_provider_smphr`
  0x000bb1f4 (FUN 0x000bb14c), `HWM RDS` 0x006650d0, `RDS gtm4g` above.

**Distribution proof that weather does not live here.** The 118 ASCII `weather` hits fall in six
1 MB buckets only — 0x003xxxxx (43: the CSM proto descriptor pool, 0x0036259c–0x0036fb08),
0x005xxxxx (2), 0x006xxxxx (2), 0x007xxxxx (16: overlays + colour handles), 0x009xxxxx
(1: `WDBWeatherProvider`), 0x00cxxxxx (54: RTTI names + localisation tokens), range
0x0036259c–0x00cb32c0. The 48 UTF-16 hits: 1 in 0x00000000–0x000fffff (`WeatherAlertPoi` @
0x00121e0), 1 in 0x005xxxxx (`PageWeatherConditions` @ 0x00550f50), 2 in 0x006xxxxx
(`PageMapWeather` @ 0x0062ed38, `CSM::Weather` @ 0x00697070), 1 in 0x007xxxxx (`PageMapWeather` @
0x007bd42c), 11 in 0x009xxxxx, 31 in 0x00axxxxx (help/service text incl. `WDB Log` @ 0x00a68228),
2 in 0x00cxxxxx (`0:/.System/SQLite/weather_zones.db` @ 0x00cd58bc, `WDB main` @ 0x00cd5a10).
So: **zero** weather strings in 0x00100000–0x00361fff (the traffic-receiver control block
0x001fe000–0x00200600, the GTM model-name table 0x002b15c8, the RDS interface 0x0032ab1e and all
of the modem/BT code) and zero in 0x0036fc00–0x00500000; the only low-address occurrence is the
single search-result enum name `WeatherAlertPoi`.


So: on 8.30 the FM traffic receiver is a **traffic** pipe (RDS-TMC + DAB/HD digital traffic). The
weather product described by these pages is the phone-delivered "Advanced Weather" bundle.

### 6b. The two shipped GTM/traffic XMLs, characterised

- `0:/.System/GtmData.xml` (366 B, sha256 `1ed818e9…`): a **binding record only** —
  `<gtmData><unit><unitId>3879955523</unitId><lastConnected>2021-12-18T17:46:15Z</lastConnected>`.
  No traffic data, no weather data, no provider list. Nothing here is a data channel.
- `0:/.System/TrafficProvider.xml` (280,011 B, sha256 `49ed3451…`, `partNumber="006-D1545-00"`
  `version="3.90"`): the **RDS-TMC / TPEG provider database**. Element census: 62 `<provider>` with
  `<providerName>`, 62 `<pay>`, 62 `<tuning ltn= sid=>` (location-table number + service id),
  218 `<country>` with `<boundary>` polygons, 4,388 `<scposn lat= lon=>` semicircle-degree
  vertices, 67 `<dabChannel>` in 5 `<dabChannelList>`, 3 `<tpegTuning>`/`<tpegProvider>`.
  **The word "weather" appears zero times in the whole file** (`"traffic"` appears 33 times).
  Example: `<provider><providerName>Suna (AU, NZ)</providerName><pay>true</pay><tuning ltn="58" sid="1"/></provider>`.

That last census is useful beyond weather: `scposn` (semicircle degrees) is the same vertex encoding
the weather DB uses (`scposnDataTable` in §5), and `zoneDataTable` + `polygonDataTable` +
`scposnDataTable` is the classic normalised zone → polygon → vertex schema. So a hand-built
`weather_zones.db` would encode zone polygons exactly like `<boundary><scposn>` pairs here.


Also resolved while here: `/Garmin/DeviceConfig_*.xml` are **empty marker files** — every one of
them contains exactly `This file is intentionally left empty.` — and the string `DeviceConfig` does
not occur anywhere in `fw_all.bin` (0 hits, ASCII and UTF-16). So they are not firmware inputs;
they look like per-feature markers written/consumed by the PC tools (Garmin Express / WebUpdater).
The 21 markers on this unit are
`2DFootprints, 3DBuildings, 3DBuildingsSupp, 3DTerrain, AdvancedDetours, ASR, Bluetooth,
CustomAvoids, ecoRouteHDReq, ecoRoutePurchaseReq, ecoRouteStandard, HistoricTraffic, JunctionView,
LaneAssist, MP3, PhotoNav, PremiumPointAddressing, SpeedLimits, TrafficEula, TTSPhonetics,
VideoPlayback` — **there is no `DeviceConfig_Weather_*` marker**, and `Garmin/GarminDevice.xml`
(40,509 B) contains no occurrence of "weather" at all. Weather was never provisioned on this unit.

### 7. What this gives the project (custom-data screen assessment)

1. **Ready-made custom-data screen — yes, and it does not need a firmware patch** if the data can
   be injected. Ranked by expected cost:
   - **(a) Fake phone link (BT SPP, CSM/PL2).** The unit is designed to be driven this way: it
     sends `WeatherRequest`/`RadarTileRequest` and renders whatever comes back, including
     `RadarTile.Image` bitmaps and `RoadConditionData`/`HighWindData`/`VisibilityData`. No exploit,
     no GCD, no integrity barrier — a Bluetooth-side companion that speaks PL2 + the weather
     service turns the nüvi into a live weather display. Cost: reversing the PL2 framing (Auth →
     service registration → per-RPC envelope). This is the strongest path and it is orthogonal to
     the exploit chain; it needs no device-side changes at all.
   - **(b) On-volume cache seeding.** `0:/.System/SQLite/weather_zones.db` (tables `zoneDataTable`,
     `polygonDataTable`, `scposnDataTable`) and `CsmRad/*.wxd` radar tiles are the only persistent
     stores named by the weather code. If the pages read them at open time (not proven — see Open
     questions §8.1), a hand-built SQLite DB plus `.wxd` tiles would draw weather zones/radar with a
     plain mass-storage copy, and would survive a reboot. The `.wxd` format is unknown; the zone
     schema is at least named.
   - **(c) Firmware patch.** Only needed if the goal is to bypass provisioning gating or to
     synthesise weather on-device; strictly more work than (a) or (b).
2. **Weather alerts are already a first-class search-result type** (`WeatherAlertPoi` 0x00121e0),
   so alert content injected through (a) or (b) also becomes addressable through the normal
   Where-To/search UI — a second surface for free.
3. **Nothing here disturbs the existing exploit chain.** The weather service is parse-heavy
   (protobuf, image tiles) on the *receiving* side, which makes it a good fuzz/attack surface too,
   but no integrity check sits between it and the UI.

---

## Open questions / handoff

1. **Do the weather pages read `weather_zones.db` at page-open time, or only write/refresh it?**
   Unresolved: the UTF-16 pool at 0xcd5000–0xcd5a22 is addressed *indirectly* — no `adr`/`addw`
   (`f4b_strrefs.py`) hit, no MOVW/MOVT pair (checked with a Thumb-2 MOVW/MOVT sweep over the whole
   image), and no 32-bit literal anywhere in the image points into that pool. The DB paths and the
   SQL statements live in the same pool as `STR_TXT_*`-keyed UI text, so the pool is reached through
   a string/resource table indirection that is the next thing to find. The control experiment is
   inside the same pool: `custom_where_to.db` (0xcd5414) shows the identical "no direct xref"
   signature, which is why this is an indirection and not a dead string.
2. **PL2/CSM framing**: need the SPP port (the log strings offer three port choices — `Opening SPP
   via normal port number %d` 0x00111988, `… via SyncML port number` 0x001119c8, `… via HF port
   number` 0x00111a04), the Auth handshake (`CSM.Proto.Auth`, 62 descriptors) and the
   service-registration message ordering before a phone replacement can be written.
3. **`.wxd` radar tile format**: only the extension and `CsmRad` directory name are known; the tile
   payload would come from `RadarTileResponse`/`RadarTile.Image`.
4. **GTM firmware (`006B048201.BIN`, 32,768 B, "GTMxx Software Version 5.50", "EEProm Error
   Count=")** is AVR with an obfuscated string table (a substitution alphabet is visible in the
   dump). Whether a weather-capable GTM variant could feed these pages is untested and, on this
   build's evidence, unnecessary.
5. **Not done here (out of scope, no squatting on other seats):** GUI page-registry ids, the
   Where-To menu entry for weather, and the exact provisioning-gate (subscription/login) flow —
   seats rea02 (XML UI surfaces) and rea03 (DeviceConfig matrix) own adjacent ground.

## Suggested next experiment (for the owner; nothing was written to the device here)

Cheapest first, zero risk, no firmware change:

1. **Cache-seeding probe, off-device first.** Build a `weather_zones.db` with the three named tables
   (`zoneDataTable`, `polygonDataTable`, `scposnDataTable`) and a dummy `CsmRad/q.wxd`, place them
   on a *copy* of the volume, and check whether anything reads them (file timestamps / atime are the
   only passive signal on FAT). If a page-open reads them, (b) in §7 works with a plain mass-storage
   copy. Do this on a copy or a spare SD card, never on the live volume, until there is a reason to
   believe it is read-only-safe.
2. **Phone-link probe.** With the unit paired to a handset, capture the first PL2 exchange (pair →
   `CSM.Proto.Auth` → service list → first `WeatherRequest`). That capture alone would de-risk the
   whole CSM path, and it is passive w.r.t. the nüvi.
3. Only if 1 and 2 both fail: consider a firmware shim inside the `WDB`/`CSM::Weather` path
   (needs §8.1 answered first).

## Method notes worth reusing

- **Always sweep UTF-16 as well as ASCII on these images.** `weather_zones.db` was invisible to
  ASCII `strings`/`grep` and to the whole `findings/` corpus; the new
  `refs/tools/rea07_utf16_scan.py` finds it in one command.
- `f4b_strrefs.py` remains the right tool for literals that code loads (it resolved
  `CSM.Proto.Weather.WeatherRequest` → 0x0036a79a, `map_weather_radar_overlay` → 0x007317d8,
  `GTM25 RDS-TMC Receiver` → 0x002b13a6), but it will not see strings reachable only through a
  resource table — absence of an xref is not absence of use.
- `capstone` is not installed system-wide and `pip`/`pip3` are absent on this host; `uv venv` +
  `uv pip install capstone` in `/tmp` works (5.0.9).
