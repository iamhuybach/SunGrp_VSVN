# Author input — model

## User comments verbatim

- "P2 đồng ý theo khuyến nghị"

## Decisions

Follow `decision.md` over the stale partner-null sentence in `request.md`.

- D-01: `review_summary` from `ai_enriched_poi.ref_review_summary`.
- D-02: silver `poi_name` and `review_summary` immediately after `translated_at`. Gold `review_summary` immediately after `local_tips`.
- D-03: several different nonempty values on one key become NULL. One nonempty wins over null or blank. Only blank, only null, or both become NULL.
- D-04: silver LANG writer keeps `""`.
- D-05: silver writes partner `review_summary`. Gold P1 reads `slv_enr_poi_info_multi_lang.review_summary`. P2 writes null on INSERT and UPDATE.
- D-06: P1 `source_name` null or not google/partner: keep the row, both new columns null, count a warning, do not fail.
- D-07: init fills `review_summary` only on keys from `poi_enrichment_display` joined to `gld_poi_legacy_id_map`, then the `gld_srv_poi_info` parent filter. `ai_enriched_poi` does not add a key.

## Evidence

`evidence/plan.md`, section Interpretation. LANG rows 66367: `poi_name` string 66367 max 225; `review_summary` string 65427 and blank_string 940 of length 0. Legacy version 11726: string, rows 136754, null 1876, blank_trim 5965, nonempty 128913. Source class: GOOGLE 65517, PARTNER 846, NO_ENTITY 3, ENTITY_DUP 0. Conflict counters 0. Partner LEGACY_INIT keys 3, filled_one 0. Backfill ONE 66363, NO_TUPLE 3, NO_EVENT 0, DUP_PAYLOAD 0. The 3 NO_ENTITY rows are poi_id `00000000-0000-0000-0000-000000000001`, langs en, ko, vi, `load_origin` null.

## Read

- `request.md`
- `decision.md` section `Quyết định hiện hành`
- `evidence/plan.md` section Interpretation
- `docs/context/mapping_gld_srv_poi_multi_lang.md` section 1.1
- `notebooks/NB_GLD_SRV_POI_MULTI_LANG.ipynb` cell `srvmlbuild`
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cell `lgpmain`

## Constraints

- Close the previous model questions with D-03, D-05, D-06, and D-07. Replace the old gold rule that partner `review_summary` is always null.
- Grain stays `(poi_id, lang)`. Do not invent a key, a blank-to-null conversion, or a MERGE, watermark, or lock design.
- `review_summary` stays off PostgreSQL and the API.
