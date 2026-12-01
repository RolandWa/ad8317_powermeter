"""Import an ODB++ archive (kicad-cli pcb export odb --compression tgz, default precision; a zip gives an empty AEDB) into an AEDB for build_xt.py prepare. One short AEDT session, local only.

Usage: python import_odb_xt.py --odb <zip> --out <odb_import.aedb>
Origin: the XT models of 2026-11-27 were built from such an import; this script was written on 2026-11-29 for the rebuild after the RFIN fix
(the original import step was not scripted). Probe the result (probe_rfin_path.py) before using it: the ODB++ export drops graphic copper with a net.
"""
import argparse
import time
from pathlib import Path


def main(odb, out):
    from ansys.aedt.core import Hfss3dLayout
    out = Path(out)
    if out.exists():
        raise FileExistsError(out)
    print(time.strftime("%H:%M:%S ") + "start AEDT import", flush=True)
    app = Hfss3dLayout(version="2026.1", non_graphical=True, new_desktop=True, close_on_exit=True)
    try:
        if not app.import_odb(str(odb), output_dir=str(out), set_as_active=False):
            raise RuntimeError("ODB++ import failed")
        if not (out / "edb.def").is_file():
            raise RuntimeError("import did not persist the EDB")
        print(time.strftime("%H:%M:%S ") + "import done", flush=True)
    finally:
        app.release_desktop(close_projects=True, close_desktop=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--odb", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    main(a.odb, a.out)
