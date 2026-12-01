# AD8317 sensor firmware requirements: standalone operation and R&S interoperability

Status: requirements for implementation, not a description of working firmware.

Hardware availability, confirmed by the user on 2026-10-24: **the project PCB has not yet been ordered and no physical prototype is available**. References to current or "as-built" geometry in earlier analyses describe the design/model, not a user-confirmed manufactured and assembled meter. Physical programming, RF calibration, USB interoperability, wake-up and current-consumption tests remain pending.

User additions: mandatory battery sleep with MENU wake-up, a blanked display and the analog RF rail switched off; continuous power display during NRP-Z emulation, polling and charging indicators, battery icon and percentage, firmware version in the menu, and a pulsing warning 3 dB below the upper measurement-range limit.

Documentation language: project files and documentation authored or updated for this work are to be written in English. Conversation with the user may be in Polish or English. Original manufacturer documents, existing source filenames and protocol identifiers remain unchanged.

## 1. Purpose and input decisions

The device is to be a battery-powered RF power meter with an AD8317, STM32F373RCTx, OLED and two buttons. It shall:

1. Measure without a computer, USB cable or running R&S application.
2. Provide measurements and configuration through USB-C.
3. Ultimately work with **original R&S Power Viewer as an external sensor**, rather than relying on the application's internal simulation.
4. Allow a separate interoperability test with the user's R&S ZNB20.
5. Report the actual limitations of its RF signal chain, including in protocol-compatibility mode.

**Frequency coverage confirmed by the user while preparing this document: 1 MHz to 10 GHz; initial validation from 100 MHz to 6 GHz.** Setting a frequency within this range is not proof of measurement accuracy.

The document distinguishes:

- **Fact**: established by the schematic, component documentation or cited source.
- **Requirement**: a condition for the future implementation and its acceptance.
- **Proposal**: a UX or implementation parameter requiring approval during implementation.
- **Blocker / to be verified**: missing evidence or a hardware problem preventing a reliable claim.

Current implementation state: the `firmware/` directory is empty. HAL, DMA, SCPI and power-saving descriptions in the older DRD are plans, not evidence of an existing implementation. This document does not modify the schematic, PCB or calibration scripts.

## 2. Sources and review coverage

### 2.1. Evidence hierarchy

1. The current hierarchical schematic and its connectivity exported with KiCad 10.0.7.
2. Datasheets for the components actually used and manuals for the specific R&S family.
3. User confirmations about equipment and the visible contents of the Power Viewer screenshot.
4. Circuit/EM analyses, reports and calibration data, subject to their provenance.
5. The older DRD, project-memory notes and example code: design intentions only where they do not contradict higher-priority sources.

A working netlist was exported to the analysis-session directory. The schematic sheets below remain the reproducible repository sources; the export is not a new project file. Recheck pin assignments and blockers after schematic changes.

### 2.2. Source-file register

| ID | File / document | Use and limitations |
|---|---|---|
| H1 | [Top-level schematic](../kicad/ad8317_powermeter.kicad_sch) | Hierarchy and current device configuration |
| H2 | [RF_Frontend](../kicad/RF_Frontend.kicad_sch) | AD8317, termination, capacitors, filtering and TADJ |
| H3 | [MCU](../kicad/MCU.kicad_sch) | Pins, ADC, REF3030, EEPROM, clock and debugging |
| H4 | [Power_Management](../kicad/Power_Management.kicad_sch) | Charger, both LDOs, battery measurement and EN |
| H5 | [User_Interface](../kicad/User_Interface.kicad_sch) | USB-C, buttons, OLED and USB protection |
| D1 | [AD8317](AD8317.pdf) | IC frequency coverage, logarithmic detection, limits and frequency-dependent characteristics |
| D2 | [STM32F373xx, DocID022691 rev. 7](en.DM00046749.pdf) | Pinout/AF, SDADC, supplies and USB; particularly sections 3.7.1-3.7.2, 3.13, 3.24 and 6.3.23 |
| D3 | [REF30 / REF3030](ref30.pdf) | 3 V reference, tolerance and dropout; manufacturer: Texas Instruments |
| D4 | [AP2112](AP2112.pdf) | EN high enables the LDO; EN low disables it |
| D5 | [AKY0638 battery](AKY0638.pdf) | LP603450 specification, nominally 3.7 V / 1200 mAh; actual installation and protection require confirmation |
| D6 | [Joy-IT OLED module](karta-katalogowa-2176922-modul-wyswietlacza-joy-it-sbc-oled01-24-cm-096-cal-128-x-64-pixel.pdf) | Candidate SSD1306, I2C, 128 x 64 module; the schematic confirms the header, not the installed module |
| R1 | [NRPxS(N), rev. 26](NRPxSN_UserManual_en_26.pdf) | Modern SCPI, USBTMC, measurement, status and return to legacy mode |
| R2 | [NRP18S-xx, rev. 17](NRP18S-xx_UserManual_en_17.pdf) | Differences in the attenuator-equipped family; do not copy its ranges to the AD8317 |
| R3 | [NRP-Z11/Z21/... rev. 09](NRP-Z11_Z21_Z31_Z41_Z61_Z211_Z221_Manual_en_09.pdf) | Commands and operation of older sensors; no complete USB packet specification |
| R4 | [R&S USB/SCPI research](NRP_USB_SCPI_Emulation_Reference.md) | Detailed interactions, manual page references, formats and emulation limitations |
| R5 | [Command catalog](NRP_SCPI_Command_Catalog.csv) | 498 manual-specific entries: 221 + 208 + 69, not 498 unique features to implement |
| R6 | [Laboratory equipment inventory](Lab_Equipment_Inventory.md) | Confirmed ZNB20, ZN-Z52, software and Power Viewer observations |
| A1 | [Older DRD](../Micro_RF_Power_Meter_DRD.md) | Original concept; outdated pins, power, USB and some parameters |
| A2 | [ADC analysis](ADC_Signal_Path_Analysis.md) | Signal-chain budget and resolution; calculations do not replace ENOB testing and include outdated NTC assumptions |
| A3 | [Laboratory optimization](Lab_Optimization_DC_to_6GHz.md) | 100 MHz to 6 GHz target, calibration and compensation; "DC" in the title does not establish RF measurement down to DC |
| A4 | [S11 analysis](S11_Analysis_J1_to_AD8317.md) | AD8317 model uncertainty, EM port-reference problems and the need for VNA measurements |
| A5 | [RF optimization plan](RF_Input_Optimization_Plan.md) | Proposed changes, not evidence of implementation; read with the later A4 analysis |
| A6 | [RF input targets](RF_Input_Targets_vs_Lab_Power_Meters.md) | Matching/accuracy targets, not achieved specifications |
| A7 | [ADL5507 versus AD8317](ADL5507_vs_AD8317.md) | Alternative-detector study; does not change the installed U1 to an ADL5507 |
| C1 | [Calibration procedure](Calibration_Procedure.md) | Measurement plan; example instruments do not establish ownership |
| C2 | [Calibration report](../cal/results/Calibration_Report.md) | Explicit dry-run; frequency table extends beyond the report header |
| C3 | [Temperature report](../cal/results/Temperature_Calibration_Report.md) | Material for evaluating the method; insufficient provenance to accept it as unit-specific calibration |
| C4 | [RF table in C](../cal/results/calibration_table.h), [JSON](../cal/results/calibration_table.json) | 29 anchors, 1 MHz to 10 GHz; format and frequency type need correction before use |
| C5 | [Temperature table in C](../cal/results/temp_cal_table.h), [JSON](../cal/results/temp_cal_table.json) | 19 anchors, 100 MHz to 6 GHz; not the same grid as C4 |
| C6 | [RF calibration script](../cal/calibration.py) | Sequence and adapters; silent simulation fallback and voltage reconstruction from power are unacceptable for production calibration |
| C7 | [Temperature script](../cal/temp_calibration.py) | Current code describes a different grid from the saved results; inputs must be versioned |
| C8 | [Phase 1 data](../cal/results/phase1_raw.json), [phase 2 data](../cal/results/phase2_raw.json), [temperature data](../cal/results/temp_raw.json) | Collected working data; not sufficient by themselves to establish measurement traceability |
| T1 | [Existing test scaffold](../tests/Power_Meter_Validation_Suite.py) | COM/serial, old PID and incorrect `OK` expectations; not an R&S USB interoperability test |
| M1 | [Front panel and mechanics](../mech/front_foil_BOM.md) | Two keys, NEXT+/MENU- labels and screen orientation; do not accept "Max DC 50 V" as a safe rating for the complete input |
| P1 | [EMerge output review](../emerge_results/emerge_output_review.md), [baseline](../emerge_results/golden/run_20260810_010924/README.md) | Simulation artifacts and limitations; no proof of RF calibration |
| P2 | [EMerge pipeline](EMerge_export.md), [KiCad formats](KiCad.md) | Tooling material; the project map at the end of the KiCad description is outdated |
| P3 | [SMA/HFSS coupon](../sim/hfss/hfss_sma_coupon_gcpw_opt.md) | Separate transition-simulation design, not measured sensor characteristics |
| P4 | [Project memory](../memory/project_ad8317.md), [toolchains](../memory/build_toolchains.md), [conventions](../memory/toolchain_conventions.md) | Implementation context; historical hardware claims yield to H1-H5 |
| G1 | [Wireless probe README](../../wireless-esp8266-dap/README.md), [OpenOCD guide](../../wireless-esp8266-dap/docs/openocd.md) | Sibling repository: supported probe variants, direct elaphureLink transport and experimental alternatives; not proof of STM32F373 target testing |
| G2 | [elaphureLink interface](../../wireless-esp8266-dap/openocd/elaphurelink.cfg), [experimental TCP interface](../../wireless-esp8266-dap/openocd/cmsis-dap-tcp.cfg) | Actual local OpenOCD configuration; use the direct patched backend, not the experimental bridge |
| G3 | [Wireless VTref/power](../../wireless-esp8266-dap/docs/vtarget.md), [UART bridge](../../wireless-esp8266-dap/docs/uart_bridge.md) | Voltage sensing/output and UART depend on probe variant and assembled hardware; do not copy pinouts across ESP8266/C3/S3 |
| G4 | [Earlier J-Link/wireless notes](../memory/testing_jlink_wireless_dap.md) | Historical examples, largely MAX32672-specific; recheck against current binaries, schematic and actual probe |

The collected-file inventory and the scope of the Markdown documents were reviewed. Electrical, RF, R&S and calibration sources in the table received the most detailed analysis. This does not imply revalidation of every generated Gerber, 3D model, plot, Touchstone file or solver log. Agreement between the schematic, manufactured PCB and assembly requires a separate check.

[PP printing](../pp_3d_printer_setup_spec.md), [horn-antenna manufacturing](../pp_horn_antenna_manufacturing_spec.md) and notes about other projects, HPC and general tooling do not define this firmware's behavior. They were not used as the basis for measurement requirements.

## 3. Hardware that the firmware must actually support

### 3.1. Components and RF signal chain

**Facts from H1-H5:**

- U1: **AD8317**, not ADL5507.
- U2: **STM32F373RCTx, LQFP64**, RC variant: 256 KiB Flash, 32 KiB SRAM.
- U3: REF3030, 3.0 V reference.
- U4: ADP150AUJZ-3.3-R7, analog supply.
- U5: **BQ24092DGQ**, not BQ24090 or MCP73831.
- U6: AP2112K-3.3, digital supply.
- U7: M24C02-WMN, **2 Kbit = 256 bytes**, sharing the bus with the OLED.
- J1: Wurth 60312202114307 SMA; J2: USB-C USB 2.0 receptacle.
- Two buttons, SW1/SW2; four-pin OLED header J3; battery connector J4.

Signal chain:

```text
J1 SMA
  +-- R1 100 ohm -- GND
  +-- R2 100 ohm -- GND
  |
  +-- C1 47 nF --> AD8317 INHI
                    INLO --> C2 47 nF --> GND
                    CLPF --> C6 8.2 pF --> GND
                    TADJ --> R5 12 kohm --> GND
                    VOUT --> R4 1 kohm --> VSET
                    VOUT --> R3 1 kohm --> PB0/VDET
                                          |
                                        C3 1 nF
                                          |
                                         GND
```

R1 || R2 gives a nominal 50 ohm termination, but the parallel detector impedance and parasitics affect matching. The schematic has no fixed 30 dB attenuator. The nominal VDET RC cutoff is approximately 159 kHz; it does not alone determine overall measurement bandwidth. C6 is the CLPF filter capacitor, not an input-matching capacitor.

**Requirement RF-01:** do not add 30 dB to results by default. Calibration coefficients shall reference the result to SMA J1; external-attenuator correction shall be a separate, explicitly enabled function.

### 3.2. Pin map and consequences

| Function | Actual connection | Firmware requirement |
|---|---|---|
| VDET | PB0, pin 26 | SDADC1_AIN6P, channel 6 in the appropriate single-ended mode; alternatively ADC_IN8 for diagnostics |
| Battery | PB1, pin 27; R18/R19 = 100 kohm/100 kohm, C10 = 100 nF | ADC_IN9; `Vbat = Vdivider * (R18 + R19) / R19`, nominally x2 |
| Board/RF NTC | PB2, pin 28; R22 = 100 kohm to analog 3.3 V, R21 = 10 kohm NTC to GND | SDADC1_AIN4P or a verified SDADC2 configuration; PB2 is not an ordinary ADC input in this pin table |
| SW1 / NEXT+ | PC8, pin 39, switching to GND, C9 = 100 nF | Pulled-up, active-LOW input with debounce; EXTI8 |
| SW2 / MENU- | PC9, pin 40, switching to GND, C30 = 100 nF | As above; EXTI9, shared EXTI9_5 interrupt |
| OLED and EEPROM | PA9 SCL, PA10 SDA, pins 42/43 | **I2C2**, AF4 according to D2; not I2C1 |
| Analog EN | PB14, pin 34 -> U4.EN, R8 = 100 kohm to GND | HIGH enables U4; see the power-sequencing blocker |
| CHG | PB15, pin 35 -> U5.CHG, D2 LED cathode | Active-LOW status input; check levels/pull-up; do not drive it as an LED output |
| USB | PA11 D- / PA12 D+, pins 44/45 | USB FS; CDC is not a substitute for USBTMC/legacy |
| SWD | PA13 / PA14, pins 46/49 | Preserve access for bring-up and updates |
| UART on J5 | UART_RX label -> PC4; UART_TX label -> PC5 | D2 identifies PC4 as USART1_TX and PC5 as USART1_RX; verify header and cable directions |
| References | VREF+ pin 17 / VREFSD+ pin 33 | REF3030 3.0 V; conversions must not assume 3.3 V |
| Analog domains | VDDA pin 13 from U4; VDDSD pin 32 from digital 3.3 V | Check supply and reference conditions separately |
| MCU VBAT | Pin 1 to digital 3.3 V | Not the battery measurement input and not an independently battery-backed RTC |
| BOOT0 | Pin 60, JP2, R23 = 10 kohm to GND | SWD/bootloader recovery plan after configuration verification |

**Requirement ADC-01:** PB1 cannot be the negative differential input of SDADC channel 6 because it measures the battery. Do not copy a differential PB0/PB1 configuration from a HAL example.

**Requirement ADC-02:** PB2 acquisition and SDADC configuration switching shall account for filter settling, timestamps and rejection of transient samples. Do not mix temperature samples into the RF buffer.

**Requirement ADC-03:** establish SDADC code format and scaling, including sign, single-ended offset and gain, from RM0313 and the selected HAL version. Verify using reference voltages. `raw / 65535 * Vref` is not an approved conversion for every SDADC mode.

## 4. Hardware blockers before bring-up

These items take priority over implementing USB and claiming battery operation. They are schematic observations, not measurements of an assembled unit.

| ID | Problem / evidence | Closure condition |
|---|---|---|
| HW-01 | U6.EN connects only to R17 = 100 kohm to GND. This disables the AP2112 [H4, D4] | Correct or confirm the actual digital 3.3 V startup circuit; an unpowered MCU cannot enable its own regulator |
| HW-02 | MCU VDDA comes from U4, whose EN is pulled down and driven by PB14. D2 requires VDDA to arrive before VDD and be >= VDD during startup; it also supplies reset/RC/PLL [H3, H4, D2 section 3.7] | Remove the dependency on MCU startup to supply VDDA. Separate the switchable detector/reference rail from required MCU supplies, or provide another D2-compliant solution. Mandatory analog shutdown during sleep requires a hardware correction, safe signal states and measurements of both rails' complete sequencing |
| HW-03 | No HSE crystal/oscillator; PF0/PF1 are unconnected. D2 section 3.24 requires the USB 48 MHz clock to come from an HSE-based PLL | Provide a suitable HSE source and correct clocks; do not claim USB compliance using HSI alone |
| HW-04 | In the netlist, D+ on both sides of FL1 connects only the MCU, USB and protection; no 1.5 kohm pull-up is present. D2 section 6.3.23 requires USB_DP pull-up | Verify/provide the required pull-up and controlled attachment/detachment, including during battery operation |
| HW-05 | No direct VBUS signal to the MCU. CHG is not a reliable equivalent of "cable connected" | Design safe VBUS/disconnection sensing; do not pull up USB lines without VBUS or promise cable-insertion wake-up without hardware evidence |
| HW-06 | Both 3.3 V LDOs are cell-powered; dropout limits correct AD8317/REF3030 operation before deep cell discharge | Measure the minimum voltage for valid measurement and protective stop, with hysteresis and temperature/load margin |
| HW-07 | The NTC divider is **100 kohm / 10 kohm**, not 10 kohm / 10 kohm; at 25 degrees C it nominally gives about 0.3 V from a 3.3 V supply | Confirm MPN, B/Steinhart-Hart characteristics and divider supply. Charger R16 is a different NTC |
| HW-08 | BQ24092: R11 ISET = 1 kohm, R12 PRETERM = 2 kohm, R13 = 0 ohm to +5 V/ISET2 | Check the specific BQ24092 datasheet, charge current, thermal behavior and total USB budget before approving power descriptors; do not derive them from the old DRD |
| HW-09 | R1/R2 are **before C1**, directly from SMA to GND [H2] | Prohibit external DC at J1. A 50 V capacitor does not give the complete input a 50 V DC rating; use an appropriate external DC block and verify protection |

Also confirm both CC Rd resistors, C-to-C cable operation in both orientations, battery/PCM protection, suspend consumption and absence of backfeeding. A USB-C receptacle does not establish USB-PD support or permission for arbitrary charging current.

### 4.1. MCU connection review: categorized correction and verification register

Review date: 2026-10-24. Evidence: a fresh hierarchical netlist export from H1-H5, KiCad 10.0.7 ERC, and D2 pin/alternate-function tables, low-power description and SDADC electrical characteristics. This is a design review; no electrical schematic/PCB correction, firmware implementation or physical validation has been performed. A UART mapping annotation was subsequently added to H3 without changing connectivity; the documentation-only closure of MCU-HW-05 is recorded in section 4.2. Other entries below remain open for implementation or verification. Correct pin assignments are retained, not treated as faults.

#### Category A - Hardware corrections before PCB manufacture

| ID | Priority / finding | Required correction and closure evidence |
|---|---|---|
| MCU-HW-01 | Blocking: U6.EN is held LOW; U4 also supplies MCU VDDA but depends on MCU PB14 to start | Close HW-01/HW-02. Separate required MCU supplies from switchable RF loads. D2 requires VDDA to power up before or with VDD/VDDSD and meet their voltage relationships; check VREFSD+ against VDDSD as well. Review the corrected sequence before manufacture and measure it during bring-up. Firmware cannot repair an unpowered or improperly supplied MCU. |
| MCU-HW-02 | Blocking for the intended deepest sleep: MENU on PC9 supports STOP wake, not dedicated STANDBY WKUP | Select the final lowest-power architecture before routing. PA0/WKUP1 and PC13/WKUP2 are available candidates on this package, subject to D2/RM0313 verification of the selected mode. Design the wake polarity explicitly: the present active-LOW button is not automatically compatible with rising-edge WKUP. Do not promise STANDBY button wake on PC9. |
| MCU-HW-03 | JTAG/SWO fault: J5.6 reaches PA3, not JTDO/TRACESWO | Route the required signal to PB3, pin 55, if JTAG/SWO is retained. PA13/PA14 SWD and PA15 TDI assignments are valid. Verify the PCB and harness after correction; do not enable SWO on PA3. |
| MCU-HW-04 | Connector fault: ERC reports duplicate J5 pin 7 on UART_RX and hidden KEY; the header is not standard Cortex wiring | Correct the symbol's duplicate pin and reconcile symbol, footprint and physical pinout. Prefer a standard SWD header plus separate UART connector. If retaining a custom header, document and verify its isolated adapter; never attach a standard cable blindly. |
| MCU-HW-05 | UART naming ambiguity: UART_RX reaches PC4/MCU TX; UART_TX reaches PC5/MCU RX | Keep the valid USART1 pins, but use unambiguous MCU-relative names or explicitly document probe-relative naming. PC4 must reach probe RX and PC5 must receive probe TX. |
| MCU-HW-06 | Blocking for instrument USB: missing HSE and unresolved attachment/VBUS design | Close HW-03 through HW-05. Provide the required HSE-based USB clock and verify D+ pull-up/controlled attachment and safe VBUS detection. |

#### Category B - Firmware configuration and acquisition requirements

| ID | Required implementation | Constraint / rationale |
|---|---|---|
| MCU-FW-01 | Use PB0, pin 26, as SDADC1 channel 6 in single-ended mode for RF | The assignment is correct. ADC_IN8 is only the alternative 12-bit diagnostic path. PB1 measures battery voltage and must not become the RF differential negative input. |
| MCU-FW-02 | Select and verify SDADC input mode, gain and signed/offset scaling before implementing voltage conversion | D2 specifies a zero-reference single-ended range up to VREFSD+/gain, versus VREFSD+/(2*gain) for single-ended offset mode. At 3.0 V reference and gain 1, the latter is limited to 1.5 V and may clip VDET. Start evaluation with zero-reference/gain 1; approve only after RM0313/HAL and full VDET-range checks. Do not substitute an assumed unsigned 16-bit formula. |
| MCU-FW-03 | Acquire the local NTC on PB2 using SDADC1 channel 4 or SDADC2 channel 6 | PB2 is not a regular 12-bit ADC channel. Consider periodic SDADC2 temperature acquisition to avoid switching the RF SDADC1 channel; this is a proposal, not a mandatory continuously powered second converter. Compare settling, sample continuity and energy before selection. Use the actual 100 kohm/10 kohm divider. |
| MCU-FW-04 | Acquire battery voltage on PB1/ADC_IN9 with adequate sampling time | Account for the approximately 50 kohm source resistance and C10. Never repurpose the pin as the RF differential input. |
| MCU-FW-05 | Configure PA9/PA10 as I2C2 SCL/SDA, AF4 | Existing wiring is valid. Start with 100 kHz; R6/R20 are 10 kohm to digital 3.3 V. Enable faster operation only after rise-time/capacitance checks, including any OLED-module pull-ups. |
| MCU-FW-06 | Configure current PC8/PC9 buttons as active-LOW pulled-up inputs, with debounce and EXTI8/9 as needed | PC9/EXTI9 can wake STOP. Bind the final wake configuration to the approved hardware revision; do not present STOP support as proof of STANDBY support. Handle a held MENU without a wake/re-sleep loop. |
| MCU-FW-07 | Configure PC4/PC5 as USART1 TX/RX, AF7, and preserve SWD access on PA13/PA14 | UART pin function is defined from the MCU perspective regardless of old net labels. Do not use PA3 as SWO or depend on full JTAG before its routing correction. |
| MCU-FW-08 | Treat RF, reference and SDADC settling as acquisition states | R3/C3 = 1 kohm/1 nF has a nominal cutoff near 159 kHz, not a complete anti-alias specification. Account for input loading, digital-filter settling and startup/channel changes; publish SETTLING rather than apparently valid transient results. |

#### Category C - Electrical and regression verification

| ID | Verification work | Acceptance evidence |
|---|---|---|
| MCU-TEST-01 | Review supply/reference sequencing and loading | Corrected schematic plus measured startup, shutdown and sleep/wake rails, including VDDA, VDD, VDDSD and REF3030. Verify reference drive/decoupling and no backfeeding; a 3.0 V nominal label alone is insufficient. |
| MCU-TEST-02 | Validate actual SDADC transfer and complete VDET range | Independent known input voltages, including values above 1.5 V where within the approved mode/input range; correct channel, gain, sign and clipping behavior. Measure noise/repeatability and settling. Nominal 16-bit resolution is not a 16-bit accuracy claim. |
| MCU-TEST-03 | Exercise RF acquisition alongside temperature, battery, OLED and host traffic | No mixed-channel RF samples, stale results, missed-sample concealment or unqualified transients; compare the proposed separate-SDADC and multiplexed schedules if both are evaluated. |
| MCU-TEST-04 | Qualify I2C electrical timing and powered-off peripheral behavior | Measured rise time at the selected rate, working EEPROM/OLED transactions, visible timeout/recovery failures, and no SDA/SCL back-powering if a peripheral supply is switched off. |
| MCU-TEST-05 | Qualify buttons, sleep and debug/UART wiring | STOP wake on the current PC9 connection; deepest-state wake only on the corrected approved circuit. Test held/repeated presses, cold restart after SRAM loss, UART directions, SWD reset recovery and JTAG/SWO only if corrected. Measure power without debug-in-low-power settings or backfeeding. |

Category A is a pre-manufacture design gate; Category B can be developed without the PCB but must follow the approved pin/power revision. Category C requires physical hardware for electrical acceptance and must be explicitly skipped, not reported as passing, while no PCB is available. Close these entries with a hardware/firmware revision and evidence; do not close them merely by adding a configuration comment.

### 4.2. Review status, UART compatibility and low-power resistor budget

#### Checked by schematic/netlist and document review

| Item | Result / status | Remaining work |
|---|---|---|
| RF input PB0 | Correct SDADC1 channel 6 assignment; not a wiring fault | Implement and electrically verify single-ended mode, gain, scaling, input loading and full-range conversion. |
| I2C PA9/PA10 | Correct I2C2/AF4 assignment; R6/R20 = 10 kohm is an intentional low-current choice | Retain these values initially and use 100 kHz. Qualify actual rise time, module pull-ups and bus capacitance before changing speed or resistance. A slower bus is preferred over unnecessarily stronger pull-ups. |
| Temperature PB2 | Valid SDADC1 channel 4 or SDADC2 channel 6; not a regular 12-bit ADC input | Proposed implementation: periodic SDADC2 channel 6, leaving SDADC1 for RF. Verify loading/settling and energy; do not assume the input has infinite impedance. Optional redesign: move NTC to currently unused PC0, pin 8 / ADC_IN10, for 12-bit acquisition; this is not an approved pin change. |
| Battery PB1 | Correct ADC_IN9 assignment; 12-bit ADC is sufficient for voltage/status indication | Use adequate sampling time for R18/R19/C10. With a 3.0 V reference and 1:2 divider, ideal battery-referred quantization is about 1.46 mV; this is not an accuracy specification. |
| MENU PC9 | Valid EXTI9/STOP wake; not dedicated STANDBY WKUP | Hardware decision/correction still required for the deepest sleep goal; verify polarity and held-button behavior. |
| VDDA | D2 section 3.7 and supply notes on page 55 checked again: VDDA also supplies reset, RC and PLL blocks, not only ADC | Keep required MCU supplies within D2 conditions. Do not switch off VDDA while retaining the other MCU supplies. Disabling its voltage monitor does not authorize removing VDDA. Separate switchable RF loads; shut down unused ADC/SDADC internally. |
| UART to XIAO ESP32-C3 DAP | Pin-to-pin UART mapping checked against the probe schematic/netlist and firmware, as shown below | MCU-HW-05 naming clarification is complete by an English annotation in H3. Physical operation and harness approval remain pending; this does not close duplicate J5 pin 7, TDO/SWO or power issues. |

Probe sources: [XIAO ESP32-C3 schematic](../../wireless-esp8266-dap/circuit_ESP32C3_Xiao/ESP32C3_Xiao_wireless_DAP.kicad_sch), [UART bridge implementation](../../wireless-esp8266-dap/main/uart_bridge.c), [bridge configuration](../../wireless-esp8266-dap/main/wifi_configuration.h), and [older ESP8266 schematic](../../wireless-esp8266-dap/circuit/ESP8266.kicad_sch). The bridge is enabled in the reviewed source configuration, initially at 115200 baud on TCP port 1234; the firmware actually installed on the physical probe has not been identified.

| Programmer - XIAO ESP32-C3 J1/J3 | Direction | Powermeter - J5 | Assessment |
|---|---|---|---|
| Pin 5: VCOM_TX, GPIO21/D6 via R14 | ESP TX -> STM RX | Pin 5: PC5 / USART1_RX | Correct |
| Pin 7: VCOM_RX, GPIO20/D7 via R9 | ESP RX <- STM TX | Pin 7: PC4 / USART1_TX | Correct |

Connect 5-to-5 and 7-to-7 with common GND for this UART mapping. Powermeter UART net names are probe-relative; they are not reversed electrical connections for this probe. This is not approval of the complete debug cable. The older ESP8266 variant has a different connector: J1.3/GPIO2 TX goes to powermeter J5.5, and J1.5/GPIO3 RX goes to powermeter J5.7; do not apply the C3 pin numbering to it.

#### Calculated resistor currents: not measured sleep consumption

| Circuit | Nominal current / condition | Low-power implication and required action |
|---|---|---|
| Battery R18 + R19 = 200 kohm | 21 uA at 4.2 V; 18.5 uA at 3.7 V | Continuously drawn from the cell while connected, including MCU sleep. Changing PB1 mode or disabling ADC does not disconnect it. Evaluate a high-side switched divider if necessary to meet the sleep budget; this is a proposed hardware change, not implemented. |
| RF NTC R22 + R21 = 110 kohm at nominal 25 degrees C | About 30 uA from 3.3 V | Drawn while its supply is on; varies with temperature and supply. It disappears only if the divider supply is actually removed without backfeeding. Separate this load from mandatory MCU VDDA. |
| I2C R6/R20 = 10 kohm each | About 330 uA per line held LOW at 3.3 V, or 660 uA for both LOW; assumes LOW near 0 V | Not a constant idle load: released HIGH lines draw principally leakage through the pull-ups, not 330 uA each. Firmware shall release the bus in sleep rather than hold it LOW. Check powered-off peripheral paths and external/module pull-ups. |

External resistors connected to a fixed supply cannot be disconnected by turning off an MCU internal pull-up or peripheral. Internal GPIO pulls can be disabled separately. A switchable external supply needs hardware and a defined safe state for every attached pin; full MCU power removal also needs an independent MENU power-on mechanism.

For I2C, use `tr approximately 0.847 * Rpull-up * Cbus` as a design estimate: 10 kohm gives about 424 ns at 50 pF and 847 ns at 100 pF. Qualify against the applicable I2C/peripheral rise-time limits (1000 ns for Standard-mode); simply lowering clock frequency does not waive electrical timing requirements. Measure energy per transaction as well as idle current: weaker pull-ups do not automatically minimize total system energy when transfer duration changes.

#### OLED and RF current: provisional budgeting inputs

The user supplied the following generic OLED estimates on 2026-10-24. They are unverified planning inputs, not specifications for the installed SBC-OLED01 model, measured results or acceptance limits. Its available module datasheet does not specify supply current. Do not assume identical current at 3.3 V and 5 V; module conversion losses, contrast, refresh configuration and illuminated pixel count affect consumption.

| User-described OLED condition | Supplied estimate | Interpretation / verification needed |
|---|---|---|
| All pixels dark / "screen completely off" | 0.01-0.1 mA | Do not assign this range to a black framebuffer without measurement. Black pixels, controller display-off and supply removal are different electrical states. Measure the complete module, not only controller current. |
| Blank screen / standby | 0.5-1 mA | Generic estimate with no identified controller/charge-pump configuration. Define the actual commands and supply state before comparing measurements. |
| Text display | 5-15 mA | Use as a provisional normal-screen estimate only. Sparse lit text on a dark background is not equivalent to dark text on a mostly lit background. |
| All pixels lit at maximum contrast | 20-30 mA, possibly 40 mA on some modules | Provisional high-load scenario, not a guaranteed maximum. Include a full-frame pattern in power characterization. |

For comparison, D1 specifies AD8317 quiescent current of 22 mA typical (18-30 mA in its electrical table) and disable current of 200 uA typical with TADJ = VPOS. At 3.3 V, 22 mA corresponds to about 73 mW. Current TADJ wiring does not provide MCU-controlled disable. Removing RF supply can reduce consumption further, but residual leakage/backfeeding and regulator consumption must be included; it must not remove required MCU VDDA.

Measure OLED current for the actual normal UI, all-dark framebuffer with display enabled, all-lit framebuffer, controller display-off, and hardware supply-off if implemented. Record supply voltage, contrast, controller/charge-pump state and I2C pin conditions. Use STLINK-V3PWR with a defined module or complete-board measurement plane; do not report whole-board current as OLED-only current. A residual 10-100 uA is not automatically negligible against a deep-sleep budget.

#### Still requiring change or an explicit design decision

- **Mandatory hardware corrections:** digital-regulator enable/startup, valid VDDA/VDD/VDDSD sequencing and RF power separation, J5 duplicate pin 7, and USB clock/attachment/VBUS design.
- **Conditional hardware corrections:** PB3 routing if JTAG/SWO is required; MENU wake circuitry if STANDBY or full power removal is selected. Current SWD and PC9 STOP capability do not establish those functions.
- **Low-power optimization decision:** evaluate switching the battery divider and ensure the NTC divider is off in the unused state. Include switch leakage, ADC settling, LDO/charger consumption, OLED and debug backfeeding in the total budget. Do not blindly increase divider resistances without checking ADC input leakage/loading and acquisition time.
- **Firmware work:** periodic auxiliary conversion, SDADC range/scaling/settling, I2C2 at the qualified slower rate, released idle bus and revision-correct sleep/wake sequencing.
- **Physical evidence pending:** no PCB is available. All resistor currents above are calculations; connector comparison, ERC and netlist equality are not measurements of current, UART communication or RF accuracy.

## 5. RF measurement assumptions

### 5.1. Frequency coverage, signal type and result validity

- **RF-02:** frequency setting range: 1 MHz to 10 GHz. Use `uint64_t` for Hz or another type covering the entire range. `uint32_t` overflows above approximately 4.295 GHz.
- **RF-03:** qualification stages: first 100 MHz to 6 GHz, then separately 1-100 MHz and 6-10 GHz. Each sub-band requires actual power, temperature and S11 measurements. AD8317 operation to 10 GHz does not guarantee PCB accuracy, especially above 8 GHz [D1, A4].
- **RF-04:** the user or host supplies frequency. The circuit does not detect frequency; "AUTO frequency" must not imply automatic carrier detection.
- **RF-05:** the basic measurement profile is **CW / quasi-CW**. The AD8317 is a logarithmic detector, not an equivalent of an R&S multipath true-average/RMS sensor. Do not claim equivalent readings for arbitrary modulated, pulsed, multitone or high-crest-factor signals.
- **RF-06:** -54 to 0 dBm is the script's characterization grid, not an approved accuracy range. The AD8317 upper log-conformance limit depends on frequency and can be below 0 dBm. D1's +12 dBm absolute maximum is not a normal operating level or a guaranteed rating for the complete input.
- **RF-07:** store qualified `Pmin/Pmax` limits depending on frequency, temperature and supply conditions. Outside these limits, report the appropriate flag rather than clamping to a plausible minimum/maximum.
- **RF-08:** each result shall include at least power, time, sequence number, frequency, temperature, battery voltage, configuration/calibration generation and validity flags.

Minimum flags: `VALID`, `UNCALIBRATED`, `FREQ_UNQUALIFIED`, `UNDER_RANGE`, `OVER_RANGE`, `LOW_BATTERY`, `TEMP_INVALID`, `TEMP_OUT_OF_CAL`, `SETTLING`, `STALE`, `ADC_FAULT`, `SIMULATION`. Detect no-RF and overload using measured characteristics, not solely fixed voltage thresholds from an analysis.

Display resolution, such as 0.01 dB, is not an accuracy claim. The +/-0.15 to +/-0.35 dB estimates and RSS budgets in A3 remain calculated targets. Accuracy acceptance requires a separately approved uncertainty budget and measurements independent of the fitting points.

A6's **proposed targets**, not achieved specifications, are retained: post-calibration error within +/-0.5 dB and return loss at J1 >=15 dB, with 20 dB as the goal. Before E6 acceptance, define their power, temperature and frequency ranges and the decision rule incorporating reference uncertainty. Current A4 models suggest parts of the band may not meet the matching target; firmware cannot repair physical S11. A6's claim of guaranteed +/-1 dB uncalibrated accuracy across the full frequency/power range is not adopted.

### 5.2. Conversion, averaging and offset

**CAL-01:** keep the following separate:

1. ADC/reference-voltage calibration.
2. Frequency-dependent factory calibration of the signal chain at J1.
3. Temperature compensation.
4. Operational zeroing, if its physical method is validated.
5. User correction for external attenuator/cable loss.
6. Relative presentation against a stored reference.

For positive slope magnitude `s` [V/dB] and the model `Vdet = V0 - s * P`:

```text
P_base_dBm = (V0(f) - Vdet) / s(f)
P_temp_dBm = P_base_dBm - k(f) * (T - Tref)
P_report_dBm = P_temp_dBm + (offset_enabled ? offset_dB : 0)
P_W = 10 ^ ((P_report_dBm - 30) / 10)
```

`V0` is the model voltage at 0 dBm, not the intercept on the power axis. The sign of `k` must match the temperature-regression definition. Do not copy formulas between tables without checking units and signs.

**CAL-02:** a +30 dB offset for an external 30 dB attenuator increases reported power by 30 dB. It does not replace factory coefficients. Determine whether Power Viewer's Level Offset is applied in the application, driver or sensor to avoid double correction.

**CAL-03:** calculate "average power" in the linear domain from power-converted samples, then convert to the selected unit. Averaging dBm/logarithmic voltage is a different operation. Even correct post-detector linear averaging cannot reconstruct lost envelope dynamics or make the AD8317 true-RMS.

**CAL-04:** changes to frequency, offset, averaging or calibration create a new configuration generation. Do not publish results combining samples from before and after a change.

**CAL-05:** interpolate RF characteristics and `k(f)` independently, with explicit boundary handling. The proposed linear interpolation of coefficients against `log10(f)` comes from project analyses and requires intermediate-point validation. No silent extrapolation.

**CAL-06:** do not share indices between the 29-entry RF table and the 19-entry temperature table. Missing `k` data for 1-100 MHz and 6-10 GHz means unqualified compensation in those bands, not automatic reuse of an edge coefficient.

### 5.3. NTC and battery

For the actual NTC divider:

```text
R_NTC = 100000 * V_NTC / (V_analog - V_NTC)
```

**ADC-04:** determine `V_analog` through an appropriate measurement/calibration method; do not assume constant 3.3 V during dropout. Detect open/short circuits, out-of-domain voltages and unsettled readings. Do not replace an invalid NTC reading with 25 degrees C.

**ADC-05:** the battery divider has approximately 50 kohm Thevenin resistance. Sampling time and filtering must account for this impedance and C10. The percentage indication is a voltage-based estimate, not a capacity or remaining-runtime measurement.

**ADC-06:** read CHG and battery voltage separately. Do not equate "CHG inactive" with definite "USB absent" or "100%".

## 6. Calibration and data storage

### 6.1. Permitted use of existing results

- C2 explicitly identifies the generator and NRP-Z21 as **dry-run**. Do not load its coefficients as approved unit-specific calibration.
- C2's header states 100 MHz to 6 GHz, while C4 covers 1 MHz to 10 GHz. Documentation, metadata and actual tables must state the same range.
- C3/C5/C8 lack sufficient setup/provenance metadata to establish calibration of a physical board. Low/high R-squared alone proves neither generator stability nor genuine measurements.
- Scripts can fall back to dry-run when dependencies are unavailable, and DUT voltage can be reconstructed from a power reading. This is not independent raw VDET measurement and creates circular calibration.
- `UNIT`, `READ?` and `INIT:CONT` in an adapter named NRP do not establish legacy NRP-Z21 support.

**CAL-07:** the production procedure shall stop when a device/driver is unavailable. Simulation requires explicit selection, labeling in every output file and exclusion from physical-calibration approval.

**CAL-08:** independent access to raw ADC code and actual VDET voltage is required. The diagnostic extension `SENS:VOLT?` shall report voltage, not voltage reconstructed from dBm.

**CAL-09 - user requirement:** the device stores a characteristic table or polynomial coefficients initially based on the AD8317 datasheet, then on actual unit measurements, including climate-chamber measurements. Typical datasheet characteristics are a starting model, not individual calibration or a PCB accuracy guarantee. Mark their provenance as `DATASHEET_MODEL` and results as uncalibrated until measurements are approved. Retain the datasheet revision, table/figure references and conditions used to derive the model; do not fill missing data by unlabeled extrapolation.

**CAL-10:** acceptable representations are an interpolated table or polynomial, including piecewise polynomials. Choose based on error at independent validation points, numerical stability and resource cost, not coefficient count alone. The model describes `P = F(Vdet, f, T_local)` or an equivalent inverse model with an unambiguous conversion method. For a polynomial, record degree, coefficient order, variables, units, normalization and domain; use the lowest degree meeting the approved error criterion. Do not assume one polynomial covers the entire 1 MHz to 10 GHz band.

**CAL-11:** the compensation input is **local temperature from the sensor next to the AD8317 power detector**: NTC R21 read through PB2 in the current schematic. Do not substitute chamber setpoint, internal MCU temperature or charger NTC temperature. Confirm R21 placement, thermal coupling and characteristics in the assembly. It does not directly measure AD8317 junction temperature; validate thermal gradients and lag, including after wake-up and during charging.

**CAL-12:** during chamber testing, jointly record chamber setpoint and actual temperature, local NTC raw reading and temperature, ADC code/VDET, frequency, reference power at J1, battery/rail voltage, charging state, time and HW/firmware/setup identifiers. Stabilization criteria shall include the local sensor and power result, not just chamber setpoint attainment. Test heating/cooling, repeatability and f/P/T points not used for fitting. The linear `k(f) * (T - Tref)` model in section 5.2 is an initial candidate; if its error is unacceptable, use a validated table or higher-order model without applying the same temperature correction twice.

### 6.2. Format and location

**MEM-01 - user decision:** the primary nonvolatile calibration store is **external I2C EEPROM U7**, not MCU Flash. Read the table/model coefficients at startup/wake-up and use RAM copies during measurement. Sleep does not require rewriting unchanged coefficients. The current M24C02 has 256 B; it cannot simultaneously hold the complete existing 29-anchor RF table, 19-anchor temperature table and metadata. The user accepts fitting a larger EEPROM if the data budget or tests show that the current device is insufficient, including replacement by soldering after assembly. Retain required calibration accuracy, additional information and safe-update records rather than truncating data or automatically moving calibration to Flash. Select and verify the actual replacement part before fitting it; this approval does not establish drop-in compatibility for an unspecified device.

**MEM-02:** calibration metadata includes magic, format version, length, board/unit identifier, HW revision, anchor count/frequencies, units, `Tref`, temperature/power domain, date/setup identifier, real/simulated flag and CRC. Source data and the complete report may remain on the PC, linked by identifier.

**MEM-03:** before activation, check CRC, unit identity, monotonic frequencies, finite numbers, positive `s`, domains and lengths. Corrupt calibration produces explicit `UNCALIBRATED` status, not a silent "factory" result.

**MEM-04:** updates shall be atomic, retaining the previous valid version or using an equivalent recovery protocol. Power loss must not activate half a table. Preserve calibration during normal firmware updates.

**MEM-05:** EEPROM stores calibration and, within the verified capacity budget, additional information: serial number/HW revision, calibration identifier/date, approved user settings and optionally operating/charging counters and the last significant error. Calibration and frequently updated operational data have separate records, versions and CRCs; settings updates must not damage calibration. Continuous logging of every sample in 256 B is not intended. E0/E1/E2 and WC are grounded: expected 7-bit address 0x50; verify page size, write times and limitations against the specific M24C02 datasheet before implementation.

**MEM-06:** save settings after confirmation/inactivity, not on every measurement or key press. Proposal: 2 s deferred write, only when content changes. The EEPROM budget includes version, CRC and recovery.

**MEM-07:** settings reset and `*RST` do not erase calibration. Importing project calibration is a separate service operation; do not accept R&S binary calibration blocks or firmware as data for this board.

**MEM-08:** records identify representation type (table/polynomial), CAL-10 parameters and provenance: datasheet model, actual unit measurements or simulation. Preserve model version and linkage to the chamber-test report. Polynomial validation includes finite coefficients, dimensional consistency and correct behavior over the complete declared domain, not CRC alone. The first implementation need not support both representations simultaneously.

**MEM-09:** high EEPROM write endurance supports updated information but does not imply unlimited cycles. Establish guaranteed endurance for the exact variant and temperature from its datasheet. The wear budget accounts for the most frequently written cell/page, update rate and intended service life. Batch counter updates, write only changed data and rotate records where justified by calculated wear. Handle write-cycle completion/ACK polling and I2C failures; acceptance of a transfer is not proof of durable storage.

**MEM-10:** before approving the format, produce a byte-level EEPROM map covering calibration/coefficients, metadata/CRC, settings, additional information and copies/journal needed for MEM-04. For example, 16 float32 coefficients occupy 64 B, but this does not prove such a model covers the entire frequency/temperature range. Validate accuracy after any quantization/compression; reject out-of-capacity reads/writes with an error.

**MEM-11 - EEPROM upgrade provision:** keep capacity, memory-address width, page size, I2C address/block selection and write-cycle timing in the selected device's board configuration, not scattered M24C02 constants. Start with the actual M24C02 configuration; add another device configuration when a replacement is selected, rather than building an unnecessary generic EEPROM framework. Verify package/footprint, pinout, address/WP wiring, supply range, endurance, retention and standby current against the replacement datasheet. Do not assume that all 24-series EEPROMs use the same transaction format or expose a readable identity/capacity register. Test page crossings, address boundaries and power-loss recovery for the selected geometry. Before replacement, back up valid calibration/settings externally; restore or migrate with format/CRC checks and explicit verification. Do not use destructive capacity probing on calibration data.

### 6.3. Test equipment

Confirmed equipment is the ZNB20 and ZN-Z52 [R6]. The ZN-Z52 provides vector VNA calibration, not an absolute power reference. Ownership/availability of an NRP-Z21, generator or climate chamber has not been confirmed.

The NRP-Z21 covers 10 MHz to 18 GHz, so it cannot cover the project's 1-10 MHz points. That region requires a suitable reference or separate method. A properly configured VNA may serve as the source, but power at the J1 reference plane requires independent verification. Always exclude bias-tee DC and select safe RF levels.

## 7. Standalone operation: OLED and two buttons

### 7.1. Mandatory requirements

- **UI-01:** on battery startup, the meter operates without USB enumeration, a driver, VISA or Power Viewer. Absence of a host does not block measurement.
- **UI-02:** the main screen shows result/unit, frequency setting, calibration/validity, **battery icon and percentage**, separate charging status, offset/relative and LOCAL/REMOTE. Battery and charging indications remain visible during active battery and USB operation. Never present an invalid result without warning.
- **UI-03:** local functions include frequency, dBm/mW/W, averaging, offset and its enable state, reference/relative, HOLD and device/calibration/battery information.
- **UI-04:** frequency shall be editable throughout the target range, not only selectable from calibration anchors. Presets are a convenience, not a restriction.
- **UI-05:** HOLD is available locally: freeze presentation and show result age. During an active NRP-Z emulation session, display HOLD is unavailable and any previous HOLD is released with a visible status change; current power must remain live. Do not silently change remote `INIT:CONT`. Stopping host acquisition is a separate operation.
- **UI-06:** missing/failed OLED hardware must not block USB. Report the fault to the host and record diagnostics. EEPROM failure must not prevent safe startup with explicit default settings.
- **UI-07:** the OLED driver controls address, timeout and orientation. SSD1306 128 x 64 requires a 1024 B framebuffer. Confirm address 0x3C/0x3D and rotation for the actual module/assembly [D6, M1].
- **UI-08:** buttons are debounced and generate events, not blocking waits. Their names follow the front panel, not the old DRD pin assignments.
- **UI-09:** during an actually opened legacy session, show **"NRP-Z EMULATION"**, independently of polling activity. A cable or enumeration alone does not justify an active-emulation indication. The native USBTMC profile has a different, truthful description.
- **UI-10:** separately indicate connection/session, receipt of a measurement/result-read request, measurement execution and result delivery. Identification queries, generic USB traffic or local measurements must not assert "host requesting measurement". Proposal: hold an RX/read marker for 300 ms after the event for visibility; continuous acquisition without further queries shows "MEASURING", not fictitious RX.
- **UI-11:** in an NRP-Z session, update displayed power continuously, including between host queries, while retaining battery icon, percentage and charging indication. Do not replace the whole screen with "USB/REMOTE". Background local preview must not change host triggering, `FETC?` results, completion status or the remote measurement buffer. Share acquisition only if its configuration and timing remain intact; otherwise use separate scheduling. Mark stale data with STALE/age rather than pretending it is fresh.
- **UI-12:** estimate battery percentage using verified cell characteristics, filtering and load/charging conditions; constrain it to 0-100%. Do not use an unverified linear voltage scale. On measurement failure, show an error icon and `--%`, not a fabricated charge state. Inactive CHG alone does not mean 100%; "charging", "full" and "unknown" require distinct conditions.
- **UI-13:** firmware version is visible in a header or fixed field upon entering the menu, without restarting. "Information" shows the full version/build identifier matching ARCH-09. The menu must not permanently hide live power during NRP-Z operation; use a compact result header/status strip.

### 7.2. Upper-power-limit warning

**ALARM-01 - user decision:** the display additionally pulses when input power is **3 dB below the upper limit of the qualified measurement range** for the selected frequency and current conditions. This is not the +12 dBm damage limit or an arbitrary threshold copied from R&S ranges.

Compare J1-referenced power, before external offset and relative presentation, with the corresponding `Pmax(f,T,Vbat)`. Changing units, offset or reference must not toggle the warning without a change of J1 power. Missing qualified Pmax means explicitly unavailable warning capability, not an invented limit.

**ALARM-02:** above the range, retain the warning and show OVER RANGE; do not clear it merely because the numeric result is no longer valid. Indicate missing calibration, ADC faults and stale data separately, without asserting "safe". The warning does not replace input protection and may not detect a fast pulse.

**ALARM-03:** pulsing shall not block acquisition, USB or data updates. Proposal: modulate the complete OLED contrast at 1 Hz without fully blanking it, keeping result, battery icon/percentage and USB status readable. Do not pulse analog or display power. Proposed hysteresis: assert at `P >= Pmax - 3 dB`, clear below `Pmax - 4 dB`; visual parameters and hysteresis require approval during implementation.

### 7.3. Proposed controls for approval during implementation

| Gesture | Main screen | Menu / editing |
|---|---|---|
| Short SW1 / NEXT+ | HOLD / return to LIVE | Next item / increase value |
| Short SW2 / MENU- | Open menu | Enter / confirm; separate "Back" item |
| Long SW1 | Store a reference level if the result is valid | Decrease value / change editing direction with a visible indication |
| Long SW2 | Confirmed entry to logical sleep | Cancel and return |

**Mandatory gesture independent of these proposals:** during battery sleep, MENU / SW2 / PC9 wakes the device. The wake-up press must not also confirm a menu action; require key release after wake-up. SW1 is not a required wake source.

Proposed timings: 30 ms debounce, 800 ms long press, at most 150 ms to visible UI response and 5-10 Hz result refresh. Do not assign the same gesture to both zeroing and power-off. Service calibration/data deletion require separate confirmation; accidental key combinations must not erase calibration.

Proposed first-start defaults without saved configuration: 1 GHz, dBm, offset OFF/0 dB, CW measurement and explicit `UNCALIBRATED` until actual calibration. Standalone startup restores the last approved settings; it is not equivalent to remote `*RST`.

## 8. Power and operating states

```text
BOOT -> SELF_TEST -> WARMUP/SETTLING -> LOCAL_MEASURE
                                  \-> USB_CONNECTED / REMOTE

LOCAL_MEASURE <-> MENU / HOLD
LOCAL_MEASURE -> BATTERY_LOW_POWER -> MENU_WAKE -> SETTLING
REMOTE -> USB_SUSPEND -> RESUME
ANY -> LOW_BATTERY / FAULT
```

- **PWR-01:** before acquisition, ensure valid supplies, reference, ADC calibration and settling. End WARMUP using a validated criterion, not an arbitrary claim of immediate accuracy.
- **PWR-02:** battery operation must include **BATTERY_LOW_POWER**: MCU in an appropriate low-power state, display blanked/display-off, acquisition and unnecessary clocks stopped, and **analog RF power switched off**. The display remains blank until MENU wake-up. This is not merely switching off an LED/backlight: the current module is OLED. Idle thresholds and sleep-entry behavior require approval; active battery measurement still shows power and battery status. The schematic does not show complete disconnection of all loads, so do not promise zero consumption.
- **PWR-03:** mandatory analog shutdown requires closing HW-02. Preserve required VDDA/other MCU domains, isolate the switched detector/reference and prevent backfeeding through ADC/I2C/GPIO. Stop conversions and set safe pin states before switching off. A temporary U4-ON variant does not meet the final low-power requirement; nevertheless, do not switch off the current U4 contrary to D2 restrictions.
- **PWR-04:** mandatory **MENU / SW2 / PC9** wake-up, for example STOP via EXTI9 after verifying MCU configuration; do not assume this pin wakes from every STANDBY configuration. Restore the RF rail, clocks/reference and required settling/ADC calibration before publishing a fresh result. Do not present an old reading as current.
- **PWR-05:** automatic sleep must not interrupt an active host session. USB suspend is a separate state subject to USB consumption, resume and any remote-wake requirements.
- **PWR-06:** cable removal during battery operation does not reset settings or standalone measurement. Cancel incomplete host transactions and explicitly release remote control.
- **PWR-07:** on low voltage, first invalidate the result, then safely restrict operation. Do not start Flash/EEPROM writes without supply margin. Firmware protection does not replace the cell PCM.
- **PWR-08:** do not treat arbitrary 3.0/3.2 V thresholds as approved. Establish `VBAT_MEAS_MIN`, `VBAT_STOP`, hysteresis and filtering times after HW-06 tests; associate them with the HW revision.
- **PWR-09:** measure BATTERY_LOW_POWER consumption for the complete device at the battery, with display/RF rail off; separately check the switched rail voltage and absence of backfeed. Section 8.1 defines the user-adopted starting budget; final qualification conditions require approval after HW corrections. Calling STOP is not proof of low-power operation. During active battery use, also reduce unnecessary clocks, refresh and operations without losing the selected measurement function.
- **PWR-10 - user priority:** minimize total consumption while unused, **even at the cost of slower wake-up**. Do not retain clocks, RF power, screen refresh or periodic acquisition solely to resume quickly. SRAM retention and immediate resume are not required; restart and restoration of settings/calibration from nonvolatile memory are acceptable. Compare actual consumption of available solutions, including LDO/charger quiescent current, dividers and OLED module. Deeper sleep or power disconnection requires working MENU wake hardware; do not assume existing PC9 is a valid STANDBY wake pin or can re-enable disconnected power.
- **PWR-11:** immediate readiness after MENU is not required. Once the display resumes, show "STARTING / SETTLING" until the model is restored, local temperature is valid, the reference/RF chain have settled and a fresh valid measurement is available. Document stability criteria and measured resume time in acceptance; do not shorten it by assuming 25 degrees C or showing an old result. The <=150 ms normal UI response target does not apply to wake-up from BATTERY_LOW_POWER.

**LOCAL/REMOTE sharing:** use one configuration source of truth. During a remote session, local editing of measurement parameters is locked and marked REMOTE; live preview and warnings remain available. HOLD is unavailable during NRP-Z emulation under UI-05. Session detection/release depends on the transport, not VBUS presence alone. Explicit local takeover must interrupt remote acquisition with visible error/status, not silently modify its parameters.

### 8.1. Initial battery, firmware and power-test baseline

User-adopted starting point, 2026-10-24: intended battery **AKYGALP603450, nominal 3.7 V / 1200 mAh**. These are user-supplied model/rating details, not confirmation of purchase or a verified cell specification. Verify the exact battery datasheet, protection, polarity, charge limits and usable capacity before hardware qualification. The initial budget applies to corrected hardware, not the currently unresolved regulator-enable/VDDA circuit.

**PWR-12 - initial engineering priorities:** first eliminate unnecessary milliamp loads: switch off AD8317, properly blank/shut down OLED, stop conversions and unnecessary clocks, and enter a valid MENU-wake state. Optimize normal measurement duty, MCU clocks and display updates without degrading result validity or host operation. Do not add substantial hardware/firmware complexity solely to save individual microamps before measuring the assembled board. This refines the implementation priority under PWR-10; it does not waive RF shutdown, safe supplies or button wake.

| Quantity / state | Initial planning value | Status / limitations |
|---|---|---|
| Normal battery measurement, RF and text OLED active | About 50 mA nominal planning point; 35-70 mA working estimate | Not a measured range, maximum or acceptance limit. Includes assumed MCU activity; actual OLED, SDADC/reference loading and auxiliary currents require measurement. |
| Complete-device unused-state current | Initial target `I_SLEEP_MAX = 150 uA` mean at the battery | User-adopted starting target, not a demonstrated specification. Define voltage, temperature, settling, window, uncertainty and peak criteria before qualification. |
| More aggressive unused-state optimization | Below 50 uA only if measured use case justifies redesign | Not a first-version requirement. AP2112 alone has about 55 uA typical quiescent current; attaining this level requires reevaluating the supply architecture, not only firmware. |
| REF3030 | Initially continuously powered | Simplifies bring-up and battery acquisition. Proposed alternate 0-ohm input-supply selectors may permit later evaluation: populate exactly one, never both. Switching the reference remains subject to VREF constraints, settling and backfeed qualification. |
| Battery divider | Initially retain 100 kohm + 100 kohm unless the measured budget requires switching | About 18.5-21 uA at 3.7-4.2 V; not disconnected by ADC shutdown. A switch is an optional hardware optimization, not an implemented feature. |

For a corrected STOP implementation with RF/OLED off, the known typical-current subtotal is approximately 126-130 uA: MCU allowance 10-12 uA, AP2112 55 uA, REF3030 own current 42 uA and battery divider 18.5-21 uA. This leaves little margin to 150 uA. It excludes unquantified charger/PCM/EEPROM current, U4 shutdown current, reference loading, switch leakage and backfeeding. It therefore does not establish compliance or guarantee that retaining all these parts meets the target. STANDBY can reduce MCU current but requires the approved wake circuit and does not eliminate external loads. Temperature and component limits may increase consumption above typical estimates.

With linear regulators, battery current is approximately the sum of load currents plus regulator/auxiliary currents; do not apply a switching-converter voltage-ratio reduction. Runtime estimates below use `1200 mAh / average battery current` only:

| Battery current | Ideal capacity-only runtime |
|---|---|
| 35-70 mA continuous operation | About 17-34 hours |
| 50 mA continuous operation | About 24 hours |
| 1 mA unused state | About 50 days |
| 150 uA unused state | About 333 days / 11 months |
| 100 uA unused state | About 500 days / 16 months |
| 50 uA unused state | About 1000 days / 2.7 years |

These are not guaranteed runtimes. Include cell self-discharge, aging, temperature, protection current and actual usable capacity before the measurement-validity cutoff. A 3.3 V LDO cannot maintain regulated output throughout the full cell discharge; nominal 1200 mAh cannot be assumed fully available for valid RF measurement.

Continuous 1 uA consumes about 8.76 mAh/year; 10 uA consumes 87.6 mAh/year. Consequently, tens of microamps matter for long storage, while isolated microamp improvements are lower priority for frequent use. For illustration, one hour/day at 50 mA plus 23 hours asleep uses about 53.45 mAh/day at 150 uA sleep versus 51.15 mAh/day at 50 uA sleep: about 4.5% ideal runtime improvement, not a threefold runtime gain. The actual operating/storage duty cycle remains to be established.

**PWR-13 - firmware baseline:** expose identifiable active, settling and low-power states to the test runner through the approved diagnostic path without retaining that path during the sleep-current window. Use one coherent shutdown/wake sequence, release I2C rather than holding it LOW, and avoid needless periodic wake-ups or EEPROM writes. Start with REF3030 always powered and I2C2 at 100 kHz with existing 10 kohm pull-ups. Do not sacrifice reference validity, local temperature compensation, alarms or active host measurements for a lower current number.

**PWR-14 - power-test baseline:** use STLINK-V3PWR with a defined complete-device battery-input measurement plane, USB absent and no parallel supply/debug backfeeding. Record actual battery voltage and temperature, firmware/build and hardware revision, OLED pattern/contrast/off method, reference-supply selection, divider configuration and wake mechanism. Characterize normal text, full OLED illumination, OLED-off with RF active, RF-off, final sleep and MENU wake-to-first-valid-result. Record average/peak current, energy, acquisition continuity and state durations; characterize OLED separately only with an appropriate module measurement plane. Do not label the whole-board result as OLED-only consumption.

The initial 150 uA target is not yet a production pass/fail threshold over all temperatures/voltages. Until a versioned test profile defines settling, measurement windows, instrument uncertainty, peaks, wake criteria and repeats, report characterization and comparison to the target without claiming final acceptance. After profile approval, missing data, instrument saturation or failed wake are failures rather than zero-current/pass results. If the complete board misses the target, report the measured contributors and prioritize OLED off-state, regulator/charger current, reference and divider changes before chasing individual microamps. Host-only/mocked tests cannot qualify current or runtime.

## 9. USB-C and R&S compatibility: three separate layers

### 9.1. Native profile: USBTMC/SCPI

**USB-01:** the native service/measurement profile shall use authorized VID/PID values, a truthful AD8317 description and a unique, stable serial number. Do not present the device as manufactured/calibrated by R&S.

**USB-02:** implement actual USBTMC: interface class 0xFE, subclass 0x03, and protocol matching the implemented USBTMC/USB488 capabilities. Provide correct bulk IN/OUT endpoints, EP0, descriptors, language/string descriptor 0, lengths and FS limits. Advertise only implemented capabilities/SRQ.

**USB-03:** the USBTMC layer handles framing, tags, EOM, transfer fragmentation/combination, lengths/padding, abort/clear and timeout recovery. A received USB packet is not necessarily a complete SCPI command. Distinguish DEVICE_CLEAR from `*CLS` and `*RST` [R4].

**USB-04:** power source and consumption descriptors shall match actual hardware, including battery charging. Suspend and absent VBUS must not cause noncompliant consumption or line powering.

**USB-05:** change profiles through controlled disconnection/re-enumeration, not merely by changing descriptor variables during an open session.

Native USBTMC is a development tool and a useful measurement interface. **It does not prove achievement of the main goal: Power Viewer interoperability.**

### 9.2. Target legacy NRP compatibility profile

**R&S-01:** NRP-Z21 uses the older NRP/driver path. The three manuals do not specify complete descriptors or the binary USB protocol. Do not assume "ASCII SCPI over USBTMC endpoints" [R3, R4].

**R&S-02:** NRP-Z21 identification as `VID 0x0AAD / PID 0x0003` is supported by external sources collected in R4. This does not establish endpoints, classes, initialization sequences or the actual VISA resource in a given installation.

Example:

```text
USB0::0x0AAD::0x0003::<SERIAL_NUMBER>::INSTR
```

This is an example address from the discussion, not a descriptor capture of an owned unit or evidence of NRP-Z21 ownership.

**R&S-03:** before implementing a compatible backend, obtain:

1. Installed NRP Toolkit/VXI PnP versions/documentation, SDK examples and INF files.
2. Complete reference-device descriptors: device/configuration/interface/endpoint/string, alternate settings, lengths and query ordering.
3. Lawfully obtained protocol documentation or local USB/driver-call traces covering discovery, open, initialization, configuration, start, read, stop, errors, close and reconnect.
4. Discovery parameters/metadata required by Power Viewer, not just `*IDN?`.
5. Evidence of which operations are performed by the host/driver: units, offset, statistics, relative, zeroing, result format and status.

Availability of a physical reference sensor is not currently confirmed. Without this information, legacy compatibility remains an **open research blocker**. Do not invent endpoints, binary frames or XML to make the application appear satisfied.

**R&S-04:** another manufacturer's VID/PID is not a distribution solution. Any controlled identity tests require authorization for that use; prefer a native identity and host-supported integration. Host restrictions to original sensors are a project risk, not grounds for claiming nonexistent compatibility.

### 9.3. Power Viewer and ZNB20 as independent tests

The screenshot shows Power Viewer V13.25, NrpControl2.dll V4.29, VXI PnP 3.7.2.2 and **SIMULATION / NRP-Z00 / 000000**. The log reported no sensors, an R&S VISA >=7.2 requirement and a string-descriptor-0 error. The separately displayed VISA 8.0.7331.0 does not unambiguously identify the R&S VISA version. The source device causing the descriptor error is unknown [R6].

**HOST-01:** first establish correct VISA/NRP installation using a reference device or official example. Do not count the current internal simulation as emulator success.

**HOST-02:** minimum Power Viewer acceptance: an external sensor is discovered, selected and opened; no SIMULATION; start/stop works and readings respond to actual power changes at J1. Then test frequency, units, Level Offset, relative, analog/statistics and Message Log using options actually present. Do not assume export, trace/burst or other unseen features.

**HOST-03:** test ZNB20 separately. The official manual describes external power meters under System -> Setup -> External Devices -> Power Meters, scanning/configuration, and "Other" with `*.pwm` drivers for older NRP-Zxx devices. VISA/Power Viewer discovery does not establish VNA support.

External source: [ZNB manual rev. 74](https://scdn.rohde-schwarz.com/ur/pws/dl_downloads/pdm/cl_manuals/user_manual/1173_9163_01/ZNB_UserManual_en_74.pdf), sections 4.5.6, 4.7.28 and 5.17.4. S11 measurement using ZNB/ZN-Z52 and using the emulator for power calibration are separate tasks.

## 10. Command model and interactions

### 10.1. Implementation scope

R4/R5 remain the complete parameter/manual-page reference. The table below defines project scope; it does not assert that every command exists in every R&S family.

| Function / commands | Native USBTMC profile | Legacy R&S |
|---|---|---|
| `*IDN?`, `*RST`, `*TRG`, `*TST?` | Foundation; truthful identity/status | Documented common commands; transport encoding remains to be established |
| `*CLS`, `*OPC[?]`, `*WAI`, `*ESR?`, `*ESE[?]`, `*STB?`, `*SRE[?]` | Required according to the selected status model; SRQ only if implemented | Do not assume all are available from the modern command list |
| `SENS:FREQ[?]`, `SENS:FUNC[?]` | AD8317 range; only supported CW/`POW:AVG` function | Map documented settings to the same measurement engine |
| `INIT[:IMM]`, `INIT:CONT[?]`, `ABOR` | Actual acquisition state machine | Map legacy semantics, not spelling alone |
| `TRIG:SOUR[?]`, `*TRG`, `TRIG:IMM` | Initially IMM/BUS; no hardware EXT in the schematic | Only confirmed host requests; explicit restrictions |
| `SENS:AVER:STAT`, `SENS:AVER:COUN`, `SENS:AVER:COUN:AUTO`, `SENS:AVER:TCON`, `SENS:AVER:RES` | Count/mode match the actual filter; AUTO needs a real algorithm, not an empty acknowledgment | Verify the available subset and parameter differences |
| `SENS:CORR:OFFS[?]`, `...:STAT[?]` | Offset separate from calibration | Establish the implementation layer; do not duplicate host correction |
| `FETC?` | Last complete result from initiated acquisition | The legacy manual does not expose the same modern fetch interface; establish driver read/callback behavior |
| `UNIT:POW[?]`, `FORM:DATA[?]`, `FORM:BORD[?]` | W/dBm and actually implemented ASCII/REAL formats; no unsupported format claims | Do not invent commands absent from the legacy catalog; some conversion may be host-side |
| `CAL1:ZERO:AUTO ONCE`, query | Only after validating AD8317 zeroing | Legacy `CAL:ZERO:AUTO ON/ONCE` zeroes; OFF is ignored and unusual query encoding requires verification |
| `SYST:ERR?`, measurement status, metadata | Actual error FIFO and consistent capability model | Exact schema/serialization depend on R&S-03 evidence |
| `SYST:HELP:*`, `SYST:PAR?`, `SYST:INFO?` | If implemented, report only actual supported features | Prioritize actual Power Viewer queries; do not invent NRP capabilities |
| `READ?`, `MEAS:POW:RF?`, `SENS:VOLT?`, `SENS:TEMP?`, `SYST:RANGE?`, `CAL:DATE?` | **Project extensions**, documented separately; `READ?` means controlled single initiation and retrieval | Not a collectively verified legacy NRP-Z21 command set |
| `CAL:FREQ`, `CAL:SAVE`, table writes | Separate service mode with project format and accidental-write protection | Do not map to an unknown R&S factory-calibration format |

**SCPI-01:** the parser supports short/long forms, case handling, queries, units, quoted strings, numbers and required separators. Test command lists and fragmentation separately from transport.

**SCPI-02:** ordinary setters/events do not return `OK`. Queries and expressly documented exceptions generate replies. Do not send logs, prompts or UI messages into the response stream.

**SCPI-03:** do not accept an unknown command merely because its prefix matches. Unsupported functions/parameters produce error-queue entries, not fabricated success.

### 10.2. Measurement state machine

```text
IDLE -- INIT --> WAIT_TRIGGER -- accepted trigger --> ACQUIRE
                                                   |
                                                   v
                                               AVERAGE
                                                   |
                                                   v
                                             RESULT_READY
                                                   |
                             continuous/count? ----+---- single done -> IDLE
                                      |
                                      +-> WAIT_TRIGGER
```

- `SENS:FUNC "POW:AVG"` selects a function; it does not start endless acquisition.
- `INIT` arms according to trigger configuration. BUS waits for `*TRG`; IMM does not.
- `FETC?` does not take a new ADC reading. An unavailable result requires defined waiting/error behavior, not zero or an unmarked old sample.
- `INIT:CONT OFF` provides a definite stop to continuous initiation.
- In continuous mode, `ABOR` may re-arm acquisition; do not use it as permanent STOP.
- `TRIG:IMM` and `*TRG` differ as described in R4.
- `*OPC?` means completion of the relevant operation, not mere command reception.

Example for the native modern-style profile, not a raw legacy USB packet:

```text
*RST
UNIT:POW DBM
SENS:FREQ 1e9
SENS:FUNC "POW:AVG"
SENS:AVER:COUN:AUTO OFF
SENS:AVER:COUN 4
TRIG:SOUR IMM
INIT:CONT OFF
INIT:IMM
*OPC?
FETC?
SYST:ERR?
```

The BUS variant requires `TRIG:SOUR BUS`, then `INIT:IMM`, `*TRG`, and only then completion waiting/retrieval. Do not wait for completion before sending the required trigger.

**SCPI-04:** selected modern-profile reset: W units, ASCII, 50 MHz frequency, offset 0 dB/OFF, average count 4/AUTO ON, continuous OFF and IMM trigger [R4]. As 50 MHz lies outside the initially qualified band, disclose this in result validity rather than silently changing the setting to 100 MHz. If AUTO averaging is not implemented, explicitly document that incompatibility; do not claim fully compatible reset behavior.

### 10.3. Errors, formatting and limitations

**SCPI-05:** distinguish current conditions from read-to-clear events. Reading an event does not clear its condition. For modern `STAT:OPER:MEAS`, the measurement flag is bit 1, mask 2, not mask 1 [R4].

**SCPI-06:** provide explicit reporting paths for syntax errors, unknown headers, out-of-range parameters, setting conflicts, unavailable results, NTC/ADC faults and missing calibration. Proposed bounded error queue: 16 entries with defined overflow behavior. Select codes from the standard/selected profile, not arbitrary replies impersonating R&S.

**SCPI-07:** ASCII uses a decimal point without locale formatting or units appended outside the agreed format. The display unit must not implicitly change host-response formatting.

**SCPI-08:** binary arrays use correct `#<digit-count><byte-count><payload>` blocks and endianness. Byte count excludes the header. Do not stop reading binary data at LF; payload may contain LF and NUL. R&S structured trace format is not a plain REAL,32 array [R4].

**SCPI-09:** do not advertise EXT trigger, peak, burst, timeslot, commercial-sensor trace bandwidth, physical-path autoranging or S-parameter correction without real implementation/data. The schematic has neither three switched measurement paths nor an exposed external trigger.

**SCPI-10:** zeroing is not "set the current signal to 0 dBm". With RF removed, establish whether the log detector permits useful low-range correction. Until validated, reject the operation as unsupported rather than returning success. `*TST?` must not report success when a signal-chain fault is detected.

## 11. Architecture and resources

Proposed structure: HAL/peripherals -> acquisition -> calibration -> result object, with measurement scheduler, configuration, UI, storage and independent USBTMC/legacy backends. The transport backend must not calculate power differently from the OLED path.

- **ARCH-01:** one conversion path and one consistent result snapshot for host and UI.
- **ARCH-02:** nonblocking operation, DMA/static buffers and short ISRs; parser, display, EEPROM and long operations outside ISRs. No `HAL_Delay` in the main service loop or `malloc/free`.
- **ARCH-03:** USB, OLED and acquisition must not block each other indefinitely. I2C includes timeout/recovery; failures are visible, not suppressed.
- **ARCH-04:** RF buffers, command/response lengths and queues are bounded. Do not allocate arrays sized for commercial NRP limits that the STM32 cannot hold.
- **ARCH-05:** after selecting buffers, provide a linker map, stack watermark and peak SRAM measurements. Proposed headroom: >=20% Flash and SRAM under the agreed worst-case load; the actual budget includes stack and formatting libraries.
- **ARCH-06:** refresh the watchdog only after subsystem liveness checks. Report reset cause and never treat an old buffer as fresh measurement data.
- **ARCH-07:** version the STM32CubeMX/HAL project and `arm-none-eabi` toolchain with a reproducible build. Clocks/pins derive from H3/D2 after hardware corrections, not example DRD code. Preserve SWD recovery.
- **ARCH-08:** firmware updates do not accept R&S images or overwrite calibration/serial identity. USB DFU does not automatically solve missing HSE or incorrect power startup.
- **ARCH-09:** version firmware in Git. Each build has a single source for `MAJOR.MINOR.PATCH`, commit identifier and dirty-tree indication for development builds. Releases have tags and associated binary artifacts. Embed version/identifier in the image and display them in Menu/Information; expose the same values through native diagnostics. Firmware version is distinct from HW revision, calibration-format version and the SCPI language version returned by `SYST:VERS?`; do not impersonate an original R&S firmware version.

Initial proposals for verification: 10 Hz CW result publication, <=150 ms UI service response and <=100 ms response to a simple configuration query when no long operation is running. Result latency depends on sampling, settling and averaging; do not copy NRP maximum rates into this specification. Separately measure operation under USB traffic and OLED refresh load.

### 11.1. Development environment: locally verified inventory

Inspection date: 2026-10-24. This is an inventory of inspected paths and executable responses, not proof of a complete firmware build or a working target connection. The user confirms owning STLINK-V3PWR, a wireless-ESP probe and a J-Link. In a subsequent user decision, **STLINK-V3PWR is designated as the primary project development and test tool**, including current-consumption measurements; this supersedes the initial J-Link-first recommendation.

| Item | Local evidence | Project implication |
|---|---|---|
| STLINK-V3PWR | Ownership and intended programming/current-measurement use confirmed by the user; no live connection or software validation performed | Primary development/debug/programming and power-test tool; verify its drivers, firmware, debug-server support and STM32CubeMonitor-Power setup |
| VS Code C/C++ and CMake | C/C++ 1.34.4, CMake Tools 1.24.42; Makefile Tools also installed | Existing editor supports a native CMake workflow without adding another IDE |
| Cortex-Debug | `marus25.cortex-debug` 1.12.1; Memory View and Peripheral Viewer installed | Recommended debug UI for both J-Link and OpenOCD; an appropriate STM32F373 SVD is still required for register views |
| GNU Arm compiler | `C:\MaximSDK\Tools\GNUTools\10.3\bin\arm-none-eabi-gcc.exe`: 10.3.1, GNU Arm Embedded 10.3-2021.10 | Usable initial standalone Arm toolchain; do not import MAX32672 startup, linker scripts or SDK libraries |
| GNU Arm GDB | Same directory, `arm-none-eabi-gdb.exe`: 10.2.90.20210621-git | Available for Cortex-Debug; version check ran, with an index-cache-path warning to resolve in local debugger configuration |
| CMake / Ninja | `C:\msys64\ucrt64\bin\cmake.exe` 3.31.5; `ninja.exe` 1.12.1 | Both executables run; configure absolute paths because they were not found on the current PATH |
| SEGGER J-Link | `C:\Program Files\SEGGER\JLink`: Commander/DLL V9.60; `JLink_V950`: V9.50. GDB Server CL and RTT tools present | Prefer explicit V9.60 paths and record the chosen version; do not mix installations |
| PATH collision | Bare `jlink.exe` resolves to Microsoft JDK 21's Java linker, not SEGGER | Never invoke bare `jlink`; explicitly locate the SEGGER executable |
| Wireless OpenOCD | `C:\openocd\elaphurelink\bin\openocd.exe`: 0.12.0+dev-01812-gcd9e64a25-dirty | Binary runs and accepts `cmsis-dap backend elaphurelink` without initiating a target connection |
| Other OpenOCD | `C:\openocd\bin\openocd.exe`: xPack 0.12.0+dev-02228-ge5888bda3-dirty | Separate build; do not assume it supports the same backend/configuration |
| STM32 target script | `C:\openocd\elaphurelink\share\openocd\scripts\target\stm32f3x.cfg` exists and was inspected | Use the F3-family script as the starting point, with board-specific overrides described below |
| STM32CubeMX | Installation confirmed by the user on 2026-10-24, after the initial local inventory | Installation step complete by user confirmation; verify version/path and STM32CubeF3 package availability before generation |
| Other STM32Cube tools/packages | CubeIDE, CubeProgrammer and STM32CubeF3 were not detected in the inspected standard paths or uninstall entries; no ST-specific VS Code extension was listed | Availability remains unconfirmed; obtain/locate a pinned STM32CubeF3 package before HAL project generation. CubeIDE remains optional |

Subsequent inventory corrections: **STM32CubeMX installation is user-confirmed**, and **STM32CubeMonitor-Power is installed** at `C:\Program Files (x86)\STMicroelectronics\STM32CubeMonitor-Power`; its bundled `documentation\UM2202.pdf` was inspected and describes Virtual COM control of the instrument. These confirmations do not establish installation of CubeProgrammer or CubeF3, nor a verified Python API for the GUI. For automated measurements, validate direct STLINK-V3PWR serial communication against the official UM3291 firmware protocol and the actual probe firmware. Do not require GUI clicking as the primary automation mechanism.

Additional host-test tools verified locally: native GCC/gcov 14.2.0 and CTest 3.31.5 in `C:\msys64\ucrt64\bin`. Python 3.12 and 3.13 are installed. The inspected Python 3.12 environment contains pytest 9.1.1, pyserial 3.5 and NumPy 2.2.6; PyVISA and pytest-timeout were not found there. No dedicated project virtual environment was found during that check. Global packages are inventory evidence, not a reproducible project dependency specification.

The SEGGER Commander was started only to identify the installation and then exited; it reported no connected probe. No target reset, halt, programming or option-byte change was performed. Wireless repository documentation describes earlier successful transport tests, but no live wireless connection or STM32F373 programming was tested during this review. Default hostnames/IP addresses are examples, not a newly discovered probe address.

### 11.2. Recommended build and programming workflow

**DEV-01:** use **VS Code + CMake/Ninja + GNU Arm Embedded + STM32CubeF3 HAL/CMSIS**, with a bare-metal, event-driven application. Keep CubeMX for pin/clock/peripheral generation and retain its `.ioc` source. CubeIDE is optional, not a prerequisite for programming through either existing probe. Do not add an RTOS or another framework solely to enable debugging.

**DEV-02:** initially use the compiler/GDB verified above to minimize unnecessary installation changes. Pin their versions and test the selected HAL/middleware with that compiler; a later compiler upgrade is a deliberate, validated change. Install/restore missing STM32 generation dependencies only when preparing the implementation. Generate a CMake project if the selected CubeMX supports that output; otherwise supply a maintained CMake wrapper around the generated sources.

**DEV-03:** the toolchain must target Cortex-M4/STM32F373RC, with mutually consistent FPU/float ABI, startup file, device defines and linker layout for 256 KiB Flash and 32 KiB SRAM. Produce ELF with debug symbols, HEX, BIN and a linker map. Use the same source/version/calibration format for both probe workflows; the probe does not determine firmware behavior.

**DEV-04:** provide reproducible configure/build commands and VS Code tasks, with Debug (`-Og`, debug symbols) and Release configurations. Use CMake presets and local tool-path settings rather than embedding this user's OneDrive directory in portable build logic. Quote Windows paths. Prefer a short build directory outside OneDrive to avoid synchronization/locking; create a source junction only if a concrete generator/tool cannot handle the source path. CMake/Ninja is preferred over inheriting the older Make/MSYS workflow and its path assumptions.

**DEV-05 - user decision:** **STLINK-V3PWR over SWD is the primary development, programming, debugging and test path**, including current-consumption measurements. Verify compatible probe firmware/drivers and STM32F373 support in the selected programming/debug server before use. Retain VS Code/CMake as the build environment; configure Cortex-Debug with a validated ST-LINK-capable server. STM32CubeProgrammer and STM32CubeMonitor-Power are intended programming/power-analysis tools, respectively; their installation and operation are not yet confirmed. J-Link remains an alternative bring-up/recovery path: use SEGGER Commander for program/verify/reset and SEGGER GDB Server CL with Cortex-Debug. Select the supported STM32F373RC device name from the relevant tool's device database and verify silicon/Flash size before programming; do not blindly reuse a KiCad part-name suffix.

**DEV-06:** **wireless-ESP over direct elaphureLink OpenOCD is the secondary program/debug profile**, useful for remote bench/chamber setups when the probe itself stays within its environmental ratings. Use the installed patched binary and its matching scripts, the G2 interface configuration and `target\stm32f3x.cfg`. Select SWD explicitly. Start at 1000 kHz, reduce to 100-400 kHz for unreliable wiring, and raise speed only after verification. Wi-Fi latency makes this less suitable than J-Link for initial fault diagnosis and timing-sensitive interactive work.

The wireless path is:

```text
VS Code / Cortex-Debug / Arm GDB
  -> local OpenOCD GDB server (normally localhost:3333)
  -> patched CMSIS-DAP elaphureLink backend
  -> actual probe address, TCP 3240
  -> probe SWDIO / SWCLK / NRST / GND / voltage reference
  -> STM32F373RC
```

The probe address must be configurable; `dap.local` and `192.168.137.123` in G1/G2 are defaults, not guaranteed assignments. Keep debugger servers bound to the local host and use the probe on a trusted laboratory network. A wireless debugger does not make the target electrically isolated: SWD still requires physical wiring and a shared reference.

**DEV-07:** prefer direct OpenOCD-elaphureLink over installing USBIP drivers, adding the experimental CMSIS-DAP TCP bridge or making a custom pyOCD plugin the mandatory toolchain. G1 describes those alternatives, but they add unneeded layers for the available setup. Do not copy MAX32672 flashing commands, Flash addresses, target configs or SRAM-entry procedures into this project.

**DEV-08:** program through SWD independently of the instrument USB-C interface. The target USB port remains available for Power Viewer/VISA tests. Standard application Flash starts at `0x08000000` unless an approved bootloader changes the layout; prefer ELF/HEX with embedded addresses. Always verify programming and preserve EEPROM calibration/identity. Mass erase, protection changes and option-byte writes are separate, explicitly approved recovery actions.

### 11.3. Debug-header wiring and electrical precautions

**DEV-09:** validate the actual J5 header against H3 before connecting either probe. It is a **custom 2 x 5, 1.27 mm header, not a safe drop-in standard Cortex debug cable**:

| J5 pin | Current schematic connection | Use / restriction |
|---|---|---|
| 1 | Digital 3.3 V, VTref | Sense the target voltage; not an instruction to power the target |
| 2 | PA13, SWDIO | Connect probe SWDIO |
| 3 | GND | Common reference |
| 4 | PA14, SWCLK | Connect probe SWCLK |
| 5 | PC5, labeled UART_TX | D2 identifies PC5 as USART1_RX; not the GND expected at pin 5 of a conventional Cortex header |
| 6 | PA3, labeled SWO/TDO | Does not reach the MCU's actual JTDO/TRACESWO pin; do not enable SWO on this connection |
| 7 | PC4, labeled UART_RX | D2 identifies PC4 as USART1_TX; not an unused/key position for this custom wiring |
| 8 | PA15, TDI | Unneeded for SWD |
| 9 | JP1 toward digital 3.3 V, labeled VTarget | Potential supply path, not ordinary GNDDetect; check jumper state and leave disconnected unless the power scheme is approved |
| 10 | MCU NRST, pin 7 | Connect probe hardware reset for recovery |

The fresh netlist and KiCad ERC confirm a duplicate J5 pin 7: VCOM_RX and the hidden KEY pin are assigned to different nets. Correct the symbol and resolve symbol/footprint/PCB consistency before using that position (MCU-HW-04). Prefer a verified custom SWD harness using pins 1, 2, 3, 4 and 10, with all other pins isolated.

**DEV-10:** the actual STM32F373 JTDO/TRACESWO signal is **PB3**, not PA3 [D2]. Use SWD without SWO for the present wiring. Full JTAG/SWO requires a hardware correction and physical verification; a probe advertising SWO does not repair this routing.

**DEV-11:** default to an independently powered target with probe target-power output disconnected. Confirm ground, actual logic voltage and valid VDDA/VDD before SWD connection. Do not feed raw USB 5 V or the Li-ion cell voltage into 3.3 V MCU/debug pins. G3's controllable VTarget is variant/hardware-dependent and its documented range extends beyond safe MCU voltage; never enable or change it automatically. Probe power can hide HW-01/HW-02 defects and back-power the meter.

**DEV-12:** identify the actual wireless probe variant and use its corresponding pinout. ESP8266, ESP32-C3 XIAO and ESP32-S3 XIAO do not share SWD/UART/power-control pins. For an optional UART log, cross directions according to the MCU datasheet, not the current header's reversed TX/RX labels: MCU PC4/USART1_TX to probe RX, probe TX to MCU PC5/USART1_RX. Verify the bridge is enabled before relying on it.

### 11.4. Debugging without invalidating USB or low-power behavior

**DEV-13:** provide separate Cortex-Debug configurations for primary STLINK-V3PWR, alternative J-Link and wireless OpenOCD, with explicit server/compiler paths, probe selection/address, ELF path and hardware-reset recovery. Start slowly and confirm VTref, core identity and device/Flash size before the first program/verify test. Only one debug server/client may own a probe/target at a time; do not connect multiple probes' debug interfaces or competing power outputs simultaneously.

**DEV-14:** create a board-specific OpenOCD configuration rather than accepting all family-script defaults. The installed `stm32f3x.cfg`:

- enables `DBG_SLEEP`, `DBG_STOP` and `DBG_STANDBY` during examination, increasing low-power consumption;
- freezes watchdog counters while halted;
- changes the PLL to HSI-derived 64 MHz and raises adapter speed to 8 MHz in its reset-init handler.

Override these hooks as appropriate: keep SWD speed conservative, let application firmware establish its verified HSE/USB clock plan, and do not run USB acceptance with an accidental debugger-injected HSI clock configuration. Debug-friendly watchdog/low-power settings belong only to the Debug workflow, not a claim of production behavior.

**DEV-15:** perform final **battery-current, sleep and MENU-wake acceptance without an active debugger**, with SWD/reset and other potentially backfeeding debug signals disconnected, and debug-in-sleep/stop/standby settings cleared. The **STLINK-V3PWR power-measurement path remains connected as required for measurement**; distinguish it from its debug interface. Use a normal power cycle and the actual Release image. Record minimum current and wake time for the complete device. A retained SWD session or debug-friendly low-power mode is not a valid minimum-consumption measurement.

**DEV-16:** breakpoints halt MCU execution and can cause USB timeouts, missed acquisition and watchdog differences. For Power Viewer and timing validation, use nonblocking, bounded diagnostics rather than stopping the core. Prefer optional J-Link RTT for development, or the verified UART bridge; neither belongs in the SCPI response stream. RTT is not SWO and can operate through SWD without the incorrectly routed pin 6. Disable semihosting/blocking debug output in standalone/Release operation.

**DEV-17:** deliver and validate these implementation assets when firmware is created: `.ioc`, pinned HAL/CMSIS sources or dependency manifest, CMake toolchain/presets, Debug/Release build tasks, three launch profiles (STLINK-V3PWR, J-Link and wireless OpenOCD), safe program/verify tasks, a J5 harness map and low-power test instructions using STLINK-V3PWR without an active debug connection. This documentation review does not create untested launch files or flash any connected hardware.

**DEV-18:** use **STLINK-V3PWR as the designated current-consumption test instrument** for active battery measurement, OLED activity, analog-rail shutdown, unused/sleep state, MENU wake-up, stabilization and USB-connected operation. Before connecting, validate its supported measurement/power configuration against the manufacturer's documentation and actual board power paths. Measure the complete device at a documented input reference plane, preferably the battery input for battery-mode characterization, rather than only the MCU rail. Record supply voltage, average/peak current, energy over a defined interval, capture duration, sampling configuration and firmware/HW versions. Distinguish measurements powered by the instrument from actual battery operation. USB and charger inputs can bypass the measured path: document and measure those paths separately where necessary; never describe a battery-branch reading as total consumption while an unmeasured USB source also supplies the board. Do not parallel its power output with the battery, another probe supply or USB-derived rail without an approved circuit configuration.

## 12. Implementation sequence and acceptance

### 12.1. Updated execution plan: installation, project, tests and hardware

Plan baseline: 2026-10-24. The PCB has not been ordered. This is the planned work sequence, not a claim that installation, scaffolding or tests have already been completed. No installation is performed merely by updating this document.

#### Phase P0 - Prepare and verify the development environment

1. Reuse the verified GNU Arm GCC/GDB, native GCC/gcov, CMake/Ninja/CTest, VS Code and Cortex-Debug installations. Configure explicit paths and resolve the GDB cache warning; avoid accidental use of the JDK `jlink.exe`.
2. **STM32CubeMX installation: complete by user confirmation on 2026-10-24.** Next verify its version/path, locate or download a pinned **STM32CubeF3** package, and obtain the relevant STM32F373 reference manual/errata. Record versions and applicable licenses. CubeIDE is optional, not a required additional IDE.
3. Locate or install **STM32CubeProgrammer** and required ST-LINK drivers. With user-controlled probe connection, inventory STLINK-V3PWR firmware and interfaces before any firmware update or output-power operation.
4. Select and validate a **ST-LINK-capable GDB server** for Cortex-Debug. Check actual STLINK-V3PWR support in that server/version; do not assume that an installed generic OpenOCD binary supports every probe variant. Keep J-Link and direct elaphureLink as alternative profiles.
5. Reuse the installed **STM32CubeMonitor-Power** for manual inspection. Obtain UM3291 and establish the supported acquisition/control protocol for Python automation. Distinguish the power-control COM interface from the target UART bridge.
6. Select **Python 3.12** for the project test runner, create a project virtual environment and add a pinned dependency manifest before installing into it. Initial dependencies: pytest, pyserial, NumPy, PyVISA and pytest-timeout. Add other packages only when a concrete test/reporting requirement needs them.
7. Add a pinned **Unity** dependency for C unit tests, following its license. Use CTest to run the native C executables; start with manually written fakes instead of adding a separate mock generator/toolchain unless needed.

**Exit criteria:** recorded tool/package versions; Arm and host compilers, CMake/Ninja/CTest and Python test runner execute successfully; the project environment imports its declared packages; a small native C test and a cross-compilation smoke check pass. Without a PCB, no target-programming claim is required. Install missing components only; do not replace working tools or change global PATH unnecessarily.

#### Phase P1 - Establish the firmware and test project skeleton

Prerequisite: P0.

- Create the STM32F373RC CubeMX `.ioc`, startup/linker configuration and HAL/CMSIS integration. Encode corrected hardware decisions explicitly; unresolved clock/supply/wake decisions remain blockers for hardware use, not invented working configurations.
- Create separate CMake configurations/build directories for **Arm Debug**, **Arm Release** and **native host tests**. Do not link STM32 register-access code into host executables.
- Separate portable logic from board access: calibration/math, SCPI parsing, measurement-state logic, settings/EEPROM serialization and UI state machines consume explicit interfaces for time, ADC, I2C, power and transport.
- Add a single firmware-version source, warnings, linker-map output and versioned ELF/HEX/BIN artifacts. Provide configure/build/test tasks and documented Windows commands.
- Establish deterministic instrument/HAL fakes with explicit simulated provenance. Do not label mocks as actual measurements or make absent hardware silently select a mock.

**Exit criteria:** repeatable Arm Debug/Release builds and a native test target; version metadata present; no fabricated board validation; basic tests run without USB instruments, network devices or a PCB.

#### Phase P2 - Implement portable functionality with unit and regression tests

Prerequisite: P1. Develop tests with each function, rather than postponing all testing until firmware is complete.

| Area | Initial cases |
|---|---|
| Calibration and temperature | Datasheet-model labeling, table/polynomial evaluation, independent RF/T grids, domain boundaries, invalid coefficients, local NTC conversion, unit/offset signs and no double correction |
| Frequency and numeric limits | 1 MHz through 10 GHz without overflow; malformed/nonfinite numeric input and interpolation boundaries |
| SCPI and acquisition | Short/long forms, fragmented input, no setter `OK`, IMM/BUS sequencing, fetch versus initiation, stop/abort, completion flags and errors |
| EEPROM | Byte map within 256 B, serialization/CRC, interrupted writes, record recovery, endurance policy and preservation of calibration during settings updates |
| UI and power policy | Debounce/long press, MENU wake-event handling, live remote preview, battery/error presentation, alarm thresholds/hysteresis and sleep-state transitions |

Use Unity/CTest for production C code and pytest for Python orchestration/adapters. Measure C coverage with native gcov; Python coverage tooling is separate and optional. Preserve every approved bug reproducer as a regression case. Use deterministic clocks/seeds and fixed reference datasets with documented provenance.

**Exit criteria:** all implemented portable requirements have identified positive, boundary and failure tests; no failing regression cases; coverage report reviewed for untested critical paths. Approve numerical error tolerances and any coverage threshold before using them as release gates, rather than inventing a passing percentage.

#### Phase P3 - Build automated integration and power-test infrastructure

Prerequisite: P1; proceed alongside P2.

- Implement the pytest runner with explicit `unit`, `regression`, `hil`, `performance` and `power` selections, device selection, exclusive instrument ownership and bounded operation timeouts.
- Create adapters for native USBTMC/VISA, the eventual legacy NRP path and STLINK-V3PWR acquisition. Validate actual protocol details before implementing real-device commands; mocks/recorded fixtures test parsing and error handling only.
- Provide safe lifecycle handling: explicit output-voltage/current-limit setup, acquisition start/stop, verification and cleanup on timeout/failure. Do not turn on instrument power merely by importing a module or collecting tests.
- Define machine-readable results and reports: firmware commit/version, tool/probe versions, HW revision, test configuration, timestamps, raw captures, validity and skip reasons. Use pytest JUnit XML plus simple CSV/JSON measurements initially.
- Design an independently controlled **MENU contact actuator**, such as a suitable relay or validated transistor interface. Validate isolation/leakage and avoid backfeeding through it. Identify the controller/interface before claiming fully automatic wake tests; none is currently confirmed as available.
- Prepare separate host-only and hardware-lab CI jobs. Host tests run on code changes; hardware suites require a dedicated authorized runner, explicit device identity and exclusive locking, not unrestricted public jobs.

**Exit criteria:** runner and adapter logic pass offline tests; hardware absence produces explicit skips, not passes; acquisition-data loss and protocol failures cannot produce a passing power result; safety and MENU-actuator wiring are documented. End-to-end hardware validation remains pending.

#### Phase P4 - Close design issues before ordering the PCB

This is a parallel hardware workstream; it does not depend on completing P2 or P3.

- Resolve HW-01 through HW-09 and Category A (MCU-HW-01 through MCU-HW-06) in section 4.1 before manufacture, including a feasible lowest-power state with MENU wake, safe MCU/RF supply separation, HSE, USB attachment/VBUS handling and debug access. Carry Category B configuration requirements into the approved firmware pin map and Category C checks into bring-up.
- Calculate whether the calibration model and recovery/additional records fit M24C02. Prefer selecting a compatible larger EEPROM before ordering when the shortage is already known; the user also accepts soldering in a larger device later if tests reveal the need. Verify replacement compatibility and its driver configuration, and do not reduce calibration quality merely to retain 256 B.
- Provide accessible battery-current measurement connections and a safe place to actuate MENU; identify USB/charger paths that bypass the battery measurement.
- Perform schematic/ERC, PCB/DRC, schematic-to-layout and connector/harness reviews. Record the approved revision and manufacturing outputs.

**Exit criteria:** design-review/manufacturing gate approved. This is not E0 physical acceptance and does not prove electrical performance.

#### Phase P5 - Bring up the assembled board and qualify programming

Prerequisites: manufactured/assembled PCB from P4 and required P0 tools. P2/P3 may continue in parallel.

Start with electrical safety/supply measurements, then STLINK-V3PWR SWD connection, silicon/Flash identification and a minimal program/verify/reset test. Bring up clocks, ADC/NTC, EEPROM, buttons and OLED incrementally. Validate custom J5 wiring and NRST recovery before relying on any automatic flash task. Qualify J-Link/wireless alternatives separately. Enable instrument USB only after the clock, attachment and power conditions are established.

**Exit criteria:** E0 and applicable E1/E2 evidence recorded; calibration data survive programming; debugger-free startup works. A successfully flashed image is not yet proof of accurate RF measurement or minimum sleep current.

#### Phase P6 - Execute hardware regression and performance tests

Prerequisites: P5 and the validated P3 hardware adapters.

Run actual USBTMC integration, EEPROM persistence/fault scenarios and the UI/acquisition/transport regressions. Measure on-target execution time using a verified Cortex-M cycle counter or MCU timer; measure host round-trip latency separately. Test worst-case calibration work, USB traffic plus OLED refresh, missed samples, buffer limits, stack watermark and long-run reconnect behavior. Host-native execution time is not an STM32 performance result.

Use original Power Viewer only after the legacy discovery/protocol prerequisites are satisfied. Test ZNB20 independently. Agree measurable latency, throughput, runtime and error limits before PASS/FAIL qualification; retain captures from both passing and failing runs.

**Exit criteria:** physical regression/performance reports satisfy approved limits with identified hardware/firmware versions; unsupported R&S capabilities remain explicit.

#### Phase P7 - Automate sleep-current, energy and MENU-wake acceptance

Prerequisites: P5, validated STLINK-V3PWR adapter from P3, a working MENU actuator and approved electrical connections.

1. Program/verify the selected Release image, then end debugging and disconnect potentially backfeeding debug signals.
2. Establish and record supply conditions/reference plane; isolate other power sources as required. Retain the STLINK-V3PWR measurement path.
3. Capture active measurement, display activity and transition to BATTERY_LOW_POWER.
4. After defined settling, evaluate an approved measurement window for mean/peak sleep current and energy. Check sample continuity and instrument limits; no-data or saturated captures fail rather than imply zero consumption.
5. Actuate MENU independently of SWD, capture wake-up, and measure time/energy to the first valid result. Do not wake through a debug command and call it a button-wake test.
6. Repeat for agreed supply voltages, durations and cycle counts; separately characterize USB/charging paths and repeat wake behavior under relevant thermal conditions.
7. Stop acquisition and leave the fixture in its documented safe state even after failure.

**Exit criteria:** approved `I_SLEEP_MAX`, averaging/peak windows, permitted measurement uncertainty, wake criteria and repeat counts are met. Section 8.1 supplies the initial 150 uA mean-current target for the whole device; its qualification conditions and the remaining numeric criteria must be approved after design review and characterization before final PASS/FAIL use. Store raw data, summary and versioned test configuration. Apply PWR-12 through PWR-14: prioritize large avoidable loads, retain truthful measurements, and prefer low unused-state power over instantaneous wake.

#### Phase P8 - RF/temperature qualification and release regression

Prerequisites: functioning hardware, appropriate available RF references and climate-chamber access; ownership of those additional instruments still requires confirmation.

Collect real f/P/T data with the local NTC alongside chamber conditions, fit the selected EEPROM model and validate independent points. Complete E6, then separately qualify extended frequency bands and ZNB20 operation where feasible. Run the portable regression suite, relevant HIL/performance/power suites and calibration integrity checks against the release image. Archive versioned build artifacts and reports; repeat applicable suites after changes to firmware, calibration model, hardware or fixture.

**Exit criteria:** claims are limited to measured ranges, approved uncertainty and actually demonstrated host compatibility. Failed or unavailable acceptance tests are reported, not hidden by simulation.

### 12.2. Pre-PCB development and manufacturing gate

Before ordering the PCB, review and resolve the schematic/layout issues in HW-01 through HW-09, Category A in section 4.1 and DEV-09 through DEV-12, particularly supply startup, separation of required MCU supplies from switchable RF power, HSE/USB attachment, MENU wake capability and the custom debug header. Perform schematic/ERC, PCB/DRC and schematic-to-layout consistency checks after corrections. Closure by design review is a manufacturing prerequisite, not a substitute for the later physical measurements in E0.

Work that can proceed without the PCB includes toolchain setup, the STM32 project skeleton and cross-compilation, host-native C unit/regression tests for portable logic, calibration-model validation, EEPROM-format tests and Python test-runner development using explicitly labeled instrument mocks or recorded protocol fixtures. Keep hardware access separate from portable logic. Mock success does not qualify the target hardware or establish compatibility with original R&S software.

Hardware-dependent tests shall be marked as requiring the physical DUT and explicitly skipped with a reason when it is absent, not silently replaced with simulation or reported as passing. Once an assembled board is available, perform E0 bring-up before enabling the relevant physical acceptance suites. A compatible development board may optionally validate selected MCU/software functions earlier, but is not currently confirmed as available and cannot establish the final PCB's RF accuracy or sleep current.

| Stage | Required result | Acceptance evidence |
|---|---|---|
| E0 - hardware | HW-01 through HW-09 closed, or further testing explicitly restricted | Measurements of supply startup/shutdown, VDDA/VDD, HSE/48 MHz, D+, VBUS, current, charging and input protection |
| E1 - measurement chain | ADC/NTC/battery and result validity without USB | Reference voltages, correct channels/signs, NTC open/short and low-voltage responses |
| E2 - standalone | Battery startup, low-power, OLED, both buttons and local configuration | No cable/PC, battery icon/percentage, full frequency editing, HOLD/relative/offset, blank display and RF rail off, MENU wake, consumption measurements and saved settings |
| E3 - native USB | Actual USBTMC/SCPI, not text over COM | Descriptors/driver, VISA, fragmentation, abort/clear, reconnect, suspend, correct results and errors |
| E4 - R&S protocol | Documented discovery/legacy path | SDK or versioned reference traces, packet/metadata mapping and actual required operations |
| E5 - Power Viewer | External sensor, real measurement and local preview | No SIMULATION; start/stop and RF-dependent readings; frequency/unit/offset checks; NRP-Z EMULATION label, truthful polling indicator and continuous power/battery/charging display; no protocol errors in logs |
| E6 - RF/temperature | Actual calibration and independent 100 MHz to 6 GHz validation | Raw/reference data, S11 at J1, error against f/P/T/Vbat, residuals and uncertainty budget |
| E7 - extensions | Separate qualification of 1-100 MHz and 6-10 GHz; separate ZNB20 interoperability | Physical results, appropriate references and VNA acceptance record; no model-only extension of accuracy claims |

E4 research can run alongside E1-E3. E3 does not close E5. E5 digital compatibility does not establish R&S measurement specifications or automatically satisfy E6.

### 12.3. Minimum detailed test set

1. **Pins:** actual PB0/PB1/PB2, PC8/PC9 and I2C2; no unintended use of old PE8/PE7 mappings.
2. **Frequency:** 1 MHz, 100 MHz, 1 GHz, 6 GHz, 10 GHz and boundaries; write/read 10,000,000,000 Hz without overflow.
3. **Calibration:** anchor/intermediate points, differing RF/T grids, bad CRC/version/unit identity, missing out-of-range k, zero/NaN slope and no silent extrapolation.
4. **Units/sign:** -30 dBm = 1 microwatt; 0 dBm = 1 mW; +10 dB offset multiplies W by 10; relative presentation does not change calibration.
5. **Triggering:** IMM/BUS, missing trigger, `INIT`/`FETC?`, single/continuous acquisition, `ABOR` versus `INIT:CONT OFF`, and no old result presented as new.
6. **Parser/transport:** short/long headers, combined/split transfers, invalid parameters, long input, binary LF/NUL, timeout, clear/abort and disconnection halfway through a response.
7. **Host:** no unsolicited `OK`, correct W/ASCII after profile reset, independent OLED/host presentation settings and no duplicate Level Offset.
8. **LOCAL/REMOTE:** local edit lock, host changes visible on OLED, controlled takeover and return after disconnect.
9. **Storage:** I2C EEPROM calibration/additional-data retrieval, byte map/capacity boundaries (256 B for M24C02, or the verified replacement geometry), page crossings, write errors/timeouts and power loss during update; previous valid settings/calibration retained, no per-sample writes and a demonstrated endurance budget for frequently updated data. When upgrading, verify backup/restore or migration and reject incompatible configuration without destructive capacity probing.
10. **Power:** full cell voltage/load range, charging/suspend, both USB-C orientations, USB-free startup, sleep current, no backfeed or disconnect lockups.
11. **Faults:** NTC, EEPROM/OLED, ADC, missing calibration and watchdog; UI/host report failure rather than plausible fabricated data.
12. **Power Viewer:** logs identify an actual external sensor and deliberate RF changes affect readings. An NRP label, VISA address, simulation plot or `*IDN?` alone is insufficient.
13. **Low-power:** battery sleep blanks the screen and actually switches off RF power without backfeeding; measure total consumption. MENU wakes even when held, without unintended confirmation/re-sleep; resumed measurement passes through SETTLING.
14. **USB status/preview:** cable insertion alone does not imply an active NRP-Z session; identification is not power polling. OLED power refresh continues between host requests without creating false host results/status. Battery icon, percentage and charging remain visible.
15. **Battery/version:** test discharge, charging and failed-read indications (`--%`), without false 100% from CHG alone. Menu version/full Information identifier match the image and release/development commit.
16. **Pulsing:** for qualified Pmax, test both sides of `Pmax - 3 dB`, overload and proposed hysteresis. Offset/relative/unit changes do not affect the alarm for unchanged J1 power. Display remains readable and USB/acquisition updates continue; unavailable Pmax/ADC faults never imply safety.
17. **Minimum consumption/slow restart:** compare total consumption of available states and justify the lowest-power choice meeting MENU wake. Restore calibration/settings correctly after SRAM loss; measure time to the first valid result without applying the 150 ms normal-UI limit.
18. **Model/chamber:** verify explicit DATASHEET_MODEL/uncalibrated labeling, storage/retrieval of the selected table/polynomial, domain/normalization and no double temperature correction. Compare against independent chamber points; simulate different chamber/NTC temperatures to prove use of the local AD8317-adjacent sensor.
19. **Development workflow:** reproduce Debug/Release builds and program/verify with primary STLINK-V3PWR; qualify J-Link and wireless OpenOCD separately as alternative paths. Verify header wiring, NRST recovery, tool/device selection and preservation of EEPROM data. Test reconnect after sleep/crash and ensure board-specific OpenOCD hooks do not replace the USB clock plan.
20. **Acceptance without active debugging:** repeat USB/Power Viewer, watchdog and battery sleep/MENU-wake tests without breakpoints or debug-in-low-power settings. Use STLINK-V3PWR for current measurements, retaining only the required measurement/power connections and excluding debug-signal backfeed. Record active/sleep/wake current and energy with the reference plane and any USB/battery power paths identified. No claim of successful STM32 programming/debugging or verified current measurements is made until these physical tests are recorded.
21. **MCU review closure:** execute MCU-TEST-01 through MCU-TEST-05 from section 4.1 against the approved hardware revision and verify MCU-FW-01 through MCU-FW-08. Retain measured SDADC range/scaling, I2C timing, supply sequencing, connector mapping and actual selected-state MENU wake evidence.

Replace/extend T1 to match this scope before using it for acceptance. Do not run it blindly against any discovered COM port or instrument.

## 13. Main corrections to older assumptions

| Older assumption | Baseline for further work |
|---|---|
| Fixed 30 dB attenuator / RF measurement from DC | No attenuator in H2; 1 MHz to 10 GHz target with separately qualified sub-bands |
| PE8/PE7, I2C1 and earlier button mapping | PB0/PB1/PB2, I2C2 PA9/PA10, SW1 PC8 / SW2 PC9 |
| 8 MHz HSE and ready-made 72 MHz clock | No HSE source in the schematic; USB needs hardware correction |
| MCU can switch off the entire analog rail | That rail supplies VDDA; startup/sequencing are blockers, not a software option |
| BQ24090/MCP73831 and MOSFET hard-off | Actual BQ24092, two LDOs and no confirmed controlled power disconnection |
| 10 kohm/10 kohm NTC divider, 8 kohm R_TADJ | Actual 100 kohm/10 kohm divider and R5 = 12 kohm |
| EEPROM fits the complete existing curves | I2C EEPROM is the intended calibration/additional-data store; the user accepts a larger device if the budget/tests require it, subject to verified electrical/footprint/protocol compatibility |
| PID 0x00A1 and USBTMC suffice for NRP-Z21 | Z21 PID 0x0003 is supported by secondary sources; legacy protocol still needs evidence |
| Every setter returns `OK`; fetch starts measurement | No ordinary ACKs; initiation, trigger and retrieval are distinct |
| Saved reports establish accuracy | RF report is dry-run; temperature/raw data need provenance and validation |
| A 50 V input capacitor gives 50 V DC input tolerance | Termination precedes the capacitor; external DC is prohibited without appropriate protection |

## 14. Conditions for final claims

Completion can be declared separately for:

- **Standalone meter:** correct hardware, local controls and explicit validity of actual measurements.
- **USBTMC instrument:** correct transport and documented SCPI subset in the native profile.
- **Power Viewer compatibility:** verified external-sensor opening and real measurements in the original application.
- **ZNB20 compatibility:** independently completed VNA-host testing.
- **RF specifications:** only ranges/uncertainties supported by measurements of a calibrated unit.

"Looks like an NRP-Z21 over USB", "Power Viewer opens it" and "measures to NRP-Z21 specifications" are not equivalent claims. The goal is a useful native sensor and verified interoperability, not attributing unproven commercial-instrument performance to an AD8317.
