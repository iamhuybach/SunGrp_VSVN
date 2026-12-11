# Model design: 20261210-amenity-consumer-cutover

## Scope

Base task: `20261210-amenity-consumer-cutover` (T2). It covers cutover steps 5–8 of `docs/context/master-data-amentity/amenity_design.md` §11 for every consumer in §9 "Consumer phải sửa", except `services/data-serving-service`, which belongs to T3 (`request.md` Scope; ledger D-01).

Model sources:

- **No proposal.** This task has no `proposal.md`, `problem-analysis.md` or `requirements-analysis.md`. This design therefore cannot cite `proposal.md` `## Dòng thay đổi` or `## ctrl_cfg_schema_registry`. See conflict item 1.
- **Design document.** `amenity_design.md`:
  - §7: the dictionary, plus the old-to-new column table;
  - §8: lookup rules, D-92 fallback, D-97 sector label, aggregation to the key;
  - §9: downstream tables and consumers;
  - §11: steps 5–8.
- **Request.** `request.md`: Scope and Acceptance criteria.
- **Task ledger** (`decision.md` `## Quyết định hiện hành`):
  - D-01: scope;
  - D-04: Copy Job and PostgreSQL dependants move to T3, and block the `apps` step;
  - EV-V5;
  - EV-V7;
  - EV-P03: edges, `wm_e__`, runtime columns, counts.
- **Design-lock rows, cited and not changed.** D-10, D-17, D-19, D-30, D-35, D-41, D-42, D-43, D-44, D-48, D-49, D-50, D-58, D-64, D-65, D-69, D-70, D-71, D-77, D-78, D-80, D-82, D-84, D-85, D-91, D-92, D-94, D-95, D-96, D-97, as §7–§11 quote them.
- **T1.** `20261208-amenity-policy-master-ingest/model-design.md` defines the `slv_ref_dictionary_amenities` entity. This design uses it as an input and does not change it. `r04_step4_compare.md` h5, h5' and Duyệt give the expected place-type effect: 97 POI move to fallback, and 534 POI move from `other` to a match.
- **Runtime facts.** `evidence/results/p03_state.txt` (P03 + P04), `p01_v5.txt` and `p02_v7.txt`.
- **Repo facts.**
  - `docs/context/mapping_gld_srv_poi_amenity.md` and `mapping_gld_srv_poi_info.md` describe the current state.
  - `sql/postgres/gld_srv_serve.pg.sql` contains the `apps.srv_poi_info` and `apps.srv_poi_amenity` blocks.
  - I did not read `notebooks/NB_CREATE_DDL.ipynb`: this run has no shell for `scripts/vv.py show` (item 2). The "current" columns below therefore come from the P03/P04 runtime columns and the mapping docs.

Out of scope: T1 objects (dictionary node, master pipeline, portal), `services/data-serving-service`, the D-87 backlog, and every invariant, ordering, watermark, recovery and rollout decision (Architect).

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | Silver reference. Input only; owned by T1; unchanged | One active map row × one `lang`. Place type rows (`is_category = true`) and amenity rows (`is_category = false`) share the table (§7, D-96) | `NB_SLV_REF_DICTIONARY_AMENITIES`, `PL_VV_TRANS_SLV_TO_ENR_15M` (T1) |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | Silver | Unchanged by this task. Rows carry `poi_id` and `language_code`, and one `poi_id` can have several `language_code` rows (r04 h4 note). The key is not shown in the files read (item 6) | `NB_SLV_POI_ENTITY_NON_ENRICH`, `PL_VV_TRANS_SLV_TO_ENR_15M`, `RECOMPUTE` |
| `lh_vv_silver.dbo.slv_poi_amenity` | Silver | Current: (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`), one row per raw value. Target: one POI × one amenity value × one `lang` (§9, D-41) | `NB_SLV_POI_AMENITY`, `PL_VV_TRANS_SLV_TO_ENR_15M`, `RECOMPUTE` |
| `lh_vv_gold.dbo.gld_srv_poi_amenity` | Gold serving | Target grain is the same as `slv_poi_amenity` (§9). It also holds legacy rows that the node does not produce: 122,848 rows vs 42,552 in silver (P03 3b) | `NB_GLD_SRV_POI_AMENITY`, `PL_VV_TRANS_SLV_TO_GLD_1H` (edge 96). Legacy rows: `NB_SETUP_LEGACY_GOLD_POI` |
| `lh_vv_gold.dbo.gld_init_srv_poi_amenity` | Gold init (setup) | Same columns as `gld_srv_poi_amenity` (P03 3a). Target is the same grain and columns as the new `gld_srv_poi_amenity` (§9 `NB_SETUP_GLD_INIT_DDL` row). 33,987 rows (P03 3b) | DDL: `NB_SETUP_GLD_INIT_DDL`. Rows: `NB_SETUP_GLD_INIT_LEGACY_POI`. No `ctrl_mng_pipeline_config` edge and no `wm_e__` row (P03 1b) |
| `lh_vv_gold.enr.gld_enr_poi_info` | Gold enrichment (schema `enr`) | Unchanged. 23,283 rows, equal to the entity row count (P03 3b). It has `language_code` (P04). The key is not shown in the files read (item 6) | `NB_ENR_POI_INFO` (cell `36415d3b`), `PL_VV_TRANS_SLV_TO_ENR_15M` |
| `lh_vv_gold.dbo.gld_srv_poi_info` | Gold serving | Unchanged: one row per `poi_id`, MERGE by `poi_id` (`mapping_gld_srv_poi_info.md` §1.1). Holds legacy rows: 60,136 vs 23,283 in the entity table (P03) | `NB_GLD_SRV_POI_INFO` (`srvinfobuild`), `PL_VV_TRANS_SLV_TO_GLD_30M`. Legacy rows: `NB_SETUP_LEGACY_GOLD_POI` |
| `lh_vv_gold.dbo.gld_init_srv_poi_info` | Gold init (setup) | Same columns as `gld_srv_poi_info` (P03 3a); 26,799 rows | DDL: `NB_SETUP_GLD_INIT_DDL`. Rows: `NB_SETUP_GLD_INIT_LEGACY_POI`. No edge and no `wm_e__` row |
| `apps.srv_poi_amenity` | PostgreSQL serving | Target grain is the same as `gld_srv_poi_amenity` (§9) | None in the repo. Gold → `apps` Copy Job; its configuration is unknown (D-04, EV-V7) |
| `apps.srv_poi_info` | PostgreSQL serving | Unchanged: one row per `poi_id` (repo PK `poi_id`) | Same Copy Job, unknown (D-04) |
| `lh_vv_silver.dbo.ref_dictionary_amenities` | Silver reference (legacy) | **Removed** at step 8 (§11, D-40). Current: 175 rows (P03 2b) | Seeded by `NB_SETUP_INITIAL_DDL` / `NB_CREATE_DDL` (§9). Edge 63 → `slv_poi_amenity` |
| `lh_vv_silver.dbo.ref_dictionary_place_type` | Silver reference (legacy) | **Removed** at step 8. Current: 387 rows (P03 2b) | Same. Edge 66 → `slv_poi_entity_non_enrich` |

Control rows in `ctrl_mng_pipeline_config`: there is no schema change. Only `is_active` changes on existing rows (§7 edges, §11 step 6, EV-P03).

| id | pipeline | src → trg | current `is_active` | target |
|---|---|---|---|---|
| 63 | `PL_VV_TRANS_SLV_TO_ENR_15M` | `ref_dictionary_amenities` → `slv_poi_amenity` | 1 | 0 |
| 66 | `PL_VV_TRANS_SLV_TO_ENR_15M` | `ref_dictionary_place_type` → `slv_poi_entity_non_enrich` | 1 | 0 |
| 130 | `PL_VV_TRANS_SLV_TO_ENR_15M` | `slv_ref_dictionary_amenities` → `slv_poi_entity_non_enrich` | 0 | 1 |
| 131 | `PL_VV_TRANS_SLV_TO_ENR_15M` | `slv_ref_dictionary_amenities` → `slv_poi_amenity` | 0 | 1 |
| 78 | `PL_VV_TRANS_SLV_TO_ENR_15M` | `slv_poi_amenity` → `gld_enr_poi_info` | 1 | Open (item 9) |

These `wm_e__` rows exist per target today (P03 1b). This design records them as facts. Which of them to delete is the Architect's decision (§11 step 6).

- `slv_poi_amenity`: 5 rows. Sources: `ref_dictionary_amenities`, `slv_3p_poi_amenity`, `slv_pn_business_service_i18ns`, `slv_pn_business_services`, `slv_poi_entity_non_enrich`.
- `slv_poi_entity_non_enrich`: 7 rows. Sources: `ref_dictionary_place_type`, `slv_3p_poi`, `slv_3p_poi_address`, `slv_3p_poi_contact`, `slv_3p_poi_opening_hours`, `slv_pn_business_service_i18ns`, `slv_pn_business_services`.
- `gld_enr_poi_info`: 9 rows, including one for inactive edge 54.
- `gld_srv_poi_amenity`: 1 row (`slv_poi_amenity`).
- `gld_srv_poi_info`: 7 rows.
- `gld_init_srv_poi_*`: no rows.
- Edges 130 and 131: no rows.

## Keys

`poi_id` stays the same and never contains a language (`AGENTS.md` §7; §9). Formula sources:

- Third party (google, including bronze `sgm` renamed to `google`): `uuid_format(md5(concat(source_name, source_id)))` (`AGENTS.md` §7, as quoted in the T1 model design). The amenity mapping doc writes it as `HASH_MD5_UUID(source_name, source_id)`, taken from `slv_3p_poi_amenity.poi_id`.
- Partner: `uuid_format(md5(concat(id, 'partner')))` (`AGENTS.md` §7). The amenity mapping doc writes it as `uuid_md5(business_service_id, 'partner')`.
- Legacy rows: the key is the `poi_id` that `NB_SETUP_LEGACY_GOLD_POI` / `NB_SETUP_GLD_INIT_LEGACY_POI` write. The files read do not show that formula (item 12).

**`slv_ref_dictionary_amenities`** (T1, unchanged)

- Primary key: (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`) (§7, D-66, D-91). `is_category` is not part of the key.
- Foreign keys: none enforced.

**`slv_poi_amenity`, `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`, `apps.srv_poi_amenity`**

- Current primary / MERGE key: (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`). Sources: the amenity mapping doc, and the `apps` PK in the repo.
- Target primary / MERGE key: (`poi_id`, `enum_group_code`, `enum_code`, `lang`) (§9, D-41, D-58, D-70). `NodeSpec.pk` of `NB_SLV_POI_AMENITY` and `NB_GLD_SRV_POI_AMENITY`; PK of `apps.srv_poi_amenity` (§9 PostgreSQL row).
- `business_sector` leaves the key and stays as a non-key column holding the code (§9).
- Logical reference, not enforced: (`enum_group_code`, `enum_code`, `lang`) → `slv_ref_dictionary_amenities` rows with `is_category = false`.
- Aggregation (§8 "Gộp về khóa"):
  - after lookup, rows are aggregated to the target key;
  - when two raw values map to one value, one row per `lang` is written;
  - each consumer keeps its own duplicate-key `QualityGateError` (§8).
- Raw values without a dictionary row produce no row (D-48).

**`slv_poi_entity_non_enrich`, `gld_enr_poi_info`**

- Key unchanged; not shown in the files read (item 6).
- `business_category_code` is not a key column.

**`gld_srv_poi_info`, `gld_init_srv_poi_info`, `apps.srv_poi_info`**

- Key unchanged: `poi_id` (mapping §1.1; repo `apps` PK).
- `business_category_code` is not a key column.

**D-97 sector label relation** (inside `NB_SLV_POI_ENTITY_NON_ENRICH`, not persisted)

- Key: (`business_sector_code`, `lang`). One row per pair.
- `business_sector` = `min(business_sector)` over all live dictionary rows with that pair, both `is_category` values, using Spark binary string order.
- It is aggregated before the join with the POI, so the join does not multiply rows (§8, D-97).

## Columns

The type column shows Lakehouse / PostgreSQL. Current types are the P03/P04 SQL-endpoint types (`varchar` = Spark `STRING`) and the repo PostgreSQL DDL. "NN" = not nullable. "—" = not applicable.

### Amenity tables (`slv_poi_amenity`, `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`, `apps.srv_poi_amenity`)

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| all four | `poi_id` | `STRING` / `text` | no | silver: `slv_3p_poi_amenity.poi_id` (google), partner formula; gold: `slv_poi_amenity`; init: legacy notebook | §9 row `poi_id`; key; formulas in `## Keys` |
| all four | `business_sector` | `STRING` / `text` | current: NN (key). Target: not stated (item 7) | dictionary `business_sector_code` of the matched row | §9 "giữ tên, vẫn là mã"; leaves the key |
| all four | `enum_group_code` | `STRING` / `text` | no | dictionary, `is_category = false` | §9; key; replaces the old code column `amenity_group` (§7 old→new) |
| all four | `enum_code` | `STRING` / `text` | no | dictionary | §9; key; replaces `amenity` |
| all four | `lang` | `STRING` / `text` | no | dictionary `lang` | §9; key; D-10, D-41 |
| all four | `amenity_group` | `STRING` / `text` | current: NN (key, code). Target: not stated (item 7) | dictionary `amenity_group`, the label for `lang` | §9 "nay là nhãn"; D-57. Same name, new meaning |
| all four | `enum_label` | `STRING` / `text` | not stated (item 7) | dictionary `enum_label` for `lang` | §9; replaces `amenity_en`, `amenity_vi` |
| all four | `amenity_raw` | `STRING` / `text` | current NN (key) | — | **Dropped** (§9, D-50, D-65, D-70) |
| all four | `amenity` | `STRING` / `text` | current nullable | — | **Dropped** (§9) |
| all four | `amenity_en`, `amenity_vi` | `STRING` / `text` | current nullable | — | **Dropped** (§9) |
| all four | `service_flags` | `STRING` / `text` | current nullable | — | **Dropped** (§9, D-50) |
| all four | `row_hash`, `created_at`, `updated_at`, `deleted_at` | `STRING`, `TIMESTAMP` ×3 / `text`, `timestamp` ×3 | yes | node library (`sql_merge_target`) | §9 "không đổi"; `02_NAMING_CONVENTION.md` §5.2 |
| `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity` | `load_origin` | `STRING` (runtime `varchar`) | runtime nullable | legacy notebooks / runtime | Runtime fact (P03 3a). Not in the §9 column table and not in the repo `apps` DDL. Item 10 |
| `apps.srv_poi_amenity` | `ingestion_ts` | `timestamp without time zone` | yes | PostgreSQL only; no writer in the repo | Kept (§9 "Cột kỹ thuật riêng … giữ nguyên"; exception D-3 of `20261116-srv-poi-info-is-active`) |

The amenity values that `slv_poi_amenity` reads come from `slv_ref_dictionary_amenities` with `is_category = false` (§8). Two branches:

- **Google** (D-69):
  - `source_name = 'google'`;
  - `map_type` = `gg_bool` (a leaf key of `source_flags_json` with value `true`) or `gg_type` (each element of `types_json`);
  - filtered to the POI's sector.
- **Partner** (D-64):
  - `source_name = 'partner'`, `map_type = 'enum'`, value `trim()`;
  - filtered to the POI's sector;
  - the payload path is not given in §8 (item 11).

`FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` and `resolve_condition` are removed (§8, D-43).

### Entity and info chain

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `slv_poi_entity_non_enrich` | `business_category_code` | `STRING` | yes | **Match:** `enum_code` of the matched dictionary row with `is_category = true`. **No match** (D-92): the POI's `business_sector_code`. **Google branch, sector without a label:** `other` | **Added** (§9 entity row; D-71, D-95, D-96; §8 "Không khớp"). Partner POI with NULL sector → NULL (§8, accepted) |
| `slv_poi_entity_non_enrich` | `business_category` | `STRING` | yes | **Match:** `enum_label` of the matched row at `lang = 'en'`. **No match:** D-97 sector label at (`business_sector_code`, `'en'`). **Google, no label:** `other` | Rule changed (§9; D-82, D-92, D-96, D-97; §8) |
| `slv_poi_entity_non_enrich` | `business_sector` | `STRING` | yes | Google: `business_sector_code` of the matched place type row (D-42). Partner: current source | §9 "`business_sector` = mã" |
| `slv_poi_entity_non_enrich` | `category_group`, `range_low_min` (int), `range_high_min` (int), `avg_range_min` (int), `candidate_best_time_code`, `canonical_candidate`, `business_category_vi` | as in runtime (P03 2a) | yes | — | **Dropped** (§9; D-30, D-50, D-71) |
| `gld_enr_poi_info` | `business_category_code` | `STRING` | yes | `slv_poi_entity_non_enrich.business_category_code` | **Added** (§9; D-95) |
| `gld_enr_poi_info` | `business_category_vi`, `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`, `service_flag` | as in P04 | yes | — | **Dropped** (§9; D-50, D-71, D-95). The `service_flag` derivation (`service_flags`, `_service_flag`) is removed with it |
| `gld_srv_poi_info` | `business_category_code` | `STRING` | yes | `slv_poi_entity_non_enrich.business_category_code`, 1-1 | **Added** (§9; D-95). In `ENT_COLS`, `ENTITY_OUT_COLS` and `OUT_COLS` |
| `gld_srv_poi_info` | `business_category` | `STRING` | yes | entity `business_category`, 1-1 | Unchanged mapping (mapping §1.2). Values follow the new entity rule |
| `gld_srv_poi_info` | all other columns | unchanged (P03 3a) | unchanged | unchanged | No column is lost (§9, D-78) |
| `gld_srv_poi_info` | `old_address`, `price_level` (int), `price_min` (decimal), `price_max` (decimal) | runtime | yes | mapping §1.1, §1.6 | Gold-only columns. Runtime fact, recorded and not resolved (item 13) |
| `gld_srv_poi_info` | `load_origin` | `STRING` (runtime `varchar`) | runtime nullable | legacy notebooks / runtime | Runtime fact (P03 3a). Not in the mapping doc or the repo `apps` DDL (items 10, 13) |
| `gld_init_srv_poi_info` | `business_category_code` | `STRING` | yes | `NB_SETUP_GLD_INIT_LEGACY_POI` (value rule not given, item 12) | **Added** (§9 `NB_SETUP_GLD_INIT_DDL` row; D-95). Other columns are as in runtime (P03 3a) |
| `apps.srv_poi_info` | `business_category_code` | `text` | yes | `gld_srv_poi_info.business_category_code` via the Copy Job | **Added** (§9 PostgreSQL row; D-95). Copy Job mapping unknown (D-04) |
| `apps.srv_poi_info` | `ingestion_ts` | `timestamp without time zone` | yes | PostgreSQL only | Kept (D-3 of `20261116-srv-poi-info-is-active`) |

Labels in other languages: for a matched POI, the label is looked up from `slv_ref_dictionary_amenities` by `business_category_code` + `lang`, using rows with `is_category = true` and distinct (`enum_code`, `lang`, `enum_label`). For a fallback code (a sector code), the label is the D-97 sector label for that `lang` (§8). No table in this scope stores these labels as columns. The reader is outside this task (item 14).

Place type rows that `slv_poi_entity_non_enrich` reads (§8):

- **Google:**
  - `is_category = true`, `source_name = 'google'`, `map_type = 'gg_type'`;
  - raw value: `lower(trim(primary_type))`; if that does not match, the first element of `types_json` that matches, by position;
  - no sector filter.
- **Partner:**
  - `is_category = true`, `source_name = 'partner'`, `map_type = 'enum'`, exact text;
  - filtered to the POI's `business_sector_code`;
  - path built from `category_group_code` and `enum_group_code`: first `<category_group_code>.<enum_group_code>`, then `<category_group_code>.classification.<enum_group_code>` (D-80, D-84, D-91, D-94);
  - `vehicle_types` takes the first array element (D-85).
- **D-97 relation:** all live rows, both `is_category` values.

## Lineage

| table | bronze read | silver read | gold read |
|---|---|---|---|
| `slv_ref_dictionary_amenities` | None | `slv_pm_amenity`, `slv_pm_amenity_map_source` (T1, unchanged) | None |
| `slv_poi_entity_non_enrich` | None | Current inputs except `ref_dictionary_place_type`: edges 64, 65, 67, 68, 76, 83 (`slv_3p_poi`, `slv_3p_poi_address`, `slv_3p_poi_contact`, `slv_3p_poi_opening_hours`, `slv_pn_business_services`, `slv_pn_business_service_i18ns`). Plus `slv_ref_dictionary_amenities` (edge 130) as the only `"dict"` input: rows with `is_category = true` for place type matching, and all rows for D-97 (§9) | None |
| `slv_poi_amenity` | None | `slv_3p_poi_amenity` (61), `slv_poi_entity_non_enrich` (70), `slv_pn_business_services` (103), `slv_pn_business_service_i18ns` (104), `slv_ref_dictionary_amenities` (131, `is_category = false`). `ref_dictionary_amenities` (63) is no longer read | None |
| `gld_srv_poi_amenity` | None | Node: `slv_poi_amenity` (96) | None. Legacy rows: written by `NB_SETUP_LEGACY_GOLD_POI`, which reads `slv_ref_dictionary_amenities` live rows with `is_category = false` (§9, D-49, D-77). Its other inputs are not shown (item 12) |
| `gld_init_srv_poi_amenity` | Not shown (item 12) | `slv_ref_dictionary_amenities`, `is_category = false`, live rows, `lang` in (`en`, `vi`) for token matching (§9) | None |
| `gld_enr_poi_info` | None | `slv_poi_entity_non_enrich` (77), `slv_3p_poi_price` (53), `slv_3p_poi_rating` (52), `slv_3p_poi_review` (55), `slv_enr_poi_destination` (81), `slv_enr_poi_info_multi_lang` (80), `slv_pn_business_service_i18ns` (79). `slv_3p_poi_opening_hours` (54) is inactive. `slv_poi_amenity` (78) is open (item 9) | None |
| `gld_srv_poi_info` | None | `slv_poi_entity_non_enrich` (87), `slv_enr_poi_destination` (88), `slv_enr_poi_info_multi_lang` (89), `slv_3p_poi_rating` (90), `slv_3p_poi_review` (91), `slv_poi_media_info` (100), `slv_3p_poi_price` (105) | None. Legacy rows from `NB_SETUP_LEGACY_GOLD_POI` (item 12) |
| `gld_init_srv_poi_info` | Not shown (item 12) | Not shown beyond §9 | None |
| `apps.srv_poi_amenity` | — | — | Source: `gld_srv_poi_amenity` via the Copy Job, which is outside Fabric notebooks (D-04) |
| `apps.srv_poi_info` | — | — | Source: `gld_srv_poi_info` via the Copy Job (D-04) |

No gold table reads another gold table. `gld_enr_poi_info` reads only silver (§7: "gold chỉ đọc silver"). The two `apps` tables are PostgreSQL copies, not gold notebook reads.

## Conflicts and questions

1. **No proposal.** The task has no `proposal.md`, so `## Dòng thay đổi` and `## ctrl_cfg_schema_registry` cannot be cited. The files read also do not show whether `ctrl_cfg_schema_registry` has rows for any affected table that need key or column changes. Question: does a proposal follow, or do §9 and this design stand in for it? Does the registry need rows changed?
2. **`NB_CREATE_DDL` was not read.** This run had no shell for `scripts/vv.py show`. The current DDL column lists, nullability and positions for the named tables come from runtime (P03/P04) and the mapping docs, not from the repo DDL. Main should reconcile them with `vv.py show` before the Architect gate.
3. **`apps` step is blocked (D-04).** These are unknown and are not assumed here:
   - Copy Job write mode, key columns and column mapping for `apps.srv_poi_amenity` and `apps.srv_poi_info`;
   - actual `apps` columns, indexes, views, FKs and grants (P02 A and C).

   They block the `apps` step, which is tied to the T3 release (§11 step 6). V7 "supports the new key" is not proven (EV-V7).
4. **Gold-only columns on the Copy path.** P02 (B) shows that `apps` row counts match gold. The repo `apps` DDL lacks `load_origin`, `old_address`, `price_level`, `price_min` and `price_max`. How the Copy Job handles columns that exist only in gold is unknown (D-04).
5. **Recreate vs `ADD COLUMN`.** For each table, which applies?
   - Changed key: `slv_poi_amenity`, `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`, `apps.srv_poi_amenity`.
   - Dropped columns: `slv_poi_entity_non_enrich`, `gld_enr_poi_info`.
   - Added column only: `gld_srv_poi_info`, `gld_init_srv_poi_info`, `apps.srv_poi_info`.

   §11 step 6 lists all of them under "tạo lại … đổi cột". The legacy rows in the gold serving tables are lost on recreate unless rewritten (§11 step 7). This is for the Architect.
6. **Entity and ENR keys.** The files read do not show the primary/MERGE key of `slv_poi_entity_non_enrich` or `gld_enr_poi_info`. Both have `language_code`, and a `poi_id` can have several `language_code` rows (r04 h4 note). Question: what is the key? It also matters how `gld_srv_poi_info` (key `poi_id`) gets one `business_category_code` per `poi_id` when there are several entity rows.
7. **Target nullability on the amenity tables.** §9 does not state nullability for `business_sector`, `amenity_group` and `enum_label`. The dictionary has them as NOT NULL. The current DDL has `business_sector` and `amenity_group` as NOT NULL only because they are key columns. Question: NOT NULL or nullable in the Lakehouse DDL and in `apps`?
8. **Column position.** No file states the physical position of `business_category_code` (end of table, or next to `business_category`). This matters for `ADD COLUMN` and for any positional Copy mapping (item 3).
9. **Does `gld_enr_poi_info` still read `slv_poi_amenity`?** This is edge 78 and `wm_e__gld_enr_poi_info__slv_poi_amenity`. §9 says to remove the input if the notebook reads only `poi_id` from it after `service_flag` is dropped. Whether that is the case is not shown. Open for the Architect.
10. **`load_origin` vs §9.** At runtime, `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`, `gld_srv_poi_info` and `gld_init_srv_poi_info` all have `load_origin` (P03 3a). The §9 target column set for amenity does not list it, and the mapping docs do not mention it. Its values and who writes it are not shown. Question: is it kept on the target gold tables and the init tables, and with what values on node rows vs legacy rows?
11. **Partner amenity payload path.** §8 says only "Giá trị enum trong payload partner". The current notebook reads `amentities.facilities.specialty_tags` of i18n `locale = 'vi'`, with fallback to `slv_pn_business_services` (mapping §0, D-11). No new `json_path` is given. Question: does the current path stay, or does the partner branch read other keys (for example, per `enum_group_code` path as in place type)? This design does not invent one.
12. **Legacy notebooks.** §9 specifies that `NB_SETUP_LEGACY_GOLD_POI` and `NB_SETUP_GLD_INIT_LEGACY_POI` match tokens against `enum_map_value` and `enum_label` (`lang` in `en`, `vi`) of live rows with `is_category = false`, "giữ đủ ba cách khớp hiện hành", and output like `gld_srv_poi_amenity` (D-49, D-77). The files read do not show:
    - the three current matching methods;
    - the legacy sources and their bronze/silver inputs;
    - the legacy `poi_id` formula;
    - which `lang` values a legacy amenity row is written for (only `en`/`vi`, or every `lang` of the matched value);
    - how `business_sector` is set on legacy amenity rows;
    - whether, and how, legacy `gld_srv_poi_info` / `gld_init_srv_poi_info` rows get `business_category_code`. §9 gives no rule for that.

    A further point for the Architect (ledger history, 2026-12-10): `NB_SETUP_LEGACY_GOLD_POI` writes into the same gold tables that the `NB_GLD_SRV_POI_*` MERGE writes, and that MERGE has a `NOT MATCHED BY SOURCE` branch. P02 shows `deleted_n = 0` on `gld_srv_poi_info` despite the legacy rows. How legacy rows survive the node MERGE is not shown.
13. **Runtime vs repo for `gld_srv_poi_info` / `apps.srv_poi_info`.** These are recorded and not resolved:
    - gold has `old_address`, `price_level`, `price_min`, `price_max` and `load_origin`;
    - repo `apps.srv_poi_info` has none of them;
    - the actual `apps` columns are unknown (P02 C, moved to T3).
14. **Reader of other-language category labels.** §8 defines the lookup by `business_category_code` + `lang` (match) and the D-97 label (fallback), but no table in this scope stores those labels. Question: is that lookup in the T3 API, in another gold table, or deferred (D-17)?
15. **Row-count impact.** The new amenity grain writes one row per `lang` present in the dictionary, while the old grain had one row per raw value. Row counts in the amenity tables and in `apps` change accordingly. Expected place-type effects come from r04 h5/h5': 97 POI to fallback, 534 POI from `other` to a match. Partner place type is not yet measured; the Duyệt note says to measure it with a real consumer DRY_RUN in this task.
16. **`gld_init_*` counts.** P03 3b reports `live_n` = NULL for `gld_init_srv_poi_amenity` and `gld_init_srv_poi_info`, although both have `deleted_at` (P03 3a). The probe's meaning of NULL there is not shown. This needs confirming before it is used as a cutover check.
17. **Orphaned watermark rows of deactivated edges.** `wm_e__slv_poi_amenity__ref_dictionary_amenities` and `wm_e__slv_poi_entity_non_enrich__ref_dictionary_place_type` belong to edges 63 and 66. There are no rows for edges 130 and 131. Their handling is the Architect's decision (not designed here).
