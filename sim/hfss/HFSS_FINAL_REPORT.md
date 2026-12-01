# HFSS final report: SMA connector optimisation and influence of the 8 MHz crystal on the measurement

Date: 2026-12-01. Board: AD8317 power meter, 4 layers, stackup JLC04161H-3313, connector J1 (Wurth WR-SMA edge launch 60312202114307),
detector AD8317, crystal Y1 8 MHz, shield J6, Hammond 1590A enclosure. Solver: Ansys HFSS 2026 R1 (HPC), Q3D for capacitances.

This report replaces the separate HFSS documents of the work folder and the HPC share as the single reference. It joins
(1) the SMA connector transition and its optimisation (many HFSS solves, 2026-11-01 to 2026-11-26) and (2) the influence of the 8 MHz crystal
circuit on the RF measurement (2026-11-27 to 2026-11-30). The overview of all tools (Qucs, openEMS, EMerge, KiPI) is in
[`../SIMULATION_REPORT.md`](../SIMULATION_REPORT.md).

Evidence labels: **[V]** verified on data or in a solver log, **[O]** observed or estimated, **[?]** not verified.
Everything is simulation. **There is no measurement (VNA, TDR) of the real board yet**, so all results are comparisons between variants and not
absolute predictions.

## 0. Answers in short

**Connector optimisation**

1. The only large effect found is the **ground connection of the SMA body**. In the first model (KiCad footprint) the loss at 9.5 GHz is 35 to 37 % and S41 to the termination
   -12.4 to -12.7 dB. With the body soldered to the copper on F.Cu and B.Cu the loss falls to 6.5 % and S41 is -2.1 dB. The PTFE nose of the connector has no influence. [V]
2. The J1 footprint of commit f25dc19 and later (solder padstack on the full width, open U notch 7.3 mm) keeps the benefit: loss 6.4 % at 9.5 GHz, the field distribution is
   the same as at 3 GHz, no resonance. [V]
3. Pad geometry gives little: widening the signal pad from 0.9 to 1.6 mm and adjusting the GND corridors gives about +0.4 dB of power at the chip. Launch parameters, track widths,
   rounded corners and extra vias give nothing measurable. [V]
4. The match above 6 GHz stays poor in every variant (worst closed S11 about -1.6 to -1.9 dB at 8.8 to 9 GHz). It is set by the termination network (R1, ESL of C1/C2) and by the detector input impedance, not by the connector transition. [O]
5. Full band 10 MHz to 10 GHz with the final stackup and the Hammond 1590A enclosure: S11 after closure -28 dB at 10 MHz, -19 dB at 1 GHz, -7.6 dB at 3 GHz, -16 dB at 5 to 6 GHz, worst -1.6 dB at 8.8 GHz,
   mean -10.9 dB, 50 % of the points below -10 dB. The enclosure changes the result by at most 0.15 dB. [V]

**Influence of the 8 MHz crystal (the "generator") on the measurement**

6. The interference power from the crystal circuit that reaches the AD8317 input, summed over all harmonics up to 10 GHz, is -130.8 dBm for a realistic Pierce oscillator and -102.4 dBm for a rail-to-rail square wave with
   5 ns edges (worst case, no shield). The smallest margin to the detector minimum power over 20 cases is 38.6 dB; requirement RFX-02 (at least 10 dB) passes in every case. [O]
7. Shield J6 lowers the interference by 12 to 16 dB. Without any shield the reading error is below 4e-03 dB at -54 dBm even for 1 ns edges. The sensitivity is limited by the detector, not by the crystal. [O]
8. The J1 to chip path itself loses 3.5 dB at 0.1 GHz and 4.7 dB at 8 GHz in this model (termination network included). This does not depend on the shield. [O]

## 1. Models and method

| Item | Content |
|---|---|
| Board | 4 layers, 1.6 mm, FR-4 (earlier eps_r 4.4 to 4.5, tan d 0.02; later card values of the 3313 stackup: core 4.6 / 0.016, prepreg 4.5 / 0.017) |
| RF line | grounded coplanar waveguide on F.Cu over a void In1/In2 corridor (void by design to reduce the pad capacitance) |
| Ports | P1 wave port at the connector face (validated, not moved), P2 INHI, P3 INLO, P4 R1, P6 C1, P7 C2 (50 ohm gap ports; P5 existed in the 7-port models) |
| Circuit closure | in post-processing: R1 49.9 ohm 0402, C1/C2 47 nF with ESL 0.7 nH and ESR 0.04 ohm, detector as a two-port from the datasheet table (Rev. D); the Figure 15 chart is a second data set for the uncertainty |
| Solution | adaptive passes at 1/3.5/6/8/10 GHz, interpolating or discrete sweep 0.01 to 10 GHz |
| Metrics | mean and worst closed S11, power delivered to the chip, loss 1 - sum|Sj1|^2, S41, power in R1 |
| Continuity gate | adaptation at 10 MHz must agree with the reference to a complex difference of 0.02, S11 and S41 within 0.1 dB; the ground continuity of every built model is audited separately |

Pitfalls found: a PEC cap of the wave port landed inside the connector (first run invalid); capacitor values need the form `47n` (a wrong unit made a run useless); a "validated" model is not a
"trustworthy" model; the sign of port modes flips between passes, so the reported Max Delta S of 1.6 to 2 is an artefact and polarity must be aligned before circuit closure.

Model history that decides which numbers count:

| Date | Event | Consequence |
|---|---|---|
| 1 to 2 Nov | rounds 1 to 3 of the geometry search | numbers INVALID (the connector model lacked the lower half of the coax in the cut-out); only the directions survived |
| 3 Nov | corrected model | rounds fxd and fxe are valid |
| 13 Nov | model v2 without the PTFE nose | v1 and v2 equal |
| 13 to 17 Nov | sma3 and sma4 (solder and mask openings) | valid for the ground connection |
| 18 to 19 Nov | f25dc19 (padstack and 7.3 mm notch) | gate and fields valid, sweep failed (out of memory) |
| 20 to 26 Nov | stackup 3313 with enclosure | full band valid |

## 2. Part A: the SMA connector transition

### 2.1 Isolated connectors (reference, not the real board)

Four Wurth connectors on the same stackup, all GND layers stitched, worst S11 over 0.1 to 10 GHz (connector, transition and a 50 ohm line):

| Connector | Type | Best variant | Worst S11 | S21 at 10 GHz |
|---|---|---|---|---|
| 60312872112545 | vertical | 872_d3 | -26.1 dB | -0.43 dB |
| 60312202114514 | end launch | 514_c0 | -16.2 dB | -0.57 dB |
| 60312412114517 | panel | 412_c2 | -16.6 dB | -0.63 dB |
| **60312202114307 (J1)** | end launch in a cut-out | **307_b0** | **-25.6 dB** | -0.32 dB |

For J1 (18 variants): the Wurth reference layout on this stackup gives -2.4 dB, the approximation of the real board (copper keep-out behind the cut-out) -5.7 dB, the optimum
(pad 0.75 mm, In1 anti-pad) -25.6 dB. The optimum is flat: production tolerances cost up to 5 dB and S11 stays below -20.7 dB. At 26 GHz (exploratory) the optimum holds -15 dB up to 13.8 GHz.
The optimum of the isolated transition **does not transfer to the board**: in the board it ranked 19th of 20 in 8 to 10 GHz [O].

### 2.2 Pad geometry on the board (valid, corrected model)

Only the copper on F.Cu and In1 at J1 was changed. Parameters: signal pad width, half width of the GND corridor on F.Cu (hc), half width of the In1 cut-out (hv), feed width, INHI width.

| Variant | Pad | hc | hv | Mean S11 | Worst S11 | Power to chip | vs baseline |
|---|---|---|---|---|---|---|---|
| baseline (KiCad) | 0.9 | 0.775 | 0.775 | -8.34 dB | -1.08 dB | 0.1222 | - |
| fxd1 | 1.0 | 1.0 | 0.5 | -8.35 | -1.28 | 0.1301 | +0.27 dB |
| fx_opt7 | 1.6 | 1.05 | 0.86 | -9.06 | -1.45 | 0.1309 | +0.30 dB |
| fx_opt11 | 1.6 | 1.05 | 0.6 | -9.39 | -1.83 | 0.1349 | +0.43 dB |
| **fxd2** | 1.6 | 1.0 | 0.5 | -9.30 | -1.87 | 0.1352 | +0.44 dB |
| fxd9 | 1.8 | 1.15 | 0.5 | -9.36 | -1.88 | 0.1361 | +0.47 dB |

* Pad width is the only significant factor (about -1.0 dB of mean S11 from 1.0 to 1.6 mm); the gain saturates at 1.6 to 1.8 mm. Other parameters are within 0.2 dB, i.e. noise. [V]
* Round 3, one change at a time from fxd2: In1 cut-out widened to the pad width is worse (-8.90 dB mean), wider top corridor no effect, rounded corners no effect, B.Cu removed under the pad and track +0.2 dB (-9.51 dB) at the cost of shielding from below. [V]
* Recommended: pad 1.6 mm, corridor 1.05 mm (0.21 mm pad to GND, meets the 0.2 mm manufacturer limit), In1 cut-out 0.6 mm. The geometry was chosen on a model before the soldering fix and was not repeated on the sma3 model [?].
  The pad width of 1.6 mm has not yet been applied in KiCad.
* Practical meaning: about 0.4 dB more signal at the chip input, not better measurement accuracy (the deterministic part is removed by calibration).

### 2.3 Component models and the notch near 9 GHz

* The ESL of C2 (0.7 nH) creates a deep voltage dip at the chip near 9 GHz (-34 to -48 dB) independent of the geometry. A C2 of 1 pF or less removes it but costs 14 to 17 dB between 1 and 100 MHz. Two capacitors in parallel (47 nF and 10 to 100 pF) reduce the dip to about -20 dB (circuit prediction [O], no EM confirmation).
* Part choice of R1 changes the power at the chip (mean 0.116 to 0.153 for 0.8 nH to 3 nH inductance model, which is an assumption) but not the ranking of geometries.
* For any passive two-terminal replacing R1 the bound at 8.6 to 10 GHz is -16 dB (8.6 GHz), -4 dB (9.1 GHz) and -2 dB (9.6 GHz); the bottleneck is C1/C2 and the chip. [O]
* Series inductance between the R1 node and INHI is about 2.1 nH at 1 GHz and 2.7 nH at 6 GHz (extracted from the HFSS matrix). A tuning series on the earlier board (nominal, fine and 12 tuning rows) gave a 1 to 6 GHz mean S11 of -9.74 dB (old board) and -11.14 dB (modified board) with a worst point of -6.19 and -6.89 dB; the best cut-out variant of the old board reached -10.84 dB mean and -6.47 dB worst point. The new board changed several features at once, so the cause of the improvement is not isolated. [O]

### 2.4 The 9.5 GHz resonance: diagnosis and negative results

* A loss peak of 27 to 39 % at 9.2 to 9.9 GHz appears in about 45 S-parameter files of four board revisions and never in the isolated connectors (4 to 8 %). It does not depend on the detector model (closed S11 at 9.5 GHz is -2.67 dB with the table model and -2.72 dB with the detector disconnected) and only 2 % of the power reaches R1. [V]
* Fields at 9.5 GHz: the maxima of |E| and surface current sit at the rear wall of the connector body and at the rear corners of the cut-out, not at R1, C1, C2 or the chip. [V]
* Audit of the model: a copper-free band of 0.31 to 0.35 mm around the cut-out in In1 and B.Cu, the rear wall of the body touches no plane, the body is connected to ground only from the top. A slot ring of 21.7 mm around the body resonates at 7.7 to 9.3 GHz (estimate [O]); shorting it every 3.6 mm moves the resonance to 21 to 25 GHz.
* Negative results, all closed [V]: track width changes of 0.04 to 0.2 mm per side (10 variants, 59 h of solver time) shift the resonance by nothing (loss 33.3 to 35.0 %); optimisation of the launch (anti-pad extension, top void, cut-out under R1, J1-In width; 20 SNLP points and 8 screening rows) moves the closed S11 at 9.5 GHz by at most 0.4 dB. The hypothesis "a too short launch clearance causes the resonance" is rejected.

### 2.5 Ground connection of the body: v1, v2, sma3, sma4

| Variant | Model | Jobs |
|---|---|---|
| v1 | KiCad design, PTFE nose in the socket | 4271, 4288 (fields) |
| v2 | no PTFE nose (as in the manufacturer STEP) | 4289 (gate), 4290, 4291 |
| **sma3** | v2 plus solder around the body on Top and Bottom (0.8 mm strips, sides and rear, not within 1.3 mm of the track) and mask openings | 4296, 4297, 4298 |
| **sma4** | sma3 plus copper pulled back 0.5 mm, 1.0 mm solder and four vias 0.8 mm from the wall | 4299, 4300 (failed: out of memory), 4310 |

![Ground connection variants](final_report_figs/fig1_ground_connection_variants.png)

At 9.5 GHz (production closure):

| | v1 | v2 | sma3 | sma4 |
|---|---|---|---|---|
| power lost | 34.9 % | 37.4 % | **6.5 %** | **6.5 %** |
| S41 | -12.74 dB | -12.41 dB | -2.14 dB | -2.16 dB |
| closed S11 | -2.67 dB | -3.08 dB | -3.25 dB | -3.69 dB |
| power in R1 | 1.8 % | 1.8 % | 27.7 % | 32.9 % |
| mean closed S11 1 to 6 GHz | -11.95 dB | -11.60 dB | -13.67 dB | -13.44 dB |
| worst closed S11 6 to 10 GHz | -1.86 dB | -1.89 dB | -1.78 dB | -1.88 dB |

* v2 equals v1: the PTFE nose caused nothing. sma3 removes the resonance and does not hurt 1 to 6 GHz (mean S11 about 2 dB better). [V]
* sma4 equals sma3 within 0.1 dB, but sma4 stopped after 3 adaptive passes (389 k elements against 984 k in sma3, delta S 0.011): **[O], not verified**. Surface solder alone is electrically enough, half-holes and edge plating are not needed.
* Continuity gates at 10 MHz: v2 0.0059, sma3 0.0018 (S11 -14.009 dB, S41 -1.940 dB), sma4 0.0027, f25dc19 0.0004 against sma3. All pass. [V]

### 2.6 The final J1 padstack (commit f25dc19): gate and fields

Model: solder padstack on the full width, open U notch 7.3 mm, solder around the body. Jobs of 2026-11-18: gate 4340 (3 passes, delta S 0.0017), fields at 9.5 GHz 4342 (4 passes, 918 k elements) and 3.0 GHz 4343 (4 passes, 924 k elements). [V]

| Case | S11 | S41 (to R1 port) | lost |
|---|---|---|---|
| f25dc19 at 9.5 GHz | -14.45 dB | -2.30 dB | **6.4 %** |
| f25dc19 at 3.0 GHz | -15.06 dB | -1.95 dB | 2.0 % |
| sma3 at 9.5 GHz | -15.28 dB | -2.15 dB | 6.3 % |
| v1 at 9.5 GHz | -2.4 dB | -12.7 dB | 34.7 % |

* The 9.5 GHz resonance of v1 does not return; the padstack neither adds nor removes anything measurable compared with sma3 (S11 0.8 dB worse at 9.5 GHz, within what a different pad shape can do [?]). [V]
* Fields: at 9.5 GHz the shares of |E|^2 in the cut-out are 19 % (prepreg), 54 % (core), 42 % (lower prepreg) and 48 % (air); in v1 they were 58 to 93 %. The energy follows the track like a guided wave (F.Cu |Js| 462 A/m at the R1 pad area). [O]
* The full-band sweep of this model (job 4341) **failed**: out of memory in pass 11 (1.99 M tetrahedra, the direct solver needs 105 GB, the node had 31.7 GB); no S-parameter data exist for f25dc19 over the full band. [V]

### 2.7 Full band with stackup 3313 and the Hammond 1590A enclosure

Model `v2_encl`: the stackup of the JLCPCB card (prepreg 0.0994 mm, core 1.265 mm, inner copper 15.2 um, total 1.5842 mm), aluminium enclosure (surface impedance 3.8e7 S/m, base, lid and four posts as one body, a flange fills the casting draft so the body of the SMA touches the wall), cut at x = 169 mm with an absorbing far end (**resonances of the closed 88 mm enclosure are not represented**). 51 points from 10 MHz to 10 GHz.

![Full band with enclosure](final_report_figs/fig2_fullband_enclosure.png)

| Run | Passes / tetrahedra | Note |
|---|---|---|
| 4363 | 8 / 1.37 M | formally not converged (Max Delta S pattern is the sign artefact), numerically consistent |
| 4365 | 12 / 2.28 M | repeat to check the mesh; converged formally in the last pass |
| 4394 | 7 / 1.27 M | diagnostic: laminate materials set to the earlier values (core 4.5 / 0.02, prepreg 4.4 / 0.02) |

* Numerics [V]: reciprocity 5e-10 to 9e-15, maximum singular value 0.99999 (passive), 10 MHz topology check S11 -28.43 dB, bare S11 -14.00 dB. Smoothness of the spectrum: leave-one-out error at most 2e-3 near 9.2 GHz (the narrow resonance region), 4e-5 to 6e-4 elsewhere.
* **Mesh independence** [V]: 4365 (2.28 M tetrahedra) differs from 4363 (1.37 M) by at most 1.2e-3 in S and 0.02 dB in closed S11 after aligning port polarity. Going from 8 to 12 passes did not change the result.
* **Result (run 4363)**: closed S11 -28.4 dB at 10 MHz; per band (worst) -19.0 dB (0.1 to 1 GHz), -7.6 dB (1 to 3 GHz), -7.5 dB (3 to 6 GHz), -1.6 dB (6 to 10 GHz); worst -1.58 dB at 8.8 GHz; mean -10.93 dB; 50.0 % of the points below -10 dB. Bare S11 is -14.0 dB or better at 0.2 to 10 GHz. The loss grows smoothly from 0.04 at 7 GHz to 0.061 at 10 GHz (0.057 at 9.5 GHz).
* **Enclosure effect** [O]: at most 0.03 dB at 3 GHz and 0.14 dB at 9.5 GHz against the same board without the enclosure (the 0.2 GHz grid cannot resolve narrow cavity resonances [?]).
* **Polarity of P3** [?]: the sign of the INLO port mode is not established; reversing it changes the closed S11 by up to 0.38 dB at 4.8 GHz (worst S11: -1.63 dB raw, -1.58 dB reversed). Quote closed S11 with this uncertainty.
* **Comparison with sma3 (run 4297, other board and stackup)**: 0.9 to 1.3 dB worse at 6 to 8 GHz in runs 4363 and 4365, equal within 0.35 dB below 5 GHz and at 9 to 10 GHz. The 4394 diagnostic shows that the laminate permittivity explains part of it (4365 minus 4394 is 0.4 to 0.7 dB at 6 to 8 GHz, 4394 minus 4297 stays 0.4 to 0.7 dB). A shift of about -1.06 % in frequency from the higher Dk was estimated; the rest is not explained [?].
* **TDR of port P1 (from the S-parameters of 4365)** [V]: 47.7 to 49.5 ohm inside the connector and at the board entry (first 100 ps), a dip to 36.2 ohm with the termination network (34.7 ohm bare) at about 200 ps (end of the pin tail, pad J1, R1 region; position from a piecewise velocity assumption [O]), rise time about 45 ps. The 33.4 ohm level of the raw curve after 250 ps is the divider of the five 50 ohm ports, not a line impedance. Quasi-static estimate of the J1 to R1 line: 52 to 55 ohm.
* **Cost**: 4363 took 7 h 10 min on 24 cores (123 GB peak per process in adaptation), 4365 21 h 55 min (161 GB peak), 4394 5 h 44 min (113 GB).

### 2.8 Earlier full revision check (d70857a), for reference

Loaded 7-port model of the PCB of commit d70857a, converged in 6 passes (delta S 0.0033): worst closed S11 -1.30 dB at 8.0 GHz, mean -8.13 dB, 25.6 % of the samples below -10 dB (revision e24b8f3: -0.99 dB, -6.92 dB, 18.4 %; old board: -1.09 dB, -8.26 dB, 22.5 %). By band: 0.1 to 1 GHz -16.4 dB, 1 to 3 GHz -6.3 dB, 3 to 6 GHz -6.3 dB, 6 to 8 GHz -1.3 dB. Data in `rev_d70857a/`. This model predates the soldering fix.

### 2.9 What can be done by the matching network (circuit analysis on the HFSS result)

* Geometry alone does not reach the target curve (about -12.5 dB at 3.5 GHz, -10 dB at 5.7 GHz): the best geometry improves the worst S11 by 0.6 dB (3 to 6 GHz) and 1.2 dB (6 to 10 GHz). [O]
* Changing R1 alone (optimum 50 to 55 ohm in parallel) leaves -3.6 dB in 3 to 6 GHz, about -5 dB in 6 to 10 GHz. Lossless L and C reach -8 dB in 3 to 6 GHz only with a loss of about 11 dB of voltage at the chip. [O]
* A lossy series element (39 to 47 ohm, with 0.7 to 1 nH) in the INHI path brings the curve close to the target; the practical version (R1 omitted, R2 56 ohm, Rs 39 to 47 ohm) gives about -8.5 dB (1 to 3 GHz), -6 dB (3 to 6 GHz), -7 to -10 dB (6 to 10 GHz) at a cost of 1.5 to 3 dB of chip voltage. Ideal parts, not confirmed in EM. [O]
* Probe for de-embedding (RG402 cable model, 21 length variants, job 4311): the magnitude at 9.5 GHz (S11 -7.2 dB, S21 -1.19 dB) is identical for all lengths; phase analysis and fitting of the de-embedding model were not done [?].

### 2.10 J1 footprint in KiCad (state of the board)

The solder padstack on the full width on Top and Bottom, the open U notch of 7.3 mm, mask openings along the notch and copper 0.3 mm from the walls are in the board (commits f25dc19 and later). Recommended and not applied: signal pad 1.6 mm wide. Open construction points: the inner corners of the 7.3 mm notch are square (the milling cutter will round them by about 0.4 to 0.5 mm), 0.3 mm vias of the rear row now lie in an open mask strip (solder wicking risk).

## 3. Part B: influence of the 8 MHz crystal on the RF measurement

Question 1: how do the crystal circuit (Y1, C20, C21, OSC_IN and OSC_OUT) affect the signal measured by the AD8317 and at J1? Question 2: what does shield J6 change?

### 3.1 Models and sources

* **T1**: the J1 to chip RF path with and without shield (three cases, converged in 4 passes, delta S about 0.003). 6 ports.
* **XT (crosstalk)**: four variants: no shield, shield J6, each with and without the crystal body (6.0 x 3.6 x 1.2 mm alumina, 0.1 mm lid on GND posts). The crystal-can variant was dropped.
* **Q3D**: capacitance matrix of 61 nets without shield (the shield cases could not be built; AEDT crashed at the same step twice).
* **Sources**: realistic Pierce oscillator (T3) and a rail-to-rail square wave on both lines (T4) with 5 ns edges (datasheet maximum, worst case) and 1 ns edges (stress case, [?]). P_int is the power in 50 ohm at INHI summed over all harmonics of 8 MHz up to 10 GHz.
* Board: commit 2beabb5 plus the pad 9 GND fix; the models were rebuilt from a full ODB++ re-export.
* **Withdrawn results**: all XT and Q3D results of 2026-11-29 evening were withdrawn: a KiCad graphic line without copper on the RFIN path (0.9 mm gap) left the RFIN port floating (|S44| = 0 dB, transmission below -60 dB). The line is now a real track and the continuity probe of every rebuilt variant passes. None of the withdrawn numbers is used.

### 3.2 Results

Interference power at the AD8317 input (all harmonics up to 10 GHz):

| Source | No shield | Shield J6 | Shield effect |
|---|---|---|---|
| realistic Pierce oscillator (T3) | -130.8 dBm | -142.8 dBm | -12.0 dB |
| square wave 5 ns, worst case (T4) | -102.4 dBm | -118.1 dBm | -15.7 dB |
| square wave 1 ns, stress case (T4) | -88.2 dBm | -103.8 dBm | -15.6 dB |

![Interference power per harmonic, Pierce oscillator](final_report_figs/crystal_plot_Pint_T3_Pierce.png)

![Interference power per harmonic, square wave 5 ns](final_report_figs/crystal_plot_Pint_T4_square_5_ns_in-phase.png)

| Quantity | Realistic (T3) no shield / shield | Square 5 ns no shield / shield | Square 1 ns no shield / shield |
|---|---|---|---|
| smallest margin to P_min at J1 | 78.3 / 90.2 dB (at 8 MHz) | 52.7 / 68.8 dB (at 504 MHz) | 38.8 / 56.8 dB (at 504 MHz) |
| lowest wanted power for 1 dB error at J1 | -121.4 / -133.4 dBm | -92.9 / -108.6 dBm | -78.7 / -94.4 dBm |
| reading error at -54 dBm | 2.0e-07 / 1.3e-08 dB | 1.4e-04 / 3.9e-06 dB | 3.8e-03 / 1.0e-04 dB |
| RFX-02 (at least 10 dB) | PASS / PASS | PASS / PASS | PASS / PASS |

* The smallest margin of all 20 cases is 38.6 dB (no shield, crystal lid, 1 ns antiphase). The highest "lowest wanted power" for a 1 dB error is -77.6 dBm at J1, against a detector P_min,J1 of about -48.9 dBm. **The sensitivity is limited by the detector, not by the crystal.**
* The reading error is computed as 10 log10(1 + I/S) with the total interference I expressed as an equivalent reading at the calibration frequency.
* Shield effect on the crystal to INHI coupling: -15.1 dB (OSC_IN) and -13.9 dB (OSC_OUT) on average (-6.6 to -21.5 dB and -4.5 to -25.0 dB range over 0.1 to 10 GHz).
* The shield does not change the J1 to chip path: S11 at J1 changes by at most 0.15 dB and S21 by 0.02 dB.

![S31 and S32](final_report_figs/crystal_plot_S31_S32.png)

![J1 to chip path T1](final_report_figs/crystal_plot_T1.png)

J1 to chip path (T1, no shield), including the termination network:

| f (GHz) | S11 at J1 | J1 to chip S21 |
|---|---|---|
| 0.1 | -32.5 dB | -3.53 dB |
| 0.9 | -18.6 dB | -3.58 dB |
| 1.9 | -11.8 dB | -3.67 dB |
| 3.6 | -6.6 dB | -4.03 dB |
| 5.8 | -8.9 dB | -4.51 dB |
| 8.0 | -23.0 dB | -4.69 dB |

* **Q3D** (third construction, finished): the capacitances between OSC_IN, OSC_OUT, RFIN and INHI are below 1e-4 fF, far below the solver accuracy, so they only show that quasi-static capacitive coupling is negligible. For 8 to 100 MHz the report uses a labelled extrapolation (|S31| proportional to f).

### 3.3 Limits [?]

Absolute values carry an uncertainty of several dB; HFSS accuracy for very weak coupling is not verified; the west wall cut-out of the shield is a user modification and the holes of the shield top and the steel permeability are not modelled; the 1 ns edge case is a stress assumption; the results must be repeated after any layout change near the crystal, the RF input or the shield.

## 4. Summary of all HFSS and Q3D analyses

| Topic | Result | Status |
|---|---|---|
| isolated connectors (4 types, 18 variants of J1) | J1 optimum -25.6 dB, does not transfer to the board | valid [O] |
| pad geometry rounds 2 and 3 | +0.3 to 0.5 dB, pad width dominant | valid on the corrected model [V], not repeated with solder [?] |
| resonance diagnosis (45 files, fields, audits) | caused by missing ground connection of the body | [V] |
| width and launch optimisations (30 solves) | no influence on the resonance | [V] closed |
| v1, v2, sma3, sma4 | loss 35 % to 6.5 % | sma3 [V], sma4 [O] |
| f25dc19 gate and fields | resonance does not return | [V] |
| f25dc19 full band sweep | out of memory | failed |
| full band with 3313 stackup and enclosure (4363, 4365, 4394) | worst closed S11 -1.58 dB at 8.8 GHz, mean -10.93 dB, enclosure at most 0.15 dB | [V], P3 polarity [?] |
| TDR of P1 | 47.7 to 49.5 ohm in the connector, dip to 36 ohm near the R1 region | [V] from S-parameters |
| matching analysis | geometry cannot fix 6 to 10 GHz; lossy elements trade 1.5 to 3 dB of voltage | [O] ideal parts |
| crystal interference (T1, XT) | margin at least 38.6 dB, shield 12 to 16 dB | calculation, several dB uncertainty |
| Q3D crystal to RFIN | capacitance negligible | one run valid |
| earlier invalid models (4040, 4433, 4440 to 4442) | withdrawn or deleted | not used |

## 5. Open points and recommendations

1. **Measure the real board** (VNA at J1) to settle the AD8317 input data (table against Figure 15 differ by up to 4 dB in S11 at 4 to 6 GHz) and to validate the models. Without it the 6 to 10 GHz numbers are indicative only.
2. Keep the soldered body connection (padstack of f25dc19). It is already in the board; surface solder is enough, half-holes and edge plating are not needed. Check in assembly that the 0.45 to 0.65 mm solder bridge over bare FR-4 can be made repeatably.
3. Optional: signal pad 1.6 mm, corridor 1.05 mm, In1 cut-out 0.6 mm (+0.4 dB of signal); verify first on the model with solder.
4. For the 6 to 10 GHz match change C2 (ESL, a second capacitor in parallel) or the R1/R2 network. The transition geometry will not do it.
5. Repeat sma4 with enough passes if the claim "sma4 equals sma3" is needed; run a full band of f25dc19 on a node with at least 100 GB.
6. Resolve the polarity of P3 (orientation of the modal voltage against the integration line, or one differential INHI-INLO port in the next model) to remove the 0.38 dB uncertainty.
7. Repeat the crystal study on the final layout, with a shield-case Q3D. The shield is not needed for the crystal margin itself, but it lowers the interference by 12 to 16 dB.
8. Add solder, ENIG and the enclosure with closed ends (cavity resonances) to the model if absolute predictions are needed.

## 6. Data, sources and what was consolidated

* Written sources joined here: the consolidated SMA report of 2026-11-17, the later results of runs 4340 to 4343, 4341 (failed), 4363, 4365, 4394 and the TDR note, the isolated connector reports, the revision d70857a report, the night-queue tuning report, and the RFIN/crystal report (`rfin_crystal_coupling/report_run3/REPORT.md`).
* The HPC share (drive K:) holds the raw run folders of the same projects (about 1050 files that the local work folder does not have: run folders of revisions, optimisation runs, isolated connector runs and the T1, XT and Q3D runs). No report exists there that is missing locally; its S-parameter files are the source of the numbers above. The local work folder is newer than the share (it has the 2026-11-13 to 2026-11-30 results).
* Figures: `final_report_figs/fig1_ground_connection_variants.png` and `fig2_fullband_enclosure.png` were drawn from the collected HFSS data (no new solve); the crystal plots come from `rfin_crystal_coupling/report_run3/`.
* The raw HFSS projects (`.aedt`, `.aedtresults`, tens of GB) stay outside the repository.
* Earlier documents with old numbers (models before 2026-11-03) are superseded by this report where the numbers differ.
