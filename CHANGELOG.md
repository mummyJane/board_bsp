# Changelog

All notable changes to this project are documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project uses [Semantic Versioning](https://semver.org/) (see
[docs/versioning.md](docs/versioning.md)).

## [Unreleased]

### Added
- ADSB_Test `hardware/gen/via_hops.py`: finds via hops (down a via, a short run on another layer, back up to B.Cu), says whether a straight B.Cu track would have fitted, lists crystal nets with vias; `--rip [--skip=]` removes them for re-routing.
- ADSB_Test 6-layer trial: `hardware/gen/make_6layer.py` copies the project to `hardware/kicad-6layer/` (library tables point back at `../kicad/lib`) and converts the board to PCBWay's 6-layer standard stack-up (F.Cu / In1 GND / In2 signals (old In1) / In3 signals (new) / In4 GND (old In2 plane) / B.Cu), with outer-layer impedance widths for the 0.1195 mm 2116 prepreg (USB 90R 0.16/0.15, MIPI/Ethernet 100R 0.15/0.20, RF 0.23). The 4-layer board stays as it is (also on branch `backup/4layer-2026-12-01`).
- make_6layer.py `--rip`: the 6-layer copy is ready for a fresh Freerouting run (5383 autorouted tracks/vias removed; ground, ROUTED_BY_SCRIPT and AUTO_ groups kept; 499 connections open). In1/In4 typed as power (plane) layers and In2/In3 as signal (the first copy still had In2 as the plane layer).
- tidy_routing.py: `--pcb=`, `--layers=`, `--planes=` to run on another board / layer set.
- ADSB_Test `hardware/gen/tidy_routing.py`: clean-up after a Freerouting import (rip up autorouted diff pairs / edge-clearance copper / dangling vias and stubs, widen power tracks, join copper islands with a 3-layer rip-up-and-retry bridge router, `--drc=` to clear what a DRC report flags).

### Changed
- ADSB_Test 6-layer: the VBUS link between the two VBUS pads of J901 / J1001 moved from B.Cu (in front of the CC/D pins) to In2 with a via at each pad (locked), so the USB pairs leave the sockets straight. The edge side behind the pins is blocked by the GCT USB4105 locating-peg holes (0.49 mm from the VBUS pads). USER_CC2 re-routed (crossed the new via); Freerouting's 7 dangling vias removed.
- ADSB_Test USB ESD flow-through: the USB data nets are split at each USBLC6-2SC6 (U902 user USB-C, U1001 dev USB-C, U1102 USB-A host). Connector side = new nets `USER_CON_D_P/N`, `DEV_CON_D_P/N`, `USB_HS_CON_D_P/N` on ESD pins 6/4; chip side keeps the old names on pins 1/3 (pins 1-6 and 3-4 are joined inside the part, ST datasheet fig. 17). Freerouting had run both tracks into one pad (stub) and joined 1-6 / 3-4 outside the part. Schematic (both copies), gen_periph.py and both boards; the 6-layer copy's autorouted USB copper on these lines removed (hand-route as diff pairs). Parity clean.
- ADSB_Test 6-layer trial: Freerouting 2.6.0 result imported (best of 5 strategies, "direct-first", after ~22 h). DRC: 10 unconnected (4-layer board: 63), 758 signal vias (4-layer 788), F.Cu nearly unused (232 mm); new issues to clean up: 29 PWR_HI tracks at 0.127 mm, 14 edge-clearance, 7 dangling vias, USB/DSI skew.
- ADSB_Test 6-layer trial copy rebuilt from the fixed 4-layer board (`make_6layer.py --rip`): locked via-free ETH_XO/XI routes kept, 499 connections left for Freerouting.
- ADSB_Test Ethernet layout: RMII pull-ups R815/R814/R816/R805 (RXD1/RXD0/CRS_DV/MDIO) moved from the row under U801 to a row in the gap between the Ethernet and charger blocks, signal pad down, so the lines run one way from the chip towards the P4; R806 (PHY_RST) lower in the gap; R807 (33R REFCLKO series) right at pin 14; C802 (3V3_ETH), R804 (RXER strap) and TP802 below the RMII lines; C804/C806/C807/R801 placed by hand (PLACE synced). Ethernet re-routed; DRC no errors.
- ADSB_Test Ethernet: TX pair polarity swapped at the MagJack too (J801.1 = ETH_TX_N, J801.2 = ETH_TX_P), so neither pair crosses over between U801 and J801. Schematic and gen_periph.py.
- ADSB_Test Ethernet layout: Y801 moved from U801's RMII side to above the chip at XO/XI (pins 4/5, laid flat, XO pad left) with C809/C808 either side; 1V2 caps C807/C806 and TP802 to the pin 6 corner; C802 (3V3_ETH) level with pin 9 in the space Y801 left; C810 beside R810. The RMII side now has room for the lines to the P4; ETH_XO/XI and RXD1 route, MDIO / RXD0 / TXD1_BOOT / TX_EN left for hand routing.
- ADSB_Test Ethernet: RX pair polarity swapped at the MagJack (J801.3 = ETH_RX_N, J801.6 = ETH_RX_P) to remove the P/N crossover between U801 and J801 (100BASE-TX does not care about polarity; the LAN8720A corrects it in 10BASE-T). Schematic and gen_periph.py.
- ADSB_Test Ethernet layout: U801 block moved 5 mm away from J801 and 3 mm down to widen the chip-to-jack corridor (corridor now free of other copper). 49.9R terminations R808-R811 moved from below the chip into the corridor, each on its own track's side so the pairs run through their pads with no stubs or crossings: R810 (RX_P) above the RX pair, R809 (TX_N) below the TX pair, R811 (RX_N) and R808 (TX_P) in the band between the pairs sharing one ETH_AVDD via. C805 off the pair pins to under U801's corner (pin 19); R801 beside RBIAS pin 24; C810 up 1 mm; R805 into the 10k strap row; TP801/TP802 out of the corridor. Ethernet nets re-routed with tidy_routing.py; pairs and ETH_XO / MDIO / RXD0 / RXD1 / TXD1_BOOT / TX_EN left for hand routing.
- tidy_routing.py: `--lane="x0,y0,x1,y1;..."` keeps B.Cu and vias out of hand-routed diff-pair lanes (it may still cross under them on In1/F.Cu).
- gen_netclasses.py: U801's exposed pad may connect with one thermal spoke (its plated holes reach In2 and B.Cu).
- ADSB_Test board: Freerouting result of 30 Nov imported (backup on branch `backup/freerouting-2026-11-30`) and tidied: 428 diff-pair items ripped up for hand routing with the diff-pair router, power necks widened (0.127 mm VSYS/VBUS/PWR tracks), PD_VREG12/27 and CHG_PD_INT at U201 freed (a thin VBUS_USER_RAW detour walled them in), 29 -> 10 open non-pair nets. DRC: no clearance, width, edge or thermal errors; left: 3 tiny dangling stubs, the old USB-C hole warnings, silkscreen.
- gen_netclasses.py: U501, U502, J1702, SW401 and U301 ground pads may connect with one thermal spoke.

### Fixed
- ADSB_Test board: via hops 39 -> 16. The charger nets (CHG_SW1 switch node, CHG_REGN, CHG_BATP), 3V3, 3V3_ETH, ETH_AVDD, RP_TX/RX, PD_VREG27 and others re-joined on B.Cu with the higher via cost; left: 3V3_DEV (joins through its In1 fill islands; re-routing broke it), CHG_PMID (only way past U301), and hops whose straight path is blocked. Open connections unchanged (63), DRC no errors. No crystal net has a via.
- ADSB_Test Ethernet: ETH_XO / ETH_XI ran from U801 down a via and back up (the bridge router's join after the crystal move); now routed by route_critical.py on B.Cu, 0.2 mm, no vias, locked. ETH_AVDD / LED1 / 1V2 re-bridged; ETH_LED2 left for hand routing.
- tidy_routing.py: via cost 12 -> 40 grid cells (1.2 -> 4 mm), so it no longer drops through a via pair to save a millimetre on B.Cu.
- router.py `blocked()`: a track obstacle's half width overwrote the routed track's half width, so every later obstacle was grown by the wrong amount (over-blocking; route_critical.py left nets unrouted it could have routed).

### Added
- ADSB_Test `hardware/gen/placecheck.py`: read-only placement report (decoupling distance, switcher inductor/bulk caps, crystals, ESD, battery area, hand-solder courtyard spacing).

### Changed
- ADSB_Test placement fixes from the report: display charge pumps (C1306/C1310, D1302/D1304, C1307/C1311) moved from x 77-84 to beside L1301 (AVDD_SW caps 46 mm -> 3.7/4.9 mm); C1322 (touch 3V3) to J1302 pin 2 (46 -> 2.7 mm); C318 (CHG_SDRV) 16 -> 10.5 mm; C305 (PMID 10 uF) 7.4 -> 6.4 mm. AVDD_SW, CHG_PMID and VSYS re-routed; DRC clean apart from silkscreen and the old USB-C hole warnings.

### Changed
- ADSB_Test charger: C308 (PMID 100 nF) and C301 (bootstrap 47 nF) swapped back: C301 3.2 mm from BTST1, C308 8.2 mm from PMID pin 29. CHG_SW1 now 7.2 mm of track (was 16.6); charger nets re-routed, DRC clean.

### Changed
- ADSB_Test charger (U301) re-laid out in rows round the IC (L301 6.7 mm from SW, bootstrap/VBUS caps beside it, PMID and VSYS cap columns either side, TPs and PROG/CE/TS resistors moved out, PM1 block shifted left), then the critical caps swapped into the inner ring: C308 (PMID 100 nF) and C315 (SYS 100 nF) 3.1 mm from their pins (were 8.2/8.5), C309 (REGN) 2.3 mm (was 7.7); bootstrap caps C301/C302 and VBUS cap C304 moved out to 6.6-7.3 mm (C303 stays at 3.3). route_critical.py routes CHG_PMID before the charger switch nodes. Now routed: CHG_SW1, CHG_SW2, VSYS_CHG, VBAT_CHG (were partly left for hand routing); left: CHG_PMID into U301.29 (a 3 mm stub to C308).

### Changed
- ADSB_Test Y601 (32 kHz) moved into the space cleared round it (R605/R607/C607 now in the y = 82 row, R605 at 53 mm so it does not short R607; C1001 to x = 193) and turned to 0 deg with C605/C606/R601 re-placed: XTAL32_P/N now 10.5 + 17.9 mm of track (was 8.9 + 22.1). Critical routing re-run; DRC clean apart from silkscreen and the old USB-C hole warnings.

### Changed
- ADSB_Test: POWER (SW401) and SLEEP/WAKE (SW603) moved from the top edge to the bottom edge (new `EDGE_BOTTOM` in gen_pcb.py, dump_placement.py knows it): next to BOOT/RESET and much closer to the bucks' PWR_EN and the module's GPIO12. BT301, D301, D303, R306, R701, C701, TP701 moved out of their way.
- Y801 (25 MHz) turned 180 deg with C808/C809 re-placed: ETH_XI/XO now 16.7 mm of track (was 24.6). Y601 (32 kHz) left as it is: every other rotation and nearby spot routed longer (module pins 16/88 are 17 mm apart).
- Router honours a pad's own clearance when it is larger than the net class's.

### Fixed
- Fan-out vias: stubs narrower than the pad and tried straight along IC pins first (fits 0.4/0.5 mm pitch), longer escapes, a via in a boxed-in exposed pad, a short link to an already-grounded pad of the same part, hole-to-hole spacing between vias of any net, keep-out rule areas respected; DRC rules file had end-of-line comments (KiCad then ignored the whole file). PWR_HI clearance 0.2 -> 0.15 mm so power can neck into 0.4 mm-pitch pins.
- ADSB_Test placement (PLACE arrays in gen_pcb.py): 3 pad shorts and 4 courtyard overlaps removed (R1611/R1613, R1612/R1614, TP413/C1501, TP1203/SH1201, R433, R1001, R1807); 100 parts moved next to the pins they serve: buck/charger/boost input caps and inductors (most now 2-4 mm), crystals with XI facing the chip and their load caps round them, decoupling caps on their own supply pins (LAN8720A, USB2514B, RP2040, FT2232H, STUSB4500, CP2102N, eFuse, m1421, GPS, PAC1954s, buffers, module), m1421 test pads and other tight spots given room. DRC: no overlaps or shorts; schematic parity 0.
- ADSB_Test placement, second pass round the switchers and crystals: 5 V buck L411 4 mm from SW (was 7.7), its input caps 2.2-3.5 mm, bootstrap cap 2.5-3.2 mm, output cap C416 2.7 mm from the inductor; charger 100 nF caps C308/C315 2.2-2.3 mm (were ~8), C309 REGN 2.2 mm, C318 SDRV 6.4 mm (was 17); crystal load caps 3.5 mm from their crystal pads. DRC: no overlaps or shorts; schematic parity 0.
- ADSB_Test current shunts resized for the PAC1954's 100 mV range (~40-75 mV at each rail's expected peak; several light rails only gave 2-20 mV): RS301 battery and RS302 VSYS 10m -> 20m, RS401 3V3 total 10m -> 30m, RS402 5V_SDR 20m -> 50m, RS405 3V3_SD 100m -> 330m, RS406 3V3_ETH 100m -> 1R, RS408 m1421 1R -> 2.2R, RS409 3V3_PERIPH 100m -> 2.2R. Full-scale currents noted on the Power Monitor sheet; BOM lines updated (30m Panasonic ERJ-8BW 1 W, 330m / 2.2R Yageo).

### Added
- ADSB_Test critical routing script `gen/route_critical.py` + grid maze router `gen/router.py`: RF feeds on B.Cu (0.32 mm, no vias) with ground-via fences, all crystal nets, and the PWR_HI nets (0.8 mm, falling back to 0.5/0.3 and necking to 0.15-0.2 mm into fine-pitch pins), locked in group ROUTED_BY_SCRIPT. Routed: all 5 RF feeds, all 11 crystal nets, every switch node except CHG_SW1 to U301.28, the charger PMID / VSYS_CHG / VBAT_CHG stages and both buck inputs. Left for hand routing: CHG_SW1 (U301.28), VBAT_CHG (C316/C317), VSYS (C423, TP303), VBUS_USER_RAW (J901.A4/A9), VBUS_USER (R201), BAT_PACK (R305, TP302), 5V out to RS402/RS403/R413/TP401, GND U1401.23.
- 3V3_DEV power islands on In1 round U1003 / U1701 / U1801 with a via at every supply pin (POWER_ISLANDS in gen_pcb.py): power tracks do not fit into their 0.4/0.5 mm-pitch pins, which is what Freerouting failed on.
- ADSB_Test copper set-up: In2.Cu solid ground plane (layer type power, so Freerouting leaves it alone), ground fills on B.Cu/In1.Cu/F.Cu (0.2 mm clearance = 50R CPWG gap, thermal spokes for hand soldering), 290 ground vias beside the small ground pads (`gen/copper.py`, group AUTO_GND_VIAS). All ground pads connected; DRC: no copper errors.
- Net classes PWR_HI (0.8 mm: charger, VSYS, 5V, 3V3_BUCK, switch nodes; hand-routed), PWR (0.3 mm, autorouted) and GND (fills only); DRU rule allowing one thermal spoke on the boxed-in ground pads of J901/J1001/U1101/U1401.
- `gen_pcb.py` keeps routing across a rebuild (tracks, vias, hand-drawn zones, by net name); `--keep-locked`, `--clear-routing`. Routing workflow in `hardware/gen/README.md`.
- ADSB_Test Dev UARTs: J1701/J1702 (2x10, not fitted) bring out all 16 pins of FT2232H channel A/B (xDBUS0-7 incl. the unused CTS/DSR/DCD/RI handshakes, xCBUS0-7 GPIO, 3V3_DEV, GND), for spare signals or MPSSE (JTAG/SPI/I2C) use of a channel. BOM lines (DNP), parked on the PCB (commented in `PLACE`).

### Changed
- ADSB_Test `gen_pcb.py`: one coordinate rule for every placement array: `(x, y, rot)` = footprint origin in mm from the board's top-right corner in KiCad's normal view (x to the left, y down), rot as KiCad shows it. `BIG` now uses it too (was body centre with `PX0`/`W`/`H` expressions and `rot90`/`rot180`/mouth words); the edge arrays take the position along the edge (was a size used to spread the parts); the panel sockets J1301/J1302 are plain `BIG` entries in line with their slots. Values taken from the current board, so nothing moved. User placement edits (m1421, GPS front end, Ethernet PHY, RP2040 programmer, cans) kept.
- ADSB_Test `dump_placement.py --write` now edits `gen_pcb.py` in place and only where something changed (numbers in PLACE/BIG/EDGE_*, comments out parts moved off the board, uncomments parts moved onto it), keeping hand formatting; `--rebuild` rewrites the PLACE block.

### Added
- ADSB_Test `hardware/gen/dump_placement.py`: reads the saved PCB and writes the per-page `PLACE` arrays in `gen_pcb.py` (`--write`), so parts moved in KiCad survive a regeneration.

### Changed
- ADSB_Test `gen_pcb.py`: all placement arrays moved to the top of the file (`EDGE_LEFT/RIGHT/TOP`, `BIG`, `SLOTS_FRONT`, zone-packer settings) plus a new `PLACE` dict with one list per schematic page, every part listed as `("REF", bx, by, rotation)`: uncommented lines are placed, commented ones parked. Seeded from the current board (55 placed, 415 commented). The zone packer is now optional (`AUTO_ZONES`). Grid/aux origin set to the bottom-view board corner. Round-trip checked: regenerating reproduces every position and rotation.
- ADSB_Test PCB generator: A2 page with the board centred (it hung off the A4 page); the ICs, connectors, switches, crystals, LEDs and the coin-cell holder (55 parts) are packed into their floorplan zones with 2.5 mm between courtyards, clear of the placed parts, slots and corner holes; passives and test pads parked by sheet on both sides of the board.
- ADSB_Test board enlarged to **204.9 × 140 mm** (20 mm border round the panel, Q28 answered): the first placement at 180.9 × 116 was too cramped to hand-solder. `gen_pcb.py` places the panel-tied parts (module, sockets, slots) from the panel corner and the edge parts from their edge; the digital-edge connectors are now ~5 mm apart. Floorplan uses a 2.4 hand-solder spacing factor (was 1.6) with zones defined relative to the panel; all zones under 90 %, 62 % overall.
- ADSB_Test BOM: UK suppliers. Every line has Mouser UK / Farnell UK / RS UK search links; new `uk_bom_upload.csv` (manufacturer, MPN, quantity) for the Mouser, Farnell and RS BOM tools; `uk_stock` column with stock confirmed by hand (FT2232HL: RS 49; FH12-6S: Farnell 321 / RS 25; ESD7351, BAT43W, AO3401A: TME). USB-A J1101 changed to Würth 614004134726 (Molex 0676432910 is out of stock everywhere; same 4-pin + shield pattern). Q29 answered (bottom-contact FPC sockets are right), Q30 updated.
- ADSB_Test PCB: PCBWay standard 4-layer 1.6 mm stack-up written into the board (7628 prepreg 0.1855 mm, Dk 4.74); design rules set to PCBWay minimums (0.127 mm track/space, 0.25/0.5 mm via; the old 0.2 mm minimum track was wider than the 0.15 mm default). Net-class widths recalculated for that stack-up with the new `tools/impedance.py`: USB 0.22/0.15, MIPI and Ethernet 0.18/0.15, RF CPWG 0.32 with 0.20 gap (the old values came out at ~95, ~114 and ~47 Ω). Open questions Q29-Q31 added (FPC socket contact side, out-of-stock parts that set footprints, OSPTEK footprint check).
- ADSB_Test PCB/floorplan: RF and digital edges swapped (bottom view: RF edge left, digital edge right) with the module kept in place, so the USB/Ethernet/microSD/power connectors sit ~30 mm from the module instead of ~100 mm and the digital traffic stays away from the RF. m1421 + GNSS cans, their SMAs, JTAG and Dev Kit headers moved to the left; BOOT/RESET and the battery connector re-placed outside the cells; zones re-planned (all under 90 %; Dev hub now in the digital-edge column next to the Dev USB-C).
- ADSB_Test PCB: panel-cable slots set from measurements of the Waveshare board (LCD 22 × 3 mm at 74–96 mm across, 42.6–45.6 mm up; touch 8 × 3 mm at 34–42 mm, 49.6–52.6 mm up, panel front-view coordinates); J1301/J1302 7 mm inside them; module moved between the two sockets. Floorplan markers updated.
- ADSB_Test sleep: `bsp_sleep()` now also puts the three PAC1954 monitors into their 5 µA sleep mode and the GT911 touch controller to sleep (INT held low); `bsp_init()` wakes the monitors after a button wake-up (`bsp_power_after_wake()`, `bsp_power_monitors_sleep()`).
- ADSB_Test Dev programmer: J1802 3-pin SWD header for the RP2040 (SWCLK, GND, SWDIO in the Pico order, for the Raspberry Pi Debug Probe); the test pads stay.
- ADSB_Test: Ethernet MDI nets renamed ETH_TX_P/_N, ETH_RX_P/_N (and the disabled hub port HUB_DN2_N) to match the `_P`/`_N` pair naming used for USB and MIPI; ETH_100R patterns updated.
- ADSB_Test PCB: panel-cable slots moved in to 30 mm from the panel's bottom edge (tails fold behind the panel and come through past the chip section, as on the Waveshare board); J1301/J1302 7 mm inside them facing the slots; module moved up above the sockets, LA header along the bottom edge, JTAG/Dev Kit/RP2040 headers re-placed. Provisional until the tails are measured.

### Added
- ADSB_Test: SLEEP/WAKE button SW603 (right-angle tactile, digital edge next to POWER) on GPIO12 (LP GPIO) with 10k pull-up, 470R + 100 nF; BSP `bsp_sleep()` / `bsp_sleep_button_pressed()` (expander rails off, C5 held in reset, P4 deep sleep, ext1 wake on the button and optionally the DS3231M alarm); `[sleep]` test; BOM line (CKN9094-ND); test plan 1.17.
- ADSB_Test: Wi-Fi antenna connector. Module IPEX -> 100 mm U.FL jumper -> J601 U.FL -> J602 RP-SMA (Molex 0732513152, bulkhead) on the top long edge, away from the RF-edge SMAs; WIFI_ANT in the RF_50R class; BOM, datasheets, overview text and docs updated. Floorplan and PCB generator support top-edge parts.

### Fixed
- ADSB_Test: current shunts RS201-RS409 had the 4-pin Kelvin symbol on a 2-pad 1206 footprint, so on the PCB pad 2 took the sense net instead of the load (every shunt's power path broken). New `ADSB_Test:R_Shunt_1206_Kelvin_HandSolder` (pads 1/4 current, sense pads 2/3 net-tied on the inner corners).
- ADSB_Test PCB generator: footprints now carry the symbol fields and exclude-from-BOM flags, and unconnected-pin net names are escaped as KiCad does. Schematic parity is 0.
- ADSB_Test PCB: J602 RP-SMA was placed with its whole body (barrel included) inside the board, so its pads sat ~10 mm in, on the panel outline. Edge-mount footprints without a 'PCB Edge' marker now go with their pads 0.5 mm from the board edge and the barrel over it; J601 moved up behind it.
- ADSB_Test: J602 used KiCad's Molex 73251-1153 footprint, whose pads don't match the 73251-3152 (centre pad 2.29 vs 1.78 mm, ground pads 1 mm further out, no plated holes). New `ADSB_Test:SMA_Molex_73251-3152_RP_EdgeMount` from Molex drawing SD-73251-315 (pads both sides, two 0.46 mm plated holes, 'PCB Edge' marker), pads 0.25 mm in from the edge with a 0.2 mm edge-clearance rule for J602.
- ADSB_Test: net classes were lost from `ADSB_Test.kicad_pro` since the PCB start (pcbnew's SaveBoard in `gen_pcb.py` rewrote the project with an empty net_settings), so no USB/MIPI/Ethernet/RF net had its impedance class. `gen_pcb.py` now keeps the project's net_settings; all 29 controlled nets are back in USB_90R / MIPI_100R / ETH_100R / RF_50R.
- ADSB_Test floorplan.png regenerated (it still showed the old layout; only the SVG had been updated).
- Datasheets: hand-saved BQ25792 datasheet and Molex 0732513152 spec filed; Molex sales drawing added to the list. Q21 answered: BQ25792 and BQ25798 are pin-identical, the BQ25798 stays.
- ADSB_Test PCB: panel-cable slots moved to the panel drawings' positions (they were taken from the Waveshare board drawing and were about 45 mm off). LCD slot 56–96 mm and touch slot 32–52 mm from the panel's left edge (front view); J1301/J1302 moved next to them, LA header moved up to clear J1301. Midas MDT070005 datasheet added to the datasheet list.

### Added
- ADSB_Test PCB started (`gen_pcb.py`, run with KiCad's Python / pcbnew): 180.9 × 116 mm, 4 layers, 1.6 mm; M2.5 holes in the four corners; Edge.Cuts slots for the LCD (22 mm) and touch (10 mm) FPCs just outside the panel's bottom edge; panel outline on Dwgs.User. All parts on the bottom side. Edge connectors placed and turned to face out (digital edge: User USB-C, Dev USB-C, USB-A, RJ45, microSD, POWER; RF edge: both SMAs, on their 'PCB Edge' markers); module, m1421 + can, GNSS + can, LA header, both FPC connectors, battery connector, buttons and debug headers placed; the other 466 parts parked beside the board, grouped by sheet. Footprints carry their schematic links and pad nets: DRC schematic parity 0, no courtyard or edge-clearance errors. Bottom-view picture: `hardware/floorplan/pcb_start_bottom.svg`.

### Changed
- ADSB_Test Dev port split from one A2 sheet into three A3 sheets: **Dev USB Hub** (page 10: Dev USB-C, USB2514B, 3V3_DEV), **Dev UARTs** (new page 17: FT2232H, EEPROM, auto-reset, UART buffers; refs 17xx) and **Dev m1421 Programmer** (new page 18: RP2040, flash, LED, BOOTSEL, m1421 buffers, GPIO header J1801, I2C option R1812/R1813; refs 18xx). Connectivity checked identical apart from the renumbering.
- Old full-height placeholder "DESIGN NOTES" boxes removed from Power Input, Charger Battery, Power Rails, Power Monitor and M1421 (they ran into the title block and were partly out of date); each sheet now has a short current note at the bottom-left. Top-level overview text updated (OSPTEK module, LAN8720A, sheets generated).

### Added
- ADSB_Test Dev port: RP2040 spare GPIO0–15 and 17–25 on a 2 × 14 header J1003 (pins not fitted; the holes are test points), and DNP 0 Ω links R1041/R1042 from RP2040 GPIO0/1 (I2C0 SDA/SCL) onto the board I2C bus, so the P4 can talk to the RP2040 with custom firmware.

### Changed
- ADSB_Test: the User USB-C receptacle, its VBUS TVS, bulk cap and data-line ESD moved from the Power Input sheet to the USB User sheet, renamed **User USB-C** (J201→J901, D201→D903, C201→C903, U202→U902). VBUS_USER_RAW and CC1/CC2 reach the STUSB4500 as global labels.
- Floorplan rebalanced for the GPIO header (Dev USB 88 %, display 86 %, all zones under 90 %).

### Fixed
- Kelvin shunts (all RS parts): reference/value text no longer covers the pin numbers (placed left of the body, mid-height).
- PWR_FLAG net labels now hang below the flag instead of over it.

### Added
- ADSB_Test net classes (`gen_netclasses.py` → `ADSB_Test.kicad_pro` net settings): **USB_90R** (7 USB pairs), **MIPI_100R** (DSI clock + 2 lanes), **ETH_100R** (MDI TX/RX), **RF_50R** (m1421 and GNSS feeds), each with its own schematic wire colour and starting pair width/gap (to be recalculated for PCBWay's stack-up). Custom rules `ADSB_Test.kicad_dru`: in-pair skew (USB 0.15 mm, DSI 0.1 mm, Ethernet 0.5 mm), DSI lane-to-lane matching 1 mm, uncoupled-length limits, no vias on RF feeds.
- `tools/kicad_sym_make.copy_symbol()`: copy a library symbol into the project library with pins moved (graphics only).

### Changed
- USB pair nets renamed `*_DP/*_DM` → `*_D_P/*_D_N` so KiCad recognises them as differential pairs (USB_HS, USER, DEV, P4_USJ, FT, RP, RP_HUB).
- U201 STUSB4500: project copy of the symbol with VSYS (pin 22, tied to GND when unused per DS12499) moved to the bottom edge, so its ground connection draws normally.
- Generator: neighbouring side pins tied to GND (e.g. ADDR0/ADDR1) share one wire and one GND symbol. Connectivity checked identical (478 nets); ERC 0.

### Fixed
- Generated sheets: stacked pins (several pins at one point, e.g. the m1421's 4 x VCC / 7 x GND, the SCN-2-11's 3 x GND) printed their numbers on top of each other. `kicad_sch_gen.py` now keeps the lowest-numbered pin of each stack visible and hides the rest as passive pins (KiCad's stacked-pin convention), and draws one stub per stack. Pin-to-net map checked identical before/after (1,641 pins); ERC 0.
- ADSB_Test display sheet: LCD strap resistors (R1317/R1318/R1322-R1324) moved off the 30-pin FPC connector into a row beside it; reset parts below re-spaced.

## [0.24.0] - 2026-10-12

### Changed
- ADSB_Test MCU: **OSPTEK ESP32-P4C5 Core** module replaces the Wireless-Tag WT01P4C5-S1 (Q26). ESP32-P4 rev v3.x + ESP32-C5HF4, 16 MB flash, 32 MB PSRAM, 25 × 25 mm, 88 stamp holes at 1.0 mm, 3.3 V, IPEX antenna, about GBP 13. Inside the module the P4↔C5 wiring is the reference board's (SDIO GPIO14–19, C5 reset GPIO54, C5 IO GPIO6).
- New symbol + hand-solder footprint (`gen_osptek_p4c5.py`, from OSPTEK's pin table and dimension drawing); WT01P4C5-S1 symbol, footprint and generator removed.
- MCU sheet: 3V3_MCU supply (RS404 now 50 mΩ on the 3V3 branch, PM2 CH2; 5V_MCU removed), RTC_VBAT from VBACKUP, CHIP_PU 10k + 1 µF (no reset RC in the module), C5 reset from the Dev port through R606 (330 Ω) onto pad 82 (GPIO54 net), C5 JTAG header removed (pins not on the module).
- RTC: the DS3231M is now optional (DNP; INT on GPIO13) since the P4 RTC has its VBAT back (Q27).
- `board_pins.h` back to the reference-board values: C5 reset GPIO54, C5 IO GPIO6, PM_ALERT GPIO5; spares GPIO12/20/36.
- Test app builds for P4 rev v3 by default again (`sdkconfig.rev1` overlay for the Waveshare boards).
- BOM, floorplan (MCU zone 82 % → 51 %, overall 61 % at 180.9 × 116 mm), architecture, requirements, open questions, test plan and READMEs updated.

### Added
- ADSB_Test block floorplan check (`hardware/floorplan/`: `areas.py` courtyards from the footprints, `floorplan.py` zones, edge budget, mounting holes, panel cable landings, battery shadow; `floorplan.svg/png`) and `docs/floorplan.md`. Result: 188 × 97 mm is too tight (display strip 100 %). With the panel (164.9 × 100 mm) centred and an even 8 mm gap all round, **180.9 × 116 mm** puts every zone at 83 % or less; panel cables through PCB slots, corner mounting holes, POWER switch back on the digital edge. Open question Q28.
- ADSB_Test display: resistor options on LCD FPC pins 5/6 (R1322 DNP, R1323 fitted, R1324 DNP) so panels that use them as UPDN/SHLR scan-direction straps (e.g. the AliExpress 1024x600 MIPI panel the user found) can be set either way; default stays as the Waveshare panel (pin 5 high, pin 6 low).

## [0.23.0] - 2026-10-12

### Added
- ADSB_Test bill of materials (`hardware/bom/`): `parts.csv` (manufacturer part numbers with DigiKey/LCSC codes, prices and stock checked 2026-10-12), `make_bom.py` (netlist → `ADSB_Test_BOM.csv`, `ADSB_Test_BOM.md` with order links, and `digikey_bom_upload.csv` for DigiKey's BOM upload, with `--boards N` and spares for cheap parts). 155 lines, about $173 of fitted parts per board excluding the MCU module, m1421 and PCB.

### Fixed
- ADSB_Test crystal load capacitors: the ABM3 crystals (12/24/25 MHz) are CL 18 pF, so all their load caps are now 27 pF (Ethernet and hub were 18 pF, RP2040 15 pF).

### Changed
- Out-of-stock parts swapped in the BOM for in-stock equivalents: SN74LVC1G125DBVT, BZT52C18-E3-08 (SOD-123), B340A for SS34, TDK/Murata/KEMET capacitors where Samsung parts are obsolete or on 61-week lead times. Still out of stock: FT2232HL (DigiKey due Jan/Feb 2027), ESD7351XV2T1G, Molex USB-A (Marketplace only), FH12-6S (due 2026-10-20).
- ADSB_Test README: sheet table updated for the generated sheets, link to the BOM.

## [0.22.1] - 2026-10-12

### Fixed
- ADSB_Test Ethernet: 10k pull-ups on RXD0/RXD1/CRS_DV so the LAN8720A MODE straps read 111 even with the P4 pins attached (datasheet DS00002165 §3.7); LED resistors 270R as the datasheet figures. REFCLKO-mode timing caveat noted on the sheet and in test-plan step 1.11.
- ADSB_Test microSD: Molex 104031 is push-pull with a normally-open detect switch, so SD_DET is low with a card in (sheet and `board_pins.h`).

### Changed
- Hand-saved datasheets registered: LAN8720A, 93LC56B, MCP1703, C&K OS series, Molex 104031 and 67643. Checked: 93LC56B pin-out (B = fixed x16, as FTDI needs), MCP1703 SOT-23A pins (1 GND, 2 VOUT, 3 VIN), C&K OS102011MA1Q common = pin 2.

## [0.22.0] - 2026-10-12

### Added
- ADSB_Test: all remaining schematic sheets generated (`gen_periph.py`):
  - Ethernet (LAN8720A + HR911105A MagJack, 25 MHz crystal, REFCLKO → P4 REF_CLK, PHY address 1).
  - USB User (CP2102N → P4 UART1, activity LEDs).
  - USB Dev (A2): USB2514B hub → P4 USB-Serial/JTAG, FT2232HL (P4 + C5 consoles with esptool auto-reset), RP2040 + W25Q16 for the stock ADSBee 1421 Programmer, Ioff/open-drain buffers so neither domain back-powers the other.
  - USB Host (TPS259621 eFuse ~1.5 A, 5.7 V clamp, 150 µF, USBLC6, USB-A).
  - GPS (MAX-M10S, VCC_RF active-antenna bias, ESD, edge SMA, PPS LED, optional RF can SH1201).
  - Display Touch (reference-board panel supplies: AP3012 AVDD, VGH/VGL charge pumps, VCOM, 1V8, AP3032 backlight; 30-pin and 6-pin FPCs).
  - Storage Misc (microSD with AO3401A power switch and card detect, TCA6408A expander with enable pull-downs).
  - Test Debug (LA5016 2x20 header with 100R series resistors, PWM pads, M2.5 mounting holes).
- AP3032 symbol (`gen_symbols.py`, new `tools/kicad_sym_make.py`); hand-solder footprints for VQFN-24, QFN-24 (EP2.6), QFN-36 and QFN-56.
- Datasheet entries for the new parts (LAN8720A, MMBT3904, 93LC56B, W25Q16JV, WS2812B, FDS9435A, MCP1703, connectors, diodes, BMI-S-202-F).

### Changed
- m1421 RX: the 74LVC1G97 is now wired as an AND of P4 TX and Dev TX (both idle high, 100k pull-ups). The stock ADSBee Programmer firmware has no mux-select output (its pins: GPIO26 ~SRST, 27 SYNC, 28 TX, 29 RX).
- Ethernet PHY IP101GRI → LAN8720A (KiCad symbol, ESP-IDF driver, cheap breakouts); panel 1V8 LDO RT9193 → AP2112K-1.8.
- TCA6408A bit 5 is now microSD card detect (`BSP_EXP_SD_DET`).
- Generated sheets number their power symbols per page (page × 1000), so KiCad reports no annotation errors. Whole-project ERC: 0 violations, 480 parts.
- Datasheet list: parts no longer on ADSB_Test marked "no longer used".

### Fixed
- Ignore per-config build logs (`build_*_log.txt`); one was committed in v0.21.0.

## [0.21.0] - 2026-10-12

### Added
- ADSB_Test: Wireless-Tag WT01P4C5-S1 (ESP32-P4 + ESP32-C5) symbol and hand-solder footprint (`gen_wt01p4c5.py`, from datasheet v1.3; land pattern to be checked on a real module).
- ADSB_Test: generated MCU Module sheet (page 6: module, 5 V decoupling, 32.768 kHz crystal, I2C pull-ups, BOOT/RESET buttons, C5 strap pull-up, DNP C5 JTAG, spare-pin test pads) and RTC sheet (page 7: DS3231M on VBACKUP) via `gen_mcu.py`.
- ADSB_Test BSP: DS3231M driver (`bsp_rtc_init/get_time/set_time/get_temperature`) and test `[rtc_ext]` (skips if no DS3231M is found).
- ADSB_Test test plan: 1.15 (WTDKP4C5-S1 dev board: chip revision, esp_hosted, pad check) and 1.16 (DS3231M breakout).
- DS3231M datasheet entry.

### Changed
- ADSB_Test adopts the WT01P4C5-S1 module (Q26) and a DS3231M RTC (Q27). Pins: PM_ALERT GPIO5 → 20, C5 reset 54 → 13 and C5 wake 6 → 12 (inside the module), RTC_INT on GPIO6; spares now 36 and 54.
- ADSB_Test power: RS404 now feeds 5V_MCU (module, PM2 CH2); RS405 now 3V3_SD (PM2 CH3); 3V3_P4/3V3_C5 removed. VBACKUP feeds the DS3231M instead of the P4 VDD_BAT.
- ADSB_Test sheets renamed: ESP32-P4 → MCU Module (`mcu_module.kicad_sch`), ESP32-C5 → RTC (`rtc.kicad_sch`).
- ADSB_Test test app: 16 MB flash; builds for P4 silicon below v3 by default (`sdkconfig.rev3` overlay for v3; replaces `sdkconfig.rev1`).
- Requirements CORE-01/02, architecture, open questions, READMEs and PCB-manufacturing rules updated for the module.

## [0.20.0] - 2026-10-12

### Added
- ADSB_Test: optional RF can SH1401 (Laird BMI-S-203-F frame + BMI-S-203-C lid, DNP) over the m1421, combiner and ESD; GNSS can planned with the GPS sheet.
- ADSB_Test: P4 + C5 module option (Wireless-Tag WT01P4C5-S1, fallback Waveshare ESP32-P4-Module) compared in architecture.md, with the pin moves it needs; open questions Q26 (adopt the module) and Q27 (external RTC, as the module has no P4 VBAT pin).
- Datasheet entries for WT01P4C5-S1, Waveshare ESP32-P4-Module and the Laird shield.

### Changed
- pcb-manufacturing.md: castellated-module and RF-can footprint rules.

## [0.19.0] - 2026-10-12

### Added
- `tools/kicad_fp_handsolder.py` + `hardware/gen/gen_footprints.py`: hand-solder footprint copies
  (edge pads lengthened, plated holes in bottom/exposed pads). Made for the ADSBee m1421 (+1.5 mm,
  holes in the MP ground pads), STUSB4500 QFN-24, PAC1954 VQFN-16 and TPS62933 SOT-583.
- Hand-saved datasheets registered (STUSB4500, USBLC6-2, PAC195x, CP2102N, BQ25792); the fetch script
  now uses a hand-saved copy for `manual` entries without retrying the blocked site.

### Changed
- **Rev 1 is fully hand-assembled; PCBWay makes the PCB only** (Q24). docs/pcb-manufacturing.md has
  the footprint rules and the parts needing hot air / a hot plate.
- Generated sheets use the hand-solder footprints; logic gates SC-70 → SOT-23; PD power-path FET
  DMP3013SFV (PowerDI) → **FDS9435A (SO-8)**.
- PAC1954 addresses fixed from the datasheet: 0x10 / 0x11 / 0x12 (ADDRSEL 0 Ω / 499 Ω / 806 Ω);
  STUSB4500 VSYS / VBUS_VS_DISCH / DISCH wiring confirmed from DS12499.

## [0.18.0] - 2026-10-12

### Added
- ADSB_Test **POWER slide switch** (SW401, through-hole, case edge): OFF disables both bucks via a
  shared `PWR_EN`; the charger keeps charging from USB while off.
- **Always-on VBACKUP** (3.0 V, MCP1703 ~2 µA from VSYS) for the P4 VDD_BAT (RTC) and GPS V_BCKP, with
  an optional diode-OR'd CR1220 holder (not fitted).
- `docs/pcb-manufacturing.md`: PCBWay capabilities, start design rules, hand-solder policy and the
  list of fine-pitch parts for PCBWay assembly. Open questions Q23 (answered), Q24 (assembly), Q25.

### Changed
- All generated passives and LEDs moved to **0805 HandSolder** footprints (1206 HandSolder for bulk
  caps and shunts), test points to 1.5 mm pads. Only the ESD7351 (SOD-523 only) stays small.
- The two buck converters share one enable/UVLO divider.

## [0.17.0] - 2026-10-12

### Added
- ADSB_Test **power schematics** generated by `hardware/gen/gen_power.py`:
  - Power Input: User USB-C, STUSB4500 PD sink + DMP3013SFV power path, SMAJ20A TVS, USBLC6-2 ESD,
    input shunt, Dev-VBUS solder jumper (default open).
  - Charger Battery: BQ25798 2S/750 kHz with datasheet values (PROG 8.2k, 2.2 µH, caps, TS divider,
    single-input VAC/ACDRV wiring), 2S pack connector with NTC, battery and VSYS shunts.
  - Power Rails: 2 × TPS62933 (5 V, 3.3 V), Kelvin shunt per rail, TPS22917 load switches for
    5V_LCD / 3V3_ETH / 3V3_GPS / 3V3_M1421, test points.
  - Power Monitor: 3 × PAC1954 on the 12 sense pairs, PM_ALERT.
- Generator: footprint defaults from the library symbol, missing-footprint check, text placement
  for right-pinned symbols, power flags honour local nets.
- Datasheets: TPS2596, TPS22917, DMP3013SFV, USBLC6-2 added to the reference library.

### Changed
- USB-A eFuse TPS25200 → **TPS2596** (KiCad symbol available); 5 V buck fixed as TPS62933.
- M1421 sheet: temporary power flags removed (rails now driven by the power sheets).

### Notes
- ERC on the whole project: 16 items, all cross-sheet drivers on sheets not yet generated. Items to
  confirm against vendor datasheets are listed in architecture.md "Power sheets: schematic status".

## [0.16.0] - 2026-10-12

### Added
- Reference board: `bsp_battery_voltage_mv()` (main battery on GPIO20, ADC curve-fitting
  calibration, ×3 divider) and tests `[battery]` (2 s min/avg/max, flags "no battery" when the
  charger output is cycling) and `[rtc_battery]` (RTC memory + clock retention across a full
  power-off on the VDD_BAT coin cell). `CONFIG_ESP_VBAT_INIT_AUTO=y`.
- README: the two batteries explained (main Li-ion vs RTC coin cell), with a caution that D1
  trickle-charges the coin-cell node (suits ML1220, not CR1220). ADSB_Test open question Q23.

### Fixed
- Schematic generator: Reference/Value text now placed outside the symbol body (no overlap with pin
  names); M1421 sheet re-spaced so no labels overlap or leave the frame; stale "74LVC1G157" in the
  sheet notes corrected.

### Verified on hardware
- Full suite 16 tests, 0 failures. BAT 4.17 V steady in one run, 0.65 V in another (likely no battery
  fitted). VBAT state NORMAL; retention marker set (power-off check pending).

## [0.15.0] - 2026-10-12

### Added
- `tools/kicad_sch_gen.py`: generator that builds KiCad sheets from Python (copies library
  symbols, places them, connects pins via wire stubs + net labels / power symbols / no-connects).
- ADSB_Test **M1421 sheet schematic** (generated by `hardware/gen/gen_m1421.py`): m1421 module,
  **ADSBee 1421 Dev Kit header J1402** (1x6 2.54 mm, Dev Kit comms pinout), 10-pin J-Link header,
  74LVC1G97 RX mux, 74LVC1G32 SYNC OR, 74LVC1G07 Dev reset buffer, activity LEDs, SCN-2-11+ combiner
  + ESD + edge SMA, decoupling, test pads for the LR2021 lines. Netlist checked; ERC shows only the
  expected cross-sheet items (P4/Dev drivers not drawn yet).
- Architecture: Rev A fit options (Dev Kit header by default, solder the module later), pogo-pin
  assessment. Open question Q22 recorded. 74LVC1G97 datasheet added to the reference library.

### Changed
- m1421 RX mux part: 74LVC1G157 → **74LVC1G97** in 2:1-mux configuration (no KiCad symbol for 1G157).

## [0.14.0] - 2026-10-12

### Added
- microSD tests: 4 MiB patterned write + read-back verify with speed and free space, and a
  persistence counter for a power-cycle check (both in `[sdcard]`).

### Fixed
- `[wifi]` crashed when run a second time in the same boot (duplicate default STA netif assert);
  the Wi-Fi stack is now initialised once.
- `[usb]` failed when run a second time (`usb_host_install` → ESP_ERR_INVALID_STATE): the library
  daemon now keeps handling events until all devices are freed, then uninstalls (Espressif pattern).

### Verified on hardware (reference board, rev v1.3)
- Full suite run twice in one boot: 14 tests, 0 failures. USB hub + RTL-SDR enumerate at high
  speed; GPS MAX-M10S answers UBX (SPG 5.10); SD 4 MiB verify OK; display and touch confirmed by eye.

## [0.13.0] - 2026-10-12

### Added
- `[gps]` GPS comms test over UBX (both test apps): auto-baud, UBX-MON-VER (firmware/hardware/module),
  UBX-MON-RF (antenna status/power, noise, jamming) and UBX-NAV-PVT (fix, satellites, UTC). Tells "no
  data at all" apart from "data but no UBX reply". The NMEA + PPS test is now `[gps_pps]`.

### Fixed
- microSD: the SD driver claimed GPIO45 (slot-0 D4 default), which is the card power enable. D4-D7
  are now set unused for 4-bit mode, and the power GPIO is configured once.
- `[sdcard_format]` formatted the card twice (mount-with-format plus an explicit format). Now formats once.
- Documented the expected "host controller with slot registered" log (esp_hosted holds SDMMC slot 1).

## [0.12.0] - 2026-10-12

### Fixed
- **Chip revision:** the reference unit is ESP32-P4 **rev v1.3**, but the builds required rev ≥ v3.0
  (copied from Waveshare's examples), so the bootloader was rejected. The reference test app now
  selects rev < 3 (`ESP32P4_SELECTS_REV_LESS_V3`, min v1.0) with a `sdkconfig.rev3` overlay for
  newer boards. ADSB_Test keeps rev ≥ 3 for new parts, with a `sdkconfig.rev1` overlay to run on the
  reference unit.
- Reference test app console back on UART0 / CH343 (COM4, reliable auto-reset); USB-Serial/JTAG
  (COM3) mirrors the output.

### Added
- `tools/unity_run.py`: runs Unity tests over a serial port unattended (reset, menu, selectors,
  summary, optional log). Used for the first remote hardware run.
- First hardware results on the reference board (bring-up log): `[bsp]`, `[i2c]`, `[wifi]` and
  `[display]` (init) PASS; microSD detected but exFAT mount fails; USB-A saw no devices; GPS not wired.

### Notes
- esptool matches port names case-sensitively on Windows: `com3` fails on the USB-Serial/JTAG port,
  `COM3` works.

## [0.11.0] - 2026-10-10

### Added
- Reference board tests `[usb]` (USB host on the USB-A port via `espressif/usb` ^1.6.0: lists devices
  incl. behind a hub, flags RTL-SDR 0bda:2838/2832) and `[gps]` (UART2 on P3 header GPIO2/3, PPS on
  GPIO4: baud auto-detect, NMEA count, PPS interval/jitter). `[gps]` also in the ADSB_Test app.
- `bsp_sdcard_format()` / `p4c_sdcard_format()` and an opt-in `[sdcard_format][ignore]` test (ERASES the
  card) for large exFAT cards: ESP-IDF 6.1 FatFs has no exFAT (`FF_FS_EXFAT 0`).
- Reference board README: COM3 = P4 USB-Serial/JTAG, GPS wiring table for header P3, >32 GB SD notes.

### Changed
- Reference test app console moved to the P4 USB-Serial/JTAG (the port the board is connected on);
  USB host hub support enabled; FAT long file names enabled; SD allocation unit 32 KB.

## [0.10.0] - 2026-10-10

### Added
- **Reference document library**: `docs/datasheets.json` lists 63 documents (datasheets, TRMs, design
  guidelines, vendor files, repos) for every part on both boards. `tools/fetch_datasheets.py` (stdlib
  only, curl fallback) downloads them into `datasheets/` (git-ignored, public repo) with SHA-256
  manifest and regenerates the committed index `docs/datasheets.md`. 39 of 41 files fetched (plus 22 links); STUSB4500 and
  CP2102N need a manual browser download (sites block scripts).
- ADSB_Test: ESP32-C5 pin and strap table from the C5 datasheet; P4 strapping pins confirmed from
  the P4 datasheet (GPIO34–38).

### Changed
- ADSB_Test **C5 USB-Serial/JTAG removed from the Dev hub**: on the ESP32-C5, SDIO D3/D2 (GPIO13/14)
  are the same pins as USB D-/D+, so with 4-bit SDIO the C5 is flashed/debugged over UART0
  (FT2232H ch B, auto-reset on CHIP_PU + GPIO28). Dev hub port 2 is spare. GPIO26 gets a 10 kΩ
  pull-up so the C5 can't strap into SDIO download mode.
- ADSB_Test charger proposal **BQ25792 → BQ25798**: TI's BQ25792 pages return 404; the BQ25798
  (same family, adds MPPT) is live, I2C address 0x6B confirmed. Pin compatibility to confirm (Q21).
- P4: GPIO2–5 confirmed free for GPS/PM as long as `EFUSE_JTAG_SEL_ENABLE` is never burned.

### Fixed
- Reference board README: PowerShell paths in the test instructions had tab characters where the
  backslash-t of `\tools` / `\test` should be.

## [0.9.0] - 2026-10-10

### Added
- `common/components/p4_board_common`: shared ESP32-P4 helpers: I2C bus + probe, LEDC backlight
  (supports inverted drive), EK79007 MIPI-DSI panel (DSI PHY LDO), GT911 touch (auto-detects
  0x5D/0x14), microSD on SDMMC slot 0 (power-enable GPIO + I/O LDO). Uses `esp_lcd_ek79007` ^2.0.2
  and `esp_lcd_touch_gt911` ^1.2.1.
- BSP API for both boards (`bsp_i2c_init`, `bsp_display_new`, `bsp_display_backlight_set`,
  `bsp_touch_new`, `bsp_sdcard_mount/unmount`), driven from `board_pins.h`.
- Hardware tests: `[i2c]` scan, `[display]` colour bars + backlight sweep, `[touch]`, `[sdcard]`
  write/read. Reference board also has `[wifi]`: AP scan through the C6 via esp_hosted 3.x and
  IDF 6.1's built-in Wi-Fi remote (`docs/wifi.md`).
- `sdkconfig.defaults` from the Waveshare examples (P4 rev ≥ v3, 32 MB QIO flash, PSRAM 200 MHz,
  bootloader log WARN) plus pinned esp_hosted SDIO pins.

### Notes
- Waveshare's pinned Wi-Fi stack (esp_wifi_remote 1.2.5 + esp_hosted 1.4) doesn't build on
  ESP-IDF 6.1. esp_hosted 3.x host is back-compatible with 1.x/2.x co-processor firmware.
- Both test apps build with no warnings. **Not yet run on hardware.**

## [0.8.0] - 2026-10-10

### Added
- Reference board **pin map confirmed from the Waveshare schematic** (`board_pins.h` fully
  populated): I2C 7/8, LCD reset 33, backlight 32, touch reset 23, C6 SDIO 18/19/14–17, C6 reset 54,
  microSD 39–45, UART0 37/38, BOOT 35, USB-JTAG 24/25, audio, CAN, RS485, battery sense, free header pins.
  The board also has a USB-A host socket (J1) on the P4 HS OTG port.
- ADSB_Test **full P4 pin allocation** (51/55 used, spare 12, 13, 20, 36). Reused blocks keep the
  reference pins. Ethernet follows the P4 EMAC IOMUX table and ESP-IDF defaults (MDC 31, MDIO 52,
  PHY_RST 51, RMII 28–30/34/35/49/50). New signals sit on the reference board's P1/P3 header pins
  where possible, so Phase-1 eval wiring uses the same GPIOs.
- ADSB_Test requirement DISP-04: the panel is a bare COG panel, so its supplies (AVDD 9.6 V,
  VGH/VGL, VCOM, 1V8, LED backlight boost) are copied from the reference board. FPC/touch connector
  pin-outs recorded in the Display sheet.

### Changed
- ADSB_Test LCD and touch resets stay on P4 GPIO33/23 (as reference), not the expander. PHY reset on
  GPIO51 (IDF default). Touch INT newly wired (GPIO26).

### Fixed
- Display sheet design notes didn't render (raw newlines in the KiCad string); now escaped.

## [0.7.1] - 2026-10-10

### Changed
- ADSB_Test Q20 answered: board ≈ 188 × 97 mm (≈ 12 mm margins on both short edges: digital
  connectors on one, RF SMAs on the other, C5 antenna at the digital edge away from RJ45/USB-A).
  Prototype case 3D-printed plastic, ≈ 2 mm walls on the short edges, thicker (≈ 3 mm) on the long
  edges for strength; 2 × 18650 behind the board. New requirements MECH-06/07.

## [0.7.0] - 2026-10-10

### Added
- ADSB_Test **7" panel data and stack-up** from Waveshare's dimension drawing and STEP model (no
  bare-panel datasheet is public): lens 164.28 × 99.17 mm, panel 5.7 mm deep, ≈ 1.4 mm tape to
  the PCB top side, all components on the bottom side, 4 × M2.5 at 156 × 89 mm. Panel is EK79007,
  2-lane MIPI-DSI, GT911 touch.
- Requirements MECH-04 (panel bonded to the component-free top side) and MECH-05 (minimum depth:
  mid-mount connectors, battery off-board). Open question Q20 (margin widths, case).
- Reference board: display/touch details and links to the drawing ZIP, examples repo and EK79007AD
  datasheet. Vendor drawing/STEP kept locally (git-ignored).

### Changed
- ADSB_Test C5 back to the **on-module antenna (ESP32-C5-WROOM-1-N16R8)**: Wi-Fi is a backup and the
  unit normally runs offline. Antenna placed in a board margin outside the panel outline.
- Q18 and Q19 answered.

## [0.6.0] - 2026-10-10

### Added
- ADSB_Test **mechanical and RF layout** rules (architecture.md) and new requirements MECH-01..03,
  RF-01..03: screen-sized board with the 7" panel mounted on it; digital connectors on one edge,
  GNSS + m1421 SMA connectors on the opposite edge; optional two-piece RF cans over the m1421
  section, GNSS section and switching regulators.
- Open questions Q18 (C5 antenna variant) and Q19 (panel stand-off height / outline).
- Reference board: link to the Waveshare docs page. SoC, flash and C6 module confirmed from the schematic.

### Changed
- ADSB_Test C5 default is now **ESP32-C5-WROOM-1U-N16R8** (u.FL), because the panel's metal back
  covers the board. WROOM-1 stays an option if a clear antenna edge exists.
- ADSB_Test Dev port keeps the **stock ADSBee 1421 Programmer firmware** (any fork goes in a
  separate repo linking back). Operating rule: Programmer baked image = m1421 firmware version.
  0 Ω links let the RP2040 be isolated from SYNC/~SRST.
- Open questions Q2a, Q8, Q10, Q15, Q16, Q17 answered.

## [0.5.0] - 2026-10-09

### Changed
- ADSB_Test m1421 integration reworked from the PantsForBirds/adsbee repo docs and firmware:
  - **SYNC is a host-driven input**: high at reset = CC1314 ROM UART bootloader, high at run
    time = sleep + LR2021 hand-off. Driven as P4 OR Dev, with a pull-down. Not a message output.
    The activity outputs SD26 (1090) / SD27 (UAT) go to LEDs and LA CH7 / CH11.
  - Dev-port path is now the ADSBee 1421 Programmer firmware on the RP2040 (power-up auto-reflash
    disabled), so the ADSBee web console AT terminal and firmware uploader work unchanged.
    JTAG stays on the 10-pin header for a Segger J-Link. JTAG over Dev USB isn't provided.
  - New requirement M14-05: the P4 can update the m1421 firmware in the field via the ROM bootloader.
  - Layout rules from the module docs (filled/capped vias, keep-outs, paste on all pads).
- ADSB_Test KiCad library replaced with the official **PantsForBirds/kicad-libs (MIT)** m1421 and
  SCN-2-11 parts (3D models included). SYNC pin type corrected to input. Licence file added.
- LA header CH11 changed from P4->GPS TX to m1421 SD27 (UAT activity).

## [0.4.1] - 2026-10-09

### Changed
- ADSB_Test: C5 module fixed as **ESP32-C5-WROOM-1-N16R8** (16 MB flash / 8 MB PSRAM). Room for
  C5 OTA slots, same module as the C5 DevKit.
- ADSB_Test: LA header changed to a **2×20 keyed box header** matching the Kingst LA5016 40-way
  cable (key-side row: CH0–7, GND, CH8–15, GND, PWM1, PWM2). The second row is reserved for an LA5032.
  LA PWM1 can simulate GPS PPS via a DNP link.

## [0.4.0] - 2026-10-09

### Changed
- ADSB_Test: co-processor changed from ESP32-C6 to **ESP32-C5** (dual-band Wi-Fi remote,
  same SDIO/esp_hosted host side).
- ADSB_Test: "M1421" identified as the **ADSBee m1421** dual-band ADS-B module. Pad-level
  integration plan (UART + SYNC + RESET to the P4, SWD + UART to the Dev port via an RP2040
  debugprobe, RF combiner copied from the ADSBee 1421 carrier).
- ADSB_Test: USB-A now targets 1 SDR (AIS etc.), 2 supported, 4 nice-to-have via an external
  hub. eFuse limit 1.5 A, 5 V buck 3 A. Dev bridge FT4232H changed to FT2232H.
- ADSB_Test: battery 2S1P 18650 sized from a new power budget (≥ 1 h with everything running).
- ADSB_Test: slow control lines moved to a TCA6408A I2C GPIO expander (P4 GPIO use ≈ 44/55).
- ADSB_Test: audio confirmed dropped, microSD confirmed kept.

### Added
- ADSB_Test KiCad project library: ADSBee m1421 symbol + footprint and MiniCircuits SCN-2-11
  symbol + footprint, from the ADSBee 1421 carrier design (GPL-3.0, attribution in `lib/README.md`).
- ADSB_Test "Test Debug" sheet: 2×10 header for the Kingst LA5016 (16 signals) and test points
  on every rail. Board pin map updated to match.
- Reference board: key parts recorded from the Waveshare schematic.

### Changed (repository)
- `hardware/vendor/` folders are git-ignored (the repo is public).

## [0.3.0] - 2026-10-09

### Added
- New board **ADSB_Test** (`boards/adsb-test`), derived from the reference board:
  - Requirements, architecture (block diagram, power tree, power-monitor
    channel map, USB topology, GPIO budget, risks, proposed parts), open
    questions, two-phase test plan and bring-up log.
  - KiCad 10 project `ADSB_Test` with 14 hierarchical sheets, each holding
    its design notes. ERC clean (no components yet).
  - BSP component and test app. `board_pins.h` lists every planned signal
    (all unassigned). Test app builds with ESP-IDF v6.1.

### Changed
- Reference board BSP component version moved to 0.3.0, in step with the project.

## [0.2.0] - 2026-10-09

### Changed
- Toolchain moved to ESP-IDF v6.1 (BSP now requires `idf >= 6.1`) and KiCad 10.
- `docs/setup.md` documents the local ESP-IDF, Python venv and KiCad paths.

### Added
- `tools/idf_env.ps1` to load the ESP-IDF v6.1 environment in PowerShell.
- `.gitattributes` for consistent line endings (LF, CRLF for `.ps1`/`.bat`).

### Verified
- Reference board test app builds with ESP-IDF v6.1 for `esp32p4`.

## [0.1.0] - 2026-10-09

### Added
- Project structure for BSPs, test code, documents and KiCad hardware.
- `VERSION` file, this changelog, and versioning / setup docs.
- Board folder for the Waveshare ESP32-P4-WIFI6-Touch-LCD-7B-C reference board:
  BSP component skeleton, test application skeleton, board README.
- `boards/_template` as the starting point for the next (custom) board.
- `.gitignore` rules for ESP-IDF build output and KiCad backups/lock files.
- `CLAUDE.md` with project rules (changelog, versioning, commit workflow).

[Unreleased]: https://github.com/mummyJane/board_bsp/compare/v0.24.0...HEAD
[0.24.0]: https://github.com/mummyJane/board_bsp/compare/v0.23.0...v0.24.0
[0.23.0]: https://github.com/mummyJane/board_bsp/compare/v0.22.1...v0.23.0
[0.22.1]: https://github.com/mummyJane/board_bsp/compare/v0.22.0...v0.22.1
[0.22.0]: https://github.com/mummyJane/board_bsp/compare/v0.21.0...v0.22.0
[0.21.0]: https://github.com/mummyJane/board_bsp/compare/v0.20.0...v0.21.0
[0.20.0]: https://github.com/mummyJane/board_bsp/compare/v0.19.0...v0.20.0
[0.19.0]: https://github.com/mummyJane/board_bsp/compare/v0.18.0...v0.19.0
[0.18.0]: https://github.com/mummyJane/board_bsp/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/mummyJane/board_bsp/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/mummyJane/board_bsp/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/mummyJane/board_bsp/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/mummyJane/board_bsp/compare/v0.13.0...v0.14.0
[0.13.0]: https://github.com/mummyJane/board_bsp/compare/v0.12.0...v0.13.0
[0.12.0]: https://github.com/mummyJane/board_bsp/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/mummyJane/board_bsp/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/mummyJane/board_bsp/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/mummyJane/board_bsp/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/mummyJane/board_bsp/compare/v0.7.1...v0.8.0
[0.7.1]: https://github.com/mummyJane/board_bsp/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/mummyJane/board_bsp/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/mummyJane/board_bsp/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/mummyJane/board_bsp/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/mummyJane/board_bsp/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/mummyJane/board_bsp/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/mummyJane/board_bsp/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/mummyJane/board_bsp/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/mummyJane/board_bsp/releases/tag/v0.1.0
