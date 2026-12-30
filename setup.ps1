# flubnf one-command setup (Windows), twin of setup.sh. Idempotent.
#   powershell -NoProfile -ExecutionPolicy Bypass -File setup.ps1 [-NoPrompt] [-ShowDefenderExclusion] [-Engine private|public]
# -NoProfile: a profile's $ErrorActionPreference = "Stop" makes git's stderr fatal.
# -NoPrompt: ask nothing (FluBNF.bat, CI); otherwise the only question is the
#   winget Strawberry Perl offer, and only in an interactive session.
# -ShowDefenderExclusion: print the scanning-exclusion detail; changes nothing.
#   A switch, never a prompt or default: someone has to ask for it.
# -Engine: which engine this copy of FluBNF runs (docs\ENGINE.md), recorded
#   in .flubnf.env.cmd as FLUBNF_ENGINE. -Engine public is the default:
#   public PyBNF from engine-requirements.txt, in a venv of its own, which
#   FluBNF.bat installs. -Engine private is the fallback, the lab's PyBNF
#   fork. Without -Engine the recorded choice stands, and with no record the
#   public engine runs. -Engine is recorded first, before anything is
#   installed, so a run that stops early still switches; and -Engine
#   private on a PC whose private engine already loads stops there: no pip
#   and no network, seconds, as setup_engine.sh --private does.
param([switch]$NoPrompt, [switch]$ShowDefenderExclusion,
      [ValidateSet("private", "public")][string]$Engine = "")
# ValidateSet takes any case (-Engine PRIVATE): the record is written in
# the spelling the docs, FluBNF.bat and the tests use.
if ($Engine) { $Engine = $Engine.ToLowerInvariant() }

# "Continue" on purpose: under "Stop" any native stderr line (git progress) is
# terminating. So every native call reads its exit code on the NEXT statement;
# Invoke-Captured also reports "never ran" ($LASTEXITCODE is stale then).
$ErrorActionPreference = "Continue"

function Say($m)  { Write-Host "`n== $m ==" }
function Ok($m)   { Write-Host "  + $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  ! $m" -ForegroundColor Yellow }
function Info($m) { Write-Host "  $m" }

function Invoke-Captured {
    <# Run a native command, capturing stdout+stderr: @{ Ran; Code; Output }.
       The caller prints Output only on failure. #>
    param([string]$Exe, [string[]]$Arguments = @())
    if (-not (Get-Command $Exe -ErrorAction SilentlyContinue)) {
        return @{ Ran = $false; Code = $null
                  Output = @("$Exe was not found on PATH, so it never ran") }
    }
    $out = & $Exe @Arguments 2>&1
    $code = $LASTEXITCODE          # read HERE, on the next statement, always
    return @{ Ran = $true; Code = $code
              Output = @($out | ForEach-Object { "$_" }) }
}

function CodeStr($res) {
    if ($res.Ran) { "exit code $($res.Code)" } else { "never started" }
}

function Show-Output($res, [int]$Max = 20) {
    $lines = @($res.Output)
    if ($lines.Count -eq 0) { return }
    foreach ($l in ($lines | Select-Object -Last $Max)) { Write-Host "      $l" }
}

$Interactive = ((-not $NoPrompt) -and (-not $env:CI) -and
                [Environment]::UserInteractive)

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
# This script as the docs start it, for the lines that name another run of
# it: typed as printed, it runs in Command Prompt and in PowerShell alike.
$SelfCmd = "powershell -NoProfile -ExecutionPolicy Bypass -File `"$($MyInvocation.MyCommand.Path)`""

# Checkouts default under %LOCALAPPDATA%\FluBNF, not Documents. Controlled
# Folder Access, when switched on, lets only trusted programs write to
# Documents (and Pictures, Videos, Music, Favorites), and git.exe/python.exe
# are not trusted: the user sees a plain permission error that never names
# Defender (event 1123; docs\WINDOWS.md has the log). Microsoft ships it off,
# but it is on for at least one machine here, so the defaults must not rely
# on it; this script asks the machine rather than assuming either way.
# %LOCALAPPDATA%: per-user, no admin, not roamed or synced by OneDrive. ~\.venvs
# is safe (CFA guards named folders, not the profile root). macOS/Linux keep
# ~/Documents/GitHub.
# Profile root: prefer %USERPROFILE%, as FluBNF.bat and settings.py do; $HOME
# can differ (AD home directories), so LOOKUPS of earlier installs probe both.
$ProfileRoot = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
$LocalAppData = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA }
                else { Join-Path $ProfileRoot "AppData\Local" }
$FluBnfRoot = Join-Path $LocalAppData "FluBNF"

function Get-ProfileRoots {
    <# Every spelling of the profile root, most authoritative first, deduplicated. #>
    $out = @()
    foreach ($r in @($ProfileRoot, $HOME, $env:USERPROFILE)) {
        if ($r -and ($out -notcontains $r)) { $out += $r }
    }
    return @($out)
}
$LegacyRoots = @(Get-ProfileRoots | ForEach-Object {
    Join-Path $_ "Documents\GitHub" })

$script:ReusedLegacy = @()
function Resolve-Checkout {
    <# FLUBNF_* wins; then an EXISTING checkout at the old Documents default,
       used where it stands (never moved or copied; announced in the plan);
       then the default under %LOCALAPPDATA%. #>
    param([string]$FromEnv, [string]$Name)
    if ($FromEnv) { return $FromEnv }
    foreach ($root in $LegacyRoots) {
        $legacy = Join-Path $root $Name
        if (Test-Path -LiteralPath $legacy) {
            $script:ReusedLegacy += $legacy
            return $legacy
        }
    }
    return (Join-Path $FluBnfRoot $Name)
}

function Test-EngineOnDisk {
    <# Is there an engine at $Path: a git checkout, or an archive unpacked by
       FluBNF.bat (pybnf\pf.py, no .git)? A folder that is merely there does
       not count. [IO.Path]::Combine, not Join-Path: Join-Path fails on a
       drive that is not attached, and a pin to an unplugged D: is allowed. #>
    param([string]$Path)
    if (-not $Path) { return $false }
    try {
        $git = [IO.Path]::Combine($Path, ".git")
        $pf = [IO.Path]::Combine($Path, "pybnf\pf.py")
    } catch { return $false }
    return ((Test-Path -LiteralPath $git) -or (Test-Path -LiteralPath $pf))
}

$script:IgnoredPyBnfPin = $null
function Resolve-PyBnf {
    <# The engine checkout, in FluBNF.bat's order: the two must agree, or one
       installs an engine the other cannot find. FLUBNF_PYBNF counts only when
       an engine is there, because earlier releases recorded the default
       before anything existed. Then PyBNF-pf (the dev host's name) before
       PyBNF-Private (the repo's name, and where the archive unpacks), each at
       the old Documents default before %LOCALAPPDATA%; else the default a
       clone would go to. A trailing backslash is trimmed: inside the quotes
       of a printed command it would escape the closing one. #>
    if ($env:FLUBNF_PYBNF) {
        $pin = $env:FLUBNF_PYBNF.TrimEnd('\', '/')
        if (Test-EngineOnDisk $pin) { return $pin }
        $script:IgnoredPyBnfPin = $pin
    }
    foreach ($name in @("PyBNF-pf", "PyBNF-Private")) {
        foreach ($root in $LegacyRoots) {
            $legacy = Join-Path $root $name
            if (Test-EngineOnDisk $legacy) {
                $script:ReusedLegacy += $legacy
                return $legacy
            }
        }
        $local = Join-Path $FluBnfRoot $name
        if (Test-EngineOnDisk $local) { return $local }
    }
    return (Join-Path $FluBnfRoot "PyBNF-pf")
}

function Resolve-ProfilePath {
    <# A profile-relative path: %USERPROFILE%'s, unless only another root's
       copy exists (an earlier install must not be stranded). #>
    param([string]$Relative)
    $preferred = Join-Path $ProfileRoot $Relative
    if (Test-Path -LiteralPath $preferred) { return $preferred }
    foreach ($root in (Get-ProfileRoots)) {
        $cand = Join-Path $root $Relative
        if (Test-Path -LiteralPath $cand) { return $cand }
    }
    return $preferred
}

function Test-PathInside {
    <# Is $Child $Parent or beneath it? Lexical only: paths may not exist yet. #>
    param([string]$Child, [string]$Parent)
    if (-not $Child -or -not $Parent) { return $false }
    try {
        $c = [IO.Path]::GetFullPath($Child).TrimEnd('\')
        $p = [IO.Path]::GetFullPath($Parent).TrimEnd('\')
    } catch { return $false }
    if (-not $p) { return $false }
    if ($c -eq $p) { return $true }
    return $c.StartsWith(($p + '\'), [StringComparison]::OrdinalIgnoreCase)
}

function Get-ProtectedFolders {
    <# CFA's documented default folders (plus Public and Desktop: this only
       decides whether to WARN, so erring wide is cheap). GetFolderPath follows
       OneDrive KFM; literal paths under every profile root are added too. The
       caller unions in the machine's own list; this is the fallback when
       Defender will not say (CFA off, or not elevated). #>
    $out = @()
    foreach ($n in @("MyDocuments", "Desktop", "DesktopDirectory",
                     "MyPictures", "MyVideos", "MyMusic", "Favorites",
                     "CommonDocuments", "CommonDesktopDirectory",
                     "CommonPictures", "CommonVideos", "CommonMusic")) {
        try { $p = [Environment]::GetFolderPath($n) } catch { $p = $null }
        if ($p) { $out += $p }
    }
    foreach ($root in (Get-ProfileRoots)) {
        foreach ($n in @("Documents", "Desktop", "Pictures", "Videos",
                         "Music", "Favorites")) {
            $out += (Join-Path $root $n)
        }
    }
    return @($out | Where-Object { $_ } | Select-Object -Unique)
}

function Get-CfaState {
    <# @{ State; Why; Folders }, State "on"/"audit"/"off"/"unknown". Never
       assumes Get-MpPreference works (module missing, third-party AV, old
       build): "unknown" plus the reason. Modes: 0 off, 1 on, 2 audit, 3/4
       boot sectors only (= off for folders). The number or the enum name is
       accepted; anything else is reported verbatim. #>
    if (-not (Get-Command Get-MpPreference -ErrorAction SilentlyContinue)) {
        return @{ State = "unknown"; Folders = @()
                  Why = "Get-MpPreference is not available on this machine" }
    }
    try { $pref = Get-MpPreference -ErrorAction Stop }
    catch {
        return @{ State = "unknown"; Folders = @()
                  Why = "Get-MpPreference failed: $($_.Exception.Message)" }
    }
    if ($null -eq $pref) {
        return @{ State = "unknown"; Folders = @()
                  Why = "Get-MpPreference returned nothing" }
    }
    # The machine's own lists (added folders; the built-in set, populated only
    # when CFA is on and elevated) beat our defaults; either may be empty.
    $folders = @()
    foreach ($p in @("ControlledFolderAccessProtectedFolders",
                     "ControlledFolderAccessDefaultProtectedFolders")) {
        try { $v = $pref.$p } catch { $v = $null }
        if ($v) { $folders += @($v | ForEach-Object { "$_" }) }
    }
    $folders = @($folders | Where-Object { $_ } | Select-Object -Unique)
    $val = $null
    try { $val = $pref.EnableControlledFolderAccess } catch { }
    if ($null -eq $val) {
        return @{ State = "unknown"; Folders = $folders
                  Why = "this Defender build reports no EnableControlledFolderAccess setting" }
    }
    $s = ("$val").Trim()
    if ($s -eq "0" -or $s -eq "Disabled") {
        return @{ State = "off"; Folders = $folders
                  Why = "EnableControlledFolderAccess = $s" }
    }
    if ($s -eq "1" -or $s -eq "Enabled") {
        return @{ State = "on"; Folders = $folders
                  Why = "EnableControlledFolderAccess = $s" }
    }
    if ($s -eq "2" -or $s -eq "AuditMode") {
        return @{ State = "audit"; Folders = $folders
                  Why = "EnableControlledFolderAccess = $s" }
    }
    if ($s -eq "3" -or $s -eq "BlockDiskModificationOnly" -or
        $s -eq "4" -or $s -eq "AuditDiskModificationOnly") {
        return @{ State = "off"; Folders = $folders
                  Why = "EnableControlledFolderAccess = $s, which guards the boot sectors only and leaves protected folders alone" }
    }
    return @{ State = "unknown"; Folders = $folders
              Why = "EnableControlledFolderAccess = $s, which this script does not recognise" }
}

function Get-RealtimeState {
    <# Defender real-time scanning (slows writes, never blocks them):
       @{ State; Why; Paths; Processes }, State "on"/"off"/"unknown", lists =
       existing exclusions. Guarded like Get-CfaState. Get-MpComputerStatus
       (what RUNS) wins over Get-MpPreference (what is configured, plus the
       exclusion lists). #>
    $paths = @()
    $procs = @()
    $pref = $null
    if (Get-Command Get-MpPreference -ErrorAction SilentlyContinue) {
        try { $pref = Get-MpPreference -ErrorAction Stop } catch { $pref = $null }
    }
    if ($pref) {
        try { $paths = @($pref.ExclusionPath | ForEach-Object { "$_" }) } catch { $paths = @() }
        try { $procs = @($pref.ExclusionProcess | ForEach-Object { "$_" }) } catch { $procs = @() }
    }
    $paths = @($paths | Where-Object { $_ })
    $procs = @($procs | Where-Object { $_ })
    if (Get-Command Get-MpComputerStatus -ErrorAction SilentlyContinue) {
        $st = $null
        try { $st = Get-MpComputerStatus -ErrorAction Stop } catch { $st = $null }
        if ($st) {
            $rt = $null
            try { $rt = $st.RealTimeProtectionEnabled } catch { }
            if ($null -ne $rt) {
                if ($rt) {
                    return @{ State = "on"; Paths = $paths; Processes = $procs
                              Why = "RealTimeProtectionEnabled = True" }
                }
                return @{ State = "off"; Paths = $paths; Processes = $procs
                          Why = "RealTimeProtectionEnabled = False" }
            }
        }
    }
    if ($pref) {
        $dis = $null
        try { $dis = $pref.DisableRealtimeMonitoring } catch { }
        if ($null -ne $dis) {
            $d = ("$dis").Trim()
            if ($d -eq "True") {
                return @{ State = "off"; Paths = $paths; Processes = $procs
                          Why = "DisableRealtimeMonitoring = True" }
            }
            if ($d -eq "False") {
                return @{ State = "on"; Paths = $paths; Processes = $procs
                          Why = "DisableRealtimeMonitoring = False" }
            }
        }
    }
    return @{ State = "unknown"; Paths = $paths; Processes = $procs
              Why = "neither Get-MpComputerStatus nor Get-MpPreference would say" }
}

$Hub = Resolve-Checkout $env:FLUBNF_HUB "FluSight-forecast-hub"
$PyBnf = Resolve-PyBnf
$EngineVenv = if ($env:FLUBNF_ENGINE_VENV) { $env:FLUBNF_ENGINE_VENV.TrimEnd('\', '/') }
              # Resolve-ProfilePath: settings.py uses %USERPROFILE%, and a
              # venv built under the other root is still found.
              else { Resolve-ProfilePath ".venvs\flubnf-engine" }
$PyBnfRemote = if ($env:FLUBNF_PYBNF_REMOTE) { $env:FLUBNF_PYBNF_REMOTE }
               # HTTPS: GitHub Desktop's Git Credential Manager caches it.
               else { "https://github.com/elyfmiller/PyBNF-Private.git" }
$EnginePy = Join-Path $EngineVenv "Scripts\python.exe"
$VenvDir = Join-Path $Here ".venv"
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"

$EnvCmd = Join-Path $Here ".flubnf.env.cmd"
function Get-OemEncoding {
    <# The code page cmd reads and writes batch files in (not Set-Content's
       ANSI; only accented paths differ, untested). No BOM: it breaks
       "@echo off". #>
    $cp = [int](Get-Culture).TextInfo.OEMCodePage
    if ($cp -eq 65001) { return (New-Object System.Text.UTF8Encoding($false)) }
    return [Text.Encoding]::GetEncoding($cp)
}

function Get-EnvCmdValue {
    <# What .flubnf.env.cmd sets $Name to, as cmd would read it: the last
       line that sets it wins, since FluBNF.bat appends what it verifies.
       Every form cmd runs counts, not only the `set "NAME=..."` this script
       and FluBNF.bat write: set NAME=... unquoted, @set or @ set, SET, spaces after
       the value. A hand-written `set FLUBNF_ENGINE=private` was read as no
       record, and the rewrite at the end of the run dropped it, so the copy
       went public with no word. $null when the file or the line is not
       there; "" for a line that sets it to nothing. #>
    param([string]$Name)
    if (-not (Test-Path -LiteralPath $EnvCmd)) { return $null }
    try { $lines = [IO.File]::ReadAllLines($EnvCmd, (Get-OemEncoding)) }
    catch { return $null }
    $val = $null
    $pat = '^\s*@?\s*set\s+"?' + [regex]::Escape($Name) + '=(.*?)"?\s*$'
    foreach ($ln in $lines) {
        if ($ln -match $pat) { $val = $Matches[1] }
    }
    return $val
}

function Set-EnvCmdLines {
    <# Write `set "NAME=value"` into .flubnf.env.cmd now, for each name in
       $Values in turn: every line that sets that name, in any form
       Get-EnvCmdValue reads (the same pattern), goes, and every other line
       stays as it is. With no file yet, one is made, @echo off first. For
       -Engine, before anything is installed; the end of the run rewrites
       the file whole, in the same code page. Throws when it cannot write. #>
    param([System.Collections.IDictionary]$Values)
    $enc = Get-OemEncoding
    $lines = @("@echo off")
    if (Test-Path -LiteralPath $EnvCmd) {
        $lines = @([IO.File]::ReadAllLines($EnvCmd, $enc))
    }
    foreach ($name in @($Values.Keys)) {
        $pat = '^\s*@?\s*set\s+"?' + [regex]::Escape($name) + '=(.*?)"?\s*$'
        $lines = @($lines | Where-Object { $_ -notmatch $pat })
        $lines += "set `"$name=$($Values[$name])`""
    }
    [IO.File]::WriteAllText($EnvCmd, (($lines -join "`r`n") + "`r`n"), $enc)
}

# Which engine (docs\ENGINE.md): -Engine when given; else what
# .flubnf.env.cmd records, which FluBNF.bat reads on every open and so
# outranks the account's variable; else FLUBNF_ENGINE; else public, the
# default. The value is read as FluBNF.bat reads it: quotes dropped, spaces
# trimmed, case ignored. Only private picks the private engine, the
# fallback; empty means public, and any other value is said and runs the
# public engine. The public engine never shares the private engine's venv
# or its checkout, and the private one stays as it is.
# The record is kept as FluBNF.bat reads it (quotes dropped, trimmed; an
# engine's name in lower case), the form the end of this run writes back.
# A record that sets it to nothing counts: FluBNF.bat calls the file, which
# clears an account value, so the public engine runs there.
$EngineRecord = Get-EnvCmdValue "FLUBNF_ENGINE"
if ($null -ne $EngineRecord) {
    $EngineRecord = "$EngineRecord".Replace('"', '').Trim()
    if (@("private", "public") -contains $EngineRecord) {
        $EngineRecord = $EngineRecord.ToLowerInvariant()
    }
}
$EngineRoute = if ($Engine) { $Engine }
               elseif ($EngineRecord) { $EngineRecord }
               elseif ($null -ne $EngineRecord) { "public" }
               elseif ($env:FLUBNF_ENGINE) { $env:FLUBNF_ENGINE }
               else { "public" }
$EngineRoute = "$EngineRoute".Replace('"', '').Trim().ToLowerInvariant()
$EngineRouteBad = $null
if (-not $EngineRoute) {
    $EngineRoute = "public"
} elseif (@("private", "public") -notcontains $EngineRoute) {
    $EngineRouteBad = $EngineRoute
    $EngineRoute = "public"
}

# -Engine is recorded now, before anything is installed or fetched, as
# setup_engine.sh --private records it: a run that stops early (no Python,
# a venv that cannot be made, pip on a network that does not reach PyPI)
# still leaves the choice for FluBNF.bat's next open, so the switch its
# failure lines name always switches. A User FLUBNF_ENGINE that names the
# other engine goes now too. The end of the run rewrites the file whole.
if ($Engine) {
    Say "engine: -Engine $Engine"
    try {
        Set-EnvCmdLines ([ordered]@{ FLUBNF_ENGINE = $Engine })
        Ok "FLUBNF_ENGINE=$Engine recorded in $EnvCmd"
    } catch {
        Warn "could not record FLUBNF_ENGINE=$Engine in $EnvCmd yet:"
        Warn "  $($_.Exception.Message)"
    }
    # FLUBNF_ENGINE is never written for the account: it would switch every
    # copy of FluBNF on it. A value set there by hand that names another
    # engine goes, and is named: flubnf doctor and the CLI in a new window
    # would follow it over the record.
    $acct = [Environment]::GetEnvironmentVariable("FLUBNF_ENGINE", "User")
    if ($acct -and ("$acct".Replace('"', '').Trim().ToLowerInvariant() -ne $Engine)) {
        [Environment]::SetEnvironmentVariable("FLUBNF_ENGINE", $null, "User")
        Ok "cleared FLUBNF_ENGINE=$acct from your account's environment"
    }
}
# The switch to the private engine, when it is installed here and loads,
# is that record and no more, as setup_engine.sh --private does it: no pip
# and no network, seconds. The probe is FluBNF.bat's own, on the venv and
# checkout FluBNF.bat runs. A copy with no console venv gets the whole run.
if ($Engine -eq "private") {
    $Switched = $false
    if ((Test-Path -LiteralPath $VenvPy) -and (Test-Path -LiteralPath $EnginePy)) {
        $switchProbe = "import sys; sys.path.insert(0, sys.argv[1]); import bngsim; " +
                       "from pybnf.pf import ParticleFilter"
        $sw = Invoke-Captured $EnginePy @("-c", $switchProbe, $PyBnf.TrimEnd('\'))
        if ($sw.Code -eq 0) {
            try {
                Set-EnvCmdLines ([ordered]@{ FLUBNF_ENGINE = "private"
                                             FLUBNF_PY_ENGINE = $EnginePy
                                             FLUBNF_PYBNF = $PyBnf })
                $Switched = $true
            } catch {
                Warn "could not write $EnvCmd"
                Warn "  $($_.Exception.Message)"
            }
        }
    }
    if ($Switched) {
        Ok "the private engine is installed and loads: $EnginePy, with $PyBnf"
        Ok "this copy runs the private engine now, the fallback (FLUBNF_ENGINE=private);"
        Ok "setup.ps1 -Engine public goes back to the default"
        Info "Nothing was installed and nothing was fetched. Open FluBNF.bat again."
        exit 0
    }
    if (-not (Test-Path -LiteralPath $VenvPy)) {
        Info "this copy has no console venv (.venv) yet, so the whole setup follows."
    } else {
        Info "the private engine is not installed here yet, or does not load, so the"
        Info "whole setup follows (its section below says what installing it needs)."
    }
}

$PublicVenv = if ($env:FLUBNF_PUBLIC_VENV) {
                  $env:FLUBNF_PUBLIC_VENV.Trim().Trim('"').TrimEnd('\', '/') }
              else { Join-Path $FluBnfRoot "venv-public" }
$PublicPy = Join-Path $PublicVenv "Scripts\python.exe"
$EngineLock = if ($env:FLUBNF_ENGINE_LOCK) { $env:FLUBNF_ENGINE_LOCK.Trim().Trim('"') }
              else { Join-Path $Here "engine-requirements.txt" }
$LockTool = Join-Path $Here "scripts\engine_lock.py"
# Inside or equal to a private engine venv, the two defaults or this PC's:
# FluBNF.bat refuses the same, and installs nothing there.
$PublicVenvTaken = $null
foreach ($v in @((Resolve-ProfilePath ".venvs\flubnf"),
                 (Resolve-ProfilePath ".venvs\flubnf-engine"), $EngineVenv)) {
    if (Test-PathInside $PublicVenv $v) { $PublicVenvTaken = $v; break }
}

Say "plan (nothing has been installed yet)"
function Plan($label, $path) {
    $mark = if (Test-Path -LiteralPath $path) { "present" }
            else { "will be created" }
    Write-Host ("  {0,-18} {1}   [{2}]" -f ($label + ":"), $path, $mark)
}
function Plan-Fallback($label, $path) {
    # The private engine's rows on the public route: nothing is made there.
    $mark = if (Test-Path -LiteralPath $path) { "present" }
            else { "not installed; not needed" }
    Write-Host ("  {0,-18} {1}   (private, the fallback) [{2}]" -f ($label + ":"), $path, $mark)
}
Plan "repository"      $Here
Plan "console venv"    $VenvDir
Plan "FluSight data"   $Hub
if ($EngineRoute -eq "public") {
    Plan "public venv"     $PublicVenv
    Plan "engine lock"     $EngineLock
    Plan-Fallback "engine venv"     $EngineVenv
    Plan-Fallback "PyBNF checkout"  $PyBnf
} else {
    Plan "engine venv"     $EngineVenv
    Plan "PyBNF checkout"  $PyBnf
}
Info ""
if ($EngineRouteBad) {
    Warn "FLUBNF_ENGINE is `"$EngineRouteBad`", which is neither private nor public:"
    Warn "the public engine, the default, it is, as FluBNF.bat does."
}
if ($EngineRoute -eq "public") {
    Info "Engine: public PyBNF, the default."
} else {
    Info "Engine: the private PyBNF fork, the fallback (FLUBNF_ENGINE=private);"
    Info "setup.ps1 -Engine public goes back to the default."
}
if ($script:ReusedLegacy.Count -gt 0) {
    Info ""
    Info "Reusing folders that are already on this machine, rather than the"
    Info "current default under $FluBnfRoot"
    foreach ($p in $script:ReusedLegacy) { Info "  $p" }
    Info "Nothing has been moved or copied, and nothing needs to be: a machine"
    Info "set up before the default changed keeps working exactly as it is."
    Info "Do note that these sit under Documents, which Controlled Folder"
    Info "Access protects by default; the next section says what that means."
}
if ($script:IgnoredPyBnfPin -and ($script:IgnoredPyBnfPin -ne $PyBnf)) {
    Info ""
    Info "FLUBNF_PYBNF names $($script:IgnoredPyBnfPin),"
    Info "which holds no engine (no .git, no pybnf\pf.py), so this run looks past"
    Info "it, as FluBNF.bat does. An engine found elsewhere replaces it at the"
    Info "end of this run; to keep that folder, move or clone the engine into it."
}
Info ""
Info "To put any of these somewhere else, set the variable first, open a NEW"
Info "window so the setting is visible, then re-run this script:"
Info "  setx FLUBNF_HUB `"D:\FluSight-forecast-hub`""
Info "  setx FLUBNF_ENGINE_VENV `"D:\venvs\flubnf-engine`""
if ($EngineRoute -eq "public") {
    Info "  setx FLUBNF_PUBLIC_VENV `"D:\venvs\flubnf-public`""
} else {
    Info "The engine folder counts only once it holds the engine, so clone or move"
    Info "the engine there first, then point FLUBNF_PYBNF at it:"
    Info "  git clone -b feature/particle-filter $PyBnfRemote `"D:\Projects\PyBNF-pf`""
    Info "  setx FLUBNF_PYBNF `"D:\Projects\PyBNF-pf`""
}
if ($Hub -like "*OneDrive*") {
    Warn "the data path is inside OneDrive. A git clone of this size in a"
    Warn "synced folder syncs tens of thousands of small files; putting it"
    Warn "outside OneDrive with setx FLUBNF_HUB is strongly preferable."
}

Say "controlled folder access (Defender ransomware protection)"
# Read-only: never changes Defender, never elevates, never suggests turning
# CFA off. Runs before any install: these failures cannot be read off their errors.
$Cfa = Get-CfaState
$GitCmd = Get-Command git -ErrorAction SilentlyContinue
$GitExe = if ($GitCmd) { $GitCmd.Source }
          else { "C:\Program Files\Git\cmd\git.exe   (usual location; git is not on PATH here)" }
# perl.exe and run_network.exe are resolved here so remedy 2 can name them:
# a fit writes inside the repo (BNG2.pl in app\state\workroots), so a repo in
# Documents breaks mid-fit even with the hub and checkout elsewhere.
# FluBNF's own Perl first, as the console looks for it (flubnf/settings.py):
# FluBNF.bat installs it there when the PC has no Windows Perl, and the
# Perl a fit runs is that one, not whatever is on this window's PATH.
$OwnPerlExe = Join-Path $FluBnfRoot "perl\Library\bin\perl.exe"
$PerlCmd = Get-Command perl -ErrorAction SilentlyContinue
$PerlExe = if (Test-Path -LiteralPath $OwnPerlExe) { $OwnPerlExe }
           elseif ($PerlCmd) { $PerlCmd.Source }
           else { "$OwnPerlExe   (where FluBNF.bat installs Perl; C:\Strawberry\perl\bin\perl.exe for a Strawberry Perl)" }
# bionetgen lives in the CONSOLE venv (settings.py::_bng_candidates). Newer
# wheels moved run_network.exe from bng-win\ to bng-win\bin\: probe both so
# the allow-list names the real binary.
$RunNetCandidates = @(
    (Join-Path $VenvDir "Lib\site-packages\bionetgen\bng-win\bin\run_network.exe"),
    (Join-Path $VenvDir "Lib\site-packages\bionetgen\bng-win\run_network.exe"))
$RunNetExe = $RunNetCandidates | Where-Object { Test-Path -LiteralPath $_ } |
             Select-Object -First 1
if (-not $RunNetExe) { $RunNetExe = $RunNetCandidates[0] }
# FromEnv: a recorded variable naming a missing protected path is a leftover
# from an earlier release, not a choice; it gets its own remedy below.
$Resolved = @(
    @{ Label = "repository";     Path = $Here;       Var = $null; FromEnv = $false },
    @{ Label = "console venv";   Path = $VenvDir;    Var = $null; FromEnv = $false },
    @{ Label = "FluSight data";  Path = $Hub;        Var = "FLUBNF_HUB"
       FromEnv = [bool]$env:FLUBNF_HUB },
    @{ Label = "engine venv";    Path = $EngineVenv; Var = "FLUBNF_ENGINE_VENV"
       FromEnv = [bool]$env:FLUBNF_ENGINE_VENV },
    @{ Label = "PyBNF checkout"; Path = $PyBnf;      Var = "FLUBNF_PYBNF"
       FromEnv = ([bool]$env:FLUBNF_PYBNF -and -not $script:IgnoredPyBnfPin) }
)
if ($EngineRoute -eq "public") {
    $Resolved += @{ Label = "public venv"; Path = $PublicVenv; Var = "FLUBNF_PUBLIC_VENV"
                    FromEnv = [bool]$env:FLUBNF_PUBLIC_VENV }
}
# Defaults UNION the machine's list: a false warning costs a paragraph, a
# missed one a day. The inner parentheses bound what the pipeline claims.
$Protected = @((@(Get-ProtectedFolders) + @($Cfa.Folders)) |
               Where-Object { $_ } | Select-Object -Unique)
$AtRisk = @()
foreach ($e in $Resolved) {
    $hit = $null
    foreach ($pf in $Protected) {
        if (Test-PathInside $e.Path $pf) { $hit = $pf; break }
    }
    if ($hit) {
        $AtRisk += @{ Label = $e.Label; Path = $e.Path; Var = $e.Var
                      FromEnv = $e.FromEnv; Folder = $hit }
    }
}
# The console venv is inside the repository: keep only the repository line.
# @(): PowerShell unrolls a one-element result, so .Count needs the wrapper.
if ((@($AtRisk | Where-Object { $_.Label -eq "repository" })).Count -gt 0) {
    $AtRisk = @($AtRisk | Where-Object { $_.Label -ne "console venv" })
}

if ($Cfa.State -eq "off") {
    # "will not block", not "is off": modes 3/4 land here too.
    Ok "Controlled Folder Access will not block anything here"
    Ok "  ($($Cfa.Why))"
} elseif ($AtRisk.Count -eq 0) {
    if ($Cfa.State -eq "unknown") {
        Info "the Controlled Folder Access setting could not be read:"
        Info "  $($Cfa.Why)"
        Ok "It does not matter here: none of the paths above is inside a folder"
        Ok "it protects, whatever it is set to."
    } else {
        Ok "Controlled Folder Access is on ($($Cfa.Why)), and none of the paths"
        Ok "above is inside a folder it protects"
    }
} else {
    if ($Cfa.State -eq "on") {
        Warn "Controlled Folder Access is ON ($($Cfa.Why)) and these paths are"
        Warn "inside folders it protects:"
    } elseif ($Cfa.State -eq "audit") {
        Warn "Controlled Folder Access is in AUDIT mode ($($Cfa.Why)): it logs"
        Warn "what it would block instead of blocking it. Nothing below is"
        Warn "failing yet, and all of it starts failing the day it is enabled."
        Warn "These paths are inside folders it protects:"
    } else {
        Warn "the Controlled Folder Access setting could not be read:"
        Warn "  $($Cfa.Why)"
        Warn "Microsoft ships it OFF, so it is probably off here. It is on for"
        Warn "at least one machine this project runs on, though, and if it is on"
        Warn "here then these paths are inside folders it protects:"
    }
    foreach ($e in $AtRisk) {
        Warn ("  {0,-16} {1}" -f ($e.Label + ":"), $e.Path)
    }
    Warn ""
    Warn "WHAT THAT DOES. A protected folder can be read by anything and"
    Warn "written only by programs Defender trusts. git.exe and python.exe are"
    Warn "not trusted by default, and neither is perl.exe, so:"
    Warn "  * git may fail to clone or to pull the FluSight hub,"
    Warn "  * python may fail to write __pycache__ inside a checkout, and"
    Warn "  * a fit may fail partway through, because it writes its model and"
    Warn "    the generated network into app\state\workroots INSIDE this"
    Warn "    repository, through perl.exe and BioNetGen's run_network.exe."
    Warn "ALL of those arrive as ordinary permission errors that never mention"
    Warn "Defender. That is what makes this worth a warning: the failure"
    Warn "cannot be diagnosed from the failure. The block is recorded only in"
    Warn "the Defender log, as event 1123."
    Info ""
    Info "Remedies, best first."
    Info ""
    Info "  1. PREFERRED: put the folder where Controlled Folder Access does"
    Info "     not reach. No administrator, and Defender is not touched."
    $hasVar = $false
    foreach ($e in $AtRisk) {
        if ($e.Var) {
            $hasVar = $true
            $leaf = Split-Path -Leaf $e.Path
            # quoted: the profile path may contain spaces
            Info "       setx $($e.Var) `"$(Join-Path $FluBnfRoot $leaf)`""
        }
    }
    if ($hasVar) {
        Info "     Then close this window, open a NEW one, and re-run this"
        Info "     script. Nothing is moved for you: the old folder is left"
        Info "     exactly where it is and the new location is fetched from"
        Info "     scratch, so if you would rather not download it again, move"
        Info "     the folder there yourself first and then run the setx line."
        if (@($AtRisk | Where-Object { $_.Var -eq "FLUBNF_PYBNF" }).Count -gt 0) {
            Info "     The engine checkout is the exception: this script never"
            Info "     fetches it, and a FLUBNF_PYBNF folder with no engine in it"
            Info "     is looked past, so move that one there before the setx."
        }
    }
    foreach ($e in $AtRisk) {
        if (-not $e.Var) {
            Info "     The repository itself has no variable: move this whole"
            Info "     folder to $FluBnfRoot\flubnf (or anywhere outside the"
            Info "     folders listed above) and run FluBNF.bat from its new"
            Info "     home. This one matters even if setup succeeds, because"
            Info "     a fit writes into app\state\workroots inside it."
            Info "     After the move, delete the .venv folder inside it: the"
            Info "     programs in it still name the old location. FluBNF.bat"
            Info "     builds a fresh one on its next open."
        }
    }
    Info ""
    Info "  2. Allow the specific programs through Controlled Folder Access."
    Info "     This needs an ADMINISTRATOR. This script will not do it: it"
    Info "     never elevates and never changes a Defender setting. Windows"
    Info "     Security > Virus & threat protection > Ransomware protection >"
    Info "     Manage ransomware protection > Allow an app through Controlled"
    Info "     folder access > Add an allowed app, and add:"
    Info "       $GitExe"
    Info "       $EnginePy"
    # The public engine's Python writes lwf\out under app\state\workroots.
    if (($EngineRoute -eq "public") -or (Test-Path -LiteralPath $PublicPy)) {
        Info "       $PublicPy"
    }
    Info "       $VenvPy"
    Info "       $PerlExe"
    Info "       $RunNetExe"
    Info "     git.exe and python.exe are the two Defender actually logged as"
    Info "     blocked on the machine this was diagnosed on. perl.exe and"
    Info "     run_network.exe are on the list because they write inside this"
    Info "     repository during a fit; leave them out and setup will look"
    Info "     fine and the first fit will not."
    Info "     If those Windows Security controls are greyed out, or the page"
    Info "     says the setting is managed by your organisation, then IT set"
    Info "     it by policy and remedy 2 is not available to you even as an"
    Info "     administrator. Use remedy 1."
    Info ""
    Info "  3. LAST RESORT, and it REDUCES PROTECTION: a folder exclusion."
    Info "     Microsoft documents the default protected folders as ones you"
    Info "     cannot modify or remove -- 'You can't modify the list of"
    Info "     default protected folders' -- so the only folder-level lever is"
    Info "     a Defender exclusion path, which weakens antivirus coverage of"
    Info "     that folder for everything, not just for FluBNF -- and we have"
    Info "     not been able to confirm that it exempts Controlled Folder"
    Info "     Access at all."
    Info "     Prefer 1 or 2. Do not switch Controlled Folder Access off."
    # An earlier release recorded the Documents location even after a blocked
    # clone, and a recorded value wins in Resolve-Checkout. Name it and give
    # the one-line fix; do not silently overrule it.
    $Stale = @($AtRisk | Where-Object {
        $_.FromEnv -and $_.Var -and -not (Test-Path -LiteralPath $_.Path) })
    if ($Stale.Count -gt 0) {
        Info ""
        Info "  A NOTE ON WHAT IS ALREADY RECORDED ON THIS MACHINE."
        foreach ($e in $Stale) {
            Info "     $($e.Var) is recorded in your environment as"
            Info "       $($e.Path)"
            Info "     which is inside a protected folder AND is not there at"
            Info "     all. An earlier version of this setup recorded that"
            Info "     location by default, even on a run whose clone had just"
            Info "     been blocked, so a blocked machine keeps aiming at the"
            Info "     folder it cannot write to. Nothing is lost by moving it:"
            $leaf = Split-Path -Leaf $e.Path
            Info "       setx $($e.Var) `"$(Join-Path $FluBnfRoot $leaf)`""
            Info "     then close this window, open a NEW one, and re-run this"
            Info "     script."
        }
    }
    Info ""
    Info "To read the evidence yourself, in an ordinary PowerShell window:"
    Info "  Get-MpPreference | Select-Object EnableControlledFolderAccess"
    Info '  Get-WinEvent -LogName "Microsoft-Windows-Windows Defender/Operational" |'
    Info '    Where-Object { $_.Id -eq 1123 } | Select-Object -First 20 TimeCreated, Message'
    Info ""
    Info "docs\WINDOWS.md has the whole story, with the log lines this came"
    Info "from. Setup continues; nothing above has been changed."
}

Say "defender real-time scanning (speed, not failure)"
# Read-only like the section above: never adds an exclusion (it reduces
# protection, needs an admin, is often forbidden on managed laptops); the
# detail prints only with -ShowDefenderExclusion. Scanning slows writes
# without failing them, so nothing points at it. That it explains the slow
# Windows CI is a hypothesis, not a measurement (docs\WINDOWS.md).
$Rt = Get-RealtimeState
# Paths this project writes constantly (the repo: venv, __pycache__, workroots).
$ScanList = @($Here, $Hub, $PyBnf, $EngineVenv)
if ($EngineRoute -eq "public") { $ScanList += $PublicVenv }
$ScanPaths = $ScanList | Where-Object { $_ } | Select-Object -Unique
$AlreadyExcluded = @()
$NotExcluded = @()
foreach ($p in $ScanPaths) {
    $covered = $false
    foreach ($x in $Rt.Paths) {
        if (Test-PathInside $p $x) { $covered = $true; break }
    }
    if ($covered) { $AlreadyExcluded += $p } else { $NotExcluded += $p }
}

if ($Rt.State -eq "off") {
    Ok "Defender real-time scanning is off here ($($Rt.Why)), so it is not"
    Ok "  what is slowing anything down. Nothing to consider."
    # The switch must answer even here, or it reads as broken.
    if ($ShowDefenderExclusion) {
        Info "  You asked for the exclusion detail: there is nothing to"
        Info "  exclude from, so an exclusion would buy you nothing here."
    }
# "on", not "not off": "unknown" (exclusions readable, state not) falls
# through to the generic branch below.
} elseif ($Rt.State -eq "on" -and $AlreadyExcluded.Count -gt 0 -and $NotExcluded.Count -eq 0) {
    Ok "Defender real-time scanning is on ($($Rt.Why)), and every path this"
    Ok "  project works in is already covered by an exclusion on this machine."
    foreach ($p in $AlreadyExcluded) { Info "    $p" }
    if ($ShowDefenderExclusion) {
        Info "  You asked for the exclusion detail: it is already in place."
        Info "  docs\WINDOWS.md, section 'Defender real-time scanning', has"
        Info "  the line that lists these and the line that removes one."
    }
} else {
    if ($Rt.State -eq "on") {
        Info "Defender real-time scanning is on ($($Rt.Why))."
    } else {
        Info "Defender real-time scanning could not be read: $($Rt.Why)"
        Info "Microsoft ships it switched on, so assume it is on here."
    }
    # Four lines by default; a wall of antivirus text reads as an instruction.
    Info "Nothing is wrong and nothing needs doing: every part of FluBNF works"
    Info "with scanning on. It can just be slower, and a long fit is where you"
    Info "would notice, because this project writes constantly into folders"
    Info "Defender is inspecting."
    if (-not $ShowDefenderExclusion) {
        Info ""
        Info "Excluding those folders from scanning is the ordinary developer"
        Info "remedy. It needs an administrator, it reduces protection for"
        Info "those folders, and it is often blocked on a managed laptop. This"
        Info "script will not do it. To see what it would involve, with the"
        Info "folders that resolved on THIS machine, and change nothing:"
        Info "  powershell -NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $Here 'setup.ps1')`" -ShowDefenderExclusion"
    } else {
        # Opt-in only (the switch): prints the trade and the route, changes nothing.
        Info ""
        Info "You asked for the detail. This script is still not going to do"
        Info "any of it; what follows is for you or your IT department."
        Info ""
        if ($AlreadyExcluded.Count -gt 0) {
            Info "  Already excluded on this machine:"
            foreach ($p in $AlreadyExcluded) { Info "      $p" }
            Info ""
        }
        Info "  Scanned, and written into constantly by this project:"
        foreach ($p in $NotExcluded) { Info "      $p" }
        Info ""
        # Existing process exclusions (docs\WINDOWS.md suggests one) may
        # already cover the folders above.
        if (@($Rt.Processes).Count -gt 0) {
            Info "  Process exclusions this machine already has. These cover"
            Info "  what the named program reads and writes ANYWHERE, so one"
            Info "  of them may already cover the folders listed above:"
            foreach ($x in $Rt.Processes) { Info "      $x" }
            Info ""
        }
        Info "  THE TRADE, both halves."
        Info "  It WOULD stop Defender inspecting every file this project"
        Info "  writes, which is the thing that would make runs faster."
        Info "  It WOULD NOT make FluBNF safer, easier to install, or better"
        Info "  in any other way, and it does NOT reliably affect Controlled"
        Info "  Folder Access, the separate setting reported above. If your"
        Info "  problem is a write that FAILS, this is the wrong remedy."
        Info "  It WOULD leave those folders unscanned for EVERYTHING on this"
        Info "  machine, not just for FluBNF, until it is removed."
        Info "  It NEEDS AN ADMINISTRATOR, and on a university-managed laptop"
        Info "  it is often blocked by policy. That answer is fine. Nothing"
        Info "  here depends on it and the only difference is speed."
        Info ""
        Info "  THE ROUTE THAT NEEDS NO COMMAND LINE. Windows Security >"
        Info "  Virus & threat protection > Virus & threat protection"
        Info "  settings > Manage settings > Exclusions > Add or remove"
        Info "  exclusions > Add an exclusion > Folder, and add each of the"
        Info "  folders listed above. The same page removes one again."
        Info ""
        Info "  THE COMMAND FORM, for an administrator window or for IT, is"
        Info "  in docs\WINDOWS.md under 'Defender real-time scanning',"
        Info "  together with the line that undoes it. It is quoted there"
        Info "  rather than printed here so that the command a person runs"
        Info "  arrives with the paragraph about what it costs attached to"
        Info "  it, instead of on its own in a setup transcript."
    }
    Info ""
    Info "docs\WINDOWS.md, section 'Defender real-time scanning', has the"
    Info "measurements this note rests on and what is still unmeasured."
}

function Show-CfaHint {
    <# At a failed write, name CFA next to the error (the early warning is easy
       to scroll past). Silent when CFA is off or the path is unprotected. #>
    param([string]$Path)
    if ($Cfa.State -eq "off") { return }
    foreach ($pf in $Protected) {
        if (Test-PathInside $Path $pf) {
            Warn "  Note: $Path is inside"
            Warn "  $pf, which Controlled Folder Access protects. If the words"
            Warn "  above read as a permission problem, that is the first thing"
            Warn "  to rule out; see the section near the top of this run."
            return
        }
    }
}

function Find-CondaRoot {
    <# The Anaconda (or Miniconda, Miniforge) FluBNF.bat uses, found the way
       it finds it. A folder counts only with both python.exe and
       condabin\conda.bat in it: an environment made by conda create has the
       first and never the second. CONDA_EXE first (Anaconda Prompt sets
       it), then the first such folder in %USERPROFILE%\.conda\environments.txt
       (conda's installer records its folder there), then the installers'
       usual folders, %SystemDrive%\anaconda3 and \anaconda among them: with
       a space in the profile folder's name the installer refuses its
       default, and Anaconda's FAQ suggests those two. #>
    $roots = @()
    if ($env:CONDA_EXE) {
        try { $roots += [IO.Path]::GetFullPath((Join-Path $env:CONDA_EXE "..\..")) }
        catch { }
    }
    $listed = Join-Path $env:USERPROFILE ".conda\environments.txt"
    if (Test-Path -LiteralPath $listed) {
        $roots += @(Get-Content -LiteralPath $listed -ErrorAction SilentlyContinue |
                    ForEach-Object { "$_".Trim() } | Where-Object { $_ })
    }
    $roots += @("$env:USERPROFILE\anaconda3", "$env:USERPROFILE\miniconda3",
                "$env:LOCALAPPDATA\anaconda3", "$env:ProgramData\anaconda3",
                "$env:LOCALAPPDATA\miniconda3", "$env:ProgramData\miniconda3",
                "$env:USERPROFILE\miniforge3", "$env:SystemDrive\anaconda3",
                "$env:SystemDrive\anaconda")
    foreach ($root in $roots) {
        try {
            # strings, not Join-Path: a listed folder on a drive that is not
            # there is an error to Join-Path, and only $false to Test-Path
            if ((Test-Path -LiteralPath "$root\python.exe") -and
                (Test-Path -LiteralPath "$root\condabin\conda.bat")) {
                return $root
            }
        } catch { }
    }
    return $null
}

Say "python"
$PyExe = $null
$PyArgs = @()
# PATH launchers first, then conda's base (its installer leaves PATH alone),
# found as FluBNF.bat finds it.
$Cands = @(
    @{ exe = "py"; args = @("-3.12") },
    @{ exe = "py"; args = @("-3.11") },
    @{ exe = "py"; args = @("-3") },
    @{ exe = "python"; args = @() }
)
$CondaRoot = Find-CondaRoot
if ($CondaRoot) { $Cands += @{ exe = (Join-Path $CondaRoot "python.exe"); args = @() } }
foreach ($c in $Cands) {
    # 2>$null is fine: absence is what is tested. Splat through a variable
    # (@probe): an inline empty array reaches a native command as a stray "".
    $probe = @($c.args) + @("-c", "import sys; print('%d.%d' % sys.version_info[:2])")
    try { $v = & $c.exe @probe 2>$null }
    catch { $v = $null }
    if ($v) {
        try {
            if ([version]"$v" -ge [version]"3.11") { $PyExe = $c.exe; $PyArgs = $c.args; break }
        } catch { }
    }
}
if (-not $PyExe) {
    Warn "python >= 3.11 required: the console accepts 3.11 or newer, and the"
    Warn "engine needs 64-bit (x64) Python 3.12. The easy route is Anaconda"
    Warn "(anaconda.com/download, defaults are fine: this script finds it with"
    Warn "nothing added to PATH, and FluBNF.bat asks it for the engine's 3.12)."
    Warn "Or 64-bit (x64) Python 3.12 from python.org, then re-run this script."
    Warn "If 'python' opens the Microsoft Store instead of running, that is the"
    Warn "App Installer stub: install real Python from the link above."
    exit 1
}
Ok "Python $v via $(@($PyExe) + $PyArgs -join ' ')"

Say "analysis venv (.venv) + package"
# $VenvPy was resolved at the top so the CFA section could name it.
if (-not (Test-Path $VenvPy)) {
    Info "creating $VenvDir"
    $mk = Invoke-Captured $PyExe (@($PyArgs) + @("-m", "venv", $VenvDir))
    if (-not (Test-Path $VenvPy)) {
        Warn "venv creation failed ($(CodeStr $mk)). The command said:"
        Show-Output $mk
        Warn "Usual causes: a policy on this machine blocks writing here, or the"
        Warn "Python install is missing 'ensurepip'."
        Show-CfaHint $VenvDir
        exit 1
    }
}
Ok "venv: $VenvDir"
$pipUp = Invoke-Captured $VenvPy @("-m", "pip", "install", "-q", "--upgrade", "pip")
if ($pipUp.Code -ne 0) {
    Warn "pip self-upgrade failed ($(CodeStr $pipUp)); continuing, it is not fatal. pip said:"
    Show-Output $pipUp 10
}
$inst = Invoke-Captured $VenvPy @("-m", "pip", "install", "-q", "-e", "$Here[app,dev]")
if ($inst.Code -eq 0) {
    Ok "flubnf installed editable"
} else {
    Warn "pip install failed ($(CodeStr $inst)). pip said:"
    Show-Output $inst 40
    exit 1
}
$bng = Invoke-Captured $VenvPy @("-m", "pip", "install", "-q", "bionetgen")
if ($bng.Code -eq 0) {
    Ok "bionetgen (BNG2.pl + Windows binaries) installed"
} else {
    Warn "bionetgen install failed ($(CodeStr $bng)). The PF engine needs it; the"
    Warn "console, the analogue engine and the reports do not. pip said:"
    Show-Output $bng 10
}

# The directories the app reads, for both the fresh clone and the repair.
# Forward slashes for git; Test-Path gets the native form.
$HubDirs = @("auxiliary-data", "target-data",
             "model-output/FluSight-baseline",
             "model-output/FluSight-ensemble")
# What must be there after it, inside them too: doctor fails a clone without
# the vintages' archive (flubnf/doctor.py HUB_DATA_DIRS), so a cone that holds
# auxiliary-data but not its archive is widened as well. The check only: git
# is given $HubDirs, and `add auxiliary-data` brings in the whole folder.
$HubNeeds = @($HubDirs) + @("auxiliary-data/target-data-archive")

function Get-MissingHubDirs {
    param([string]$Hub, [string[]]$Dirs)
    @($Dirs | Where-Object {
        # native separator, so printed paths do not mix them
        $native = $_.Replace('/', '\')
        -not (Test-Path -LiteralPath (Join-Path $Hub $native))
    })
}

function Get-HubGitState {
    <# What git makes of the hub folder, by doctor's rule (flubnf/doctor.py
       _is_clone; setup.sh hub_is_clone). "clone": git takes the folder for
       its own top level, its .git a folder or a file (a worktree or a
       submodule). "refused": git will not read the clone there because
       another account owns it (git's "dubious ownership": a folder another
       account or an administrator made, or one on some external drives);
       $script:HubSafeDir is then the folder git asks to mark safe, and
       $script:HubGitSaid git's first line. "none": no .git, or an empty or
       broken .git folder, where git answers for any repository around the
       folder; the old Test-Path of .git took that for a clone. Without git
       to ask, a .git there counts, as before. #>
    param([string]$Hub)
    $script:HubSafeDir = ""
    $script:HubGitSaid = ""
    if (-not (Test-Path -LiteralPath (Join-Path $Hub ".git"))) { return "none" }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return "clone" }
    # --show-cdup is blank exactly where the folder is git's top level, so
    # no two spellings of one path (a junction, a mapped drive) are compared
    $cdup = Invoke-Captured "git" @("-C", $Hub, "rev-parse", "--show-cdup")
    if ($cdup.Code -eq 0) {
        if ((@($cdup.Output) -join "").Trim() -eq "") { return "clone" }
        return "none"
    }
    # git's refusal ends with its own fix, in every language it speaks:
    #     git config --global --add safe.directory <folder>
    $lines = @(@($cdup.Output) | ForEach-Object { "$_".Trim() } |
               Where-Object { $_ })
    $safe = ""
    foreach ($l in $lines) {
        if ($l -like "git config*safe.directory*") {
            $safe = ($l -split "safe\.directory", 2)[1].Trim()
            break
        }
    }
    if ($safe.Length -gt 1 -and $safe.StartsWith("'") -and $safe.EndsWith("'")) {
        $safe = $safe.Substring(1, $safe.Length - 2).Replace("'\''", "'")
    }
    if (-not $safe) { return "none" }
    # only the hub itself: a folder inside another account's clone is no
    # clone of its own
    $named = $safe
    if ($named.StartsWith("%(prefix)/")) { $named = $named.Substring(10) }
    try {
        $a = [System.IO.Path]::GetFullPath($named.Replace('/', '\')).TrimEnd('\')
        $b = [System.IO.Path]::GetFullPath($Hub.Replace('/', '\')).TrimEnd('\')
    } catch {
        return "none"
    }
    if ($a -ne $b) { return "none" }        # -ne: case-insensitive, as Windows
    $script:HubSafeDir = $safe
    $said = $lines[0]
    if ($said.StartsWith("fatal: ")) { $said = $said.Substring(7) }
    $script:HubGitSaid = $said
    return "refused"
}

function Repair-HubCone {
    <# Widen an existing sparse clone's cone to $Dirs when any of $Needs is
       absent. A by-hand `clone --sparse` holds only the root, and reapply
       cannot add what the cone never held; `add` does, idempotently.
       ADD, NEVER SET: on a full clone `set` deletes every unnamed dir,
       while `add` fails harmlessly (exit 128). Measured on git 2.39.5. #>
    param([string]$Hub, [string[]]$Dirs, [string[]]$Needs)
    $absent = @(Get-MissingHubDirs $Hub $Needs)
    if ($absent.Count -eq 0) { return }
    Warn "this clone does not contain $($absent -join ', ')."
    Info "A clone made with --sparse checks out the top level and nothing"
    Info "else, so the data directories have to be asked for. Widening the"
    Info "sparse checkout now; this is where the download happens..."
    $add = Invoke-Captured "git" (@("-C", $Hub, "sparse-checkout", "add") + $Dirs)
    $still = @(Get-MissingHubDirs $Hub $Needs)
    if ($add.Code -eq 0 -and $still.Count -eq 0) {
        Ok "sparse checkout widened: the data directories are present now"
    } else {
        Warn "could not widen the sparse checkout ($(CodeStr $add)). git said:"
        Show-Output $add 20
        if ($still.Count -gt 0) {
            Warn "still absent: $($still -join ', ')"
            Warn "The console will still open on 'Latest vintage: none'. Usual"
            Warn "causes: no network, or the hub no longer has that directory."
        }
    }
}

Say "FluSight hub data"
Info "target: $Hub"
# Set only when a clone was ATTEMPTED and failed (not for FLUBNF_NO_DATA=1):
# it withholds the persistent FLUBNF_HUB record at the end.
$HubCloneFailed = $false
$HubGit = Join-Path $Hub ".git"
$GitPresent = [bool](Get-Command git -ErrorAction SilentlyContinue)
# a clone by doctor's rule, not by a .git being there (Get-HubGitState)
$HubState = Get-HubGitState $Hub
if ($env:FLUBNF_NO_DATA -eq "1") {
    Warn "data skipped (FLUBNF_NO_DATA=1) -- set FLUBNF_HUB later"
} elseif ($HubState -eq "clone") {
    Ok "hub present: $Hub"
    if (-not $GitPresent) {
        Warn "git is not on PATH, so the hub was left exactly as it is on disk"
        # @(): PowerShell unrolls 0/1-element results; .Count needs the wrapper.
        $absent = @(Get-MissingHubDirs $Hub $HubNeeds)
        if ($absent.Count -gt 0) {
            Warn "and it does not contain $($absent -join ', '),"
            Warn "which the app reads, so the console can open on 'Latest"
            Warn "vintage: none'. Install Git from"
            Warn "https://git-scm.com/download/win, open a NEW window, and"
            Warn "re-run this script; it will widen the checkout for you."
        }
    } else {
        # Small (shallow stays shallow); --ff-only refuses over local edits.
        # Verified on a shallow blobless sparse clone, git 2.39.5.
        $pull = Invoke-Captured "git" @("-C", $Hub, "pull", "--ff-only", "--quiet")
        if ($pull.Code -eq 0) {
            Ok "hub updated (git pull --ff-only)"
        } else {
            Warn "hub update skipped ($(CodeStr $pull)); the data already on disk is"
            Warn "still used. git said:"
            Show-Output $pull 10
            Show-CfaHint $Hub
        }
        # Repair runs even if the pull failed, and BEFORE reapply (which cannot
        # add). A full clone leaves core.sparseCheckout unset (exit 1).
        $cfg = Invoke-Captured "git" @("-C", $Hub, "config", "--get",
                                       "core.sparseCheckout")
        $IsSparse = ($cfg.Code -eq 0 -and
                     ((@($cfg.Output) -join "").Trim() -eq "true"))
        if ($IsSparse) {
            Repair-HubCone $Hub $HubDirs $HubNeeds
            # A sparse cone changed by a newer release only takes effect on
            # reapply; a no-op when nothing changed.
            $re = Invoke-Captured "git" @("-C", $Hub, "sparse-checkout", "reapply")
            if ($re.Code -ne 0) {
                Warn "sparse-checkout reapply failed ($(CodeStr $re)); not fatal. git said:"
                Show-Output $re 10
            }
        } else {
            # Full clone: reapply would fail (exit 128), so skip it.
            Info "full (non-sparse) clone: nothing to widen"
            $absent = @(Get-MissingHubDirs $Hub $HubNeeds)
            if ($absent.Count -gt 0) {
                Warn "but it does not contain $($absent -join ', '), which the app reads"
            }
        }
    }
} elseif ($HubState -eq "refused") {
    # A clone git will not read: moving it aside is no fix, and nothing is
    # changed here. git's own step, alone on its line.
    Warn "git will not read the clone at $($Hub): the folder is not owned by"
    Warn "your account (as with a folder another account or an administrator"
    Warn "made, or one on some external drives), so it was left as it is."
    Warn "git said:"
    Write-Host "      $HubGitSaid"
    Warn "If you trust it, let git read it with this line, then re-run this script:"
    Write-Host "    git config --global --add safe.directory `"$HubSafeDir`""
} elseif (Test-Path $Hub) {
    Warn "$Hub exists but is not a git clone, so it cannot be updated and a"
    Warn "clone into it would fail. Move or delete it, or point FLUBNF_HUB at"
    Warn "another path, then re-run this script."
} elseif (-not $GitPresent) {
    Warn "git is not on PATH, so the FluSight data cannot be fetched."
    Warn "Install Git from https://git-scm.com/download/win, open a NEW window"
    Warn "so PATH is picked up, and re-run this script."
} else {
    # Sparse: only the directories the app reads (~10x smaller than the hub).
    $ParentOk = $true
    $HubParent = Split-Path -Parent $Hub
    if ($HubParent -and -not (Test-Path $HubParent)) {
        # Create the parent first: an unwritable or missing one fails early, by name.
        try {
            New-Item -ItemType Directory -Force -Path $HubParent -ErrorAction Stop | Out-Null
            Ok "created $HubParent"
        } catch {
            $ParentOk = $false
            $HubCloneFailed = $true
            Warn "cannot create $HubParent"
            Warn "  $($_.Exception.Message)"
            Show-CfaHint $HubParent
        }
    }
    if ($ParentOk) {
        Info "fetching FluSight data (sparse, about 150 MB); a few minutes..."
        $clone = Invoke-Captured "git" @("clone", "--filter=blob:none", "--sparse",
            "--depth", "1", "https://github.com/cdcepi/FluSight-forecast-hub", $Hub)
        # Check the exit code AND the result on disk.
        if ($clone.Code -eq 0 -and (Test-Path $HubGit)) {
            # `set` only here: this clone was made a statement ago, so its cone
            # is empty and nothing can be pruned. Elsewhere, `add`.
            $sp = Invoke-Captured "git" (@("-C", $Hub, "sparse-checkout", "set") +
                                         $HubDirs)
            if ($sp.Code -eq 0) {
                Ok "hub data ready (sparse): $Hub"
            } else {
                Warn "cloned, but sparse-checkout failed ($(CodeStr $sp)), so the"
                Warn "clone may hold more or less than the app expects. git said:"
                Show-Output $sp 10
            }
        } else {
            $HubCloneFailed = $true
            Warn "git clone failed ($(CodeStr $clone)). git said:"
            Show-Output $clone 20
            Show-CfaHint $Hub
            Warn "Nothing else was changed; re-run this script once that is fixed."
        }
    }
}

Say "perl (engine network generation)"
# Asked of the console's own resolver (flubnf.settings.resolve_perl), which
# the closing check below and the console follow: only a perl whose $^O is
# MSWin32 counts, found on PATH, on the Path the registry holds now, or in
# Strawberry's folders, so one off this window's PATH is found too.
# Get-Command perl took the perl.exe of Git's Unix tools at face value:
# this said "perl found", and the closing check then said it was not one.
# The venv has flubnf by now; the script stops above when it does not.
$perlAsk = Invoke-Captured $VenvPy @("-c", "import sys; sys.stdout.reconfigure(errors='replace'); from flubnf.settings import resolve_perl, perl_unusable; p = resolve_perl(); u = perl_unusable(); print('PERL=' + (p or '')); print('NOTWIN=' + (u[0] if u else ''))")
$PerlAt = ""
$PerlNotWin = ""
foreach ($l in @($perlAsk.Output)) {
    if ($l -like "PERL=*") {
        $PerlAt = $l.Substring(5).Trim()
    } elseif ($l -like "NOTWIN=*") {
        $PerlNotWin = $l.Substring(7).Trim()
    }
}
if ($perlAsk.Code -ne 0) {
    Warn "could not ask FluBNF which perl it uses ($(CodeStr $perlAsk)). Python said:"
    Show-Output $perlAsk 10
    Info "FluBNF.bat checks for Perl again on every open."
} elseif ($PerlAt) {
    Ok "perl found: $PerlAt"
} else {
    if ($PerlNotWin) {
        Warn "The perl on PATH is not a Windows Perl, and BNG2.pl needs one:"
        Warn "  $PerlNotWin"
    } else {
        Warn "perl not found."
    }
    Warn "BioNetGen's BNG2.pl is a Perl program, and fits and the Sandbox's"
    Warn "Check run it; analogue forecasts and reports do not need it."
    Info "FluBNF.bat installs Perl for FluBNF when it opens: a 31 MB download,"
    Info "no administrator needed. Strawberry Perl (https://strawberryperl.com)"
    Info "works too, and needs an administrator."
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    # StrawberryPerl.StrawberryPerl is in winget-pkgs (5.30 to 5.42, a
    # machine-wide MSI). --source winget in every command here, as in
    # FluBNF.bat: without it winget searches the msstore source too, and when
    # that cannot be reached (a network that inspects TLS) the install stops
    # although the package was found. winget is absent on some Enterprise/LTSC
    # images.
    if (-not $winget) {
        Info "winget is not available here, so install it from the link above."
    } elseif (-not $Interactive) {
        Info "winget is available. In an interactive window this script offers:"
        Info "  winget install --id StrawberryPerl.StrawberryPerl -e --source winget"
    } else {
        Info ""
        Info "winget can install it for you:"
        Info "  winget install --id StrawberryPerl.StrawberryPerl -e --source winget"
        Info "Strawberry Perl is a machine-wide install, so Windows will raise a"
        Info "UAC consent dialog that you have to accept yourself. This script"
        Info "never elevates anything on its own, and declining changes nothing."
        $ans = Read-Host "  Run it now? [y/N]"
        if ($ans -match '^\s*(y|yes)\s*$') {
            & winget install --id StrawberryPerl.StrawberryPerl -e --source winget --accept-source-agreements --accept-package-agreements
            $wcode = $LASTEXITCODE
            # -1978335189 = APPINSTALLER_CLI_ERROR_UPDATE_NOT_APPLICABLE:
            # already installed, which is success here.
            if ($wcode -eq 0 -or $wcode -eq -1978335189) {
                if ($wcode -eq 0) { Ok "Strawberry Perl installed." }
                else { Ok "Strawberry Perl was already installed." }
                Warn "Its PATH entry reaches only NEW processes: close this window,"
                Warn "open a new one, and re-run this script to confirm."
            } else {
                Warn "winget exited $wcode. Declined UAC, no network, or a different"
                Warn "package id: install by hand from https://strawberryperl.com"
            }
        } else {
            Info "skipped; install later from https://strawberryperl.com"
        }
    }
}

function Test-RemoteAccess {
    <# Can this machine read $Remote now? "yes", "no" or "unknown". Never
       clones, writes, prompts or hangs: GIT_TERMINAL_PROMPT=0, GIT_ASKPASS=echo
       and credential.interactive=false forbid prompts while GCM can still
       answer from its cache; ssh BatchMode + ConnectTimeout bound ssh; a
       wall-clock timeout kills the tree with taskkill /T (PS 5.1 has no
       Kill($true); untested on Windows). #>
    param([string]$Remote, [int]$TimeoutMs = 15000)
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return "unknown" }
    $o = Join-Path ([IO.Path]::GetTempPath()) "flubnf-lsremote.out"
    $e = Join-Path ([IO.Path]::GetTempPath()) "flubnf-lsremote.err"
    $saved = @{}
    foreach ($k in @("GIT_TERMINAL_PROMPT", "GIT_ASKPASS", "GIT_SSH_COMMAND")) {
        $saved[$k] = [Environment]::GetEnvironmentVariable($k, "Process")
    }
    try {
        $env:GIT_TERMINAL_PROMPT = "0"
        $env:GIT_ASKPASS = "echo"
        $env:GIT_SSH_COMMAND = "ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10"
        # Keep the system gitconfig (GIT_CONFIG_NOSYSTEM unset) and the
        # credential helpers: GCM's cache is how Desktop-onboarded machines
        # authenticate, and hiding it reported false "no access" (2026-08-25).
        $gitArgs = @("-c", "credential.interactive=false",
                     "ls-remote", "--heads", $Remote, "feature/particle-filter")
        # splatted, not backtick-continued (fragile under CRLF/trailing space)
        $spArgs = @{
            FilePath = "git"; ArgumentList = $gitArgs; NoNewWindow = $true
            PassThru = $true; RedirectStandardOutput = $o
            RedirectStandardError = $e; ErrorAction = "SilentlyContinue"
        }
        $p = Start-Process @spArgs
        if (-not $p) { return "unknown" }
        try { $null = $p.Handle } catch { }   # cache the handle so ExitCode
                                              # is still readable after exit
        if (-not $p.WaitForExit($TimeoutMs)) {
            try { & taskkill /T /F /PID $p.Id 2>&1 | Out-Null } catch { }
            return "unknown"
        }
        if ($p.ExitCode -eq 0) { return "yes" }
        # Keep git's stderr: it tells auth failure from 404, proxy or no invitation.
        try {
            $script:LastRemoteError = (Get-Content $e -Raw -ErrorAction SilentlyContinue)
        } catch { $script:LastRemoteError = $null }
        return "no"
    } catch {
        return "unknown"
    } finally {
        foreach ($k in @($saved.Keys)) {
            [Environment]::SetEnvironmentVariable($k, $saved[$k], "Process")
        }
        Remove-Item $o, $e -Force -ErrorAction SilentlyContinue
    }
}

function Find-EngineFile {
    <# The engine file FluBNF.bat would install from, found where it looks:
       FLUBNF_PYBNF_BUNDLE (which ends its search), then pybnf-pf-*.tar.gz,
       the newest wins, then pybnf*.bundle, in this folder, the one above it,
       Downloads, Desktop and Documents, each also under %OneDrive% (Known
       Folder Move). The archive comes before a bundle because the launcher
       unpacks it first and then has no use for the bundle. Only the lab's
       archive name: PyPI's pybnf-<version>.tar.gz and GitHub's
       PyBNF-<version>.tar.gz are not the engine. The folders searched are
       kept in $script:EngineFileDirs for the message when none is found. #>
    $b = $env:FLUBNF_PYBNF_BUNDLE
    if ($b -and (Test-Path -LiteralPath $b -PathType Leaf)) { return $b }
    $dirs = @($Here, (Split-Path -Parent $Here))
    foreach ($n in @("Downloads", "Desktop", "Documents")) {
        $dirs += (Join-Path $ProfileRoot $n)
        # guarded: an unset %OneDrive% would make these drive-root folders
        if ($env:OneDrive) { $dirs += (Join-Path $env:OneDrive $n) }
    }
    $dirs = @($dirs | Where-Object { $_ } | Select-Object -Unique)
    $script:EngineFileDirs = $dirs
    $archives = @(foreach ($d in $dirs) {
        Get-ChildItem -LiteralPath $d -Filter "pybnf-pf-*.tar.gz" -File -ErrorAction SilentlyContinue
    })
    if ($archives.Count -gt 0) {
        return ($archives | Sort-Object LastWriteTimeUtc -Descending |
                Select-Object -First 1).FullName
    }
    foreach ($d in $dirs) {
        $f = Get-ChildItem -LiteralPath $d -Filter "pybnf*.bundle" -File -ErrorAction SilentlyContinue |
             Select-Object -First 1
        if ($f) { return $f.FullName }
    }
    return $null
}

function Clear-EngineAttempt {
    <# FluBNF.bat records a failed engine install in .venv\engine-attempt.txt
       and then stops retrying on every open; running this script is what its
       message says starts it again, so this is where the record goes. #>
    $stamp = Join-Path $VenvDir "engine-attempt.txt"
    if (-not (Test-Path -LiteralPath $stamp)) { return }
    Remove-Item -LiteralPath $stamp -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $stamp) {
        Warn "could not delete $stamp, so FluBNF.bat will not retry the engine"
        Warn "install until it is gone; delete it by hand."
    } else {
        Info "cleared FluBNF.bat's record of a failed engine install; its next"
        Info "open tries again."
    }
}

$PublicReady = $false
$PublicInstallable = $false
if ($EngineRoute -eq "public") {
    Say "public engine (the default)"
    # Twin of setup_engine.sh --public. FluBNF.bat installs it, as it does
    # the private engine: this run checks the lock and the venv, and prints
    # the steps for doing it by hand. The lock is read only through
    # scripts\engine_lock.py (the wheel's address and sha256 are written in
    # the lock alone), here with the console venv's Python.
    $LockOk = $false
    if ($PublicVenvTaken) {
        Warn "FLUBNF_PUBLIC_VENV names $PublicVenv,"
        Warn "which is inside a venv of the private engine ($PublicVenvTaken)."
        Warn "The public engine never shares one, so nothing goes there. Clear"
        Warn "FLUBNF_PUBLIC_VENV (the public engine's own default is"
        Warn "$(Join-Path $FluBnfRoot "venv-public")) and re-run this script."
    } else {
        $lock = Invoke-Captured $VenvPy @($LockTool, "wheel", $EngineLock)
        if ($lock.Code -eq 0) {
            $LockOk = $true
            Ok "lock: $EngineLock"
            Ok "PyBNF wheel: $(@($lock.Output)[0])"
        } else {
            Warn "the public engine's lock file cannot be used yet, so nothing can be"
            Warn "installed from it ($(CodeStr $lock)):"
            Show-Output $lock 5
        }
    }
    if ($LockOk -and (Test-Path -LiteralPath $PublicPy)) {
        # Ready means the Liu-West filter imports, pybnf came from the lock's
        # wheel, and every other package is at the version the lock pins.
        $chk = Invoke-Captured $PublicPy @("-I", $LockTool, "check", $EngineLock)
        if ($chk.Code -eq 0) {
            $PublicReady = $true
            Ok "public engine ready: $PublicVenv"
        } else {
            Warn "the public venv at $PublicVenv does not hold what the lock"
            Warn "names ($(CodeStr $chk)):"
            Show-Output $chk 5
        }
    }
    if ($LockOk -and -not $PublicReady) {
        # What FluBNF.bat makes the public venv from, in its order: py 3.12,
        # python, conda's base, each only if it is 64-bit (x64) 3.12; else
        # conda makes a 3.12 of its own (never the private engine's).
        $PublicGate = "import sys, sysconfig; print(int(sys.version_info[:2] == (3,12) and sysconfig.get_platform() == 'win-amd64'))"
        $PublicBootCmd = $null
        $pubCands = @(@{ exe = "py"; args = @("-3.12") }, @{ exe = "python"; args = @() })
        if ($CondaRoot) { $pubCands += @{ exe = (Join-Path $CondaRoot "python.exe"); args = @() } }
        foreach ($c in $pubCands) {
            if (-not (Get-Command $c.exe -ErrorAction SilentlyContinue)) { continue }
            $gateArgs = @($c.args) + @("-c", $PublicGate)
            try { $fits = & $c.exe @gateArgs 2>$null }
            catch { $fits = $null }
            if ("$fits".Trim() -eq "1") {
                $exe = if ($c.exe -match '\\') { "`"$($c.exe)`"" } else { $c.exe }
                $PublicBootCmd = "$exe $($c.args -join ' ')".Trim()
                break
            }
        }
        $PublicConda = Join-Path $FluBnfRoot "python312-public"
        $force = if (Test-Path -LiteralPath $PublicPy) { " --force-reinstall" } else { "" }
        if ((-not $PublicBootCmd) -and (-not $CondaRoot)) {
            Warn "No Python on this PC can run the public engine: it needs 64-bit"
            Warn "(x64) Python 3.12. The console runs on 3.11 or newer; the engine"
            Warn "needs 3.12 exactly. Install Anaconda (anaconda.com/download; the"
            Warn "defaults are fine), then open FluBNF.bat again: it asks conda for"
            Warn "one. 64-bit (x64) Python 3.12 from python.org works too."
        } else {
            $PublicInstallable = $true
            Info "FluBNF.bat installs it: right after this, when FluBNF.bat started"
            Info "this setup; otherwise open FluBNF.bat. Or by hand, in Command Prompt:"
            if (Test-Path -LiteralPath $PublicPy) {
                Info "  (the venv is there already)"
            } elseif ($PublicBootCmd) {
                Info "  $PublicBootCmd -m venv `"$PublicVenv`""
            } else {
                Info "  (no 64-bit x64 Python 3.12 here: conda makes one first, in Anaconda Prompt)"
                Info "  set `"CONDA_SUBDIR=win-64`""
                Info "  (in Anaconda PowerShell Prompt that line is: `$env:CONDA_SUBDIR = `"win-64`")"
                Info "  conda create -y -p `"$PublicConda`" python=3.12"
                Info "  `"$PublicConda\python.exe`" -m venv `"$PublicVenv`""
            }
            Info "  `"$PublicPy`" -m pip install --require-hashes --only-binary :all:$force -r `"$EngineLock`""
            Info "  `"$PublicPy`" -I `"$LockTool`" check `"$EngineLock`""
            Info "(In PowerShell, put & and a space in front of a line that starts with a quote.)"
        }
    }
    # The private engine, the fallback, by the file test FluBNF.bat's failure
    # lines use; the next section probes it properly.
    $PrivateOnDisk = ((Test-Path -LiteralPath $EnginePy) -and
                      (Test-Path -LiteralPath "$PyBnf\pybnf\pf.py"))
    if ($PrivateOnDisk -and -not $PublicReady) {
        if ($PublicInstallable) {
            Info "FluBNF.bat installs the public engine on its next open; until then"
            Info "the private engine installed here runs as the fallback after"
            Info "setup.ps1 -Engine private."
        } else {
            Info "Until the public engine is installed, the private engine installed"
            Info "here runs as the fallback after setup.ps1 -Engine private."
        }
        Info "To switch, type this in Command Prompt or PowerShell:"
        Info "  $SelfCmd -Engine private"
    } elseif ($PrivateOnDisk) {
        Info "The private engine below stays installed, as the fallback; nothing in"
        Info "this section touches it."
    }
}

Say "engine venv (pybnf + bngsim): the private engine, the fallback"
$EngineReady = $false
if (Test-Path $EnginePy) {
    # Probe as runners load the fork (checkout on sys.path, see
    # app/core/engines/pf.py), not pip's view: the editable install can fail
    # on Windows while fits work. ParticleFilter is what stock pybnf lacks.
    # The path is an argument, never spliced into the source: r'...' breaks
    # on an apostrophe (C:\Users\O'Neil) or a trailing backslash. Trimmed,
    # because PowerShell quotes an argument holding a space, and a final
    # backslash would escape that closing quote.
    $probe = "import sys; sys.path.insert(0, sys.argv[1]); import bngsim; " +
             "from pybnf.pf import ParticleFilter; " +
             "print('pf ok, bngsim ' + bngsim.__version__)"
    $imp = Invoke-Captured $EnginePy @("-c", $probe, $PyBnf.TrimEnd('\'))
    if ($imp.Code -eq 0) {
        $EngineReady = $true
    } else {
        # A venv that imports badly (e.g. NumPy 2) is not "no access".
        Warn "engine venv exists at $EngineVenv but its imports fail. Python said:"
        Show-Output $imp 10
        # libroadrunner imports MSVCP140.dll and ships none; a python.org
        # Python does not bring it. Keyed on the file, as FluBNF.bat does.
        $vcrt = if ($env:SystemRoot) { Join-Path $env:SystemRoot "System32\msvcp140.dll" }
        if ($vcrt -and -not (Test-Path -LiteralPath $vcrt)) {
            Warn "This PC lacks the Microsoft Visual C++ runtime (msvcp140.dll is"
            Warn "not in Windows\System32), which the engine's simulator needs."
            Info "Install the Visual C++ Redistributable for x64 from"
            Info "https://aka.ms/vc14/vc_redist.x64.exe (it asks an administrator),"
            Info "then open FluBNF.bat again."
        }
    }
}
if ($EngineRoute -eq "public") {
    # The fallback is reported, never diagnosed or fetched: this copy runs
    # the public engine (the section above).
    if ($EngineReady) {
        Ok "engine venv ready: $EngineVenv (the private engine, the fallback)"
    } else {
        Info "the private engine is not installed here; the public engine, the"
        Info "default, does not need it."
        # Its folder already here (a clone, or an archive FluBNF.bat
        # unpacked) needs no file: the private route installs from it.
        if (Test-EngineOnDisk $PyBnf) {
            Info "the fallback's folder is here, $($PyBnf): run setup.ps1 -Engine private, then open FluBNF.bat, which installs it from there (no file needed)."
        } else {
            Info "the fallback needs the lab's engine file: save it in Downloads, run setup.ps1 -Engine private, open FluBNF.bat."
        }
    }
} elseif ($EngineReady) {
    Ok "engine venv ready: $EngineVenv"
} else {
    Warn "engine venv not ready."
    # What FluBNF.bat builds the engine venv from, in its order: py 3.12, py
    # 3.11, python, conda's base, each only if it is 64-bit (x64) 3.11 or
    # 3.12 (numpy<2, bngsim and libroadrunner have Windows wheels for x64
    # only); else conda makes a 3.12. With neither, FluBNF.bat stops at the
    # same remedy as this, whatever else is in place, so it is said here in
    # every case.
    $EngineGate = "import sys, sysconfig; print(int(sys.version_info[:2] in ((3,11),(3,12)) and sysconfig.get_platform() == 'win-amd64'))"
    $EngineBootCmd = $null
    $bootCands = @(@{ exe = "py"; args = @("-3.12") }, @{ exe = "py"; args = @("-3.11") },
                   @{ exe = "python"; args = @() })
    if ($CondaRoot) { $bootCands += @{ exe = (Join-Path $CondaRoot "python.exe"); args = @() } }
    foreach ($c in $bootCands) {
        if (-not (Get-Command $c.exe -ErrorAction SilentlyContinue)) { continue }
        $gateArgs = @($c.args) + @("-c", $EngineGate)
        try { $fits = & $c.exe @gateArgs 2>$null }
        catch { $fits = $null }
        if ("$fits".Trim() -eq "1") {
            # a conda python.exe is a full path, which may hold a space
            $exe = if ($c.exe -match '\\') { "`"$($c.exe)`"" } else { $c.exe }
            $EngineBootCmd = "$exe $($c.args -join ' ')".Trim()
            break
        }
    }
    $EngineNoPython = (-not $EngineBootCmd) -and (-not $CondaRoot)
    if ($EngineNoPython) {
        Warn "No Python on this PC can run the engine: it needs 64-bit (x64)"
        Warn "Python 3.12 or 3.11."
        $arm = (($env:PROCESSOR_ARCHITECTURE -eq "ARM64") -or
                ($env:PROCESSOR_ARCHITEW6432 -eq "ARM64"))
        if ((-not $arm) -and (Get-Command pymanager -ErrorAction SilentlyContinue)) {
            # the Python install manager's py; the older py.exe takes
            # "install" for a script to run
            Info "To add one, run this in Command Prompt, then open FluBNF.bat again:"
            Info "    py install 3.12"
        } else {
            if ($arm) {
                Info "This PC has an ARM processor: the engine runs on the x64 build,"
                Info "which Windows runs under emulation."
            }
            Info "To add one, install Anaconda (anaconda.com/download; the defaults"
            Info "are fine) and open FluBNF.bat again. If Anaconda is installed"
            Info "already, open Anaconda Prompt from the Start menu and run"
            Info "FluBNF.bat from there."
        }
    }
    # FluBNF.bat installs from an engine on disk (a clone, or an unpacked
    # archive) or from an engine file, with no GitHub account; either way the
    # GitHub probe below would only mislead, so it is skipped.
    $EngineOnDisk = Test-EngineOnDisk $PyBnf
    $EngineFile = $null
    if (-not $EngineOnDisk) { $EngineFile = Find-EngineFile }
    $access = "unknown"
    if ($EngineOnDisk) {
        $access = "local"
    } elseif ($EngineFile) {
        $access = "file"
    } else {
        Warn "The PF engine (fit_type=pf) needs the PyBNF fork with fit_type=pf,"
        Warn "which is a PRIVATE repository."
        Info "The route with no GitHub account: ask the lab for the engine file"
        Info "(pybnf-pf-XXXX.tar.gz or pybnf.bundle), save it in your Downloads"
        Info "folder, and open FluBNF.bat again. None was found in these folders"
        Info "(each folder itself, not the folders inside it):"
        foreach ($folder in $script:EngineFileDirs) {
            Info "    $folder"
        }
        Info "The route through GitHub needs access to the fork."
        if ($env:FLUBNF_NO_PROBE -eq "1") {
            Info "access probe skipped (FLUBNF_NO_PROBE=1)"
        } else {
            Info "checking whether this machine can already reach the fork (up to"
            Info "15 s; read-only, and it cannot ask you for a password)..."
            $access = Test-RemoteAccess $PyBnfRemote 15000
        }
    }
    if ($access -eq "local") {
        if ($EngineNoPython) {
            Warn "engine on disk: $PyBnf; FluBNF.bat installs it once a Python above is in place"
        } else {
            Ok "engine on disk: $PyBnf; FluBNF.bat finishes the install, no GitHub account needed"
            Info "(right after this, when FluBNF.bat started this setup; otherwise open FluBNF.bat)"
        }
        Clear-EngineAttempt
        Info "Or finish by hand, in Command Prompt:"
    } elseif ($access -eq "file") {
        Ok "engine file found: $EngineFile"
        Clear-EngineAttempt
        if ($EngineFile -like "*.bundle" -and -not $GitPresent) {
            # FluBNF.bat clones a bundle with git; an archive needs none
            Warn "git is not on PATH, so FluBNF.bat cannot clone this bundle. Install"
            Warn "Git for Windows (https://git-scm.com/download/win) and open a new"
            Warn "window, or ask the lab for pybnf-pf-XXXX.tar.gz, which needs no git."
        } elseif ($EngineNoPython) {
            Warn "FluBNF.bat installs it once a Python above is in place."
        } else {
            Info "FluBNF.bat installs it, no GitHub account needed: right after this,"
            Info "when FluBNF.bat started this setup; otherwise open FluBNF.bat."
        }
    } elseif ($access -eq "yes") {
        Ok "this machine can read $PyBnfRemote -- no invitation needed."
        Info "Run these commands in Command Prompt:"
        Info "  git clone -b feature/particle-filter $PyBnfRemote `"$PyBnf`""
    } elseif ($access -eq "no") {
        Warn "this machine cannot read $PyBnfRemote. git said:"
        if ($script:LastRemoteError) {
            foreach ($ln in ($script:LastRemoteError -split "`r?`n")) {
                if ($ln.Trim()) { Info "    $($ln.Trim())" }
            }
        } else {
            Info "    (git produced no error text)"
        }
        # Read git's words: "no credential cached" and "no access" need
        # opposite advice. (Desktop sign-in does not give command-line git a
        # credential, so "use GitHub Desktop" is not offered.)
        $errText = [string]$script:LastRemoteError
        if ($errText -match "Authentication failed|Invalid username or token|could not read Username|Cannot prompt") {
            Warn "  DIAGNOSIS: no credential for github.com is cached on this"
            Warn "  machine. This is not a permissions problem, and nothing"
            Warn "  above needs changing. Run the clone below ONCE by hand:"
            Warn "  Git Credential Manager will open a browser window, you"
            Warn "  authenticate once, and every later run is silent."
        } elseif ($errText -match "not found|does not exist|403|Forbidden") {
            Warn "  DIAGNOSIS: the credential worked but the account it belongs"
            Warn "  to cannot see this repository. Either the invitation was"
            Warn "  never accepted (check github.com/notifications) or the"
            Warn "  signed-in account is not the one that was invited."
        } else {
            Warn "  1) ask Ely for a collaborator invitation to PyBNF-Private,"
            Warn "     and accept it at github.com/notifications"
            Warn "  2) run the clone below once by hand so the credential"
            Warn "     manager can authenticate you interactively"
        }
        Warn "  Prefer SSH? setx FLUBNF_PYBNF_REMOTE git@github.com:elyfmiller/PyBNF-Private.git"
        Info "With access, the remaining steps, in Command Prompt, are:"
        Info "  git clone -b feature/particle-filter $PyBnfRemote `"$PyBnf`""
    } else {
        Warn "access to the fork was not checked, or could not be determined:"
        Warn "no git, no network, the probe was skipped, or it timed out."
        Info "If you do have access, in Command Prompt:"
        Info "  git clone -b feature/particle-filter $PyBnfRemote `"$PyBnf`""
    }
    # Printed for Command Prompt, where the docs start this script, with
    # every path quoted: a profile path can hold a space, and unquoted, git
    # stops at "Too many arguments" and venv quietly makes two folders.
    if ($access -ne "file" -and $EngineNoPython) {
        Info "  (first a Python, as above; FluBNF.bat then does the rest)"
    } elseif ($access -ne "file") {
        if ($EngineBootCmd) {
            Info "  $EngineBootCmd -m venv `"$EngineVenv`""
        } else {
            # CONDA_SUBDIR=win-64, as FluBNF.bat sets it: the x64 build
            # whatever conda takes this PC to be (on an ARM laptop some conda
            # releases said win-arm64). The variable, not --subdir: conda
            # before 23.10 has no --subdir on create, and every release reads
            # the variable. The quotes keep a trailing space out of its value.
            # In Anaconda PowerShell Prompt, set is Set-Variable and leaves the
            # environment alone, so that prompt gets its own line.
            Info "  (no 64-bit x64 Python 3.12 or 3.11 here: conda makes one first, in Anaconda Prompt)"
            Info "  set `"CONDA_SUBDIR=win-64`""
            Info "  (in Anaconda PowerShell Prompt that line is: `$env:CONDA_SUBDIR = `"win-64`")"
            Info "  conda create -y -p `"$env:USERPROFILE\.venvs\flubnf-engine-py312`" python=3.12"
            Info "  `"$env:USERPROFILE\.venvs\flubnf-engine-py312\python.exe`" -m venv `"$EngineVenv`""
        }
        # Same pins as setup_engine.sh: the runtime set explicitly (all have
        # win_amd64 wheels), then the fork --no-deps (its msgpack==0.6.2 pin has
        # no Windows wheel and needs MSVC). pip through python -m, as
        # FluBNF.bat runs it: Scripts\pip.exe is a launcher antivirus can take.
        Info "  `"$EngineVenv\Scripts\python.exe`" -m pip install `"numpy<2`" scipy pandas `"bngsim==0.15.1`" `"dask==2022.12.1`" `"distributed==2022.12.1`" msgpack pyparsing tornado libroadrunner python-libsbml"
        Info "  `"$EngineVenv\Scripts\python.exe`" -m pip install -e `"$PyBnf`" --no-deps"
        Info "  then re-run this script"
        Info "(In PowerShell, put & and a space in front of a line that starts with a quote.)"
    }
    Warn "Without the engine: the console, analogue engine, and reports all work."
}

Say "environment"
# Twin of .flubnf.env: User env vars (future processes only) plus
# .flubnf.env.cmd, which FluBNF.bat reads on every launch.
# PYTHONUTF8: Windows defaults text I/O to cp1252, breaking the UTF-8 assets.
[Environment]::SetEnvironmentVariable("PYTHONUTF8", "1", "User")
[Environment]::SetEnvironmentVariable("FLUBNF_PY_ENGINE", $EnginePy, "User")
$Recorded = @("FLUBNF_PY_ENGINE")
# No FLUBNF_PYBNF for a folder with no engine in it: settings.py (flubnf
# doctor, the CLI) honours a recorded value whether or not anything is there,
# so a pin to the empty default outlived the engine FluBNF.bat later unpacked
# into PyBNF-Private. Skipped, never cleared, like FLUBNF_HUB below.
$PyBnfRecorded = Test-EngineOnDisk $PyBnf
if ($PyBnfRecorded) {
    [Environment]::SetEnvironmentVariable("FLUBNF_PYBNF", $PyBnf, "User")
    $Recorded += "FLUBNF_PYBNF"
} else {
    Info "FLUBNF_PYBNF not recorded: $PyBnf holds no engine yet"
}
# The public engine's Python once it checks out against the lock, as
# FluBNF.bat records it.
if ($PublicReady) {
    [Environment]::SetEnvironmentVariable("FLUBNF_PY_ENGINE_PUBLIC", $PublicPy, "User")
    $Recorded += "FLUBNF_PY_ENGINE_PUBLIC"
}
# FLUBNF_ENGINE is never written for the account (a User value that names
# the other engine was cleared when -Engine was recorded, at the start).
# No FLUBNF_HUB after a failed clone: a User value wins every later
# Resolve-Checkout and would pin the unwritable path (the launcher and
# settings.py resolve the same default without it). Skipped, never cleared:
# a deliberate value (say, an unplugged D:) must survive. Stale pins are
# reported in the CFA section.
if ($HubCloneFailed) {
    Warn "FLUBNF_HUB was left alone rather than set to"
    Warn "  $Hub"
    Warn "The clone into it did not produce a checkout, and recording a location"
    Warn "setup could not create would send every future run straight back to"
    Warn "it. Whatever FLUBNF_HUB was before this run, it still is. Fix the"
    Warn "cause above and re-run; nothing else was left half-done."
    Ok "user environment recorded ($($Recorded -join ', '))"
} else {
    [Environment]::SetEnvironmentVariable("FLUBNF_HUB", $Hub, "User")
    Ok "user environment recorded ($((@("FLUBNF_HUB") + $Recorded) -join ', '))"
}

$EnvLines = @(
    "@echo off",
    "rem Written by setup.ps1; FluBNF.bat calls this on every launch.",
    "rem Delete it and re-run setup.ps1 to regenerate.",
    "set `"PYTHONUTF8=1`"",
    "set `"FLUBNF_HUB=$Hub`"",
    "set `"FLUBNF_PY_ENGINE=$EnginePy`""
)
if ($PyBnfRecorded) { $EnvLines += "set `"FLUBNF_PYBNF=$PyBnf`"" }
# The engine switch and the public engine's Python stay as they were unless
# this run changed them: -Engine public and -Engine private each write
# their own FLUBNF_ENGINE line (an explicit public means the same to a copy
# on older code, where no record meant private); without -Engine the
# record is kept, in the form FluBNF.bat reads (a hand-written unquoted
# line comes back quoted, never dropped), and so is a line that sets it to
# nothing, which clears an account value for FluBNF.bat.
# FLUBNF_PY_ENGINE_PUBLIC is written for a public engine checked above.
$EngineLine = if ($Engine) { $Engine } else { $EngineRecord }
if ($EngineLine) { $EnvLines += "set `"FLUBNF_ENGINE=$EngineLine`"" }
if (($null -ne $EngineLine) -and ("$EngineLine" -eq "")) { $EnvLines += "set `"FLUBNF_ENGINE=`"" }
$PublicLine = if ($PublicReady) { $PublicPy }
              else { Get-EnvCmdValue "FLUBNF_PY_ENGINE_PUBLIC" }
if ($PublicLine) { $EnvLines += "set `"FLUBNF_PY_ENGINE_PUBLIC=$PublicLine`"" }
try {
    # cmd reads batch files in the OEM code page (Get-OemEncoding).
    [IO.File]::WriteAllText($EnvCmd, (($EnvLines -join "`r`n") + "`r`n"), (Get-OemEncoding))
    Ok "wrote $EnvCmd (read by FluBNF.bat on every launch)"
    if ($Engine -eq "public" -and $PublicReady) {
        Ok "this copy runs the public engine now, the default (FLUBNF_ENGINE=public)"
    } elseif ($Engine -eq "public" -and $LockOk) {
        Ok "this copy runs the public engine now, the default (FLUBNF_ENGINE=public);"
        Ok "FluBNF.bat installs it on its next open"
    } elseif ($Engine -eq "public") {
        Warn "this copy is set to the public engine, the default (FLUBNF_ENGINE=public),"
        Warn "which cannot be installed yet (the public engine section above says why);"
        Warn "setup.ps1 -Engine private switches this copy to the private engine, the"
        Warn "fallback"
    } elseif ($Engine -eq "private") {
        Ok "this copy runs the private engine now, the fallback (FLUBNF_ENGINE=private);"
        Ok "setup.ps1 -Engine public goes back to the default"
        if ((-not $EngineReady) -and $EngineOnDisk) {
            Info "FluBNF.bat installs it on its next open, from $PyBnf"
        } elseif (-not $EngineReady) {
            Info "FluBNF.bat installs it on its next open, from the lab's engine file"
        }
    } elseif ((-not $EngineRecord) -and ($EngineRoute -eq "public")) {
        if ($PublicReady) {
            Ok "this copy runs the public engine, the default"
        } else {
            Ok "this copy runs the public engine, the default (FluBNF.bat installs it)"
        }
    }
} catch {
    Warn "could not write $EnvCmd"
    Warn "  $($_.Exception.Message)"
    Warn "FluBNF.bat will fall back to the default data location."
}

Say "doctor"
$env:FLUBNF_HUB = $Hub
$env:FLUBNF_PY_ENGINE = $EnginePy
$env:FLUBNF_PYBNF = $PyBnf
$env:FLUBNF_ENGINE = $EngineRoute
if ($PublicLine) { $env:FLUBNF_PY_ENGINE_PUBLIC = $PublicLine }
& $VenvPy -c "from flubnf.settings import check; import sys; sys.exit(1 if check() else 0)"
$DoctorCode = $LASTEXITCODE
if ($DoctorCode -eq 0) {
    Ok "all externals present -- you are ready: double-click FluBNF.bat"
} else {
    Warn "some externals missing (listed above) -- console still runs: double-click FluBNF.bat"
}

# exit 0 = setup finished (fatal cases exited 1 above). "Some externals
# missing" is a normal end state, so the doctor's $LASTEXITCODE must not
# reach FluBNF.bat as "setup.ps1 reported a problem".
exit 0
