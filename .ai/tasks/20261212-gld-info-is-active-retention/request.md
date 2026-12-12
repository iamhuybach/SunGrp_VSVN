# Request

Source: `.ai/tasks/20261211-legacy-gold-init-reconcile/handoffs/d13-node-request.md`; D-04 and D-12 in that task's `decision.md`; D-25 in `.ai/tasks/20261211-d13-label-code-contract/decision.md`. User opened this as a new task on 2026-12-12 ("Mở task mới").

## User outcome

A POI that was inactive in the old gold stays `is_active = false` in `lh_vv_gold.dbo.gld_srv_poi_info`, including after `NB_GLD_SRV_POI_INFO` takes over its row and sets `load_origin` to NULL. The old-inactive POIs that the node already owns are corrected once.

## Scope

### In scope

1. `notebooks/NB_GLD_SRV_POI_INFO.ipynb` (cells `srvinfobuild`, `srvinfomd`): stop writing the constant `is_active = true`; keep `false`.
2. One-time, rerunnable backfill to `false` of old-inactive POIs owned by the node (`load_origin` NULL). Candidate location: new last cells in `notebooks/NB_CREATE_DDL.ipynb`. Pre-check, post-check and rollback included. Flag and contract-required technical columns only; no content column.
3. Tests (`tests/test_gld_srv_poi_contract.py`; `test_info_is_active_literal_true` pins the constant today) and `docs/context/mapping_gld_srv_poi_info.md`.
4. Vietnamese runbook: deploy node, backfill, forced node run, rerun (0 updated rows), rollback.

### Out of scope

- `is_recommended` (not measured, not assigned).
- `NB_SETUP_LEGACY_GOLD_POI`, files of tasks `20261211-legacy-gold-init-reconcile` and `20261211-d13-label-code-contract`, `services/data-serving-service`.
- A reactivation signal (see Constraints).

## Acceptance criteria

- After RUN 7.3 of the legacy task, node deploy and backfill: `info.node_old_inactive_still_true_n` = 0 (query in `.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/probes/p11_post_run_checks.py`, scope `gld`).
- The forced node run keeps every `false`, including rows it takes over from `LEGACY_INIT`; a second forced run updates 0 rows.
- Backfill rerun changes 0 rows. Rollback restores exactly the rows the backfill changed.
- `vv.py verify` PASS; no P0/P1 review finding.

## Constraints

- User rules (D-04): old-inactive means **any** old language row has `is_active = false` (NULL counts as active). Back to `true` only when a new source reports active.
- User decision 2026-12-12: no such signal exists; keep `false`, document the limit ("Giữ false, ghi giới hạn").
- Old-inactive POIs must be derived with the same source pins and source priority (prd `sgr_visitvn_prd_batch` before dev `sgr_visitvn_dev`) and the same lost-`vi_key` exclusion as `NB_SETUP_LEGACY_GOLD_POI`; view `chk_row` in `p11_post_run_checks.py` is the existing SQL form.
- Runtime hold: no node writing `gld_*` and no backfill until the legacy task reports 7.3 done and the user confirms. After 7.3, no GLD_30M run before the fixed node is deployed. Agents never run Fabric.
- Pipeline schedules and Copy Job are paused; D-13 re-enables them after this task.

## Facts already established

- `sql_merge_target` (`NB_LIB_TRANSFORM_SLV_GLD`) writes every column `build` returns on MATCHED, so retention must be decided inside `build`. `NodeContext.current_target()` returns the current target including soft-deleted rows; `NodeSpec.reads_self` documents this pattern and no node sets it today.
- `row_hash` covers `is_active`. A flag-only backfill makes the next forced run update exactly those rows once, then 0.
- MATCHED also fires when `load_origin` is not NULL, and sets it to NULL.
- Measured before RUN 7.2 (`evidence/results/r02b_media_soft_delete.json`, key `owner`): old-inactive `NODE` 1374, `LEGACY_INIT` 2608, all live, all `true`. Recount after 7.3 is required.
- `p11` counts live rows only. Soft-deleted node-owned rows were 0 at that measurement, but a soft-deleted row with `true` would be revived as `true`.
- The old node, if run after RUN 7.2, sets the flag back to `true`.

## Options for the Architect to challenge (not approved)

- A (Main's preference): `build` left-joins its own target on `poi_id` (soft-deleted rows included); current `false` stays `false`, otherwise `true`. No DDL change. Limits: `false` is permanent until a signal exists; recreating the table without a backup loses the state.
- B: a dedicated flag table in silver. More durable, but adds DDL, an edge and an owner.

## Classification rationale

- Complexity: high. The flag changes from a constant to state carried across runs, with two writers.
- Risk: high. Stateful, idempotency and ordering dependent, runtime-only proof.
- Architecture: required (state ownership changes, viable alternatives).
- Evidence: not required up front; distribution and schemas are captured by the two source tasks. The recount after 7.3 is a runtime precondition.
- Runtime proof: required (Fabric DEV).
- Reviewer routing: state-correctness, spark-runtime, sql-data, risk-gate (risk high).
