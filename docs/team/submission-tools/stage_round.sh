#!/usr/bin/env bash
# Pick, stage and check both models on one field, from one settings file, so a later
# refresh repeats the first staging exactly and only the field differs.
# Usage: bash stage_round.sh <settings.env> <field_dir> <out_dir>
# settings.env sets: TOOLS DEVTREE HUB TRUTH ROUND LEAD MARGIN
#   O_RUNS O_BASES O_ALLOW O_OUT O_ADD  G_RUNS G_BASES G_ALLOW G_OUT G_ADD
# (runs as "label=file.csv:phase_check.txt ..."; empty O_ADD / G_ADD / *_ALLOW are fine)
set -euo pipefail
source "$1"; F=$2; D=$3; py="python3 -I"; [ -x /usr/bin/python3 ] && py="/usr/bin/python3 -I"
rm -rf "$D"; mkdir -p "$D"
one() { # model-letter model-id runs bases allow out add
  local d=$D/$1; mkdir -p "$d"
  $py "$TOOLS/mix.py" "$F" "$LEAD" "$TRUTH" "$d/pick.csv" ${5:+--allow $5} --margin "$MARGIN" --bases "$4" $3 </dev/null >"$d/pick.txt"
  $py "$TOOLS/plan_stage.py" "$F" "$LEAD" "$d/pick.csv" "$d/pick.txt" "$2" "$d" --out "$6" ${7:+--add $7} </dev/null >"$d/plan.txt" 2>&1
  $py "$TOOLS/round_check.py" "$DEVTREE" "$HUB" "$TRUTH" "$d/$2/$ROUND-$2.csv" </dev/null >"$d/check.txt" 2>&1
  echo "sha256 $(sha256sum "$d/$2/$ROUND-$2.csv" | cut -d" " -f1)" >>"$d/check.txt"
}
one O NAU_PyBNF-OracleSIHRS "$O_RUNS" "$O_BASES" "$O_ALLOW" "$O_OUT" "$O_ADD" &
a=$!; one G NAU_PyBNF-GroundHogCGR "$G_RUNS" "$G_BASES" "$G_ALLOW" "$G_OUT" "$G_ADD" & b=$!
wait $a; wait $b
$py "$TOOLS/member_table.py" "$TRUTH" "$F" "$D"/O/NAU*/"$ROUND"-*.csv "$D"/G/NAU*/"$ROUND"-*.csv "$LEAD" </dev/null >"$D/member_table.txt" 2>&1
sha256sum "$D"/[OG]/NAU*/"$ROUND"-*.csv | awk '{n=split($2,p,"/"); print substr($1,1,16), p[n]}'
