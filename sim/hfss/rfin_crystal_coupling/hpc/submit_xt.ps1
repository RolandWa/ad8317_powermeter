<#
.SYNOPSIS
Stage the RFIN/crystal coupling models on the cluster share and submit them as two unattended jobs (lanes); dry-run by default.

.DESCRIPTION
Each lane is ONE scheduler job that runs solve_xt_worker.bat on one node (12 cores) and solves its list of models one after another
(a failed item does not stop the rest). Two lanes = two HFSS seats, the per-user limit of the cluster. The jobs are submitted without
any monitoring flag: they run on the cluster whether or not this PC stays on. Nothing is waited for.
Checks before anything is copied: build_report.json valid = true for every model, no .lock, SHA-256 of the staged copy equals the source,
path-length gate (longest file path of a run <= PathLimit), live job count of the user (< 2 active), free anshpc tokens (cores - 4).

USAGE (PowerShell 7, VPN, HPC Pack client; AEDT is NOT needed on this PC):
  $env:XT_HPC_SCHEDULER = '<head node host name>'; $env:XT_HPC_SHARE = '<UNC folder on the share>'; $env:XT_HPC_USER = '<DOMAIN\user>'
  $env:XT_HPC_LICENSE_HOST = '<license server host>'
  $env:XT_WORK = '<local work folder that holds models\<variant>\XT_<variant>.aedt>'
  .\submit_xt.ps1                      # dry-run: prints the plan and the checks
  .\submit_xt.ps1 -Submit              # stage + submit; writes <XT_WORK>\hpc_jobs.json
PARAMETERS: -Cores (int 4..12, default 12, anshpc tokens = cores - 4), -PathLimit (int, default 257, physical limit 259),
  -Lanes (hashtable name -> item list; default two lanes below), -RerunLane (string; submit only this lane, new run folder), -ParentJobIds (int[]; start after these jobs).
OUTPUT: job ids, run folders, receipts. State change only with -Submit: creates folders on the share, submits jobs.
ORIGIN: derived from the verified generic HFSS submit script of the earlier AD8317 work (same template, node group and switches).
STATUS: untested until the first run; the WaitForLicense behaviour is inside the worker (-waitforlicense), so a busy licence queues.
#>
param(
    [switch]$Submit,
    [ValidateRange(4, 12)][int]$Cores = 12,
    [ValidateRange(200, 259)][int]$PathLimit = 257,
    [string]$RerunLane = '',
    # lane with Q3D items only: it takes no HFSS seat, so the two-active-jobs gate below is skipped (Q3D has its own licence; check anshpc yourself)
    [switch]$NoHfssSeat,
    # job ids that must finish first (keeps the per-user limit of two active HFSS jobs); a failed parent blocks the child, so check it in the morning
    [int[]]$ParentJobIds = @(),
    # lane name -> work items "variant:kind"; kind hfss (design XT) or q3d (design Q3D). Lane A and B are balanced by expected time.
    [hashtable]$Lanes = @{
        A = @('noshield:hfss', 'shield_rf:hfss')
        B = @('shield_rfxtal:hfss', 'noshield:q3d', 'shield_rf:q3d', 'shield_rfxtal:q3d')
    }
)
$ErrorActionPreference = 'Stop'
foreach ($name in 'XT_HPC_SCHEDULER', 'XT_HPC_SHARE', 'XT_HPC_USER', 'XT_HPC_LICENSE_HOST', 'XT_WORK') {
    if (-not (Get-Item -Path "Env:$name" -ErrorAction SilentlyContinue)) { throw "Set environment variable $name first (see USAGE)." }
}
$scheduler = $env:XT_HPC_SCHEDULER
$share = $env:XT_HPC_SHARE.TrimEnd('\')
$user = $env:XT_HPC_USER
$work = $env:XT_WORK.TrimEnd('\')
$hpc = 'C:\Program Files\Microsoft HPC Pack 2019\Bin'
$lmutil = 'C:\Program Files\ANSYS Inc\v261\licensingclient\winx64\lmutil.exe'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$stamp = Get-Date -Format 'MMdd_HHmm'
$names = if ($RerunLane) { @($RerunLane) } else { @($Lanes.Keys | Sort-Object) }
$longestSuffix = '\XT_shield_rfxtal.aedtresults\XT.results\DV710_S343_V679_F720\matrixReordering_1x1_CotreeOff_SMatrixOnly_Dense.dat'

# 1. model checks and the file list per lane
$plan = @{}
foreach ($lane in $names) {
    $variants = @($Lanes[$lane] | ForEach-Object { ($_ -split ':')[0] } | Select-Object -Unique)
    foreach ($v in $variants) {
        $dir = Join-Path $work "models\$v"
        $proj = Join-Path $dir "XT_$v.aedt"
        if (-not (Test-Path -LiteralPath $proj)) { throw "Missing model $proj" }
        if (Test-Path -LiteralPath "$proj.lock") { throw "Lock file next to $proj (AEDT open or crashed)." }
        $report = Get-Content -LiteralPath (Join-Path $dir 'build_report.json') -Raw | ConvertFrom-Json
        if ($report.valid -ne $true) { throw "build_report.json of $v is not valid." }
    }
    $run = "$share\${stamp}_$lane"
    $longest = ($run + '\models\shield_rfxtal' + $longestSuffix).Length
    if ($longest -gt $PathLimit) { throw "Path gate: $longest characters > $PathLimit for lane $lane" }
    $plan[$lane] = @{ Run = $run; Variants = $variants; Items = $Lanes[$lane]; Longest = $longest }
    Write-Output "Lane ${lane}: run folder $run, items $($Lanes[$lane] -join ' '), longest path $longest"
}
if (-not $Submit) { Write-Output 'DRY RUN ONLY. Add -Submit to stage and submit.'; return }

# 2. live state: own active jobs and licence tokens
$jobs = & "$hpc\job.exe" list /scheduler:$scheduler /state:running,queued /user:$user /format:list
if ($LASTEXITCODE -ne 0) { throw 'Live job query failed.' }
$active = @($jobs | Select-String '^\s*Id\s*:').Count
Write-Output "Own active/queued jobs: $active"
if (($active + $names.Count) -gt 2 -and -not $ParentJobIds.Count -and -not $NoHfssSeat) { throw 'More than two jobs would be active (per-user HFSS limit 2).' }
$tokens = $Cores - 4
$line = & $lmutil lmstat -c "27001@$($env:XT_HPC_LICENSE_HOST)" -f anshpc 2>&1 | Select-String 'Users of'
Write-Output "License check: $line"
if ($line -match 'Total of (\d+) licenses issued;\s+Total of (\d+) licenses in use') {
    $free = [int]$Matches[1] - [int]$Matches[2]
    if ($free -lt ($tokens * $names.Count)) { throw "Only $free anshpc tokens free, need $($tokens * $names.Count)." }
}

# 3. stage (copy + hash check) and submit, lane by lane
$receipts = @()
foreach ($lane in $names) {
    $p = $plan[$lane]
    New-Item -ItemType Directory -Path "$($p.Run)\models", "$($p.Run)\out" -Force | Out-Null
    foreach ($f in 'solve_xt_worker.bat', 'export_xt.py', 'export_q3d.py') {
        Copy-Item -LiteralPath (Join-Path $here $f) -Destination $p.Run
    }
    foreach ($v in $p.Variants) {
        $dst = "$($p.Run)\models\$v"
        New-Item -ItemType Directory -Path $dst -Force | Out-Null
        $src = Join-Path $work "models\$v\XT_$v.aedt"
        Copy-Item -LiteralPath $src -Destination $dst
        Get-ChildItem -LiteralPath (Join-Path $work "models\$v") -Filter 'q3d_nets_*.json' | Copy-Item -Destination $dst
        Copy-Item -LiteralPath (Join-Path $work "models\$v\build_report.json") -Destination $dst
        if ((Get-FileHash -LiteralPath $src).Hash -ne (Get-FileHash -LiteralPath "$dst\XT_$v.aedt").Hash) { throw "Hash mismatch after copy of $v" }
    }
    $command = 'cmd.exe /d /c ""{0}" {1} "{2}" {3}"' -f "$($p.Run)\solve_xt_worker.bat", $Cores, $p.Run, ($p.Items -join ' ')
    $arguments = @('submit', "/scheduler:$scheduler", '/jobtemplate:DefaultAEDT26R1', '/nodegroup:AEDT26R1', "/numcores:$Cores",
        '/singlenode:true', '/orderby:cores,memory', "/workdir:$($p.Run)", "/jobname:XT_${lane}_$stamp")
    if ($ParentJobIds.Count) { $arguments += "/parentjobids:$($ParentJobIds -join ',')" }
    $arguments += $command
    $output = & "$hpc\job.exe" @arguments 2>&1
    $rc = $LASTEXITCODE
    $output | Out-File -FilePath "$($p.Run)\submission.txt"
    if ($rc -ne 0) { throw "Scheduler rejected lane $lane (exit $rc): $output" }
    $id = [int]([regex]::Match(($output -join ' '), 'ID:\s*(\d+)').Groups[1].Value)
    Write-Output "Lane $lane submitted: job $id, run $($p.Run)"
    $receipts += [pscustomobject]@{ Lane = $lane; JobId = $id; Run = $p.Run; Items = ($p.Items -join ' '); Cores = $Cores; Submitted = (Get-Date -Format s) }
}
$jsonFile = Join-Path $work 'hpc_jobs.json'
$old = @()
if (Test-Path $jsonFile) { $old = @(Get-Content $jsonFile -Raw | ConvertFrom-Json) }
@($old) + @($receipts) | ConvertTo-Json | Set-Content -LiteralPath $jsonFile
