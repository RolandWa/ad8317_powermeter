# -*- coding: utf-8 -*-
"""IronPython exporter run inside AEDT after the Q3D solve: capacitance matrix (Maxwell, fF) and JSON status.

Usage:  ansysedt.exe -ng -RunScriptAndExit export_q3d.py -ScriptArgs "<project.aedt>;<outdir>;<variant>"
Writes <outdir>/Q3D_<variant>_C.txt (matrix) and Q3D_<variant>_export.json. Two ExportMatrixData signatures are tried because the
Q3D call was taken from the PyAEDT source and has not been run on this cluster yet. Status: untested.
"""
import json
import os

import ScriptEnv

ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
project_path, out_dir, variant = ScriptArgument.split(";")
project = oDesktop.OpenProject(project_path)
design = project.SetActiveDesign("Q3D")
target = os.path.join(out_dir, "Q3D_%s_C.txt" % variant)
errors = []
done = False
for args in (
    (target, "C", "", "Setup1:LastAdaptive", "Original", "ohm", "nH", "fF", "mSie", "0Hz", "Maxwell", 0, False, 15, 20, 1),
    (target, "C", "", "Setup1:LastAdaptive", "Original", "ohm", "nH", "fF", "mSie", "0Hz", "Maxwell", 0, 15, 20, 1),
):
    try:
        design.ExportMatrixData(*args)
        done = os.path.isfile(target) and os.path.getsize(target) > 0
    except Exception as error:
        errors.append(str(error))
    if done:
        break
with open(os.path.join(out_dir, "Q3D_%s_export.json" % variant), "w") as stream:
    json.dump({"variant": variant, "matrix_file": target, "ok": done, "errors": errors}, stream, indent=2)
project.Save()
if not done:
    raise RuntimeError("Q3D matrix export failed: " + "; ".join(errors))
