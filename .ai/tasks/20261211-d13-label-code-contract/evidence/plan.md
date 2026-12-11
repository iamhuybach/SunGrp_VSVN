# Evidence plan

## Decision to resolve

- S1 (before deploy): the dictionary has no `category_group` conflict per amenity key (A-5, D-12).
- S2: expected `en_fallback` / `label_missing` counts for the multi_lang labels (informative).
- Step 3 baseline: schemas, counts, versions of the 7 tables; locks free; new edge absent.
- S3 (Phase B): PostgreSQL baseline and dependants (with T3 B-1..B-3).

## Existing evidence

- Cutover task `20261210-amenity-consumer-cutover` results `p03_state.txt` (runtime columns, edges), `r04_legacy.json` (legacy RUN 10.2).

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| P01 | Fabric DEV, PySpark (`probes/p01_p03_d13_baseline.py`) | Live `is_category = false` dictionary keys (`business_sector_code`, `enum_group_code`, `enum_code`, `lang`) with more than one (`category_group_code`, `category_group`) | `p01_conflict_n = 0` (null-safe struct distinct) and `p01_null_n = 0` (GATE-002: live `is_category = false` rows with NULL `category_group_code`/`category_group`); else STOP, user decision | `results/p01_p03_d13_baseline.txt` |
| P02 | same | `lang` values of multi_lang / i18n not in the dictionary; entity sector/category codes without an `en` label | Informative | same |
| P03 | same | Schema, version, counts of the 7 tables; no `_bak_20261211`; three `wm_flow__` locks free; edges into `gld_srv_poi_multi_lang` | Locks free, no backup, no dictionary edge yet | same |
| P08 | Fabric DEV, PySpark (`probes/p08_d20_notnull_scratch.py`, bảng scratch tự xoá) | SPARK-001: Delta Fabric hỗ trợ `ALTER COLUMN … SET NOT NULL` / `DROP NOT NULL`, NULL insert bị chặn, MERGE vẫn chạy; protocol trước/sau | `pass = true`, scratch đã xoá, protocol không nâng ngoài dự kiến; else STOP. Kết quả 2026-12-11: `pass = false` → D-22 đổi hướng | `results/p08_d20_notnull_scratch.json` |
| P04 | PostgreSQL DEV, `psql` (user) | `pg_dump -s -t apps.srv_poi_amenity -t apps.srv_poi_info -t apps.srv_poi_multi_lang`; `SELECT count(*)` and `count(*) FILTER (WHERE deleted_at IS NULL)` per table; dependants from `pg_depend`/`pg_views`/`pg_indexes` on those tables | Baseline recorded; dependants list matches T3 B-2 | `results/p04_pg_baseline.txt` |

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts.
