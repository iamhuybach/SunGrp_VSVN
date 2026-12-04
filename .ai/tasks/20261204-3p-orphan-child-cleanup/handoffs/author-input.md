# Author input

User acceptance, verbatim: `runtime-runbook.md` (Vietnamese) contains: pre-checks with expected counts, backup version capture, the delete, post-checks (orphan query = 0 for all 7 child tables; `slv_3p_poi` count unchanged), the downstream RECOMPUTE, post-checks (live non-`LEGACY_INIT` review and media rows of orphan POIs = 0; `LEGACY_INIT` counts unchanged), the PostgreSQL serving effect, rollback, and forward recovery. The user records Fabric DEV results in the runbook before `gates.runtime` is set.

Read:
- `.ai/tasks/20261204-3p-orphan-child-cleanup/architecture.md` §15, §16, §18 (SQL). Do not invent steps beyond those.
- `decision.md` D-01..D-05.
- Evidence results dated 2026-12-04 under `evidence/results/`. Expected counts only from that evidence.
- Parameter cells: `notebooks/NB_00_ORCHES_SLV_TO_GLD.ipynb`, `notebooks/NB_00_ORCHES_SLV_TO_ENR.ipynb`, `notebooks/NB_GLD_SRV_POI_REVIEW.ipynb` (`srvrvparam`), `notebooks/NB_SLV_POI_MEDIA_INFO.ipynb` (`slvmediaparam`).
- `docs/context/CTRL_TABLES_CONTEXT.md` §8 for `ctrl_cdc_state` columns. `docs/context/03_OPERATOR_GUIDE.md` §1.2 for `wm_flow__` locks.

This run deletes orphan silver L1 rows by anti-join. It does not wipe all 9 `slv_3p_poi*` tables. The wipe-all rule in the extract doc is out of this run.

Environment: Fabric DEV only. No commit, push, or claim that a step already ran. Samples ≤ 50 rows. `poi_id` / `review_id` UUIDs only. No author names or review text.

Orphan set is computed at run time and asserted against evidence: address 0; contact, price, opening_hours, rating, amenity 271 each (same 271); review 1; media 1. Never hard-code the set. `slv_3p_poi` count must stay unchanged. `load_origin = LEGACY_INIT` stays. Leak POI `55b1a432-428e-a792-b9c2-f85147b7fa72` has 5 live reviews with `load_origin` NULL. Info has 4 live `LEGACY_INIT` orphan POIs.

State rollback: delete only `src_tbl = 'brz_3rd_crawler_poi_stream'` rows for the orphan keys, then re-insert from the captured version. Never `RESTORE` `ctrl_cdc_state`. Compare the restored rows with `EXCEPT ALL` both ways on every column. Pause `PL_VV_TRANS_SLV_TO_GLD_30M` and require its flow lock free before the config insert and before the delete.
