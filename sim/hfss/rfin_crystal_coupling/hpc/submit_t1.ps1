<#
.SYNOPSIS
Stage the T1 model (SMA connector, RF path to the AD8317 input) on the cluster share and submit it as ONE unattended job; dry-run by default.

.DESCRIPTION
The model is built with the earlier verified AD8317 pipeline (builder, exporter and worker copied unchanged into the T1 build folder).
The job runs the worker (HFSS solve of design RF_7port, then the Touchstone export) on one node; nothing is waited for and nothing is tied to this PC.
Checks before copying: verification.json (seven_port_valid true, project hash equal to the file), signal_continuity.json ok and bound to the same
project hash, no .lock, path-length gate, own active job count (< 2), free anshpc tokens (cores - 4).
USAGE (PowerShell 7, VPN, HPC Pack client; AEDT is not needed on this PC):
  $env:XT_HPC_SCHEDULER = '<head node>'; $env:XT_HPC_SHARE = '<UNC study folder>'; $env:XT_HPC_USER = '<DOMAIN\user>'; $env:XT_HPC_LICENSE_HOST = '<license host>'
  .\submit_t1.ps1 -Folder <T1 build folder> -Label T1_noshield            # dry-run
  .\submit_t1.ps1 -Folder <T1 build folder> -Label T1_noshield -Submit    # stage + submit
PARAMETERS: -Folder (T1 build folder with AD8317_RF.aedt), -Label (job name prefix and run folder suffix), -Design (default RF_7port), -Cores (4..12, default 12),
  -PathLimit (default 257). Output: job id; receipt <Folder>\hpc_job_<Label>.json. State change only with -Submit.
ORIGIN: derived from the earlier verified generic HFSS submit script (same template, node group, worker and switches). STATUS: first use 2026-11-27.
#>
param(
    [Parameter(Mandatory = $true)][string]$Folder,
    [Parameter(Mandatory = $true)][string]$Label,
    [string]$Design = 'RF_7port',
    [ValidateRange(4, 12)][int]$Cores = 12,
    [ValidateRange(200, 259)][int]$PathLimit = 257,
    # job ids that must finish first (keeps at most two active HFSS jobs); a failed parent blocks the child
    [int[]]$ParentJobIds = @(),
    [switch]$Submit
)
$ErrorActionPreference = 'Stop'
foreach ($name in 'XT_HPC_SCHEDULER', 'XT_HPC_SHARE', 'XT_HPC_USER', 'XT_HPC_LICENSE_HOST') {
    if (-not (Get-Item -Path "Env:$name" -ErrorAction SilentlyContinue)) { throw "Set environment variable $name first (see USAGE)." }
}
$scheduler = $env:XT_HPC_SCHEDULER
$share = $env:XT_HPC_SHARE.TrimEnd('\')
$user = $env:XT_HPC_USER
$hpc = 'C:\Program Files\Microsoft HPC Pack 2019\Bin'
$lmutil = 'C:\Program Files\ANSYS Inc\v261\licensingclient\winx64\lmutil.exe'
$project = Join-Path $Folder 'AD8317_RF.aedt'
foreach ($f in @($project, (Join-Path $Folder 'verification.json'), (Join-Path $Folder 'signal_continuity.json'), (Join-Path $Folder 'solve_ad8317_worker.bat'), (Join-Path $Folder 'export_ad8317.py'))) {
    if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { throw "Missing $f" }
}
if (Test-Path -LiteralPath "$project.lock") { throw 'Lock file next to the project.' }
$hash = (Get-FileHash -LiteralPath $project -Algorithm SHA256).Hash
$ver = Get-Content -LiteralPath (Join-Path $Folder 'verification.json') -Raw | ConvertFrom-Json
if ($ver.seven_port_valid -ne $true -or $ver.project_sha256.ToUpper() -ne $hash) { throw 'verification.json does not match the project (rebuild/verify first).' }
$sig = Get-Content -LiteralPath (Join-Path $Folder 'signal_continuity.json') -Raw | ConvertFrom-Json
if ($sig.ok -ne $true -or $sig.master_sha256.ToUpper() -ne $hash) { throw 'signal_continuity.json is not ok or belongs to another project hash.' }
$stamp = Get-Date -Format 'MMdd_HHmm'
$run = "$share\${stamp}_$Label"
$longest = ($run + '\AD8317_RF.aedtresults\RF_7port.results\DV710_S343_V679_F720\matrixReordering_1x1_CotreeOff_SMatrixOnly_Dense.dat').Length
if ($longest -gt $PathLimit) { throw "Path gate: $longest > $PathLimit" }
Write-Output "Run folder: $run (longest path $longest), $Cores cores, design $Design, project hash $hash"
if (-not $Submit) { Write-Output 'DRY RUN ONLY. Add -Submit.'; return }
$jobs = & "$hpc\job.exe" list /scheduler:$scheduler /state:running,queued /user:$user /format:list
if ($LASTEXITCODE -ne 0) { throw 'Live job query failed.' }
$active = @($jobs | Select-String '^\s*Id\s*:').Count
Write-Output "Own active/queued jobs: $active"
if ($active -ge 2 -and -not $ParentJobIds.Count) { throw 'Two jobs already active (per-user HFSS limit 2); use -ParentJobIds.' }
$line = & $lmutil lmstat -c "27001@$($env:XT_HPC_LICENSE_HOST)" -f anshpc 2>&1 | Select-String 'Users of'
Write-Output "License check: $line"
if ($line -match 'Total of (\d+) licenses issued;\s+Total of (\d+) licenses in use') {
    if (([int]$Matches[1] - [int]$Matches[2]) -lt ($Cores - 4)) { throw 'Not enough free anshpc tokens.' }
}
New-Item -ItemType Directory -Path $run | Out-Null
foreach ($f in 'AD8317_RF.aedt', 'verification.json', 'signal_continuity.json', 'solve_ad8317_worker.bat', 'export_ad8317.py') { Copy-Item -LiteralPath (Join-Path $Folder $f) -Destination $run }
& robocopy (Join-Path $Folder 'inputs') (Join-Path $run 'inputs') /E /XD ad8317_original.aedb /COPY:DAT /DCOPY:T /R:1 /W:2 /XJ /MT:8 /NP /NFL /NDL | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Input staging failed: $LASTEXITCODE" }
if ((Get-FileHash -LiteralPath (Join-Path $run 'AD8317_RF.aedt')).Hash -ne $hash) { throw 'Hash mismatch after copy.' }
$command = 'cmd.exe /d /c ""{0}" "{1}" "{2}" "{3}" "{4}""' -f (Join-Path $run 'solve_ad8317_worker.bat'), (Join-Path $run 'AD8317_RF.aedt'), $Design, $run, $Cores
$arguments = @('submit', "/scheduler:$scheduler", '/jobtemplate:DefaultAEDT26R1', '/nodegroup:AEDT26R1', "/numcores:$Cores", '/singlenode:true',
    '/orderby:cores,memory', "/workdir:$run", "/jobname:${Label}_$stamp")
if ($ParentJobIds.Count) { $arguments += "/parentjobids:$($ParentJobIds -join ',')" }
$arguments += $command
$output = & "$hpc\job.exe" @arguments 2>&1
$rc = $LASTEXITCODE
$output | Out-File -FilePath (Join-Path $run 'submission.txt')
if ($rc -ne 0) { throw "Scheduler rejected the job (exit $rc): $output" }
$id = [int]([regex]::Match(($output -join ' '), 'ID:\s*(\d+)').Groups[1].Value)
Write-Output "Job $id submitted, run folder $run"
[pscustomobject]@{ Label = $Label; JobId = $id; Run = $run; Cores = $Cores; Design = $Design; ProjectSha256 = $hash; Submitted = (Get-Date -Format s) } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Folder "hpc_job_$Label.json")
