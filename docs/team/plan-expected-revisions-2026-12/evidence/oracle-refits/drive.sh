#!/bin/bash
# drive.sh <arm>: every season's weeks for one arm, resumable
A=$1; P=/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/corrective; cd $P/D
Y=$P/engine/flubnf/.venv/bin/python
r(){ nice -n 5 $Y run.py $A $P/D/bt_$A/$1 $1 1 2 $2 panel 2>&1 | grep -v Warning; }
r 2025-26 2025-11-29,2025-12-06,2025-12-13,2025-12-20,2025-12-27,2026-01-03,2026-01-10,2026-01-17,2026-01-24,2026-01-31,2026-02-07
r 2024-25 2024-12-07,2024-12-14,2024-12-21,2024-12-28,2025-01-04,2025-01-11,2025-01-25,2025-02-01,2025-02-08,2025-02-15,2025-02-22
r 2026-27 2026-10-31,2026-11-14,2026-11-21,2026-11-28,2026-12-05,2026-12-12,2026-12-19
echo finished $A
