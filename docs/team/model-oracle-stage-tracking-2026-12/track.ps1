# The Oracle stage weight's round-by-round tracking on Ely's Windows PC:
# moves the tracking hub worktree to cdcepi main, then runs track.py at
# below-normal priority with one log per run.
#   track.ps1 [-Out <folder>] [-Hub <folder>] [-Data <folder>]
# The hub worktree is this lane's own (FluSight-forecast-hub-model-track,
# shared with the Groundhog's tracking; never run the two at once). The
# rounds' run folders, copied from the laptop, go in <Out>\inbox.
param([string]$Out = "$env:USERPROFILE\flubnf-model-research\oracle-stage-tracking-2026-12",
      [string]$Hub = 'C:\Users\efinn\GitHub\FluSight-forecast-hub-model-track',
      [string]$Python = 'C:\Users\efinn\GitHub\flubnf-model\.venv\Scripts\python.exe',
      [string]$Data = "$PSScriptRoot\data")
$ErrorActionPreference = 'Stop'
$Repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
New-Item -ItemType Directory -Force "$Out\logs", "$Out\inbox" | Out-Null
$log = "$Out\logs\track-$(Get-Date -Format yyyyMMdd-HHmmss).log"
$env:GCM_INTERACTIVE = 'never'
git -C $Hub fetch -q origin main
if ($LASTEXITCODE -ne 0) { throw "fetch failed" }
git -C $Hub checkout -q --detach origin/main
if ($LASTEXITCODE -ne 0) { throw "checkout failed" }
$head = (git -C $Hub rev-parse --short=8 HEAD).Trim()
$env:FLUBNF_HUB = $Hub
$env:FLUBNF_ENGINE = 'public'
$env:FLUBNF_STATE_DIR = "$Out\state"
$env:FLUBNF_SHORTCUTS = 'off'
$env:FLUBNF_UPDATE = 'off'
$env:PYTHONPATH = $Repo
"start $((Get-Date).ToUniversalTime().ToString('s'))Z code $((git -C $Repo rev-parse --short=8 HEAD).Trim()) dirty $([bool](git -C $Repo status --porcelain -uno -- app flubnf)) hub $head launcher $PID" | Out-File $log -Encoding utf8
$p = Start-Process -FilePath $Python -ArgumentList @("`"$PSScriptRoot\track.py`"", "`"$Out`"") `
    -WorkingDirectory $Repo -NoNewWindow -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$null = $p.Handle
try { $p.PriorityClass = 'BelowNormal' } catch {}
"pid $($p.Id)" | Out-File $log -Append -Encoding utf8
$p.WaitForExit()
"exit $($p.ExitCode) $((Get-Date).ToUniversalTime().ToString('s'))Z" | Out-File $log -Append -Encoding utf8
Get-Content "$log.out"
if ($p.ExitCode -ne 0) { Get-Content "$log.err" -Tail 20; exit $p.ExitCode }
# the record beside this script: every round's arms, the refusals, the
# duplicate folders, the cells and the table (the copied run folders, logs and state stay in -Out)
New-Item -ItemType Directory -Force $Data | Out-Null
foreach ($d in 'rounds', 'refused', 'duplicates') {
    if (Test-Path "$Out\$d") {
        $null = robocopy "$Out\$d" "$Data\$d" /E /NJH /NJS /NFL /NDL
        if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE)" }
    }
}
foreach ($f in 'cells.csv.gz', 'table.md') { Copy-Item "$Out\$f" "$Data\$f" -Force }
exit 0
