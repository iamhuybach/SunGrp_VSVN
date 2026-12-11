# Probes

Minimal, read-only probes. Each file states environment, prerequisites, output, and the decision it resolves. Results go to `../results/` without personal data; samples at most 50 rows.

| Probe | Resolves | Environment |
|---|---|---|
| `p01_v5_failed_node_children.sql` | V5: how NB_00 treats children of a failed node (SKIPPED row vs no row) | Fabric DEV, SQL endpoint `lh_vv_ctrl` |
| `p02_v7_gold_to_apps.md` | V7: gold -> `apps` Copy Job carries `deleted_at` and can take the new key; PostgreSQL objects that a recreate would lose | Fabric DEV Copy Job, SQL endpoint `lh_vv_gold`, PostgreSQL DEV `apps` |
| `p03_cutover_state.sql` | Runbook inputs: edges touching old/new dictionaries and affected targets, `wm_e__` / `wm_flow__` rows, runtime columns and row counts | Fabric DEV, SQL endpoints `lh_vv_ctrl`, `lh_vv_silver`, `lh_vv_gold` |
| `p04_enr_info_columns.sql` | Runtime columns of `enr.gld_enr_poi_info` (ENR cutover shape) | Fabric DEV, SQL endpoint `lh_vv_gold` |
| `p05_legacy_sector_codes.sql` | AD-9 (D-07), before S4a: legacy `business_sector` values against the dictionary `business_sector_code` set (stop if any is outside), and the match rate of legacy `business_category` against `enum_label` | Fabric DEV, SQL endpoint `lh_vv_gold` (cross-database read of `lh_vv_silver`) |
| `r00_baseline.py` | Runtime baseline B1-B3 before `amcutpy` (DDL, counts, Delta versions), plus pre-checks: no `_bak_20261210`, flow locks free, edges PRE, dictionary `is_category` live | Fabric DEV, PySpark cell; PostgreSQL DEV counts in the trailing comment |
| `r02_enr_checks.py` | Runtime R1-R7 after ENR_15M force run (S3), plus latest run status of the 4 ENR nodes; SQL copied from `runtime-runbook.md` | Fabric DEV, PySpark cell |
| `r02b_partner_place.py` | Deep-dive R2: reconcile partner counts (node metrics vs R2b), fallback by sector and cause (path/group/value, JSON key names only), values missing from dictionary, outside-sector paths, i18n without live svc | Fabric DEV, PySpark cell |
| `r02c_place_type_issues.py` | Worklist of source records causing place-type fallback: partner per business_service_id (issues P1-P9 with hint), Google aggregated by unmapped primary_type/types. Full lists via display() only (not stored); only the summary goes to evidence | Fabric DEV, PySpark cell |
| `r03_gold_checks.py` | Runtime R8-R9 after GLD_30M/GLD_1H, plus latest gold node runs and row counts by load_origin; SQL copied from `runtime-runbook.md` | Fabric DEV, PySpark cell |
| `p05b_legacy_other.sql` | AD-9 follow-up: LEGACY_INIT rows with business_sector 'other' — labels by source, match against other sectors' dictionary categories, summary; (4) sample is view-only | Fabric DEV, SQL endpoint lh_vv_gold (T-SQL) |
| `r04a_legacy_gold_gap.py` | D-12 evidence before merging the two legacy notebooks: sizes/versions of legacy tables in dev and prd_batch, legacy/new poi_id overlap and conflicts between the two sources, ops map rows by source and drift, gld_srv_* LEGACY_INIT and gld_init_* rows by source membership (soft-delete sizing); counts only | Fabric DEV, PySpark cell |
| `p06_media_claimed_deleted.sql` | GATE-201 residual: LEGACY_INIT media rows currently soft-deleted (possibly pipeline-deleted rows claimed by the pre-D-12 notebook); expect 0 before the first D-12 RUN | Fabric DEV, SQL endpoint lh_vv_gold (T-SQL) |
| `p07_d12_stale_breakdown.py` | D-12 before RUN 10.2: classify rows PLAN 10.2 would soft-delete (review, media, multi_lang) or hard-delete (map) by key and poi membership in the pinned dev/prd sources; expected: dev-only keys of POIs that prd wins; counts only | Fabric DEV, PySpark cell |
| `r10_s4_checks.py` | Step 11 before STOP S4, one cell: R10 (legacy amenity rows, key collision with node rows, AD-9 code distribution), idempotency re-RUN of `NB_SETUP_LEGACY_GOLD_POI` gld with the RUN 10.2 pins (expect all stages NOT_COMMITTED, 0 writes), media self-heal check (soft-deleted LEGACY_INIT media whose key is live in `slv_poi_media_info`; if > 0 the user forces the gold media node by hand) | Fabric DEV, PySpark cell (runs the legacy notebook via `notebookutils` with `useRootDefaultLakehouse`) |
| `c01_cleanup_fabric.py` | Runbook 10.0 cleanup: delete Fabric item `NB_SETUP_GLD_INIT_LEGACY_POI` after checking the merged notebook exists; idempotent | Fabric DEV, PySpark cell |
