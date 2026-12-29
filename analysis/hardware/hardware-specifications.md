# Hardware specifications and manufacturer documentation

> **Port notation:** **UART0 = RS485-1/RS485-2 (shared pack bus)**; **UART1 = RS485 pair in the CAN socket**; **UART2 = local display/Bluetooth port**. UART1 carries RS485 traffic; the actual CAN interface uses separate pins in the same socket.

The Seplos 48150 and 48200 manuals describe the 150 A and 200 A configurations of the 1101-10E. Use the rating on the fitted hardware when choosing the applicable manual. The 48150 remains the reference for the examined 150 A board.

## Sources and page numbers

- **H150:** [Seplos BMS 48150-1101-10E (EN).pdf](<../../vendor/docs/specs/Seplos%20BMS%2048150-1101-10E%20%28EN%29.pdf>), 35 PDF pages. Revision table V2.0,
  2022-07-25; cover marked 48V150A; PDF metadata date 2022-10-20. SHA256:
  `410da133d8b23d7d93057d1f3ee972c53e331b3ad56bd4c905024f5eb73fe116`.

- **H200:** [Seplos BMS 48200-1101-10E (EN).pdf](<../../vendor/docs/specs/Seplos%20BMS%2048200-1101-10E%20%28EN%29.pdf>), 35 PDF pages. The cover identifies the 48 V, 200 A version. SHA-256
  `e870bd746b1e186aa4ff47ea431fb1ade0f21a1ffbeb07816529b7b8a9ae1d85`.

Page numbers count PDF pages from 1. Both revision tables identify document V2.0 dated 2022-07-25 and mention V16 functions. Both documents predate OEM 16.06.13.

## Current ratings and example settings

| Manufacturer entry | PDF page | H150 | H200 |
|---|---:|---:|---:|
| Continuous charge and discharge, typical | 11 | 150 A | 200 A |
| Continuous charge and discharge, maximum | 11 | 160 A | 210 A |
| Charge overcurrent alarm, configurable | 15 | 150 A | 200 A |
| Rated capacity example, configurable | 17 | 150 Ah | 200 Ah |

The limiter examples on p.9 and overcurrent settings on pp.15–16 also vary. The two manuals use the same CAN/RM485 socket pinout on p.27. Configuring a different alarm or capacity does not change the hardware rating.

## Additional specifications and accessory evidence

| Topic | Source | Additional information and limits |
|---|---|---|
| Cell voltage accuracy | H150 p.6, §3.1 | ±10 mV at 0–45 °C; ±30 mV at −20–70 °C. Manufacturer limits, not measured. A 1 mV display increment does not imply 1 mV accuracy. |
| Cell thermistors | H150 p.6, §3.2 | 10 kΩ, B=3435; temperature deviation within ±2 °C. Resistance reference temperature and B interval are unspecified; do not assume this describes every internal sensor. |
| Current and SOC accuracy | H150 p.6, §3.3/3.5 | Claimed better than ±1% current and ±5% SOC; percentage reference and full conditions unspecified. No automatic 5%-deviation correction command follows from this claim. |
| Hardware current rating | H150 p.11 | Continuous charge/discharge 150 A typical, 160 A maximum; output resistance <2 mΩ and operating current <40 mA. These are ratings of the 48150 product. Firmware replacement does not upgrade the hardware rating. Nominal current is distinct from configurable overcurrent protection. |
| Operating environment | H150 p.11 | Operating voltage 40–59 V; −20–70 °C. Storage −40–85 °C and humidity 10–85%. These are BMS specifications, not cell charging permissions. |
| Alarm contacts | H150 p.8, §3.17 | Two optional dry-contact alarm channels with different event groups, detailed below. No GPIO mapping, pinout, rating or proof of installation on any particular board; these specifications do not establish remotely controlled relays. |
| Aerosol contact | H150 p.8, §3.18 | Optional contact causes a BMS fault alarm. It does not establish fire-extinguisher actuation, polarity, connector or event-bit mapping. |
| Bluetooth feature scope | H150 pp.8–9, §3.19 | Data/alarms, parameter and switch editing, inverter configuration and individual-battery selection in parallel installations. No wire-protocol definition or proof of a master proxy to other packs. |
| Actual display models | H150 pp.32–34 | LCD003_PCBA-V11 pictured; text also names LCD005. The separate LCD004 manufacturer specification below documents a Bluetooth accessory. Do not assume LCD003/004/005 share a protocol format or revision compatibility without capture evidence. |
| Display dimensions | H150 p.33 | Drawing: board 105×55 mm, mounting centres 100×50 mm, display area 66.3×38.3 mm. Accessory-specific, not universal case dimensions. |
| Automatic address chain | H150 pp.10/31, §3.22/10.5 | Optional automatic DIP addressing, COM OUT/COM IN chain drawing, default limit 16 units. Supports the firmware interpretation but does not identify exact GPIO-to-RJ45 wiring. Firmware still admits 21 slaves. |
| RM485 in the CAN socket | H150 p.27, §10.1 | Explicit 9600-baud RS485 interface with pinout. Additional written evidence for UART1 already used in practice. |
| Separate cell-group taps | H150 pp.24–26 | Harness A ends at CELL8+; B begins separately at CELL9−. The manual relates the two taps to measurement accuracy. Four cell thermistors split across the harnesses. This adds a physical connection drawing to the documented P83–P86 connector compensation; it does not permit an arbitrary connection order. |
| Connection and use constraints | H150 pp.26/35 | Assembly order B−, harness A, harness B, B+, then charger/load; disconnect load and switch off before reverse disassembly. No series-connected BMS; external switch input must not be connected to other equipment without compatibility confirmation. The 100 V component rating is not a 100 V operating rating. |
| LED patterns | H150 pp.18–19 | Blink on/off pairs 0.25/3.75 s, 0.5/0.5 s, 0.5/1.5 s; SOC bands 25/50/75%; highest active SOC LED flashes while charging. Intended behavior, not a newly verified implementation of the LED driver. |

### Socket pinout

H150 and H200 p.27 assign **1/8 to RS485-B, 2/7 to RS485-A, 4 to CAN-H,
5 to CAN-L and 3/6 to ground**. Both specify RM485 at 9,600 baud and CAN at
500 kbit/s. The firmware's MUST mode uses 100 kbit/s.

H150 p.28 labels UART0 pins 4/5 internal communication. Pinout evidence does
not expand OEM command permissions.

### Optional dry contacts

H150 §3.17 channel 1: SOC alarm, temperature alarm/protection, undervoltage
alarm/protection and charge/discharge overcurrent alarm/protection. Overvoltage
is explicitly excluded. Channel2: temperature-sensor failure, short circuit,
cell voltage above cell OVP+30 mV, cell-difference fault and transient overcurrent.
Open/closed behavior, contact rating, connector and OEM .13 implementation
are unspecified. This is not proof that AA/AB commands directly drive these
two alarm contacts.

## LCD003 and LCD004 display specifications

The manufacturer specifications are retained unchanged in
[`vendor/docs/specs/displays/`](../../vendor/docs/specs/displays/):

| Display | Retained specification | Document revision | Hardware revision entry on PDF p.1 |
|---|---|---|---|
| LCD003, without Bluetooth | [LCD003 Display without Bluetooth (EN).pdf](<../../vendor/docs/specs/displays/LCD003 Display without Bluetooth (EN).pdf>) | V1.5, 2024-10-15; 13 PDF pages | Literal `LCD003-PCBA-14V`, dated 2023-03-22 |
| LCD004, with Bluetooth | [LCD004 Display with Bluetooth (EN).pdf](<../../vendor/docs/specs/displays/LCD004 Display with Bluetooth (EN).pdf>) | V1.4, 2023-07-24; 14 PDF pages | Literal `LCD004-PCBA-12V`, dated 2023-03-22 |

Original download sources and SHA-256 identities:

- [LCD003 manufacturer PDF](https://www.enjiebms.com/uploads/file/20250427/lcd003-en.pdf):
  `7bec60eb6dcdf44f411e69f37edac29a136d1f67b7ebbd15c843de9d41c35744`.
- [LCD004 manufacturer PDF](https://www.enjiebms.com/uploads/file/20250427/lcd004-en.pdf):
  `f33a9a8db2fac933b47ac7c2e94e3ce659670126397a36e89857e086cab616b0`.

Both PDFs define the same **display-side** connector on actual PDF p.5, section 2.4:

| Pin | Function |
|---|---|
| 1 | GND |
| 2 | GND |
| 3 | RX, data received by the display |
| 4 | TX, data transmitted by the display |
| 5 | VCC, 3.3 V supply |

The GND rows' English explanation says “Anode”; preserve the explicit GND
signal designation rather than treating this wording as a positive supply.
The `14V`/`12V` strings above are literal hardware revision labels, not supply
ratings: the connector tables specify **3.3 V**. Confirm connector orientation
and the cable mapping against the actual board; this table does not number
the BMS-side connector.

The PDFs include dimensions, measurement/alarm pages and CAN profile selection.
LCD004 also describes Bluetooth and the EN BMS app on PDF pp.12–13. Neither
specification defines RX/TX electrical thresholds, display current consumption,
baud rate, packet layout or CRC. A 3.3 V supply does not establish 3.3 V UART
signal compatibility. The [binary protocol analysis](../protocols/binary-display-protocol.md)
defines firmware behavior; confirming an accessory's actual frame format still
requires a capture. These specifications do not establish revision-equivalence
with the LCD003_PCBA-V11 pictured in H150 or compatibility with an arbitrary
replacement screen.

## Firmware behavior and specification differences

Firmware conditions for P81 cycle counting, SOC corrections/protection, recharge waiting, connection compensation, current limiting, standby shutdown, charge activation, precharge and master broadcasts are covered in [states and triggers](../firmware/states-and-triggers.md),
[original power behavior](../firmware/power-on-off.md), and
[SOC, capacity and persistence](../firmware/soc-capacity-and-persistence.md). “At least 300 history
records” is a minimum specification; the firmware supports 500×128-byte records.
The SOH claim does not establish a working SOH estimator: documented firmware
outputs remain fixed 100%.

| Manual statement | Interpretation against existing evidence |
|---|---|
| Cycle increment after 80% discharge. | Configurable P81, not a new algorithm or a universal default. |
| OVP discharge release >10 A and UVP charge release >3 A. | OEM .13 uses >10 A for about 10 s and a ≥3 A UVP charge path. |
| OVP recovery requires voltage and SOC<96%. | Firmware separates OVP hysteresis and intermittent-recharge inhibition. |
| Charger detection at port>pack+0.5 V. | The analyzed .13 path uses+1.0 V with its MOSFET conditions; another path has separate hysteresis. |
| 6-second button operation. | Firmware's documented >3-second detection remains authoritative for the analyzed version. |
| H150 p.30 master table sets DIP8 ON for 2–8 units. | Visually confirmed table error; conflicts with examples on the same pages. DIP5–8 encode slave count; two units use DIP5 ON,DIP8 OFF. |
| H150 §9.1 calls CELL15+ B+. | Conflicts with its 16S diagram and CELL16+ row; do not use as wiring advice. |
| H150 says three display types but names only LCD003/LCD005. | The list is incomplete. Use the separate display specifications for LCD003/LCD004 accessory details. |
| Ambient-temperature protection stops both directions. | Distinguish warning from protection. This does not mean ambient temperature never inhibits current; the actual masks and priorities are documented from code. |
| Passive limiter current can be set. | P71 sets duration; current findings indicate a hardware-defined limiting current. No additional configurable physical limiter-current register is established. |
| Sleep table maximum 50 µA,typical 0; prose says zero consumption. | Undefined measurement/supply conditions; not proof of zero drain or RTC/SOC retention. |
| Block diagram draws MOSFETs in the B+→P+ branch. | Not a circuit schematic or sufficient evidence for actual high-/low-side placement, body-diode behavior or isolation. |

H150 does not specify EMU1101-EXT functions, a 64 service command, a new SOC write
route, RTC setting over actual CAN, or a universal 55…AA display frame format. The [capability matrix](../../mod/docs/firmware/uart-write-capabilities.md) defines the implemented EMU1101-EXT access paths.

Useful future checks are accessory model identification, passive display captures,
thermistor measurements and tracing automatic address-chain wiring. Alarm/aerosol
contacts need the matching populated board and connection documentation first.
No hardware access, parameter modification or firmware update was performed.

A focused [internal-address-line audit](internal-address-chain.md) adds 50 actual-Thumb
checks. Exact RJ45-to-GPIO wiring remains unproven. The original PDFs are in the [specifications directory](<../../vendor/docs/specs>).


## SH Energy catalogue: EMU1101 product family

[SH Energy BMS-Catalog.pdf](<../../vendor/docs/oem%20catalog/SH%20Energy%20BMS-Catalog.pdf>) has 25 PDF pages; its file metadata gives a creation/modification date of 2024-07-08, not a printed catalogue revision. SHA-256: `5ff105d56f292bb91c902f74a96dab440a28a1aca422896f75bef3407163fe74`. All references below use actual PDF pages, starting at 1.

Page 11 identifies **EMU1101** in the heading and explicitly shows a **1101-10E variant with hardware V16** in the lower photograph:

- PCB silkscreen: **`EMU1101_PCBA-V16`**.
- Product sticker: **`1101-48100-10E-V16`**.
- Manufacturer silkscreen: **`SH ENERGY TECH`**.

These markings are part of the photograph, not searchable PDF text. They identify the pictured board as platform EMU1101, variant 1101-10E and hardware V16. The photograph does not identify its firmware build, explain the shared firmware header's literal `10D`, establish every populated option across variants, or prove binary compatibility by itself.

| Catalogue evidence | Meaning for the examined BMS and limits |
|---|---|
| p.11 explicitly describes positive-side protection and a common charge/discharge port. p.6 describes a shared negative reference. | Direct manufacturer evidence for the advertised topology, beyond the manual's block drawing. It is not a circuit schematic, a component-level trace of the examined revision, or proof of electrical isolation when logically off. |
| pp.8/11 list 8–16 series cells and 100/150/200 A variants; p.11 highlights 15/16S. | Family ratings and supported product configurations. The 300×100×30 mm entry on p.8 spans EMU1101/EMU1102. These are catalogue dimensions, not a mounting drawing or permission to change cell count/wiring or upgrade a board's current rating through firmware. |
| pp.8/11 specify integrated 10 A current limiting with active/passive modes. | Primary-source corroboration of the nominal hardware limiter and both operating modes. It does not add an adjustable limiter-current parameter; P71 is duration. Active current limiting does not mean active cell balancing. |
| p.11 lists charging and standby balancing. | Consistent with Group6.bits0–2 and P64 in the [parameter reference](../firmware/configuration-parameters.md). No balancing-current value or active energy-transfer balancer is specified for EMU1101 here. |
| p.11 names RS485, CAN and RM485, parallel operation and automatic addressing. | Corroborates the two RS485 roles and optional address chain. It supplies no RJ45 pinout, UART numbering, electrical levels, GPIO mapping or proof that UART1 pairs are interconnected between packs. |
| p.11 lists optional 200 W heating, an adapter board exposing communication/reset/LED/address-switch functions, 4.3-inch LCD and Bluetooth. | Additional accessory/expansion evidence. It does not identify the installed display model, prove its 55…AA format, or establish that heating/adapter hardware is fitted. The 200 W figure is a catalogue option rating. |
| p.11 advertises sleep consumption below 10 µA; p.6 gives a generic 1 µA claim. | Conditions, supply point and fitted accessories are unspecified. These are not measurements and do not override the sleep-current limits in H150. |
| p.11 advertises more than 40 compatible inverter models. | Marketing scope, not 40 firmware protocol builders or a model-by-model certificate. OEM .13 has seven named selectable CAN families, with aliases/default fallbacks; see [CAN protocols](../protocols/can.md). |

The separate **ELPS48-ABG** controller on p.14 advertises a combined display, one-key bank switching, automatic group addressing, touchscreen, Bluetooth/Wi-Fi and app access to pack parameters. It is an accessory/controller lead for further investigation, not proof that an ordinary EMU1101 display or Bluetooth module proxies other packs. This page supplies no firmware confirmed for hardware V16, connector pinout, protocol or confirmed compatibility path.

The catalogue's other product pages describe different hardware. EHVS500 relay channels, its BMU passive-balancing current, and active-balancer features elsewhere must not be transferred to EMU1101. The general AFE/harness, certification, power-saving and current-limiting claims on p.6 do not establish revision-specific wiring instructions, certification coverage or the exact firmware state machine.

The catalogue belongs under `vendor/docs/oem catalog/`: it is an original multi-product manufacturer source. The Seplos CAN specification belongs under `vendor/docs/protocol specs/`; its [firmware comparison](../protocols/can.md#manufacturer-can-specification-scope-and-differences) describes what applies to OEM .13.
