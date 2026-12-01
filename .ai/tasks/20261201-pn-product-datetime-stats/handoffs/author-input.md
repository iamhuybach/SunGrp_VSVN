# Author input: runtime-runbook.md (Vietnamese prose)

Task: 20261201-pn-product-datetime-stats. Review round 3 PASS (`reviews/round-3.md`). Environment: Fabric DEV only. The user runs every step; no agent runs Fabric.

## Read (anchors only)
- `architecture.md`: `## Main brief` (Order and stop points, Tests and verification), §8 Ordering, §11 Concurrency, §12 Retry, recovery and partial failure, §15 Rollout, rollback and forward recovery, §18 Verification.
- `request.md` §Acceptance criteria, §Constraints. `decision.md` ledger (D-5: U1 restore products from v7, U2 CRTAS on nine tables, U3 git to `EPOCH_AUTO_TS`).
- Files to run: `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb` (params `p_apply`, `p_tables`), probes `evidence/probes/e6_canary_nine_tables.py`, `e7_rule_agreement.py` (e7 needs `%run NB_LIB_EXTRACT_RAWDATA` in its own cell).
- Result files under `evidence/results/`: `e7_rule_agreement.txt`, `pn_ts_plan.txt`, `pn_ts_apply_pilot.txt`, `e6_pilot.txt`, `pn_ts_apply_all.txt`, `e6_after_repair.txt` (architecture lists `e6_after_repair.txt`), `pn_ts_apply_rerun.txt`, `e6_after_extract.txt`.

## Must contain, in this order
1. Preconditions: both schedules `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` and `PL_VV_TRANS_SLV_TO_GLD_30M` stay off; user commits and pushes git first (the agent never pushes); no Fabric git sync of old HEAD `09babe3`.
2. Deploy `NB_LIB_EXTRACT_RAWDATA` and `NB_SETUP_PN_PRODUCT_TS` from the new commit. Never run `NB_CREATE_DDL` or the seed cell on DEV.
3. e7 (stop if not `E7_PASS`; do not edit the registry).
4. Plan run (`p_apply = "false"`, all nine): expect nine `PLANNED`; any `BLOCKED` (including missing products v7) stops and returns to the Architect. Deadline: finish steps 5-8 before the extract in step 9, because a checkpoint at version 10 may remove old log JSON.
5. Pilot apply `p_tables = "slv_pn_product_attributes"`, then e6 in a NEW notebook session for that table (stop on `E6_FAIL`).
6. Apply all nine (`p_tables` empty, `p_apply = "true"`; order posts, products, rest; pilot skipped as `DONE`). Apply is not reentrant; never two apply sessions.
7. e6 on nine tables in a new session (`E6_PASS` required; do not run `NB_GLD_SRV_PRODUCT_OFFER` in that session).
8. Second apply: nine `DONE`, no new commit.
9. One manual `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, then e6 in a new session; record `NO_DATA` if so.
10. One manual `PL_VV_TRANS_SLV_TO_GLD_30M`; `NB_SLV_PN_PRODUCT_SALE` must be SUCCESS (offer SUCCESS is not proof). Runtime gate stop.
11. Only after user acceptance: enable FL_00, then 30M; check e4 on the first three scheduled runs; no VACUUM before acceptance.

## Failure and rollback table (from architecture §12 and §15)
Plan gate fails; CRTAS throws before commit; session dies after commit; content post-check fails; canary fails after content passes (stop all tables, run e4, return to Architect); lock held after a killed session (confirm nothing runs, then clear only `WHERE lock_exec_id = '<exec printed>'`); foreign commit (`BLOCKED`); `CastNullError` on extract; unsupported rule on extract (wrong lib deployed: redeploy git lib, do not change registry). Rollback of lib/registry: registry to `EPOCH_S_TS` first (guarded by current value), then lib, schedules off, user decision only. `RESTORE` is not the default and needs Architect confirmation for one table.

## Constraints
No `timeParserPolicy`, no VACUUM, no DROP, no RESTORE by default, no edit to `NB_SLV_PN_PRODUCT_SALE`, `NB_LIB_TRANSFORM_SLV_GLD`, pipelines. State where each result file is saved and the pass/fail line to look for. Commands, identifiers and paths stay in English.
