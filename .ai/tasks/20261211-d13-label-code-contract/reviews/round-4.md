## Model and reviewer manifest

`gpt-5.6-sol`, reasoning `medium`. Reviewers: state-correctness, spark-runtime, sql-data; risk-gate completed.

## Gate verdict

`FIX_REQUIRED`

## P0/P1 findings

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| SPARK-002 | P1 | `notebooks/NB_SETUP_GLD_INIT_DDL.ipynb:280` | `_source_nullable_only()` suppresses every same-type nullable-source → NOT-NULL-target drift, potentially hiding unexpected key drift outside D-22 until a runtime write fails. | Allowlist only `gld_srv_poi_multi_lang.poi_id` and `.lang`, pass table/column context into the predicate, and add negative tests for all other init-table keys. |
| API-001 | P1 | `sql/postgres/gld_srv_serve.pg.sql:40` | Without Phase B runtime proof, a partial Copy Job may expose mismatched codes, labels, hashes, or missing amenities through the API. | Keep API deployment blocked until all three gold/`apps` pairs match; on mismatch, full-reload the affected table or roll back and recheck. |

P2: 2. P3: 0.

Probe: Run R11-D13 and save `evidence/results/r05_phase_b.txt`; PASS requires equal row counts and ordered MD5 values for info, multi_lang, and amenity over their keys, every D-13 code/label column, and `row_hash`.
