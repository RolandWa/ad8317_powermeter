# AD8317 power meter: simulation report (all analyses)

Date of this report: 2026-12-01. Board: 4-layer FR-4 (stackup JLC04161H-3313), Wurth WR-SMA edge-launch connector J1,
AD8317 log detector U1, 8 MHz crystal Y1, RF shield J6.

This file collects every simulation and analysis that was run for the project, in one place, with the status of each
(valid, invalid, withdrawn, incomplete) and the result. Section 2 is the status table, section 3 the analyses in detail,
section 4 the summary of results, section 5 the open points, section 6 what was cleaned up.
Source documents are named in each section; raw data stays where the section says.

Labels: **[V]** verified on data, **[O]** observed or estimated, **[?]** not verified.
Nothing here is a measurement. Every number comes from a model; a VNA measurement of the real board is still missing.

## 1. Tools and pipelines

| Tool | Used for | Where the files are |
|---|---|---|
| Qucs (qucsator 0.0.19) | circuit-level S11 of J1 to the AD8317 input, geometry optimiser, ADL5507 comparison | `sim/qucs/`, `doc/S11_Analysis_J1_to_AD8317.md`, `doc/ADL5507_vs_AD8317.md` |
| openEMS (KiCad rfsim plugin) | FDTD of the J1 to U1 copper | `kicad/rfsim_results/` (git-ignored) |
| Ansys HFSS 2026 R1 (HPC, PyAEDT) | 3D SMA to PCB to AD8317 studies, RFIN crystal coupling | `sim/hfss/`; large project folders in a local work folder outside the repository |
| Ansys Q3D | capacitance between crystal lines and RF input | `sim/hfss/rfin_crystal_coupling/` |
| EMerge (KiCad plugin, FEM) | headless Gerber to FEM flow | `sim/emerge/`, `emerge_results/` |
| KiPI | PDN impedance and DC drop of the supply rails | `kicad/*_kipi_report_*.html`, `kicad/*_ac_report_*.html` |

## 2. Status of every analysis

| ID | Tool | Topic | Status | Headline |
|---|---|---|---|---|
| Q1 | Qucs | S11 at J1 with the AD8317 input model, ideal lines and substrate lines | valid circuit result [O] | below -10 dB on 93-95 % of 1 MHz to 10 GHz, weak point 3-6 GHz |
| Q2 | Qucs | geometry and shunt optimiser | valid circuit result [O] | up to 1.4 to 3.3 dB better worst-case S11, trade-offs in section 3.1 |
| Q3 | Qucs | ADL5507 instead of AD8317 | comparison with limits [O] | see `doc/ADL5507_vs_AD8317.md` |
| O1 | openEMS | four FDTD runs of the J1 to U1 copper | first runs INVALID (two root causes found), later runs plausible but not converged for CPW port | section 3.2 |
| H1 | HFSS | SMA to PCB to AD8317, 7 ports, rounds 2 and 3 | valid, model without ground-connection fix [?] | pad width gives about 0.4 dB, geometry effects small |
| H2 | HFSS | connector body ground connection (sma3, sma4) | valid for sma3 [V], sma4 stopped early [O] | resonance loss at 9.5 GHz 34.9 % to 6.5 % |
| H3 | HFSS | revision d70857a, loaded 7-port | valid, converged [V] | worst S11 -1.30 dB at 8 GHz, mean -8.13 dB |
| H4 | HFSS | RFIN versus 8 MHz crystal, T1 (RF path) and XT (crosstalk) | valid after rebuild; earlier results WITHDRAWN | margin at least 38.6 dB in all 20 cases |
| H5 | Q3D | crystal to RFIN capacitance | one valid run (third construction) | coupling negligible, below solver accuracy |
| E1 | EMerge | golden reference run, 2026-08-10 | reference only, no usable transmission | S21 worst 94.4 dB |
| E2 | EMerge | headless runs 2026-09-16 and 2026-10-09 | FAILED (mesh) | no result file |
| P1 | KiPI | PDN of +3V3_A (U4), +3V3 (U6), +5V/VBAT (C25) | valid [O] | U4 and U6 pass the 1 ohm target |

## 3. The analyses

### 3.1 Qucs circuit studies (Q1, Q2, Q3)

Source: `doc/S11_Analysis_J1_to_AD8317.md` (2026-10-09), `doc/ADL5507_vs_AD8317.md`, `sim/qucs/`. Reproducible with
`sim/qucs/run_s11_study.py`.

**Chip model.** The AD8317 input is not 50 ohm: 500 ohm in parallel with 0.7 pF at low frequency, 300 ohm with 0.33 pF at 3.6 GHz,
110 ohm with 0.05 pF at 5.8 GHz, 28 ohm with 0.79 pF at 8 GHz (datasheet Rev. D table). The datasheet figure 15 disagrees with the table
above about 4 GHz, so every result is given for both data sets. Only a VNA measurement can settle this; it is the largest unknown.

**Line model.** The RF line is a grounded coplanar waveguide (In1 and In2 are void under the RF input by design). Ideal line (case B)
and substrate lines (case C1) agree within 0.5 dB.

Worst |S11| per band, as built (dB), table data:

| Band | B ideal line | C1 coplanar line | C1c with chart data |
|---|---|---|---|
| 1-100 MHz | -26.5 | -26.4 | -26.4 |
| 0.1-1 GHz | -25.1 | -24.7 | -24.7 |
| 1-3 GHz | -11.2 | -11.5 | -11.5 |
| 3-6 GHz | -8.7 | -9.2 | -4.6 |
| 6-10 GHz | -9.2 | -9.4 | -7.4 |
| below -10 dB | 93 % | 95 % | 92 % |

Findings [O]:
* The 50 ohm shunt (R1 and R2) creates the match, the line is secondary. Redrawing the line as 50 ohm makes the 3-4 GHz dip about 1 dB worse.
* Keeping In1 and In2 void under the pad is better than a solid In1: with In1 at 0.1 mm the S11 is 4 to 10 dB worse above 0.1 GHz (cases C2, C3).
* A microstrip model without the coplanar ground (C4) is wrong for this board and is shown only for contrast.

**Optimiser (Q2).** Differential evolution around the as-built geometry, worst case over both chip data sets:

| Run | Cost, as built to optimised | Main changes |
|---|---|---|
| geom | -5.99 to -7.40 dB | pad slot 0.49 to 0.15 mm, L1 0.60 mm, L2 to L5 0.13 mm |
| geom_shunt | -5.99 to -7.95 dB | as geom, R1 = R2 = 109 ohm |
| geom_len_shunt | -5.99 to -9.30 dB | R1 = R2 = 185 ohm, longer L2 and L3; low-frequency match drops to about -11 dB |

**ADL5507 (Q3).** Datasheet comparison and the same S11 chain with the ADL5507 RFIN model (bare pin and with 51 ohm shunt); details in
`doc/ADL5507_vs_AD8317.md` and `sim/qucs/adl5507_vs_ad8317.csv`. Circuit model only.

### 3.2 openEMS FDTD runs (O1)

Source: `doc/S11_Analysis_J1_to_AD8317.md` section 2; run folders in `kicad/rfsim_results/` (four runs, 2026-10-09 and 2026-11-27).

| Run | Remark |
|---|---|
| 2026-10-09 22:07, 22:36, 23:07 | investigation of the J1 to U1 model; the first runs were invalid |
| 2026-11-27 23:19 | later run: S21 -73.8 to -39.0 dB, S31 -88.6 to -53.6 dB (log summary); the plugin warned that the port reference fell back to B.Cu and that copper crosses the domain edge. Not analysed further here [?] |

Root causes found and documented [V]:
1. The three lumped ports referenced In1, which is void under the RF input: a port into air gives S21 about -80 to -100 dB regardless of the R and C values, and refining the mesh made it worse. Using B.Cu as reference gave S11 -2.1 / -7.1 / -10.8 dB at 1 / 3 / 6 GHz.
2. The copper polygons were not treated as metal: openEMS needs a mesh line exactly at each copper z. Fix in the runner (copper z values as mesh anchors) plus a regression test.

First physically plausible result after the fix (port 1 only, 0.1 to 10 GHz):

| f | S11 | S21 | S31 |
|---|---|---|---|
| 0.1 GHz | -3.1 dB | -11.8 dB | -76 dB |
| 1 GHz | -3.7 dB | -12.4 dB | -57 dB |
| 3 GHz | -6.6 dB | -15.0 dB | -51 dB |
| 6 GHz | -11.2 dB | -17.5 dB | -50 dB |
| 10 GHz | -16.1 dB | -17.4 dB | -49 dB |

Still open: the EM input resistance at 0.1 GHz is 9 ohm against about 25 ohm in the circuit model. A coplanar port at J1 was tried but did not
converge in a reasonable time (truncated runs say nothing about S11). Below about 100 MHz FDTD is not trustworthy.
Conclusion: the rfsim 3-port is not a reliable source for matching numbers; HFSS and Qucs are used instead.

### 3.3 HFSS: SMA to PCB to AD8317 (H1, H2, H3)

Sources: `sim/hfss/hfss_sma_coupon_gcpw_opt.md`, `sim/hfss/rev_d70857a/` (README, metrics.json, report), reports of the HFSS work folder
(rounds 2 and 3, connector model check, sma3 and sma4 comparison).

**Model.** 7 ports (SMA wave port, INHI, INLO and the R1, R2, C1, C2 footprints). R and C are closed in post-processing with
component models (47 nF with ESL 0.7 nH and ESR 0.04 ohm) and the AD8317 input model; the worse of table and chart S11 is used.
Adaptive solution at 1, 5 and 10 GHz, interpolating sweep 1 MHz to 10 GHz. Bare copper (ENIG not modelled), connector interior is an engineering approximation [?].

**Rounds 2 and 3, pad geometry (H1)** [V on the model used; model predates the ground-connection fix]:

| Variant | Change | mean S11 | worst S11 |
|---|---|---|---|
| fx_base | as in KiCad | -8.34 dB | -1.08 dB |
| fx_opt7 | pad 1.6 mm, corridor 1.05 mm, In1 cut 0.86 mm | -9.06 dB | -1.45 dB |
| fxd2 | pad 1.6 mm, corridor 1.0 mm, In1 cut 0.5 mm (round 3 base) | -9.30 dB | -1.87 dB |
| fxe3 | fxd2 without B.Cu under pad and track | -9.51 dB | -1.94 dB |
| fxe1 | fxd2 with wider In1 cut | -8.90 dB | -1.31 dB (worse) |

Recommended pad set: signal pad 1.6 mm, GND corridor 1.05 mm on F.Cu, In1 cut 0.6 mm. Rounded corners, GND vias at C2 and a wider corridor have no
effect. Total gain from geometry is only 0.3 to 0.5 dB; S11 below -15 dB in 1 to 10 GHz is not reachable by geometry. Above 3 GHz the match is limited
by the termination network and the detector input impedance, not by the connector.

**Connector body ground connection (H2)**: this is the largest single effect found.

| At 9.5 GHz | v1 (PTFE nose) | v2 (no nose) | sma3 (surface solder) | sma4 (solder, copper pull-back, vias) |
|---|---|---|---|---|
| power loss | 34.9 % | 37.4 % | 6.5 % | 6.5 % |
| S41 | -12.7 dB | -12.4 dB | -2.14 dB | -2.16 dB |
| closed S11 | -2.67 dB | -3.08 dB | -3.25 dB | -3.69 dB |

Soldering the connector body to F.Cu and B.Cu removes the 9.5 GHz resonance. The PTFE nose has no influence, launch parameters change the result by at most
0.4 dB, and half-holes and edge plating are not needed. sma4 stopped after 3 adaptive passes (memory failure of the first job), so "sma4 equals sma3" is an
observation [O], not verified. The J1 cut-out of 7.3 mm and the solder openings in the mask are already in the board.

**Revision d70857a, loaded model (H3)** [V]: HFSS job converged in 6 passes (last delta S 0.0033), passivity 1.0004.

| Variant | worst S11 | frequency | share below -10 dB | mean S11 |
|---|---|---|---|---|
| new PCB, user component models | -1.30 dB | 8.0 GHz | 25.6 % | -8.13 dB |
| new PCB, ideal R and C | -1.69 dB | 9.11 GHz | 17.7 % | |
| revision e24b8f3 | -0.99 dB | 8.02 GHz | 18.4 % | -6.92 dB |
| old PCB | -1.09 dB | 8.22 GHz | 22.5 % | -8.26 dB |

Bands (new PCB): 0.1-1 GHz -16.44 dB, 1-3 GHz -6.28 dB, 3-6 GHz -6.27 dB, 6-8 GHz -1.30 dB. The isolated SMA transition was -25.55 dB, so the limit
above 3 GHz is the termination network and the detector.

**Matching study on the HFSS result.** Geometry alone does not help. Changing R1 and R2 alone gives at most -5 dB in 6 to 10 GHz. A lossy element (series
39 to 47 ohm in the INHI path) brings the curve towards the target but costs 1.5 to 3 dB of chip voltage. These are predictions with ideal parts.

### 3.4 RFIN isolation from the 8 MHz crystal (H4, H5)

Source: `sim/hfss/rfin_crystal_coupling/` (`STATUS.md`, `AGENT_NOTES.md`, `report_run3/REPORT.md`).

**Models.** T1: J1 to chip RF path with and without shield J6 (three cases, converged in 4 passes, delta S about 0.003). XT: crosstalk models
with and without shield, each with and without the crystal body and lid (four variants, ports at the crystal lines and the RF input).
Q3D: capacitance matrix of the 61 nets without shield. Board state: commit 2beabb5 plus pad 9 GND fix.

**Withdrawn.** All earlier XT and Q3D results (jobs from 2026-11-29 evening) are withdrawn: a KiCad graphic line without copper on the RFIN path
(0.9 mm gap) left the RFIN port floating. The line is now a real track; the continuity probe of every rebuilt model passes. No number from the withdrawn runs is used.

**Result (report_run3)**, interference power at the AD8317 input summed over all 8 MHz harmonics up to 10 GHz:

| Source model | No shield | Shield J6 | Shield effect |
|---|---|---|---|
| realistic Pierce oscillator | -130.8 dBm | -142.8 dBm | -12.0 dB |
| square wave 5 ns edges (worst case) | -102.4 dBm | -118.1 dBm | -15.7 dB |
| square wave 1 ns edges (stress) | -88.2 dBm | -103.8 dBm | -15.6 dB |

* Smallest margin to the detector minimum power over all 20 cases: 38.6 dB (no shield, crystal lid, 1 ns antiphase). Requirement RFX-02 (at least 10 dB): PASS in all cases.
* Reading error at -54 dBm: below 4e-03 dB in the worst case. Lowest wanted power for 1 dB error: -77.6 dBm at J1, against the detector limit of about -48.9 dBm. The sensitivity is limited by the detector, not by the crystal.
* Shield J6 reduces the crystal to INHI coupling by 15.1 dB (OSC_IN) and 13.9 dB (OSC_OUT) on average; it does not change S11 or the J1 to chip loss (changes below 0.15 dB).
* **J1 to chip loss (T1)**: S21 of -3.5 dB at 0.1 GHz, -3.7 dB at 1.9 GHz, -4.5 dB at 5.8 GHz and -4.7 dB at 8 GHz. The model includes the termination network, so this is not copper loss alone [O]. S11 at J1: -32.5 dB at 0.1 GHz, -11.8 dB at 1.9 GHz, -6.6 dB at 3.6 GHz.
* Q3D (third construction, job finished): capacitances between OSC_IN, OSC_OUT, RFIN and INHI are below 1e-4 fF in magnitude, far below the solver accuracy; they only say that capacitive coupling is negligible. The 8 to 100 MHz range in the report uses a labelled extrapolation (|S31| proportional to f).
* Q3D for the shield cases was not obtained (AEDT crashed at the same step twice).

Limits [?]: absolute values carry several dB of uncertainty; HFSS accuracy for very weak coupling is not verified; the west wall cut-out of the shield is a user modification; shield top holes and steel permeability are not modelled; repeat on the final layout.

**AEDT crash record.** AEDT 2026.1.4.1 crashed five times with the same signature (access violation in the user-interface thread, independent of the model). Mitigations in
the scripts: no large boolean unions, saves before heavy steps, step logs and one AEDT session at a time.

### 3.5 EMerge (E1, E2)

Source: `emerge_results/` (report, review, golden run), `sim/emerge/`.

| Run | Result |
|---|---|
| golden reference 2026-08-10 | single point at 100 MHz, 3 ports, 28k nodes, mesh 102 s, solve 294 s; 2 threshold violations, worst S21 insertion loss 94.4 dB (no usable transmission) |
| Touchstone 2026-08-24 | 3-port file, 10 to 46 MHz: diagonal entries about 1.0 and transmission near -180 dB, i.e. ports do not couple |
| headless review 2026-09-16 | mesh attempts 1 and 2 failed (about 10 000 tiny boundary curves) |
| plugin run 2026-10-09 | mesh attempt 1 failed (8 608 tiny boundary curves in 278 surfaces); "No result file produced by solver" |

No valid EMerge result exists for the current board. The cause is the Gerber geometry (many sub-0.5 mm boundary curves, down to 2 um), not the solver. Open: simplify
the cropped Gerbers further or use the ODB++ route. EMerge unit tests (microstrip step, RLC) are in `sim/emerge/`; their result folders are empty.

### 3.6 Power integrity with KiPI (P1)

Reports of 2026-10-23 in `kicad/` (`*_kipi_report_*.html`, `*_ac_report_*.html`), KiPI 0.9.1, mesh 0.5 mm, 1 kHz to 300 MHz:

| Rail (probe) | Worst impedance | Target | Result |
|---|---|---|---|
| +3V3_A (U4, probe U1) | 252.9 mohm at 20.15 kHz | 1 ohm | PASS |
| +3V3 (U6, probe U2) | 370.7 mohm at 20.15 kHz | 1 ohm | PASS |
| +5V and VBAT (C25, probe U4 input) | 7.17 ohm at 1 kHz | none set | no pass line; the input rail relies on the source |

The DC power integrity report (loads, VRM pins, via and copper losses) is in the first KiPI report; it was not re-evaluated here.

## 4. Summary

1. **RF input match (S11 at J1).** Circuit and HFSS agree: very good below 1 GHz (-16 to -25 dB), about -6 dB in 1 to 6 GHz, poor above 6 GHz (worst -1.3 dB at 8 GHz). The limit is the termination network and the detector input impedance, not the SMA transition or the line. Geometry changes give at most 0.3 to 0.5 dB.
2. **Connector.** The one effect that matters is the ground connection of the SMA body: surface solder to F.Cu and B.Cu removes the 9.5 GHz resonance (loss 35 % to 6.5 %). The J1 cut-out is 7.3 mm and the solder openings are in the board.
3. **J1 to chip loss** is 3.5 to 4.7 dB across the band; the shield does not change it.
4. **Crystal.** Interference from the 8 MHz crystal is at least 38.6 dB below the detector limit in all cases, with or without shield; the shield adds 12 to 16 dB. The sensitivity of the instrument is limited by the AD8317.
5. **Largest uncertainty.** The AD8317 input impedance between 4 and 6 GHz (table versus chart differ by up to 4 dB in S11). Resolved only by a VNA measurement of the real board.
6. **Supply rails.** U4 (+3V3_A) and U6 (+3V3) pass the 1 ohm target up to 300 MHz.
7. **Tools.** openEMS (rfsim) and EMerge gave no usable matching results (port reference and mesh problems); HFSS and Qucs carry the conclusions.

## 5. Open points

* VNA measurement of the real board (S11 at J1) to settle the chip data and to validate all models.
* Repeat the crystal study on the final layout; Q3D for the shield cases.
* sma4 should be rerun with full convergence if the claim "sma4 equals sma3" is needed.
* EMerge: fix the Gerber geometry (tiny curves) or drop the tool.
* Component parasitic models (0402 R and C) are assumptions, not manufacturer models.
* The ground-connection fix was not applied to the round 2 and 3 pad studies.

## 6. Cleanup of 2026-12-01

Deleted (temporary or regenerable): Python and pytest caches in the repository and in the AD8317 simulation folders of the work folder; `*.tmp` files inside
the AEDT result folders (not touching `.aedb` and `.lock` files); two untracked batch logs; KiCad auto-backups older than the newest ten
(`kicad/ad8317_powermeter-backups`, 123 MB freed); field dumps of the openEMS runs (`*.h5`, `*.vtr`, `*.vtp`, `*.xdmf`, `*.gif`, 89 files; the S-parameter file, log
and model of every run are kept).

Archived: 16 outdated simulation files (first coupon scripts, AEDT macro recordings, analysis scripts of revision d70857a, duplicate connector
components) in `archive/sim_outdated_scripts_2026-12-01.zip`; the zip contains a manifest with a checksum and the reason for every file.
Results of revision d70857a (data, reports, plots) stay in `sim/hfss/rev_d70857a/`.

Not touched: the HFSS result folders in the work folder (about 20 GB for AD8317, the biggest are old revision folders of 2 to 4 GB each); the
work folder rule is to move and not to delete them.
