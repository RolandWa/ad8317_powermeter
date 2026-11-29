# STATUS: RFIN / crystal coupling study (DRD section 13)

Last update: 2026-11-29 20:30 (resubmission of the unfinished XT work, see the job table). Paths are generic on purpose; the real server, share and user paths are in a local note outside the repository.
Nothing under `kicad/` was changed, nothing was committed.

## Jobs on the cluster (T8)

Rule used: at most two HFSS jobs active at a time; the other jobs are queued behind one of them (a failed or cancelled parent blocks its child: check this first in the morning). Each job is one scheduler job (12 cores, one node) that runs its solves one after another; no monitoring flag, nothing depends on a PC.

| Job id | Task and variant | Node | Cores | Memory | Submitted | Expected finish | Result file (run folder on the share) |
|---|---|---|---|---|---|---|---|
| 4432 | T1, no shield: SMA J1 to AD8317 input, design `RF_7port`, cut-out x to 154 mm (as the earlier revisions), 1 MHz to 10 GHz, 1001 points | compute node 1 | 12 | 16.6 GB peak seen at pass 1 (node 32 GB) | 27.11. 23:21 | FINISHED OK (converged in 4 passes) | `<run>_T1_noshield/RF_7port.s6p`, `RF_7port_adaptive_convergence.txt`, `RF_7port_export.json` |
| 4433 | T2, no shield: crystal lines to RFIN, design `XT` of `XT_noshield.aedt`, 0.05 to 10 GHz | compute node 2 | 12 | about 6 GB peak | 27.11. 23:31 | HFSS part FINISHED OK (9 passes, converged, delta S 0.0104); job state Failed only because the Q3D step failed (worker syntax, corrected afterwards) | `<run>_N/out/XT_noshield.s6p`, `XT_noshield_convergence.txt`, `worker.log` |
| 4437 | T1 with shield J6 (corrected can), cut-out x to 157.5 mm | compute node | 12 | about 20 GB expected | 28.11. 00:32 | FINISHED OK (converged in 4 passes) | `<run>_T1_shield/RF_7port.s6p` |
| 4438 | CANCELLED by me 29.11. 20:00: was queued behind the failed parent 4433 and could never start (see below); its work was resubmitted as 4440 and 4441 | none | - | - | 28.11. 00:33 | cancelled | none |
| 4440 | T2 lane R1: `shield_rf` HFSS (corrected can, audited), then `shield_rf_y1` HFSS (shield and Y1 body with lid); no parent job | head node (36 slots, 256 GB) | 12 | about 6.7 GB seen at pass 1 | 29.11. 20:03 | `shield_rf` FINISHED 21:23 (about 80 min incl. sweep); `shield_rf_y1` started 21:23, expected about 22:45 | `1129_2001_R1/out/XT_shield_rf.s6p`, `XT_shield_rf_y1.s6p`, `*_convergence.txt`, `worker.log` |  **Model defect, see 'Known defect 3': the RFIN copper has a 0.9 mm gap, results are NOT final** |
| 4441 | T2 lane R2: `noshield` Q3D (FAILED, geometry, see defect 2), then `noshield_y1` HFSS (Y1 ceramic body and lid); no parent job | head node | 12 | about 6 GB expected | 29.11. 20:06 (HFSS part started 20:08) | `noshield_y1` expected about 21:45 (80 min at the pace of `shield_rf`) | `1129_2001_R2/out/XT_noshield_y1.s6p`, `XT_noshield_y1_convergence.txt`, `worker.log` | **same model defect (defect 3)** |
| 4442 | Q3D, no shield, rebuilt design `Q3D` (no overlaps, valid; see defect 2); one item `noshield:q3d`; no parent job, takes no HFSS seat (`submit_xt.ps1 -NoHfssSeat`) | compute node 1 (12 cores) | 12 | not seen | 29.11. 21:22 | solver started 21:24 (mesh 37 s, pass 1 21:25); expected well below 1 h | `1129_2119_Q/out/Q3D_noshield_C.txt`, `Q3D_noshield_export.json`, `worker.log`; solver log `1129_2119_Q/models/noshield/XT_noshield.aedt.batchinfo/XT_noshield-4442.log` | **the rebuilt Q3D design has the same RFIN gap (defect 3): the RFIN net in it is only the J1 pad piece** |
| 4439 | T1 no shield with the same cut-out as 4437 (x to 157.5 mm): reference for the shield effect on the RF input path | compute node | 12 | about 20 GB expected | 28.11. 00:37 | FINISHED OK (converged in 4 passes) | `<run>_T1_noshield_x157/RF_7port.s6p` |

Run folders of 29.11. (4440, 4441): `1129_2001_R1` and `1129_2001_R2` under the same share folder as the earlier ones; solver logs `models/<variant>/XT_<variant>.aedt.batchinfo/XT_<variant>-<job id>.log`. The scheduler placed both jobs on the head node (36 slots, 256 GB), where another user's job also runs; the two compute nodes are idle. Nothing depends on a PC.

Risk: the earlier estimate of 1.5 h per HFSS variant was too short; 4433 needed about 3 h 50 min including the sweep (9 passes). Both new lanes have no parent, so a failed item cannot block another job; a failed item in a lane is logged in `worker.log` and the next item still runs.

Cancelled by me on instruction, with reasons: 4434 (T2 shield) and 4435 (T1 shield) were built with the shield outline swapped by 90 degrees and without the lower-edge notches; both were still queued and never ran. 4436 (T1 no shield, x to 157.5 mm) was cancelled as well because its parent 4434 was cancelled (a child of a cancelled job never starts); it was resubmitted as 4439. 4438 (queued, child of 4433) was cancelled on 29.11. because its parent 4433 had ended as Failed (only the Q3D step; the HFSS result exists) and a child of a failed parent never starts; the models were unchanged (SHA-256 of the staged copies equal to the local models) and were resubmitted without a parent as 4440 and 4441. The old staged run folders on the share (`..._X`, `..._S`, `..._S2`, old `..._T1_shield`, old `..._T1_noshield_x157`) are unused and were left in place (the four oldest were deleted later, see below).

Audits before the resubmission (29.11., nothing in the models changed since the audits): `shield_rf`: `shield_audit.json` ok (260 of 260 feet on solder, 270 of 270 notch samples open); `shield_rf_y1`: contact audit `audit_shield_rf_y1.json` ok (15 of 15 solder blocks on GND copper) and, newly run on a copy, `shield_audit.json` ok (same 260 / 270); `noshield_y1`: `audit_noshield_y1.json` ok; `noshield`: validated, as in the finished job 4433. `scripts/check_aedt_run.py`: no AEDT process, no lock, no crash since the known package of 28.11. (same signature `bb5f85b6ca02`).

Known defect 1, found 27.11. 23:31: the Q3D step of job 4433 failed on both batch syntaxes ('-machinelist numcores= requires -auto'); the worker was corrected (`-auto NumDistributedVariations=1`; the worker copied to the new run folders has it).

Known defect 2, found 29.11. 20:06 (job 4441), corrected locally the same evening: the Q3D run of the no-shield model stopped at once with a geometry error in design `Q3D` (134 conductors, 120 via barrels and 14 J1 pins, intersect `dielectric_1/2/3`, `in1_cu_t_fill`, `in2_cu_t_fill`; rc=103, then rc=1). The retry in the worker also used a wrong target ('Q3D:Setup1' is not a valid setup type, only Optimetrics or Nominal). Fix of design `Q3D` (local copy, `scripts/build_q3d.py`, new step `remove_overlaps`): every via and J1 pin is cut out of the 3 dielectric blocks and the fills of the inner layers (tools kept). Two more errors were found only by the validation: (a) `objects_from_nets` returns a dict and the script iterated its keys, so all 243 copper bodies were also put into the extra net GND ('Object X in Net A and object X in Net GND are touching', 882 messages); (b) the setup had DC and AC R/L enabled, which needs sources and sinks ('No source/sink definition(s) for Resistance/Inductance solution'): the setup is now capacitance only. Ground net: the largest auto-identified net (128 bodies, holds f_cu_L4 and in1_cu) was converted to the Ground net `GND`; 62 nets in all, RFIN, INHI, INLO, OSC_IN and OSC_OUT are separate single-body nets. Result: Q3D validation true, 0 messages, 0 intersections, 0 touching errors; submitted as job 4442 (solver log written, pass 1 running). Local files (outside the repository): `q3d_rebuild/noshield/` and `q3d_work/models/noshield/`.

Known defect 3, found 29.11. 21:25 (RFIN port floating in all XT models): `XT_noshield.s6p` shows P4_RFIN isolated (|S44| = 0 dB, Zin about 124 - j6800 ohm at 50 MHz, |S4x| below -60 dB). Cause found by probing the model (script `scripts/probe_rfin_path.py`, one read-only AEDT session on a copy): the J1-In F.Cu path of the committed PCB consists of the J1 pad polygon (to x = 143.945 mm), a KiCad GRAPHIC LINE on F.Cu with net (gr_line 143.845 to 144.915 mm, y = 84.96, width 0.15 mm, in the Gerber file `CuTop`) and the track from x = 144.915 mm to R1 and C1. The graphic line is missing in the ODB++ based analysis model: body `f_cu_L70` (J1 pad, contains port P4) ends at x = 143.9, body `f_cu_L9` (track, R1 pad 1, C1 pad 1) starts at x = 144.9, nothing between (0.9 mm). So P4 is not connected to R1, C1 and INHI. It is the only graphic copper item with a net in the PCB. Affected: every XT model built from this master (`noshield`, `shield_rf`, `shield_rf_y1`, `noshield_y1`, jobs 4433, 4440, 4441 and the Q3D design of job 4442); not the T1 models (J1 to INHI path connected, 3.5 dB at low frequency is the R1 divider). Effect: the RFIN node has no 50 ohm source (R1 only), so the absolute P_int values of the XT cases are wrong (voltage at the RFIN node by up to a factor of two at low frequency). The sources and the shield effect on the S-parameters between the crystal lines and INHI are only qualitatively usable. Repair (not done, waiting for the decision): add a copper bar x 143.845 to 144.915 mm, y 84.96 +- 0.075 mm, F.Cu z 1.5392 to 1.5742 mm to the four XT projects and to the Q3D design, validate, audit (continuity of RFIN from P4 to R1 and C1), rerun 4 HFSS variants (about 80 min each on this cluster, two lanes: about 3 h) and the Q3D run. Cannot be corrected in post-processing, because there is no port on the R1/C1 side of the gap.

AEDT crash 29.11. 21:00 (crash package `AEDT_crash_2.zip`, signature `bb5f85b6ca02`, desktop.dll+0xbf225, same bug): in the second local Q3D rebuild session, right after 'nets identified' (62 nets) while the nets of a Q3D design were being read and assigned; the first session of the same script (same step) had passed. Count: 4 crashes of the same signature (2026-11-20, two on 28.11., 29.11.). Mitigation that worked: no net identification in the same session as the new work; one short step per session with a step log (`q3d_rebuild/stepwise/`, steps A delete wrong GND, B read net members to a JSON file, C/D assign Ground net and validate, E capacitance only), from a copy saved after the first (successful) identification. Stale lock removed after check_aedt_run.py (no AEDT process).

Old run folders: `1127_2322_X`, `1127_2331_S`, `1127_2349_T1_shield`, `1127_2351_T1_noshield_x157` were deleted on the share on the user's permission (no solver results in them); `1128_0032_S2` (cancelled job 4438, no results) stays unused.

## The shield J6 as modelled (source: Laird drawing BMI-S-101-SALES, `doc/bmi-s-101-sales.pdf`)

* Outline 12.70 mm along X (143.75 to 156.45) and 13.66 mm along Y (77.74 to 91.40), centre (150.1, 84.57), height 2.54 mm, wall 0.20 mm, 1008/1010 cold rolled steel pre-plated with matte tin: conductivity 7e6 S/m with mu_r = 1 [?], plating ignored. The 10 round holes of the closed top are not modelled.
* Correction history: the first models had X and Y swapped (found by the independent footprint audit `scripts/audit_shield.py`: orientation line now `ok`), no notches, nickel-silver conductivity, height 2.5 mm. Jobs built from them were cancelled before any solve.
* Lower edge: two notches per side, 3.00 mm wide and 0.50 mm deep, feet between and at the ends (north and south walls 1.85 / 3.00 / 1.85; east and west walls 2.33 / 3.00 / 2.33); solder blocks at the J6 pads only (all 15 pads are GND, none touches another net). West wall = USER MODIFICATION and not the drawing: one continuous cutout 1.0 mm high over the pad gap y 80.47 to 88.67 (the RF input line crosses there), parameters `W_WALL_CUT_H` and `W_CUT_SPAN`.
* AEDT-level audit of the built models (`scripts/audit_shield_model.py`, run on copies): XT shield model and T1 shield model, 530 wall samples each: all 260 foot samples rest on solder blocks (GND pad copper), all 270 notch samples are open to the notch depth (1.0 mm on the west cutout, 0.5 mm elsewhere) and the can is present above them; no mask body or other body is touched. Result files `shield_audit.json` in the model folders.

## What the T1 model contains

* Built with the earlier verified AD8317 pipeline (builder, exporter and worker copied unchanged; the builder patched for the JLC04161H-3313 stackup) from the committed PCB copy (commit `defcc25`), after the pipeline's pad-9 fix and a KiCad DRC of the snapshot (0 errors, 0 unconnected). Only for the 157.5 mm cases the +x edge of the cut-out (a constant, `AD8317_XMAX`) was changed so that the shield footprint fits.
* Ports (50 ohm): `P1_SMA` wave port inside the connector, `P2_INHI`, `P3_INLO`, `P4_R1`, `P6_C1`, `P7_C2` (gap ports at the AD8317 pads and the R1/C1/C2 footprints, closed with ideal parts in post-processing; R2 no longer exists, 6 ports).
* SMA interior: engineering approximation of the Wurth 60312202114307 (STEP-based PTFE, pin, brass body), solder joints around the body (variant `solder_around`, open U notch 7.3 mm), bare copper (ENIG not modelled), solid via barrels. The label `USER_APPROVED_ENGINEERING_APPROXIMATION` in `verification.json` comes from the user's own pipeline (`build_ad8317_rf.py`) and the approvals recorded in that earlier project (connector internals, port position, PTFE rear nose decision, via model); no new approval was given in this session and none is needed for reuse of the pipeline.
* Adaptive solution at 1, 5, 10 GHz (delta S 0.02, up to 15 passes), interpolating sweep 1 MHz to 10 GHz with 1001 points.
* Pre-HPC audits: signal-continuity audit (ok, bound to the project hash), geometry validation, solder point probes, and for the connector joint:
  * pipeline ground-continuity audit (`audit_ground_continuity.py`, version for the 3313 stackup) on the submitted T1 model: 37 of 37 solder chains ok, nets ok, no signal body in the connector body net, gap summary identical to the earlier revisions `pcb_47f3688_v2` and `pcb_f25dc19` (copper-free band and clearance values equal);
  * full-width coverage (`scripts/audit_connector_solder.py`, 0.05 mm step along every segment, all probes of the pipeline swept): bottom sides, bottom rear U, top ground pads and the two top rear pieces are covered 100 percent, with one exception: the first sample of each bottom side segment (x = 133.60 mm, the very front edge of the board, where the B.Cu landing copper has not started) = 99.3 percent there; the top rear solder is split on purpose around the signal pin: gap 2.6 mm (y from -86.25 to -83.70 mm), no solder touches the signal pin (0 samples). Conclusion: no ground discontinuity; job 4432 stays.

## Crosstalk models (XT) and sources

* Models `noshield`, `shield_rf`, `noshield_y1`, `shield_rf_y1` (Y1 ceramic body 6.0 x 3.6 x 1.2 mm alumina eps_r 9.4 [?], 0.1 mm lid on GND posts at pads 2 and 4 [?]), all validated. The crystal-can variant was dropped on the user's decision (no shield over the crystal in the design); its AEDT projects are in a `models_dropped` folder of the local work folder.
* Layout facts, assumptions and method: see the report template (`report_template.tmpl`) and `scripts/postprocess.py`. T3/T4 source spectra are in `sources/`.
* Not yet implemented in the numbers: nothing is claimed about P_int until the results exist.

## AEDT crash record (local)

* AEDT 2026.1.4.1 crashed locally with an access violation at desktop.dll+0xBF225 three times (a union of 16 objects, and twice right after inserting the Q3D design or identifying nets in models with shield bodies; plus the user's own earlier crash of 2026-11-20). The coordinator compared the crash dumps: identical call stack in the main (user interface) thread message loop, a stale pointer, data independent, not a memory problem, already happening before these scripts existed (signature `bb5f85b6ca02`, tool `scripts/aedt_crash_compare.py`). It is therefore an AEDT defect and not a model problem; long or heavy calls may raise the chance.
* Mitigations in the scripts: no boolean union of many bodies (solder blocks only touch), project saves before heavy steps, step logs (`steps.log`, `steps_q3d.log`), stale locks removed only after checking that no AEDT process owns them, one retry from a clean folder, one AEDT session at a time, hung child processes of mine killed by process id. The Q3D design could not be built reliably for the shield models (crashed twice in the same place): dropped for the shield cases, fallback described above. A new crash: put the crash package in the Simulation tools folder and run `aedt_crash_compare.py` with the earlier ones.

## Checking progress (read-only)

* `job list /scheduler:<head node> /state:running,queued /user:<DOMAIN\user>` and `job view <id> /scheduler:<head node> /detailed` (PowerShell; Git Bash mangles `/all`).
* Solver log: `<run folder>/<project>.aedt.batchinfo/<project>-<job id>.log` (lines with `CONVERGE`, `Elapsed`, `Memory`); worker log `<run folder>/out/worker.log`.
* Licences: `lmutil lmstat -c 27001@<license host> -f elec_solve_hfss` and `-f anshpc`.

## Rerun of a failed job

* XT models: `hpc/submit_xt.ps1 -Submit -Lanes @{ R = @('<variant>:<hfss|q3d>', ...) } [-ParentJobIds <id>]` (reads the models from the local work folder, creates a new run folder). T1: `hpc/submit_t1.ps1 -Folder <T1 build folder> -Label <name> -Submit [-ParentJobIds <id>]`.
* A child of a failed or cancelled parent never starts: resubmit it with a live parent or without one when a seat is free.
* Memory failure on a 32 GB node: add `/requestednodes:<head node>` to the job submit arguments (large node).
* A file `skip_<variant>.flag` in the run folder makes the worker skip a variant of an already queued job.

## Tomorrow: one command

    python scripts/postprocess.py --results <folder that contains the run folders> --src sources --out <report folder>

Python 3.12 with numpy, scipy, matplotlib. It reads `XT_<variant>.s6p`, `Q3D_*_C.txt` and the T1 files `RF_7port.s6p`, computes P_int per harmonic and in total, the margin to P_min (AD8317 datasheet, with sources and pages in the report template), the interference-limited minimum power (0.1, 0.5, 1 dB), the same referred to J1 with the J1-to-chip loss of the matching T1 case (RFX-01), a pass or fail line for RFX-02 per case, the T1 comparison with the earlier revision and the shield effect, the plots and `REPORT.md`. Missing or failed results are marked PENDING and never replaced by other values. Tested on synthetic data only (`--demo`, and dummy T1 files).

## Report

First report (T1 complete, crosstalk without shield only): `report_run1/REPORT.md` and `REPORT.pdf`, generated by `scripts/postprocess.py`. Everything not yet solved is marked PENDING in it. When the missing files exist on the share, regenerate with

    python -I scripts/postprocess.py --results <folder that contains the run folders> --src sources --out report_run2 --pdf

(`--pdf` needs pandoc and Edge; the script says so when one is missing.) Fixes made to the post-processing during the first report: the low-frequency fallback now uses both lines with their own amplitudes, a guard for the unusable board-level T1 block, a data-quality (passivity, reciprocity, convergence) table, a summary section and per-harmonic S_min columns. Open model question: in `XT_noshield.s6p` the RFIN port does not drive the INHI node (see report 6.2.1).

## Open points

* All numbers: pending the cluster. HFSS accuracy for very weak coupling is not verified.
* West wall cutout of the shield is a user modification (1.0 mm); top holes, steel permeability and the tolerances of the drawing are not modelled.
* The T1 comparison with the earlier revision is approximate in one respect: the earlier model had two 100 ohm resistors, this one a single 50 ohm resistor; both are closed with the same ideal parts and detector model in the post-processing.
* Q3D for the shield cases not available (AEDT defect); report uses the labelled extrapolation.
* Repeat on the final layout.
