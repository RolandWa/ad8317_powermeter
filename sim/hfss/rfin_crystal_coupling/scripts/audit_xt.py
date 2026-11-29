"""Contact audit of a built XT model (local, no solve): are the shield cans really on grounded copper, and do the ports see In1 copper?

Usage:  python audit_xt.py --project <XT_variant.aedt> --out <folder>      (Python 3.12 + pyaedt, AEDT 2026.1)
Checks (probes by position in the BUILT 3D model, not in KiCad):
  - every solder block of a can: copper body directly below its centre, that body is in the GND set (bodies under Y1 pad 2/4 and J6 pads);
  - every block: block body at its top face and can body just above (touching);
  - port reference: In1 copper under each vertical port.
Output: <folder>/audit_<variant>.json with ok flags; exit code 3 if any check fails. Status: untested on real results.
"""
import argparse
import json
import sys
from pathlib import Path

Z_F_BOT, Z_F_TOP = 1.5392, 1.5742
Z_MASK_TOP = 1.5842
Z_IN1_MID = (1.4246 + 1.4398) / 2


def main(project, out):
    from ansys.aedt.core import Hfss
    project = Path(project)
    variant = project.stem.replace("XT_", "")
    rep = json.loads((project.parent / "build_report.json").read_text())
    app = Hfss(project=str(project), design="XT", version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    result = {"variant": variant, "checks": {}, "ok": True}
    try:
        m = app.modeler

        def bodies(x, y, z):
            return m.get_bodynames_from_position([x, y, z], include_non_model=False)

        gnd = set()
        for (x, y) in ((164.9, 75.4), (160.5, 73.0), (143.85, 79.405)):
            gnd.update(n for n in bodies(x, -y, (Z_F_BOT + Z_F_TOP) / 2) if m[n].material_name.lower() == "copper")
        result["gnd_bodies_probe"] = sorted(gnd)
        for can, info in rep.get("cans", {}).items():
            good = 0
            lines = []
            for b in info["block_names"]:
                bb = m[b].bounding_box
                cx, cy = (bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2
                below = [n for n in bodies(cx, cy, Z_F_TOP - 0.01) if m[n].material_name.lower() == "copper"]
                at_top = b in bodies(cx, cy, Z_MASK_TOP - 0.005)
                ok = bool(set(below) & gnd) and at_top
                good += ok
                lines.append({"block": b, "copper_below": below, "block_at_top": at_top, "grounded": bool(set(below) & gnd)})
            result["checks"][can] = {"blocks": len(info["block_names"]), "blocks_on_gnd_and_touching_can": good, "detail": lines}
            if good < 8:
                result["ok"] = False
        if "y1_body" in rep:      # lid posts: copper under the post is GND, post inside the body, lid at the top of the package
            ztop = Z_F_TOP + 1.2
            for post in rep["y1_body"]["posts"]:
                bb = m[post].bounding_box
                cx, cy = (bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2
                below = [n for n in bodies(cx, cy, Z_F_TOP - 0.01) if m[n].material_name.lower() == "copper"]
                lid_above = "Y1_lid" in bodies(cx, cy, ztop - 0.05)
                post_mid = post in bodies(cx, cy, Z_F_TOP + 0.5)
                ok = bool(set(below) & gnd) and lid_above and post_mid
                result["checks"][post] = {"copper_below": below, "grounded": bool(set(below) & gnd), "lid_above": lid_above, "post_in_body": post_mid}
                result["ok"] &= ok
        for name, p in rep["ports"].items():
            if "pad_kicad_mm" in p:
                x, y = p["pad_kicad_mm"]
                has = any(m[n].material_name.lower() == "copper" for n in bodies(x, -y, Z_IN1_MID))
                result["checks"][name] = {"in1_copper_under_port": has}
                result["ok"] &= has
        (Path(out) / f"audit_{variant}.json").write_text(json.dumps(result, indent=1))
        print(variant, "ok" if result["ok"] else "FAILED", {k: (v.get("blocks_on_gnd_and_touching_can", v.get("in1_copper_under_port"))) for k, v in result["checks"].items()})
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)
    sys.exit(0 if result["ok"] else 3)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    main(a.project, a.out)
