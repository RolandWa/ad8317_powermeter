# STATUS: RFIN / crystal coupling study (DRD section 13)

Last update: 2026-11-29 22:15 (all XT variants rebuilt after the RFIN fix and submitted). Paths are generic on purpose; the real server, share and user paths are in a local note outside the repository.
Nothing under `kicad/` was changed, nothing was committed.

## Jobs on the cluster (T8)

Rule used: at most two HFSS jobs active at a time (two lanes, each lane is one scheduler job that runs its items one after another, no parent links, nothing depends on a PC); the Q3D job takes no HFSS seat. A failed item is logged in `worker.log` and the next item still runs.

**STATE 2026-11-29 22:15: all earlier XT and Q3D results are WITHDRAWN** (jobs 4433, 4438, 4440, 4441, 4442): the XT models had no copper between the J1 pad and the R1/C1 track (Known defect 3), so the RFIN port was floating. The results and their run folders on the share were deleted; no file from them may be used in a report. The T1 results (4432, 4437, 4439) are valid (connected J1-to-INHI path) and stay.

**No result of the runs below is valid until the check of the first S-parameter files has been done** (moved to the morning by the user's decision): for `XT_noshield.s6p` and `XT_shield_rf.s6p` look at the diagonal S_ii and |S43|: a connected RFIN path gives |S43| of about -6 dB at low frequency and |S44| well below -10 dB; a floating port gives |S44| = 0 dB and |S4x| below -60 dB. Only then go into the report.

Board state of the rebuilt models: KiCad PCB file as of 2026-11-29 21:29 (after the `gr_line` to `segment` fix), SHA-256 `bf675d9ebbb84ec2ea1d20444b253ea63724d2ff4f11082fb43be7292567aa48`, frozen copy `inputs/ad8317_powermeter.kicad_pcb` of the new work folder. It is the commit defcc25 plus uncommitted edits: the J1-In graphic line is now a real segment, U1 pad 9 is net GND (before: no net, the translator had dropped it, now it is in the model), a GND via near the crystal moved from (168.4, 74.1) to (168.425, 73.525), and a few B.Cu routes of UART_TX and JTAG_TCK changed (26 segments/vias removed, 23 added, none on the RF input or the crystal lines). Models route: full re-export (KiCad `pcb export odb --compression tgz`, AEDT ODB++ import `scripts/import_odb_xt.py`, then the unchanged `build_xt.py` prepare, export, finish), not a patch of the old models. The layout facts of the earlier text (crystal Y1 at (162.7, 74.2), shield J6 at (150.1, 84.57)) are unchanged.

| Job id | Task and variant | Node | Cores | Memory | Submitted | Expected finish | Result file (run folder on the share) |
|---|---|---|---|---|---|---|---|
| 4432 | T1, no shield (earlier board, committed PCB), design `RF_7port`, cut-out x to 154 mm, 1 MHz to 10 GHz | compute node 1 | 12 | 16.6 GB peak seen | 27.11. 23:21 | FINISHED OK (converged in 4 passes), valid | `<run>_T1_noshield/RF_7port.s6p` |
| 4437 | T1 with shield J6, cut-out x to 157.5 mm | compute node | 12 | about 20 GB | 28.11. 00:32 | FINISHED OK (4 passes), valid | `<run>_T1_shield/RF_7port.s6p` |
| 4439 | T1 no shield, cut-out x to 157.5 mm | compute node | 12 | about 20 GB | 28.11. 00:37 | FINISHED OK (4 passes), valid | `<run>_T1_noshield_x157/RF_7port.s6p` |
| 4443 | XT lane N: `noshield` HFSS, then `noshield_y1` HFSS (Y1 body with lid); rebuilt models, audited | head node (36 slots, 256 GB) | 12 | about 6 to 7 GB | 29.11. 22:06 | `noshield` about 23:30, `noshield_y1` about 00:50 (30.11.); about 80 min per variant at the pace of the 20:00 runs | `1129_2204_N/out/XT_noshield.s6p`, `XT_noshield_y1.s6p`, `*_convergence.txt`, `worker.log` |
| 4444 | XT lane S: `shield_rf` HFSS (corrected can), then `shield_rf_y1` HFSS; rebuilt models, audited | head node | 12 | about 6 to 7 GB | 29.11. 22:08 | `shield_rf` about 23:30, `shield_rf_y1` about 00:50 (30.11.) | `1129_2204_S/out/XT_shield_rf.s6p`, `XT_shield_rf_y1.s6p`, `*_convergence.txt`, `worker.log` |
| 4447 | Q3D, no shield, from the re-exported board (design `Q3D` built through a STEP export/import, 61 nets, capacitance only; validation true with 0 messages, continuity probe ok); one item `noshield:q3d`, no parent, `-NoHfssSeat` | head node, 12 cores | 12 | 4.3 GB at the mesh | 30.11. 09:51 | **FAILED 09:58, DROPPED** (time box 09:50 to 10:50, one attempt): Q3D initial surface mesh failed after 3 min 22 s (`Classic stitch methods failed`, `Initial Surface mesh generation failed. Automatic fallback is not supported for surface meshes`); no `Q3D_noshield_C.txt` | solver log `1130_0951_Q/models/noshield/XT_noshield.aedt.batchinfo/XT_noshield-4447.log` |
| 4451 | Q3D, no shield, THIRD construction (30.11.): copy/paste route in graphical AEDT from the interactive session (244 of 244 bodies), overlaps cut out, 61 nets, ground net 122 bodies, capacitance only; validation true with 0 messages, q3d_nets json valid:true, position probe of the Q3D design ok (RFIN body f_cu_L27 continuous from P4 to R1 pad 1 and C1 pad 1, INHI body f_cu_L31 = C1 pad 2); single job, no parent, `-NoHfssSeat` | compute node 1, 12 cores | 12 | 0.7 GB at the mesh | 30.11. 15:10 | FINISHED OK 15:42 (worker fails=0): mesh Phi 63333 triangles, converged in 3 passes (delta 0.38 %), solve 7 min, export ok; the job needed 20 more minutes after the solve to save the project on the share before the export ran | `1130_1509_Q/out/Q3D_noshield_C.txt`, `Q3D_noshield_export.json`, `worker.log`; solver log `1130_1509_Q/models/noshield/XT_noshield.aedt.batchinfo/XT_noshield-4451.log` |

Run folders are under the same share folder as the earlier ones. Solver logs: `models/<variant>/XT_<variant>.aedt.batchinfo/XT_<variant>-<job id>.log`. The y1 items of both lanes were staged with a `skip_<variant>.flag` file until their audits had passed (22:10); the flags were then removed, so the y1 items run unattended behind the first item of their lane.

Audits before the submission (29.11. 22:00 to 22:10, local copies, results stored next to the models in the work folder, models unchanged afterwards): for all four variants `probe_rfin_path.py` (one copper body from the P4 port point at x = 143.2 mm along y = 84.96 to the R1 pad 1, the C1 pad 1 and the track; C1 pad 2 and the INHI pad are the same body; R1 pad 2 is GND): continuous, no gap (before the fix: gap 143.95 to 144.85 mm); `audit_xt.py` (ports on In1 copper, shield solder on GND copper): ok; for `shield_rf` and `shield_rf_y1` the shield audit `audit_shield_model.py`: 260 of 260 feet on solder, 270 of 270 notch samples open. Build reports valid, no lock files, SHA-256 of the staged copies equal to the local models.

Withdrawn jobs and their reasons (history): 4433 (XT no shield, converged but wrong, floating RFIN port; its Q3D step had failed on the command line), 4438 (cancelled, blocked behind the failed 4433), 4440, 4441 and 4442 (XT variants and Q3D no shield, started 29.11. 20:03 to 21:22, cancelled and deleted after the RFIN defect was found), and earlier 4434, 4435, 4436 (cancelled before any solve: shield built with a wrong outline).

Known defect 1, found 27.11. 23:31: the Q3D step of job 4433 failed on both batch syntaxes ('-machinelist numcores= requires -auto'); the worker was corrected (`-auto NumDistributedVariations=1`; the worker of the new run folders has it). The retry target `Q3D:Setup1` of the worker is wrong (only `Q3D:Nominal:Setup1` is valid).

Known defect 2, found 29.11. 20:06, corrected locally: the Q3D design of the no-shield model had intersecting solids (via barrels and J1 pins against the dielectric blocks and the inner fills), a net handling error of `build_q3d.py` (`objects_from_nets` returns a dict) and a setup with DC and AC R/L enabled. Fixed in `scripts/build_q3d.py` and the new `scripts/build_q3d_steps.py` (vias and pins cut out of dielectrics and fills; ground net = largest net; setup capacitance only). Validation of the earlier Q3D design: true, 0 messages. Details in AGENT_NOTES 10.

Known defect 3, found 29.11. 21:25, FIXED in the rebuilt models: the J1-In F.Cu path of the PCB contained a KiCad graphic line with a net (143.845 to 144.915 mm, y = 84.96, 0.15 mm); the ODB++ export dropped it, leaving a 0.9 mm gap between the J1 pad body (with port P4) and the track body (R1 pad 1, C1 pad 1), so P4 floated (|S44| = 0 dB, Zin of 0.5 pF, |S4x| below -60 dB). The line is now a real track in the PCB and the continuity probe of every rebuilt variant passes. The earlier XT and Q3D results were withdrawn.

AEDT crash 29.11. 21:00 (package `AEDT_crash_2.zip`, signature `bb5f85b6ca02`, same known bug, 4th crash of this signature): in the Q3D build session right after net identification (reading and assigning the nets). Mitigation used in the rebuild: Q3D design built in four short sessions (`build_q3d_steps.py` steps 1 to 4, each with a step log and one retry from the saved project). The rebuild of the XT models and the audits (about 20 AEDT sessions on 29.11. 21:45 to 22:10) ran without a crash. The Q3D design of the rebuilt model was built without a crash in the evening of 29.11. (about 10 sessions), but the first route failed:

Q3D build, 29.11. evening: `copy_solid_bodies_from` (copy/paste of the HFSS bodies into the new design Q3D) failed with the gRPC error `Paste` ("command execution error") for EVERY body, also for single bodies, in two sessions, and the same test on an OLD model (that had worked at 20:17) failed too, so it is not the model but the AEDT session (probably the clipboard, which the call uses; `Get-Clipboard` returned nothing in the non-interactive shell). Workaround that worked: export the bodies as one STEP file from the XT design (`build_q3d_steps.py --step 10`), import it into the new design Q3D (`--step 11`, names kept, 244 solids, materials re-assigned by name, vias and J1 pins cut out of dielectrics and fills), then `--step 2` auto net identification, `--step 3` read nets, `--step 4` ground net + capacitance-only setup + validation, `--step 5` delete the air object that came with the import (`XT_Air`, no material) and validate: valid true, 0 messages. Q3D probe (`probe_rfin_path.py --design Q3D`): RFIN body f_cu_L27 continuous from P4 to R1 pad 1 and C1 pad 1, C1 pad 2 = INHI body f_cu_L31.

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

Report built from the rebuilt XT results (four variants) and the T1 results: `report_run3/REPORT.md` and `REPORT.pdf` (run2 = before the Q3D result) (section 0 = answers, 0.4 = withdrawn earlier results). Regenerate with

    python -I scripts/postprocess.py --results <folder that contains the valid run folders> --src sources --out report_run3 --pdf

(`--pdf` needs pandoc and Edge; the script says so when one is missing.) `postprocess.py` checks passivity, reciprocity, convergence, the RFIN continuity and the port mapping of every file and prints them in report section 6.2.1. Q3D (8 to 100 MHz) is not available: the report uses the labelled extrapolation.

## Open points

* All numbers: pending the cluster. HFSS accuracy for very weak coupling is not verified.
* West wall cutout of the shield is a user modification (1.0 mm); top holes, steel permeability and the tolerances of the drawing are not modelled.
* The T1 comparison with the earlier revision is approximate in one respect: the earlier model had two 100 ohm resistors, this one a single 50 ohm resistor; both are closed with the same ideal parts and detector model in the post-processing.
* Q3D for the shield cases not available (AEDT defect); report uses the labelled extrapolation.
* Repeat on the final layout.


## Q3D cross-check of the no-shield model: first two constructions failed, third FINISHED (job 4451); history of 30.11. 10:05:

One time-boxed attempt (user decision, 60 min from 09:50) after the failed copy/paste route of the evening: model validated and submitted as job 4447, the solver started (log written) but the Q3D initial surface mesh failed (see the job table). No Q3D result exists for the re-exported board; the report keeps the labelled extrapolation (|S31| proportional to f below 100 MHz) for the 8 to 100 MHz range. A later attempt should (1) first restore a working clipboard in the AEDT session (run the build from the interactive desktop session, not from a non-interactive shell) so that the copy/paste route of `build_q3d.py` can be used, because that route gave a mesh that the solver accepted on the earlier export, (2) if the STEP route is used again, heal the imported geometry or open the design once in the GUI and check Mesh > View Mesh Feedback (the log warns that model resolution changed objects or contacts), and (3) run a 2-minute Q3D smoke solve on a coarse setup before any long run. Local build files (outside the repository): `q3d_build/noshield/` of the new work folder.

Third attempt (30.11. 14:29): the clipboard error was the non-interactive session; graphical AEDT from the interactive desktop session restored the copy/paste route and the solver accepted the mesh. AEDT crashed once (15:01, `AEDT_crash_3.zip`, same signature, 5th package) in a read-only continuity probe that reads all net members; the probe was repeated with `--positions-only` on a fresh copy without a crash. Details in AGENT_NOTES 16.

Result of job 4451 (30.11. 15:42): `1130_1509_Q/out/Q3D_noshield_C.txt` (60 x 60 Maxwell matrix, fF, 61 nets minus ground; the nets carry body names). Nets of interest in this model: OSC_IN = f_cu_L1, OSC_OUT = f_cu_L5, INHI = f_cu_L31, INLO = f_cu_L37, RFIN = f_cu_L27 (also in `q3d_nets_XT_noshield.json` in the model folder of the run). Values read: C(RFIN,INHI) = -9.7e-5 fF, C(OSC_IN,INHI) = -1.4e-8 fF, C(OSC_OUT,INHI) = -1.6e-8 fF, C(OSC_IN,RFIN) = -7e-9 fF: these are far below any physical accuracy of the solver (1e-8 fF = 1e-23 F) and must not be read as numbers; they only say that the quasi-static capacitive coupling between the crystal lines and the INHI/RFIN nets is negligible in this geometry. Net names differ from the earlier Q3D run (new body numbering), so the parser of the report must take them from the q3d_nets json.
