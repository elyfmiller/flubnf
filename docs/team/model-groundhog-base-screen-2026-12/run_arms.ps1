# The base screen's replays on Ely's Windows PC: run_arm.py for each arm in
# turn on one data set, the hub checked against its commit, a state folder
# under the output, below-normal priority, one log per arm (.out, .err).
#   run_arms.ps1 -Out <folder> -Data R -Arms G,K05
# R reads the hub worktree at 3a83d410; N the worktree at cdcepi main.
param([Parameter(Mandatory = $true)][string]$Out,
      [Parameter(Mandatory = $true)][ValidateSet('R', 'N')][string]$Data,
      [Parameter(Mandatory = $true)][string[]]$Arms,
      [string]$Python = 'C:\Users\efinn\GitHub\flubnf-model\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
# powershell -File passes 'G,K05' as one string
$Arms = @($Arms | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$Hubs = @{ 'R' = @('C:\Users\efinn\GitHub\FluSight-forecast-hub-model-3a83d410', '3a83d410');
           'N' = @('C:\Users\efinn\GitHub\FluSight-forecast-hub-model-main', '9224a267') }
$hub, $want = $Hubs[$Data]
$head = (git -C $hub rev-parse --short=8 HEAD).Trim()
if ($head -ne $want) { throw "hub for $Data at $head, not $want" }
$env:FLUBNF_HUB = $hub
$env:FLUBNF_ENGINE = 'public'
$env:FLUBNF_STATE_DIR = "$Out\state"
$env:FLUBNF_SHORTCUTS = 'off'
$env:FLUBNF_UPDATE = 'off'
$env:PYTHONPATH = $Repo
New-Item -ItemType Directory -Force "$Out\logs" | Out-Null
foreach ($arm in $Arms) {
    $log = "$Out\logs\$Data-$arm-$(Get-Date -Format yyyyMMdd-HHmmss).log"
    "start $((Get-Date).ToUniversalTime().ToString('s'))Z code $((git -C $Repo rev-parse --short=8 HEAD).Trim()) dirty $([bool](git -C $Repo status --porcelain -uno -- app flubnf)) hub $head arm $arm data $Data launcher $PID" | Out-File $log -Encoding utf8
    $p = Start-Process -FilePath $Python `
        -ArgumentList @("`"$PSScriptRoot\run_arm.py`"", $arm, $Data, "`"$Out`"") `
        -WorkingDirectory $Repo -NoNewWindow -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
    $null = $p.Handle   # held, so ExitCode is readable after the exit
    try { $p.PriorityClass = 'BelowNormal' } catch {}
    "pid $($p.Id)" | Out-File $log -Append -Encoding utf8
    $p.WaitForExit()
    "exit $($p.ExitCode) $((Get-Date).ToUniversalTime().ToString('s'))Z" | Out-File $log -Append -Encoding utf8
    if ($p.ExitCode -ne 0) { exit $p.ExitCode }
}
