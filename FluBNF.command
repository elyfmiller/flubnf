#!/usr/bin/env bash
# Double-click me. Self-updates, sets up on first run, launches the console.
cd "$(dirname "$0")"

# FluBNF.app runs this file headless first (FLUBNF_PREPARE_ONLY=1, output in
# app/state/logs/launch.log). The update and checks below run as usual;
# anything slow or worth watching (local edits in the way of the update,
# first-run setup, a dependency refresh, an engine install) exits 75
# instead, and the app reopens this file in Terminal to do it in view. Exit
# 0 means ready, and the app starts the console itself.
PREPARE="${FLUBNF_PREPARE_ONLY:-}"
needs_terminal() {
  [ -n "$PREPARE" ] || return 0
  echo "· $1: handing over to Terminal"
  exit 75
}

# FluBNF.app records each time it reopens this file in Terminal, and opens
# no second one within ten minutes unless a console started in between
# (flubnf-launch's `stamp`: this is the same file). A run here that never
# asks for the app, whether it starts the console itself or stops, clears
# it, so the next Dock click may open Terminal again. Never once the app
# was opened: an app that lost its ready signal hands over again, and the
# record is what ends that chain.
forget_reopen() {
  local d key
  d="$(getconf DARWIN_USER_TEMP_DIR 2>/dev/null)"
  [ -n "$d" ] || d="${TMPDIR:-/tmp}"
  key="$(pwd -P | cksum)"
  rm -f "${d%/}/edu.nau.flubnf-$(id -u 2>/dev/null)/terminal-handover-${key%% *}" 2>/dev/null
}

# A run going in the FluBNF that is open (its run marker beside app.pid,
# read as the console's own start reads it before taking one over): this
# open changes nothing under it. No update, no move out of Documents, no
# dependency refresh, no engine step; the start below then finds the run,
# says which, and leaves that window open. Asked again before each step,
# since a run can start while a fetch or an install goes on. A check that
# fails counts as no run: a stale marker must never keep a broken venv from
# its repair.
BUSY=""
UNSURE=""
a_run_goes() {
  [ -z "$BUSY" ] || return 0
  local m
  for m in app/state/run_marker.*.json; do
    [ -e "$m" ] && [ -x .venv/bin/python ] || return 1
    break                             # the check reads every marker itself
  done
  .venv/bin/python -c '
import sys
from pathlib import Path
from flubnf.cli import _console_busy
sys.exit(0 if _console_busy(Path("app/state/app.pid")) else 3)' 2>/dev/null
  case $? in
    0) BUSY=1
       echo "· FluBNF is open with a run going: nothing is updated or installed on this open"
       return 0 ;;
    3) ;;
    *) [ -n "$UNSURE" ] || echo "· could not check whether FluBNF is open with a run going"
       UNSURE=1 ;;
  esac
  return 1
}

# Stay current (lab-share mode). Fast-forward only, so a real edit is never
# silently overwritten. Say which cause blocks an update: stray tracked edits
# (usually accidents) are stashed (git stash list) and fast-forwarded over;
# local commits are never touched (the reset command is printed instead).
# FLUBNF_UPDATE=off skips; FLUBNF_UPDATE=force resets to origin, discarding both.
# The fetch prunes: a branch deleted or renamed upstream otherwise keeps its
# last remote-tracking copy, and a clone on it read "up to date" for ever.
if ! a_run_goes && [ -d .git ] && [ "${FLUBNF_UPDATE:-}" != "off" ]; then
  BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"
  UP="$(git rev-parse --abbrev-ref '@{u}' 2>/dev/null)"
  [ -n "$UP" ] || UP="origin/${BRANCH:-main}"
  RESET="git -C \"$PWD\" fetch origin && git -C \"$PWD\" reset --hard $UP"
  if [ -z "$BRANCH" ] || [ "$BRANCH" = "HEAD" ]; then
    echo "· not on a branch, running the copy on disk"
  elif ! git fetch -q --prune origin 2>/dev/null; then
    echo "· offline (origin unreachable), running the copy on disk"
  elif a_run_goes; then
    :   # it started during the fetch
  elif [ "${FLUBNF_UPDATE:-}" = "force" ]; then
    if git reset --hard -q "$UP" 2>/dev/null; then
      echo "· forced to $UP: local edits and commits discarded"
    else
      echo "· could not reset to $UP, running the copy on disk"
    fi
  elif ! git rev-parse -q --verify "$UP^{commit}" >/dev/null 2>&1; then
    echo "· $UP no longer exists (the branch was deleted or renamed upstream),"
    echo "  so this copy cannot update, running the copy on disk. FluBNF ships"
    echo "  from main; to follow it:"
    echo "      git -C \"$PWD\" checkout main"
  elif WAS="$(git rev-parse HEAD 2>/dev/null)" && FF="$(git merge --ff-only "$UP" 2>&1)"; then
    if [ "$(git rev-parse HEAD 2>/dev/null)" = "$WAS" ]; then
      echo "· up to date with origin"
    else
      echo "· updated: $(git rev-list --count "$WAS..HEAD" 2>/dev/null) new commit(s), build $(git rev-parse --short "$WAS" 2>/dev/null) to $(git rev-parse --short HEAD 2>/dev/null)"
    fi
  else
    AHEAD="$(git rev-list --count "$UP..HEAD" 2>/dev/null || echo 0)"
    DIRTY="$(git status --porcelain --untracked-files=no 2>/dev/null)"
    # Commits with an equal one upstream under another id: origin rewrote
    # its history (main's was, in September 2026), and nothing here is
    # this clone's own.
    UNIQUE="$AHEAD"
    [ "${AHEAD:-0}" = "0" ] \
      || UNIQUE="$(git rev-list --left-only --cherry-pick --count "HEAD...$UP" 2>/dev/null || echo "$AHEAD")"
    if [ "${AHEAD:-0}" != "0" ] && [ "$UNIQUE" = "0" ]; then
      echo "· origin rewrote its history: the $AHEAD commit(s) here are all"
      echo "  upstream already under new ids, so nothing unique would be lost."
      echo "  Running as-is. To take origin's copy:"
      [ -z "$DIRTY" ] || echo "      git -C \"$PWD\" stash push -m \"FluBNF update\""
      echo "      $RESET"
    elif [ "${AHEAD:-0}" != "0" ]; then
      echo "· this clone has $AHEAD commit(s) origin does not, so it cannot"
      echo "  fast-forward. Nothing here will discard them. Running as-is. To"
      echo "  take origin's copy and throw this clone's work away:"
      echo "      $RESET"
    elif [ -n "$DIRTY" ]; then
      echo "· local edits are blocking the update:"
      printf '%s\n' "$DIRTY" | sed 's/^/    /'
      # FluBNF.app's headless run: set them aside in view, not in a log
      if [ -n "${FLUBNF_PREPARE_ONLY:-}" ]; then
        echo "· local edits: handing over to Terminal"
        exit 75
      fi
      # Put back only a stash this run made: after a push that failed, the
      # top of the stack is someone's older one.
      STASHWAS="$(git rev-parse -q --verify refs/stash 2>/dev/null)"
      if git stash push -q -m "FluBNF update $(date '+%Y-%m-%d %H:%M')" 2>/dev/null \
         && git merge --ff-only -q "$UP" 2>/dev/null; then
        echo "· updated anyway; those edits were set aside, not lost. In this"
        echo "  folder, git stash list shows them and git stash pop puts them"
        echo "  back."
      else
        [ "$(git rev-parse -q --verify refs/stash 2>/dev/null)" = "$STASHWAS" ] \
          || git stash pop -q 2>/dev/null
        echo "· could not update around them, running the copy on disk. To"
        echo "  take origin's copy and discard the edits above:"
        echo "      $RESET"
      fi
    else
      echo "· could not update, running the copy on disk:"
      printf '%s\n' "$FF" | sed 's/^/    /' | head -6
      echo "  To take origin's copy whatever is in the way:"
      echo "      $RESET"
    fi
  fi
fi

# macOS keeps FluBNF.app out of Documents, Desktop and Downloads (it starts
# as a shell script, which no permission covers). A clone there moves to
# ~/GitHub with the hub and PyBNF beside it, once, and starts again from
# its new folder (scripts/macos/move_home.sh). Headless, that is work to
# watch.
# Every open first points the recorded paths (the venv, .flubnf.env) at
# where things are now, so a clone moved by hand, or a move cut short, is
# repaired too. Headless, one it cannot finish is work to watch.
if ! a_run_goes && [ -f scripts/macos/move_home.sh ]; then
  /bin/bash scripts/macos/move_home.sh --relink
  [ $? -ne 3 ] || needs_terminal "FluBNF's venv needs reinstalling after a move"
fi
if [ -z "$BUSY" ] && [ "$(uname -s)" = Darwin ] \
   && [ -f scripts/macos/move_home.sh ] \
   && /bin/bash scripts/macos/move_home.sh --check; then
  needs_terminal "FluBNF moves out of Documents"
  if NEW="$(/bin/bash scripts/macos/move_home.sh)" && [ -n "$NEW" ] && cd "$NEW"; then
    echo "· starting again from $NEW"
    exec /bin/bash ./FluBNF.command
  fi
fi

# Dependency refresh policy: the package is editable, so it is refreshed only
# when pyproject.toml differs from the last good install's stamp. Never
# reinstall on every open (slow, and an interrupted reinstall left no
# .venv/bin/flubnf); keep errors visible and check the launcher exists before
# using it. The refresh uses uv when uv made the venv (its pyvenv.cfg says
# "uv = <version>"; such a venv has no pip) and uv is on PATH, else the
# venv's own python -m pip (setup.sh makes the venv with python -m venv,
# which has pip). The installer's output is shown as it was; a failure says
# "offline?" only when those words are a network failure's, else its cause.
STAMP=".venv/.pyproject.stamp"
# Whether the installer's output (refresh_cause's, on one line) holds any of
# the -e strings given, case aside.
refresh_said() { printf '%s' "$_said" | grep -q -i -F "$@"; }
# Why a refresh failed, in plain words, from the installer's output ($1), the
# installer ($2: pip or uv) and whether uv made the venv ($3).
refresh_cause() {
  local _said
  _said="$(printf '%s' "$1" | tr -s '[:space:]' ' ')"
  if refresh_said -e 'No module named pip'; then
    if [ -n "$3" ]; then
      echo "the venv in .venv was made by uv and has no pip, and no uv command was found"
    else
      echo "the venv in .venv has no pip"
    fi
  elif refresh_said -e 'NewConnectionError' -e 'Failed to establish a new connection' \
       -e 'Temporary failure in name resolution' -e 'nodename nor servname' \
       -e 'Name or service not known' -e 'Network is unreachable' \
       -e 'No route to host' -e 'Max retries exceeded' -e 'timed out' \
       -e 'ConnectTimeout' -e 'ProxyError' -e 'Could not fetch URL' \
       -e 'dns error' -e 'failed to lookup address' -e 'tcp connect error' \
       -e 'error sending request' -e 'client error (Connect)'; then
    echo "offline?"
  elif refresh_said -e 'No space left on device'; then
    echo "the disk is full"
  elif refresh_said -e 'Permission denied' -e '[Errno 13]'; then
    echo "a file could not be written: permission denied"
  elif refresh_said -e 'requires a different Python' -e 'current Python version'; then
    echo "a package needs a different Python version than the venv's"
  elif refresh_said -e 'ResolutionImpossible' -e 'conflicting dependencies' \
       -e 'No solution found'; then
    echo "the packages FluBNF needs conflict with each other"
  else
    echo "$2 stopped with the error above"
  fi
}
if a_run_goes; then
  :   # the run imports from this venv
elif [ ! -x .venv/bin/flubnf ]; then
  needs_terminal "first run"
  echo "First run, setting up (a few minutes)..."
  ./setup.sh || { forget_reopen; echo; echo "Setup hit a problem (see above). Press enter to close."; read -r; exit 1; }
  cp pyproject.toml "$STAMP" 2>/dev/null
elif ! cmp -s pyproject.toml "$STAMP" 2>/dev/null; then
  needs_terminal "project dependencies changed"
  echo "· project dependencies changed, refreshing (about a minute)"
  UVMADE=""
  grep -q -E '^[[:space:]]*uv[[:space:]]*=' .venv/pyvenv.cfg 2>/dev/null && UVMADE=1
  if [ -n "$UVMADE" ] && command -v uv >/dev/null 2>&1; then
    INSTALLER=uv
    REFRESH_OUT="$(uv pip install -q --python .venv/bin/python -e ".[app,dev]" 2>&1)"
    REFRESH_RC=$?
  else
    INSTALLER=pip
    REFRESH_OUT="$(.venv/bin/python -m pip install -q -e ".[app,dev]" 2>&1)"
    REFRESH_RC=$?
  fi
  [ -z "$REFRESH_OUT" ] || printf '%s\n' "$REFRESH_OUT"
  if [ "$REFRESH_RC" -eq 0 ]; then
    cp pyproject.toml "$STAMP" 2>/dev/null
  else
    CAUSE="$(refresh_cause "$REFRESH_OUT" "$INSTALLER" "$UVMADE")"
    echo "· dependency refresh failed ($CAUSE), running with what is installed"
    case "$CAUSE" in
      *"no uv command"*)
        echo "  Put uv on PATH, or give the venv pip: \"$PWD/.venv/bin/python\" -m ensurepip, then open FluBNF again." ;;
      *"has no pip")
        echo "  To give it pip: \"$PWD/.venv/bin/python\" -m ensurepip, then open FluBNF again." ;;
    esac
  fi
fi

if [ ! -x .venv/bin/flubnf ]; then
  forget_reopen
  echo
  echo "The FluBNF launcher is missing from .venv: setup did not finish."
  echo "Double-click me again with the network up, or run ./setup.sh in"
  echo "Terminal to see the full output. Press enter to close."
  read -r
  exit 1
fi

[ -f .flubnf.env ] && . ./.flubnf.env
# Which engine this copy runs: public, the default, unless FLUBNF_ENGINE says
# private (the shell's, or the record in .flubnf.env, sourced above, which
# wins; setup_engine.sh --public or --private writes it). Quotes, surrounding
# spaces and case do not count; any other value runs the default, and says so.
RAW="$(printf '%s' "${FLUBNF_ENGINE:-}" | tr -d '"' | tr '[:upper:]' '[:lower:]' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')"
case "$RAW" in
  private) ROUTE=private ;;
  ""|public) ROUTE=public ;;
  *) echo "· FLUBNF_ENGINE is \"$FLUBNF_ENGINE\", which is neither private nor public: the public engine, the default, is checked"
     ROUTE=public ;;
esac
# A file's sha256, the hash alone: shasum (macOS, and Linux with perl), else
# sha256sum. setup_engine.sh stamps the lock's the same way.
sha256_of() { { shasum -a 256 "$1" 2>/dev/null || sha256sum "$1" 2>/dev/null; } | cut -c1-64; }
# After a public engine failure: the switch, when the private engine is here.
private_fallback() {
  [ -x "${FLUBNF_PY_ENGINE:-/nonexistent}" ] && [ -f "${FLUBNF_PYBNF:-/nonexistent}/pybnf/pf.py" ] \
    && echo "  The private engine is installed here: ./setup_engine.sh --private switches this copy to it (the fallback)."
}
if a_run_goes; then
  :   # the run fits with this engine
elif [ "$ROUTE" = public ]; then
  # The public engine, the default (docs/ENGINE.md). Ready when its venv's
  # Python is there and holds the lock as it is now: setup_engine.sh stamps
  # the lock's hash into the venv, so this costs no engine import. The route
  # is passed to setup_engine.sh, never recorded here. A failure that trying
  # again cannot fix (its exit 3: no Python 3.12, a platform the lock has no
  # wheels for) is stamped, keyed on the script, the lock, the machine and
  # its system version, so the Dock does not hand over to Terminal on every
  # click. Network and pip failures (exit 1) are not stamped: the next open
  # tries again. The private engine is left as it is, the fallback.
  PUBPY="${FLUBNF_PY_ENGINE_PUBLIC:-$HOME/.venvs/flubnf-public/bin/python}"
  LOCKSUM="$(sha256_of "${FLUBNF_ENGINE_LOCK:-engine-requirements.txt}")"
  PUBATTEMPT=".venv/.public-engine-attempt"
  PUBFP="$(sha256_of setup_engine.sh | cut -c1-16):$LOCKSUM:$(uname -sm 2>/dev/null):$(sw_vers -productVersion 2>/dev/null)"
  CANNOT="· this machine cannot run the public engine (the reason is above, or double-click SetupEngine.command to see it); FluBNF tries again when the lock, the script or this Mac's system changes."
  if [ -x "$PUBPY" ] && [ -n "$LOCKSUM" ] \
     && [ "$(cat "${PUBPY%/bin/python}/flubnf-lock.sha256" 2>/dev/null)" = "$LOCKSUM" ]; then
    :
  elif ! .venv/bin/python scripts/engine_lock.py wheel >/dev/null; then
    echo "· the public engine cannot install yet (the reason is above). The console starts without it."
    private_fallback
  elif [ "$(cat "$PUBATTEMPT" 2>/dev/null)" = "$PUBFP" ]; then
    echo "$CANNOT"
    private_fallback
  else
    needs_terminal "public engine install"
    echo "· the public engine is not installed, or its lock changed: setting it"
    echo "  up now (a few minutes)"
    PUBRC=0
    FLUBNF_ENGINE=public ./setup_engine.sh || PUBRC=$?
    case "$PUBRC" in
      0)
        rm -f "$PUBATTEMPT"
        [ -f .flubnf.env ] && . ./.flubnf.env
        echo "· public engine ready" ;;
      3)
        echo "$PUBFP" > "$PUBATTEMPT"
        echo "$CANNOT"
        private_fallback ;;
      *)
        echo "· public engine setup did not finish (see above). The console still starts, and the next open tries again."
        private_fallback ;;
    esac
  fi
elif [ ! -x "${FLUBNF_PY_ENGINE:-/nonexistent}" ]; then
  # The private engine (the fallback; ROUTE=private only) is missing: install
  # it now (one time). The route is passed to setup_engine.sh explicitly, so
  # its default cannot reach this copy. Failure never blocks the
  # launch (analogue only). A checkout OR an unpacked archive (no .git) counts,
  # the same test as setup_engine.sh.
  CHECKOUT=""
  for c in "${FLUBNF_PYBNF:-}" "$HOME/GitHub/PyBNF-pf" "$HOME/GitHub/PyBNF-Private" \
           "$HOME/Documents/GitHub/PyBNF-pf" \
           "$HOME/Documents/GitHub/PyBNF-Private" "$HOME/Documents/PyBNF-Private" \
           "$HOME/PyBNF-Private"; do
    [ -n "$c" ] || continue
    if [ -d "$c/.git" ] || { [ -f "$c/pybnf/pf.py" ] && [ -f "$c/setup.py" ]; }; then
      CHECKOUT="$c"; break
    fi
  done
  # A failed attempt is stamped with a fingerprint so a doomed setup does not
  # re-run on every open. It keys on the setup_engine.sh hash, the checkout
  # and the offline bundle (searched by setup_engine.sh, the only copy), so a
  # new checkout, bundle or script earns a retry.
  BUNDLE="$(./setup_engine.sh --print-bundle 2>/dev/null)"
  # The bundle's SIZE too: a truncated copy replaced under the same name must
  # retry. `wc -c`, not stat (flags differ between macOS and Linux).
  BUNDLESZ=""
  [ -n "$BUNDLE" ] && BUNDLESZ="$(wc -c < "$BUNDLE" 2>/dev/null | tr -d ' ')"
  ATTEMPT=".venv/.engine-attempt"
  FP="$(shasum setup_engine.sh 2>/dev/null | cut -c1-16):${CHECKOUT:-none}:${BUNDLE:-none}:${BUNDLESZ:-0}"
  # Honor the stamp only when nothing local exists (the doomed GitHub-wall
  # case); with a bundle or checkout present, always retry (a transient
  # failure must not stamp a machine into analogue-only).
  if [ -z "$BUNDLE$CHECKOUT" ] && [ "$(cat "$ATTEMPT" 2>/dev/null)" = "$FP" ]; then
    echo "· PF engine still not installed: the last attempt found no engine to"
    echo "  install from, so it is not retried on every open. The one-file fix,"
    echo "  no GitHub account needed: ask the lab for pybnf-pf-<sha>.tar.gz, put"
    echo "  it in your Downloads folder, and open this again; it installs itself."
    echo "  Or double-click SetupEngine.command to try now and see what it finds."
    echo "  Analogue forecasts work in the meantime."
    echo "  This copy is set to the private engine (the fallback); ./setup_engine.sh --public goes back to the default, which needs no file."
  else
    needs_terminal "PF engine install"
    echo "· PF engine not installed yet, setting it up now (one time, a few minutes)"
    [ -n "$BUNDLE" ] && echo "  using the offline bundle $BUNDLE (no GitHub account needed)"
    if FLUBNF_ENGINE=private FLUBNF_PYBNF="$CHECKOUT" ./setup_engine.sh; then
      rm -f "$ATTEMPT"
      [ -f .flubnf.env ] && . ./.flubnf.env
      echo "· PF engine ready"
    else
      echo "$FP" > "$ATTEMPT"
      echo "· engine setup did not finish (see messages above). The console still"
      echo "  runs, analogue forecasts only. With the engine file in your Downloads"
      echo "  folder the next open tries again by itself; to try right now without"
      echo "  waiting, double-click SetupEngine.command. The shortcut past the"
      echo "  whole GitHub question is pybnf-pf-<sha>.tar.gz in Downloads."
      echo "  This copy is set to the private engine (the fallback); ./setup_engine.sh --public goes back to the default, which needs no file."
    fi
  fi
fi

# Stay current, engine too: FluBNF updates itself above, and this keeps the
# private engine's checkout (the fallback) at its pin, on either route: a
# clean checkout on the production branch is brought up to the production
# build (fast-forward only; another branch, local edits or newer commits are
# left and the reason printed). Twin of FluBNF.bat's; FLUBNF_UPDATE=off skips
# both. The console's build warning repeats the reason.
if [ "${FLUBNF_UPDATE:-}" != "off" ] && [ -x .venv/bin/flubnf ] \
   && command -v git >/dev/null 2>&1 && ! a_run_goes; then
  .venv/bin/flubnf engine-update --quiet || true
fi

if [ -n "$PREPARE" ]; then
  echo "· ready"
  exit 0
fi

# FluBNF.app's host (scripts/macos/flubnf_host.c) follows the venv: built or
# rebuilt here, in view, after setup or a dependency refresh; quiet when it
# is current. With a host the console runs under it, so this window too is
# FluBNF in the Dock, and Keep in Dock pins FluBNF.app. Without one (no
# Command Line Tools, a failed build) the console runs as before.
HOST=""
if [ -z "$BUSY" ] && [ "$(uname -s)" = Darwin ] \
   && [ -f scripts/macos/build_app_host.sh ]; then
  /bin/bash scripts/macos/build_app_host.sh && HOST="$PWD/FluBNF.app/Contents/MacOS/FluBNF"
fi

[ -n "$BUSY" ] \
  || echo "FluBNF console starting. A window (or browser tab) will open. Ctrl-C here to stop."

# The console under FluBNF.app's host, started here in view. A start that
# fails under the host gets one run without it. 130, 137 and 143 are Ctrl-C
# and a takeover by a newer launch, not failures.
run_here() {
  T0=$SECONDS
  "$HOST" "$PWD/.venv/bin/flubnf" app
  STATUS=$?
  case "$STATUS" in
    0|130|137|143) ;;
    *)
      if [ $((SECONDS - T0)) -lt 30 ]; then
        echo "· the console stopped at startup under FluBNF.app's host (code $STATUS);"
        echo "  starting it without the host"
        .venv/bin/flubnf app
        STATUS=$?
      fi
      ;;
  esac
}

if [ -n "$HOST" ]; then
  # Through LaunchServices, as a Dock click is: a window started as this
  # shell's child is never made the active app on recent macOS (Terminal
  # keeps the focus), so it shows no hover and will not resize. The app
  # skips its own checks (ready: this file just ran them), prints here, and
  # reports a failure at startup in BOOT instead of opening another
  # Terminal; the console then starts here in view, as it did before.
  # Ready travels as --args, which a new instance (-n) always gets, and as
  # --env, which macOS may drop. BOOT starts out saying the app quit early;
  # the console empties it once its window is up (flubnf/cli.py
  # _boot_started), so an app that dies without a word (a crash, a refused
  # folder) is also started here. An app stopped on request before that (a
  # newer launch taking over, reinstall.sh) empties it too (the host's
  # SIGTERM handler), so this one stands down. Ctrl-C here stops the app
  # (its pidfile).
  BOOT="$(mktemp -t flubnf-boot.XXXXXX 2>/dev/null)" || BOOT=""
  STOPPED=""
  ORC=0
  if [ -z "$BOOT" ] || ! echo "FluBNF.app quit before the console started" > "$BOOT"; then
    echo "· no status file for FluBNF.app; starting the console here"
    forget_reopen
    run_here
  else
    # The engine travels too, so a choice made only in this shell reaches
    # the console; a record in .flubnf.env still wins (flubnf-launch sources
    # it after).
    OUT=(--env "FLUBNF_BOOT_STATUS=$BOOT" --env "FLUBNF_ENGINE=$ROUTE")
    TTY_NOW="$(tty 2>/dev/null)" || TTY_NOW=""
    case "$TTY_NOW" in /dev/*) OUT+=(--stdout "$TTY_NOW" --stderr "$TTY_NOW") ;; esac
    trap 'STOPPED=1; [ -f app/state/app.pid ] && kill -TERM "$(cat app/state/app.pid)" 2>/dev/null' INT
    open -W -n -a "$PWD/FluBNF.app" --env FLUBNF_LAUNCH=ready "${OUT[@]}" \
      --args --ready "$BOOT"
    ORC=$?
    trap - INT
    if [ -n "$STOPPED" ]; then
      STATUS=130
    elif [ "$ORC" -ne 0 ]; then
      # an older macOS without open --env, or LaunchServices refused
      echo "· macOS did not open FluBNF.app (code $ORC); starting the console here"
      forget_reopen
      run_here
    elif [ -s "$BOOT" ]; then
      echo "· $(head -1 "$BOOT"); starting it here to show why"
      run_here
    else
      STATUS=0
    fi
  fi
  [ -z "$BOOT" ] || rm -f "$BOOT"
else
  # Also with a run going, whatever the platform: Ctrl-C through
  # FluBNF.app stops the console app.pid names, which is that run's; here
  # it reaches only this start.
  forget_reopen
  .venv/bin/flubnf app
  STATUS=$?
fi

# Clean exit (incl. Ctrl-C): close only this tty's Terminal window, after the
# shell exits (no "process still running" prompt). On error, keep it open.
case "$STATUS" in
  0|130|143)
    if [ "${TERM_PROGRAM:-}" = "Apple_Terminal" ]; then
      THIS_TTY=$(tty)
      ( sleep 0.3; osascript -e "tell application \"Terminal\" to close (every window whose selected tab's tty is \"$THIS_TTY\") saving no" ) >/dev/null 2>&1 &
    fi
    ;;
  *)
    echo
    echo "FluBNF exited with an error (code $STATUS). Press enter to close."
    read -r
    ;;
esac
exit "$STATUS"
