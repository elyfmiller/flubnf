"""Build the weight screen's arms for seasons whose replay weeks are stored,
while the later seasons still replay: score.py build's loop body (the same
week_arms, the same file and format), each week checked first (arms.check:
the live arm must rebuild the stored member exactly). Reads no truth.
score.py build later re-checks every week and skips the files made here.

    prebuild.py <out> <season>[,<season>...]
"""
import gzip
import json
import sys
from pathlib import Path

SCREEN = Path(__file__).resolve().parent
sys.path.insert(0, str(SCREEN))
import arms as AR  # noqa: E402
import score as SC  # noqa: E402
from app.core import retro_store as RS  # noqa: E402
from app.core.oracle import name_to_fips  # noqa: E402

out = Path(sys.argv[1])
seasons = sys.argv[2].split(",")
n2f = name_to_fips()
for season in seasons:
    for asof in SC.weeks_of(out, season):
        if not RS.week_done(out / "replay" / season, asof):
            print(f"{season} {asof}: replay week not stored yet, skipped", flush=True)
            continue
        fp = out / "arms" / season / f"{asof}.json.gz"
        if fp.is_file():
            continue
        if AR.check(out, [season], {asof}):
            sys.exit(f"{season} {asof}: the live arm does not rebuild the stored member; stopped")
        fp.parent.mkdir(parents=True, exist_ok=True)
        res = SC.week_arms(out, season, asof, n2f)
        tmp = fp.with_name(fp.name + ".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump(res, fh)
        tmp.replace(fp)
        print(f"{season} {asof}: {len(res)} arms", flush=True)
