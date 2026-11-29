"""Add a Q3D Extractor design (quasi-static capacitance, 8..100 MHz stitch) to a built HFSS model project.

The conductors and dielectrics of HFSS design 'XT' are copied to a new design 'Q3D' in the same project, nets are identified from
conductor contact, the nets of interest are named by probing known positions, and a capacitance-only setup is created.
Usage:  python build_q3d.py --project <XT_variant.aedt> --out <dir>      (Python 3.12 + pyaedt 1.3, AEDT 2026.1; local build, no solve)
Output: net map JSON <out>/q3d_nets_<project>.json
Status: untested until the first HPC result exists. Quasi-static means: capacitive coupling only; mutual inductance is NOT included.
"""
import argparse
import json
from pathlib import Path

# probe points (KiCad mm, y positive) on copper that belongs to each net of interest; z is the F.Cu mid height
FCU_MID = 1.5567
PROBES = {
    "OSC_IN": (159.5, 80.0),       # OSC_IN trace (vertical run at x = 159.5)
    "OSC_OUT": (159.0, 80.0),      # OSC_OUT trace (vertical run at x = 159.0)
    "INHI": (149.575, 85.385),     # AD8317 INHI pad
    "INLO": (149.575, 83.47),      # AD8317 INLO pad
    "RFIN": (143.2, 84.96),        # J1-In trace at the RFIN port
    "GND_J6": (143.85, 79.4),      # J6 shield pad (GND)
    "GND_Y1": (164.9, 75.4),       # Y1 pad 2 (GND lid)
}


def step(out, msg):
    """Timestamped, flushed step log so that the place of an AEDT crash is visible afterwards."""
    import time
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(Path(out) / "steps_q3d.log", "a") as fh:
        fh.write(line + chr(10))


def remove_overlaps(q, out):
    """Q3D refuses intersecting solids (HFSS accepts them): the via barrels and the J1 connector pins overlap the dielectric blocks and the
    copper fills of the inner layers. Cut every such conductor out of the dielectric / fill bodies it overlaps (tools are kept, one blank at a
    time and a save in between, no union of many bodies). Found on the cluster 2026-11-29: 134 conductors x 5 bodies, error 'Parts X and Y intersect'."""
    names = list(q.modeler.solid_names)
    blanks = [n for n in names if n.startswith("dielectric_") or n.endswith("_cu_t_fill")]
    tools = [n for n in names if n.startswith("via_") or n.startswith("J1_2")]
    step(out, f"overlap removal: {len(tools)} tools, {len(blanks)} blanks")
    for b in blanks:
        step(out, f"subtract tools from {b}")
        if not q.modeler.subtract([b], tools, keep_originals=True):
            raise RuntimeError("subtract failed for " + b)
        q.save_project()
    step(out, "overlap removal done")


def main(project, out, rebuild=False):
    from ansys.aedt.core import Hfss, Q3d
    project = Path(project)
    out = Path(out)
    hf = Hfss(project=str(project), design="XT", version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    try:
        hf.save_project()
        if rebuild and "Q3D" in hf.design_list:
            hf.oproject.DeleteDesign("Q3D")
            hf.save_project()
            step(out, "old Q3D design deleted")
        step(out, "HFSS saved; inserting Q3D design")
        q = Q3d(project=str(project), design="Q3D", version="2026.1", non_graphical=True, new_desktop=False)
        q.modeler.model_units = "mm"
        q.save_project()
        step(out, "Q3D design inserted and saved")
        # copy in two batches (PCB bodies, then shield bodies one by one) and save in between: AEDT 2026.1.4 crashed (access violation in
        # desktop.dll) right after the Q3D insertion for the model with the crystal can when everything was copied at once
        shield = [n for n in hf.modeler.object_names if n.startswith("Shield_")]
        others = [n for n in hf.modeler.solid_names if n not in shield]
        if not q.copy_solid_bodies_from(hf, assignment=others, no_vacuum=True, no_pec=True):
            raise RuntimeError("copy of solid bodies to Q3D failed")
        q.save_project()
        step(out, f"PCB bodies copied ({len(others)})")
        for k, name in enumerate(shield):
            if not q.copy_solid_bodies_from(hf, assignment=[name], no_vacuum=True, no_pec=True):
                raise RuntimeError("copy of " + name + " failed")
            if k % 5 == 4:
                q.save_project()
        q.save_project()
        step(out, f"shield bodies copied ({len(shield)})")
        remove_overlaps(q, out)
        q.auto_identify_nets()
        step(out, "nets identified")
        # pyaedt 1.3: objects_from_nets returns a dict {net: [objects]}, not a list. Iterating that dict gave the NET NAMES, so every copper
        # body counted as "not in a net" and was put into the extra net GND as well (validation: 'Object X in Net A and object X in Net GND are touching').
        nets = {}
        for n in q.net_names:
            got = q.objects_from_nets(n)
            nets[n] = list(got.get(n, [])) if isinstance(got, dict) else list(got)
        in_net = {b for objs in nets.values() for b in objs}
        copper = [o.name for o in q.modeler.solid_objects if o.material_name.lower() in ("copper", "shield_nisilver")]
        unassigned = [n for n in copper if n not in in_net]
        # conductors that auto identification left out are the grounded planes, pours, vias and (soldered) shield: one Ground net
        if unassigned:
            q.assign_net(unassigned, "GND", net_type="Ground")
        mapping = {}
        for label, (x, y) in PROBES.items():
            names = [n for n in q.modeler.get_bodynames_from_position([x, -y, FCU_MID], include_non_model=False)
                     if q.modeler[n].material_name.lower() == "copper"]
            mapping[label] = {"bodies": names, "nets": [n for n, objs in nets.items() if any(b in objs for b in names)] or (["GND"] if any(b in unassigned for b in names) else [])}
        setup = q.create_setup("Setup1")
        report = {"project": project.name, "n_nets": len(nets), "n_ground_bodies": len(unassigned), "ground_bodies_sample": unassigned[:12], "mapping": mapping, "setup": setup.name if setup else None}
        # capacitance only matters here; DC/AC R-L need sources and sinks that this study does not define, so they are left at defaults
        report["note"] = "no sources/sinks: only the capacitance matrix is used"
        setup.props["AdaptiveFreq"] = "100MHz"
        setup.update()
        q.save_project()
        valid = q.validate_simple()
        report["valid"] = bool(valid)
        try:
            msgs = [str(m) for m in q.odesktop.GetMessages(q.project_name, q.design_name, 0)]
            report["n_messages"] = len(msgs)
            report["n_intersect"] = sum("intersect" in m for m in msgs)
            report["n_touching"] = sum("touching" in m for m in msgs)
            report["first_error_messages"] = [m[:240] for m in msgs if "[error]" in m][:10]
        except Exception as error:      # message read is a diagnostic only
            report["message_read_error"] = str(error)
        report["rfin_net_members_probe"] = {k: len(v) for k, v in nets.items() if any(b in v for b in mapping["RFIN"]["bodies"])}
        report["rfin_net_member_sample"] = next((v[:40] for k, v in nets.items() if any(b in v for b in mapping["RFIN"]["bodies"])), [])
        report["inhi_net_member_sample"] = next((v[:40] for k, v in nets.items() if any(b in v for b in mapping["INHI"]["bodies"])), [])
        (out / f"q3d_nets_{project.stem}.json").write_text(json.dumps(report, indent=1))
        print(json.dumps(report, indent=1)[:3000])
    finally:
        hf.release_desktop(close_projects=True, close_desktop=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rebuild", action="store_true", help="delete an existing design Q3D first (work on a COPY of the model)")
    a = ap.parse_args()
    main(a.project, a.out, a.rebuild)
