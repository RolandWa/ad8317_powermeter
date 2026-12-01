param(
    # Build with gcov instrumentation and print a coverage report for App/*.c
    [switch]$Coverage,
    [switch]$Clean,
    # Regular expression passed to ctest -R to run a subset of tests
    [string]$Filter
)

$ErrorActionPreference = 'Stop'
$fwDir = Split-Path -Parent $PSScriptRoot

# Host GCC, CMake, Ninja, CTest and gcov all come from the MSYS2 UCRT64 directory; override with MSYS_UCRT_BIN
$msysBin = if ($env:MSYS_UCRT_BIN) { $env:MSYS_UCRT_BIN } else { 'C:\msys64\ucrt64\bin' }
foreach ($tool in 'gcc.exe', 'ninja.exe', 'cmake.exe', 'ctest.exe') {
    if (-not (Test-Path (Join-Path $msysBin $tool))) {
        throw "$tool not found in '$msysBin'. Set MSYS_UCRT_BIN."
    }
}
# Session-only PATH change so cmake/ninja/ctest and the gcc runtime resolve from the same directory
$env:PATH = "$msysBin;$env:PATH"
$hostGcc = (Join-Path $msysBin 'gcc.exe').Replace([char]92, [char]47)

$preset = if ($Coverage) { 'native-coverage' } else { 'native-test' }

Push-Location $fwDir
try {
    if ($Clean) {
        $buildDir = "C:\build\ad8317_fw\$preset"
        if (Test-Path $buildDir) { Remove-Item -Recurse -Force $buildDir }
    }
    cmake --preset $preset "-DCMAKE_C_COMPILER=$hostGcc"
    if ($LASTEXITCODE -ne 0) { throw "cmake configure failed ($LASTEXITCODE)" }
    cmake --build --preset $preset
    if ($LASTEXITCODE -ne 0) { throw "cmake build failed ($LASTEXITCODE)" }

    $ctestArgs = @('--preset', $preset)
    if ($Filter) { $ctestArgs += @('-R', $Filter) }
    if ($Coverage) {
        # Stale counters from earlier runs would skew the report
        Get-ChildItem "C:\build\ad8317_fw\$preset" -Recurse -Filter *.gcda -ErrorAction SilentlyContinue | Remove-Item -Force
    }
    ctest @ctestArgs
    if ($LASTEXITCODE -ne 0) { throw "ctest failed ($LASTEXITCODE)" }

    if ($Coverage) {
        cmake --build --preset $preset --target coverage
        if ($LASTEXITCODE -ne 0) { throw "coverage report failed ($LASTEXITCODE)" }
    }
}
finally {
    Pop-Location
}
