"""The identity check: a week replayed on this screen's code at the shipped
attack rate and s0 (arm L) against the weight screen's stored member of the
same week. Exact equality lets the weight screen's replays serve as L on
the past seasons. Reads no truth.

    check.py <replay root of the check> <weight screen replay root> <asof>

Both roots are season roots (replay/<season>/). The comparison is the
weight screen's arms.same: every location and horizon, sample for sample.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model-oracle-weight-screen-2026-11"))
import arms as AR  # noqa: E402


def main(mine: Path, theirs: Path, asof: str) -> int:
    from app.core import retro_store as RS
    a = RS.read_week_samples(mine, asof)["pf"]
    b = RS.read_week_samples(theirs, asof)["pf"]
    ok, worst, n = AR.same(a, b)
    print(f"{asof}: {n} locations, {'identical' if ok else 'DIFFERS'} (max |diff| {worst:.3g})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]))
