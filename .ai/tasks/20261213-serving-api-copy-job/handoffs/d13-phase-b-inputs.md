# D-13 Phase B inputs (B-1, B-2, B-3)

From task `20261213-serving-api-copy-job` to `20261211-d13-label-code-contract` (STOP S3, runbook step 9). Status: **DRAFT — B-1 partial, B-2 and B-3 pending.** Do not start Phase B from this file until it says COMPLETE.

## B-1 Copy Job configuration

Evidence: `evidence/results/b1_copy_job.json` (REST `getDefinition`, redacted), read 2026-12-14.

| Item | Value | Evidence |
|---|---|---|
| Item name (Fabric DEV) | `CJ_SYNC_DATA_TO_SERVING_DB` (id `99d8c90e-419a-4e35-a40b-bc0de201fa2d`). Other Copy Jobs in the workspace do not write `apps.srv_poi_info/multi_lang/amenity` (`cj_sync_poi_data_to_serving_db` writes `public.*_demo_cj`; `CJ_SYNC_POI_LEGACY_TO_SERVING_DB` writes `apps.srv_poi_legacy_id_map`; `CopyJob_1` empty) | json `copy_jobs[*].displayName` |
| Source | Query per table: `SELECT *, CURRENT_TIMESTAMP AS ingestion_ts FROM dbo.gld_srv_poi_<t>` on the `lh_vv_gold` SQL analytics endpoint (user, 2026-12-14). The endpoint must show the new gold schema of the three tables before 10.4 (metadata sync) | activity `source.datasetSettings.querySettings` |
| Mapping mode | **By column name.** Explicit `TabularTranslator` list; every pair has source name = destination name. Not positional. D-15 condition met. | `translator.mappings` |
| Mapping is a fixed list | New columns are copied only if added to the list. Phase B 10.3 must edit the mapping: multi_lang add `business_sector_label`, `business_category_label`; amenity replace the whole list. | same |
| Gold-only columns | Not in the mapping, so not copied: info `old_address`, `price_level`, `price_min`, `price_max`, `load_origin`; multi_lang `story`, `local_tips`, `review_summary`, `load_origin`. Info mapping has no `business_category_code`. | same |
| `ingestion_ts` | Computed in the source query (`CURRENT_TIMESTAMP`) and mapped by name | source query |
| Copy mode | `jobMode = CDC`, `readMethod = SnapshotPlusIncremental`, watermark columns `created_at`, `updated_at`, `nullWatermarkBehavior = Skip` (rows with NULL watermark are not copied) | `changeDataSettings` |
| Write mode | `Upsert` on all three tables. Keys: info `poi_id`; multi_lang `poi_id, lang`; amenity **old** `poi_id, amenity_raw, business_sector, amenity_group` → must become `poi_id, amenity_group, amenity, lang` | `destination.upsertSettings` |
| Amenity mapping now (old, 13) | `poi_id, business_sector, amenity_group, amenity_raw, amenity, amenity_en, amenity_vi, service_flags, row_hash, created_at, updated_at, deleted_at, ingestion_ts` | `translator.mappings` |
| Amenity mapping target (14) | `poi_id, business_sector, category_group, amenity_group, amenity, lang, category_group_label, amenity_group_label, amenity_label, row_hash, created_at, updated_at, deleted_at, ingestion_ts` (`load_origin` excluded) | `sql/postgres/gld_srv_serve.pg.sql` |
| Multi_lang mapping target (16) | current 14 + `business_sector_label`, `business_category_label` | same |
| Schedule | UI: off; no run since 2026-12-10 (user, 2026-12-14). Definition `.schedules` still reads `enabled: true`, `interval: 15`: re-check the UI right before 10.4. Watermark therefore predates the D-13 gold migration. | `results/b1b_watermark_and_runs.md` A1, A2 |
| Full reload of amenity into an empty table | Yes: Copy Job has a per-table reset of incremental state; the next run after reset takes a full snapshot (user, 2026-12-14). Phase B 10.3: reset `srv_poi_amenity`, `srv_poi_multi_lang`, `srv_poi_info` after editing mapping/keys, so the first cycle rewrites every row (also covers rows whose `updated_at` predates the watermark). | `results/b1b_watermark_and_runs.md` A4 |

## B-2 Dependent objects and DROP/CREATE statements

Pending `evidence/results/p04_b2_pg.txt` (probe `p04_b2_pg_dependents.sql`, superset of P04). Must include GRANT/owner restore for `apps.srv_poi_amenity`.

## B-3 API build

Deploy path (user, 2026-12-14; `evidence/results/b1b_watermark_and_runs.md` "B-3 deploy facts"): code is written in `SunGrp_VSVN` (this task), copied to `D:\git\SunGrp_VSVN_API` only on the user's request, and pushed by the user. A push to `develop` of ADO repo `data-serving-service` triggers `pipeline.yml`, which builds image `data/data-serving-service:<Build.BuildNumber>` and deploys DEV. Therefore the copy + push is step 10.6 itself and must not happen before R11-D13 passes.

- Current DEV build: `SunGrp_VSVN_API` `develop` `696d52c`.
- Failure of the new API on DEV: fix forward (fix in `SunGrp_VSVN`, copy and push again); no revert of `develop` (user, 2026-12-14, this task D-09). Before the copy, the API is run locally from `SunGrp_VSVN` against the serving DB and called (each DEV-DB run approved by the user).
- New build: B-3 = `develop` commit SHA in `SunGrp_VSVN_API` + ADO build number (image tag). Pending: code not written yet.
