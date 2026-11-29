"""Summarise and compare AEDT crash packages (ansysedt.dmp + ansysedt.xml, loose or inside a zip).

For every package it prints the exception, the faulting module-relative offset (stable across runs, unlike the raw address because of ASLR),
a register fingerprint and the call stack of the faulting thread as module+offset, and a signature. With two or more packages it says
whether the signatures match, i.e. whether it is the same bug. No symbols are used; stack frames are the stack words that point into
module code, so treat them as candidates (the first frames after the fault are reliable enough to tell identical paths apart).
Usage: python -I aedt_crash_compare.py crash1.zip [crash2.zip | folder | ansysedt.dmp ...]
"""
import hashlib
import io
import pathlib
import re
import struct
import sys
import zipfile


def u(f, fmt, off):
    return struct.unpack_from(fmt, f, off)


def load(path):
    p = pathlib.Path(path)
    if p.is_dir():
        return (p / "ansysedt.dmp").read_bytes(), (p / "ansysedt.xml").read_text(encoding="utf-8", errors="replace") if (p / "ansysedt.xml").exists() else ""
    if p.suffix.lower() == ".zip":
        z = zipfile.ZipFile(p)
        dmp = xml = None
        for i in z.infolist():
            n = i.filename.lower()
            if n.endswith(".dmp"):
                dmp = z.read(i)
            elif n.endswith(".xml"):
                xml = z.read(i).decode("utf-8", "replace")
        return dmp, xml or ""
    return p.read_bytes(), ""


def analyse(path):
    f, xml = load(path)
    sig, ver, n, dirrva = u(f, "<4sIII", 0)
    if sig != b"MDMP":
        raise ValueError("not a minidump: " + str(path))
    st = {}
    for i in range(n):
        t, size, rva = u(f, "<III", dirrva + 12 * i)
        st[t] = (size, rva)
    mods = []
    cnt, = u(f, "<I", st[4][1])
    for i in range(cnt):
        o = st[4][1] + 4 + i * 108
        base, size, chk, ts, nrva = u(f, "<QIIII", o)
        ln, = u(f, "<I", nrva)
        mods.append((base, size, f[nrva + 4:nrva + 4 + ln].decode("utf-16le", "replace").split(chr(92))[-1]))

    def where(a):
        for base, size, name in mods:
            if base <= a < base + size:
                return name, a - base
        return None, None

    o = st[6][1]
    tid, _ = u(f, "<II", o)
    code, flags, rec, addr, nparam = u(f, "<IIQQI", o + 8)
    info = u(f, "<15Q", o + 8 + 32)
    csize, crva = u(f, "<II", o + 8 + 152)
    reg = {nm: u(f, "<Q", crva + off)[0] for nm, off in (("rax", 0x78), ("rcx", 0x80), ("rdx", 0x88), ("rbx", 0x90), ("rsp", 0x98), ("rbp", 0xA0),
                                                       ("rsi", 0xA8), ("rdi", 0xB0), ("r8", 0xB8), ("r9", 0xC0), ("rip", 0xF8))}
    mname, moff = where(reg["rip"])
    ranges = []
    cnt, = u(f, "<I", st[5][1])
    for i in range(cnt):
        ranges.append(u(f, "<QII", st[5][1] + 4 + i * 16))
    frames = []
    for a, sz, rva in ranges:
        if a <= reg["rsp"] < a + sz:
            stack = f[rva:rva + sz]
            for i in range(reg["rsp"] - a, len(stack) - 7, 8):
                v, = struct.unpack_from("<Q", stack, i)
                m, off = where(v)
                if m and off is not None and (m, off) not in frames[-1:]:
                    frames.append((m, off))
            break
    # fingerprint: registers that are not addresses (small values) plus the fault kind and the top frames
    fp = "%s|%s|rax=%x|rdx=%x|rsi=%x|r9=%x|read/write=%x" % (mname, hex(moff or 0), reg["rax"], reg["rdx"], reg["rsi"], reg["r9"], info[0])
    stack_sig = ";".join("%s+%x" % fr for fr in frames[:10])
    ver_m = re.search(r'desktop\.dll" BaseAddress="0x[0-9a-f]+" Size="0x[0-9a-f]+" TimeStamp="([^"]+)" FileVersion="([^"]+)"', xml, re.I)
    fault_addr = info[1]
    fault_mod, fault_off = where(fault_addr)
    return {"path": str(path), "code": hex(code), "address": hex(addr), "module": mname, "offset": hex(moff or 0), "tid": tid,
            "fault_kind": "write" if info[0] == 1 else "read" if info[0] == 0 else "execute", "fault_address": hex(fault_addr),
            "fault_address_in_module": fault_mod, "desktop_dll": ver_m.groups() if ver_m else None, "threads": None,
            "frames": frames[:14], "signature": hashlib.sha1((fp + "||" + stack_sig).encode()).hexdigest()[:12], "fingerprint": fp}


def main(argv):
    res = []
    for p in argv:
        try:
            r = analyse(p)
        except Exception as exc:
            print("FAILED", p, exc)
            continue
        res.append(r)
        print("=" * 70)
        print(r["path"])
        print("exception %s at %s = %s+%s (thread %d), %s access to %s%s" % (r["code"], r["address"], r["module"], r["offset"], r["tid"], r["fault_kind"],
                                                                         r["fault_address"], " (in " + r["fault_address_in_module"] + ")" if r["fault_address_in_module"] else " (not inside any module)"))
        print("desktop.dll build (timestamp, version):", r["desktop_dll"])
        print("call stack candidates of the faulting thread (module+offset):")
        for m, off in r["frames"]:
            print("   %s+0x%X" % (m, off))
        print("signature:", r["signature"])
    if len(res) > 1:
        print("=" * 70)
        same = len({r["signature"] for r in res}) == 1
        print("ALL SIGNATURES IDENTICAL: same bug" if same else "signatures differ: " + ", ".join(r["signature"] for r in res))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
