# The level screen's runs on Ely's Windows PC, in the replays' environment
# (the engine named, a state folder under the output, shortcuts and
# updates off, below-normal priority), one log per step (.out, .err).
#   run.ps1 -Out <folder> -Step oracle [-Seasons 2023-24]
#   run.ps1 -Out <folder> -Step groundhog -Data R -Arms G,L05,L1,LB05,LB1
#   run.ps1 -Out <folder> -Step identity
#   run.ps1 -Out <folder> -Step score
# oracle reads the weight screen's run folder and the hub clone at
# 09c96ec8; groundhog R the hub worktree at 3a83d410, N the worktree at
# cdcepi main 9224a267; identity the base screen's run folder; score all of
# them.
param([Parameter(Mandatory = $true)][string]$Out,
      [Parameter(Mandatory = $true)][ValidateSet('oracle', 'groundhog', 'identity', 'score')][string]$Step,
      [ValidateSet('R', 'N')][string]$Data = 'R',
      [string[]]$Arms = @(),
      [string]$Seasons = '2023-24,2024-25,2025-26',
      [string]$Python = 'C:\Users\efinn\GitHub\flubnf-model\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
$Arms = @($Arms | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$Research = "$env:USERPROFILE\flubnf-model-research"
$Weight = "$Research\oracle-weight-screen-2026-11\run"
$BaseRun = "$Research\groundhog-base-screen-2026-12\run"
$Hubs = @{ 'P' = @('C:\Users\efinn\GitHub\FluSight-forecast-hub-model', '09c96ec8');
           'R' = @('C:\Users\efinn\GitHub\FluSight-forecast-hub-model-3a83d410', '3a83d410');
           'N' = @('C:\Users\efinn\GitHub\FluSight-forecast-hub-model-main', '9224a267') }
foreach ($k in $Hubs.Keys) {
    $h, $want = $Hubs[$k]
    $head = (git -C $h rev-parse --short=8 HEAD).Trim()
    if ($head -ne $want) { throw "hub $k at $head, not $want" }
}
# the arms are built on a commit, not on a working tree; scratch runs
# before the freeze called the scripts directly
$dirty = git -C $Repo status --porcelain -- app flubnf docs/team/model-level-screen-2026-12
if ($dirty) { throw "the tree differs from its commit:`n$($dirty -join "`n")" }
foreach ($n in 'FLUBNF_PYBNF', 'FLUBNF_PY_ENGINE', 'FLUBNF_PY_ENGINE_PUBLIC') {
    Set-Item "env:$n" ([Environment]::GetEnvironmentVariable($n, 'User'))
}
$env:FLUBNF_ENGINE = 'public'
$env:FLUBNF_STATE_DIR = "$Out\state"
$env:FLUBNF_SHORTCUTS = 'off'
$env:FLUBNF_UPDATE = 'off'
$env:PYTHONPATH = $Repo
New-Item -ItemType Directory -Force "$Out\logs" | Out-Null

function Invoke-Step([string]$Tag, [string]$Hub, [string[]]$ArgList) {
    $env:FLUBNF_HUB = $Hub
    $log = "$Out\logs\$Tag-$(Get-Date -Format yyyyMMdd-HHmmss).log"
    "start $((Get-Date).ToUniversalTime().ToString('s'))Z code $((git -C $Repo rev-parse --short=8 HEAD).Trim()) dirty $([bool](git -C $Repo status --porcelain -uno -- app flubnf)) hub $((git -C $Hub rev-parse --short=8 HEAD).Trim()) step $Tag launcher $PID" | Out-File $log -Encoding utf8
    $p = Start-Process -FilePath $Python -ArgumentList $ArgList -WorkingDirectory $Repo `
        -NoNewWindow -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
    $null = $p.Handle   # held, so ExitCode is readable after the exit
    try { $p.PriorityClass = 'BelowNormal' } catch {}
    "pid $($p.Id)" | Out-File $log -Append -Encoding utf8
    $p.WaitForExit()
    "exit $($p.ExitCode) $((Get-Date).ToUniversalTime().ToString('s'))Z" | Out-File $log -Append -Encoding utf8
    if ($p.ExitCode -ne 0) { exit $p.ExitCode }
}

switch ($Step) {
    'oracle' {
        Invoke-Step "oracle-$($Seasons -replace ',', '+')" $Hubs['P'][0] @(
            "`"$PSScriptRoot\oracle_arms.py`"", "`"$Weight`"", "`"$Out`"", '--seasons', $Seasons)
    }
    'groundhog' {
        foreach ($arm in $Arms) {
            Invoke-Step "groundhog-$Data-$arm" $Hubs[$Data][0] @(
                "`"$PSScriptRoot\groundhog_arm.py`"", $arm, $Data, "`"$Out\groundhog`"")
        }
    }
    'identity' {
        Invoke-Step 'identity' $Hubs['R'][0] @(
            "`"$PSScriptRoot\identity.py`"", "`"$Out\groundhog`"", "`"$BaseRun`"")
    }
    'score' {
        Invoke-Step 'score' $Hubs['P'][0] @(
            "`"$PSScriptRoot\score.py`"", "`"$Out`"", $Hubs['R'][0], $Hubs['N'][0])
    }
}
