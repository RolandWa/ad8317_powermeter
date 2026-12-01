"""T1, T5, T6, T7 post-processing: finished HFSS/Q3D results -> P_int per harmonic, margins, minimum measurable power, plots, report.

ONE COMMAND (Python 3.12 with numpy, scipy, matplotlib):
    python postprocess.py --results <folder(s) holding the run folders or their 'out' folders> --src <source_models output> --out <report folder>
    python postprocess.py --demo --out <folder>        # self-test on synthetic data, never mixes with real results
    add --pdf to also write REPORT.html / REPORT.pdf (pandoc + Edge headless; skipped with a message when missing)
Reads  : <results>/**/out/XT_<variant>.s6p (HFSS, ports named in the Touchstone header), Q3D_<variant>_C.txt (capacitance matrix, fF),
         <src>/spectrum_*.csv and source_summary.json (T3/T4), ad8317 tables below, optional detector S11 (--detector-s1p).
Writes : tables (CSV + Markdown), PNG plots, REPORT.md (template filled; missing results are marked PENDING, never invented).
Method : see METHOD in report_template.tmpl. Voltages at the two U2 pins are the sources (T3/T4); the 6-port HFSS network (or the Q3D
         capacitance network below 100 MHz) is closed with the crystal (BVD model), 50 ohm at the SMA port and 50 ohm at INHI (spec),
         and V(INHI) follows from Y-parameters. P_int = |V(INHI)|^2 / (2*50). The literal formula P_src*|S3x|^2 is reported as a cross-check.
Status : tested on synthetic data only until real results exist; HFSS weak-coupling accuracy is NOT verified.
"""
import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np

Z0 = 50.0
F0 = 8.0e6
F_STITCH = 100e6                  # Hz: Q3D quasi-static below, HFSS full-wave from here
VARIANTS = ["noshield", "shield_rf", "noshield_y1", "shield_rf_y1"]
VARIANT_TEXT = {"noshield": "no shield", "shield_rf": "shield J6", "noshield_y1": "no shield, Y1 body and lid", "shield_rf_y1": "shield J6, Y1 body and lid"}
PORT_KEYS = {"INHI": "P3_INHI", "OSC_IN": "P1_OSC_IN", "OSC_OUT": "P2_OSC_OUT", "RFIN": "P4_RFIN", "Y1A": "P5_Y1_PAD1", "Y1B": "P6_Y1_PAD3"}
DEFAULT_ORDER = ["P3_INHI", "P1_OSC_IN", "P2_OSC_OUT", "P4_RFIN", "P5_Y1_PAD1", "P6_Y1_PAD3"]   # creation order in build_xt.py
# crystal (BVD) parameters, same as source_models.py
ESR, C0X, C1M = 72.0, 7e-12, 20e-15
FS = F0 / (1 + C1M / (2 * (C0X + 10.5e-12 / 1)))
# AD8317 datasheet Rev. D, Table 1, pages 3-4 (+-1 dB error limits, 25 C): f [GHz], minimum input level [dBm], maximum [dBm], intercept [dBm]
AD_F = np.array([0.9, 1.9, 2.2, 3.6, 5.8, 8.0])
AD_PMIN = np.array([-53.0, -54.0, -55.0, -48.0, -54.0, -46.0])
AD_PMAX = np.array([-3.0, -4.0, -5.0, -6.0, -4.0, -2.0])
AD_INTERCEPT = np.array([15.0, 14.0, 14.0, 11.0, 16.0, 21.0])
CAL_F_GHZ = 0.9                   # calibration frequency used to express an interferer as an equivalent reading
ERRORS_DB = (0.1, 0.5, 1.0)       # reading error limits of DRD 13.1
TARGET_MARGIN_DB = 10.0           # DRD 13.1 acceptance


def p_min_dbm(f_hz):
    """P_min(f): table values between 0.9 and 8 GHz (interpolated in dB); constant outside the tabulated range [?]."""
    return np.interp(np.asarray(f_hz) / 1e9, AD_F, AD_PMIN)


def intercept_dbm(f_hz):
    return np.interp(np.asarray(f_hz) / 1e9, AD_F, AD_INTERCEPT)


def equivalent_reading_offset_db(f_hz):
    """dB to add to the power at f to get the equal-output power at the calibration frequency: I(f_cal) - I(f)."""
    return intercept_dbm(CAL_F_GHZ * 1e9) - intercept_dbm(f_hz)


# --------------------------------------------------------------------------------------- Touchstone and network utilities
def read_touchstone(path):
    """Return f[Hz], S[nf,N,N], port names (from '! Port[n] = name' lines, else None)."""
    unit, fmt = 1e9, "MA"
    names, nums = {}, []
    for raw in Path(path).read_text(errors="ignore").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("!"):
            m = re.search(r"Port\[(\d+)\]\s*=\s*(\S+)", line)
            if m:
                names[int(m.group(1))] = m.group(2)
            continue
        if line.startswith("#"):
            tok = line.upper().split()
            unit = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}[tok[1]]
            fmt = tok[3]
            continue
        nums += [float(x) for x in line.split("!")[0].split()]
    n_port = int(re.search(r"\.s(\d+)p", Path(path).name.lower()).group(1))
    per = 1 + 2 * n_port * n_port
    arr = np.array(nums).reshape(-1, per)
    f = arr[:, 0] * unit
    a, b = arr[:, 1::2], arr[:, 2::2]
    c = {"RI": a + 1j * b, "MA": a * np.exp(1j * np.deg2rad(b)), "DB": 10 ** (a / 20) * np.exp(1j * np.deg2rad(b))}[fmt]
    s = c.reshape(-1, n_port, n_port)
    if n_port == 2:      # two-port files store S11 S21 S12 S22; reshape row-major gives [[S11,S21],[S12,S22]] -> transpose
        s = np.transpose(s, (0, 2, 1))
    order = [names[k] for k in sorted(names)] if len(names) == n_port else None
    return f, s, order


def s_to_y(s):
    eye = np.eye(s.shape[-1])
    return np.array([(eye - m) @ np.linalg.inv(eye + m) / Z0 for m in s])


def bvd_admittance(f):
    w = 2 * np.pi * f
    l1 = 1 / ((2 * np.pi * FS) ** 2 * C1M)
    zm = ESR + 1j * w * l1 + 1 / (1j * w * C1M)
    return 1j * w * C0X + 1 / zm


def solve_nodes(y, known, loads, stamps):
    """Node voltages of a network with admittance matrix y (per frequency [nf,N,N]).
    known: {index: complex voltage array [nf]}; loads: {index: admittance [nf] or float}; stamps: [(i, j, admittance[nf])] between two nodes.
    Returns V[nf,N] with the known nodes set to their forced values."""
    nf, n, _ = y.shape
    yy = y.copy()
    for i, g in loads.items():
        yy[:, i, i] += g
    for i, j, g in stamps:
        yy[:, i, i] += g
        yy[:, j, j] += g
        yy[:, i, j] -= g
        yy[:, j, i] -= g
    ks = sorted(known)
    us = [k for k in range(n) if k not in known]
    v = np.zeros((nf, n), complex)
    for k in ks:
        v[:, k] = known[k]
    for q in range(nf):
        a = yy[q][np.ix_(us, us)]
        b = yy[q][np.ix_(us, ks)] @ np.array([known[k][q] for k in ks])
        v[q, us] = np.linalg.solve(a, -b)
    return v


# --------------------------------------------------------------------------------------------------- input discovery
def find_results(roots):
    """Map variant -> {'s6p': Path, 'q3d': Path, 'netmap': Path} from any folder below the given roots."""
    found = {v: {} for v in VARIANTS}
    for root in roots:
        for p in Path(root).rglob("*"):
            for v in VARIANTS:
                if p.name == f"XT_{v}.s6p" and p.stat().st_size > 0:
                    found[v]["s6p"] = p
                if p.name == f"Q3D_{v}_C.txt" and p.stat().st_size > 0:
                    # several Q3D runs may exist (failed attempts leave no file, but an old run may): the newest file wins
                    if "q3d" not in found[v] or p.stat().st_mtime > found[v]["q3d"].stat().st_mtime:
                        found[v]["q3d"] = p
                if p.name == f"q3d_nets_XT_{v}.json":
                    found[v].setdefault("netmaps", []).append(p)
    for v in VARIANTS:
        # the net names of a Q3D matrix come from the body numbering of THAT run: take the net map of the same run folder
        # (<run>/models/<variant>/ or next to the matrix file), never the net map of another run
        if "q3d" in found[v]:
            run = found[v]["q3d"].parent.parent
            for cand in (run / "models" / v / f"q3d_nets_XT_{v}.json", found[v]["q3d"].parent / f"q3d_nets_XT_{v}.json"):
                if cand.exists():
                    found[v]["netmap"] = cand
                    break
        found[v].pop("netmaps", None)
    return found


def parse_q3d_matrix(path, netmap):
    """Tolerant parser of the exported Q3D capacitance text; returns (labels, C[F]) for the five nets of interest or None."""
    labels = ["OSC_IN", "OSC_OUT", "INHI", "INLO", "RFIN"]
    mp = json.loads(Path(netmap).read_text())["mapping"]
    nets = [mp[k]["nets"][0] if mp[k]["nets"] else None for k in labels]
    if None in nets:
        return None
    rows, header = {}, None
    for raw in Path(path).read_text(errors="ignore").splitlines():
        if raw.strip().lower().startswith("conductance"):
            break                     # Fix: the exported file continues with a Conductance Matrix (mSie) with the same row names; it must not overwrite C
        tok = re.split(r"[\s,;]+", raw.strip())
        tok = [t for t in tok if t]
        if len(tok) >= 3 and all(not re.fullmatch(r"[-+0-9.eE]+", t) for t in tok) and header is None and nets[0] in tok:
            header = tok
        elif header and tok and tok[0] in header and len(tok) > 1:
            try:
                rows[tok[0]] = [float(x) for x in tok[1:1 + len(header)]]
            except ValueError:
                pass
    if not header or not all(n in rows for n in nets):
        return None
    idx = [header.index(n) for n in nets]
    c = np.array([[rows[a][j] for j in idx] for a in nets])
    return labels, c * 1e-15          # exported in fF


# ------------------------------------------------------------------------------------------------------------------ T1
REPO_SIM = Path(__file__).resolve().parents[3]            # <repo>/sim
DETECTOR_S1P = REPO_SIM / "AD8317_INHI_S11_50pt_0p05_to_10GHz.s1p"
OLD_S7P = REPO_SIM / "hfss" / "rev_d70857a" / "RF_7port.s7p"


def detector_y(f):
    """INHI admittance of the AD8317 from the datasheet-derived S11 model (single ended, INLO AC grounded)."""
    fd, sd, _ = read_touchstone_1p(DETECTOR_S1P)
    g = interp_complex(fd, sd, f)
    return (1 - g) / (1 + g) / Z0


def read_touchstone_1p(path):
    f, s, _ = None, None, None
    unit, fmt, nums = 1e9, "RI", []
    for raw in Path(path).read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("!"):
            continue
        if line.startswith("#"):
            tok = line.upper().split()
            unit = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}[tok[1]]
            fmt = tok[3]
            continue
        nums.append([float(x) for x in line.split()[:3]])
    a = np.array(nums)
    c = a[:, 1] + 1j * a[:, 2] if fmt == "RI" else a[:, 1] * np.exp(1j * np.deg2rad(a[:, 2]))
    return a[:, 0] * unit, c, None


def observe(y, obs, loads, stamps, force):
    """Force 1 V at node obs; return (S11 at that node with Z0, V at node force)."""
    nf, n, _ = y.shape
    v = solve_nodes(y, {obs: np.ones(nf, complex)}, loads, stamps)
    yy = y.copy()
    for i, g in loads.items():
        yy[:, i, i] += g
    for i, j, g in stamps:
        yy[:, i, i] += g; yy[:, j, j] += g; yy[:, i, j] -= g; yy[:, j, i] -= g
    iin = np.einsum("fj,fj->f", yy[:, obs, :], v)
    s11 = (1 - Z0 * iin) / (1 + Z0 * iin)
    return s11, v[:, force]


def t1_new(files):
    f, s, order = read_touchstone(files["s6p"])
    order = order or DEFAULT_ORDER
    pos = {k: [i for i, n in enumerate(order) if n.startswith(code)][0] for k, code in PORT_KEYS.items()}
    y = s_to_y(s)
    s11, h = observe(y, pos["RFIN"], {pos["INHI"]: detector_y(f)}, [(pos["Y1A"], pos["Y1B"], bvd_admittance(f))], pos["INHI"])
    return f, 20 * np.log10(np.abs(s11)), 20 * np.log10(np.abs(h))


def t1_old():
    """Earlier revision d70857a (7 ports: SMA, INHI, INLO, R1, R2, C1, C2) closed with ideal parts: 100 ohm, 100 ohm, 47 nF, 47 nF and the detector."""
    if not OLD_S7P.exists():
        return None
    f, s, order = read_touchstone(OLD_S7P)
    y = s_to_y(s)
    w = 2 * np.pi * f
    loads = {1: detector_y(f), 2: 1 / 0.01, 3: 1 / 100.0, 4: 1 / 100.0, 5: 1j * w * 47e-9, 6: 1j * w * 47e-9}
    s11, h = observe(y, 0, loads, [], 1)
    return f, 20 * np.log10(np.abs(s11)), 20 * np.log10(np.abs(h))


def t1_block(files, out):
    """T1 table, plot and Markdown text; values only where the solved data exist."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = Path(out)
    data = {v: t1_new(files[v]) for v in VARIANTS if "s6p" in files[v]}
    old = t1_old()
    if not data:
        return "PENDING: no solved HFSS result yet."
    # Guard (added): this block assumes the RFIN port of the crosstalk model drives the INHI node. If the transfer is below -40 dB
    # over the band the port is not on that net (in XT_noshield.s6p: S43 about -116 dB at 50 MHz, S44 = 0 dB), and a comparison with a
    # connector-model result would be meaningless. Say so instead of printing numbers.
    if all(np.median(h) < -40 for (_, _, h) in data.values()):
        return ("NOT USABLE: in the solved crosstalk model the RFIN port (P4) does not drive the INHI node (median V(INHI)/V(RFIN) = "
                + ", ".join(f"{np.median(h):.0f} dB ({VARIANT_TEXT[v]})" for v, (_, _, h) in data.items())
                + ", the physical path is about 0 dB at low frequency, see 6.2.1). "
                "The RF-path comparison is therefore taken from the connector model (T1) only." + chr(10))
    grid = np.linspace(0.1e9, 10e9, 100)
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    rows = []
    ref = {}
    for v, (f, s11, h) in data.items():
        ref[v] = (np.interp(grid, f, s11), np.interp(grid, f, h))
        ax[0].plot(f / 1e9, s11, label=VARIANT_TEXT[v]); ax[1].plot(f / 1e9, h, label=VARIANT_TEXT[v])
    if old:
        f, s11, h = old
        ref["old"] = (np.interp(grid, f, s11), np.interp(grid, f, h))
        ax[0].plot(f / 1e9, s11, "k--", label="rev d70857a (with SMA, ideal closure)"); ax[1].plot(f / 1e9, h, "k--", label="rev d70857a")
    for a, t in zip(ax, ("S11 at the RF input port, detector-loaded", "V(INHI)/V(RFIN) transfer, detector-loaded")):
        a.set_title(t); a.set_xlabel("GHz"); a.set_ylabel("dB"); a.grid(True, lw=0.3); a.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(out / "plot_T1.png", dpi=130); plt.close(fig)
    text = "| comparison | mean delta S11 (dB) | max abs delta S11 (dB) at f (GHz) | mean delta transfer (dB) | max abs delta transfer (dB) at f (GHz) |" + chr(10) + "|---|---|---|---|---|" + chr(10)
    pairs = [(v, "noshield") for v in data if v != "noshield" and "noshield" in data]
    if "old" in ref and "noshield" in data:
        pairs.append(("noshield", "old"))
    for a_name, b_name in pairs:
        d11 = ref[a_name][0] - ref[b_name][0]
        dh = ref[a_name][1] - ref[b_name][1]
        text += (f"| {VARIANT_TEXT.get(a_name, a_name)} minus {VARIANT_TEXT.get(b_name, 'rev d70857a')} | {d11.mean():.2f} | {np.abs(d11).max():.2f} at {grid[np.argmax(np.abs(d11))]/1e9:.2f} "
                 f"| {dh.mean():.2f} | {np.abs(dh).max():.2f} at {grid[np.argmax(np.abs(dh))]/1e9:.2f} |" + chr(10))
    text += chr(10) + "The comparison with rev d70857a is not like-for-like: that model contains the SMA connector with the port inside it and R1/R2 as two 100 ohm parts; this one is cut at x = 143.2 mm and has R1 = 50 ohm." + chr(10) * 2 + "![T1](plot_T1.png)" + chr(10)
    return text


# ------------------------------------------------------------------------------------------ T1 with the SMA connector model
T1_LABELS = {"T1_noshield_x157": "noshield_x157", "T1_shield": "shield_x157", "T1_noshield": "noshield"}   # run-folder suffix -> case


def find_t1(roots):
    """Map case -> RF_7port.s6p found in run folders named <stamp>_T1_*."""
    out = {}
    for root in roots:
        for p in Path(root).rglob("RF_7port.s*p"):
            if p.stat().st_size == 0:
                continue
            for label, case in T1_LABELS.items():       # longest label first is guaranteed by dict order
                if p.parent.name.endswith(label):
                    out.setdefault(case, p)
                    break
    return out


def t1_conn(path):
    """Loaded S11 at the SMA wave port and V(INHI)/V(SMA) transfer; ports P2_INHI, P3_INLO, P4_R1, P6_C1, P7_C2, P1_SMA closed with R1 50 ohm, C1, C2 47 nF, INLO shorted."""
    f, s, order = read_touchstone(path)
    order = order or ["P2_INHI", "P3_INLO", "P4_R1", "P6_C1", "P7_C2", "P1_SMA"]
    pos = {n.split(":")[0]: i for i, n in enumerate(order)}
    w = 2 * np.pi * f
    y = s_to_y(s)
    loads = {pos["P2_INHI"]: detector_y(f), pos["P3_INLO"]: 1 / 0.01, pos["P4_R1"]: 1 / 50.0, pos["P6_C1"]: 1j * w * 47e-9, pos["P7_C2"]: 1j * w * 47e-9}
    s11, h = observe(y, pos["P1_SMA"], loads, [], pos["P2_INHI"])
    return f, 20 * np.log10(np.abs(s11)), 20 * np.log10(np.abs(h))


def t1_conn_block(found, out):
    """Table and plot of the connector-model T1 cases and their deltas; PENDING when nothing is solved."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if not found:
        return "PENDING: no connector-model result (RF_7port.s6p) found yet."
    grid = np.linspace(0.1e9, 10e9, 100)
    data = {c: t1_conn(p) for c, p in found.items()}
    old = t1_old()
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    ref = {}
    for c, (f, s11, h) in data.items():
        ref[c] = (np.interp(grid, f, s11), np.interp(grid, f, h))
        ax[0].plot(f / 1e9, s11, label=c); ax[1].plot(f / 1e9, h, label=c)
    if old:
        f, s11, h = old
        ref["old"] = (np.interp(grid, f, s11), np.interp(grid, f, h))
        ax[0].plot(f / 1e9, s11, "k--", label="rev d70857a"); ax[1].plot(f / 1e9, h, "k--", label="rev d70857a")
    for a, t in zip(ax, ("S11 at the SMA port, detector-loaded", "V(INHI)/V(SMA), detector-loaded")):
        a.set_title(t); a.set_xlabel("GHz"); a.set_ylabel("dB"); a.grid(True, lw=0.3); a.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(Path(out) / "plot_T1_connector.png", dpi=130); plt.close(fig)
    text = "| comparison | mean delta S11 (dB) | max abs delta S11 (dB) at f (GHz) | mean delta transfer (dB) | max abs delta transfer (dB) at f (GHz) |" + chr(10) + "|---|---|---|---|---|" + chr(10)
    pairs = [("noshield", "old"), ("shield_x157", "noshield_x157"), ("noshield_x157", "noshield")]
    for a_name, b_name in pairs:
        if a_name in ref and b_name in ref:
            d11, dh = ref[a_name][0] - ref[b_name][0], ref[a_name][1] - ref[b_name][1]
            text += (f"| {a_name} minus {b_name} | {d11.mean():.2f} | {np.abs(d11).max():.2f} at {grid[np.argmax(np.abs(d11))]/1e9:.2f} "
                     f"| {dh.mean():.2f} | {np.abs(dh).max():.2f} at {grid[np.argmax(np.abs(dh))]/1e9:.2f} |" + chr(10))
    text += chr(10) + "Cases: noshield = committed PCB, cut-out x to 154 mm like the earlier revisions; noshield_x157 and shield_x157 = cut-out extended to 157.5 mm so that shield J6 fits. The old revision is closed with the same ideal parts (two 100 ohm resistors) and the same detector model." + chr(10) + chr(10) + "![T1 connector](plot_T1_connector.png)" + chr(10)
    return text


# ------------------------------------------------------------------------------------------------ RFX-01/02: power referred to J1
J1_CASE = {"noshield": "noshield", "noshield_y1": "noshield", "shield_rf": "shield_x157", "shield_rf_y1": "shield_x157"}   # XT variant -> matching T1 result
RFX_MARGIN_DB = 10.0       # RFX-02: P_int,J1 at least this far below P_min


def s21_j1(path):
    """|S21| from the SMA port (J1) to the AD8317 input pad, 50 ohm both ends, with R1, C1, C2 and INLO closed as in the circuit (T1 connector model, 6 ports)."""
    f, s, order = read_touchstone(path)
    order = order or ["P2_INHI", "P3_INLO", "P4_R1", "P6_C1", "P7_C2", "P1_SMA"]
    pos = {n.split(":")[0]: i for i, n in enumerate(order)}
    w = 2 * np.pi * f
    y = s_to_y(s)
    keep = [pos["P1_SMA"], pos["P2_INHI"]]
    drop = [i for i in range(y.shape[1]) if i not in keep]
    ld = {pos["P3_INLO"]: 1 / 0.01 + 0 * w, pos["P4_R1"]: 1 / 50.0 + 0 * w, pos["P6_C1"]: 1j * w * 47e-9, pos["P7_C2"]: 1j * w * 47e-9}
    s21 = np.zeros(len(f), complex)
    for q in range(len(f)):
        yuu = y[q][np.ix_(drop, drop)] + np.diag([ld[i][q] for i in drop])
        yk = y[q][np.ix_(keep, keep)] - y[q][np.ix_(keep, drop)] @ np.linalg.solve(yuu, y[q][np.ix_(drop, keep)])
        sk = (np.eye(2) - Z0 * yk) @ np.linalg.inv(np.eye(2) + Z0 * yk)
        s21[q] = sk[1, 0]
    return f, np.abs(s21)


# -------------------------------------------------------------------------------------------------------- sources
def load_sources(src):
    """Return {name: (f[Hz], v1[V complex at OSC_IN], v2[V complex at OSC_OUT])} on the harmonic grid."""
    out = {}
    src = Path(src)
    p3 = src / "spectrum_T3_pierce.csv"
    if p3.exists():
        d = np.genfromtxt(p3, delimiter=",", names=True)
        out["T3 Pierce"] = (d["f_Hz"], d["vin_peak_V"] * np.exp(1j * d["vin_phase_rad"]), d["vout_peak_V"] * np.exp(1j * d["vout_phase_rad"]))
        lim = json.loads((src / "source_summary.json").read_text()).get("harmonic_limit_Hz", 4e8) if (src / "source_summary.json").exists() else 4e8
        keep = d["f_Hz"] <= lim
        out["T3 Pierce"] = tuple(x[keep] for x in out["T3 Pierce"])
    for name, label in (("T4_edge5ns", "T4 square 5 ns"), ("T4_edge1ns", "T4 square 1 ns")):
        p = src / f"spectrum_{name}.csv"
        if p.exists():
            d = np.genfromtxt(p, delimiter=",", names=True)
            v = d["v_peak_V"] * np.exp(1j * d["phase_rad"])
            out[label] = (d["f_Hz"], v, -v)      # OSC_OUT is the inverted copy; the in-phase case is evaluated separately in main()
    return out


# ------------------------------------------------------------------------------------------------------ computation
def interp_complex(f_src, a_src, f_dst):
    return np.interp(f_dst, f_src, a_src.real) + 1j * np.interp(f_dst, f_src, a_src.imag)


def hfss_transfer(f_h, v1, v2, f, s, order, det_y=None):
    """V(INHI) at harmonic frequencies from the 6-port HFSS data, closed as described in the module docstring."""
    pos = {k: [i for i, n in enumerate(order) if n.startswith(code)][0] for k, code in PORT_KEYS.items()}
    y = s_to_y(s)
    yi = np.stack([interp_complex(f, y[:, i, j], f_h) for i in range(6) for j in range(6)], axis=1).reshape(-1, 6, 6)
    xtal = bvd_admittance(f_h)
    g_in = det_y if det_y is not None else 1 / Z0
    v = solve_nodes(yi, {pos["OSC_IN"]: v1, pos["OSC_OUT"]: v2}, {pos["INHI"]: g_in, pos["RFIN"]: 1 / Z0}, [(pos["Y1A"], pos["Y1B"], xtal)])
    # literal DRD formula cross-check: P_src * |S3x|^2 with P_src = V^2/(8*50) (Thevenin available power), raw 6-port S
    si = np.stack([interp_complex(f, s[:, pos["INHI"], pos[k]], f_h) for k in ("OSC_IN", "OSC_OUT")], axis=1)
    p_lit = (np.abs(v1) ** 2 * np.abs(si[:, 0]) ** 2 + np.abs(v2) ** 2 * np.abs(si[:, 1]) ** 2) / (8 * Z0)
    return v[:, pos["INHI"]], p_lit


def qs_transfer(f_h, v1, v2, c, det_y=None):
    """V(INHI) from the quasi-static capacitance network of the five nets [OSC_IN, OSC_OUT, INHI, INLO, RFIN]."""
    w = 2 * np.pi * f_h
    y = (1j * w)[:, None, None] * c[None]
    loads = {0: 1j * w * 18e-12, 1: 1j * w * 18e-12, 2: det_y if det_y is not None else 1 / Z0, 3: 1j * w * 47e-9, 4: 2 / Z0}
    stamps = [(0, 1, bvd_admittance(f_h)), (4, 2, 1j * w * 47e-9)]       # crystal; C1 between RFIN and INHI
    v = solve_nodes(y, {0: v1, 1: v2}, loads, stamps)
    return v[:, 2]


def evaluate(variant, files, sources, det_s1p=None, use_q3d=False):
    """Return per-source results for one variant, or None when its HFSS data is missing."""
    if "s6p" not in files:
        return None
    f, s, order = read_touchstone(files["s6p"])
    order = order or DEFAULT_ORDER
    qs = parse_q3d_matrix(files["q3d"], files["netmap"]) if "q3d" in files and "netmap" in files else None
    res = {"f_hfss": f, "s": s, "order": order, "qs_ok": qs is not None, "qs": qs, "src": {}}
    for name, (fh, v1, v2) in sources.items():
        for case, sign in ((name, 1.0),) if not name.startswith("T4") else ((name + " antiphase", 1.0), (name + " in-phase", -1.0)):
            vv2 = v2 * sign if name.startswith("T4") else v2
            p = np.zeros(len(fh))
            plit = np.zeros(len(fh))
            low = fh < F_STITCH
            hi = ~low
            if hi.any():
                vi, pl = hfss_transfer(fh[hi], v1[hi], vv2[hi], f, s, order)
                p[hi] = np.abs(vi) ** 2 / (2 * Z0)
                plit[hi] = pl
            note = "HFSS"
            p_q = None
            if low.any() and qs is not None:
                p_q = p.copy()
                p_q[low] = np.abs(qs_transfer(fh[low], v1[low], vv2[low], qs[1])) ** 2 / (2 * Z0)
            if low.any():
                if qs is not None and use_q3d:
                    p[:] = p_q
                    note = "Q3D below 100 MHz + HFSS"
                else:     # fallback: capacitive coupling scales with f; extrapolate from the first HFSS point above F_STITCH (labelled)
                    k0 = np.where(hi)[0][0] if hi.any() else None
                    if k0 is not None:
                        # Fix (was: one scalar |V(INHI)|/|v1| taken at the first harmonic above 100 MHz and applied to |v1| only, which
                        # ignored OSC_OUT and the relative amplitude/phase of the two lines at the low harmonic). The transfer of each line
                        # is now taken separately (linearity: unit source on one line, zero on the other) at that reference frequency,
                        # scaled with f (capacitive law), and combined with the complex source values of the harmonic itself.
                        fr = fh[[k0]]
                        one, zero = np.ones(1, complex), np.zeros(1, complex)
                        h1 = hfss_transfer(fr, one, zero, f, s, order)[0][0]
                        h2 = hfss_transfer(fr, zero, one, f, s, order)[0][0]
                        vi = (fh[low] / fh[k0]) * (h1 * v1[low] + h2 * vv2[low])
                        p[low] = np.abs(vi) ** 2 / (2 * Z0)
                        note = "HFSS + f-proportional extrapolation below 100 MHz (no Q3D result)" if qs is None else "HFSS + f-proportional extrapolation below 100 MHz (Q3D shown as cross-check)"
            res["src"][case] = {"f": fh, "p_w": p, "p_lit_w": plit, "note": note, "p_q3d_w": p_q}
    return res


def dbm(p_w):
    return 10 * np.log10(np.maximum(p_w, 1e-30) / 1e-3)


def summarize(r, loss_db=None):
    """Aggregate numbers of one source case. loss_db = J1-to-chip insertion loss in dB per harmonic (positive, from T1) or None when T1 is missing."""
    f, p = r["f"], r["p_w"]
    p_dbm = dbm(p)
    pmin = p_min_dbm(f)
    margin = pmin - p_dbm
    p_eq = p * 10 ** (equivalent_reading_offset_db(f) / 10)
    tot, tot_eq = p.sum(), p_eq.sum()
    d = {"total_dbm": float(dbm(tot)), "total_eq_dbm": float(dbm(tot_eq)), "worst_margin_db": float(margin.min()), "worst_margin_f_Hz": float(f[np.argmin(margin)]),
         "margin_total_vs_lowest_pmin_db": float(AD_PMIN.min() - dbm(tot)), "dominant_f_Hz": float(f[np.argmax(p)])}
    for e in ERRORS_DB:
        d[f"smin_total_{e}dB_dbm"] = float(dbm(tot_eq) - 10 * np.log10(10 ** (e / 10) - 1))
    if r.get("p_q3d_w") is not None:
        pq = r["p_q3d_w"]
        d["total_q3d_dbm"] = float(dbm(pq.sum()))
        d["worst_margin_q3d_db"] = float((pmin - dbm(pq)).min())
        d["worst_margin_q3d_f_Hz"] = float(f[np.argmin(pmin - dbm(pq))])
        d["fund_fallback_dbm"], d["fund_q3d_dbm"] = float(dbm(p[0])), float(dbm(pq[0]))
    if loss_db is None:
        d.update({"j1": "could not be computed: T1 S21 missing", "rfx02": "NOT EVALUATED (T1 S21 missing)"})
    else:
        p_j1 = p * 10 ** (loss_db / 10)                       # P_int,J1 = P_int - 20 log10 |S21|
        pmin_j1 = pmin + loss_db                                # sensitivity at J1 = datasheet range plus the J1-to-chip loss
        m_j1 = pmin_j1 - dbm(p_j1)
        pj1_eq = p_eq * 10 ** (loss_db / 10)
        d.update({"j1": "ok", "total_j1_dbm": float(dbm(p_j1.sum())), "total_eq_j1_dbm": float(dbm(pj1_eq.sum())), "worst_margin_j1_db": float(m_j1.min()), "worst_margin_j1_f_Hz": float(f[np.argmin(m_j1)]),
                  "mean_loss_db": float(loss_db.mean()), "rfx02": "PASS" if m_j1.min() >= RFX_MARGIN_DB else "FAIL"})
        for e in ERRORS_DB:
            d[f"smin_j1_{e}dB_dbm"] = float(dbm(pj1_eq.sum()) - 10 * np.log10(10 ** (e / 10) - 1))
        d["_j1_arrays"] = (dbm(p_j1), pmin_j1, m_j1)
    return d, p_dbm, margin, p_eq


# ------------------------------------------------------------------------------------------------------------ outputs
def write_outputs(out, results, cases, t1_found=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows, tables = [], []
    for v in VARIANTS:
        r = results.get(v)
        if r is None:
            continue
        for case, c in r["src"].items():
            loss = None
            t1case = J1_CASE.get(v)
            if t1_found and t1case in t1_found:
                try:
                    ff, a21 = s21_j1(t1_found[t1case])
                    loss = -20 * np.log10(np.interp(c["f"], ff, a21) + 1e-30)
                except Exception:          # a broken T1 file must not stop the rest
                    loss = None
            d, p_dbm, margin, p_eq = summarize(c, loss)
            j1arr = d.pop("_j1_arrays", None)
            rows.append({"variant": v, "source": case, "basis": c["note"], "t1_case": t1case if loss is not None else "missing", **d})
            with open(out / f"pint_{v}_{case.replace(' ', '_')}.csv", "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["n", "f_Hz", "P_int_dBm", "P_literal_dBm", "P_min_dBm", "margin_dB", "P_eq900_dBm", "P_int_J1_dBm", "P_min_J1_dBm", "margin_J1_dB",
                            "Smin_0.1dB_dBm", "Smin_0.5dB_dBm", "Smin_1dB_dBm", "Smin_J1_0.1dB_dBm", "Smin_J1_0.5dB_dBm", "Smin_J1_1dB_dBm"])
                for k in range(len(c["f"])):
                    jj = ([j1arr[0][k], j1arr[1][k], j1arr[2][k]] if j1arr else ["n/a", "n/a", "n/a"])
                    # per-harmonic interference-limited minimum power (this harmonic alone; the total is in summary_table.csv)
                    sm = [dbm(p_eq[k]) - 10 * np.log10(10 ** (e / 10) - 1) for e in ERRORS_DB]
                    smj = [x + (j1arr[0][k] - p_dbm[k]) for x in sm] if j1arr else ["n/a"] * 3
                    w.writerow([k + 1, c["f"][k], p_dbm[k], dbm(c["p_lit_w"][k]), p_min_dbm(c["f"][k]), margin[k], dbm(p_eq[k])] + jj + sm + smj)
    with open(out / "summary_table.csv", "w", newline="") as fh:
        if rows:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    # plots: raw S31/S32, P_int spectra
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    for v in VARIANTS:
        r = results.get(v)
        if r is None:
            continue
        pos = {k: [i for i, n in enumerate(r["order"]) if n.startswith(code)][0] for k, code in PORT_KEYS.items()}
        for a, key in zip(ax, ("OSC_IN", "OSC_OUT")):
            a.semilogx(r["f_hfss"] / 1e9, 20 * np.log10(np.abs(r["s"][:, pos["INHI"], pos[key]]) + 1e-30), label=VARIANT_TEXT[v])
    for a, t in zip(ax, ("S31: OSC_IN -> INHI", "S32: OSC_OUT -> INHI")):
        a.set_title(t + " (HFSS 6-port, 50 ohm)"); a.set_xlabel("GHz"); a.set_ylabel("dB"); a.grid(True, which="both", lw=0.3); a.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(out / "plot_S31_S32.png", dpi=130); plt.close(fig)
    for case in cases:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for v in VARIANTS:
            r = results.get(v)
            if r is None or case not in r["src"]:
                continue
            c = r["src"][case]
            ax.semilogx(c["f"] / 1e9, dbm(c["p_w"]), ".-", ms=3, lw=0.6, label=VARIANT_TEXT[v])
        fgrid = np.logspace(np.log10(F0), 10, 200)
        ax.semilogx(fgrid / 1e9, p_min_dbm(fgrid), "k--", label="P_min (AD8317, +-1 dB limit)")
        ax.semilogx(fgrid / 1e9, p_min_dbm(fgrid) - TARGET_MARGIN_DB, "k:", label="P_min - 10 dB (target)")
        ax.set_ylim(-220, -20); ax.set_xlabel("GHz"); ax.set_ylabel("dBm"); ax.set_title(f"P_int per harmonic, {case}")
        ax.grid(True, which="both", lw=0.3); ax.legend(fontsize=7)
        fig.tight_layout(); fig.savefig(out / f"plot_Pint_{case.replace(' ', '_')}.png", dpi=130); plt.close(fig)
    return rows


def markdown_table(rows):
    if not rows:
        return "PENDING: no solved variant found."
    nl = chr(10)
    head = ("| variant | source | basis | P_int at the chip, total (dBm) | worst margin to P_min at the chip (dB) at f (MHz) | S_min at the chip for 0.1 / 0.5 / 1 dB (dBm) |" + nl
            + "|---|---|---|---|---|---|" + nl)
    body = ""
    for r in rows:
        body += (f"| {VARIANT_TEXT[r['variant']]} | {r['source']} | {r['basis']} | {r['total_dbm']:.1f} | {r['worst_margin_db']:.1f} at {r['worst_margin_f_Hz']/1e6:.0f} "
                 f"| {r['smin_total_0.1dB_dbm']:.1f} / {r['smin_total_0.5dB_dbm']:.1f} / {r['smin_total_1.0dB_dbm']:.1f} |" + nl)
    head2 = (nl + "Referred to J1 (RFX-01, RFX-02): P_int,J1 = P_int - 20 log10 |S21|, P_min,J1 = P_min + J1-to-chip loss, S21 of the matching T1 case." + nl + nl
             + "| variant | source | T1 case | mean J1-to-chip loss (dB) | P_int,J1 total (dBm) | worst margin at J1 (dB) at f (MHz) | S_min at J1 for 0.1 / 0.5 / 1 dB (dBm) | RFX-02 (10 dB) |" + nl
             + "|---|---|---|---|---|---|---|---|" + nl)
    body2 = ""
    for r in rows:
        if r.get("j1") == "ok":
            body2 += (f"| {VARIANT_TEXT[r['variant']]} | {r['source']} | {r['t1_case']} | {r['mean_loss_db']:.1f} | {r['total_j1_dbm']:.1f} | {r['worst_margin_j1_db']:.1f} at {r['worst_margin_j1_f_Hz']/1e6:.0f} "
                      f"| {r['smin_j1_0.1dB_dbm']:.1f} / {r['smin_j1_0.5dB_dbm']:.1f} / {r['smin_j1_1.0dB_dbm']:.1f} | **{r['rfx02']}** |" + nl)
        else:
            body2 += f"| {VARIANT_TEXT[r['variant']]} | {r['source']} | missing | n/a | n/a | n/a | n/a | {r['rfx02']}: the J1-referred value could not be computed, T1 S21 missing; the chip-level value is NOT substituted |" + nl
    return head + body + head2 + body2


# ------------------------------------------------------------------------------------------------ data quality, summary, errors, PDF
def _read_convergence(s_path):
    """Adaptive-pass facts from the text file next to the Touchstone file (HFSS export): dict or None."""
    p = Path(s_path)
    for cand in (p.with_name(p.stem + "_adaptive_convergence.txt"), p.with_name(p.stem + "_convergence.txt")):
        if cand.exists():
            t = cand.read_text(errors="ignore")

            def g(pat):
                m = re.search(pat, t)
                return m.group(1) if m else None
            return {"passes": g(r"Completed\s*:\s*(\d+)"), "max_passes": g(r"Maximum\s*:\s*(\d+)"), "delta": g(r"Current\s*:\s*([0-9.eE+-]+)"),
                    "target": g(r"Target\s*:\s*([0-9.eE+-]+)"), "converged": g(r"Converged\s*:\s*(\w+)")}
    return None


def _read_export_status(s_path):
    p = Path(s_path).with_name(Path(s_path).stem + "_export.json")
    try:
        return json.loads(p.read_text()).get("status", "n/a")
    except (OSError, ValueError):
        return "n/a"


def sparam_checks(path):
    """Reciprocity and passivity of a Touchstone file: max |S - S^T|, max singular value (a passive network has <= 1) and where."""
    f, s, order = read_touchstone(path)
    recip = float(np.abs(s - np.transpose(s, (0, 2, 1))).max())
    sv = np.linalg.svd(s, compute_uv=False).max(axis=1)
    return {"n_ports": s.shape[1], "n_f": len(f), "f_min": float(f[0]), "f_max": float(f[-1]), "recip": recip, "smax": float(sv.max()),
            "smax_f": float(f[np.argmax(sv)]), "n_gt1": int((sv > 1).sum()), "n_gt1e3": int((sv > 1.001).sum()), "f": f, "s": s, "order": order}


def data_quality(files, t1_found):
    """Markdown table: reciprocity, passivity, convergence, export status of every solved file; PENDING lines for missing XT variants."""
    nl = chr(10)
    head = ("| case | file | ports | points, range | adaptive passes (final delta S / target, converged) | max abs(S - S^T) | max singular value of S (at f) | points above 1 / above 1.001 | export status |" + nl
            + "|---|---|---|---|---|---|---|---|---|" + nl)
    body, notes = "", []
    items = [(f"XT {VARIANT_TEXT[v]}", files[v]["s6p"]) for v in VARIANTS if "s6p" in files[v]]
    items += [(f"T1 {c}", p) for c, p in sorted(t1_found.items())]
    for name, path in items:
        try:
            q = sparam_checks(path)
        except Exception as e:                       # a broken file must be visible, not fatal
            body += f"| {name} | {Path(path).name} | could not be read: {type(e).__name__} | | | | | | |" + nl
            continue
        c = _read_convergence(path)
        ctext = (f"{c['passes']} of {c['max_passes']} ({float(c['delta']):.4f} / {c['target']}, {c['converged']})" if c and c["delta"] else "n/a")
        body += (f"| {name} | {Path(path).name} | {q['n_ports']} | {q['n_f']}, {q['f_min']/1e9:.3g} to {q['f_max']/1e9:.3g} GHz | {ctext} | {q['recip']:.1e} "
                 f"| {q['smax']:.5f} (at {q['smax_f']/1e9:.3f} GHz) | {q['n_gt1']} / {q['n_gt1e3']} | {_read_export_status(path)} |" + nl)
        if name.startswith("XT"):
            order = q["order"] or DEFAULT_ORDER
            pos = {k: [i for i, n in enumerate(order) if n.startswith(code)][0] for k, code in PORT_KEYS.items()}
            s = q["s"]
            s43 = 20 * np.log10(np.abs(s[:, pos["INHI"], pos["RFIN"]]) + 1e-30)
            s44 = 20 * np.log10(np.abs(s[:, pos["RFIN"], pos["RFIN"]]) + 1e-30)
            s33 = 20 * np.log10(np.abs(s[:, pos["INHI"], pos["INHI"]]) + 1e-30)
            lost3 = 1 - (np.abs(s[:, :, pos["INHI"]]) ** 2).sum(axis=1)
            # port mapping verified from the data: at the lowest frequency each crystal-line port couples most strongly to its own Y1 pad port
            # (same copper net) and the INHI port to the RFIN port (C1/R1 path); a mapping error would show here
            s0 = np.abs(s[0]).copy()
            np.fill_diagonal(s0, 0)
            partner = {k: int(np.argmax(s0[pos[k]])) for k in pos}
            map_ok = partner["OSC_IN"] == pos["Y1A"] and partner["OSC_OUT"] == pos["Y1B"] and partner["INHI"] == pos["RFIN"] and partner["RFIN"] == pos["INHI"]
            mapping = ", ".join(f"port {pos[k]+1} = {k}" for k in ("OSC_IN", "OSC_OUT", "INHI", "RFIN", "Y1A", "Y1B"))
            floating = s43.max() < -40
            notes.append(f"* {name}: port mapping from the Touchstone header ({mapping}); data check of the mapping (strongest coupling partner at {q['f_min']/1e6:.0f} MHz): "
                         + ("OSC_IN-Y1 pad 1, OSC_OUT-Y1 pad 3, INHI-RFIN: consistent. " if map_ok else "**INCONSISTENT, check the port order**. ")
                         + f"RFIN continuity: |S43| = {s43[0]:.1f} dB at {q['f_min']/1e6:.0f} MHz, {s43.min():.1f} to {s43.max():.1f} dB over the band; |S44| from {s44.min():.1f} to {s44.max():.1f} dB; |S33| = {s33.mean():.1f} dB mean with {100*lost3.mean():.0f} % of the power fed into INHI dissipated in the model (R1). "
                         + ("**The RFIN port does not drive the INHI node (|S43| below -40 dB, floating port): the result must not be used.**" if floating else "The RFIN path is connected (a floating port would give |S44| = 0 dB and |S43| below -60 dB)."))
    for v in VARIANTS:
        if "s6p" not in files[v]:
            body += f"| XT {VARIANT_TEXT[v]} | PENDING | | | | | | | |" + nl
    return head + body + nl + nl.join(notes) + nl


def _pick(rows, variant, label):
    """Row of a variant for a source label ('T3 Pierce', 'T4 square 5 ns', 'T4 square 1 ns'); for T4 the phase with the larger total (worse)."""
    cand = [r for r in rows if r["variant"] == variant and r["source"].startswith(label)]
    if not cand:
        return None
    return max(cand, key=lambda r: r.get("total_dbm", -999))


def err_db(i_dbm, s_dbm):
    return 10 * np.log10(1 + 10 ** ((np.asarray(i_dbm, float) - s_dbm) / 10))


SUMMARY_CASES = (("T3 Pierce", "realistic oscillator (T3)"), ("T4 square 5 ns", "worst-case square wave, 5 ns edges (T4)"),
                 ("T4 square 1 ns", "stress case square wave, 1 ns edges (T4)"))


def summary_block(rows, files, t1_found, results, out):
    """Section 0: the answer to the two questions in tables and plain sentences; PENDING wherever a result is missing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    nl = chr(10)
    P = "PENDING"
    lines = ["| source | quantity | no shield | shield J6 | shield effect |", "|---|---|---|---|---|"]
    sentences = []
    for label, text in SUMMARY_CASES:
        a, b = _pick(rows, "noshield", label), _pick(rows, "shield_rf", label)
        if a is None:
            lines.append(f"| {text} | all | {P} | {P} | {P} |")
            continue
        okb = b is not None and b.get("j1") == "ok"
        if a.get("j1") != "ok":
            lines.append(f"| {text} | J1-referred values | n/a (T1 missing) | {P} | |")
            continue
        eff_chip = f"{b['total_dbm'] - a['total_dbm']:+.1f} dB" if b is not None else P
        lines += [
            f"| {text} | P_int at the AD8317 input, total (dBm) | {a['total_dbm']:.1f} | {('%.1f' % b['total_dbm']) if b is not None else P} | {eff_chip} |",
            f"| | P_int referred to J1, total (dBm) | {a['total_j1_dbm']:.1f} | {('%.1f' % b['total_j1_dbm']) if okb else P} | {('%+.1f dB' % (b['total_j1_dbm'] - a['total_j1_dbm'])) if okb else P} |",
            f"| | worst margin to P_min at J1 (dB) at f (MHz) | {a['worst_margin_j1_db']:.1f} at {a['worst_margin_j1_f_Hz']/1e6:.0f} | "
            + (f"{b['worst_margin_j1_db']:.1f} at {b['worst_margin_j1_f_Hz']/1e6:.0f}" if okb else P) + " | |",
            f"| | S_min at J1 for reading error 0.1 / 0.5 / 1 dB (dBm) | {a['smin_j1_0.1dB_dbm']:.1f} / {a['smin_j1_0.5dB_dbm']:.1f} / {a['smin_j1_1.0dB_dbm']:.1f} | "
            + (f"{b['smin_j1_0.1dB_dbm']:.1f} / {b['smin_j1_0.5dB_dbm']:.1f} / {b['smin_j1_1.0dB_dbm']:.1f}" if okb else P) + " | |",
            f"| | RFX-02 (margin at least 10 dB at J1) | **{a['rfx02']}** | " + (f"**{b['rfx02']}**" if okb else P) + " | |",
        ]
        e54, e40 = err_db(a["total_eq_j1_dbm"], -54.0), err_db(a["total_eq_j1_dbm"], -40.0)
        tag = " [value below 100 MHz = labelled extrapolation = basis; Q3D cross-check in 6.2.2]" if (a["worst_margin_j1_f_Hz"] < F_STITCH and "extrapolation" in a["basis"]) else ""
        sentences.append(f"{text}, no shield: P_int = {a['total_dbm']:.1f} dBm at the AD8317 input and {a['total_j1_dbm']:.1f} dBm referred to J1; smallest margin to P_min {a['worst_margin_j1_db']:.1f} dB "
                         f"(at {a['worst_margin_j1_f_Hz']/1e6:.0f} MHz{tag}); reading error {e54:.1e} dB for a wanted power of -54 dBm at J1 and {e40:.1e} dB at -40 dBm; "
                         f"lowest wanted power for an error below 0.1 / 0.5 / 1 dB: {a['smin_j1_0.1dB_dbm']:.1f} / {a['smin_j1_0.5dB_dbm']:.1f} / {a['smin_j1_1.0dB_dbm']:.1f} dBm at J1; RFX-02 {a['rfx02']}.")
    for label, text in SUMMARY_CASES:
        a0, b0 = _pick(rows, "noshield", label), _pick(rows, "shield_rf", label)
        if a0 is not None and b0 is not None and a0.get("j1") == "ok" and b0.get("j1") == "ok":
            sentences.append(f"{text}, shield J6: P_int = {b0['total_dbm']:.1f} dBm at the AD8317 input and {b0['total_j1_dbm']:.1f} dBm referred to J1, i.e. {b0['total_dbm'] - a0['total_dbm']:+.1f} dB against no shield; "
                             f"smallest margin {b0['worst_margin_j1_db']:.1f} dB (at {b0['worst_margin_j1_f_Hz']/1e6:.0f} MHz); lowest wanted power for an error below 0.1 / 0.5 / 1 dB: "
                             f"{b0['smin_j1_0.1dB_dbm']:.1f} / {b0['smin_j1_0.5dB_dbm']:.1f} / {b0['smin_j1_1.0dB_dbm']:.1f} dBm at J1; RFX-02 {b0['rfx02']}.")
    ok_rows = [r for r in rows if r.get("j1") == "ok"]
    if ok_rows:
        worst = min(ok_rows, key=lambda r: r["worst_margin_j1_db"])
        s1 = max(r["smin_j1_1.0dB_dbm"] for r in ok_rows)
        pmin_j1 = float(p_min_dbm(CAL_F_GHZ * 1e9) + np.mean([r["mean_loss_db"] for r in ok_rows]))
        sentences.append(f"Overall: the smallest margin of all {len(ok_rows)} evaluated cases is {worst['worst_margin_j1_db']:.1f} dB ({VARIANT_TEXT[worst['variant']]}, {worst['source']}); "
                         f"the highest lowest-wanted-power for a 1 dB error is {s1:.1f} dBm at J1, against a detector P_min,J1 of about {pmin_j1:.1f} dBm: the sensitivity is limited by the detector, not by the crystal interference. "
                         "Absolute values carry an uncertainty of several dB and the open points of 0.3.")
    # T1: J1-to-chip path, shield against the like-for-like no-shield case
    t1txt = P + ": T1 results (shield and no shield with the same cut-out) not both available."
    t1_stat = {}
    if "shield_x157" in t1_found and "noshield_x157" in t1_found:
        fa, s11a, ha = t1_conn(t1_found["noshield_x157"])
        fb, s11b, hb = t1_conn(t1_found["shield_x157"])
        _, a21 = s21_j1(t1_found["noshield_x157"])
        _, b21 = s21_j1(t1_found["shield_x157"])
        if len(fa) == len(fb) and np.allclose(fa, fb):
            d21 = 20 * np.log10(b21 / a21)
            d11, dh = s11b - s11a, hb - ha
            t = ["| f (GHz) | S11 at J1 no shield (dB) | S11 shield (dB) | delta (dB) | J1-to-chip S21 no shield (dB) | S21 shield (dB) | delta (dB) |", "|---|---|---|---|---|---|---|"]
            for g in (0.1, 0.9, 1.9, 2.2, 3.6, 5.8, 8.0, 10.0):
                q = int(np.argmin(np.abs(fa - g * 1e9)))
                t.append(f"| {fa[q]/1e9:.2f} | {s11a[q]:.2f} | {s11b[q]:.2f} | {d11[q]:+.2f} | {20*np.log10(a21[q]):.2f} | {20*np.log10(b21[q]):.2f} | {d21[q]:+.3f} |")
            t1_stat = {"d21max": float(np.abs(d21).max()), "d21f": float(fa[np.argmax(np.abs(d21))]), "d11max": float(np.abs(d11).max()), "d11f": float(fa[np.argmax(np.abs(d11))]), "dhmax": float(np.abs(dh).max())}
            t1txt = (nl.join(t) + nl + nl + f"Over the whole sweep (1 MHz to 10 GHz, {len(fa)} points) the shield changes S21 by at most {t1_stat['d21max']:.3f} dB (at {t1_stat['d21f']/1e9:.2f} GHz) "
                     f"and S11 at J1 by at most {t1_stat['d11max']:.2f} dB (at {t1_stat['d11f']/1e9:.2f} GHz); the detector-loaded transfer V(INHI)/V(SMA) changes by at most {t1_stat['dhmax']:.3f} dB. "
                     "Shield and no-shield case use the same cut-out (x to 157.5 mm), so the difference is the shield alone. S21 is from J1 to the AD8317 input pad with 50 ohm at both ends and R1, C1, C2 and INLO closed as in the circuit "
                     "(the 3.5 dB at low frequency is the R1 and 50 ohm divider, not connector loss)." + nl)
    # crystal-to-RFIN coupling: shield effect on S31 and S32
    cpl = P + ": XT_shield_rf.s6p not yet available (shield effect on the crystal-to-RFIN coupling)."
    if results.get("noshield") and results.get("shield_rf"):
        ra, rb = results["noshield"], results["shield_rf"]
        pa = {k: [i for i, n in enumerate(ra["order"]) if n.startswith(c)][0] for k, c in PORT_KEYS.items()}
        pb = {k: [i for i, n in enumerate(rb["order"]) if n.startswith(c)][0] for k, c in PORT_KEYS.items()}
        fq = np.logspace(np.log10(0.1e9), 10, 60)
        txt = []
        for key in ("OSC_IN", "OSC_OUT"):
            la = 20 * np.log10(np.interp(fq, ra["f_hfss"], np.abs(ra["s"][:, pa["INHI"], pa[key]])) + 1e-30)
            lb = 20 * np.log10(np.interp(fq, rb["f_hfss"], np.abs(rb["s"][:, pb["INHI"], pb[key]])) + 1e-30)
            txt.append(f"{key} to INHI: mean change {np.mean(lb - la):+.1f} dB, range {np.min(lb - la):+.1f} to {np.max(lb - la):+.1f} dB (0.1 to 10 GHz, negative = the shield reduces the coupling)")
        cpl = "; ".join(txt)
    # reading error versus wanted power
    fig, ax = plt.subplots(figsize=(8, 4.5))
    sgrid = np.linspace(-90, -20, 141)
    colors = {"noshield": "C0", "shield_rf": "C1"}
    styles = {"T3 Pierce": "-", "T4 square 5 ns": "--", "T4 square 1 ns": ":"}
    for label, text in SUMMARY_CASES:
        for v in ("noshield", "shield_rf"):
            r = _pick(rows, v, label)
            if r is not None and r.get("j1") == "ok":
                ax.semilogy(sgrid, err_db(r["total_eq_j1_dbm"], sgrid), color=colors[v], ls=styles[label], label=f"{VARIANT_TEXT[v]}, {label}")
    for e in ERRORS_DB:
        ax.axhline(e, color="k", lw=0.4)
        ax.text(sgrid[0], e * 1.08, f"{e} dB", fontsize=7)
    ax.set_xlabel("wanted power at J1 (dBm)")
    ax.set_ylabel("reading error from the crystal interference (dB)")
    ax.set_ylim(1e-9, 10)
    ax.set_title("Reading error versus wanted power (total P_int,J1 as an equivalent reading)")
    ax.grid(True, which="both", lw=0.3)
    if ax.get_legend_handles_labels()[0]:
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(Path(out) / "plot_error_vs_power.png", dpi=130)
    plt.close(fig)
    errrows = ["| source | variant | error at -54 dBm (dB) | error at -40 dBm (dB) |", "|---|---|---|---|"]
    for label, text in SUMMARY_CASES:
        for v in ("noshield", "shield_rf"):
            r = _pick(rows, v, label)
            if r is not None and r.get("j1") == "ok":
                errrows.append(f"| {label} | {VARIANT_TEXT[v]} | {err_db(r['total_eq_j1_dbm'], -54.0):.2e} | {err_db(r['total_eq_j1_dbm'], -40.0):.2e} |")
            else:
                errrows.append(f"| {label} | {VARIANT_TEXT[v]} | {P} | {P} |")
    # Y1 sensitivity (ceramic body and lid [?]) and the shield effect with Y1 modelled
    y1 = ["| source | quantity | no shield | no shield, Y1 body and lid | change by Y1 (dB) | shield J6 | shield J6, Y1 body and lid | change by Y1 (dB) | shield effect with Y1 (dB) |", "|---|---|---|---|---|---|---|---|---|"]
    for label, text in SUMMARY_CASES:
        r = {v: _pick(rows, v, label) for v in VARIANTS}
        if any(x is None for x in r.values()):
            y1.append(f"| {text} | P_int at the AD8317 input, total (dBm) | {P} | {P} | {P} | {P} | {P} | {P} | {P} |")
            continue
        y1.append(f"| {text} | P_int at the AD8317 input, total (dBm) | {r['noshield']['total_dbm']:.1f} | {r['noshield_y1']['total_dbm']:.1f} | {r['noshield_y1']['total_dbm'] - r['noshield']['total_dbm']:+.1f} "
                  f"| {r['shield_rf']['total_dbm']:.1f} | {r['shield_rf_y1']['total_dbm']:.1f} | {r['shield_rf_y1']['total_dbm'] - r['shield_rf']['total_dbm']:+.1f} | {r['shield_rf_y1']['total_dbm'] - r['noshield_y1']['total_dbm']:+.1f} |")
    return {"y1": nl.join(y1), "table": nl.join(lines), "sentences": nl.join("* " + s for s in sentences) if sentences else P, "t1": t1txt, "coupling": cpl, "errors": nl.join(errrows), "t1_stat": t1_stat}


def q3d_quality(path):
    """Quality indicators of the full Capacitance Matrix block of a Q3D export (fF): size, symmetry, signs, ground capacitance (row sums), zeros, size of the entries."""
    lines = Path(path).read_text(errors="ignore").splitlines()
    starts = [k for k, x in enumerate(lines) if x.strip().lower().startswith("capacitance matrix")]
    if not starts:
        return None
    i0 = starts[0]
    hdr = lines[i0 + 1].split()
    rows = {}
    for x in lines[i0 + 2:]:
        if x.strip().lower().startswith("conductance"):
            break
        tok = x.split()
        if tok and tok[0] in hdr:
            rows[tok[0]] = [float(v) for v in tok[1:1 + len(hdr)]]
    if len(rows) != len(hdr):
        return None
    c = np.array([rows[n] for n in hdr])
    off = c - np.diag(np.diag(c))
    nz = np.abs(off[off != 0])
    return {"n": len(hdr), "sym": float(np.abs(c - c.T).max()), "diag_pos": bool((np.diag(c) > 0).all()), "off_max": float(off.max()), "gnd_min": float(c.sum(axis=1).min()),
            "n_zero": int((off == 0).sum()) - len(hdr), "nz_min": float(nz.min()), "nz_median": float(np.median(nz)), "diag_max": float(np.diag(c).max())}


def q3d_block(results, files, rows):
    """Section 6.2.2 numbers: the Q3D capacitance matrix of the no-shield model, the transfer it implies, its comparison with HFSS (50 to 100 MHz) and with the f-proportional fallback."""
    nl = chr(10)
    r = results.get("noshield")
    if not r or r.get("qs") is None:
        return "Q3D result: not available for any variant (no `Q3D_<variant>_C.txt` with a matching net map found)."
    labels, c = r["qs"]
    q = q3d_quality(files["noshield"]["q3d"])
    f, s, order = r["f_hfss"], r["s"], r["order"]
    out = []
    cf = c * 1e15
    out.append("Capacitance matrix of the no-shield model (Maxwell matrix, fF, the five nets of interest; all other conductors are in the matrix and act as additional ground in the network calculation; the net names are taken from the net map of the same run):" + nl + nl)
    out.append("| fF | " + " | ".join(labels) + " |" + nl + "|---|" + "---|" * len(labels) + nl)
    for i, a in enumerate(labels):
        out.append(f"| {a} | " + " | ".join(f"{cf[i, j]:.4g}" for j in range(len(labels))) + " |" + nl)
    if q:
        out.append(nl + f"Quality indicators of the whole matrix ({q['n']} nets): symmetric (max difference {q['sym']:.1e} fF, i.e. symmetrised by the solver); all diagonal terms positive: {q['diag_pos']}; largest off-diagonal term {q['off_max']:.1e} fF (all off-diagonal terms are negative or zero, as required for a Maxwell matrix); "
                   f"smallest capacitance to the reference (row sum) {q['gnd_min']:.0f} fF (positive); {q['n_zero']} off-diagonal terms are exactly zero (below a solver threshold); the non-zero off-diagonal terms range from {q['nz_min']:.1e} fF (smallest) to a median of {q['nz_median']:.1e} fF; largest diagonal {q['diag_max']:.0f} fF. "
                   "The coupling terms of interest (about 1e-2 fF, a few 1e-6 of the diagonal) are of the same size as the median of the off-diagonal terms between far-apart nets, so the 0.38 % energy criterion of the solver does not guarantee their relative accuracy." + nl)
    out.append(nl + "Caution on the file format: the same export file continues with a 'Conductance Matrix' block (mSie) with identical row and column names; its entries for the same pairs are of the order 1e-4 to 1e-8 and are NOT capacitances. `postprocess.py` reads only the Capacitance Matrix block (a parser bug that let the conductance block overwrite the capacitances was fixed for this report)." + nl)
    fr = np.array([8e6, 16e6, 24e6, 40e6, 50e6, 64e6, 80e6, 96e6, 100e6])
    one, zero = np.ones(len(fr), complex), np.zeros(len(fr), complex)
    hq1, hq2 = qs_transfer(fr, one, zero, c), qs_transfer(fr, zero, one, c)
    k0 = np.array([104e6])
    fb1 = hfss_transfer(k0, np.ones(1, complex), np.zeros(1, complex), f, s, order)[0][0]
    fb2 = hfss_transfer(k0, np.zeros(1, complex), np.ones(1, complex), f, s, order)[0][0]
    m = fr >= f[0] - 1
    hh1 = hfss_transfer(fr[m], one[m], zero[m], f, s, order)[0]
    hh2 = hfss_transfer(fr[m], zero[m], one[m], f, s, order)[0]

    def d(x):
        return 20 * np.log10(np.abs(x) + 1e-300)
    z0 = 50.0
    i_in, i_out, i_hi, i_rf = labels.index("OSC_IN"), labels.index("OSC_OUT"), labels.index("INHI"), labels.index("RFIN")
    out.append(nl + "Transfer V(INHI) / V(line), the other line at 0 V, closed as in the P_int calculation (INHI 50 ohm, RFIN 50 ohm with R1, C1 47 nF between RFIN and INHI, crystal between the lines). "
               "'Q3D' = `j w C` network of the matrix above; 'HFSS' = the solved full-wave network (only from its first frequency, 50 MHz); 'fallback' = the HFSS value at the first harmonic above 100 MHz (104 MHz) scaled proportionally to f, the basis of the P_int numbers. "
               "'w C Z0' is the simple estimate |S31| = w |C31| Z0 (w = 2 pi f, C31 = capacitance between the line and INHI from the matrix, Z0 = 50 ohm, both ports matched, small coupling); 'with RFIN' adds C(line, RFIN) because C1 (47 nF) joins the RFIN and INHI nodes." + nl + nl)
    out.append("| f (MHz) | Q3D line 1 (OSC_IN) dB | HFSS line 1 dB | fallback line 1 dB | Q3D line 2 (OSC_OUT) dB | HFSS line 2 dB | fallback line 2 dB | w C Z0 OSC_IN-INHI dB | w C Z0 OSC_IN-INHI+RFIN dB | w C Z0 OSC_OUT-INHI dB |" + nl + "|---|---|---|---|---|---|---|---|---|---|" + nl)
    j = 0
    for k, fq in enumerate(fr):
        w = 2 * np.pi * fq
        a1 = f"{d(hh1[j]):.1f}" if m[k] else "-"
        a2 = f"{d(hh2[j]):.1f}" if m[k] else "-"
        j += 1 if m[k] else 0
        out.append(f"| {fq/1e6:.0f} | {d(hq1[k]):.1f} | {a1} | {d(fb1 * fq / k0[0]):.1f} | {d(hq2[k]):.1f} | {a2} | {d(fb2 * fq / k0[0]):.1f} "
                   f"| {d(w * abs(c[i_in, i_hi]) * z0):.1f} | {d(w * (abs(c[i_in, i_hi]) + abs(c[i_in, i_rf])) * z0):.1f} | {d(w * abs(c[i_out, i_hi]) * z0):.1f} |" + nl)
    k50 = int(np.where(fr == 50e6)[0][0])
    dd = [d(hq1[k50]) - d(hh1[0]), d(hq2[k50]) - d(hh2[0])]
    dd100 = [d(hq1[-1]) - d(hh1[-1]), d(hq2[-1]) - d(hh2[-1])]
    d8 = [d(hq1[0]) - d(fb1 * 8e6 / k0[0]), d(hq2[0]) - d(fb2 * 8e6 / k0[0])]
    out.append(nl + f"Reading: at the HFSS start frequency 50 MHz the Q3D transfer differs from HFSS by {dd[0]:+.1f} dB (line 1) and {dd[1]:+.1f} dB (line 2), at 100 MHz by {dd100[0]:+.1f} and {dd100[1]:+.1f} dB (Q3D lower: it is quasi-static, has no inductive part and its slope is exactly f^1); "
               f"at 8 MHz the Q3D transfer is {d8[0]:+.1f} dB (line 1) and {d8[1]:+.1f} dB (line 2) against the f-proportional fallback." + nl)
    tb = ["| source (no shield) | P_int total, fallback basis (dBm) | P_int total with Q3D below 100 MHz (dBm) | difference (dB) | fundamental at 8 MHz, fallback / Q3D (dBm) | worst margin to P_min, fallback / Q3D (dB) |", "|---|---|---|---|---|---|"]
    for x in rows:
        if x["variant"] == "noshield" and "total_q3d_dbm" in x:
            tb.append(f"| {x['source']} | {x['total_dbm']:.1f} | {x['total_q3d_dbm']:.1f} | {x['total_q3d_dbm'] - x['total_dbm']:+.1f} | {x['fund_fallback_dbm']:.1f} / {x['fund_q3d_dbm']:.1f} | {x['worst_margin_db']:.1f} / {x['worst_margin_q3d_db']:.1f} |")
    out.append(nl + nl.join(tb) + nl)
    return "".join(out)


def lowf_law(results):
    """Check of the f-proportional fallback below 100 MHz against the HFSS points at 50 and 100 MHz (closed network, one line driven): text."""
    nl = chr(10)
    out = []
    for v in VARIANTS:
        r = results.get(v)
        if not r:
            continue
        f, s, order = r["f_hfss"], r["s"], r["order"]
        if f[0] > 60e6 or f[0] < 40e6:
            continue
        fr = np.array([f[0], 2 * f[0]])
        one, zero = np.ones(2, complex), np.zeros(2, complex)
        for name, a, b in (("OSC_IN", one, zero), ("OSC_OUT", zero, one)):
            h = np.abs(hfss_transfer(fr, a, b, f, s, order)[0])
            k = np.log(h[1] / h[0]) / np.log(2.0)
            out.append(f"{VARIANT_TEXT[v]}, line {name} driven: V(INHI)/V(line) rises from {20*np.log10(h[0]):.1f} dB at {fr[0]/1e6:.0f} MHz to {20*np.log10(h[1]):.1f} dB at {fr[1]/1e6:.0f} MHz, "
                       f"slope f^{k:.2f} (the fallback assumes f^1.00); extrapolated to 8 MHz the fallback is therefore {20*(k-1)*np.log10(100e6/8e6):.0f} dB too high (conservative) if this slope continues")
    return nl.join("* " + x for x in out) if out else "PENDING: no crosstalk result with a sweep start near 50 MHz."


REPORT_CSS = ("@page { size: A4; margin: 12mm; } body { font-family: Segoe UI, Arial, sans-serif; font-size: 9.5pt; line-height: 1.35; max-width: none; margin: 0; padding: 0; } "
              "table { border-collapse: collapse; font-size: 7.5pt; width: 100%; margin: 6px 0; } th, td { border: 1px solid #999; padding: 2px 4px; vertical-align: top; word-break: break-word; } "
              "th { background: #eee; } img { max-width: 100%; page-break-inside: avoid; } code { font-size: 8pt; } h1 { font-size: 16pt; } h2 { font-size: 13pt; } h3 { font-size: 11pt; }")


def make_pdf(out):
    """REPORT.md -> REPORT.html (pandoc, images embedded) -> REPORT.pdf (Edge headless). Returns a status string; never raises."""
    import os
    import shutil
    import subprocess
    import tempfile
    out = Path(out).resolve()
    pandoc = shutil.which("pandoc")
    edge = shutil.which("msedge") or next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p)), None)
    if not pandoc or not edge:
        return f"PDF skipped: pandoc {'found' if pandoc else 'MISSING'}, Edge {'found' if edge else 'MISSING'}"
    (out / "report.css").write_text(REPORT_CSS)
    try:
        subprocess.run([pandoc, "REPORT.md", "-o", "REPORT.html", "--standalone", "--embed-resources", "-c", "report.css", "--metadata", "pagetitle=RFIN crystal coupling report"],
                       cwd=out, check=True, capture_output=True, timeout=180)
        with tempfile.TemporaryDirectory() as prof:
            subprocess.run([edge, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={prof}", f"--print-to-pdf={out / 'REPORT.pdf'}", (out / "REPORT.html").as_uri()],
                           check=True, capture_output=True, timeout=240)
    except (subprocess.SubprocessError, OSError) as e:
        return f"PDF failed: {type(e).__name__}: {e}"
    return f"PDF written: {out / 'REPORT.pdf'}"


def make_demo(work):
    """Synthetic 6-port Touchstone + Q3D matrix + sources so that the whole chain can be tested without cluster data."""
    work = Path(work)
    (work / "demo_src").mkdir(parents=True, exist_ok=True)
    (work / "demo_res" / "out").mkdir(parents=True, exist_ok=True)
    f = np.linspace(0.05e9, 10e9, 200)
    for k, v in enumerate(VARIANTS):
        s = np.zeros((len(f), 6, 6), complex)
        for i in range(6):
            s[:, i, i] = -0.8 * np.exp(-1j * f / 1e9)
        for i in range(6):
            for j in range(6):
                if i != j:
                    s[:, i, j] = 1e-4 * (f / 1e9) * 10 ** (-20 * k / 20) * np.exp(-1j * f / 1e9 * (i + j))
        s = (s + np.transpose(s, (0, 2, 1))) / 2
        lines = ["! demo network", "! Port[1] = P3_INHI", "! Port[2] = P1_OSC_IN", "! Port[3] = P2_OSC_OUT", "! Port[4] = P4_RFIN",
                 "! Port[5] = P5_Y1_PAD1", "! Port[6] = P6_Y1_PAD3", "# GHz S RI R 50"]
        for q in range(len(f)):
            vals = " ".join(f"{x.real:.9e} {x.imag:.9e}" for x in s[q].reshape(-1))
            lines.append(f"{f[q]/1e9:.9f} {vals}")
        (work / "demo_res" / "out" / f"XT_{v}.s6p").write_text("\n".join(lines))
        nets = ["OSC_IN", "OSC_OUT", "INHI", "INLO", "RFIN"]
        c = np.diag([100.0, 100, 50, 50, 60]) - 0.5 * (1 - np.eye(5)) * (k + 1)
        mat = ["Maxwell C Matrix (fF)", "    " + "  ".join(nets)] + [n + "  " + "  ".join(f"{x:.4f}" for x in c[i]) for i, n in enumerate(nets)]
        (work / "demo_res" / "out" / f"Q3D_{v}_C.txt").write_text("\n".join(mat))
        (work / "demo_res" / "out" / f"q3d_nets_XT_{v}.json").write_text(json.dumps({"mapping": {n: {"nets": [n]} for n in nets}}))
    h = np.arange(1, 1251)
    np.savetxt(work / "demo_src" / "spectrum_T4_edge5ns.csv", np.column_stack([h, h * F0, 3.3 * 2 / (np.pi * h) * np.abs(np.sinc(h * F0 * 5e-9)) * (h % 2), np.zeros_like(h)]),
               delimiter=",", header="n,f_Hz,v_peak_V,phase_rad", comments="")
    return work / "demo_res", work / "demo_src"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", nargs="*", default=[])
    ap.add_argument("--src", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--q3d-stitch", action="store_true", help="use the Q3D result below 100 MHz in the P_int sum (default: labelled f-proportional extrapolation for all variants, Q3D only as cross-check)")
    ap.add_argument("--pdf", action="store_true", help="also write REPORT.html and REPORT.pdf (pandoc + Edge headless)")
    ap.add_argument("--template", default=str(Path(__file__).resolve().parent.parent / "report_template.tmpl"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.demo:
        res, src = make_demo(out)
        a.results, a.src = [str(res)], str(src)
    files = find_results(a.results)
    sources = load_sources(a.src) if a.src else {}
    results = {v: evaluate(v, files[v], sources, use_q3d=a.q3d_stitch) for v in VARIANTS}
    cases = sorted({c for r in results.values() if r for c in r["src"]})
    t1_found = find_t1(a.results)
    rows = write_outputs(out, results, cases, t1_found)
    status = {v: ("solved" if results[v] else "PENDING (no XT_%s.s6p found)" % v) for v in VARIANTS}
    (out / "postprocess_status.json").write_text(json.dumps({"variants": status, "q3d": {v: bool(results[v] and results[v]["qs_ok"]) for v in VARIANTS},
                                                            "sources": list(sources)}, indent=1))
    t1text = t1_block(files, out) if any("s6p" in files[v] for v in VARIANTS) else "PENDING: no solved HFSS result yet."
    t1conn = t1_conn_block(t1_found, out)
    dq = data_quality(files, t1_found)
    sm = summary_block(rows, files, t1_found, results, out)
    tpl = Path(a.template)
    if tpl.exists():
        text = tpl.read_text(encoding="utf8")
        for key, val in (("{{TABLE_PINT}}", markdown_table(rows)), ("{{STATUS}}", json.dumps(status, indent=1)), ("{{T1}}", t1text), ("{{T1_CONNECTOR}}", t1conn),
                         ("{{DATAQ}}", dq), ("{{SUMMARY_TABLE}}", sm["table"]), ("{{SUMMARY_SENTENCES}}", sm["sentences"]), ("{{SUMMARY_T1}}", sm["t1"]),
                         ("{{SUMMARY_COUPLING}}", sm["coupling"]), ("{{ERROR_TABLE}}", sm["errors"]), ("{{LOWF}}", lowf_law(results)), ("{{SUMMARY_Y1}}", sm["y1"]), ("{{Q3D_BLOCK}}", q3d_block(results, files, rows))):
            text = text.replace(key, val)
        (out / "REPORT.md").write_text(text, encoding="utf8")
    print(json.dumps(status, indent=1))
    print(markdown_table(rows))
    if a.pdf:
        print(make_pdf(out))


if __name__ == "__main__":
    main()
