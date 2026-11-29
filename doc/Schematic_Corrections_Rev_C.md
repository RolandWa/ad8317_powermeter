# Schematic corrections list (before PCB order)

Status: proposal for approval. Nothing in the KiCad project has been changed.

Basis: netlist exported from the current hierarchical schematic with KiCad 10 (`kicad-cli sch export netlist`) and KiCad ERC (21 messages: 6 errors, 15 warnings), checked against the STM32F373 datasheet (DocID022691 rev. 7, [en.DM00046749.pdf](en.DM00046749.pdf)), [AP2112.pdf](AP2112.pdf) and [Firmware_Requirements_RS_Emulation_Standalone.md](Firmware_Requirements_RS_Emulation_Standalone.md) (blocker IDs HW-xx and MCU-HW-xx). Reference designators are those of the current schematic (U2 = STM32F373RCTx, U1 = AD8317).

Items marked **Decision** change the architecture or the sleep budget and need an explicit choice. Component values marked *example* are starting points to verify, not approved parts.

## A. Must fix before manufacture

### A1. Digital regulator U6 is permanently disabled (HW-01)

- Current: U6.EN (pin 3) is connected only to R17 = 100 kohm to GND.
- Change: connect U6.EN to the battery net (U6.VIN, pin 1) and remove R17, or drive EN from a defined power-on circuit. An MCU cannot enable its own supply.
- The AP2112 EN pin has an internal **pull-down** of 3.0 Mohm typ. (symbol RPD, "EN Pull Down Resistor" in the electrical characteristics table, and in the block diagram the 3 Mohm resistor goes from EN to GND), not a pull-up. A floating EN therefore means the regulator is off, so EN must be actively driven high. R17 (100 kohm to GND) is redundant with the internal pull-down; once EN is tied to VIN, R17 must be removed, otherwise it draws about 37 uA from a 3.7 V cell.
- ADP150 (U4) also needs EN driven high: its datasheet says to drive EN high to turn on and, for automatic startup, to connect EN to VIN (see A2).
- Note: AP2112 quiescent current is 55 uA typ. (80 uA max.) when enabled and about 3 uA when disabled [AP2112.pdf]. With U6 always on, this alone exceeds a deep-sleep budget in the tens of uA. **Decision:** accept it, or select a lower-quiescent LDO for the always-on rail.

### A2. VDDA is supplied from a rail that the MCU itself switches (HW-02, MCU-HW-01)

- Current: U2.13 (VDDA), U3 (REF3030) VIN, U1.7 (AD8317 VPOS) and the NTC divider R22 are all on net `+3V3_A` from U4. U4.EN (pin 3) is driven by PB14 and held low by R8 = 100 kohm. After power-up the MCU has no VDDA, and it cannot run to enable it.
- Datasheet rule (power-supply notes, page 55 area): VDDA must power on before or at the same time as VDD, and VDDA >= VDD; likewise VDDA >= VDDSD12/VDDSD3. VDDA also supplies reset, RC and PLL blocks, so it must never be removed while VDD is present.
- Proposed change (option B, keeps the low-noise ADP150 for the analog domain):
  1. U4.EN tied to the battery net (always on); remove R8 and the PB14 connection to U4.EN.
  2. Add a high-side P-MOSFET load switch from `+3V3_A` to a new `+3V3_RF` rail. Move AD8317 VPOS (U1.7) with its decoupling, and the NTC divider supply (R22), to `+3V3_RF`. Gate pulled up to source with about 100 kohm (off at reset), driven by PB14 (low = RF on). The AO3401A already in the project BOM is a candidate; check Vgs margin and inrush into the AD8317 decoupling capacitors.
  3. Keep U3 (REF3030) on `+3V3_A` (always on, about 42 uA typ. and 50 uA max. at 25 C [ref30.pdf]) or switch it as well. **Decision:** VREF+ and VREFSD+ must stay within the datasheet limits relative to VDDA/VDDSD whenever the MCU runs.
  4. Add a Schottky diode from `+3V3` (anode) to `+3V3_A` (cathode) so that VDD cannot exceed VDDA by more than the 0.4 V absolute-maximum difference during the two LDOs' independent start-up ramps. *Example, validate by measuring both ramps on the first board.*
- Alternative (option A): one always-on regulator for the MCU, with VDDA/VDDSD derived from it through a ferrite bead and RC/LC filter. Simpler sequencing, but gives up the ADP150's noise advantage on VDDA.
- Check: AD8317 absolute-maximum rating for RF input when VPOS is off (the input is then driven with the supply removed). Add silkscreen or documentation if it is not guaranteed.

### A3. VDDSD supplied from digital 3.3 V (OI-1)

- Current: U2.32 (VDDSD) is on `+3V3` (digital), together with C15 to C18, J3 and J5.1.
- Change: supply VDDSD from `+3V3_A` through a ferrite bead (Z >= 600 ohm at 100 MHz) with local decoupling. This also satisfies VDDA >= VDDSD. Per the datasheet footnote the VDDSD supply also powers the PB2 and PB14/PB15 pads, so VDDSD must be present for ANALOG_EN (PB14), CHG_STAT (PB15) and the NTC input (PB2) to work.

### A4. No HSE crystal (HW-03, MCU-HW-06)

- Current: U2.5 (PF0/OSC_IN) and U2.6 (PF1/OSC_OUT) are unconnected; the schematic contains no crystal.
- Change: add Y1 across pins 5 and 6, with CL1 = CL2 to GND. Current choice: **Abracon ABMM2-8.000MHZ-E2-T** (TME symbol ABMM2-8.000MHZ-E2; 8 MHz, +/-20 ppm, aging +/-2 ppm/year, -20 to 70 C, 6.0 x 3.6 x 1.2 mm, 4 pads; 1483 pcs in TME stock when checked, 1.19 USD for 1 pc). Datasheet: [ABMM2.pdf](https://www.tme.eu/Document/70c27979bebbdb3c07d37ec94df615e9/ABMM2.pdf). From the datasheet: standard load capacitance 18 pF (the part number has no load-capacitance code and the TME page does not state it), ESR max 72 ohm at 8 to 9.999 MHz, C0 max 7 pF, drive level typ. 100 uW and max 500 uW. Pads 1 and 3 are the crystal terminals; pads 2 and 4 are connected to the metal lid and must go to GND. Considered before: WTL W9S08000000D18FC1N (HC-49 class, 11.05 x 4.7 x 3.68 mm) and Abracon ABM3-8.000MHZ-D2Y-T. No external feedback resistor is needed.
- Load capacitors: CL = CL1 x CL2 / (CL1 + CL2) + Cstray, so for CL = 18 pF and Cstray between 5 and 10 pF, CL1 = CL2 = 2 x (18 - Cstray) = 26 to 16 pF. The STM32 datasheet suggests 10 pF for pin plus board capacitance and recommends 5 to 20 pF capacitors, so start with **18 pF C0G** (Cstray about 9 pF) and use footprints that allow 15 to 22 pF. Measure the oscillator frequency on the first board and tune.
- Start-up margin (calculated, not measured): gm_crit = 4 x ESR x (2 x pi x f)^2 x (C0 + CL)^2. With ESR 72 ohm, C0 7 pF and CL 18 pF it is about 0.45 mA/V, so the margin against the MCU's 10 mA/V minimum is about 22 (at least 5 is the usual target). Check drive level with the method in ST AN2867.
- Load capacitors in the schematic: C20 = C21 = 10 pF (0402). For CL = 18 pF the starting value should be about 18 pF C0G; with 10 pF the effective load is roughly 10 to 15 pF and the frequency runs high. This is harmless for USB tolerance but wastes the crystal's accuracy. Decision for the schematic owner.
- Footprint: the stock KiCad footprint `Crystal:Crystal_SMD_0603-4Pin_6.0x3.5mm` has 1.8 x 1.4 mm pads at +/-2.2 mm and +/-1.2 mm, which equals the recommended land pattern in the ABMM2 datasheet (pads 1.8 x 1.4 mm, pitch 4.4 x 2.4 mm). The stock body outline is 3.5 mm high against 3.6 mm of the part; check the courtyard.
- Why: USB FS needs a 48 MHz clock from an HSE-based PLL (8 MHz x 9 = 72 MHz system clock, USB prescaler 1.5). The HSI is not accurate enough for USB.
- Layout: crystal and capacitors adjacent to pins 5/6, short traces, ground pour around them, no other signals underneath.

### A5. USB device has no D+ pull-up and no VBUS sensing (HW-04, HW-05, MCU-HW-06)

- Current: on the MCU side, D+ (U2.45) connects only to FL1.2 and D- (U2.44) only to FL1.3. R14/R15 (1k5) are LED resistors from the battery net, not a pull-up. Net `+5V` does not reach any MCU pin.
- Change (pull-up): add 1.5 kohm from the MCU-side D+ net to 3.0-3.6 V [datasheet, USB section: no internal pull-up]. Preferred: connect it to a free GPIO driven high only when attached (example: PC6, pin 37), so the device can disconnect and does not drive D+ without VBUS.
- Change (VBUS): add a resistor divider from `+5V` to a free MCU pin so firmware can see cable insertion (example 68 kohm / 100 kohm gives about 3.0 V at 5 V; check pin tolerance and leakage). PC13 (WKUP2, rising edge) would allow wake-up on cable insertion; **Decision** if wake-up from STANDBY is selected (see B1).

### A6. J5 debug header errors (MCU-HW-03, MCU-HW-04)

- ERC error: pin 7 of J5 is duplicated (hidden KEY pin 7 unconnected, and VCOM_RX pin 7 on UART_RX). Change: delete the hidden KEY pin from the symbol and keep a single pin 7 matching the 2 x 5 footprint.
- J5.6 (SWO/TDO) goes to PA3 (U2.18), not to the MCU JTDO/TRACESWO pin. Change: route JTAG_TDO to PB3 (U2.55, currently unconnected) if SWO/JTAG is wanted; otherwise leave pin 6 unconnected. PA13/PA14 SWD, PA15 TDI and NRST are correct.
- J5 is not a standard Cortex cable pinout (pin 5 = UART, pin 7 = UART, pin 9 = VTarget). Keep SWD wiring to pins 1, 2, 3, 4, 10 only; leave JP1 (VTarget) open. Document the harness next to the header.

## B. Decisions that affect the hardware

### B1. Sleep depth and MENU wake (MCU-HW-02)

- Current: SW2/MENU is on PC9 (EXTI9). This wakes the MCU from STOP but not from STANDBY.
- **Decision 1:** if STOP mode meets the sleep budget, no hardware change. The always-on parts (U6 55 uA, battery divider 18 to 21 uA, REF3030 about 42 uA typ.) already dominate, so STANDBY may not be worth it.
- **Decision 2:** if STANDBY is required, move MENU to PA0 (WKUP1, rising edge) wired active-high (switch to 3.3 V, pull-down to GND) and use PC13 (WKUP2) for VBUS sense.

### B2. Battery divider current

- Current: R18 + R19 = 200 kohm draws 18.5 uA at 3.7 V continuously.
- Option: raise to about 1 Mohm each (about 2 uA); C10 (100 nF) acts as the sampling reservoir, so firmware needs a long sampling time and settling. Or switch the divider. Optional, verify ADC accuracy.

### B3. EEPROM capacity (MEM-01, MEM-10, MEM-11)

- Current: U7 M24C02-WMN, 256 B, cannot hold the 29-point RF table, 19-point temperature table and metadata.
- Change: replace U7 with a larger I2C EEPROM in the same SO8 footprint. Candidates from the TME list (filters: EEPROM, SMD, SO8; I2C to be confirmed per part): 32 kbit (4 KB), 64 kbit (8 KB) and 256 kbit (32 KB). The first 32 kbit result seen is ST M24C32-WMN6TP (SO8, 4061 pcs in TME stock, 0.269 USD for 1 pc). The 8 Mbit entries in that list are not considered; confirm the interface before looking at them.
- Rough size estimate (assumptions, not a byte map): RF table 29 anchors x 16 B (64-bit frequency, slope, V0) = 464 B; temperature table 19 anchors x 12 B = 228 B; metadata about 64 B; one copy about 760 B. Two copies for atomic updates is about 1.5 KB, plus settings records, counters and a journal, about 2 to 2.5 KB. That fits 4 KB only with little margin and fits 8 KB comfortably.
- Recommendation: 64 kbit (M24C64 class, 8 KB) for headroom at a small price difference. Choose 32 kbit only if the final byte map (MEM-10) stays under about 2.5 KB. 256 kbit is more than the current needs.
- Compatibility (to verify on the selected datasheet before ordering): ST M24C32/M24C64 use the same SO8 pin order as the M24C02 (E0, E1, E2, VSS, SDA, SCL, WC, VCC), so the grounded E0/E1/E2 and WC (write enabled) stay valid and the address remains 0x50. They use a 2-byte memory address and a larger page, so the firmware EEPROM configuration changes (MEM-11): address width, page size and write-cycle time. Check the supply range against the 3.3 V rail and the I2C speed against the 10 kohm pull-ups (R6, R20).

### B4. Charger part number mismatch

- The placed symbol's library part is `BQ24090DGQ`, but its value is `BQ24092DGQ`. Check that pin functions (ISET2, ISET, PRETERM, TS, CHG) match the BQ24092 datasheet, and that R11 = 1 kohm, R12 = 2 kohm, R13 = 0 ohm give the intended charge current (HW-08). The BQ24092 datasheet is not in the repository.

## C. ERC and hygiene

| # | Message | Location | Action |
|---|---|---|---|
| C1 | `power_pin_not_driven` | #PWR01 on the top level, (91.44, 109.22) mm | Add a PWR_FLAG on its net |
| C2 | `power_pin_not_driven` | #PWR011 (hidden V+ pin), Power_Management sheet, (105.41, 102.057) mm | Add a PWR_FLAG, or replace the symbol |
| C3 | `pin_not_connected` x3 | J2 SBU1 (A8), J2 SBU2 (B8), U8 pin 4 (D2-) | Add no-connect flags |
| C4 | `lib_symbol_issues` x7 | #PWR010, 011, 012, 013, 014, 026, 027 (`GND_POWER_GROUND`, `V+_BAR`) from missing library `active_probe-altium-import` | Replace with standard KiCad power symbols |
| C5 | `lib_symbol_mismatch` | J1 (60312202114307) vs library `Wurth` | Update symbol from library or refresh the library copy |
| C6 | `endpoint_off_grid` x7 | Wires near (244.475, 106.68 to 134.62) mm and (105.41, 102.057 to 106.68) mm | Move wire ends onto the grid |

Optional naming fix: nets `UART_RX` (PC4) and `UART_TX` (PC5) are named from the probe's side. Rename to `UART_MCU_TX` and `UART_MCU_RX` to avoid the MCU-HW-05 ambiguity.

## D. Non-schematic cautions

- J1: R1/R2 connect the SMA directly to GND ahead of C1, so any DC at the input is shorted. Mark "NO DC" on the enclosure/front foil and state the rating (HW-09).
- The EEPROM and OLED share I2C2 with 10 kohm pull-ups (R6, R20); verify rise time on the first board (about 0.85 x R x C).
- Re-run `kicad-cli sch export netlist` and ERC after the changes and recheck A1 to A6 against the new netlist before ordering.

## Verified as correct (no change)

BOOT0 default low (JP2 pin 1 to BOOT0 and R23 = 10 kohm to GND, pin 2 to `+3V3`); NRST has C7 = 100 nF and goes to J5.10; SWD on PA13/PA14; USB D+/D- on PA12/PA11 through FL1 and the TPD4E1U06 (U8); I2C on PA9/PA10; VDET on PB0, battery on PB1, NTC on PB2; VREF+ and VREFSD+ from REF3030; MCU VBAT (pin 1) on `+3V3`.

## Suggested two-week sequence

Order follows dependencies: the power architecture decides everything that touches U2's supplies, so settle it first.

| Days | Work | Output |
|---|---|---|
| 1-2 | Decide A2 (option A or B), B1 (STOP or STANDBY), A1 (U6 always on). Read the WTL crystal datasheet (A4). | Decisions recorded in this file |
| 3-5 | Edit the schematic: A1 to A6, then B2 to B4 as decided. Fix ERC items C1 to C6. | Updated `.kicad_sch` files |
| 6 | Re-export the netlist and ERC (`kicad-cli sch export netlist`, `sch erc`); compare each of A1 to A6 against the new netlist. | Zero ERC errors, checks A1 to A6 closed |
| 7-9 | PCB: new footprints (crystal, load switch, pull-up, VBUS divider, ferrite), crystal placement and routing, reroute J5.6 if SWO is kept. | Routed board |
| 10-11 | DRC, re-run the simulation checks that depend on layout, check the new parts against the board outline and enclosure height. | DRC clean |
| 12 | Regenerate Gerbers and assembly files, final review of the BOM against the corrected netlist. | Release package |
| 13-14 | Buffer for review findings and ordering. | Order placed |

Meanwhile firmware work does not depend on the board: use the native test environment and the CubeMX project, and keep HSI as the clock until the crystal is on the board.

## Decisions and status log

- A1: done. U6.EN is pulled up to the battery net through R17 (100 kohm); with the internal 3 Mohm pull-down EN is about 97% of the battery voltage.
- A2: done. U4.EN is pulled to the battery net through R24, and Q1 (AO3401A) with R25 switches `+3V3_RF` (AD8317 VPOS, NTC divider R22, C4, C5). Decision: the optional Schottky diode between `+3V3` and `+3V3_A` is not used.
- A3: decision to keep VDDSD (pin 32) on the digital `+3V3`. Known deviation: the STM32F373 datasheet requires VDDSD to be equal to or lower than VDDA (operating conditions and SDADC characteristics) and VDDA to power up first. AP2112K-3.3 has +/-1.5% output accuracy (3.2505 to 3.3495 V), so VDDSD can exceed VDDA by tens of millivolts, depending on the ADP150 accuracy (datasheet not in the repository), ramp order and dropout order. The absolute-maximum difference is 0.4 V. Digital switching noise on the SDADC supply is not covered by any datasheet figure. Verify on the first board by measuring both rails during start-up and discharge and the SDADC noise floor. Cheap insurance: a 0 ohm or ferrite footprint in series between `+3V3` and VDDSD, so VDDSD can be moved to `+3V3_A` without a respin.
- A4: done (ABMM2, C20 = C21 = 18 pF C0G).
- A5: closed by decision (2026-11-29). R7 (1.5 kohm) pulls the MCU-side D+ to the digital `+3V3` permanently, as the processor datasheet shows (1.5 kohm to 3.0 to 3.6 V). Accepted consequences: no VBUS sensing, no soft-disconnect, and the device presents itself to the host before the firmware runs. No hardware change.
- B2: closed by decision (2026-11-29). The battery divider stays at R18 + R19 = 100 kohm + 100 kohm (about 18.5 uA at 3.7 V). No change.
- A6: open (J5 pin 7 duplicate, J5.6 to PA3).
