# D-13 Phase B inputs (B-1, B-2, B-3)

From task `20261213-serving-api-copy-job` to `20261211-d13-label-code-contract` (STOP S3, runbook step 9 & step 10.6). Status: **COMPLETE — B-1, B-2, and B-3 complete (`SunGrp_VSVN_API` `develop` `539c8af`, ADO `BUILD #20261214.1` SUCCEEDED, image `data/data-serving-service:20261214.1` deployed to DEV).**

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

Evidence: `evidence/results/p04_b2_pg.txt` (probe `evidence/probes/p04_b2_pg_dependents.sql`, PostgreSQL 18.6 DEV, 2026-12-14 09:43 +07). It is a superset of P04: counts, view/rule dependents, indexes, constraints (incoming and outgoing FK) and triggers, plus columns, owner, RLS, table and column grants, default privileges, policies, publications, functions that name the tables, owned sequences, extended statistics and comments. The D-13 chat can copy it as `p04_pg_baseline.txt`. The column, index, constraint and owner sections replace `pg_dump -s`.

### Dependent objects found

| Table | Found | Not found (0 rows) |
|---|---|---|
| `apps.srv_poi_amenity` | PK `srv_poi_amenity_pkey (poi_id, business_sector, amenity_group, amenity_raw)` and its index; NOT NULL on `poi_id, business_sector, amenity_group, amenity_raw`; owner `pgadmin`; `relacl` NULL (no explicit grant) | views/rules, FK in or out, triggers, RLS/policies, column grants, default ACLs, publications, functions, owned sequences, extended statistics, comments |
| `apps.srv_poi_info` | PK `srv_poi_info_pkey (poi_id)`; owner `pgadmin`; `relacl` NULL | same |
| `apps.srv_poi_multi_lang` | PK `srv_poi_multi_lang_pkey (poi_id, lang)`; owner `pgadmin`; `relacl` NULL | same |

The PK and NOT NULL constraints go with `DROP TABLE` and come back with the CREATE block. **No other object has to be dropped or recreated.** The three tables have no explicit grant, so there is no GRANT to restore: only the owner `pgadmin` (and superusers or roles that are members of `pgadmin`) can access them. The new `apps.srv_poi_amenity` must therefore be owned by `pgadmin`, or the Copy Job and the API lose access.

### Statements for step 10.2 (replace both `<CẦN NGƯỜI DÙNG CUNG CẤP ... B-2>` placeholders)

```sql
BEGIN;
-- B-2: no dependent object to drop
DROP TABLE apps.srv_poi_amenity;
-- the CREATE TABLE apps.srv_poi_amenity (...) block of sql/postgres/gld_srv_serve.pg.sql, unchanged
ALTER TABLE apps.srv_poi_amenity OWNER TO pgadmin;  -- B-2: restore owner (no-op when the runner is pgadmin)
ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code;
ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN business_sector_label text, ADD COLUMN business_category_label text;
-- B-2: no dependent object to recreate; no GRANT (relacl was NULL)
COMMIT;
```

Check after COMMIT (expect `pgadmin`, `t`, and the PK `poi_id, amenity_group, amenity, lang`):

```sql
SELECT pg_get_userbyid(relowner) AS owner, relacl IS NULL AS acl_null FROM pg_class WHERE oid = 'apps.srv_poi_amenity'::regclass;
SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'apps.srv_poi_amenity'::regclass AND contype = 'p';
```

### Old DDL for RB-3 (from P04, PostgreSQL 18 auto-names the NOT NULL constraints as before)

```sql
CREATE TABLE apps.srv_poi_amenity (
    poi_id text NOT NULL,
    business_sector text NOT NULL,
    amenity_group text NOT NULL,
    amenity_raw text NOT NULL,
    amenity text,
    amenity_en text,
    amenity_vi text,
    service_flags text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    CONSTRAINT srv_poi_amenity_pkey PRIMARY KEY (poi_id, business_sector, amenity_group, amenity_raw)
);
ALTER TABLE apps.srv_poi_amenity OWNER TO pgadmin;
```

RB-3 refills it from `apps.srv_poi_amenity_bak_20261211` (same column order, since 10.1 uses `CREATE TABLE ... AS TABLE`).

### Findings for the D-13 runbook (D-13 chat owns the fix)

1. **Step 10.0 pre-query gives a false "done".** It treats `column_name = 'amenity'` = 1 as "10.1–10.2 already ran", but the **old** table already has a column `amenity` (column 05): P04 returns `amenity_has_col_amenity=1` while `bak_*=none` and `multi_lang_label_cols=0`. Run as written, 10.0 would skip 10.1–10.2. Proposed check: 10.1–10.2 are done only when both `lang` and `amenity_label` exist on `apps.srv_poi_amenity` and `amenity_raw` does not:
   ```sql
   SELECT count(*) FILTER (WHERE column_name IN ('lang', 'amenity_label')) = 2
      AND count(*) FILTER (WHERE column_name = 'amenity_raw') = 0 AS phase_b_ddl_done
   FROM information_schema.columns WHERE table_schema = 'apps' AND table_name = 'srv_poi_amenity';
   ```
   Keep `to_regclass('apps.srv_poi_amenity_bak_20261211')` to decide whether 10.1 has to create backups.
2. Current PG state (2026-12-14): no backup table, no `business_category_code` on info (the `DROP COLUMN IF EXISTS` is a no-op), no label columns on multi_lang. `srv_poi_info.business_category` is mixed: 4,077 of 55,155 non-null values match `^[a-z0-9_]+$` (132 distinct), the rest are old labels (GATE-003: kept in the info backup).
3. Baseline counts, PG vs gold (g01, `evidence/results/g01_gold_watermark.txt`):

   | Table | PG n (all live) | Gold n | Gold live |
   |---|---|---|---|
   | info | 55,285 | 60,219 | 60,219 |
   | multi_lang | 165,664 | 178,042 | 178,039 |
   | amenity | 121,992 (old key) | 361,992 | 361,992 |

   Gold has no row with NULL `created_at` or `updated_at`, so `nullWatermarkBehavior = Skip` drops nothing. After reset + one cycle, R11-D13 counts should equal gold. Upsert never deletes: a PG info or multi_lang key that is no longer in gold stays in PG and makes the count and md5 differ. R11-D13 shows this as PG n > gold n; it is not a Copy Job failure, and needs a user decision (delete the orphan keys or accept).
4. PG columns outside the repo DDL: `srv_poi_info.cover_cdn_url` (column 38, not in the Copy Job mapping, so not written) and `is_active DEFAULT true`. They do not affect 10.2 or R11-D13 (md5 does not use them). The T3 Architect records them for the API.
5. Observation, not blocking: in PG, `max(updated_at)` of info (2026-12-07) is later than `max(ingestion_ts)` (2026-11-26), although `ingestion_ts` is mapped from the source `CURRENT_TIMESTAMP`. Cause unknown. R11-D13 does not use `ingestion_ts`; the T3 runbook checks `ingestion_ts` after 10.4.

## B-3 API build

Deploy path (user, 2026-12-14; `evidence/results/b1b_watermark_and_runs.md` "B-3 deploy facts"): code is written in `SunGrp_VSVN` (this task), copied to `D:\git\SunGrp_VSVN_API` only on the user's request, and pushed by the user. A push to `develop` of ADO repo `data-serving-service` triggers `pipeline.yml`, which builds image `data/data-serving-service:<Build.BuildNumber>` and deploys DEV. Therefore the copy + push is step 10.6 itself and must not happen before R11-D13 passes.

- Current DEV build: `SunGrp_VSVN_API` `develop` `696d52c`.
- Failure of the new API on DEV: fix forward (fix in `SunGrp_VSVN`, copy and push again); no revert of `develop` (user, 2026-12-14, this task D-09). Before the copy, the API is run locally from `SunGrp_VSVN` against the serving DB and called (each DEV-DB run approved by the user).
- **RB-3 warning after 10.6:** Running D-13 `RB-3` (restoring old `apps.srv_poi_amenity` or dropping the two `srv_poi_multi_lang` label columns) after step 10.6 has deployed the new API build is incompatible with the new build (`amenities` returns 500; dropping label columns breaks all `multi_lang` endpoints). Because D-09 excludes reverting `develop`, any `RB-3` after 10.6 requires an explicit user decision at that moment.
- New build (B-3): `SunGrp_VSVN_API` `develop` commit `539c8af` (`696d52c..539c8af`, pushed 2026-12-14) + ADO **`BUILD #20261214.1` SUCCEEDED** (image `data/data-serving-service:20261214.1`, deployed to DEV). All pre-deploy verification PASS (`pytest` 20/20, `mvnw test` with Testcontainers Postgres 18 in both repos, Parallel Specialist Review R2 5/5 PASS, Adversarial Risk Gate PASS, Local Docker Compose smoke PASS, Probe P-2 & P-5 against DEV DB PASS). Step 10.6 complete; ready for D-13 Step 11.
