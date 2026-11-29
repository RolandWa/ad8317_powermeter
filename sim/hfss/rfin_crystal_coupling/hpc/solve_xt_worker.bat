@echo off
rem Worker for the RFIN/crystal coupling study: solves a list of models one after another, then exports the results.
rem Usage:  solve_xt_worker.bat <cores> <run folder> <variant:kind> [<variant:kind> ...]
rem         kind = hfss (design XT, Setup1:Broadband) or q3d (design Q3D, Setup1, capacitance only)
rem A file <run folder>\skip_<variant>.flag makes the worker skip that variant (used to drop a variant of an already queued job).
rem Layout: <run folder>\models\<variant>\XT_<variant>.aedt ; results go to <run folder>\out ; log <run folder>\out\worker.log
rem A failed item is logged and the next item still runs; the exit code is the number of failed items (0 = all good).
rem Origin: derived from the earlier verified AD8317 HFSS worker (same ansysedt switches). Status: untested until the first HPC run.
setlocal EnableExtensions EnableDelayedExpansion
set "HERE=%~dp0"
set "NCORES=%~1"
set "RUN=%~2"
if "%NCORES%"=="" exit /b 90
if "%RUN%"=="" exit /b 91
set "EDT=C:\Program Files\ANSYS Inc\v261\AnsysEM\ansysedt.exe"
if not exist "%EDT%" exit /b 92
if not exist "%RUN%\out" mkdir "%RUN%\out"
set "LOG=%RUN%\out\worker.log"
set FAILS=0
echo %DATE% %TIME% worker start on %COMPUTERNAME% cores=%NCORES% >> "%LOG%"
shift
shift
:next
if "%~1"=="" goto done
for /f "tokens=1,2 delims=:" %%A in ("%~1") do (set "VAR=%%A" & set "KIND=%%B")
set "PROJ=%RUN%\models\!VAR!\XT_!VAR!.aedt"
if exist "%RUN%\skip_!VAR!.flag" (
    echo %DATE% %TIME% skip !VAR! because of a flag file >> "%LOG%"
    goto skip
)
echo %DATE% %TIME% start !VAR! !KIND! >> "%LOG%"
if not exist "!PROJ!" (
    echo missing project !PROJ! >> "%LOG%"
    set /a FAILS+=1
    goto skip
)
if exist "!PROJ!.lock" del /q "!PROJ!.lock"
if /i "!KIND!"=="hfss" (
    "%EDT%" -distributed -machinelist numcores=%NCORES% -auto NumDistributedVariations=1 -monitor -waitforlicense -ng -batchoptions " 'HFSS/RAMLimitPercent'='90'" -batchsolve "XT:Nominal:Setup1" "!PROJ!"
    set "RC=!ERRORLEVEL!"
    echo %DATE% %TIME% !VAR! hfss solve rc=!RC! >> "%LOG%"
    if "!RC!"=="0" (
        "%EDT%" -ng -waitforlicense -RunScriptAndExit "%HERE%export_xt.py" -ScriptArgs "!PROJ!;%RUN%\out;!VAR!"
        set "RC=!ERRORLEVEL!"
        echo %DATE% %TIME% !VAR! hfss export rc=!RC! >> "%LOG%"
    )
) else (
    "%EDT%" -machinelist numcores=%NCORES% -auto NumDistributedVariations=1 -monitor -waitforlicense -ng -batchsolve "Q3D:Nominal:Setup1" "!PROJ!"
    set "RC=!ERRORLEVEL!"
    if not "!RC!"=="0" (
        echo %DATE% %TIME% !VAR! q3d rc=!RC!, retry with short target >> "%LOG%"
        "%EDT%" -machinelist numcores=%NCORES% -auto NumDistributedVariations=1 -monitor -waitforlicense -ng -batchsolve "Q3D:Setup1" "!PROJ!"
        set "RC=!ERRORLEVEL!"
    )
    echo %DATE% %TIME% !VAR! q3d solve rc=!RC! >> "%LOG%"
    if "!RC!"=="0" (
        "%EDT%" -ng -waitforlicense -RunScriptAndExit "%HERE%export_q3d.py" -ScriptArgs "!PROJ!;%RUN%\out;!VAR!"
        set "RC=!ERRORLEVEL!"
        echo %DATE% %TIME% !VAR! q3d export rc=!RC! >> "%LOG%"
    )
)
if not "!RC!"=="0" set /a FAILS+=1
:skip
shift
goto next
:done
echo %DATE% %TIME% worker end fails=!FAILS! >> "%LOG%"
exit /b !FAILS!
