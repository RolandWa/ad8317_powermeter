param(
    [ValidateSet('debug', 'release', 'smoke')]
    [string]$Preset = 'debug',
    [switch]$Clean
)

$ErrorActionPreference = 'Stop'
$fwDir = Split-Path -Parent $PSScriptRoot

# Tool locations default to the standard install paths; override with environment variables
$armBin = if ($env:ARM_GCC_BIN) { $env:ARM_GCC_BIN } else { 'C:\MaximSDK\Tools\GNUTools\10.3\bin' }
$msysBin = if ($env:MSYS_UCRT_BIN) { $env:MSYS_UCRT_BIN } else { 'C:\msys64\ucrt64\bin' }

if (-not (Test-Path (Join-Path $armBin 'arm-none-eabi-gcc.exe'))) {
    throw "arm-none-eabi-gcc not found in '$armBin'. Set ARM_GCC_BIN."
}
$env:ARM_GCC_BIN = $armBin

# cmake and ninja are not on PATH by default; add the MSYS2 UCRT64 directory for this session only
if (-not (Get-Command cmake -ErrorAction SilentlyContinue) -or -not (Get-Command ninja -ErrorAction SilentlyContinue)) {
    if (-not (Test-Path (Join-Path $msysBin 'ninja.exe'))) {
        throw "cmake/ninja not found on PATH or in '$msysBin'. Set MSYS_UCRT_BIN."
    }
    $env:PATH = "$msysBin;$env:PATH"
}

Push-Location $fwDir
try {
    if ($Clean) {
        $buildDir = "C:\build\ad8317_fw\$Preset"
        if (Test-Path $buildDir) { Remove-Item -Recurse -Force $buildDir }
    }
    cmake --preset $Preset
    if ($LASTEXITCODE -ne 0) { throw "cmake configure failed ($LASTEXITCODE)" }
    cmake --build --preset $Preset
    if ($LASTEXITCODE -ne 0) { throw "cmake build failed ($LASTEXITCODE)" }
}
finally {
    Pop-Location
}
