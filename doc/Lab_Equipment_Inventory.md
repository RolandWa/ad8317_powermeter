# Laboratory equipment inventory

Last updated: 2026-10-24.

This inventory distinguishes equipment explicitly confirmed by the user from equipment discussed for possible use. Example instruments in calibration procedures are not evidence of ownership.

## Project prototype availability

Confirmed by the user on 2026-10-24: the AD8317 power-meter PCB has **not yet been ordered**; no physical project prototype is available. Existing schematic, layout, simulation and dry-run artifacts do not establish possession of a manufactured board. Programming, current-consumption, wake-up, RF calibration and USB interoperability tests on the actual meter remain pending. No separate STM32 development board has been confirmed.

## Confirmed equipment

| Instrument | Manufacturer / model | Order number | Configuration reported by the user |
|---|---|---|---|
| Vector network analyzer (VNA) | Rohde & Schwarz R&S ZNB20 | 1334.3330.64 | Four ports; 3.5 mm RF connectors; 20 GHz upper frequency |
| Automatic vector calibration unit | Rohde & Schwarz R&S ZN-Z52 | 1335.6991.30 | 100 kHz to 26.5 GHz; four ports; 3.5 mm female connectors |
| Primary development/debug and power-measurement tool | STMicroelectronics STLINK-V3PWR | Not recorded | Ownership confirmed by the user on 2026-10-24; designated project tool for programming, debugging and measuring device current consumption; firmware, software setup and measurement configuration not yet verified |
| Wired debug probe | SEGGER J-Link | Not recorded | Ownership confirmed by the user; exact model, serial and target-power capabilities not yet recorded |
| Wireless debug probe | wireless-ESP / wireless-esp8266-dap | Not recorded | Ownership confirmed by the user; actual ESP variant, address and assembly revision require confirmation |

### Reported VNA accessory: bias tees

The user also listed: "Bias tees for R&S ZNB4 and R&S ZNB8 with 4 ports".

This is recorded as supplied, but its exact option number, hardware assignment, and applicability to the ZNB20 have **not been confirmed**. Do not assume from this description that the ZNB20 has operational bias tees.

### Details not yet recorded

- VNA firmware version and installed option list.
- Serial numbers and calibration dates/certificates.
- Bias-tee option number and actual configuration.
- Available RF cables, adapters, attenuators, DC blocks, and USB sensor adapters.

## Installed software

| Software / source | Confirmed status | Details not yet verified |
|---|---|---|
| R&S NRP software from the [NRPxxP software download page](https://www.rohde-schwarz.com/software/nrpxxp/) | User confirmed installation on 2026-10-23 | Exact package name, version, installed drivers, SDK components, and VISA integration |
| R&S Power Viewer | Installed; screenshot confirms V13.25, 24.01.2024, Build 01, Rev 8789, 64-bit | Complete supported-model list and successful physical-device connection |
| Embedded build/debug tools | Locally checked on 2026-10-24: GNU Arm GCC 10.3.1/GDB, CMake 3.31.5, Ninja 1.12.1, Cortex-Debug 1.12.1, SEGGER V9.60/V9.50 and patched OpenOCD-elaphureLink | Detailed paths, limitations and recommended STM32 workflow are recorded in the [firmware requirements](Firmware_Requirements_RS_Emulation_Standalone.md#111-development-environment-locally-verified-inventory); see the separate STM32Cube installation confirmations below |
| STM32CubeMX | Installation confirmed by the user on 2026-10-24 | Version, executable path and installed STM32CubeF3 package/version have not yet been verified; CubeMX installation alone does not establish CubeF3 availability |
| STLINK-V3PWR software | Required for the designated development/test workflow; installation not yet confirmed | Verify compatible ST-LINK drivers/firmware, programming/debug server and STM32CubeMonitor-Power installation before use |

SEGGER Commander did not find a connected J-Link during the software inventory. This does not contradict ownership. No STM32 target was programmed/reset, and no live wireless probe connection was tested during this review.

The download-page URL alone does not identify which packages or optional components were installed. Installation does not confirm NRP-Z21 ownership, legacy driver availability, or a working sensor connection.

Power Viewer is an intended host application for sensor communication and future emulator interoperability tests. The user has stated its purpose, but has not yet reported a successful connection to a physical sensor or emulator.

### Power Viewer: observations from the supplied screenshot

Evidence date: 2026-10-23. These notes describe visible controls and log messages, not exercised features or a complete application specification.

#### Application and libraries

The About dialog reports:

| Component | Reported version |
|---|---|
| Power Viewer | V13.25, 24.01.2024, Build 01, Rev 8789 |
| NrpControl2.dll | V4.29 |
| VXI PnP | Rev 3.7.2.2, 03/2023 |
| Qt | 6.6.0 |
| VISA | 8.0.7331.0, IVI Foundation |
| 64 Bit | Yes |

The application displays its configuration file as `%APPDATA%\Rohde-Schwarz\Power Viewer\settings.ini`. Library versions shown by the application do not by themselves prove that a particular driver is correctly bound to a USB sensor.

#### Visible functions and controls

| UI element | What can be recorded from this screenshot |
|---|---|
| Continuous measurement window | Numeric power display with dBm selected; no numeric result is present |
| Unit selector | A unit-selection control exists; other available units are not shown |
| Analog | Button for an analog presentation; its contents have not been inspected |
| Statistics | Button for statistics; available metrics are not shown |
| Relative / to Ref. | Controls for relative/reference operation; they appear greyed out in the current state |
| Level Offset | Correction control currently showing 0 dB |
| Sensor selector | Selected simulated sensor NRP-Z00, serial 000000 |
| Start/stop toolbar | Green start and square stop controls are visible |
| Message Log | Timestamped discovery, connection, warning, and error messages; Clear and Copy buttons |
| Menus | File, Sensor, Info, Measurement, Data Processing, Configure, Window, Help |

The menus suggest additional configuration and processing surfaces, but their entries have not been opened. Export formats, trace/burst modes, sampling rates, and available statistics cannot be inferred from this screenshot.

#### Simulation and discovery evidence

The measurement panel explicitly displays **SIMULATION**. The log reports:

- Searching for sensors.
- No sensors found; simulation enabled as NRP-Z00.
- Opening NRP-Z00, 000000 as a legacy device.
- Closing and selecting the simulated sensor.
- A displayed power range of -67 dBm to +23 dBm for Continuous and OTA Single.

This confirms that Power Viewer has an internal simulation/fallback mode. It does **not** demonstrate discovery of an external USB emulator or a real NRP-Z21, nor that the simulation's displayed power range applies to the project's hardware. "OTA Single" is visible in the log, but its configuration and meaning have not been investigated.

#### Visible diagnostic issues

- A log error states: "At least v7.2 of R&S VISA is necessary. Please update R&S VISA installation".
- A warning reports that a USB string descriptor was not returned, with Error=31 and a reference to string descriptor 0.
- The About dialog separately reports VISA 8.0.7331.0 / IVI Foundation. That line does not establish the installed **R&S VISA** version, so the warning must not be dismissed solely because 8.0 exceeds 7.2 numerically.
- The screenshot does not identify which USB device caused the descriptor warning. Do not attribute it to NRP-Z21 or the project emulator.

For future interoperability checks, distinguish three outcomes: application starts, internal simulation runs, and an actual external sensor is discovered and measured. Only the first two are evidenced here; even simulation shows no numeric reading in the supplied frame.

For emulator research, inspect the installed package's documentation, driver INF files, SDK examples, and libraries where available. Verify legacy NRP-Z21 support separately from support for newer NRP sensor families.

## Discussed equipment: ownership not confirmed

| Instrument / accessory | Status |
|---|---|
| R&S NRP-Z21 RF power sensor | Discussed for use with the ZNB20; the user has not explicitly confirmed possession |
| R&S NRP-Z4 passive USB adapter | Discussed as a connection accessory for the NRP-Z21; possession not confirmed |
| R&S NRP-Z3 active USB adapter | Discussed as an alternative connection accessory; possession not confirmed |

Do not treat other NRP sensor models or example signal generators mentioned in project documentation as available laboratory equipment.

## Relevance to this project

- **ZNB20:** characterize input matching and RF transmission, subject to suitable calibration, adapters, and measurement setup.
- **ZN-Z52:** automatic vector/S-parameter calibration of the VNA. Its 26.5 GHz upper limit does not extend the ZNB20 beyond 20 GHz.
- **NRP-Z21, if obtained/confirmed:** absolute RF power reference over 10 MHz to 18 GHz and external power-sensor operation with the ZNB. It does not cover the ZNB20's entire frequency range.
- Vector calibration with the ZN-Z52 and absolute power calibration with a power sensor serve different purposes; one does not replace the other.
- Before connecting a power sensor, ensure that no unintended bias-tee DC reaches its RF input.

## Related references

- [Firmware requirements: standalone operation and R&S interoperability](Firmware_Requirements_RS_Emulation_Standalone.md) -- current schematic findings, implementation scope and acceptance gates.
- [NRP USB/SCPI emulation research](NRP_USB_SCPI_Emulation_Reference.md)
- [Project calibration procedure](Calibration_Procedure.md) -- required/example equipment, not an ownership inventory.
- [Official ZNB user manual](https://www.rohde-schwarz.com/us/manual/rs-znb-user-manual_78701-29151.html)
