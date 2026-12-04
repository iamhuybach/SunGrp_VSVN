# Request

## User outcome

No 3rd-party child row in silver L1 and no live pipeline row in gold/serving belongs to a POI that `lh_vv_silver.dbo.slv_3p_poi` does not hold, and operators have a documented rule that prevents this gap from recurring.

## Background (evidence already collected in Fabric DEV, 2026-12-04)

Probes were run by the user during diagnosis. Main must save them under `evidence/probes/` and their results under `evidence/results/` before triage closes.

- `slv_3p_poi` and `slv_3p_poi_address` were recreated on 2026-10-19 15:30 UTC (Delta version 0 = `CREATE TABLE`). `slv_3p_poi_contact`, `_price`, `_opening_hours`, `_rating`, `_amenity`, `_review`, `_media` kept rows written 2026-10-13 .. 2026-10-19 15:06 UTC.
- Orphan child POIs (child `poi_id` not in `slv_3p_poi`): address 0; contact, price, opening_hours, rating, amenity 271 each (same 271 `poi_id`); review 1; media 1. `_crawled_at` 2026-10-09 06:50 .. 2026-10-15 03:36.
- All 271 orphan `_event_id` values are absent from `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` (bucket `event_not_in_bronze` = 271). No orphan `poi_id` is derivable from current bronze with the current `HASH_MD5_UUID` formula. No orphan has `ctrl_cdc_state` for `slv_3p_poi`. No extract run failed; `slv_3p_poi` history has only MERGE.
- Cause: 3P extract MERGE never deletes (`NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV`, `build_merge_sql`), the parent was recreated without its children, and the old raw was replaced, so the 2026-10-30 full reload could not regenerate those keys.
- Downstream:
  - `gld_srv_poi_info`: 4 orphan `poi_id` live, all `load_origin = LEGACY_INIT` (created 2026-11-26 08:59:36). Expected by decision D-04 of `20261119-legacy-gold-poi-init`. Not a defect.
  - `gld_srv_poi_review`: the same 4 POIs are `LEGACY_INIT` (expected). POI `55b1a432-428e-a792-b9c2-f85147b7fa72` has 5 live reviews with `load_origin` NULL, created 2026-11-04, while it is absent from `slv_3p_poi`, `slv_poi_entity_non_enrich`, and `gld_srv_poi_info`.
  - `slv_poi_media_info`: 1 orphan POI live (created 2026-10-26).
  - `slv_poi_amenity`, `gld_enr_poi_info`, `gld_enr_poi_review`: 0.

## Scope

### In scope

1. **Gate downstream reads (P2).** `NB_GLD_SRV_POI_REVIEW` reads `slv_3p_poi_review` directly; `NB_SLV_POI_MEDIA_INFO` reads `slv_3p_poi_media` directly (google branch). Neither checks the parent POI. Change them so a 3P review or media row reaches the target only when its `poi_id` exists in the live parent set. The Architect chooses the parent (`slv_3p_poi` or `slv_poi_entity_non_enrich`) and the mechanism. Adding a node input requires a matching edge in `ctrl_mng_pipeline_config` (`run_node` rejects a mismatch), so the edge seed in `NB_SETUP_INITIAL_DDL` and any DEV config row are in scope. After the next RECOMPUTE, rows of POI `55b1a432-…` must be soft-deleted by the existing MERGE; rows with `load_origin = LEGACY_INIT` must stay untouched.
2. **Clean silver L1 orphans (P3).** Delete the orphan rows (271 POIs in contact, price, opening_hours, rating, amenity; 1 POI in review and media) from `lh_vv_silver.dbo.slv_3p_poi_*`, with a pre-delete backup via Delta version and a rollback (`RESTORE` or re-insert from the version). The Architect decides whether the matching `ctrl_cdc_state` rows (`src_tbl = brz_3rd_crawler_poi_stream`) are deleted too. The orphan set is computed at run time by anti-join to `slv_3p_poi` and asserted against the expected counts above; it is never hard-coded. Delivered as a runtime runbook step that the user runs in Fabric DEV.
3. **Prevent recurrence (docs).** Add an operator rule to `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md` §10 and the matching section of `docs/context/03_OPERATOR_GUIDE.md`: when any `slv_3p_poi*` table is recreated or wiped, wipe all 9 active `slv_3p_poi*` tables and their `ctrl_cdc_state` rows together, then run the extract with `full_reload = True`. Include the orphan check query as a post-run verification.

### Out of scope

- Changing the 3P extract MERGE to delete, or adding a delete branch to `build_merge_sql`.
- Touching any gold row with `load_origin = LEGACY_INIT`, or the D-04 rule itself.
- Direct DELETE on gold or PostgreSQL `apps.srv_poi_*`. Gold converges through the existing soft-delete MERGE.
- Partner (`slv_pn_*`) tables, `notebooks_lgc/`, and the legacy init tasks.
- Commit, push, or merge.

## Acceptance criteria

- `decision.md` records the chosen parent set and mechanism for item 1, and the `ctrl_cdc_state` decision for item 2.
- Code, edge seed, contract tests (`tests/test_poi_media_amenity_contract.py` and the review contract tests, or a new test), and both context docs match the decision.
- `python scripts/vv.py verify <task-id>` passes.
- `runtime-runbook.md` (Vietnamese) contains: pre-checks with expected counts, backup version capture, the delete, post-checks (orphan query = 0 for all 7 child tables; `slv_3p_poi` count unchanged), the downstream RECOMPUTE, post-checks (live non-`LEGACY_INIT` review and media rows of orphan POIs = 0; `LEGACY_INIT` counts unchanged), the PostgreSQL serving effect, rollback, and forward recovery.
- The user records the Fabric DEV results in the runbook before `gates.runtime` is set.

## Constraints

- One task for all three items. Item 2 is destructive: no DELETE runs without the runbook and the user's explicit step.
- Never infer counts; use the evidence above or a new probe.
- Samples at most 50 rows. `poi_id` / `review_id` UUIDs only, no personal data (no author names or review text).
- Main model Grok 4.7 Medium unless an approved `exceptions` entry says otherwise.

## Classification rationale

- Complexity signals: `cross_state_impact` (silver L1 → silver L2/gold → PostgreSQL sync), `idempotency` (delete and RECOMPUTE reruns), `design_tradeoffs` (parent set and edge choice), `runtime_proof_required`. Not `data_model_change`: no table, column, grain, or key changes.
- Risk: high. Destructive delete on silver plus orchestration edge change; proof is runtime-only. Rollback is bounded by Delta versions.
- Architecture: required, because pipeline edges change and more than one viable gating mechanism exists.
- Evidence: collected (see Background); Main persists it before architecture.
- Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer` (MERGE soft-delete convergence, `ctrl_cdc_state`), `fabric-pipeline-reviewer` (edge/DAG change), then `risk-gate`.
