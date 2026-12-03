#!/usr/bin/env bash
# Collect every other team's submission for one round from the FluSight hub:
# files merged on main, and files in pull requests still open (fetched as
# refs/pull/<n>/head over plain git; no GitHub API needed).
#
# Usage: bash field_fetch.sh <cdcepi_hub_clone> <round YYYY-MM-DD> <out_dir> [<first_pr_number>]
# The clone's origin must be cdcepi/FluSight-forecast-hub (a --filter=blob:none clone
# is enough). Pull requests from <first_pr_number> on are scanned (default: the last
# 60). NAU_PyBNF's own files are skipped. Re-running adds what arrived since.
set -euo pipefail
hub=$1; rnd=$2; out=$3; first=${4:-}
mkdir -p "$out"
cd "$hub"
git fetch -q origin main
prs=$(git ls-remote origin 'refs/pull/*/head' | awk -F'refs/pull/' '{split($2,a,"/"); print a[1]}' | sort -n)
[ -z "$first" ] && first=$(echo "$prs" | tail -60 | head -1)
want=$(echo "$prs" | awk -v f="$first" '$1+0>=f+0')
[ -n "$want" ] && git fetch -q origin $(for n in $want; do echo "+refs/pull/$n/head:refs/remotes/pr/$n"; done)
n_new=0
for f in $(git ls-tree -r --name-only origin/main model-output | grep "/$rnd-.*\.\(csv\|parquet\)$" | grep -v NAU_PyBNF); do
  b=$(basename "$f"); [ -f "$out/$b" ] || { git show "origin/main:$f" > "$out/$b"; n_new=$((n_new+1)); }
done
for n in $want; do
  for f in $(git diff --name-only origin/main...pr/$n 2>/dev/null | grep "model-output/.*/$rnd-.*\.\(csv\|parquet\)$" | grep -v NAU_PyBNF || true); do
    b=$(basename "$f"); git show "pr/$n:$f" > "$out/$b" 2>/dev/null && n_new=$((n_new+1)) || true
  done
done
echo "field for $rnd: $(ls "$out" | wc -l) files in $out ($n_new fetched or refreshed now)"
