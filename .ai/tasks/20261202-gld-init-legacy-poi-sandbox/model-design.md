# Model design — 20261202-gld-init-legacy-poi-sandbox

## Scope

- Base task: `20261202-gld-init-legacy-poi-sandbox` (`task-state.yaml` status `triage`, signal `data_model_change`).
- `proposal.md`, `problem-analysis.md`, and `requirements-analysis.md` do not exist for this task. The scope comes from `request.md` (verbatim user request, §Scope, §Acceptance criteria) and `decision.md` `## Quyết định hiện hành` rows D-01 to D-06. This design does not cite `proposal.md` `## Dòng thay đổi` or `## ctrl_cfg_schema_registry`, because the file is absent.
- Ledger rows this design implements:
  - D-03: the map source stays `sgr_visitvn_prd_batch.lh_vv_gold.dbo`. Writes go only to the `gld_init_*` tables.
  - D-04: six write tables keep the original schema, grain, and keys. Only the prefix changes from `gld_` to `gld_init_`, and the tables stay in `lh_vv_gold.dbo`.
  - D-05: no `slv_init_*` table. The map reads `ref_dictionary_amenities` from the current `lh_vv_silver`.
  - D-06: no new business columns.
- D-01 and D-02 (notebook style, `p_apply = false`, minimum seed) are notebook concerns. This design covers only the tables they create.
- Out of scope: the scheduled pipeline edges in `NB_SETUP_INITIAL_DDL` `id:init_seed_ctrl`. They are not copied onto `gld_init_*` (D-06, request §Out of scope). Also out of scope: the §2.1 DDL-placement question (decision.md `## Giả định còn lại`, owned by Architecture) and all control flow.

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `lh_vv_gold.dbo.gld_init_poi_legacy_id_map` | gold | One row per `legacy_poi_id`. Key tuple `("legacy_poi_id",)`, from the `write_insert_only(MAP_FQ, …)` call in `NB_SETUP_LEGACY_GOLD_POI` `id:lgpmain`. | New hand-run map notebook (D-01, D-03). Name not yet set; see Q-1. |
| `lh_vv_gold.dbo.gld_init_srv_poi_info` | gold | One row per `poi_id`. Tuple `("poi_id",)`, `write_insert_only(INFO_FQ, …)` in `id:lgpmain`. | Same map notebook |
| `lh_vv_gold.dbo.gld_init_srv_poi_multi_lang` | gold | One row per `(poi_id, lang)`. `write_insert_only(ML_FQ, …)` in `id:lgpmain`. | Same map notebook |
| `lh_vv_gold.dbo.gld_init_srv_poi_review` | gold | One row per `review_id`. `write_insert_only(REV_FQ, …)` in `id:lgpmain`. | Same map notebook |
| `lh_vv_gold.dbo.gld_init_srv_poi_amenity` | gold | One row per `(poi_id, business_sector, amenity_group, amenity_raw)`. `write_insert_only(AMENITY_FQ, …)` in `id:lgpmain`. | Same map notebook |
| `lh_vv_gold.dbo.gld_init_srv_poi_media_gallery` | gold | One row per `(media_id, poi_id)`. `write_insert_only(MEDIA_FQ, …)` in `id:lgpmain`. | Same map notebook |

The INIT notebook (D-02) creates all six tables. None of them has a scheduled node notebook (D-06).

Read-only table, not redefined (D-05): `lh_vv_silver.dbo.ref_dictionary_amenities`. No `slv_init_*` table is defined.

## Keys

The primary and business keys are the `write_insert_only` key tuples in `NB_SETUP_LEGACY_GOLD_POI` `id:lgpmain`, copied without change (D-04). This is not a new key design. The repo DDL declares no enforced PK or FK constraint.

| table | primary / business key | foreign (logical) reference |
|---|---|---|
| `gld_init_poi_legacy_id_map` | `legacy_poi_id` (`STRING NOT NULL`) | None. `poi_id` is derived by formula (below). |
| `gld_init_srv_poi_info` | `poi_id` | `poi_id` comes from the map (`mapping_legacy_gold_to_gld_srv.md` §1 row 1, "poi_id trên map") |
| `gld_init_srv_poi_multi_lang` | `(poi_id, lang)` | `poi_id`, `lang` come from the map (§2 rows 1–2) |
| `gld_init_srv_poi_review` | `review_id`, kept from legacy `poi_review.review_id` (§3 row 1) | `poi_id` → map `poi_id` through the legacy `poi_review.poi_id` (§3 row 2) |
| `gld_init_srv_poi_amenity` | `(poi_id, business_sector, amenity_group, amenity_raw)` | `poi_id` → map, `lang = vi` row (§4 row 1). `(business_sector, amenity_group, amenity_raw)` comes from the matched `ref_dictionary_amenities` row (§4 rows 2–4). |
| `gld_init_srv_poi_media_gallery` | `(media_id, poi_id)` | `poi_id` and `source_name` → the same map row, `lang = vi` (§5 rows 2–3) |

Sources for the `poi_id` formula:
- Third party: `AGENTS.md` §7, `poi_id = uuid_format(md5(concat(source_name, source_id)))` (`HASH_MD5_UUID`). The `google` row of `mapping_legacy_gold_to_gld_srv.md` (preamble table) uses `md5(concat('google', source_id))`, formatted 8-4-4-4-12.
- Partner: `AGENTS.md` §7, `uuid_format(md5(concat(id, 'partner')))`. The `partner_portal` → `partner` row of the same mapping table uses `md5(concat(source_id, 'partner'))`, formatted 8-4-4-4-12.
- `poi_id` is not copied from `poi_master.poi_id` (mapping doc preamble). It never includes language (`AGENTS.md` §7).

## Columns

All columns are affected, because every table is new. Names, types, and nullability are copied from `NB_SETUP_INITIAL_DDL` `id:init_tables` for the five serving tables, and from `NB_CREATE_DDL` `id:legacyidpy` `MAP_COLS` for the map. `load_origin STRING` comes only from `id:legacyidpy` `OWNER`, added to every table in `OWNER_TABLES`. The ADD COLUMNS path makes it nullable. Each rule also inherits D-04 (copied schema) and D-06 (no new business column). "Map §n #k" means `mapping_legacy_gold_to_gld_srv.md` section n, row k.

### gld_init_poi_legacy_id_map

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| gld_init_poi_legacy_id_map | legacy_poi_id | STRING | no | legacy gold; field not shown in the read files (Q-2) | `MAP_COLS`; key; D-04 |
| gld_init_poi_legacy_id_map | lang | STRING | yes | not shown (Q-2) | `MAP_COLS`; D-04 |
| gld_init_poi_legacy_id_map | legacy_ingestion_source | STRING | yes | `poi_master.ingestion_source` (mapping preamble) | `MAP_COLS`; D-04 |
| gld_init_poi_legacy_id_map | source_id | STRING | yes | `poi_master.source_id` (mapping preamble) | `MAP_COLS`; D-04 |
| gld_init_poi_legacy_id_map | source_name | STRING | yes | `poi_master.ingestion_source` | `google` stays `google`; `partner_portal` becomes `partner` (mapping preamble table); D-04 |
| gld_init_poi_legacy_id_map | poi_id | STRING | yes | `poi_master.source_id`, `ingestion_source` | Formula in `## Keys` (`AGENTS.md` §7, mapping preamble); D-04 |
| gld_init_poi_legacy_id_map | poi_id_status | STRING | no | not shown (Q-2) | `MAP_COLS`; D-04 |

`load_origin` is not added to the map, because the map is not in `OWNER_TABLES`.

### gld_init_srv_poi_info

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| gld_init_srv_poi_info | poi_id | STRING | no | map `poi_id` | Map §1 #1 |
| gld_init_srv_poi_info | poi_name | STRING | yes | `poi_master.poi_name` | Map §1 #2 |
| gld_init_srv_poi_info | source_name | STRING | yes | `poi_master.ingestion_source` | Map §1 #3 |
| gld_init_srv_poi_info | business_sector | STRING | yes | `poi_master.business_sector` | Map §1 #4 |
| gld_init_srv_poi_info | business_category | STRING | yes | `poi_master.business_category` | Map §1 #5 |
| gld_init_srv_poi_info | subcategory_tags | STRING | yes | `poi_master.subcategory_tags` | Map §1 #6 |
| gld_init_srv_poi_info | destination_id | STRING | yes | `poi_master.destination_ids` | Map §1 #7 |
| gld_init_srv_poi_info | destination_name | STRING | yes | `poi_master.destination_names` | Map §1 #8 |
| gld_init_srv_poi_info | full_address | STRING | yes | `poi_detail.poi_address_json` | Map §1 #9 |
| gld_init_srv_poi_info | old_address | STRING | yes | `ai_enriched_poi.address_line_2` | Map §1 #10 |
| gld_init_srv_poi_info | street | STRING | yes | `poi_detail.poi_address_json` | Map §1 #11 |
| gld_init_srv_poi_info | ward | STRING | yes | `poi_detail.poi_address_json` | Map §1 #12 |
| gld_init_srv_poi_info | district | STRING | yes | `poi_master.district` | Map §1 #13 |
| gld_init_srv_poi_info | city | STRING | yes | `poi_detail.poi_address_json` | Map §1 #14 |
| gld_init_srv_poi_info | country_code | STRING | yes | `poi_detail.poi_address_json` | Map §1 #15 |
| gld_init_srv_poi_info | postal_code | STRING | yes | `poi_detail.poi_address_json` | Map §1 #16 |
| gld_init_srv_poi_info | lat | DOUBLE | yes | `poi_detail.poi_address_json` | Map §1 #17 |
| gld_init_srv_poi_info | lng | DOUBLE | yes | `poi_detail.poi_address_json` | Map §1 #18 |
| gld_init_srv_poi_info | phone | STRING | yes | `poi_detail.poi_contact_json` | Map §1 #19 |
| gld_init_srv_poi_info | email | STRING | yes | `poi_detail.poi_contact_json` | Map §1 #20 |
| gld_init_srv_poi_info | website_url | STRING | yes | `poi_detail.poi_contact_json` | Map §1 #21 |
| gld_init_srv_poi_info | operating_status | STRING | yes | `poi_master.operating_status` | Map §1 #22 |
| gld_init_srv_poi_info | is_verified | BOOLEAN | yes | `poi_master.is_verified` | Map §1 #23 |
| gld_init_srv_poi_info | is_recommended | BOOLEAN | yes | `poi_master.is_recommended` | Map §1 #24 |
| gld_init_srv_poi_info | is_bookable | BOOLEAN | yes | `poi_master.is_bookable` | Map §1 #25 |
| gld_init_srv_poi_info | is_active | BOOLEAN | yes | constant | Map §1 #26 |
| gld_init_srv_poi_info | operating_hours | STRING | yes | `poi_detail.poi_content_json` | Map §1 #27 |
| gld_init_srv_poi_info | holiday_exceptions | STRING | yes | `poi_detail.poi_opening_hours_json` | Map §1 #28 |
| gld_init_srv_poi_info | rating_overall | DECIMAL(4,2) | yes | `poi_master.rating_overall` | Map §1 #29 |
| gld_init_srv_poi_info | rating_count | INT | yes | `poi_master.rating_count` | Map §1 #30 |
| gld_init_srv_poi_info | review_count | INT | yes | `poi_rating.total_reviews` | Map §1 #31 |
| gld_init_srv_poi_info | price_level | INT | yes | `ai_enriched_poi.price_level` | Map §1 #32 |
| gld_init_srv_poi_info | price_min | DECIMAL(18,2) | yes | `ai_enriched_poi.price_min` | Map §1 #33 |
| gld_init_srv_poi_info | price_max | DECIMAL(18,2) | yes | `ai_enriched_poi.price_max` | Map §1 #34 |
| gld_init_srv_poi_info | cover_id | STRING | yes | `poi_detail.poi_media_json` | Map §1 #35 |
| gld_init_srv_poi_info | cover_blob_url | STRING | yes | `poi_detail.poi_media_json` | Map §1 #36 |
| gld_init_srv_poi_info | row_hash | STRING | yes | computed | Map §1 #37; naming §5.2 |
| gld_init_srv_poi_info | created_at | TIMESTAMP | yes | init time | Map §1 #38 |
| gld_init_srv_poi_info | updated_at | TIMESTAMP | yes | init time | Map §1 #39 |
| gld_init_srv_poi_info | deleted_at | TIMESTAMP | yes | NULL | Map §1 #40 |
| gld_init_srv_poi_info | load_origin | STRING | yes | constant | `id:legacyidpy` `OWNER`; Map §1 #41 |

### gld_init_srv_poi_multi_lang

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| gld_init_srv_poi_multi_lang | poi_id | STRING | no | map `poi_id` | Map §2 #1 |
| gld_init_srv_poi_multi_lang | lang | STRING | no | `poi_master.lang` through the map | Map §2 #2 |
| gld_init_srv_poi_multi_lang | poi_name | STRING | yes | `poi_master.poi_name` | Map §2 #3 |
| gld_init_srv_poi_multi_lang | source_name | STRING | yes | map `source_name` | Map §2 #4 |
| gld_init_srv_poi_multi_lang | time_to_spend | STRING | yes | `poi_enrichment_display.time_to_spend` | Map §2 #5 |
| gld_init_srv_poi_multi_lang | best_time | STRING | yes | `poi_enrichment_display.best_time` | Map §2 #6 |
| gld_init_srv_poi_multi_lang | cost | STRING | yes | `poi_enrichment_display.cost` | Map §2 #7 |
| gld_init_srv_poi_multi_lang | description | STRING | yes | `poi_enrichment_display.description` | Map §2 #8 |
| gld_init_srv_poi_multi_lang | experience | STRING | yes | `poi_enrichment_display.experiences` | Map §2 #9 |
| gld_init_srv_poi_multi_lang | story | STRING | yes | `ai_enriched_poi.story` | Map §2 #10 |
| gld_init_srv_poi_multi_lang | local_tips | STRING | yes | `ai_enriched_poi.local_tips_or_neighborhood` | Map §2 #11 |
| gld_init_srv_poi_multi_lang | review_summary | STRING | yes | `ai_enriched_poi.ref_review_summary` | Map §2 #12 |
| gld_init_srv_poi_multi_lang | row_hash | STRING | yes | computed | Map §2 #13 |
| gld_init_srv_poi_multi_lang | created_at | TIMESTAMP | yes | init time | Map §2 #14 |
| gld_init_srv_poi_multi_lang | updated_at | TIMESTAMP | yes | init time | Map §2 #15 |
| gld_init_srv_poi_multi_lang | deleted_at | TIMESTAMP | yes | NULL | Map §2 #16 |
| gld_init_srv_poi_multi_lang | load_origin | STRING | yes | constant | `id:legacyidpy` `OWNER`; Map §2 #17 |

### gld_init_srv_poi_review

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| gld_init_srv_poi_review | review_id | STRING | no | `poi_review.review_id` | Map §3 #1 |
| gld_init_srv_poi_review | poi_id | STRING | yes | map `poi_id` | Map §3 #2 |
| gld_init_srv_poi_review | rating_overall | DECIMAL(4,2) | yes | `poi_rating.overall` | Map §3 #3 |
| gld_init_srv_poi_review | rating_count | BIGINT | yes | `poi_rating.total_reviews` | Map §3 #4 |
| gld_init_srv_poi_review | title | STRING | yes | `poi_review.title` | Map §3 #5 |
| gld_init_srv_poi_review | review_text | STRING | yes | `poi_review.review_text` | Map §3 #6 |
| gld_init_srv_poi_review | rating | DECIMAL(4,2) | yes | `poi_review.rating` | Map §3 #7 |
| gld_init_srv_poi_review | review_date | STRING | yes | `poi_review.review_date` | Map §3 #8 |
| gld_init_srv_poi_review | author_name | STRING | yes | `poi_review.reviewer_name` | Map §3 #9 |
| gld_init_srv_poi_review | source_name | STRING | yes | `poi_review.source`, else map `source_name` | Map §3 #10 |
| gld_init_srv_poi_review | row_hash | STRING | yes | NULL on init rows | Map §3 #11 |
| gld_init_srv_poi_review | created_at | TIMESTAMP | yes | init time | Map §3 #12 |
| gld_init_srv_poi_review | updated_at | TIMESTAMP | yes | init time | Map §3 #13 |
| gld_init_srv_poi_review | deleted_at | TIMESTAMP | yes | NULL | Map §3 #14 |
| gld_init_srv_poi_review | load_origin | STRING | yes | constant | `id:legacyidpy` `OWNER`; Map §3 #15 |

### gld_init_srv_poi_amenity

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| gld_init_srv_poi_amenity | poi_id | STRING | no | map `poi_id` (`lang = vi`) | Map §4 #1 |
| gld_init_srv_poi_amenity | business_sector | STRING | no | `ref_dictionary_amenities.business_sector` | Map §4 #2; D-05 |
| gld_init_srv_poi_amenity | amenity_group | STRING | no | `ref_dictionary_amenities.amenity_group` | Map §4 #3; D-05 |
| gld_init_srv_poi_amenity | amenity_raw | STRING | no | `ref_dictionary_amenities.amenity_raw` | Map §4 #4; D-05 |
| gld_init_srv_poi_amenity | amenity | STRING | yes | `ref_dictionary_amenities.amenity` | Map §4 #5; D-05 |
| gld_init_srv_poi_amenity | amenity_en | STRING | yes | `ref_dictionary_amenities.amenity_en` | Map §4 #6; D-05 |
| gld_init_srv_poi_amenity | amenity_vi | STRING | yes | `ref_dictionary_amenities.amenity_vi` | Map §4 #7; D-05 |
| gld_init_srv_poi_amenity | service_flags | STRING | yes | `ref_dictionary_amenities.service_flags` | Map §4 #8; D-05 |
| gld_init_srv_poi_amenity | row_hash | STRING | yes | NULL on init rows | Map §4 #9 |
| gld_init_srv_poi_amenity | created_at | TIMESTAMP | yes | init time | Map §4 #10 |
| gld_init_srv_poi_amenity | updated_at | TIMESTAMP | yes | init time | Map §4 #11 |
| gld_init_srv_poi_amenity | deleted_at | TIMESTAMP | yes | NULL | Map §4 #12 |
| gld_init_srv_poi_amenity | load_origin | STRING | yes | constant | `id:legacyidpy` `OWNER_TABLES`; Map §4 note below the table (see C-2) |

### gld_init_srv_poi_media_gallery

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| gld_init_srv_poi_media_gallery | media_id | STRING | no | `poi_detail.poi_media_json` | Map §5 #1 |
| gld_init_srv_poi_media_gallery | poi_id | STRING | yes | map `poi_id` (`lang = vi`) | Map §5 #2 |
| gld_init_srv_poi_media_gallery | source_name | STRING | yes | map `source_name` | Map §5 #3 |
| gld_init_srv_poi_media_gallery | photo_api_uri | STRING | yes | not loaded | Map §5 #4 |
| gld_init_srv_poi_media_gallery | display_order | INT | yes | not loaded | Map §5 #5 |
| gld_init_srv_poi_media_gallery | width_px | INT | yes | not loaded | Map §5 #6 |
| gld_init_srv_poi_media_gallery | height_px | INT | yes | not loaded | Map §5 #7 |
| gld_init_srv_poi_media_gallery | photographer | STRING | yes | not loaded | Map §5 #8 |
| gld_init_srv_poi_media_gallery | blob_url | STRING | yes | `poi_detail.poi_media_json` | Map §5 #9 |
| gld_init_srv_poi_media_gallery | thumbnail_url | STRING | yes | not loaded | Map §5 #10 |
| gld_init_srv_poi_media_gallery | is_cover | BOOLEAN | yes | `poi_detail.poi_media_json` | Map §5 #11 |
| gld_init_srv_poi_media_gallery | is_active | BOOLEAN | yes | constant | Map §5 #12 |
| gld_init_srv_poi_media_gallery | row_hash | STRING | yes | NULL on init rows | Map §5 #13 |
| gld_init_srv_poi_media_gallery | created_at | TIMESTAMP | yes | init time | Map §5 #14 |
| gld_init_srv_poi_media_gallery | updated_at | TIMESTAMP | yes | init time | Map §5 #15 |
| gld_init_srv_poi_media_gallery | deleted_at | TIMESTAMP | yes | NULL | Map §5 #16 |
| gld_init_srv_poi_media_gallery | load_origin | STRING | yes | constant | `id:legacyidpy` `OWNER_TABLES`; Map §5 intro (see C-2) |

## Lineage

No bronze reads in any table. No `slv_init_*` table is written or read (D-05). The map notebook writes all six targets under `<p_target_ws>.lh_vv_gold.dbo` (`id:lgpconst` `TARGET_WS`). Old gold is `OLD = sgr_visitvn_prd_batch.lh_vv_gold.dbo` (`id:lgpconst`, D-03).

| target | bronze | silver | gold read |
|---|---|---|---|
| `gld_init_poi_legacy_id_map` | none | none | old gold `poi_master` (`source_id`, `ingestion_source`; mapping preamble) |
| `gld_init_srv_poi_info` | none | none | old gold `poi_master`, `poi_detail`, `poi_rating`, `ai_enriched_poi` (Map §1). Also `gld_init_poi_legacy_id_map` for `poi_id`. |
| `gld_init_srv_poi_multi_lang` | none | none | old gold `poi_master`, `poi_enrichment_display`, `ai_enriched_poi` (Map §2). Also `gld_init_poi_legacy_id_map`. |
| `gld_init_srv_poi_review` | none | none | old gold `poi_review`, `poi_rating` (Map §3). Also `gld_init_poi_legacy_id_map`. |
| `gld_init_srv_poi_amenity` | none | `lh_vv_silver.dbo.ref_dictionary_amenities` (current silver, read only; D-05, `id:lgpconst` `DICT_FQ`) | old gold `poi_detail`, `poi_master` (Map §4). Also `gld_init_poi_legacy_id_map`. |
| `gld_init_srv_poi_media_gallery` | none | none | old gold `poi_detail` (Map §5). Also `gld_init_poi_legacy_id_map`. |

Every target reads gold: external old gold for all six, and `gld_init_poi_legacy_id_map` for the five serving tables. The rule "gold never reads gold" therefore does not hold. This is recorded as C-1 and not redesigned.

## Conflicts and questions

1. C-1 — Gold reads gold, which conflicts with platform invariant `AGENTS.md` §7 ("Gold does not read other gold"). D-03 keeps the old-gold source `sgr_visitvn_prd_batch.lh_vv_gold.dbo`. The five serving `gld_init_*` tables also take `poi_id` and `source_name` from `gld_init_poi_legacy_id_map`. Both behaviours come from the original `NB_SETUP_LEGACY_GOLD_POI` and are kept by D-03. Architecture or the user must record this as an accepted deviation for a hand-run sandbox. This design does not redesign the read.
2. C-2 — `load_origin` scope conflicts across sources:
   - `NB_CREATE_DDL` `id:legacyidpy` `OWNER_TABLES` lists all five serving tables.
   - The `legacyidmd` markdown and the code comment in `id:legacyidpy` say "ba bảng" / info, multi_lang, review.
   - The `mapping_legacy_gold_to_gld_srv.md` preamble says amenity and media have no `load_origin`, but §4 (note below the table) and §5 (intro) say they have it.

   This design follows `OWNER_TABLES` (code): `load_origin STRING`, nullable, on all five `gld_init_srv_*` tables and not on the map. Please confirm.
3. C-3 — Is `load_origin` a business column? `id:init_tables` (current spec) does not list `load_origin`. It exists only through `id:legacyidpy`. D-06 forbids new business columns. This design treats `load_origin` as an existing technical column of the original tables, so it is kept to match "schema giữ nguyên" (D-04). Please confirm the INIT DDL should include it.
4. C-4 — Silver workspace for `ref_dictionary_amenities`: `mapping_legacy_gold_to_gld_srv.md` §4 names `sgr_visitvn_dev.lh_vv_silver.dbo.ref_dictionary_amenities`. `id:lgpconst` uses `{TARGET_WS}.lh_vv_silver.dbo.ref_dictionary_amenities`. D-05 says "lh_vv_silver hiện tại". Confirm the read follows `TARGET_WS`, as the code does.
5. Q-1 — The new map notebook name and the INIT notebook name are not set in `request.md` or `decision.md`. The node-notebook column above leaves them open. Naming must follow `02_NAMING_CONVENTION.md` §2 (`NB_SETUP_<LUỒNG>`).
6. Q-2 — For `gld_init_poi_legacy_id_map`, the files read show only the type and nullability of `legacy_poi_id`, `lang`, and `poi_id_status` (`MAP_COLS`). They do not show the source field or rule. The rule and allowed values for `poi_id_status` are also not shown. The values are copied by D-03 (same map logic) and are not defined here. The Architect should cite the map build in `id:lgpmain` if a rule is needed.
7. Q-3 — Media key versus nullability: the key tuple is `(media_id, poi_id)`, but `id:init_tables` declares `poi_id` nullable in `gld_srv_poi_media_gallery`. The same pattern applies to `poi_id` in `gld_srv_poi_review`. The schema is kept as-is per D-04. This item only flags that a key column is nullable.
8. Q-4 — `row_hash` is NULL on init rows for review, amenity, and media (Map §3 #11, §4 #9, §5 #13). `02_NAMING_CONVENTION.md` §5.2 defines `row_hash = sha2(to_json(struct(cột nghiệp vụ)), 256)` for gold. This is kept from the original logic (D-03) and is not changed here.
9. Q-5 — `02_NAMING_CONVENTION.md` §2.1 says new DDL goes into both `NB_SETUP_INITIAL_DDL` and `NB_CREATE_DDL`. The INIT-notebook placement is still open in `decision.md` `## Giả định còn lại`. Architecture owns it. This design does not depend on the answer.
