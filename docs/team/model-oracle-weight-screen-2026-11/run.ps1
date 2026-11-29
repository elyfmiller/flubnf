# Runs score.py, arms.py, prebuild.py or pack.py from the weight screen's
# folder with replay.ps1's environment, below-normal priority, output logged
# in the run's logs folder.
#   run.ps1 -Name check-2023-24 -Script arms.py -PyArgs 'check','<out>','--seasons','2023-24'
param([Parameter(Mandatory = $true)][string]$Name, [Parameter(Mandatory = $true)][string]$Script,
      [string[]]$PyArgs = @())
$ErrorActionPreference = 'Stop'
$Repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$Dir = $PSScriptRoot
$Out = "$env:USERPROFILE\flubnf-model-research\oracle-weight-screen-2026-11\run"
$Hub = 'C:\Users\efinn\GitHub\FluSight-forecast-hub-model'
$head = (git -C $Hub rev-parse --short=8 HEAD).Trim()
if ($head -ne '09c96ec8') { throw "hub clone at $head, not 09c96ec8" }
foreach ($n in 'FLUBNF_PYBNF', 'FLUBNF_PY_ENGINE', 'FLUBNF_PY_ENGINE_PUBLIC') {
    Set-Item "env:$n" ([Environment]::GetEnvironmentVariable($n, 'User'))
}
$env:FLUBNF_ENGINE = 'public'
$env:FLUBNF_HUB = $Hub
$env:FLUBNF_STATE_DIR = "$env:TEMP\flubnf-model-state"
$env:FLUBNF_SHORTCUTS = 'off'
$env:FLUBNF_UPDATE = 'off'
$env:PYTHONPATH = $Repo
$env:PYTHONDONTWRITEBYTECODE = '1'
$log = "$Out\logs\$Name.log"
$ScriptPath = if ([System.IO.Path]::IsPathRooted($Script)) { $Script } else { "$Dir\$Script" }
"start $((Get-Date).ToUniversalTime().ToString('s'))Z repo $((git -C $Repo rev-parse --short=8 HEAD).Trim()) hub $head" | Out-File $log -Encoding utf8
$p = Start-Process -FilePath "$Repo\.venv\Scripts\python.exe" -ArgumentList (@("`"$ScriptPath`"") + ($PyArgs | ForEach-Object { "`"$_`"" })) `
    -WorkingDirectory $Repo -NoNewWindow -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$null = $p.Handle
try { $p.PriorityClass = 'BelowNormal' } catch {}
$p.WaitForExit()
"exit $($p.ExitCode) $((Get-Date).ToUniversalTime().ToString('s'))Z" | Out-File $log -Append -Encoding utf8
"exit $($p.ExitCode)"
Get-Content "$log.out" -Tail 8
Get-Content "$log.err" -Tail 8
