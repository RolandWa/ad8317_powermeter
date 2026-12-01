"""Build the Q3D design of a built XT model in SHORT SEPARATE AEDT sessions (AGENT_NOTES 11: AEDT 2026.1.4 crashed, signature bb5f85b6ca02, when net
identification, reading the nets and assigning them happened in one session).

Usage:  python -B build_q3d_steps.py --project <XT_variant.aedt> --step 1|2|3|4     (Python 3.12 + pyaedt 1.3, AEDT 2026.1; run the steps one after another,
        retry a crashed step once from the saved project; run with -B, not -I, only because nothing here imports a helper)
  1  insert design Q3D, copy the bodies, cut vias and J1 pins out of dielectrics and fills (no overlaps), save
  2  auto_identify_nets, save
  3  read the members of every net into <project folder>/net_members.json (no change to the project)
  4  Ground net = the largest net (planes and vias), capacitance-only setup Setup1, validation with the message list,
     <project folder>/q3d_nets_<project>.json (net map of the nets of interest, valid flag, messages)
Local build only. Status: used 2026-11-29 for the rebuild after the RFIN fix.
"""
import argparse
import json
import time
from pathlib import Path

NON_GRAPHICAL = True      # --gui sets it False: the copy/paste of step 1 needs the clipboard of the interactive desktop session (AGENT_NOTES 14)
FCU_MID = 1.5567
PROBES = {"OSC_IN": (159.5, 80.0), "OSC_OUT": (159.0, 80.0), "INHI": (149.575, 85.385), "INLO": (149.575, 83.47), "RFIN": (143.2, 84.96),
          "GND_J6": (143.85, 79.4), "GND_Y1": (164.9, 75.4)}


def make_step(out):
    def step(msg):
        line = time.strftime("%H:%M:%S ") + msg
        print(line, flush=True)
        with open(Path(out) / "steps_q3d.log", "a") as fh:
            fh.write(line + chr(10))
    return step


def main(project, n):
    from ansys.aedt.core import Hfss, Q3d
    project = Path(project)
    out = project.parent
    step = make_step(out)
    step(f"step {n}: open")
    if n == 10:       # STEP route, part A: export the bodies of the XT design (no clipboard; copy/paste failed on 2026-11-29 evening)
        app = Hfss(project=str(project), design="XT", version="2026.1", non_graphical=NON_GRAPHICAL, new_desktop=True, close_on_exit=True)
        try:
            names = [x for x in app.modeler.solid_names if not x.startswith("Shield_") and x != "XT_Air"]
            mats = {x: app.modeler[x].material_name for x in names}
            (out / "body_materials.json").write_text(json.dumps(mats))
            ok = app.export_3d_model("xt_bodies", str(out), ".step", assignment=None, object_list=names) if False else app.modeler.oeditor.Export(
                ["NAME:ExportParameters", "AllowRegionDependentPartSelectionForPMLCreation:=", True, "AllowRegionSelectionForPMLCreation:=", True,
                 "Selections:=", names, "File Name:=", str(out / "xt_bodies.step").replace("\\", "/"), "Major Version:=", -1, "Minor Version:=", -1])
            step(f"10 done: exported {len(names)} bodies, STEP exists: {(out / 'xt_bodies.step').exists()}")
        finally:
            app.release_desktop(close_projects=True, close_desktop=True)
        return
    if n == 11:       # STEP route, part B: new design Q3D, import, materials, overlap removal
        app = Hfss(project=str(project), design="XT", version="2026.1", non_graphical=NON_GRAPHICAL, new_desktop=True, close_on_exit=True)
        try:
            if "Q3D" in app.design_list:
                raise RuntimeError("design Q3D exists already: work on a fresh copy of the XT model")
            q = Q3d(project=str(project), design="Q3D", version="2026.1", non_graphical=NON_GRAPHICAL, new_desktop=False)
            q.modeler.model_units = "mm"
            q.save_project()
            step("importing STEP")
            if not q.modeler.import_3d_cad(str(out / "xt_bodies.step"), healing=False, create_group=False):
                raise RuntimeError("STEP import failed")
            q.save_project()
            mats = json.loads((out / "body_materials.json").read_text())
            have = set(q.modeler.solid_names)
            missing = [x for x in mats if x not in have]
            step(f"imported {len(have)} solids, bodies of the XT design missing by name: {len(missing)} {missing[:10]}")
            for x, m in mats.items():
                if x in have:
                    q.modeler[x].material_name = m
            q.save_project()
            names = list(q.modeler.solid_names)
            blanks = [x for x in names if x.startswith("dielectric_") or x.endswith("_cu_t_fill")]
            tools = [x for x in names if x.startswith("via_") or x.startswith("J1_2")]
            step(f"overlap removal: {len(tools)} tools, {len(blanks)} blanks")
            for b in blanks:
                step(f"subtract tools from {b}")
                if not q.modeler.subtract([b], tools, keep_originals=True):
                    raise RuntimeError("subtract failed for " + b)
                q.save_project()
            step("11 done")
        finally:
            app.release_desktop(close_projects=True, close_desktop=True)
        return
    if n == 1:
        app = Hfss(project=str(project), design="XT", version="2026.1", non_graphical=NON_GRAPHICAL, new_desktop=True, close_on_exit=True)
        try:
            if "Q3D" in app.design_list:
                raise RuntimeError("design Q3D exists already: work on a fresh copy of the XT model")
            step("inserting Q3D design")
            q = Q3d(project=str(project), design="Q3D", version="2026.1", non_graphical=NON_GRAPHICAL, new_desktop=False)
            q.modeler.model_units = "mm"
            q.save_project()
            shield = [x for x in app.modeler.object_names if x.startswith("Shield_")]
            others = [x for x in app.modeler.solid_names if x not in shield]
            # copy in chunks; a chunk that fails is retried body by body and the failing bodies are listed (a paste error of the whole
            # set was seen on 2026-11-29 with the re-exported board, the same call had worked on the earlier export)
            failed = []
            for i in range(0, len(others), 25):
                chunk = others[i:i + 25]
                try:
                    ok = q.copy_solid_bodies_from(app, assignment=chunk, no_vacuum=True, no_pec=True)
                except Exception as error:
                    ok = False
                    step(f"chunk {i // 25} failed: {str(error)[:80]}")
                if not ok:
                    for name in chunk:
                        try:
                            if not q.copy_solid_bodies_from(app, assignment=[name], no_vacuum=True, no_pec=True):
                                failed.append(name)
                        except Exception:
                            failed.append(name)
                    step(f"chunk {i // 25} retried singly, failed bodies so far: {failed}")
                q.save_project()
            (out / "q3d_copy_failed.json").write_text(json.dumps(failed))
            step(f"PCB bodies copied ({len(others) - len(failed)} of {len(others)}); not copied: {failed}")
            for k, name in enumerate(shield):
                if not q.copy_solid_bodies_from(app, assignment=[name], no_vacuum=True, no_pec=True):
                    raise RuntimeError("copy of " + name + " failed")
                if k % 5 == 4:
                    q.save_project()
            q.save_project()
            names = list(q.modeler.solid_names)
            blanks = [x for x in names if x.startswith("dielectric_") or x.endswith("_cu_t_fill")]
            tools = [x for x in names if x.startswith("via_") or x.startswith("J1_2")]
            step(f"overlap removal: {len(tools)} tools, {len(blanks)} blanks")
            for b in blanks:
                step(f"subtract tools from {b}")
                if not q.modeler.subtract([b], tools, keep_originals=True):
                    raise RuntimeError("subtract failed for " + b)
                q.save_project()
            step("1 done")
        finally:
            app.release_desktop(close_projects=True, close_desktop=True)
        return
    q = Q3d(project=str(project), design="Q3D", version="2026.1", non_graphical=NON_GRAPHICAL, new_desktop=True, close_on_exit=True)
    try:
        if n == 2:
            q.auto_identify_nets()
            q.save_project()
            step(f"2 done: {len(q.net_names)} nets")
        elif n == 3:
            members = {}
            for name in q.net_names:
                got = q.objects_from_nets(name)          # pyaedt 1.3: dict {net: [objects]}
                members[name] = list(got.get(name, [])) if isinstance(got, dict) else list(got)
            copper = [o.name for o in q.modeler.solid_objects if o.material_name.lower() in ("copper", "shield_nisilver")]
            (out / "net_members.json").write_text(json.dumps({"nets": members, "copper": copper}))
            step(f"3 done: members of {len(members)} nets written")
        elif n == 5:      # after the STEP route: delete the air object that came with the import (no material, not part of a Q3D model), validate again
            if "XT_Air" in q.modeler.object_names:
                q.modeler.delete("XT_Air")
                step("XT_Air deleted")
            q.save_project()
            valid = q.validate_simple()
            msgs = [str(m) for m in q.odesktop.GetMessages(q.project_name, q.design_name, 0)]
            p_json = out / f"q3d_nets_{project.stem}.json"
            rep = json.loads(p_json.read_text())
            rep.update({"valid": bool(valid), "n_messages": len(msgs), "first_error_messages": [m[:240] for m in msgs if "[error]" in m][:10],
                        "n_intersect": sum("intersect" in m for m in msgs), "n_touching": sum("touching" in m for m in msgs)})
            p_json.write_text(json.dumps(rep, indent=1))
            step(f"5 done: valid={valid} messages={len(msgs)}")
        elif n == 4:
            d = json.loads((out / "net_members.json").read_text())
            nets, copper = d["nets"], d["copper"]
            in_net = {b for v in nets.values() for b in v}
            unassigned = [x for x in copper if x not in in_net]
            gnd_src = max(nets, key=lambda k: len(nets[k]))
            step(f"ground net source {gnd_src} with {len(nets[gnd_src])} bodies; copper bodies in no net: {len(unassigned)}")
            for b in list(q.boundaries):
                if b.name == gnd_src:
                    b.delete()
            q.assign_net(nets[gnd_src] + unassigned, "GND", net_type="Ground")
            nets["GND"] = nets.pop(gnd_src) + unassigned
            q.save_project()
            step("GND assigned and saved")
            mapping = {}
            for label, (x, y) in PROBES.items():
                names = [x_ for x_ in q.modeler.get_bodynames_from_position([x, -y, FCU_MID], include_non_model=False)
                         if q.modeler[x_].material_name.lower() == "copper"]
                mapping[label] = {"bodies": names, "nets": [k for k, v in nets.items() if any(b in v for b in names)]}
            setup = q.create_setup("Setup1")
            setup.props["AdaptiveFreq"] = "100MHz"
            setup.update()
            setup.dc_enabled = False
            setup.ac_rl_enabled = False
            setup.capacitance_enabled = True
            q.save_project()
            step("setup Setup1 (capacitance only) saved")
            valid = q.validate_simple()
            msgs = [str(m) for m in q.odesktop.GetMessages(q.project_name, q.design_name, 0)]
            rep = {"project": project.name, "n_nets": len(nets), "n_ground_bodies": len(nets["GND"]), "mapping": mapping, "setup": "Setup1",
                   "valid": bool(valid), "note": "capacitance only: DC and AC R/L disabled in Setup1", "n_messages": len(msgs),
                   "n_intersect": sum("intersect" in m for m in msgs), "n_touching": sum("touching" in m for m in msgs),
                   "first_error_messages": [m[:240] for m in msgs if "[error]" in m][:10],
                   "rfin_net_member_sample": next((v[:40] for k, v in nets.items() if any(b in v for b in mapping["RFIN"]["bodies"])), []),
                   "inhi_net_member_sample": next((v[:40] for k, v in nets.items() if any(b in v for b in mapping["INHI"]["bodies"])), [])}
            (out / f"q3d_nets_{project.stem}.json").write_text(json.dumps(rep, indent=1))
            step(f"4 done: valid={valid} intersect={rep['n_intersect']} touching={rep['n_touching']}")
    finally:
        q.release_desktop(close_projects=True, close_desktop=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--step", type=int, required=True, choices=[1, 2, 3, 4, 5, 10, 11])
    ap.add_argument("--gui", action="store_true", help="graphical AEDT in the interactive desktop session (a window appears; do not touch it)")
    a = ap.parse_args()
    NON_GRAPHICAL = not a.gui
    main(a.project, a.step)
