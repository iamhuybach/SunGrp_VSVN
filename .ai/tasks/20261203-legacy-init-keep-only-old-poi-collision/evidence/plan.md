# Evidence plan

## Decision to resolve

D-06 and the media half of D-07. After D-03 and D-04, some destination keys can still see more than one payload. Count those keys. Do not change a key before the count exists.

D-04 and D-05 are not in this probe. Info keeps one row per `poi_id` and takes the `vi_key` row. A bad `destination_ids` shape is stored as the raw string.

## Existing evidence

- Notebook pins and keys in `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` cells `gilconst`, `gilpure`, `gilmain`.
- `model-design.md` questions 6, 7, 8, 9, and 11. No Fabric result yet.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `evidence/probes/p_legacy_init_same_key_payload.py` | Fabric DEV Spark notebook that can read `sgr_visitvn_prd_batch.lh_vv_gold.dbo` and `sgr_visitvn_dev.lh_vv_silver.dbo.ref_dictionary_amenities` | For each metric, how many destination keys have more than one distinct payload after vi losers are removed? | Recorded. `detail_vi_winner`, `rating_vi_winner`, and `multi_lang` are 0. `review` is 565, `amenity` is 127, `media` is 26278. | `evidence/results/p_legacy_init_same_key_payload.txt` |
| same probe, `DIFF` lines | Same notebook, legacy tables pinned to the versions in that result. Dictionary is the current silver table. | For each non-zero metric, which existing payload columns differ inside the key? | Recorded. Review: `rating_count` 470 and `rating_overall+rating_count` 95. Amenity: `amenity+amenity_en+amenity_vi` 127. Media: `is_cover` 26278. | `evidence/results/p_legacy_init_same_key_payload_diff.txt` |
| `evidence/probes/p_legacy_init_pk_nulls.py` | Same Fabric DEV notebook and the same legacy pins. Dictionary is the current silver table. | SQL-001: how many `rev_src.review_id` values are null, and how many `am_src` rows have a null `poi_id`, `business_sector`, `amenity_group`, or `amenity_raw`? | PASS. Both counts are 0. | `evidence/results/p_legacy_init_pk_nulls.txt` |

Metrics: `detail_vi_winner`, `rating_vi_winner`, `multi_lang`, `review`, `amenity`, `media`.

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts. The result is counts, versions, and at most 50 identifier keys. No names, addresses, review text, or URLs.
