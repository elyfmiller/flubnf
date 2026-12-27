# Independent review: Oracle rerun on corrected data (round 2026-12-26), written 2026-12-27

**Verdict: do not swap this round. The run is safe only if the normal FluBNF is closed first.**

## 1. Evidence
Both scripts reproduce the plan's numbers exactly (by peak distance 1.18 / 1.22 / 0.96 / 0.90 / 0.91 / 0.92; US odds 0.968; state mix 1.006; file 0.980). The description is too kind in four ways:
- The state mix is hand-set and skips the worst bin. With past-peak states at -1 instead of -2 it gives 1.036; the script's own "peaked" mix gives 1.06, which the plan omits. Honest range: 0.97 to 1.06.
- Peak distance is known only in hindsight; two seasons, 6-11 weeks per bin.
- "0.980 if the truth follows the leaders" is circular: moving toward the leaders always scores better against them.
- Scaling is a weak stand-in. Corrected, the US newest week goes from 0.925 of the season high to 1.016 (a new high), and last-week growth from +3.4% to +12.0%. 9 of 51 states flip to a new high. The filter will then project more growth at h1-h3 than x1.117; the stage draw moves only 0.19 sd later, the other way. This season h1-h3 full shift already scored 1.07. The Groundhog refit moved US x1.09 / 1.08 / 1.06 / 1.07 and came out worse (1.008).

## 2. Worth it?
No, for the score. Expected change for the Oracle file is about 0 to -2%, with +3 to +6% if 12-26 is at or just past the peak. Yes only as a recorded test for the Model lane, with no swap.

## 3. Swap rule: not sound
(a) and (b) pass by construction: the scaled file already gives 0.95 / 0.96 / 1.01 / 0.94 and 1, 0, 0, 2 cells. (d) is a judgement made after seeing the result. Nothing guards the shape. Replacement:
> One run, same settings, no second run. Field fixed at watch/1227_1945/ft. Swap only if all hold: (1) the record shows the data file under FluBNF-corrected and the committed run's settings; (2) state median of corrected / committed is 1.05-1.15 at h0 and no higher than 1.15 at h1-h3; (3) no state moves more than 1.3x either way; (4) hub check green. Otherwise the committed file stands. No threshold changes after the run.

## 4. Script
- **Blocker:** `app.pid` and `pf_runners.json` stay in the checkout (flubnf/cli.py:127, pf.py:1546), not the state folder. Starting the script kills an open normal FluBNF and any fit in it; opening normal FluBNF during the run kills the corrected console and its fit (`_terminate_predecessor`, cli.py:1241). The test home confirms app.pid was written in GitHub/flubnf/app/state.
- Hub clone: read only. Links are never written through; pull is refused (not a clone). Ledger, settings and archive go to ~/FluBNF-corrected/state.
- Data: correct in both steps. Real-time mode reads the live file (data.py observed_source); the Oracle step gets the same path (pipeline.py:766). Not exercised by an Oracle run here, code only. A backdated run would silently read the uncorrected archive vintage.
- Mix-up risk: the record says "live target-data through 2026-12-19", and I expect the hub's file name. Nothing on screen says corrected.
- bash 3.2: fine (`${!1}`, export, exec). The SHA gate stops on any other hub file.

## 5. Also
- CDC's refreshed counts, asked for last review, are still unread; they beat any factor.
- The flat factor ignores IL, MA, OR (x1.5-1.9).
- A swap means restaging, leave-outs and round check on Monday.
