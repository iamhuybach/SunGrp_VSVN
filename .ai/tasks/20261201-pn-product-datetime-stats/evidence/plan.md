# Evidence plan

## Decision to resolve

Where the `58774-...` string that still breaks `SELECT *`, `MIN/MAX`, and `limit(1).count()` on `lh_vv_silver.dbo.slv_pn_product_posts` lives after data and json stats were rewritten clean (version 8). Architecture cannot choose a stats strategy (leave sidecar, regenerate, recompute) until this is known.

## Existing evidence

Read in place from `.ai/tasks/20261201-product-sale-datetime-parse/evidence/results/` (not copied), as listed in `handoffs/cancel.md`: `p1`, `p2`, `p3`, `p4_posts_canary_stack.txt`, `p5_posts_error_text.txt`, `pnepoch_*`. Proven there: json stats in `_delta_log/*.json` clean after v8 (`stats_bad_after` = 0); canary still fails; `_delta_log/_stats` has `_latest_v1` and `_raw_v1`; `delta.stats.extended.collect` and `inject` are `true`. Not yet known: content of the sidecar.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `probes/e1_posts_stats_sidecar.py` | Fabric DEV, read-only | Does any file under `slv_pn_product_posts/_delta_log/_stats` contain `58774`? What are the file formats, sizes, schema? | Informational: hits > 0 means the sidecar is the source (stats strategy needed); hits = 0 in all readable files means the source is elsewhere or the format hides it (compressed/skipped), which sends the question back to architecture as an open item. | `results/e1_posts_stats_sidecar.txt` |
| `probes/e2_posts_sidecar_columnstats.py` | Fabric DEV, read-only | After e1: which `_latest_v1` sidecar version is the last one, which columns hold `58774` in min/max, and what `_last_stats` says? Why is there no sidecar for v6-v8? | Informational input for the stats strategy. | `results/e2_posts_sidecar_columnstats.txt` |
| `probes/e3_dev_state_snapshot.py` | Fabric DEV, read-only, metadata only | What `convert_rule` do the 18 DEV registry rows hold, who holds `lock_exec_id` of `wm_transform_partner_raw_data`, what are versions/history of the nine tables, which rule tokens does the DEV extract lib hold? | Needed by architecture to order registry and lib restore. | `results/e3_dev_state_snapshot.txt` |
| `probes/e4_nine_tables_sidecar.py` | Fabric DEV, read-only | Do the sidecars of all nine tables hold year-5-digit min/max on the two columns? | Informational. | `results/e4_nine_tables_sidecar.txt` |
| `probes/e5_scratch_stats_experiment.py` | Fabric DEV, writes only `zz_e5_a/b/c` scratch tables, dropped at the end | Which of overwrite, CREATE OR REPLACE AS SELECT, DROP+CREATE yields a table readable under `EXCEPTION` after a bad value was once written? | Per strategy: `READ_OK` and sidecar max not 58774. | `results/e5_scratch_stats_experiment.txt` |

## Results observed

- e1 (`results/e1_posts_stats_sidecar.txt`): policy `EXCEPTION`, table v8. `_stats/_latest_v1` has parquet v0..v5 (columnStats with string `minValue`/`maxValue`) plus `_last_stats` (21 bytes, not printed). `58774-09-10 07:16:40.000000` appears as a plain string in `_latest_v1` v3, v4, v5, and in none of v0..v2 or the 7 `_raw_v1` files. CORRECTION from e2: sidecar file index is not table version. `_latest_v1` file 3, 4, 5 are `deltaVersion` 6, 7, 8, and `_last_stats` = `00000000000000000005` is the file index. So a sidecar exists for v8.
- e2: in file 5 (`deltaVersion` 8, `numRecords` 108) `src_created_at` and `src_updated_at` have `max = 58774-09-10 07:16:40.000000`, `min = 2026-05-30 14:45:04`. Other timestamp columns are clean. `numRecords` is 36, 72, 108 for v6, v7, v8 while the table has 36 rows, so the sidecar accumulates across versions (observed; mechanism not proven). The max survived the v7 rewrite and the v8 overwrite.
- e3: registry DEV: all 18 rows `EPOCH_AUTO_TS` (registry-wide: AUTO 18, S_TS 22, MS_TS 11). `lock_exec_id` and `lock_at` NULL on `wm_transform_partner_raw_data` (`SUCCESS`, `last_src_version` 29318) and on the flow-lock rows. Posts v6 MERGE, v7/v8 WRITE `PN_EPOCH_AUTO`; products v7 MERGE, v8 WRITE `PN_EPOCH_AUTO`; the other seven tables at v7 MERGE (untouched since 2026-10-30). DEV lib `NB_LIB_EXTRACT_RAWDATA` still holds `EPOCH_AUTO_TS` (12 tokens), `EPOCH_S_TS` (6), no `pnepoch`. So DEV registry and DEV lib agree with each other (AUTO) and both differ from git HEAD (S_TS only).
- e4 (`results/e4_nine_tables_sidecar.txt`): the latest sidecar of all eight tables other than products holds a 5-digit-year max in `src_created_at` and/or `src_updated_at` (`src_updated_at` max `58797-11-30` on seven tables; `src_created_at` max 58366 to 58774). The seven v7 tables have a clean sidecar at `deltaVersion` 5 and a bad one at `deltaVersion` 7 (the 2026-10-30 MERGE). Products v8 sidecar max is `9999-12-31 23:59:59` on both columns (the marker), not 5-digit. Posts v8 sidecar still holds 58774 although the data was rewritten.
- e5 (`results/e5_scratch_stats_experiment.txt`, scratch tables only, props copied from posts): bad write reproduces `READ_FAIL PARSE_DATETIME_BY_NEW_PARSER`. `INSERT OVERWRITE` with clean data: sidecar max stays bad, still `READ_FAIL`. `CREATE OR REPLACE TABLE AS SELECT` clean: sidecar reset, `READ_OK`. `DROP` then `CREATE` new clean: sidecar reset, `READ_OK`.
- Not measured: a read of `slv_pn_products` (v8, marker 9999) under `EXCEPTION`; how Fabric merges the sidecar (the posts sidecar kept 58774 after overwrite, products v8 did not keep 58774); table-level effects of `CREATE OR REPLACE` on the real nine tables (comments, constraints, history); a clean read source for a rebuild (direct Parquet read works per handoff).
- Runtime plan (`results/pn_ts_plan.txt`, 2026-12-01): nine `PLANNED`, `flow_locks_held=[]`, `src_odd=0`, heads and row counts as expected. Products v8 (marker 9999) reads under `EXCEPTION` (`pre_canary=OK n=41`), which answers one open item above.
- Evidence gate: set to `pass` for architecture. The unmeasured items are listed as open questions for the Architect; if it needs any of them as a probe it returns `EVIDENCE_REQUIRED`.

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts.
- Probe e1 deletes nothing, changes no property, sets no `timeParserPolicy`, runs no VACUUM.
