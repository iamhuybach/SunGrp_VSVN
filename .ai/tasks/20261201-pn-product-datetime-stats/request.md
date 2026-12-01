# Request

Source handoff: `.ai/tasks/20261201-product-sale-datetime-parse/handoffs/cancel.md` (read in place; not copied).

## User outcome

`PL_VV_TRANS_SLV_TO_GLD_30M`, through `NB_00_ORCHES_SLV_TO_GLD`, passes node `NB_SLV_PN_PRODUCT_SALE` (`lh_vv_silver.dbo.slv_pn_product_sale`) so `NB_GLD_SRV_PRODUCT_OFFER` refreshes gold product offer. Session policy is `EXCEPTION`; `spark.sql.legacy.timeParserPolicy` is never set.

Failure (Fabric DEV, exec `4a3d81dd-083c-45ce-be78-03a35307dda8`): `SparkUpgradeException INCONSISTENT_BEHAVIOR_CROSS_VERSION.PARSE_DATETIME_BY_NEW_PARSER`, `Fail to parse '58774-09-09 16:50:00.000000'` (also `58774-09-10 07:16:40.000000`). Business reason: the 30-minute silver-to-gold job cannot get past product sale, so gold product offer is stale.

Both schedules `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` and `PL_VV_TRANS_SLV_TO_GLD_30M` are off and stay off until the runbook fixes the registry and lib order.

## Scope

### In scope

`lh_vv_silver.dbo`, columns `src_created_at` and `src_updated_at` only:
`slv_pn_product_posts`, `slv_pn_products`, `slv_pn_product_variants`, `slv_pn_product_business_service_relation`, `slv_pn_product_attributes`, `slv_pn_product_attribute_values`, `slv_pn_product_translations`, `slv_pn_product_attribute_translations`, `slv_pn_product_variant_translations`.
Domains: lib extract, lib transform/gold, ctrl, pipeline.

### Out of scope

hotel, `validity_from`, `validity_to`, `product_post_translations`, `product_attribute_value_translations`. Token `hotel_rate_plans.valid_to = 253402214400` is a valid `9999-12-31 00:00:00 UTC`: no clamp, no divide by 1000.

## Acceptance criteria

1. One session under policy `EXCEPTION` reads the nine silver tables with `SELECT *`, `MIN/MAX` on `src_created_at` and `src_updated_at`, and `limit(1).count()` without `PARSE_DATETIME_BY_NEW_PARSER`.
2. `NB_SLV_PN_PRODUCT_SALE` ends SUCCESS in `PL_VV_TRANS_SLV_TO_GLD_30M` with no `timeParserPolicy` change and no swallowed parse error.
3. Git and Fabric DEV carry the same `convert_rule` for the 18 `ctrl_cfg_schema_registry` rows of the nine tables. DEV extract lib matches that rule. The restore order is in `runtime-runbook.md` before schedules are re-enabled.
4. State of posts (written to version 8) and products (marker `253402300799` written, post-check stopped) is handled deliberately. The seven unwritten tables are not overwritten outside an approved design.

## Constraints

- Proven, not re-investigated: `EPOCH_S_TS` calls `timestamp_seconds` on 13-digit tokens, milliseconds become year ~58774 and enter Delta stats. Direct Parquet read works; `SELECT *`, `MIN/MAX`, `limit(1).count()` throw. `NodeContext.is_empty` uses `limit(1).count()`. Rewriting data and json stats clean does not remove the 58774 string while `delta.stats.extended.collect` and `delta.stats.extended.inject` are both true. Sidecar `_delta_log/_stats` not yet read byte-wise.
- No `timeParserPolicy` LEGACY/CORRECTED. No edit to `NB_SLV_PN_PRODUCT_SALE` or `NB_LIB_TRANSFORM_SLV_GLD` to swallow parse errors. No VACUUM of the nine tables. No RESTORE of products merely because post-check said bad. No Run all `NB_CREATE_DDL`. No delete of `_stats`, no disabling extended inject without a new decision. No whole-column `EPOCH_MS_TS`; no millisecond rule in `EPOCH_FN`. Do not re-enable the two schedules.
- `NB_GLD_SRV_PRODUCT_OFFER` SUCCESS is not proof silver is readable under `EXCEPTION`. `spark.conf.get(key, None)` may throw `SQL_CONF_NOT_FOUND`. `DESCRIBE HISTORY` must not `collect()` the full history. Check `lock_exec_id` of `wm_transform_partner_raw_data` before any write.
- Git HEAD (`09babe3`) rule is `EPOCH_S_TS`. DEV drift: 18 registry rows (`partner_raw_data` to silver) use `EPOCH_AUTO_TS`; DEV lib may still be the pre-revert deploy. Syncing the old lib while registry is `EPOCH_AUTO_TS` would break extract.
- Old decision D-4 (marker 9999) is not a decision of this task until the user re-confirms it.
- Model: Main is `claude-sonnet-5-5` / medium under exception `EX-MAIN` (user approved 2026-12-01).

## Classification rationale

- Complexity: high. Signals `data_evidence_required`, `runtime_proof_required`, `stateful_logic`, `partial_failure`, `cross_state_impact`, taken from the handoff. `data_model_change` not set: no table, column, grain, or key change is proposed. No `model-design.md` needed; revisit if architecture changes that.
- Risk: high. Partially rewritten Delta tables (2 of 9), ctrl registry drift between git and DEV, lib/registry ordering, runtime-only proof. Fast lane does not apply.
- Architecture: required. Registry/lib restore order, commit order across nine tables, handling of two already-written tables, watermark/lock behavior, stats sidecar strategy.
- Evidence: required. Sidecar `_delta_log/_stats` content is unread; current DEV registry/lib state and table states must be measured, not inferred.
- Runtime proof: required (Fabric DEV, pipeline run under `EXCEPTION`).
- Reviewer routing: `state-correctness-reviewer` (partial-failure, lock, restore order), `spark-runtime-reviewer` (Delta stats, notebook behavior), `sql-data-reviewer` (rule SQL, registry rows, MERGE/rewrite statements), plus `risk-gate` (high risk). `fabric-pipeline-reviewer` is not routed unless architecture edits pipeline JSON.
