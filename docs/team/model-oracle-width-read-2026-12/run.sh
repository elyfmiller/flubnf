#!/usr/bin/env bash
# The width read, from the repository root:
#   bash docs/team/model-oracle-width-read-2026-12/run.sh <hub checkout at 09c96ec8> <work dir> [python]
# Takes Submission's turn folder and tools from its branch at SUB, builds the
# data folder its README asks for, checks that its report comes out unchanged,
# then reads the narrowing knob's arms and the stage arms. Writes data/*.txt.
set -euo pipefail
HUB=$1; W=$2; PY=${3:-python}
SUB=54d2ddfe   # origin/assited_dev/bold-sagan-kfw8gg when read (2026-12-11)
HERE=docs/team/model-oracle-width-read-2026-12
[ "$(git -C "$HUB" rev-parse --short=8 HEAD)" = 09c96ec8 ] || { echo "the hub checkout is not at 09c96ec8"; exit 1; }
rm -rf "$W"; mkdir -p "$W/sub" "$W/data/hub_09c96ec8/baseline" "$W/data/ensemble"
git archive "$SUB" docs/team/submission-turn-vs-ensemble-2026-12 docs/team/submission-tools | tar -x -C "$W/sub"
TURN="$W/sub/docs/team/submission-turn-vs-ensemble-2026-12"
cp "$HUB/target-data/target-hospital-admissions.csv" "$W/data/hub_09c96ec8/truth.csv"
cp "$HUB"/model-output/FluSight-baseline/*.csv "$W/data/hub_09c96ec8/baseline/"
cp "$HUB"/model-output/FluSight-ensemble/*.csv "$W/data/ensemble/"
cp -r "$W/data" "$W/data-stage"
cp docs/team/model-oracle-weight-screen-2026-11/data/quantiles.csv.gz "$W/data/oracle-quantiles.csv.gz"
"$PY" -I "$HERE/join_stage.py" . "$W/data-stage/oracle-quantiles.csv.gz"

# 1. the check: Submission's arms give Submission's report (numbers printed
# by a newer numpy as np.float64(...) are the same numbers)
"$PY" -I -W ignore "$HERE/width_read.py" "$TURN" "$W/data" "$W/check" \
  '{"L": "w0.25-k0.7", "W05": "w0.5-k0.8", "F": "F"}' > "$W/check.txt"
sed -n '1,/^THE WIDTH/p' "$W/check.txt" | grep -v '^THE WIDTH' | grep -v '^$' \
  | sed -E 's/np\.float64\(([^)]*)\)/\1/g' | diff - <(grep -v '^$' "$TURN/report.txt") \
  && echo "check: Submission's report reproduced"

# 2. the narrowing knob at w 0.25 (the weight screen's stored arms)
"$PY" -I -W ignore "$HERE/width_read.py" "$TURN" "$W/data" "$W/k" \
  '{"L": "w0.25-k0.7", "K06": "w0.25-k0.6", "K08": "w0.25-k0.8", "K1": "w0.25-k1"}' > "$W/k.txt"
# 3. the stage weight (the level screen's stored arms)
"$PY" -I -W ignore "$HERE/width_read.py" "$TURN" "$W/data-stage" "$W/stage" \
  '{"L": "w0.25-k0.7", "S05": "S05", "S1": "S1", "B05": "B05", "B1": "B1"}' > "$W/stage.txt"
mkdir -p "$HERE/data"
cp "$W/k/width.txt" "$HERE/data/width-k.txt"
cp "$W/stage/width.txt" "$HERE/data/width-stage.txt"
echo "written: $HERE/data/width-k.txt, width-stage.txt"
