"""Geometric audit of the RF shield can (J6) against the KiCad PCB; needs no AEDT.

Checks (all on F.Cu, the layer the shield stands on):
  1. orientation: outline of the footprint (F.Fab rectangle of J6) versus the can outline used by the HFSS build script
  2. J6 pad nets (all must be GND) and J6 pads touching copper of another net (short)
  3. non-GND copper (tracks, vias, pads of other parts) under the wall ring, for the outline of the build script and for the footprint outline
  4. gaps of the wall between the J6 pads (where the real can has its raised notches) and what crosses the wall there
  5. parts inside the can and non-J6 pads touching the wall
Usage: python audit_shield.py [--pcb FILE] [--build-script FILE] [--ref J6] [--wall 0.2] [--json OUT]
Exit code: 0 = no problem found, 1 = short or non-GND pad, 2 = outline mismatch or copper under the wall (modelling issue)
"""
import argparse
import json
import math
import pathlib
import re
import sys

BS = chr(92)


def block(text, start):
    depth = 0
    i = start
    while True:
        c = text[i]
        if c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == BS else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1


def num(m, k):
    return float(m.group(k))


def footprints(text):
    out = []
    for m in re.finditer(r"\n\t\(footprint ", text):
        st = m.start() + 2
        fp = block(text, st)
        ref = re.search(r'\(property "Reference" "([^"]*)"', fp)
        at = re.search(r"\n\t\t\(at (-?[\d.]+) (-?[\d.]+)(?: (-?[\d.]+))?\)", fp)
        layer = re.search(r'\n\t\t\(layer "([^"]+)"\)', fp)
        name = re.search(r'\(footprint "([^"]+)"', fp)
        out.append({"ref": ref.group(1) if ref else "?", "name": name.group(1) if name else "?", "text": fp,
                    "x": num(at, 1), "y": num(at, 2), "rot": float(at.group(3) or 0), "layer": layer.group(1) if layer else "?"})
    return out


def to_global(fp, px, py):
    t = math.radians(fp["rot"])
    return fp["x"] + px * math.cos(t) + py * math.sin(t), fp["y"] - px * math.sin(t) + py * math.cos(t)


def pads(fp):
    res = []
    for m in re.finditer(r'\n\t\t\(pad "([^"]*)" (\w+) (\w+)\n', fp["text"]):
        pb = block(fp["text"], m.start() + 3)
        at = re.search(r"\(at (-?[\d.]+) (-?[\d.]+)(?: (-?[\d.]+))?\)", pb)
        size = re.search(r"\(size ([\d.]+) ([\d.]+)\)", pb)
        layers = re.search(r"\(layers ([^)]*)\)", pb)
        net = re.search(r'\(net "([^"]*)"\)', pb)
        if not (at and size and layers and "F.Cu" in layers.group(1).replace("*.Cu", "F.Cu")):
            continue
        gx, gy = to_global(fp, num(at, 1), num(at, 2))
        w, h = float(size.group(1)), float(size.group(2))
        ang = float(at.group(3) or 0) % 180
        if abs(ang - 90) < 1:
            w, h = h, w
        res.append({"num": m.group(1), "shape": m.group(3), "box": (gx - w / 2, gy - h / 2, gx + w / 2, gy + h / 2),
                    "net": net.group(1) if net else ""})
    return res


def ring_hit(box, outline, wall, grow=0.0):
    bx0, by0, bx1, by1 = box[0] - grow, box[1] - grow, box[2] + grow, box[3] + grow
    x0, y0, x1, y1 = outline
    outer = bx0 < x1 and bx1 > x0 and by0 < y1 and by1 > y0
    inner = bx0 >= x0 + wall and bx1 <= x1 - wall and by0 >= y0 + wall and by1 <= y1 - wall
    return outer and not inner


def seg_boxes(x1, y1, x2, y2, width, step=0.05):
    n = max(int(math.hypot(x2 - x1, y2 - y1) / step), 1)
    hw = width / 2
    return [(x1 + (x2 - x1) * i / n - hw, y1 + (y2 - y1) * i / n - hw, x1 + (x2 - x1) * i / n + hw, y1 + (y2 - y1) * i / n + hw)
            for i in range(n + 1)]


def box_overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def copper_items(text, fps, skip_ref):
    items = []
    for m in re.finditer(r"\n\t\(segment\n", text):
        sb = block(text, m.start() + 2)
        if '(layer "F.Cu")' not in sb:
            continue
        s = re.search(r"\(start (-?[\d.]+) (-?[\d.]+)\)", sb)
        e = re.search(r"\(end (-?[\d.]+) (-?[\d.]+)\)", sb)
        w = re.search(r"\(width ([\d.]+)\)", sb)
        n = re.search(r'\(net "([^"]*)"\)', sb)
        items.append({"kind": "track", "net": n.group(1) if n else "", "boxes": seg_boxes(num(s, 1), num(s, 2), num(e, 1), num(e, 2), float(w.group(1))),
                      "where": (round(num(s, 1), 2), round(num(s, 2), 2), round(num(e, 1), 2), round(num(e, 2), 2))})
    for m in re.finditer(r"\n\t\(gr_line\n", text):
        gb = block(text, m.start() + 2)
        n = re.search(r'\(net "([^"]*)"\)', gb)
        if '(layer "F.Cu")' not in gb or not n:
            continue
        s = re.search(r"\(start (-?[\d.]+) (-?[\d.]+)\)", gb)
        e = re.search(r"\(end (-?[\d.]+) (-?[\d.]+)\)", gb)
        w = re.search(r"\(width ([\d.]+)\)", gb)
        items.append({"kind": "copper line", "net": n.group(1), "boxes": seg_boxes(num(s, 1), num(s, 2), num(e, 1), num(e, 2), float(w.group(1))),
                      "where": (round(num(s, 1), 2), round(num(s, 2), 2), round(num(e, 1), 2), round(num(e, 2), 2))})
    for m in re.finditer(r"\n\t\(via\n", text):
        vb = block(text, m.start() + 2)
        if "F.Cu" not in vb:
            continue
        a = re.search(r"\(at (-?[\d.]+) (-?[\d.]+)\)", vb)
        sz = float(re.search(r"\(size ([\d.]+)\)", vb).group(1))
        n = re.search(r'\(net "([^"]*)"\)', vb)
        x, y = num(a, 1), num(a, 2)
        items.append({"kind": "via", "net": n.group(1) if n else "", "boxes": [(x - sz / 2, y - sz / 2, x + sz / 2, y + sz / 2)], "where": (round(x, 2), round(y, 2))})
    for fp in fps:
        if fp["ref"] == skip_ref:
            continue
        for p in pads(fp):
            items.append({"kind": "pad " + fp["ref"] + "." + p["num"], "net": p["net"], "boxes": [p["box"]],
                          "where": tuple(round(v, 2) for v in p["box"]), "ref": fp["ref"]})
    return items


def uncovered(intervals, lo, hi):
    gaps = []
    pos = lo
    for a, b in sorted(intervals):
        if a > pos:
            gaps.append((pos, a))
        pos = max(pos, b)
    if pos < hi:
        gaps.append((pos, hi))
    return [(round(a, 2), round(b, 2)) for a, b in gaps if b - a > 1e-6]


def main():
    here = pathlib.Path(__file__).resolve()
    repo = here.parents[4]
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcb", default=str(repo / "kicad" / "ad8317_powermeter.kicad_pcb"))
    ap.add_argument("--build-script", default=str(here.parent / "build_xt.py"))
    ap.add_argument("--ref", default="J6")
    ap.add_argument("--wall", type=float, default=0.2)
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    text = pathlib.Path(a.pcb).read_text(encoding="utf-8").replace("\r\n", "\n")
    fps = footprints(text)
    j6 = next(f for f in fps if f["ref"] == a.ref)
    jp = pads(j6)
    result = {"pcb": pathlib.Path(a.pcb).name, "footprint": j6["name"], "centre": (j6["x"], j6["y"]), "rotation": j6["rot"]}
    status = 0

    fab = []
    for gm in re.finditer(r"\(fp_(?:line|rect)\n", j6["text"]):
        gb = block(j6["text"], gm.start())
        if '(layer "F.Fab")' not in gb:
            continue
        s_ = re.search(r"\(start (-?[\d.]+) (-?[\d.]+)\)", gb)
        e_ = re.search(r"\(end (-?[\d.]+) (-?[\d.]+)\)", gb)
        if s_ and e_:
            fab.append((num(s_, 1), num(s_, 2), num(e_, 1), num(e_, 2)))
    lx = [v for b in fab for v in (b[0], b[2])]
    ly = [v for b in fab for v in (b[1], b[3])]
    fw, fh = max(lx) - min(lx), max(ly) - min(ly)
    fp_outline = (j6["x"] - fw / 2, j6["y"] - fh / 2, j6["x"] + fw / 2, j6["y"] + fh / 2)
    result["footprint_outline_w_h_mm"] = (round(fw, 3), round(fh, 3))

    bs = pathlib.Path(a.build_script)
    model = None
    if bs.exists():
        m = re.search(r'SHIELD_RF\s*=\s*\{"cx":\s*([\d.]+),\s*"cy":\s*([\d.]+),\s*"w":\s*([\d.]+),\s*"h":\s*([\d.]+)\}', bs.read_text(encoding="utf-8"))
        if m:
            cx, cy, w, h = [float(m.group(i)) for i in range(1, 5)]
            model = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            result["build_script_outline_w_h_mm"] = (w, h)
    if model is not None and (abs(result["build_script_outline_w_h_mm"][0] - fw) > 0.01 or abs(result["build_script_outline_w_h_mm"][1] - fh) > 0.01):
        result["orientation"] = "MISMATCH: build script %s mm versus footprint %s mm (w x h along X and Y)" % (result["build_script_outline_w_h_mm"], result["footprint_outline_w_h_mm"])
        status = max(status, 2)
    else:
        result["orientation"] = "ok"

    bad_nets = sorted({p["net"] for p in jp if p["net"] != "GND"})
    result["j6_pads"] = {"count": len(jp), "non_gnd_nets": bad_nets}
    if bad_nets:
        status = max(status, 1)

    items = copper_items(text, fps, a.ref)
    shorts = []
    for it in items:
        if it["net"] == "GND":
            continue
        for p in jp:
            if any(box_overlap(b, p["box"]) for b in it["boxes"]):
                shorts.append({"item": it["kind"], "net": it["net"], "where": it["where"], "j6_pad_box": tuple(round(v, 2) for v in p["box"])})
                break
    result["j6_pad_touches_non_gnd_copper"] = shorts
    if shorts:
        status = max(status, 1)

    for label, outline in (("model", model), ("footprint", fp_outline)):
        if outline is None:
            continue
        under = []
        for it in items:
            if it["net"] == "GND":
                continue
            if any(ring_hit(b, outline, a.wall) for b in it["boxes"]):
                under.append({"item": it["kind"], "net": it["net"], "where": it["where"]})
        pads_on_ring = [p["num"] for p in jp if ring_hit(p["box"], outline, a.wall)]
        inside = sorted({fp["ref"] for fp in fps if fp["ref"] != a.ref and outline[0] + a.wall <= fp["x"] <= outline[2] - a.wall
                         and outline[1] + a.wall <= fp["y"] <= outline[3] - a.wall and fp["layer"] == "F.Cu"})
        sides = {}
        for side, (lo, hi, idx, fixed) in {"W": (outline[1], outline[3], 1, outline[0]), "E": (outline[1], outline[3], 1, outline[2]),
                                           "N": (outline[0], outline[2], 0, outline[1]), "S": (outline[0], outline[2], 0, outline[3])}.items():
            cover = []
            for p in jp:
                b = p["box"]
                near = (b[0] < fixed + a.wall and b[2] > fixed - a.wall) if idx == 1 else (b[1] < fixed + a.wall and b[3] > fixed - a.wall)
                if near:
                    cover.append((b[1], b[3]) if idx == 1 else (b[0], b[2]))
            sides[side] = {"pad_intervals": len(cover), "gaps_between_pads_mm": uncovered(cover, lo, hi)}
        result[label] = {"outline_xyxy": tuple(round(v, 2) for v in outline), "j6_pads_on_wall": len(pads_on_ring),
                         "non_gnd_copper_under_wall": under, "parts_inside_can": inside, "wall_gaps": sides}
        if under:
            status = max(status, 2)

    result["status"] = {0: "OK", 1: "SHORT OR NON-GND PAD", 2: "MODELLING ISSUE (outline or copper under the wall)"}[status]
    text_out = json.dumps(result, indent=1)
    print(text_out)
    if a.json:
        pathlib.Path(a.json).write_text(text_out)
    return status


if __name__ == "__main__":
    sys.exit(main())
