# Resume

## Status
`waiting_runtime`. Gates: local_verification pass; specialist_review and risk_gate pass (round 4, Fable, EX-REVIEW); runtime pending. RTF-001 (runtime fix `map_src` lineage) accepted-risk by user.

## Done (runtime)
- Steps 1-9: S2 (D-08 pause), r00, `amcutpy`, init DDL, ENR (S3 approved), GLD_30M/1H (r03), P05 + D-11 + 9.1 (S4a approved).
- Step 10: 10.0 deploy merged notebook; 10.0b p06 = 0/0; PLAN 10.1 and 10.2 (`lgp-24aa39bf…`); p07 explains 10.2 soft deletes (prd wins, D-12); RUN 10.1 `gil-03fc1988…` SUCCESS (info v3->v4 updated 26798, amenity v0->v1 inserted 94002).

- RUN 10.2 `lgp-1b6316bd…`, R10 + idempotency + media heal PASS (`r10_s4_checks.py`), Fabric item already absent. S4 APPROVED 2026-12-11.

## Next action
1. Close this task: no runtime step is left (steps 1-11 and S4 PASS; step 14 moved to D-13 by D-15). Set the runtime gate from the recorded results, remove EX-REVIEW from `task-state.yaml` before any Codex run-gate, run `python scripts/vv.py closeout 20261210-amenity-consumer-cutover`, then `vv.py validate`.
2. Business backlog table (no new task): probe `evidence/probes/p14_amenity_unmapped_business.py`; the user runs it in Fabric and exports the display for the business team. Only counts go to the repo.

## Moved out (D-13, D-14, D-15)
- D-15: step 14 (S6 `amdictdroppy`) runs in the D-13 task after its Phase B and schedule step.
- D-13: label/code column contract change (multi_lang labels, info `business_category` = code, amenity renames) -> new task, full workflow.
- D-14: runbook steps 12 (resume schedules, Copy Job) and 13 (S5 Phase B PostgreSQL) move to the D-13 task. Schedules and Copy Job stay paused until it finishes runtime. Start the D-13 task after this task's uncommitted changes are committed (same notebooks/tests).

## Backlog
P2s round 3/4 (DICT.count before lock, unpersist, current_timestamp vs batch_ts); portal dictionary gaps (café, bar & pub); empty `business_sector`; legacy `other` cleanup; multi_lang nullability drift; `architecture.md` `p_force_run` wording; `vv.py verify` should run Maven when `sql/postgres` changes; serving API amenity mapping out of date (T3/D-13).
