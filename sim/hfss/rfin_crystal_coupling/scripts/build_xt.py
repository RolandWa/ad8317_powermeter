"""Build the HFSS crosstalk model RFIN <-> crystal lines from an ODB++ import of the PCB (analysis copy).

Stages (run with Python 3.12 that has pyaedt 1.3 + pyedb + pythonnet, AEDT 2026.1 installed; local build only, never solves):
  prepare  : copy the imported EDB, override stackup from the KiCad stackup, cut out the region, save   -> <work>/cutout.aedb
  export   : export the cutout to an HFSS 3D design (geometry only)                                    -> <work>/master/XT_master.aedt
  finish   : copy master to <work>/models/<variant>/, add shield, lumped parts, ports, setup, validate -> XT_<variant>.aedt + manifest
Usage:  python build_xt.py <stage> --work <dir> [--variant noshield|shield_rf|noshield_y1|shield_rf_y1] [--odb-edb <aedb>]
Example: python build_xt.py finish --work D:/work --variant shield_rf
Status: untested until the first HPC result exists (labelled in STATUS.md). State change: writes only below --work.
Coordinates: KiCad (x, y down) = HFSS (x, -y). All lengths mm.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

# Region of the layout kept in the model, KiCad coordinates [mm]; margins >= 4 mm beyond shield and crystal group.
X_MIN, X_MAX = 140.3, 171.5      # J1 rear pad at 140.445 is just inside; U2 pins 5/6 at x=162.9 plus 8 mm
Y_MIN, Y_MAX = 69.0, 93.5        # crystal group top 71.3, shield bottom 91.2 plus margin
USB_FAR_X = 180.0                # mm, far-end ports of the USB lines (usb_* variants; prepare --x-max 182)
AIR_OFFSET_MM = 8.0              # air padding around the board region (radiation boundary); lambda/4 at 10 GHz is 7.5 mm

# Stackup JLC04161H-3313 as stored in the KiCad PCB file (copper, dielectric thickness in mm; eps_r/tan_d from the same file)
STACK_MM = {
    "f.mask": 0.010, "f.cu": 0.035, "dielectric_1": 0.0994, "in1.cu": 0.0152, "dielectric_2": 1.265,
    "in2.cu": 0.0152, "dielectric_3": 0.0994, "b.cu": 0.035, "b.mask": 0.010,
}
TAND = {"ODB_DIEL_dielectric_1": 0.017, "ODB_DIEL_dielectric_2": 0.016}   # prepreg 4.5/0.017, core 4.6/0.016 (KiCad stackup)
VIA_PLATING_MM = 0.025           # plated barrel wall thickness of the vias; same assumption as the earlier AD8317 models

# Notches of the real can, Laird drawing BMI-S-101-SALES: on every side of the lower edge two notches 3.00 mm wide and 0.50 mm deep ('0.50 TYP'), centred 3.0 mm either
# side of the middle of that side. Along the 12.70 mm sides (x extent): foot 1.85, notch 3.00, foot 3.00, notch 3.00, foot 1.85; along the 13.66 mm sides (y extent):
# foot 2.33, notch 3.00, foot 3.00, notch 3.00, foot 2.33. (An earlier version cut 1.0 mm high notches over the gaps between the J6 pads: the user value from memory.)
NOTCH_H_MM = 0.50           # mm, notch depth, drawing value (parameter)
NOTCH_W_MM = 3.00           # mm, notch width, drawing value
W_WALL_CUT_H = 1.0          # mm, west wall: user modification of the Laird can, wall removed from the bottom up to this height over the whole pad gap (not in the drawing)
W_CUT_SPAN = (80.47, 88.67)  # mm (KiCad y), pad gap of the west wall of the J6 footprint (between the west pads), RF input line at y = 84.96 crosses here
J6_OUTLINE = (143.75, 156.45, 77.74, 91.40)   # x0, x1, y0, y1 [mm], F.Fab rectangle of the J6 footprint


def notch_gaps():
    """List of (axis of the wall, outer wall position, from, to, depth) in KiCad mm for the lower-edge notches.
    N, S, E walls: two 3.00 mm notches of NOTCH_H_MM (Laird drawing). West wall: user modification, one continuous cutout of W_WALL_CUT_H over the pad gap
    (W_CUT_SPAN), the remaining pieces of the standard notches outside that span keep NOTCH_H_MM."""
    x0, x1, y0, y1 = J6_OUTLINE
    gaps = []
    for wp in (y0, y1):                      # north and south walls run along x
        gaps += [("y", wp, x0 + 1.85, x0 + 1.85 + NOTCH_W_MM, NOTCH_H_MM), ("y", wp, x0 + 7.85, x0 + 7.85 + NOTCH_W_MM, NOTCH_H_MM)]
    n1 = (y0 + 2.33, y0 + 2.33 + NOTCH_W_MM)
    n2 = (y0 + 8.33, y0 + 8.33 + NOTCH_W_MM)
    gaps += [("x", x1, n1[0], n1[1], NOTCH_H_MM), ("x", x1, n2[0], n2[1], NOTCH_H_MM)]          # east wall: standard
    lo, hi = W_CUT_SPAN
    gaps += [("x", x0, n1[0], lo, NOTCH_H_MM), ("x", x0, lo, hi, W_WALL_CUT_H), ("x", x0, hi, n2[1], NOTCH_H_MM)]   # west wall
    return gaps


# Y1 ABMM2 ceramic package (outline from the DRD: 6.0 x 3.6 x 1.2 mm); permittivity, loss, lid thickness and post size are assumptions [?]
Y1_L, Y1_W, Y1_H = 6.0, 3.6, 1.2    # mm
Y1_LID = 0.1                         # mm, metal lid thickness [?]
Y1_POST = 0.5                        # mm, square post that stands for the internal lid-to-pad connection [?]
Y1_BODY_ER, Y1_BODY_TAND = 9.4, 0.0004   # alumina ceramic [?]
Y1_CENTER_KICAD = (162.7, 74.2)      # mm, Y1 centre on the committed PCB

# Heights from the bottom of the lower mask [mm], derived from STACK_MM
Z_BCU = (0.010, 0.045)
Z_IN2 = (0.045 + 0.0994, 0.045 + 0.0994 + 0.0152)
Z_IN1 = (Z_IN2[1] + 1.265, Z_IN2[1] + 1.265 + 0.0152)
Z_FCU = (Z_IN1[1] + 0.0994, Z_IN1[1] + 0.0994 + 0.035)
Z_MASK_TOP = Z_FCU[1] + 0.010

# Shield can (Laird BMI-S-101 footprint, outline 13.66 x 12.70 mm centred on J6); height and wall are ASSUMPTIONS [?]
SHIELD_H_MM = 2.54               # can height, Laird drawing BMI-S-101-SALES (doc/bmi-s-101-sales.pdf): 2.54 +-0.10 mm
SHIELD_WALL_MM = 0.2             # wall thickness, Laird drawing: 0.20 mm
SHIELD_SIGMA = 7.0e6             # S/m, 1008/1010 cold rolled steel (drawing), resistivity about 14.3 uohm cm; mu_r = 1 assumed [?] (a magnetic wall would only improve low-frequency shielding), tin plating 1.25-5 um ignored
SHIELD_RF = {"cx": 150.1, "cy": 84.57, "w": 12.70, "h": 13.66}   # J6 centre; w = x size, h = y size: F.Fab rectangle of the J6 footprint is 143.75..156.45 by 77.74..91.4 mm (an earlier version had x and y swapped)


STEP_LOG = None


def step(msg):
    """Append a timestamped line to steps.log (flushed) so that a crash location is visible after a dead AEDT."""
    import time
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    if STEP_LOG is not None:
        with open(STEP_LOG, "a") as fh:
            fh.write(line + chr(10))


def require(result, what):
    if not result:
        raise RuntimeError(what)
    return result


def prepare(work, source_edb):
    from pyedb import Edb
    cutout = work / "cutout.aedb"
    if cutout.exists():
        raise FileExistsError(cutout)
    shutil.copytree(source_edb, cutout)
    edb = Edb(str(cutout), version="2026.1", grpc=False)
    try:
        for name, t_mm in STACK_MM.items():
            edb.stackup.layers[name].thickness = t_mm / 1000.0
        for mat, tand in TAND.items():
            edb.materials.materials[mat].loss_tangent = tand
        elev = {n: (l.lower_elevation * 1e3, (l.lower_elevation + l.thickness) * 1e3) for n, l in edb.stackup.layers.items()}
        for name, expected in (("b.cu", Z_BCU), ("in2.cu", Z_IN2), ("in1.cu", Z_IN1), ("f.cu", Z_FCU)):
            if max(abs(elev[name][0] - expected[0]), abs(elev[name][1] - expected[1])) > 2e-4:
                raise RuntimeError(f"layer {name} at {elev[name]} differs from {expected}")
        extent = [[X_MIN, -Y_MAX], [X_MAX, -Y_MAX], [X_MAX, -Y_MIN], [X_MIN, -Y_MIN]]
        require(edb.cutout(signal_nets=[n for n in edb.nets.nets if n != "GND"], reference_nets=["GND"],
                           custom_extent=extent, custom_extent_units="mm", include_partial_instances=True,
                           keep_voids=True, number_of_threads=1), "cutout failed")
        for port in list(edb.ports.values()):
            port.delete()
        manifest = {"region_kicad_mm": [X_MIN, Y_MIN, X_MAX, Y_MAX], "stack_mm": STACK_MM, "layers_z_mm": elev, "components": {}}
        for name, comp in edb.components.instances.items():
            comp.is_enabled = False
            if name in ("J1", "U1", "U2", "R1", "C1", "C2", "C20", "C21", "Y1", "J6"):
                manifest["components"][name] = {"pins": [
                    {"name": p.name, "net": p.net_name, "pos_mm": [v * 1e3 for v in p.position],
                     "bbox_mm": [[v * 1e3 for v in pt] for pt in p.bounding_box]} for p in comp.pins.values()]}
        for definition in edb.padstacks.definitions.values():
            if definition.hole_properties and definition.hole_plating_ratio > 0:
                definition.hole_plating_thickness = VIA_PLATING_MM / 1000
        require(edb.create_hfss_setup("ExportSetup"), "export setup failed")
        edb.save()
        (work / "cutout_manifest.json").write_text(json.dumps(manifest, indent=1))
    finally:
        edb.close()


def export(work):
    from ansys.aedt.core import Hfss3dLayout
    (work / "master").mkdir(exist_ok=True)
    dest = work / "master" / "XT_master.aedt"
    if dest.exists():
        raise FileExistsError(dest)
    app = Hfss3dLayout(project=str(work / "cutout.aedb"), version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    try:
        require(app.get_setup("ExportSetup").export_to_hfss(str(dest)), "export_to_hfss failed")
        app.save_project()
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)


def finish(work, variant):
    from ansys.aedt.core import Hfss
    mdir = work / "models" / variant
    if mdir.exists():
        raise FileExistsError(mdir)
    mdir.mkdir(parents=True)
    global STEP_LOG, X_MAX
    STEP_LOG = mdir / "steps.log"
    step(f"finish {variant}: copy master")
    src = work / "master" / "XT_master.aedt"
    proj = mdir / f"XT_{variant}.aedt"
    shutil.copy2(src, proj)
    if (work / "master" / "XT_master.aedtresults").exists():
        shutil.copytree(work / "master" / "XT_master.aedtresults", mdir / f"XT_{variant}.aedtresults")
    man = json.loads((work / "cutout_manifest.json").read_text())
    comps = man["components"]
    X_MAX = man["region_kicad_mm"][2]       # the USB models use a longer region (prepare --x-max); the crystal models keep 171.5 mm
    usb = variant.startswith("usb_")
    base = variant[4:] if usb else variant   # usb_noshield / usb_shield_rf: same model as noshield / shield_rf plus ports on the USB lines
    app = Hfss(project=str(proj), version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    report = {"variant": variant, "ports": {}, "lumped": {}, "assumptions": []}
    try:
        app.design_name = "XT"
        app.solution_type = "Modal"
        m = app.modeler
        m.model_units = "mm"
        for b in list(app.boundaries):
            b.delete()
        for s in list(app.setups):
            s.delete()
        if "airbox" in m.object_names:
            m.delete("airbox")
        # trim dielectric/planes that the layout export leaves outside the cutout
        pcb = list(m.solid_names)
        big = 400.0
        cutters = [([-big, -big, -1], [big + X_MIN, 2 * big, 10]), ([X_MAX, -big, -1], [big, 2 * big, 10]),
                   ([-big, -big, -1], [2 * big, big - Y_MAX, 10]), ([-big, -Y_MIN, -1], [2 * big, big, 10])]
        for i, (o, sz) in enumerate(cutters):
            tool = m.create_box(o, sz, name=f"Trim_{i}")
            require(m.subtract(pcb, [tool.name], keep_originals=False), "trim failed")
            pcb = list(m.solid_names)

        def copper_at(x, y, z):
            names = [n for n in m.get_bodynames_from_position([x, -y, z], include_non_model=False)
                     if m[n].material_name.lower() == "copper"]
            return names

        in1_mid = sum(Z_IN1) / 2
        fcu_mid = sum(Z_FCU) / 2
        def vertical_port(name, pin, ref_z=in1_mid):
            """Lumped port from a pad on F.Cu down to the In1 plane directly beneath the pad centre."""
            x, y = pin["pos_mm"][0], -pin["pos_mm"][1]
            if not copper_at(x, y, in1_mid):
                raise RuntimeError(f"{name}: no In1 copper under pad at ({x:.3f},{y:.3f})")
            sheet = require(m.create_rectangle("XZ", [x - 0.15, -y, Z_IN1[1]], [Z_FCU[0] - Z_IN1[1], 0.3], name=f"Sheet_{name}"), name)
            bb = sheet.bounding_box
            if abs(bb[5] - bb[2] - (Z_FCU[0] - Z_IN1[1])) > 1e-6 or abs(bb[3] - bb[0] - 0.3) > 1e-6:
                raise RuntimeError(f"{name}: sheet orientation wrong {bb}")
            require(app.lumped_port(sheet.name, integration_line=[[x, -y, Z_IN1[1]], [x, -y, Z_FCU[0]]], impedance=50, name=name), name)
            report["ports"][name] = {"pad_kicad_mm": [x, y], "type": "vertical pad to In1"}

        def gap_geometry(pins):
            (p, q) = pins
            if abs(p["pos_mm"][1] - q["pos_mm"][1]) < abs(p["pos_mm"][0] - q["pos_mm"][0]):   # separated along x
                lo, hi = sorted(pins, key=lambda r: r["pos_mm"][0])
                a, b = lo["bbox_mm"][1][0], hi["bbox_mm"][0][0]
                y = lo["pos_mm"][1]
                return ("x", lo, hi, a, b, y)
            lo, hi = sorted(pins, key=lambda r: r["pos_mm"][1])
            a, b = lo["bbox_mm"][1][1], hi["bbox_mm"][0][1]
            return ("y", lo, hi, a, b, lo["pos_mm"][0])

        def lumped(name, ref, pin_nos, **rlc):
            pins = [p for p in comps[ref]["pins"] if p["name"] in pin_nos]
            axis, lo, hi, a, b, c = gap_geometry(pins)
            z = Z_FCU[1]
            if axis == "x":
                sheet = require(m.create_rectangle("XY", [a, c - 0.15, z], [b - a, 0.3], name=f"Sheet_{name}"), name)
                line = [[a, c, z], [b, c, z]]
            else:
                sheet = require(m.create_rectangle("XY", [c - 0.15, a, z], [0.3, b - a], name=f"Sheet_{name}"), name)
                line = [[c, a, z], [c, b, z]]
            require(app.assign_lumped_rlc_to_sheet(sheet.name, start_direction=line, name=name, **rlc), name)
            report["lumped"][name] = {"ref": ref, "gap_mm": b - a, **{k: str(v) for k, v in rlc.items()}}

        def pin(ref, name):
            return [p for p in comps[ref]["pins"] if p["name"] == name][0]

        step("trim done; lumped parts and ports")
        # lumped parts (assumption: ideal R/C, no body or ESL) ------------------------------------------------
        lumped("R1", "R1", ("1", "2"), resistance=50)
        lumped("C1", "C1", ("1", "2"), capacitance="47n")
        lumped("C2", "C2", ("1", "2"), capacitance="47n")
        lumped("C20", "C20", ("1", "2"), capacitance="18p")
        lumped("C21", "C21", ("1", "2"), capacitance="18p")
        # ports ---------------------------------------------------------------------------------------------
        # P3_INHI: gap port INHI pad -> neighbouring GND pad (pin 2), as in the earlier AD8317 models
        inhi, gnd = pin("U1", "1"), pin("U1", "2")
        a, b = inhi["bbox_mm"][1][0], gnd["bbox_mm"][0][0]
        y = inhi["pos_mm"][1]
        z = Z_FCU[1]
        sheet = require(m.create_rectangle("XY", [a, y - 0.15, z], [b - a, 0.3], name="Sheet_P3_INHI"), "INHI sheet")
        require(app.lumped_port(sheet.name, integration_line=[[a, y, z], [b, y, z]], impedance=50, name="P3_INHI"), "INHI port")
        report["ports"]["P3_INHI"] = {"gap_mm": b - a, "type": "gap INHI pad to U1 pin 2 (GND)"}
        vertical_port("P1_OSC_IN", pin("U2", "5"))
        vertical_port("P2_OSC_OUT", pin("U2", "6"))
        # P4_RFIN: the J1 pad itself has no In1 copper below it (connector cut-out); use the first point along the J1-In trace with F.Cu and In1 copper
        j1 = pin("J1", "1")
        y_rf = j1["pos_mm"][1]
        x_rf = next((x for x in [141.2 + 0.1 * i for i in range(40)] if copper_at(x, -y_rf, fcu_mid) and copper_at(x, -y_rf, in1_mid)), None)
        if x_rf is None:
            raise RuntimeError("no point with F.Cu and In1 copper along the J1-In trace")
        vertical_port("P4_RFIN", {"pos_mm": [x_rf, y_rf]})
        report["assumptions"].append(f"RFIN port at x={x_rf:.2f} mm on the J1-In trace (J1 pad has no In1 below); connector and the trace piece before the port are not modelled")
        vertical_port("P5_Y1_PAD1", pin("Y1", "1"))
        vertical_port("P6_Y1_PAD3", pin("Y1", "3"))
        if usb:
            # USB data lines of the MCU (U2 pins 45 = USB_DP and 44 = USB_DN, F.Cu pads at x = 174.275 mm), same port type as OSC_IN / OSC_OUT; the lines run
            # on F.Cu along y = 83.82 (DP) and 84.13 (DN) to the filter FL1 at x = 203.5 mm. The model ends at x = X_MAX: far-end ports terminate each line there
            # (closed with 50 ohm in post-processing), instead of leaving an open stub of the cut line.
            vertical_port("P7_USB_DP", pin("U2", "45"))
            vertical_port("P8_USB_DN", pin("U2", "44"))
            for pname, y_kicad in (("P9_USB_DP_FAR", 83.82275), ("P10_USB_DN_FAR", 84.12725)):
                x_far = USB_FAR_X
                if not (copper_at(x_far, -(-y_kicad), fcu_mid) and copper_at(x_far, -(-y_kicad), in1_mid)):
                    raise RuntimeError(f"{pname}: no F.Cu/In1 copper at x={x_far}, y={y_kicad}")
                vertical_port(pname, {"pos_mm": [x_far, -y_kicad]})
            report["assumptions"].append(f"USB far-end ports at x={USB_FAR_X} mm on the USB_DP/USB_DN lines (termination of the cut lines); connector side (FL1, J2) not modelled, the lines continue 23 mm beyond the model")

        app.save_project()
        step("saved before shield step")
        # shield cans ---------------------------------------------------------------------------------------
        def ring_overlap(box, x0, x1, y0, y1):
            """True if the xy box overlaps the wall ring (outer rectangle minus inner rectangle) of a can."""
            (bx0, by0), (bx1, by1) = box
            w = SHIELD_WALL_MM
            outer = bx0 < x1 and bx1 > x0 and by0 < y1 and by1 > y0
            inner = bx0 >= x0 + w and bx1 <= x1 - w and by0 >= y0 + w and by1 <= y1 - w
            return outer and not inner

        def can(name, x0, x1, y0, y1, boxes):
            """Hollow can (open at the bottom) united with solder blocks that bridge the wall to GND copper; one conductor."""
            zb = Z_MASK_TOP
            outer = m.create_box([x0, -y1, zb], [x1 - x0, y1 - y0, SHIELD_H_MM], name=name, material="shield_nisilver")
            inner = m.create_box([x0 + SHIELD_WALL_MM, -y1 + SHIELD_WALL_MM, zb - 0.1],
                                 [x1 - x0 - 2 * SHIELD_WALL_MM, y1 - y0 - 2 * SHIELD_WALL_MM, SHIELD_H_MM - SHIELD_WALL_MM + 0.1], name=name + "_cav")
            require(m.subtract(outer, inner, keep_originals=False), "can subtract " + name)
            if name == "Shield_RF":
                cutters = []
                for gi, (axis, wp, lo, hi, depth) in enumerate(notch_gaps()):
                    w = SHIELD_WALL_MM
                    if axis == "x":
                        cx0, cx1 = (wp - 0.1, wp + w + 0.1) if wp < (x0 + x1) / 2 else (wp - w - 0.1, wp + 0.1)
                        cy0, cy1 = lo, hi
                    else:
                        cy0, cy1 = (wp - 0.1, wp + w + 0.1) if wp < (y0 + y1) / 2 else (wp - w - 0.1, wp + 0.1)
                        cx0, cx1 = lo, hi
                    cut = m.create_box([cx0, -cy1, zb - 0.05], [cx1 - cx0, cy1 - cy0, depth + 0.05], name=f"{name}_notch{gi}", material="vacuum")
                    cutters.append(cut.name)
                require(m.subtract(name, cutters, keep_originals=False), "notch cut " + name)
                step(f"{name}: {len(cutters)} notches cut (standard {NOTCH_H_MM} mm, west wall {W_WALL_CUT_H} mm)")
            blocks = []
            for k, ((bx0, by0), (bx1, by1)) in enumerate(boxes):
                if not ring_overlap(((bx0, by0), (bx1, by1)), x0, x1, y0, y1):
                    continue
                # block bottom touches the F.Cu top face and block top touches the wall bottom face (no overlap with other materials);
                # an earlier version overlapped and united them: overlap with copper bodies failed validation and the 16-object union crashed AEDT
                blk = m.create_box([bx0, -by1, Z_FCU[1]], [bx1 - bx0, by1 - by0, Z_MASK_TOP - Z_FCU[1]], name=f"{name}_sold{k}", material="shield_nisilver")
                blk.solve_inside = False
                blocks.append(blk.name)
            m[name].solve_inside = False
            step(f"{name}: {len(blocks)} solder blocks created")
            try:
                touching = m.get_touching_objects(name, margin=1e-6)
                hit = [b for b in blocks if b in touching]
                report.setdefault("contact_check", {})[name] = {"blocks": len(blocks), "touching_can": len(hit)}
                step(f"{name}: {len(hit)} of {len(blocks)} blocks touch the can")
            except Exception as exc:
                step(f"{name}: touching check not available: {exc}")
            report.setdefault("cans", {})[name] = {"solder_blocks": len(blocks), "outline_kicad_mm": [x0, y0, x1, y1], "block_names": blocks}

        if base.startswith("shield_rf"):
            if "shield_nisilver" not in app.materials.material_keys:
                mat = app.materials.add_material("shield_nisilver")
                mat.conductivity = SHIELD_SIGMA
            r = SHIELD_RF
            j6boxes = []
            for p in comps["J6"]["pins"]:
                xs_ = sorted([p["bbox_mm"][0][0], p["bbox_mm"][1][0]])
                ys_ = sorted([-p["bbox_mm"][0][1], -p["bbox_mm"][1][1]])
                j6boxes.append(((xs_[0], ys_[0]), (xs_[1], ys_[1])))
            can("Shield_RF", r["cx"] - r["w"] / 2, r["cx"] + r["w"] / 2, r["cy"] - r["h"] / 2, r["cy"] + r["h"] / 2, j6boxes)
            report["assumptions"].append(f"shield height {SHIELD_H_MM} mm, wall {SHIELD_WALL_MM} mm, sigma {SHIELD_SIGMA} S/m [?]; J6 solder = blocks on the J6 pads")

        if base.endswith("_y1"):
            # ABMM2: ceramic package 6.0 x 3.6 x 1.2 mm with a metal lid tied to GND through pads 2 and 4 (datasheet note 3 as quoted in the DRD).
            # Body: alumina, eps_r 9.4, tan_d 0.0004 [?]; lid 0.1 mm copper-like [?]; corner posts 0.5 x 0.5 mm from pads 2/4 to the lid represent the
            # internal lid connection. Ports stay at pads 1 and 3. All dimensions except the outline are assumptions.
            if "alumina_y1" not in app.materials.material_keys:
                al = app.materials.add_material("alumina_y1")
                al.permittivity = Y1_BODY_ER
                al.dielectric_loss_tangent = Y1_BODY_TAND
            cx, cy = Y1_CENTER_KICAD
            x0, x1, y0, y1_ = cx - Y1_L / 2, cx + Y1_L / 2, cy - Y1_W / 2, cy + Y1_W / 2
            ztop = Z_FCU[1] + Y1_H
            # body starts on the mask surface: a dielectric overlapping the mask dielectric fails validation (the 10 um between pad top and body stays air)
            body = m.create_box([x0, -y1_, Z_MASK_TOP], [Y1_L, Y1_W, Y1_H - Y1_LID - (Z_MASK_TOP - Z_FCU[1])], name="Y1_body", material="alumina_y1")
            posts = []
            for pn in ("2", "4"):
                pp = pin("Y1", pn)
                px, py = pp["pos_mm"][0], pp["pos_mm"][1]          # EDB coordinates
                post = m.create_box([px - Y1_POST / 2, py - Y1_POST / 2, Z_FCU[1]], [Y1_POST, Y1_POST, Y1_H - Y1_LID], name=f"Y1_post{pn}", material="copper")
                posts.append(post.name)
            require(m.subtract(body, posts, keep_originals=True), "Y1 post holes")
            for pname in posts:
                m[pname].solve_inside = False
            lid = m.create_box([x0, -y1_, ztop - Y1_LID], [Y1_L, Y1_W, Y1_LID], name="Y1_lid", material="copper")
            lid.solve_inside = False
            report["y1_body"] = {"er": Y1_BODY_ER, "tand": Y1_BODY_TAND, "height_mm": Y1_H, "lid_mm": Y1_LID, "posts": posts}
            report["assumptions"].append("Y1 body alumina er 9.4 tan_d 0.0004 [?], 6.0 x 3.6 x 1.2 mm, lid 0.1 mm, GND posts at pads 2 and 4 [?]")
            step("Y1 body, posts and lid created")

        # unify solder blocks with the can (conduction) is done by overlap; air region and radiation boundary
        app.save_project()
        step("saved after shield step; air region and setup")
        region = m.create_region(AIR_OFFSET_MM, "Absolute Offset", name="XT_Air")
        require(app.assign_radiation_boundary_to_objects(region.name), "radiation boundary")
        setup = require(app.create_setup("Setup1", Frequency="6GHz", MaxDeltaS=0.02, MaximumPasses=12, MinimumPasses=2,
                                         MinimumConvergedPasses=2, PercentRefinement=20), "setup")
        require(setup.enable_adaptive_setup_multifrequency([0.5, 3, 6, 10], max_delta_s=0.02), "multi-frequency adaptation")
        require(app.create_linear_count_sweep("Setup1", "GHz", 0.05, 10, 200, name="Broadband", save_fields=False,
                                              sweep_type="Interpolating", interpolation_tol=0.5, interpolation_max_solutions=250), "sweep")
        app.save_project()
        step("saved; validating")
        msgs, valid = app.validate_full_design(output_dir=str(mdir), ports=len(report["ports"]))
        report["valid"] = bool(valid)
        report["messages"] = [str(x) for x in msgs if "Renormalizing" not in str(x) and "intersect" not in str(x)][:40]
        (mdir / "build_report.json").write_text(json.dumps(report, indent=1))
        require(valid, "validation failed; see build_report.json")
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["prepare", "export", "finish"])
    ap.add_argument("--work", required=True)
    ap.add_argument("--variant", default="noshield", choices=["noshield", "shield_rf", "noshield_y1", "shield_rf_y1", "usb_noshield", "usb_shield_rf"])
    ap.add_argument("--odb-edb", default=None)
    ap.add_argument("--x-max", type=float, default=None, help="prepare only: east edge of the cut-out region in mm (default 171.5; USB models 182.0)")
    a = ap.parse_args()
    if a.x_max is not None:
        X_MAX = a.x_max
    w = Path(a.work)
    if a.stage == "prepare":
        prepare(w, Path(a.odb_edb))
    elif a.stage == "export":
        export(w)
    else:
        finish(w, a.variant)
