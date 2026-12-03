# Model design: 20261203-legacy-init-keep-only-old-poi-collision

## Scope

- Base task: `20261203-legacy-init-keep-only-old-poi-collision`. Notebooks:
  - `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` (cells `gilconst`, `gilpure`, `gilmain`)
  - `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (cells `lgpconst`, `lgppure`, `lgpmain`)
  
  Both notebooks use the same conflict branches, `vi_key` and `write_insert_only` keys. Only the target names differ (`gld_init_*` in the first, `gld_srv_*` / `gld_poi_legacy_id_map` in the second).
- There is no `proposal.md`, so this design cannot cite `## Dòng thay đổi` or `## ctrl_cfg_schema_registry`. It implements these ledger rows in `decision.md` `## Quyết định hiện hành`:
  - D-01: keep only the old `lang = vi` collision through `vi_key`, with the current per-notebook ordering. Drop every other conflict branch.
  - D-02: a key that cannot hold several payloads would be a grain or key change.
  - D-03: a losing old `lang = vi` `poi_id` in a `vi_key` group is left out of every target of that notebook. Other languages are still written.
  - D-04: info stays one row per `poi_id`. The cross-lang info columns and the normalized `destination_id` come from the `vi_key` row. Other languages still go to multi_lang.
  - D-05: a `destination_ids` value outside NULL, empty, or a string array is stored as the raw string.
  - D-07: the enriched-stage stop and the media `max` are removed. D-10 replaces the media half.
  - D-08: detail, rating on info, and multi_lang had `multi_payload_n = 0`. Those keys stay.
  - D-09: the evidence on which columns differ on the remaining duplicate keys.
  - D-10: media stays one row per (`poi_id`, `media_id`). `is_cover` is true when the photo is both cover and gallery.
  - D-11 and D-13: review stays one row per `review_id`. The row with the larger `rating_count` wins. On a tie, the larger `rating_overall` wins. Nulls sort last.
  - D-12 and D-14: amenity keeps the new-flow key. An amenity key with two label sets is dropped (that enum), as the current code does. The key is not written.
- Outcome: **no grain, key, or column change.** Every target keeps its current grain and its current `write_insert_only` key. D-03, D-04, D-05 and D-10 to D-14 are selection or drop rules on existing columns. The `vi_key` collapse is unchanged.

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `gld_init_poi_legacy_id_map` / `gld_poi_legacy_id_map` | gold | one row per `legacy_poi_id`. Unchanged. It is the source of `vi_key` | `NB_SETUP_GLD_INIT_LEGACY_POI` / `NB_SETUP_LEGACY_GOLD_POI` |
| `gld_init_srv_poi_info` / `gld_srv_poi_info` | gold | one row per new `poi_id`. Unchanged (D-04). The `_cmp`, `_vi`, destination, detail, rating, master and enriched `single_payload` branches are removed. Their columns now come from the `vi_key` row | same two notebooks |
| `gld_init_srv_poi_multi_lang` / `gld_srv_poi_multi_lang` | gold | one row per (`poi_id`, `lang`). Unchanged (D-08). The display `single_payload` branch and the NULL-on-many rule are removed. Losing vi rows are left out (D-03) | same two notebooks |
| `gld_init_srv_poi_review` / `gld_srv_poi_review` | gold | one row per `review_id`. Unchanged (D-11). `single_payload` is replaced by the D-13 pick | same two notebooks |
| `gld_init_srv_poi_amenity` / `gld_srv_poi_amenity` | gold | one row per (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`). Unchanged (D-12). The grouping now matches this key. A key with two label sets is not written (D-14) | same two notebooks |
| `gld_init_srv_poi_media_gallery` / `gld_srv_poi_media_gallery` | gold | one row per (`media_id`, `poi_id`). Unchanged (D-10). The `max` collapse is replaced by the D-10 `is_cover` rule (D-07) | same two notebooks |

## Keys

- **`poi_id` formula.** From `new_poi_id` in `gilpure` (the same function is in `lgppure`) and `docs/context/mapping_legacy_gold_to_gld_srv.md` lines 7–12:
  - `google`: `uuid_md5('google', source_id)`
  - `partner_portal` → `partner`: `uuid_md5(source_id, 'partner')`
  - A NULL or blank `source_id` gives NULL and `poi_id_status = MISSING_EVIDENCE`.
  - `lang` is not part of the hash.
- **`vi_key` collapse (D-01). Unchanged.**
  - Rows come from the map where `poi_id_status = 'OK'` and `lang = 'vi'`. They are left-joined to `poi_master` (`lang = vi`) `created_at`.
  - Order: `Window.partitionBy("_new").orderBy(created_at desc_nulls_last, poi_id desc)`. The notebook keeps `row_number = 1`.
  - Under D-03, the losing vi legacy `poi_id` values in each group are removed from the map rows every target path reads. Today that path is `mp`, which holds every OK map row. Non-vi legacy rows stay.
- **Map.**
  - PK and business key: `legacy_poi_id`, written with `write_insert_only(MAP_FQ, …, ("legacy_poi_id",))`.
  - Derived column: `poi_id`. D-03 does not remove map rows. It only filters what the targets read.
- **Info.**
  - PK and business key: `poi_id`, written with `write_insert_only(INFO_FQ, …, ("poi_id",), …, keep_cols=("destination_id",))`.
  - FK: `poi_id` refers to a map `poi_id` with `poi_id_status = 'OK'`.
  - The values come from the `vi_key` legacy row (D-04).
- **Multi-lang.**
  - PK: (`poi_id`, `lang`). `lang` is the map `lang` of the old `poi_id`.
  - FK: `poi_id` refers to info. Rows are kept only if they match `parents` (a `left_semi` join).
- **Review.**
  - PK: `review_id`, taken from `poi_review.review_id`.
  - FK: `poi_id` refers to the map, through `poi_review.poi_id = legacy_poi_id`.
  - D-13 picks one row per `review_id`.
- **Amenity.**
  - PK: (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`). This matches `docs/context/mapping_gld_srv_poi_amenity.md` §1.
  - FK: `poi_id` comes from the `vi_key` row. (`business_sector`, `amenity_group`, `amenity_raw`) comes from the matched active `ref_dictionary_amenities` row.
- **Media.**
  - PK: (`media_id`, `poi_id`). This matches the MERGE key in `docs/context/mapping_poi_media_info.md` line 13.
  - FK: `poi_id` comes from the `vi_key` row.

## Columns

Only the columns whose rule changes are listed. A type is shown only where the notebook code or a mapping doc shows it. Otherwise the cell says `target DDL`. Nullability is not shown in the files I read.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| info | `source_name`, `business_sector`, `business_category`, `subcategory_tags`, `operating_status`, `is_verified`, `is_bookable` | target DDL | not shown | `poi_master` of the `vi_key` legacy row | Taken from the `vi_key` row. The `_cmp` drop is removed (D-04) |
| info | `rating_overall` | decimal(4,2) (cast in `gilmain`) | not shown | `poi_master.rating_overall` of the `vi_key` row, google only | Part of `_cmp`. Taken from the `vi_key` row (D-04) |
| info | `poi_name`, `district` | target DDL | not shown | `poi_master` `lang = vi` of the `vi_key` row | The `_vi` drop is removed. Losing vi rows are left out (D-03, D-04) |
| info | `destination_id` | string (one column) | not shown | `poi_master.destination_ids` of the `vi_key` row | A NULL, empty, or string-array value is normalized as today with `to_json(from_json(.., array<string>))` (D-04). Any other shape is stored as the raw `destination_ids` string (D-05). The `RUN` stops are removed. `keep_cols` is unchanged |
| info | `full_address`, `street`, `ward`, `city`, `country_code`, `postal_code`, `phone`, `email`, `website_url`, `operating_hours`, `holiday_exceptions`, `cover_id`, `cover_blob_url`, `lat`, `lng` | target DDL. `lat` and `lng` are double (cast in `gilmain`) | not shown | `poi_detail` JSON paths that `gilmain` `det_rows` already reads | `single_payload` is removed. D-08: `detail_vi_winner` has `multi_payload_n = 0`. Rows that are fully identical are still deduplicated |
| info | `rating_count` | target DDL (`bigint` `_tr` in `gilmain`, google only) | not shown | `poi_rating.total_reviews` of the `vi_key` legacy row | `single_payload` is removed. D-08: `rating_vi_winner` has `multi_payload_n = 0` |
| info | `is_recommended`, `destination_name`, `old_address`, `price_level` (int), `price_min` and `price_max` (decimal(18,2)) | as shown | not shown | `poi_master` / `ai_enriched_poi` through `vi_key` | The master and enriched `single_payload` branches are removed (D-01). They could not fire under the unique-`poi_id` pin guard, so no data changes |
| multi_lang | `source_name`, `description`, `time_to_spend`, `best_time`, `cost`, `experience` | target DDL | not shown | map `source_name`, `poi_enrichment_display` | `single_payload` is removed (D-08). Losing vi rows are left out (D-03) |
| multi_lang | `poi_name`, `story`, `local_tips`, `review_summary` | string (DDL guard) | not shown | `poi_master.poi_name`; `ai_enriched_poi.story`, `local_tips_or_neighborhood`, `ref_review_summary` (non-empty) | The NULL-on-many rule is removed (D-01, D-08). Losing vi rows are left out (D-03) |
| review | `rating_count` | target DDL (`bigint` cast in `gilmain`) | not shown | `poi_rating.total_reviews` | One row per `review_id`. The row with the larger `rating_count` wins, nulls last (D-11, D-13). D-09: this column differs on 565 keys |
| review | `rating_overall` | decimal(4,2) (cast in `gilmain`) | not shown | `poi_rating.overall` | Tie-break after `rating_count`: the larger value wins, nulls last (D-13). D-09: differs on 95 keys, always together with `rating_count` |
| review | `poi_id`, `title`, `review_text`, `rating`, `review_date`, `author_name`, `source_name` | as in `gilmain` | not shown | `poi_review` plus the map | Carried on the D-13 winning row. D-09: no differences at the pins |
| amenity | `amenity_group` | target DDL | not shown | `ref_dictionary_amenities.amenity_group` | The grouping now matches the full PK (D-12) |
| amenity | `amenity`, `amenity_en`, `amenity_vi` | target DDL | not shown | `ref_dictionary_amenities` | If one PK has more than one set of these three columns, that key is not written (D-14). D-09: they differ together on 127 keys |
| amenity | `service_flags` | target DDL | not shown | `ref_dictionary_amenities` | D-09: no differences at the pins |
| media | `is_cover` | boolean (`mapping_poi_media_info.md` table) | not shown | `poi_detail` cover and gallery entries | One row per (`poi_id`, `media_id`). True when the photo is both cover and gallery (D-10). D-09: differs on 26278 keys |
| media | `blob_url`, `source_name` | target DDL | not shown | `poi_detail` | The `max` is removed (D-07). D-09: no differences at the pins |

Rows that are fully identical are still deduplicated. This is not a winner rule. Without it, `write_insert_only` would reject them as duplicates.

## Lineage

- **Bronze:** neither notebook reads bronze.
- **Silver:** `<p_target_ws>.lh_vv_silver.dbo.ref_dictionary_amenities` (`DICT_FQ`), active rows only. Only the amenity target reads it.
- **Legacy gold** (`sgr_visitvn_prd_batch.lh_vv_gold.dbo`, pinned with `VERSION AS OF`). Pins: `poi_master` 1597, `poi_detail` 799, `poi_enrichment_display` 837, `poi_review` 145, `poi_rating` 134, `ai_enriched_poi` 2709.
  - map ← `poi_master`
  - info ← `poi_master`, `poi_detail`, `poi_rating`, `ai_enriched_poi` (all through `vi_key`), and `poi_review` (for `review_count`)
  - multi_lang ← `poi_enrichment_display`, `poi_master`, `ai_enriched_poi`
  - review ← `poi_review`, `poi_rating`
  - amenity ← `poi_detail`, `poi_master`
  - media ← `poi_detail`
  - Every path that reads `mp` now leaves out the losing vi legacy rows (D-03).
- **Target gold that the same notebook reads back:**
  - `MAP_FQ` → `map_rows`
  - `INFO_FQ` → `info_existing`, `parents`, and `prev` for `destination_id`
  - `ML_FQ`, `REV_FQ`, `AMENITY_FQ`, `MEDIA_FQ` → `present_counts` and anti-joins
- **Gold never reads gold:** both notebooks break this by design (question 1).

## Conflicts and questions

The ledger closes the first-pass questions as follows:

| First-pass question | Closed by |
|---|---|
| reach of D-01 | D-03 |
| info `_cmp` and `_vi` | D-04 |
| `destination_id` shape | D-05 |
| several `destination_id` values | D-04 |
| detail and rating duplicates | D-08 |
| multi_lang | D-08 and D-03 |
| review | D-11 and D-13 |
| amenity | D-12 and D-14 |
| enriched stop | D-07 |
| media | D-07 and D-10 |
| registry and DDL impact | no key or column change |

Open items:

1. **Gold reading gold.** Both notebooks read legacy gold and read back their own gold targets. `request.md` keeps the sources unchanged, so this design keeps them and records the deviation. This is not a question for the owner.
2. **Info `rating_count` and `review_count`: mapping doc vs code.**
   - The mapping doc says `poi_master.rating_count` and `poi_rating.total_reviews`.
   - `gilmain` and `lgpmain` overwrite `rating_count` with `poi_rating.total_reviews`, and set `review_count` to a count of `poi_review` rows through `mp`.
   - Under D-03, that count leaves out reviews of the losing vi legacy rows.
   
   Which one is correct? The doc should match before review.
3. **Review rule vs the new flow.** `docs/context/mapping_gld_srv_poi_review.md` §1 says the new flow stops when `slv_3p_poi_rating` has a duplicate `poi_id` and does not pick a row. D-11 says "as the new flow", but D-13 picks a row. This design follows D-13, the later and more specific row. Please confirm that the legacy init is meant to differ from the new flow here.
4. **Media `is_cover` vs the new flow.** In the new flow, `is_cover` is computed after the collapse with one cover per `poi_id` (`mapping_poi_media_info.md` line 15 and the `is_cover` row). D-10 sets `is_cover` to true when any collapsed source row is cover. It does not recompute one cover per `poi_id`. This design follows D-10. Please confirm.
5. **Payload columns with no rule on a later pin.** The current pins show no differences in these columns (D-09):
   - review: `poi_id`, `title`, `review_text`, `rating`, `review_date`, `author_name`, `source_name`
   - amenity: `service_flags`
   - media: `blob_url`, `source_name`
   
   D-07 says several `blob_url` values for one (`media_id`, `poi_id`) would be a separate grain question. The ledger gives no rule for the other columns either. If a later pin shows such a difference, the key cannot hold it (D-02). What should happen then? This design does not define a rule.
