@echo off
rem What the Start menu and Desktop shortcuts open: FluBNF.bat, with its code
rem update off while the console already open here has a run going.
rem
rem FluBNF.bat asks the same before it refreshes or installs anything, but
rem its lines 1-65 cannot change (the reason is below them), and the update
rem is one of them: only what starts it can turn that off. A check that fails
rem counts as no run, as there.
setlocal
cd /d "%~dp0..\.."
if not exist "app\state\run_marker.*.json" goto :open
if not exist ".venv\Scripts\python.exe" goto :open
".venv\Scripts\python.exe" -c "import sys; from pathlib import Path; from flubnf.cli import _console_busy; sys.exit(0 if _console_busy(Path('app/state/app.pid')) else 3)" <nul >nul 2>&1
if "%ERRORLEVEL%"=="0" set "FLUBNF_UPDATE=off"
:open
rem No `call`: nothing of this file is read again, so the update may replace
rem it while FluBNF.bat runs.
"%CD%\FluBNF.bat"
