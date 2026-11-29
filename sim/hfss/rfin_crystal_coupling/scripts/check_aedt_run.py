"""Check whether an AEDT run crashed, and compare crash packages (read-only; nothing is deleted or killed).

Detects: ansysedt processes, stale .lock files (a lock without an AEDT process owning it), step and PyAEDT logs that stop without a clean end,
and crash packages (zip with ansysedt.dmp and ansysedt.xml) with their signature (see aedt_crash_compare.py). A signature equal to KNOWN_SIGNATURE is the
UI-thread bug at desktop.dll+0xBF225 of AEDT 2026.1.4.1 seen on 2026-11-20 and 2026-11-28.
Usage: python -I check_aedt_run.py --work <AEDT work folder> [--crash-dir <folder with crash zips>] [--since-hours 12]
Environment fallbacks: AEDT_WORK_DIR, AEDT_CRASH_DIR.
Exit code: 0 = no sign of a crash, 1 = stale locks or abruptly ended logs, 2 = crash package(s) found in the period.
"""
import argparse
import importlib.util
import os
import pathlib
import re
import subprocess
import sys
import time

KNOWN_SIGNATURE = "bb5f85b6ca02"
CLEAN_END = ("released and closed", "ALLDONE", "Bye bye", "REBUILD_DONE", "Stopping Batch Run")


def load_compare():
    spec = importlib.util.spec_from_file_location("aedt_crash_compare", pathlib.Path(__file__).with_name("aedt_crash_compare.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def aedt_pids():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ansysedt.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return []
    return [line.split(",")[1].strip('"') for line in out.splitlines() if line.lower().startswith('"ansysedt.exe"')]


def age_min(p):
    return (time.time() - p.stat().st_mtime) / 60.0


def last_line(p):
    try:
        with open(p, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(size - 4096, 0))
            lines = [ln for ln in fh.read().decode("utf-8", "replace").splitlines() if ln.strip()]
        return lines[-1] if lines else ""
    except OSError:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.environ.get("AEDT_WORK_DIR", ""))
    ap.add_argument("--crash-dir", default=os.environ.get("AEDT_CRASH_DIR", ""))
    ap.add_argument("--since-hours", type=float, default=12.0)
    ap.add_argument("--ignore", default="models_dropped,demo", help="comma separated folder names to skip under the work folder")
    ap.add_argument("--temp", default="", help="folder with the pyaedt_*.log files (default %%TEMP%%)")
    a = ap.parse_args()
    status = 0
    pids = aedt_pids()
    print("AEDT processes:", pids if pids else "none")

    if a.work:
        work = pathlib.Path(a.work)
        locks = [p for p in work.rglob("*.lock") if p.is_file()]
        print("\nlock files under the work folder:", len(locks))
        for p in sorted(locks, key=lambda x: x.stat().st_mtime):
            stale = not pids
            tag = "STALE (no AEDT process running)" if stale else "held (AEDT is running; check that it is the right session)"
            print("  %5.0f min old  %s  %s" % (age_min(p), p.relative_to(work), tag))
            if stale:
                status = max(status, 1)
        ignore = set(x for x in a.ignore.split(",") if x)
        print("\nPyAEDT console logs (finish_*.log, rebuild*.log) in the period that do not end with a clean close (ignoring: %s):" % ", ".join(sorted(ignore)))
        n = 0
        for pat in ("finish_*.log", "rebuild*.log"):
            for p in work.rglob(pat):
                if not p.is_file() or age_min(p) > a.since_hours * 60 or ignore & set(p.parts):
                    continue
                ll = last_line(p)
                text = p.read_text(encoding="utf-8", errors="replace")
                if "Traceback" in text:
                    n += 1
                    print("  %5.0f min old  %s  Python error (Traceback), not a crash; last line: %s" % (age_min(p), p.relative_to(work), ll[:90]))
                elif not any(m in ll for m in CLEAN_END) and not pids:
                    n += 1
                    print("  %5.0f min old  %s  ENDED ABRUPTLY, last line: %s" % (age_min(p), p.relative_to(work), ll[:90]))
                    status = max(status, 1)
        if n == 0:
            print("  none" if not pids else "  (not evaluated while AEDT is running)")
        print("\nnon-zero return codes in run_variants*.log (rc=4294967295 is a killed or crashed AEDT):")
        m = 0
        for p in work.rglob("run_variants*.log"):
            if not p.is_file() or age_min(p) > a.since_hours * 60 or ignore & set(p.parts):
                continue
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                mm = re.search(r"rc=(\d+)", ln)
                if mm and mm.group(1) != "0":
                    m += 1
                    print("  %s: %s" % (p.name, ln.strip()[:110]))
                    status = max(status, 1)
        if m == 0:
            print("  none")
        print("\nPyAEDT temp logs in the period without a clean close (folder from --temp, default the TEMP folder):")
        tmp = pathlib.Path(a.temp) if a.temp else pathlib.Path(os.environ.get("TEMP", ""))
        k = 0
        if tmp.is_dir() and not pids:
            for p in sorted(tmp.glob("pyaedt_*.log"), key=lambda x: x.stat().st_mtime):
                ll = last_line(p)
                if not ll.strip() or set(ll.strip()) <= {"*"}:
                    continue
                if age_min(p) <= a.since_hours * 60 and "released and closed" not in ll:
                    k += 1
                    print("  %5.0f min old  %s  last line: %s" % (age_min(p), p.name[:22] + "...", last_line(p)[40:120]))
                    status = max(status, 1)
        print("  none" if k == 0 else "")

    if a.crash_dir:
        cmp_mod = load_compare()
        cdir = pathlib.Path(a.crash_dir)
        pkgs = [p for p in list(cdir.glob("*.zip")) + [d for d in cdir.iterdir() if d.is_dir() and (d / "ansysedt.dmp").exists()]
                if (p.suffix.lower() == ".zip" or p.is_dir())]
        print("\ncrash packages in the crash folder (newest first):")
        found = 0
        for p in sorted(pkgs, key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                r = cmp_mod.analyse(str(p))
            except Exception as exc:
                continue
            found += 1
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))
            same = "SAME bug as the known one" if r["signature"] == KNOWN_SIGNATURE else "different signature"
            recent = age_min(p) <= a.since_hours * 60
            print("  %s  %-24s %s+%s  signature %s  %s%s" % (when, p.name, r["module"], r["offset"], r["signature"], same, "  <- in the period" if recent else ""))
            if recent:
                status = max(status, 2)
        if not found:
            print("  none")
    labels = {0: "no sign of a crash", 1: "stale locks or abruptly ended logs: probable crash or killed session", 2: "crash package(s) in the period"}
    print("\nRESULT:", labels[status])
    return status


if __name__ == "__main__":
    sys.exit(main())
