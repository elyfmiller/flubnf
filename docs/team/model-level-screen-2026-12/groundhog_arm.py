"""The level screen's Groundhog replays (PREREG.txt): the base screen's
run_arm.py (docs/team/model-groundhog-base-screen-2026-12/run_arm.py),
unchanged, with this screen's arms in place of its own.

    groundhog_arm.py <arm> <R|N> <out_root> [--seasons s1,s2]

R: every vintage of 2023-24, 2024-25 and 2025-26 at hub 3a83d410, scored by
app.core.groundhog.score_week; N: round 2026-12-05 (as-of 2026-11-28) at
cdcepi main 9224a267, not scored. Output as run_arm.py writes it:
<out_root>/<data>/<arm>/<season>/forecasts.json.gz, cells.csv.gz,
coverage.csv.gz, meta.json.
"""
import importlib.util
from pathlib import Path

BASE = (Path(__file__).resolve().parents[1] / "model-groundhog-base-screen-2026-12"
        / "run_arm.py")
ARMS = {
    "G": {},
    "L05": {"groundhog.stage_sd": 0.5},
    "L1": {"groundhog.stage_sd": 1.0},
    "LB05": {"groundhog.stage_sd": 0.5, "groundhog.stage_side": "below"},
    "LB1": {"groundhog.stage_sd": 1.0, "groundhog.stage_side": "below"},
}

_spec = importlib.util.spec_from_file_location("base_run_arm", BASE)
run_arm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_arm)
run_arm.ARMS = ARMS

if __name__ == "__main__":
    run_arm.main()
