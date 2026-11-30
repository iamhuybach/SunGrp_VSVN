# Evidence plan

## Decision to resolve

The JSON type of `brz_enrichment_result.data.poi_name` and `data.review_summary` on `event_type = LANG`, and whether each path is absent, JSON null, blank, or another JSON kind. The paths stay `data.poi_name` and `data.review_summary`.

## Existing evidence

- `.ai/tasks/20261116-enr-lang-destination-from-bronze/evidence/payload-shape.md` lists `poi_name` and `review_summary` as keys under `data` when `event_type = LANG`. That file states it does not assert Fabric column types, nullability, a MERGE key, or a watermark. It stores no values.
- The results directory of that task has no `poi_name` or `review_summary` count.
- Current DDL and mappings do not declare the JSON value type of either path.

## Interpretation

`probe_lang_poi_name_review_summary_types` on Fabric DEV, 2026-11-30. `data` is `string`. LANG rows: 66367. Both sums PASS.

- `data.poi_name`: JSON string on 66367/66367, max length 225. No blank, JSON null, or missing key in this snapshot.
- `data.review_summary`: JSON string on 65427/66367, max length 334. The other 940 are empty strings: kind `blank_string` and `max_chars` 0, so length is 0, not whitespace and not JSON null. No missing key and no other JSON kind.

Silver columns stay STRING. This result does not choose whether the LANG writer stores `""` or NULL for those 940 rows.

`probe_legacy_ref_review_summary` on Fabric DEV, 2026-11-30. Latest history version 11726 of `sgr_visitvn_prd_batch.lh_vv_gold.dbo.ai_enriched_poi`. `ref_review_summary` is present. Spark type `string`. Rows 136754: null 1876, blank after trim 5965, nonempty 128913. `SUM_CHECK` PASS.

`probe_gold_ml_source_class`: entity duplicate `poi_id` is 0. Silver multi-lang rows 66366: GOOGLE 65517, PARTNER 846, NO_ENTITY 3. No NULL_SOURCE and no OTHER. `SUM_CHECK` PASS.

`probe_legacy_review_conflict`: AI rows 136754 equal distinct `poi_id`. Map miss 0. Lang mismatch 0. Every conflict counter is 0. Group keys sum to 136753, one below the AI row count; nonempty `filled_one` sums to 128913, the same nonempty count as the column probe. The missing key is two empty values on one target key, not two different nonempty summaries. LEGACY_INIT keys: google 74607 (74238 with one nonempty value) and partner 3 (none nonempty). Non-legacy keys: google 61708 and partner 435 (2 nonempty).

`probe_silver_ml_backfill`: silver rows 66366, distinct `(poi_id, lang)` 66366. Class ONE 66363, of which 936 have an empty `review_summary` on the matched event. NO_TUPLE 3, which means `_src_version` is null. NO_EVENT 0. DUP_PAYLOAD 0. `SUM_CHECK` PASS. Bronze LANG keys absent from silver: 0. The three null-tuple rows are left unchanged by the backfill in architecture section 7.3. `NO_EVENT` and `DUP_PAYLOAD` do not reopen that design.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `probe_lang_poi_name_review_summary_types.py` | Fabric DEV, read-only on `lh_vv_bronze` | JSON kind of `data.poi_name` and `data.review_summary` on LANG rows | Done. Both `SUM_CHECK` PASS. Result file stored. | `evidence/results/probe_lang_poi_name_review_summary_types.txt` |
| `probe_legacy_ref_review_summary.py` | Fabric DEV, read-only on `sgr_visitvn_prd_batch.lh_vv_gold.dbo.ai_enriched_poi` | Presence, Spark type, null count, and blank count of `ref_review_summary` | Done. `HAS_COLUMN true`, type `string`, `SUM_CHECK` PASS. | `evidence/results/probe_legacy_ref_review_summary.txt` |
| `probe_gold_ml_source_class.py` | Fabric DEV, read-only on `lh_vv_silver` | P1 row counts by google, partner, null source, other source, and missing entity | `SUM_CHECK` PASS and `ENTITY_DUP` 0. Paste a FAIL too. | `evidence/results/probe_gold_ml_source_class.txt` |
| `probe_legacy_review_conflict.py` | Fabric DEV, read-only, AI version 11726 plus current gold map and multi-lang | Duplicate values per key, and legacy versus pipeline by `source_name` | Printout reaches `STOP` with no exception. Counts only. | `evidence/results/probe_legacy_review_conflict.txt` |
| `probe_silver_ml_backfill.py` | Fabric DEV, read-only on silver and bronze | Whether each silver row matches one bronze event tuple | Done. ONE 66363, NO_TUPLE 3, no NO_EVENT or DUP_PAYLOAD. | `evidence/results/probe_silver_ml_backfill.txt` |
| `probe_gold_ml_no_entity.py` | Fabric DEV, read-only on silver, bronze, and gold | What the 3 `NO_ENTITY` rows are | Done. One `poi_id` `00000000-0000-0000-0000-000000000001`, langs `vi`, `en`, `ko`. Tuple null, no destination, no bronze LANG event. Gold has one row per key and `load_origin` is null. | `evidence/results/probe_gold_ml_no_entity.txt` |

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts.
- This probe prints counts and type labels only. It does not print JSON values, names, or review text.
