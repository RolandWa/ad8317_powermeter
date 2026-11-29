"""Full-width coverage check of the SMA connector solder joint in a built T1 model (design RF_7port); local, no solve, never saves.

Question: is J1 soldered to GND along its whole contact length with the board, top and bottom, and where are the gaps?
Method: the point probes of the pipeline (verification.json 'solder_around_probes') are swept densely along their segment (step STEP_MM).
A sample passes when every probe of the family returns what the pipeline expects at that position. Coverage = passing samples / samples;
gaps are listed as contiguous ranges. Segments (model coordinates, y negative): bottom side N and S (sweep x), bottom rear U (sweep y),
top ground pads N and S (sweep x), top rear solder N and S (sweep y). The top rear solder is split around the signal pin on purpose; the gap
is measured and the signal pin is probed for a short (solder next to SMA_Contact at the pin height).
Usage:  python audit_connector_solder.py --project <AD8317_RF.aedt> --folder <T1 build folder> --out <json>
Status: first use 2026-11-27. Exit code 3 if a coverage below 100 % is found in a segment that should be fully covered.
"""
import argparse
import json
import sys
from pathlib import Path

STEP_MM = 0.05          # mm between samples along a segment
SWEEP = {               # family prefix -> (axis index to sweep, start, stop) in model coordinates [mm]
    "bot_side_N": (0, 133.60, 140.40), "bot_side_S": (0, 133.60, 140.40),
    "top_pad_N": (0, 134.05, 140.40), "top_pad_S": (0, 134.05, 140.40),
    "bot_rear": (1, -88.30, -81.60),
    "top_rear_N": (1, -83.60, -80.60), "top_rear_S": (1, -89.30, -86.30),
}


def main(project, folder, out):
    from ansys.aedt.core import Hfss
    probes = json.loads((Path(folder) / "verification.json").read_text())["designs"]["RF_7port"]["solder_around_probes"]
    app = Hfss(project=str(project), design="RF_7port", version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    result = {"project": Path(project).name, "step_mm": STEP_MM, "segments": {}, "ok": True}
    try:
        m = app.modeler

        def bodies(p):
            return m.get_bodynames_from_position(list(p), include_non_model=False)

        for fam, (axis, a, b) in SWEEP.items():
            # the keepout probes sit inside the deliberate gap of the top rear solder: measured separately below, not swept along the segment
            members = {k: v for k, v in probes.items() if k.startswith(fam + "_") and "keepout" not in k}
            n = int(round((b - a) / STEP_MM)) + 1
            fails_by_probe = {k: 0 for k in members}
            bad = []
            for i in range(n):
                t = a + i * STEP_MM
                ok = True
                for k, v in members.items():
                    p = list(v["point"])
                    p[axis] = t
                    found = any(x.startswith(v["prefix"]) and not x.endswith("_t_fill") for x in bodies(p))   # dielectric fills are not conductors
                    if found != v["expected"]:
                        ok = False
                        fails_by_probe[k] += 1
                if not ok:
                    bad.append(round(t, 3))
            ranges, start = [], None
            for j, t in enumerate(bad):
                if start is None:
                    start, prev = t, t
                elif t - prev <= STEP_MM * 1.5:
                    prev = t
                else:
                    ranges.append([start, prev]); start, prev = t, t
            if start is not None:
                ranges.append([start, prev])
            cov = 100.0 * (n - len(bad)) / n
            result["segments"][fam] = {"samples": n, "coverage_percent": round(cov, 2), "gap_ranges_mm": ranges,
                                       "failing_probes": {k: c for k, c in fails_by_probe.items() if c}}
            if cov < 100.0:
                result["ok"] = False
        # top rear gap around the signal pin: longest solder-free interval between the two top rear pieces, and a short test at the pin
        x_probe, z_probe = 140.845178, 1.7
        ys = [-89.5 + STEP_MM * i for i in range(int(9.5 / STEP_MM) + 1)]
        solder = [any(s.startswith("Solder_top_rear") for s in bodies([x_probe, y, z_probe])) for y in ys]
        best, cur = (0, None, None), None
        for y, has in zip(ys, solder):
            if not has:
                cur = (cur[0] + STEP_MM, cur[1], y) if cur else (STEP_MM, y, y)
                best = max(best, cur)
            else:
                cur = None
        pin = [y for y in ys if any(s.startswith("SMA_Contact") for s in bodies([140.445178 - 0.2, y, 1.97 - 0.0158]))]
        short = [y for y in ys if any(s.startswith("Solder_top_rear") for s in bodies([x_probe, y, z_probe]))
                 and any(s.startswith("SMA_Contact") for s in bodies([x_probe, y, z_probe]))]
        result["top_rear_gap"] = {"gap_width_mm": round(best[0], 3), "gap_y_range_mm": [best[1], best[2]],
                                  "signal_pin_samples_found": len(pin), "solder_touching_contact_samples": len(short)}
        if short:
            result["ok"] = False
        Path(out).write_text(json.dumps(result, indent=1))
        print("connector solder coverage:", {k: v["coverage_percent"] for k, v in result["segments"].items()}, "gap", result["top_rear_gap"])
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)
    sys.exit(0 if result["ok"] else 3)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--folder", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    main(a.project, a.folder, a.out)
