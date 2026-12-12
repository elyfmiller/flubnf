# The seeding screen's replays on Ely's Windows PC, one step after another:
# the engine named, the hub each data set reads (P: the clone at 09c96ec8;
# S: its worktree at cdcepi main 59380307), a temporary state folder,
# below-normal priority, logged. A step is <data>:<arm>; -Extra goes to
# replay.py after the step's arguments.
#   replay.ps1 -Out <folder> -Steps 'S:L','S:U','P:U'
#   replay.ps1 -Out <folder> -Steps 'P:L' -Extra '--weeks','2023-10-07' -Tag check
param([Parameter(Mandatory = $true)][string]$Out, [Parameter(Mandatory = $true)][string[]]$Steps,
      [string[]]$Extra = @(), [string]$Tag = 'replay')
$ErrorActionPreference = 'Stop'
# powershell -File passes 'S:L,S:U' as one string
$Steps = @($Steps | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$Hubs = @{ 'P' = @('C:\Users\efinn\GitHub\FluSight-forecast-hub-model', '09c96ec8');
           'S' = @('C:\Users\efinn\GitHub\FluSight-forecast-hub-model-2026-27', '59380307') }
foreach ($n in 'FLUBNF_PYBNF', 'FLUBNF_PY_ENGINE', 'FLUBNF_PY_ENGINE_PUBLIC') {
    Set-Item "env:$n" ([Environment]::GetEnvironmentVariable($n, 'User'))
}
$env:FLUBNF_ENGINE = 'public'
$env:FLUBNF_STATE_DIR = "$env:TEMP\flubnf-model-state"
$env:FLUBNF_SHORTCUTS = 'off'
$env:FLUBNF_UPDATE = 'off'
$env:PYTHONPATH = $Repo
New-Item -ItemType Directory -Force "$Out\logs" | Out-Null
foreach ($step in $Steps) {
    $data, $arm = $step.Split(':')
    $hub, $want = $Hubs[$data]
    $head = (git -C $hub rev-parse --short=8 HEAD).Trim()
    if ($head -ne $want) { throw "hub for $data at $head, not $want" }
    $env:FLUBNF_HUB = $hub
    $log = "$Out\logs\$Tag-$data-$arm-$(Get-Date -Format yyyyMMdd-HHmmss).log"
    "start $((Get-Date).ToUniversalTime().ToString('s'))Z repo $((git -C $Repo rev-parse --short=8 HEAD).Trim()) dirty $([bool](git -C $Repo status --porcelain -- app flubnf)) hub $head engine public step $step" | Out-File $log -Encoding utf8
    $p = Start-Process -FilePath "$Repo\.venv\Scripts\python.exe" `
        -ArgumentList (@("`"$PSScriptRoot\replay.py`"", "`"$Out`"", '--data', $data, '--arm', $arm) + $Extra) `
        -WorkingDirectory $Repo -NoNewWindow -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
    $null = $p.Handle   # held, so ExitCode is readable after the exit
    try { $p.PriorityClass = 'BelowNormal' } catch {}
    "pid $($p.Id)" | Out-File $log -Append -Encoding utf8
    $p.WaitForExit()
    "exit $($p.ExitCode) $((Get-Date).ToUniversalTime().ToString('s'))Z" | Out-File $log -Append -Encoding utf8
    if ($p.ExitCode -ne 0) { exit $p.ExitCode }
}
