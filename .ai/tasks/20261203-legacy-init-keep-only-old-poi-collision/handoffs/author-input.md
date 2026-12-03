# Author input — model, second pass

Replace the open questions in the current `model-design.md`. Grain and columns do not change. Do not add a column or a key.

## Read

- `.ai/tasks/20261203-legacy-init-keep-only-old-poi-collision/decision.md` section `Quyết định hiện hành`, rows D-01 through D-14
- `.ai/tasks/20261203-legacy-init-keep-only-old-poi-collision/evidence/results/p_legacy_init_same_key_payload_diff.txt`
- `docs/context/mapping_gld_srv_poi_review.md` section `1. Xử lý`
- `docs/context/mapping_gld_srv_poi_amenity.md` section `1. Table`
- `docs/context/mapping_poi_media_info.md` lines that state the MERGE key (`media_id`, `poi_id`) and that `is_cover` is set after collapse

## Closed rules

- D-03: a losing old `lang = vi` `poi_id` in a `vi_key` group is omitted from every target. Other languages stay.
- D-04: info stays one row per `poi_id`. Cross-lang info columns and the normalized `destination_id` come from the `vi_key` row.
- D-05: a `destination_ids` value outside NULL, empty, or a string array is stored as the raw string.
- D-08: detail, place-rating on info, and multi-lang had `multi_payload_n = 0`. Those keys stay.
- D-10: media stays one row per (`poi_id`, `media_id`). If that photo is both cover and gallery, `is_cover` is true.
- D-11 and D-13: review stays one row per `review_id`. Choose the `poi_rating` row with the larger `rating_count`. Tie: larger `rating_overall`. Nulls last.
- D-12 and D-14: amenity keeps (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`). Two label sets for one raw value drop that enum. The key is not written.

## Evidence

Pins: poi_master 1597, poi_detail 799, poi_enrichment_display 837, poi_review 145, poi_rating 134, ai_enriched_poi 2709. Review conflicts are `rating_count` only (470) or `rating_overall` plus `rating_count` (95). Amenity conflicts are `amenity`, `amenity_en`, and `amenity_vi` together (127). Media conflicts are `is_cover` only (26278).

Write `Not applicable.` where a section has nothing to add. Questions that D-10 to D-14 already answer are closed, not open.
