# Synthesis for round 2026-12-26 (lane, 2026-12-23). Sources: deep/A..D/findings.md (four independent agents), deep/lane/*.py.
## What the data say
1. 12-19 settles near 25,000 (A: 80% 24.2-26.0k; B: 90% 23.3-27.0k), above 12-05's 23,909. First report 22,112 at the lowest reporting
   share of the last four weeks. ED visits rose 21% and are at a season high.
2. The US has probably not peaked: B gives 4% to 12-05 or before, 11% 12-19, 33% 12-26, 35% 01-02, 17% later. Its h2-h3 are weak
   and its weights are judgement. No past December has a dip and a renewed rise, so there is no true analogue.
3. Most misleading first reports: IL 638 (about 1,200), MA 160 (about 310), OR 132 (about 193).
## Placement
Revisions alone: Oracle 0.727 (46/59) to 0.699 (43/59), Groundhog 0.785 (48) to 0.751 (47). With 12-19: 0.820 (43/57), 0.877 (45).
## Where the agents disagree, and the lane's test
- C: 0.5 everywhere, but use 1 if the chance of a bigger peak 2-3 weeks away is over 20-25%. B's odds put about half there. Lane test
  (stage_k.py, Dec-Feb, by weeks from the last data week to the state's own peak): 0.5 / 1 / 0 score 0.446 / 0.544 / 0.682 at the peak,
  0.885 / 0.935 / 1.093 one week before, 0.853 / 0.815 / 0.802 two before, 0.755 / 0.730 / 0.706 three before. Weighted by B's odds:
  0.788 / 0.798 / 0.857. So 0.5 stays the base; 1 is close. In the same calendar weeks of past seasons 0.5 and 1 tie.
- Groundhog: C's average of G05 and G05T20 beats G05 past (-0.017) and now (-0.039). By B's odds (gh_k.py): avg 0.757, G05 0.775, G1
  0.726, average of G1 and G05T20 0.727. Under B's simulated US paths (us_exp.py) G05 alone is best and the average costs 7.5%; in the
  lowest third of paths the average is 18% better. US medians: average 23.6 / 21.0 / 17.8 / 13.5k; NU-EMBERS (the one leading team
  in) 23.8 / 20.1 / 16.0 / 12.3k.
- D: following the leaders risks running low in a rebound (past seasons, ensemble only), not seen this season. A 1.25x ceiling: one event.
## Proposed plan
1. Thursday, Oracle: 0.5 (needed), 1 (recommended), 0 only with time to spare. Thursday's file is 0.5 in every state: few leading teams will be in.
2. Groundhog: the quantile average of G05 and G05T20 in every state (a new step, Ely must agree). Fallback G05.
3. No general shift for revisions. No made-up counts for IL, MA, OR: where the 1.5x limit cannot be judged Thursday, hold those three
   out until Monday, or keep them if within the limit of the teams then in.
4. Monday 12-28: with 5 or more leading teams in, apply the pick (0.5 or the average kept unless nearer by more than 0.05) and the 1.5x
   limit; do not let a pick move a clearly rising state (CA, AZ, OH, MI, TX) down without a look. Read CDC's Friday-type
   refresh of the counts (data.cdc.gov ua7e-t2fy; last week it held about half of the later revision) if it is out.
5. Leading-team list unchanged this round.
## After Fable's review (2026-12-23): replaces the proposed plan above
- Oracle 0.5 in every state; run 1 optional; no 0. Groundhog: average of G05 and G05T20 (GAVG; avg_runs.py), as the choice nearest the
  other teams, not a proven gain: past edge -0.005 on this season's mix of states, this season -0.031, 10 of 11 rounds.
- No pick toward the leaders on Monday (C and the review: no gain). The 1.5x limit stays, with 5 or more leading teams in, not applied
  to CA, TX, AZ, OH, MI. Needs Ely's yes, since the pick was Ely's decision of 12-16.
- Held out of the Groundhog on Thursday unless the field supports them: MA, OR, MN, WY (h3 medians 3.6x, 1.7x, 2.2x, 3.8x NU-EMBERS).
  IL stays in. Also look at FL (2.6x at h3) and HI (3.3x). One team is not a reference for the rest.
- 12-19 above 12-05 after revision: about 3 in 4, not a fact.
- The parts of the plan all lean low together: CA first report 2,658, about 3,080 settled, average 2,516 for 12-26. Look at CA by eye.
- Monday: the limit, held-out states that now pass, CDC's refreshed counts (ua7e-t2fy). Thursday's files must stand if Monday is missed.
