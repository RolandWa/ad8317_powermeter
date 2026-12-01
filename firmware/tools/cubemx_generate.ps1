param(
    # Copy the generated Core/, Drivers/, startup file and .ioc back into firmware/ (default: scratch output only)
    [switch]$Apply,
    [string]$WorkDir = 'C:\build\ad8317_fw\cubemx_gen',
    [int]$TimeoutSec = 600
)

$ErrorActionPreference = 'Stop'
$fwDir = Split-Path -Parent $PSScriptRoot
$name = 'ad8317_powermeter'

# STM32CubeMX location; override with CUBEMX_EXE. STM32Cube FW_F3 V1.11.6 must be in the CubeMX repository (see README)
$cubeMx = if ($env:CUBEMX_EXE) { $env:CUBEMX_EXE } else { 'C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeMX\STM32CubeMX.exe' }
if (-not (Test-Path $cubeMx)) { throw "STM32CubeMX not found at '$cubeMx'. Set CUBEMX_EXE." }

# Scratch copy: the firmware/ .ioc is never loaded directly; existing Core/ is copied so USER CODE blocks survive
if (Test-Path $WorkDir) { Remove-Item -Recurse -Force $WorkDir }
$inDir = Join-Path $WorkDir 'in'
$projDir = Join-Path $WorkDir $name
New-Item -ItemType Directory -Force $inDir, $projDir | Out-Null
Copy-Item (Join-Path $fwDir "$name.ioc") $inDir
if (Test-Path (Join-Path $fwDir 'Core')) { Copy-Item (Join-Path $fwDir 'Core') $projDir -Recurse }

$scriptFile = Join-Path $WorkDir 'cubemx_script.txt'
Set-Content -Path $scriptFile -Encoding ascii -Value @(
    "config load $((Join-Path $inDir "$name.ioc").Replace([char]92, [char]47))",
    "project name $name",
    "project path $($WorkDir.Replace([char]92, [char]47))",
    'project toolchain Makefile',
    'project generate',
    'exit'
)

# The exe returns at once; the Java process keeps running, so watch its log
$log = Join-Path $WorkDir 'cubemx.log'
$started = Get-Date
Start-Process -FilePath $cubeMx -ArgumentList @('-q', $scriptFile) -RedirectStandardOutput $log | Out-Null
Write-Host "CubeMX started. If a 'Warning: Code Generation' dialog (peripheral [Clock] not configured) appears, click Yes."

$javaPid = $null
$deadline = $started.AddSeconds($TimeoutSec)
$done = $false
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 1
    if (-not $javaPid) {
        $proc = Get-CimInstance Win32_Process -Filter "Name='javaw.exe'" |
            Where-Object { $_.CreationDate -ge $started.AddSeconds(-2) -and $_.CommandLine -like '*STM32CubeMX*' } |
            Select-Object -First 1
        if ($proc) { $javaPid = [uint32]$proc.ProcessId }
    }
    if ((Test-Path $log) -and (Select-String -Path $log -Pattern 'Bye bye' -Quiet)) { $done = $true; break }
}
if (-not $done) {
    # Stop only the process started here
    if ($javaPid) { Stop-Process -Id $javaPid -Force -ErrorAction SilentlyContinue }
    throw "CubeMX did not finish within $TimeoutSec s (warning dialog not answered?); see '$log'."
}

$mainC = Join-Path $projDir 'Core\Src\main.c'
if (-not (Test-Path $mainC)) { throw "No Core\Src\main.c generated; see '$log'." }
Write-Host "Generated project: $projDir"

if ($Apply) {
    foreach ($d in 'Core', 'Drivers') {
        robocopy (Join-Path $projDir $d) (Join-Path $fwDir $d) /E /NFL /NDL /NJH /NJS /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "robocopy $d failed ($LASTEXITCODE)" }
    }
    Copy-Item (Join-Path $projDir 'startup_stm32f373xc.s') $fwDir -Force
    Copy-Item (Join-Path $projDir "$name.ioc") $fwDir -Force
    $global:LASTEXITCODE = 0
    Write-Host "Applied to $fwDir. Not copied: Makefile and STM32F373xx_FLASH.ld (the CMake build uses STM32F373RCTx_FLASH.ld)."
}
