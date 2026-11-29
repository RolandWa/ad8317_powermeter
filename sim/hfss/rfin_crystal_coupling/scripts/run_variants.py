"""Build several model variants one after another (one local AEDT session at a time), with one retry per variant.

Usage:  python run_variants.py --work <dir> --python <python3.12> [--q3d] noshield shield_rf shield_rfxtal
Per variant: build_xt.py finish, then (with --q3d) build_q3d.py on the resulting project.
A crashed or hung child (timeout) is killed (the child python only, never an AEDT process), the half-written variant folder is
removed (it is regenerated from the master) and the variant is retried once. A second failure is reported, not looped.
Local build only: nothing here solves or touches the cluster.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TIMEOUT_S = 1500   # one build step takes 1-5 min; 25 min means a hung or dead AEDT


def child(py, args, log):
    with open(log, "a") as fh:
        try:
            return subprocess.run([py] + args, stdout=fh, stderr=subprocess.STDOUT, timeout=TIMEOUT_S).returncode
        except subprocess.TimeoutExpired:
            return -999


def run(py, work, variant, q3d):
    vdir = Path(work) / "models" / variant
    if vdir.exists():
        shutil.rmtree(vdir)    # only a build output of this script, rebuilt from master
    log = Path(work) / f"finish_{variant}.log"
    log.write_text("")
    rc = child(py, [str(HERE / "build_xt.py"), "finish", "--work", str(work), "--variant", variant], log)
    if rc == 0 and q3d:
        rc = child(py, [str(HERE / "build_q3d.py"), "--project", str(vdir / f"XT_{variant}.aedt"), "--out", str(vdir)], log)
    return rc


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--python", required=True)
    ap.add_argument("--q3d", action="store_true")
    ap.add_argument("variants", nargs="+")
    a = ap.parse_args()
    status = {}
    for v in a.variants:
        rc = run(a.python, a.work, v, a.q3d)
        if rc != 0:
            print(f"{v}: failed rc={rc}, retrying once", flush=True)
            rc = run(a.python, a.work, v, a.q3d)
        status[v] = rc
        print(f"{v}: rc={rc}", flush=True)
    sys.exit(0 if all(r == 0 for r in status.values()) else 1)
