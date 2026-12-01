"""Read-only probe of the RFIN copper path in a built XT model (run on a COPY, one short AEDT session, never saves).

Question (2026-11-29): the solved XT_noshield.s6p shows the RFIN port P4 floating (|S44| = 0 dB, Zin about 0.5 pF, |S43| -116 dB). Is the F.Cu path
J1 pad -> graphic line -> track -> R1 pad 1 / C1 pad 1 one connected copper body in the model, and where does it break?
Prints, for points along y = 84.96 (and the R1 / C1 pads), the copper bodies found at F.Cu mid height, and the members of the
net of each body when a Q3D design exists.
Usage: python probe_rfin_path.py --project <XT_variant.aedt copy> [--design XT|Q3D] [--out <json>]
"""
import argparse
import json
from pathlib import Path

FCU_MID = 1.5567
PTS = {f"x{143.0 + 0.1 * i:.1f}": (143.0 + 0.1 * i, 84.96) for i in range(0, 25)}
PTS.update({"R1_pad1": (145.8, 84.99), "R1_pad2": (145.8, 86.01), "C1_pad1": (147.055, 85.59), "C1_pad2": (148.015, 85.59),
            "trk_146.0": (146.0, 84.96), "INHI_pad": (149.575, 85.385), "P4": (143.2, 84.96)})


def main(project, design, out, positions_only=False):
    from ansys.aedt.core import Hfss, Q3d
    cls = Q3d if design.upper().startswith("Q3D") else Hfss
    app = cls(project=str(project), design=design, version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    res = {"project": Path(project).name, "design": design, "points": {}}
    try:
        m = app.modeler
        for k, (x, y) in PTS.items():
            names = [n for n in m.get_bodynames_from_position([x, -y, FCU_MID], include_non_model=False) if m[n].material_name.lower() == "copper"]
            res["points"][k] = names
            print(k, (x, y), names, flush=True)
        if hasattr(app, "net_names") and not positions_only:
            seen = {n for v in res["points"].values() for n in v}
            res["nets_of_bodies"] = {}
            for net in app.net_names:
                got = app.objects_from_nets(net)       # pyaedt 1.3 returns a dict {net: [objects]}
                members = list(got.get(net, [])) if isinstance(got, dict) else list(got)
                hit = sorted(set(members) & seen)
                if hit:
                    res["nets_of_bodies"][net] = {"n_members": len(members), "probed_bodies_in_net": hit}
                    print("net", net, len(members), hit, flush=True)
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)
    # verdict: one copper body from the P4 port point along the whole trace to the R1 pad 1 and the C1 pad 1; C1 pad 2 = INHI pad body, R1 pad 2 = GND body
    pts = res["points"]
    trace = [v for k, v in pts.items() if k.startswith("x")]
    body = pts["P4"][0] if pts["P4"] else None
    rfin_ok = bool(body) and all(v == [body] for v in trace) and pts["R1_pad1"] == [body] and pts["C1_pad1"] == [body] and pts["trk_146.0"] == [body]
    chip_ok = bool(pts["C1_pad2"]) and pts["C1_pad2"] == pts["INHI_pad"] and pts["C1_pad2"] != [body]
    res["verdict"] = {"rfin_body": body, "continuous_P4_to_R1_C1": rfin_ok, "C1_pad2_is_INHI_body": chip_ok,
                      "R1_pad2_body": pts["R1_pad2"], "gaps_x": [k for k, v in pts.items() if k.startswith("x") and v != ([body] if body else None)]}
    res["ok"] = bool(rfin_ok and chip_ok)
    print("VERDICT", json.dumps(res["verdict"]), "ok" if res["ok"] else "FAIL", flush=True)
    if out:
        Path(out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--design", default="XT")
    ap.add_argument("--out", default="")
    ap.add_argument("--positions-only", action="store_true", help="skip the read of all net members (the heavy call; AEDT crashed there on 2026-11-30)")
    a = ap.parse_args()
    main(a.project, a.design, a.out, a.positions_only)
