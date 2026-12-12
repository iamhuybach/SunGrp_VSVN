# Resume

## Status
`user_decision`. Architecture PASS, `vv.py verify` PASS (585 tests). Review 2/2 ended `FIX_REQUIRED`; the user approved round 3 directly on 2026-12-13. Committed 2026-12-13 on user request, not deployed; nothing has run on Fabric.

## Done this session
- `NB_GLD_SRV_POI_INFO` keeps `is_active = false`; `actkeeppy` backfill cell in `NB_CREATE_DDL`; tests, mapping, Vietnamese runbook.
- GATE-001: NULL gap found in round 2 is fixed and tested, not re-reviewed. GATE-002: needs F16 runtime numbers.

## Next action
1. Round 3 approved (`review_plan.extra_round_approved_on`). Do not run it before step 2 evidence: GATE-002 needs F16 numbers.
2. Legacy RUN 7.2/7.3 done and checked (2026-12-13); pins and 3983 are in the runbook. Deploy on user request, runbook steps 1-3 (read-only on gold). Then round 3 with that evidence.
3. Round 3 PASS: runbook step 4 onward. Then report to D-13.

Baseline K-HIST/K-DUR done 2026-12-13 before deploy (`evidence/results/r02_baseline.json`): info version 4, no node run after RUN 7.2, flags LEGACY false 2609, true 35250, NODE true 22360; earlier node runs took 94-187 s. p11 not rerun: versions equal those of `r09_checks_gld.json`.

## Read next
- `runtime-runbook.md`; `decision.md` `## Xử lý findings`; `reviews/round-2.md`.

## Waiting on
- User: push, deploy, and runbook steps 1-3 results.
