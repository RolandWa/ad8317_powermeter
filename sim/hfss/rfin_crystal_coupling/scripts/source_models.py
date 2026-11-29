"""T3/T4 source models: 8 MHz Pierce oscillator (STM32F373 HSE inverter + ABMM2 crystal) and the rail-to-rail worst case.

T3: time-domain (scipy LSODA) model of the Pierce oscillator: nonlinear inverter (tanh transconductance with current limit),
    feedback resistor RF, Butterworth-Van-Dyke crystal, load capacitors. Output: steady-state waveforms at OSC_IN and OSC_OUT and
    their complex harmonic amplitudes (peak volts) up to 10 GHz (only the low harmonics are meaningful, see HARMONIC_LIMIT_HZ).
T4: trapezoidal 0..3.3 V square wave at 8 MHz with the datasheet I/O edge time on both lines (analytic Fourier coefficients).
Usage:   python source_models.py --out <dir> [--quick]
Needs:   Python 3.12, numpy, scipy, matplotlib. No ngspice (not installed here); the ODE model is equivalent to the SPICE netlist
         written to <dir>/pierce_oscillator.cir for anyone who wants to cross-check it.
Status:  design model, not validated by measurement. Every parameter below carries its source or the label [?].
"""
import argparse
import json
from pathlib import Path

import numpy as np

# ---- constants and parameters (value, unit, source) -------------------------------------------------------------------
F0 = 8.0e6              # Hz, crystal frequency (ABMM2-8.000MHZ, Schematic_Corrections_Rev_C.md A4)
VDD = 3.3               # V, supply (STM32F373 datasheet table 22 operating conditions)
VBIAS = VDD / 2         # V, self-bias point set by RF around the inverter threshold [?] assumption
RF = 200e3              # ohm, feedback resistor, STM32F373 datasheet Table 40 (p.74), typ. 200 kohm "during startup"
GM = 10e-3              # S, inverter transconductance, Table 40: "gm startup min 10 mA/V" (used as the small-signal value) [?]
RO = 2e3                # ohm, inverter open-loop output resistance, assumption [?] (not in the datasheet)
ESR = 72.0              # ohm, crystal ESR max at 8..9.999 MHz (ABMM2 datasheet via DRD section A4)
C0 = 7e-12              # F, crystal shunt capacitance max (ABMM2 datasheet via DRD A4)
C1_M = 20e-15           # F, motional capacitance, typical AT-cut 8 MHz value [?] (not in repo data)
C_LOAD = 18e-12         # F, C20 = C21 (schematic, DRD A4)
C_STRAY = 3e-12         # F per pin, pin + pad stray [?] (datasheet suggests ~10 pF combined, p.75; 3 pF here + trace capacitance)
IDD_TARGET = 0.5e-3     # A, HSE supply current at 8 MHz, Rm = 45 ohm, CL = 10 pF: datasheet Table 40 (p.74); used to size the current limit
HARMONIC_LIMIT_HZ = 0.4e9   # the smooth tanh model has no real edge shape; harmonics above this are not predictive
EDGE_NS_DATASHEET = 5.0     # ns, tr/tf max for OSPEEDR = 11 at CL = 30 pF, 2.7..3.6 V (datasheet Table 54, p.88)
EDGE_NS_STRESS = 1.0        # ns, faster-than-datasheet stress case (typical silicon is faster than the quoted maximum) [?]
F_MAX = 10e9            # Hz, upper analysis frequency (AD8317 specified to 10 GHz)


def pierce(imax, n_settle=1500, n_keep=16, spp=400, crystal_tol=0.0):
    """Integrate the oscillator; returns t, vin, vout, i_inv, i_motional over the last n_keep cycles."""
    from scipy.integrate import solve_ivp
    cin = C_LOAD + C_STRAY
    cout = C_LOAD + C_STRAY
    cl_eff = cin * cout / (cin + cout)
    # series resonance so that the oscillation sits at F0 with this load: f_L = fs (1 + C1/(2 (C0 + CL)))
    fs = F0 / (1 + C1_M / (2 * (C0 + cl_eff)))
    l1 = 1 / ((2 * np.pi * fs) ** 2 * C1_M)
    m = np.array([[cin + C0, -C0], [-C0, cout + C0]])
    minv = np.linalg.inv(m)

    def rhs(t, y):
        vin, vout, i, vc = y
        i_inv = -imax * np.tanh(GM * (vin - VBIAS) / imax) - (vout - VBIAS) / RO
        v = vin - vout
        d = minv @ np.array([-v / RF - i, i_inv + v / RF + i])
        di = (v - ESR * i - vc) / l1
        return [d[0], d[1], di, i / C1_M]

    period = 1 / F0
    y0 = [VBIAS + 0.01, VBIAS, 0.2e-3, 0.0]    # start near the final amplitude: the true start-up needs ~ms (Q about 14k)
    t_end = (n_settle + n_keep) * period
    t_eval = np.arange(n_settle * period, t_end, period / spp)
    sol = solve_ivp(rhs, [0, t_end], y0, method="LSODA", t_eval=t_eval, rtol=1e-8, atol=1e-12)
    vin, vout, i = sol.y[0], sol.y[1], sol.y[2]
    i_inv = -imax * np.tanh(GM * (vin - VBIAS) / imax) - (vout - VBIAS) / RO
    return sol.t, vin, vout, i_inv, i, dict(fs=fs, l1=l1, cl_eff=cl_eff)


def harmonics(t, v, f0, nmax):
    """Complex peak amplitudes of harmonics 1..nmax by projection over an integer number of periods (cosine phase reference)."""
    period = 1 / f0
    n_per = int(round((t[-1] - t[0]) / period))
    sel = t < t[0] + n_per * period
    tt, vv = t[sel], v[sel]
    out = []
    for n in range(1, nmax + 1):
        e = np.exp(-2j * np.pi * n * f0 * tt)
        out.append(2 * np.mean(vv * e))
    return np.array(out)


def trapezoid_harmonics(f0, nmax, edge_s, vpp=VDD, duty=0.5):
    """Peak amplitude of harmonic n of a trapezoid 0..vpp with equal rise/fall time (centred pulse, cosine phase)."""
    n = np.arange(1, nmax + 1)
    sinc = np.sinc(n * f0 * edge_s)
    amp = 2 * vpp / (n * np.pi) * np.abs(np.sin(n * np.pi * duty)) * np.abs(sinc)
    sign = np.sign(np.sin(n * np.pi * duty) * np.sinc(n * f0 * edge_s))
    return amp * sign


def main(out, quick=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    # size the current limit so that the mean supply-side current equals the datasheet IDD (bisection on imax)
    lo, hi = 0.2e-3, 20e-3
    kw = dict(n_settle=300 if quick else 1500, n_keep=8 if quick else 16)
    for _ in range(14 if not quick else 6):
        mid = np.sqrt(lo * hi)
        t, vin, vout, ii, im, aux = pierce(mid, **kw)
        idd = np.mean(np.clip(ii, 0, None))
        if idd > IDD_TARGET:
            hi = mid
        else:
            lo = mid
    imax = np.sqrt(lo * hi)
    t, vin, vout, ii, im, aux = pierce(imax, **kw)
    nmax = int(F_MAX / F0)
    hin = harmonics(t, vin, F0, nmax)
    hout = harmonics(t, vout, F0, nmax)
    p_xtal = 0.5 * np.max(np.abs(im)) ** 2 * ESR   # W, drive level = I_rms^2 * ESR with I_rms = Imot_peak/sqrt(2)
    stats = {
        "imax_A": float(imax), "idd_A": float(np.mean(np.clip(ii, 0, None))), "vin_pp_V": float(np.ptp(vin)), "vout_pp_V": float(np.ptp(vout)),
        "crystal_current_peak_A": float(np.max(np.abs(im))), "crystal_drive_W": float(p_xtal),
        "crystal_drive_limit_W": 500e-6, "cl_eff_F": aux["cl_eff"], "fs_Hz": aux["fs"],
        "gm_critical_S": float(4 * ESR * (2 * np.pi * F0) ** 2 * (C0 + aux["cl_eff"]) ** 2), "gm_used_S": GM,
        "observation": "C20 = C21 = 18 pF give CL_eff of about 10.5 pF with 3 pF stray, not the 18 pF load of the crystal (about 30 pF each would be needed)",
        "harmonic_limit_Hz": HARMONIC_LIMIT_HZ,
    }
    rows = []
    for n in range(1, nmax + 1):
        rows.append((n, n * F0, abs(hin[n - 1]), float(np.angle(hin[n - 1])), abs(hout[n - 1]), float(np.angle(hout[n - 1]))))
    np.savetxt(out / "spectrum_T3_pierce.csv", rows, delimiter=",", header="n,f_Hz,vin_peak_V,vin_phase_rad,vout_peak_V,vout_phase_rad", comments="")
    np.savez(out / "waveforms_T3.npz", t=t, vin=vin, vout=vout)
    for name, edge in (("T4_edge5ns", EDGE_NS_DATASHEET), ("T4_edge1ns", EDGE_NS_STRESS)):
        h = trapezoid_harmonics(F0, nmax, edge * 1e-9)
        np.savetxt(out / f"spectrum_{name}.csv", np.column_stack([np.arange(1, nmax + 1), np.arange(1, nmax + 1) * F0, np.abs(h), (h < 0) * np.pi]),
                   delimiter=",", header="n,f_Hz,v_peak_V,phase_rad", comments="")
    (out / "source_summary.json").write_text(json.dumps(stats, indent=1))
    (out / "pierce_oscillator.cir").write_text(netlist(imax))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        k = 8 * 400
        ax[0].plot((t[:k] - t[0]) * 1e9, vin[:k], label="OSC_IN")
        ax[0].plot((t[:k] - t[0]) * 1e9, vout[:k], label="OSC_OUT")
        ax[0].set_xlabel("t (ns)"); ax[0].set_ylabel("V"); ax[0].legend(); ax[0].set_title("T3 Pierce oscillator, steady state")
        f = np.arange(1, nmax + 1) * F0 / 1e6
        ok = f * 1e6 <= HARMONIC_LIMIT_HZ      # the smooth model is only meaningful below the limit (sampling aliases above)
        ax[1].semilogx(f[ok], 20 * np.log10(np.abs(hin[ok]) / 1e-3 + 1e-30), ".", ms=4, label="T3 OSC_IN")
        ax[1].semilogx(f[ok], 20 * np.log10(np.abs(hout[ok]) / 1e-3 + 1e-30), ".", ms=4, label="T3 OSC_OUT")
        for name, edge in (("T4 5 ns", EDGE_NS_DATASHEET), ("T4 1 ns", EDGE_NS_STRESS)):
            ax[1].semilogx(f, 20 * np.log10(np.abs(trapezoid_harmonics(F0, nmax, edge * 1e-9)) / 1e-3 + 1e-30), ".", ms=1.5, label=name)
        ax[1].axvline(HARMONIC_LIMIT_HZ / 1e6, color="gray", ls=":")
        ax[1].set_ylim(-60, 80); ax[1].set_xlabel("MHz"); ax[1].set_ylabel("dBmV peak"); ax[1].legend(fontsize=7); ax[1].grid(True, which="both", lw=0.3)
        fig.tight_layout(); fig.savefig(out / "sources_T3_T4.png", dpi=130)
    except Exception as exc:     # plotting must not stop the data products
        print("plot failed", exc)
    print(json.dumps(stats, indent=1))


def netlist(imax):
    """SPICE (ngspice) equivalent of the ODE model, for cross-checking; behavioural current source B1 limits the inverter current."""
    cin = C_LOAD + C_STRAY
    cl = cin * cin / (2 * cin)
    fs = F0 / (1 + C1_M / (2 * (C0 + cl)))
    l1 = 1 / ((2 * np.pi * fs) ** 2 * C1_M)
    return f"""* Pierce oscillator, STM32F373 HSE + ABMM2 (design model, parameters see source_models.py)
Vb bias 0 {VBIAS}
B1 out 0 I = -{imax:.6g}*tanh({GM}*(V(in)-V(bias))/{imax:.6g})
Ro out bias {RO}
Rf in out {RF}
C20 in 0 {cin}
C21 out 0 {cin}
C0x in out {C0}
Lm in n1 {l1:.9g}
Cm n1 n2 {C1_M}
Rm n2 out {ESR}
.ic v(in)={VBIAS+0.01} v(out)={VBIAS}
.tran 0.3125n 200u uic
.end
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    main(a.out, a.quick)
