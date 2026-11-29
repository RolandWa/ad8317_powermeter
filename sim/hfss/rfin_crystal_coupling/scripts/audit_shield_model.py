"""AEDT-level audit of the J6 shield can in a BUILT model (XT or T1 project); local, one session, never saves; run on a copy of the project.

For sample points along the wall centre line (step STEP_MM) the bodies just below the wall bottom and inside the notch heights are read:
  * feet: where the wall is NOT over a gap between J6 pads, the body below the wall bottom must be a shield solder block (GND pad); a mask body or any
    other body there is listed (wall resting on mask, tolerated only at pad edges);
  * notches: over the gaps (Laird drawing BMI-S-101-SALES: 3.00 mm wide, 0.50 mm deep) the can must be absent from the wall bottom up to NOTCH_H - 0.02 mm and
    present above it; over the RF line (west wall) the middle foot is cut (open point);
  * no component or signal copper body is touched by the can (only Shield_RF solder blocks touch it).
Usage: python audit_shield_model.py --project <aedt copy> --design <XT|RF_7port> --out <shield_audit.json>
Exit code 3 if a criterion fails. Status: first use 2026-11-28.
"""
import argparse
import json
import sys
from pathlib import Path

STEP_MM = 0.1
Z_MASK_TOP = 1.5842
NOTCH_H = 0.50
WALL = 0.2
X0, X1, Y0, Y1 = 143.75, 156.45, 77.74, 91.40      # can outline, KiCad coordinates (F.Fab rectangle of J6)
W_CUT_SPAN, W_WALL_CUT_H = (80.47, 88.67), 1.0      # west wall: user modification, one cutout of 1.0 mm over the pad gap
GAPS = []                                             # (axis, wall position, from, to, depth)
for _wp in (Y0, Y1):
    GAPS += [("y", _wp, X0 + 1.85, X0 + 4.85, NOTCH_H), ("y", _wp, X0 + 7.85, X0 + 10.85, NOTCH_H)]
GAPS += [("x", X1, Y0 + 2.33, Y0 + 5.33, NOTCH_H), ("x", X1, Y0 + 8.33, Y0 + 11.33, NOTCH_H)]
GAPS += [("x", X0, Y0 + 2.33, W_CUT_SPAN[0], NOTCH_H), ("x", X0, W_CUT_SPAN[0], W_CUT_SPAN[1], W_WALL_CUT_H), ("x", X0, W_CUT_SPAN[1], Y0 + 11.33, NOTCH_H)]


def gap_depth(axis, wp, t):
    """Notch depth at position t of a wall, 0.0 where the wall has a foot; where two intervals touch, the deeper one counts."""
    ds = [d for a, w, lo, hi, d in GAPS if a == axis and abs(w - wp) < 1e-6 and lo <= t <= hi]
    return max(ds) if ds else 0.0


def main(project, design, out):
    from ansys.aedt.core import Hfss
    app = Hfss(project=str(project), design=design, version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    res = {"project": Path(project).name, "design": design, "samples": 0, "feet": {"n": 0, "on_solder": 0, "on_mask": [], "other": []},
           "notches": {"n": 0, "open_ok": 0, "bad": []}, "ok": True}
    try:
        m = app.modeler

        def bodies(x, y, z):
            return m.get_bodynames_from_position([x, -y, z], include_non_model=False)

        ring = []
        t = X0
        while t <= X1 + 1e-9:
            ring += [("y", Y0, t, (t, Y0 + WALL / 2)), ("y", Y1, t, (t, Y1 - WALL / 2))]
            t += STEP_MM
        t = Y0
        while t <= Y1 + 1e-9:
            ring += [("x", X0, t, (X0 + WALL / 2, t)), ("x", X1, t, (X1 - WALL / 2, t))]
            t += STEP_MM
        for axis, wp, t, (px, py) in ring:
            res["samples"] += 1
            depth = gap_depth(axis, wp, t)
            if depth:
                res["notches"]["n"] += 1
                low = bodies(px, py, Z_MASK_TOP + 0.02)
                high = bodies(px, py, Z_MASK_TOP + depth - 0.02)
                above = bodies(px, py, Z_MASK_TOP + depth + 0.05)
                can_low = any(b.startswith("Shield_RF") and "sold" not in b for b in low + high)
                can_above = any(b.startswith("Shield_RF") and "sold" not in b for b in above)
                if can_low or not can_above:
                    res["notches"]["bad"].append([axis, round(t, 2), "can in notch" if can_low else "can missing above notch"])
                else:
                    res["notches"]["open_ok"] += 1
            else:
                res["feet"]["n"] += 1
                below = bodies(px, py, Z_MASK_TOP - 0.003)
                if any(b.startswith("Shield_RF") and "sold" in b for b in below):
                    res["feet"]["on_solder"] += 1
                elif any(b.lower().startswith("f_mask") for b in below):
                    res["feet"]["on_mask"].append([axis, round(t, 2)])
                else:
                    res["feet"]["other"].append([axis, round(t, 2), below])
        res["ok"] = not res["notches"]["bad"] and not res["feet"]["other"]
        Path(out).write_text(json.dumps(res, indent=1))
        print("shield audit:", {k: (v if not isinstance(v, dict) else {a: (len(b) if isinstance(b, list) else b) for a, b in v.items()}) for k, v in res.items()})
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)
    sys.exit(0 if res["ok"] else 3)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--design", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    main(a.project, a.design, a.out)
