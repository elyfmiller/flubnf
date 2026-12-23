# Shared brief (facts and files only)
S=/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad ; R=$S/round-2026-12-26 ; P=$R/pack
Team NAU_PyBNF submits two models to CDC FluSight: OracleSIHRS (a fitted filter blended with past-season donor growth) and GroundHogCGR
(last count times past-season growth ratios). Next round: reference date 2026-12-26, h0-h3 = weeks ending 12-26, 01-02, 01-09, 01-16.
Data through 12-19, runs tomorrow (12-24), due Monday 12-28. Scores: WIS against the hub's LATEST (revised) truth, states only, h0-h3.
US admissions, first report then latest: 11-28 17,955 / 19,519; 12-05 21,665 / 23,909; 12-12 19,727 / 21,386; 12-19 22,112 (first).
Files
- Truth now $R/truth_1223.csv ; this season's truth as released each week $P/vint/<data week>.csv ; past seasons' releases $S/wphase/vint/releases.csv.gz
  (date, location, value, T = data week) and first_reports.csv.
- NHSN counts and share of hospitals reporting, since 2023-08: $P/nhsn_all.json (current values, not as first reported); shares as first
  reported this season: $S/round-2026-12-05/, -12, -19 json files where present and $R/nhsn_1219.json.
- ED visits, share for flu (NSSP): $P/ed_1223.csv (since 2022-10), as released $P/vint_ed/ ; lab positivity $P/positivity.csv (US to 12-12).
- Every team's files this season: $S/season_field/<round>-<team>-<model>.csv|parquet ; scored cells with quantiles $R/cells.pkl
  (columns round, target, location, horizon, model, q0.01..q0.99, y, wis, over, under, disp; y is the truth of 12-23).
- This round, other teams so far: $R/field/ (few).
- Groundhog files made for this round: $R/in/<label>/ ; G0 = shipped, G1 / G05 = stage-matched donor weight 1 / 0.5, G05T20 = 0.5 with trend 0.2.
  It can be run here in seconds: /home/user/flubnf/docs/team/submission-tools/gh_run.py (docstring), FLUBNF_TREE=$S/devtree FLUBNF_HUB=$R/hub,
  python $S/venv/bin/python. To test on altered data copy $R/hub to your own folder first.
- Oracle by stage weight (O = 0, S1 = 1, S05 = 0.5): this season's replays $S/s05/fc_<round>.csv.gz ; past seasons' scored cells
  $R/bt/ocells.csv.gz, quantiles $R/bt/oq.csv.gz ; Groundhog past seasons $R/bt/gcells.csv.gz, gq.csv.gz, ghpairs.csv. asof = last data week.
Rules
- Work only in your own folder. Do not edit, move or delete anything else; no git writes, no network, no messages to anyone.
- Do not read docs/team/submission.md, $R/plan.md, $R/lane_read_1223.md, $R/review/ or another agent's folder: your value is independence.
- /usr/bin/python3 -I with sys.path.insert(0, S+"/pylib") for pandas. Use r["asof"], never r.asof. Keep each command near a minute.
- Few independent weeks exist: give n, intervals or by-season results, and say plainly when evidence is thin. No invented data.
- Write findings.md in your folder. Final reply under 450 words, answer first, numbers with n, then what would change your mind.
