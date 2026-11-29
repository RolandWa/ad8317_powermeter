# -*- coding: utf-8 -*-
"""IronPython exporter run inside AEDT after the HFSS solve: Touchstone, convergence, profile, JSON status.

Usage (called by solve_xt_worker.bat):  ansysedt.exe -ng -RunScriptAndExit export_xt.py -ScriptArgs "<project.aedt>;<outdir>;<variant>"
Writes <outdir>/XT_<variant>.sNp, XT_<variant>_convergence.txt, XT_<variant>_profile.txt, XT_<variant>_export.json.
Status: untested until the first HPC run. Changes state: writes files in <outdir> and saves the project.
"""
import json
import os

import ScriptEnv

ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
project_path, out_dir, variant = ScriptArgument.split(";")
project = oDesktop.OpenProject(project_path)
design = project.SetActiveDesign("XT")
solutions = design.GetModule("Solutions")
available = list(solutions.GetAvailableVariations("Setup1:Broadband"))
if not available:
    raise RuntimeError("No solved broadband variation is available")
ports = list(design.GetModule("BoundarySetup").GetExcitations())
count = len(ports) // 2 if len(ports) > 6 else len(ports)
touchstone = os.path.join(out_dir, "XT_%s.s%dp" % (variant, 6))
# same ExportNetworkData call as the earlier verified exporter (all ports, 50 ohm, Touchstone, S, 15 digits)
solutions.ExportNetworkData("", ["Setup1:Broadband"], 3, touchstone, ["All"], True, 50, "S", -1, 1, 15, True, False, False)
if not os.path.isfile(touchstone) or os.path.getsize(touchstone) == 0:
    raise RuntimeError("AEDT did not write non-empty Touchstone data")
design.ExportConvergence("Setup1", "", os.path.join(out_dir, "XT_%s_convergence.txt" % variant))
warnings = []
try:
    design.ExportProfile("Setup1", "", os.path.join(out_dir, "XT_%s_profile.txt" % variant))
except Exception as error:
    warnings.append("profile export failed: " + str(error))
with open(os.path.join(out_dir, "XT_%s_export.json" % variant), "w") as stream:
    json.dump({"variant": variant, "excitations": ports, "variations": available, "reference_ohm": 50, "warnings": warnings,
               "status": "EXPORTED_NOT_YET_VALIDATED"}, stream, indent=2)
project.Save()
