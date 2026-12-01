param(
    [ValidateSet('debug', 'release', 'smoke')]
    [string]$Preset = 'debug',
    # Connect and print probe/target status only; nothing is erased, programmed or reset
    [switch]$CheckOnly,
    [string]$Serial,
    [int]$SpeedKHz = 1000
)

$ErrorActionPreference = 'Stop'
$fwDir = Split-Path -Parent $PSScriptRoot

# Explicit SEGGER path: a bare "jlink" resolves to the JDK linker on this machine
$jlinkDir = if ($env:JLINK_DIR) { $env:JLINK_DIR } else { 'C:\Program Files\SEGGER\JLink' }
$jlink = Join-Path $jlinkDir 'JLink.exe'
if (-not (Test-Path $jlink)) { throw "JLink.exe not found in '$jlinkDir'. Set JLINK_DIR." }

$device = 'STM32F373RC'
$flashBase = '0x08000000'
$buildDir = "C:/build/ad8317_fw/$Preset"
$elf = "$buildDir/ad8317_powermeter.elf"
$bin = "$buildDir/ad8317_powermeter.bin"

$jlinkArgs = @('-device', $device, '-if', 'SWD', '-speed', $SpeedKHz, '-autoconnect', '1', '-NoGui', '1', '-ExitOnError', '1')
if ($Serial) { $jlinkArgs += @('-USB', $Serial) }

if ($CheckOnly) {
    # st prints VTref; the connect output shows core identity and flash size
    $script = Join-Path $env:TEMP 'ad8317_probe_check.jlink'
    Set-Content -Path $script -Value @('st', 'exit') -Encoding ascii
}
else {
    foreach ($f in @($elf, $bin)) {
        if (-not (Test-Path $f)) { throw "Missing '$f'. Run tools\build.ps1 -Preset $Preset first." }
    }
    if ($elf -match '\s') { throw 'Build path must not contain spaces.' }
    $script = Join-Path $env:TEMP 'ad8317_program.jlink'
    # No erase-all, no option-byte writes: only the flash sectors covered by the image are touched
    Set-Content -Path $script -Encoding ascii -Value @(
        "loadfile $elf",
        "verifybin $bin, $flashBase",
        'r',
        'g',
        'exit'
    )
}

# Commander returns 0 even when the probe/target connection or the download fails, so scan its output
& $jlink @jlinkArgs -CommanderScript $script 2>&1 | Tee-Object -Variable captured | Out-Host
if ($LASTEXITCODE -ne 0) { throw "JLink.exe failed ($LASTEXITCODE)" }
if (($captured | Out-String) -match 'FAILED|Cannot connect|Could not connect|Verify failed|Error:|ERROR') {
    throw 'J-Link reported an error (see output above); nothing is verified.'
}
