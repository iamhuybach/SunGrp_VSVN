## Manifest

- Model: `gpt-5.6-sol`, reasoning `medium`
- Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer`
- Risk gate: completed

## Verdict

`EVIDENCE_REQUIRED`

## P0/P1 findings

- `SQL-001` — **P0** — `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb:214` and `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb:218`: review/amenity PK components may be null, so Delta `MERGE ON` using `=` can insert another row on every rerun while `dup_key_n` remains zero. Prove all PK components non-null at pinned inputs; otherwise add a generic pre-MERGE null-PK fail-closed guard and obtain a business rule before filtering or transforming affected rows.

P2/P3: `0/0`.

Probe: Count null `review_id` in `rev_src` and null `poi_id`, `business_sector`, `amenity_group`, or `amenity_raw` in `am_src`; PASS requires both counts to be `0` for each notebook at pinned inputs.
