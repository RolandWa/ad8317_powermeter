"""Add the J6 shield can (and its solder blocks on the J6 pads) to a built T1 model (design RF_7port) before verify/audit.

Usage:  python add_shield_t1.py --project <AD8317_RF.aedt> --manifest <cutout_manifest.json>   (Python 3.12 + pyaedt, AEDT 2026.1; local, no solve)
The J6 pad boxes come from the 'components.J6.pins' bounding boxes of the cut-out manifest (same ODB++ source as the crosstalk models; EDB coordinates, y negative).
Geometry rules identical to build_xt.py: can outline 12.70 (x) x 13.66 (y) mm centred on J6, wall 0.2 mm, height 2.54 mm, steel sigma 7e6 S/m [?], notches 0.50 mm,
solder blocks touch (no overlap with other materials, no union: a union of many bodies crashed AEDT 2026.1.4).
Status: first use 2026-11-27.
"""
import argparse
import json
from pathlib import Path

Z_FCU_TOP, Z_MASK_TOP = 1.5742, 1.5842      # mm, stackup JLC04161H-3313 as used by the earlier AD8317 builder
H, WALL, SIGMA = 2.54, 0.2, 7.0e6           # mm, mm, S/m: Laird drawing BMI-S-101-SALES (height 2.54, wall 0.20, 1008/1010 cold rolled steel); sigma of steel with mu_r = 1 [?]
NOTCH_H, NOTCH_W = 0.50, 3.00   # mm, notch depth and width in the lower wall edge, Laird drawing (two notches per side, feet 1.85/3.00/1.85 on the 12.70 mm sides and 2.33/3.00/2.33 on the 13.66 mm sides)
W_WALL_CUT_H = 1.0          # mm, west wall: user modification of the Laird can, wall removed from the bottom up to this height over the whole pad gap (not in the drawing)
W_CUT_SPAN = (80.47, 88.67)  # mm (KiCad y), pad gap of the west wall of the J6 footprint (between the west pads), RF input line at y = 84.96 crosses here
J6_OUTLINE = (143.75, 156.45, 77.74, 91.40)


def notch_gaps():
    """List of (axis of the wall, outer wall position, from, to, depth) in KiCad mm for the lower-edge notches.
    N, S, E walls: two 3.00 mm notches of NOTCH_H (Laird drawing). West wall: user modification, one continuous cutout of W_WALL_CUT_H over the pad gap
    (W_CUT_SPAN), the remaining pieces of the standard notches outside that span keep NOTCH_H."""
    x0, x1, y0, y1 = J6_OUTLINE
    gaps = []
    for wp in (y0, y1):                      # north and south walls run along x
        gaps += [("y", wp, x0 + 1.85, x0 + 1.85 + NOTCH_W, NOTCH_H), ("y", wp, x0 + 7.85, x0 + 7.85 + NOTCH_W, NOTCH_H)]
    n1 = (y0 + 2.33, y0 + 2.33 + NOTCH_W)
    n2 = (y0 + 8.33, y0 + 8.33 + NOTCH_W)
    gaps += [("x", x1, n1[0], n1[1], NOTCH_H), ("x", x1, n2[0], n2[1], NOTCH_H)]          # east wall: standard
    lo, hi = W_CUT_SPAN
    gaps += [("x", x0, n1[0], lo, NOTCH_H), ("x", x0, lo, hi, W_WALL_CUT_H), ("x", x0, hi, n2[1], NOTCH_H)]   # west wall
    return gaps


CX, CY, W, L = 150.1, 84.57, 12.70, 13.66   # mm, J6 centre (KiCad coordinates); W = x size, L = y size (footprint F.Fab rectangle 143.75..156.45 by 77.74..91.4)


def main(project, manifest):
    from ansys.aedt.core import Hfss
    pins = json.loads(Path(manifest).read_text())["components"]["J6"]["pins"]
    app = Hfss(project=str(project), design="RF_7port", version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    try:
        m = app.modeler
        if "Shield_RF" in m.object_names:
            raise RuntimeError("shield already present")
        mat = app.materials.add_material("shield_nisilver")
        mat.conductivity = SIGMA
        x0, x1, y0, y1 = CX - W / 2, CX + W / 2, CY - L / 2, CY + L / 2
        outer = m.create_box([x0, -y1, Z_MASK_TOP], [W, L, H], name="Shield_RF", material="shield_nisilver")
        inner = m.create_box([x0 + WALL, -y1 + WALL, Z_MASK_TOP - 0.1], [W - 2 * WALL, L - 2 * WALL, H - WALL + 0.1], name="Shield_RF_cav")
        if not m.subtract(outer, inner, keep_originals=False):
            raise RuntimeError("can subtract failed")
        cutters = []
        for gi, (axis, wp, lo, hi, depth) in enumerate(notch_gaps()):
            if axis == "x":
                cx0, cx1 = (wp - 0.1, wp + WALL + 0.1) if wp < CX else (wp - WALL - 0.1, wp + 0.1)
                cy0, cy1 = lo, hi
            else:
                cy0, cy1 = (wp - 0.1, wp + WALL + 0.1) if wp < CY else (wp - WALL - 0.1, wp + 0.1)
                cx0, cx1 = lo, hi
            cut = m.create_box([cx0, -cy1, Z_MASK_TOP - 0.05], [cx1 - cx0, cy1 - cy0, depth + 0.05], name=f"Shield_RF_notch{gi}", material="vacuum")
            cutters.append(cut.name)
        if not m.subtract("Shield_RF", cutters, keep_originals=False):
            raise RuntimeError("notch cut failed")
        m["Shield_RF"].solve_inside = False
        app.save_project()
        n = 0
        for k, p in enumerate(pins):
            bx0, bx1 = sorted([p["bbox_mm"][0][0], p["bbox_mm"][1][0]])
            by0, by1 = sorted([p["bbox_mm"][0][1], p["bbox_mm"][1][1]])     # EDB y (negative)
            ky0, ky1 = -by1, -by0                                           # KiCad y
            w = WALL
            outer_hit = bx0 < x1 and bx1 > x0 and ky0 < y1 and ky1 > y0
            inner_in = bx0 >= x0 + w and bx1 <= x1 - w and ky0 >= y0 + w and ky1 <= y1 - w
            if not outer_hit or inner_in:
                continue
            blk = m.create_box([bx0, by0, Z_FCU_TOP], [bx1 - bx0, by1 - by0, Z_MASK_TOP - Z_FCU_TOP], name=f"Shield_RF_sold{k}", material="shield_nisilver")
            blk.solve_inside = False
            n += 1
        app.save_project()
        print("shield added, solder blocks:", n)
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--manifest", required=True)
    a = ap.parse_args()
    main(a.project, a.manifest)
