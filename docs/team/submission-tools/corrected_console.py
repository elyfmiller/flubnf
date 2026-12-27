"""Test only: open a second FluBNF console on a copy of the hub's admissions file
whose newest four weeks are raised by the usual later revision.

One factor per week, the same in every location. The factors come from this
season's hub releases (how much each week was raised one, two, three and four
weeks after its first report), read on 2026-12-23. These are estimates, not
reported counts. The hub folder and the normal console's records are not touched.

Quit FluBNF first, and keep it closed until the run is done: the two windows share
one process record, and opening either one closes the other with any fit in it.

  ~/GitHub/flubnf/.venv/bin/python corrected_console.py          build and open
  ~/GitHub/flubnf/.venv/bin/python corrected_console.py --build  build only"""
import csv, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path

FACTOR = {"2026-12-19": 1.117, "2026-12-12": 1.031, "2026-12-05": 1.017, "2026-11-28": 1.010}
SHA = "93a90095966c8d8123abcb3202bc94724ab3b1a9494d11e63ca95a4368c74478"
OUT = Path.home() / "FluBNF-corrected"
NAME = "target-hospital-admissions.csv"

def find(names, inside):
    for n in names:
        p = Path(n).expanduser()
        if (p / inside).exists(): return p
    sys.exit("Not found: " + " or ".join(names))

def recorded(app, name):
    """A path the setup scripts recorded in the app's .flubnf.env ("" when none)."""
    r = subprocess.run(["bash", "-c", '[ -f .flubnf.env ] && . ./.flubnf.env >/dev/null 2>&1; printf %s "${!1}"', "x", name], cwd=app, capture_output=True, text=True)
    return r.stdout.strip()

app = find([os.environ.get("FLUBNF_DIR") or "~/GitHub/flubnf", "~/Documents/GitHub/flubnf"], "app/core/runs.py")
hub = find([recorded(app, "FLUBNF_HUB") or "~/GitHub/FluSight-forecast-hub", "~/Documents/GitHub/FluSight-forecast-hub"], "target-data/" + NAME)
src = hub / "target-data" / NAME
got = hashlib.sha256(src.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
if got != SHA: sys.exit(f"Stopped: {src} is not the hub's 12-23 file (12-19 newest). Nothing was written.")

def open_console(app):
    """The pid of a FluBNF window open on this copy (starting another would close it), else 0."""
    try: pid = int((app / "app/state/app.pid").read_text())
    except (OSError, ValueError): return 0
    c = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout
    return pid if "flubnf" in c.lower() else 0

if "--build" not in sys.argv and open_console(app):
    sys.exit("Stopped: FluBNF is open. Quit it, then run this again. Do not open FluBNF until this run is done.")

new = OUT / "hub"
if new.exists(): shutil.rmtree(new)
(new / "target-data").mkdir(parents=True)
for d in ("auxiliary-data", "hub-config", "model-output"):
    if (hub / d).exists(): (new / d).symlink_to(hub / d, target_is_directory=True)
rows = list(csv.reader(open(src, newline="", encoding="utf-8")))
h = rows[0]; iv, idt, il = h.index("value"), h.index("date"), h.index("location"); ir = h.index("weekly_rate") if "weekly_rate" in h else None
n = 0
for r in rows[1:]:
    f = FACTOR.get(r[idt][:10])
    if not f or r[iv] in ("", "NA"): continue
    r[iv] = str(int(float(r[iv]) * f + 0.5)); n += 1
    if ir is not None and r[ir] not in ("", "NA"): r[ir] = repr(float(r[ir]) * f)
    if r[il] == "US": print("US", r[idt], r[iv])
with open(new / "target-data" / NAME, "w", newline="", encoding="utf-8") as o: csv.writer(o, lineterminator="\n").writerows(rows)
(OUT / "README.txt").write_text("ESTIMATES, NOT REPORTED DATA. A test copy of the hub's admissions file with the newest four weeks raised by the usual later revision.\nSafe to delete.\n")
print(n, "values raised in", new)
if "--build" in sys.argv: sys.exit()
state = OUT / "state"; state.mkdir(exist_ok=True)
if not (state / "last_form.json").exists():      # the form opens on this round's Oracle settings
    (state / "last_form.json").write_text(json.dumps({"engine": "pf", "locations": ["all", "US (national)"], "members": 2,
        "replicates": "3", "particles": "10000", "weeks_to_drop": "0", "weeks_to_nowcast": 0, "drop_same_day": 0, "knobs": {
        "pf.seed_denominator": "season_total_early", "oracle.w": "0.25", "oracle.narrow": "0.7", "oracle.stage_sd": "0.5",
        "output.tail_cap": "10", "output.tail_mode": "shrink", "output.tail_level": "larger"}}, indent=1))
go = """[ -f .flubnf.env ] && . ./.flubnf.env
export FLUBNF_HUB="$1" FLUBNF_STATE_DIR="$2" FLUBNF_UPDATE=off PATH="$PWD/.venv/bin:$PATH:/opt/homebrew/bin:/usr/local/bin"
exec .venv/bin/flubnf app --port 8730"""
sys.exit(subprocess.call(["bash", "-c", go, "x", str(new), str(state)], cwd=app))
