# Model design — 20261204-amenity-place-type-design-lock

## Scope

Base task: `20261204-amenity-place-type-design-lock` (documents only, D-02). This file is the data model for the accepted proposal. It implements:

- `proposal.md` §1 (table boundaries), §4 (incremental flow, column side only), §5 (dictionary replacement), §6 (consumers), §7 (policy), and the rows of `## Dòng thay đổi`. `## ctrl_cfg_schema_registry` stays "not applicable" (D-53).
- `decision.md` → `Quyết định hiện hành`: D-03, D-04, D-08, D-10, D-11, D-13, D-14, D-15, D-21, D-24, D-27 to D-31, D-33 to D-36, D-38 to D-52, D-54 to D-65. Where `proposal.md` differs, `decision.md` wins.
- Not in scope: invariants, state ownership, commit boundaries, ordering, watermark storage, retry, recovery, rollout (Architect).

How facts were obtained in this read-only run:

- The 10 sector files other than `other.json` were recounted by listing every enum key. `other.json` was not recounted key by key; its 158 comes from `amenity_design.md` §2 and agrees with D-21 (412 − 254).
- `business_category_gg.json` totals were checked by pattern counts (64 / 300 / 101 / 42 / 157).
- `evidence/results/raw_amenity_place_type_forms.md` does not exist in the working tree. F-01 to F-09 are used only as cited in `proposal.md` and `decision.md` (see Conflicts item 14).
- Policy counts come from `policy_design.md` §2; they were not recounted from the JSON files.

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `amenity` | Portal PostgreSQL | one value × one `lang` (place type included, D-03, D-35) | none (portal) |
| `amenity_map_source` | Portal PostgreSQL | one raw value of one `source` and `map_type`, mapped to one `enum_code` (D-04) | none (portal) |
| `policy` | Portal PostgreSQL | one `policy_code` × one `lang` (D-47) | none (portal) |
| `lh_vv_bronze.dbo.brz_pm_amenity` | bronze | one portal row read in one load; append only (D-56, D-63) | none; Copy Data Activity (D-36) |
| `lh_vv_bronze.dbo.brz_pm_amenity_map_source` | bronze | same | same |
| `lh_vv_bronze.dbo.brz_pm_policy` | bronze | same | same |
| `lh_vv_silver.dbo.slv_pm_amenity` | silver L1 | one bronze row; every version kept (D-38, D-39) | tool decided by Architect |
| `lh_vv_silver.dbo.slv_pm_amenity_map_source` | silver L1 | same | same |
| `lh_vv_silver.dbo.slv_pm_policy` | silver L1 | same; no downstream reader in this task (D-47, D-26) | same |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | silver | one active map row × one `lang`, for values whose `enum_group_code` is outside the D-35 set | `NB_SLV_REF_DICTIONARY_AMENITIES` `[PROPOSED]` (pattern `NB_<UPPER(trg_tbl)>`, `02_NAMING_CONVENTION.md` §2) |
| `lh_vv_silver.dbo.slv_ref_dictionary_place_type` | silver | one active map row × one `lang`, for values whose `enum_group_code` is in the D-35 set (D-42) | `NB_SLV_REF_DICTIONARY_PLACE_TYPE` `[PROPOSED]` |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | silver L2 | unchanged | `NB_SLV_POI_ENTITY_NON_ENRICH` |
| `lh_vv_silver.dbo.slv_poi_amenity` | silver L2 | one POI × one amenity value × one `lang` (D-41); exact key in Q6 | `NB_SLV_POI_AMENITY` |
| `lh_vv_gold.dbo.gld_srv_poi_amenity` | gold | same as `slv_poi_amenity` (D-58) | `NB_GLD_SRV_POI_AMENITY` |
| `apps.srv_poi_amenity` | serving PostgreSQL | same as gold (D-58) | none; DDL in `sql/postgres/gld_srv_serve.pg.sql` |
| `lh_vv_gold.enr.gld_enr_poi_info` | gold | unchanged | `NB_ENR_POI_INFO` |
| `gld_init_srv_poi_amenity` and the legacy init of `gld_srv_poi_amenity` | gold (hand-run) | same as `gld_srv_poi_amenity` | `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI`; DDL in `NB_SETUP_GLD_INIT_DDL` |

Retired: `lh_vv_silver.dbo.ref_dictionary_amenities`, `lh_vv_silver.dbo.ref_dictionary_place_type` (D-40).

## Keys

`poi_id` is unchanged and never includes language. Formula source: `AGENTS.md` §7 (third party `HASH_MD5_UUID`; partner `uuid_md5(id, lit('partner'))`). Adding `lang` to a grain adds a separate key column.

| table | primary key | business key (UNIQUE) | foreign key |
|---|---|---|---|
| `amenity` | (`amenity_id`, `lang`) (D-03) | `amenity_hash`, equal to uniqueness of (`business_sector_code`, `category_group_code`, `enum_group_code`, `enum_code`, `lang`). Proposed extra UNIQUE (`enum_code`, `lang`): Q1 | none |
| `amenity_map_source` | `enum_map_id` (D-04) | (`source`, `map_type`, `enum_map_value`, `enum_code`) — see below | Logical reference `enum_code` → `amenity.enum_code`. Not declarable as a PostgreSQL FK: `enum_code` repeats per `lang`, and two codes repeat across groups (Q1) |
| `policy` | (`policy_id`, `lang`) (D-47) | `policy_hash`; column set in Q8 | none |
| `brz_pm_*` | none (append-only raw) | none | none |
| `slv_pm_*` | none; every version kept (D-38). Version identity: portal PK + `updated_at`; identical duplicates are possible because of the D-63 overlap | none | none |
| `slv_ref_dictionary_amenities` | (`source_name`, `map_type`, `enum_map_value`, `enum_code`, `lang`) | same | logical: `enum_map_id`, `amenity_id` carried from L1 |
| `slv_ref_dictionary_place_type` | (`source_name`, `map_type`, `place_type`, `lang`) | same; requires one `enum_code` per (`source_name`, `map_type`, `place_type`) | same |
| `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` | `[PROPOSED]` (`poi_id`, `enum_code`, `lang`); today (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`). Q6 | same | `poi_id` → POI; `enum_code` → dictionary |

Business key of `amenity_map_source` (required part 2):

- `enum_map_value` is not unique per (`source`, `map_type`), and not per sector alone. Facts from the files:
  - Partner: the same enum text exists in several sector files (for example the Wi-Fi, parking, live-music and wheelchair values, and the language names). Each sector yields its own `enum_code` (D-28).
  - Google `gg_bool`: one leaf key maps to amenities of several sectors (the two parking-lot keys are pinned for both `accommodation` and `attraction` in `FLAG_MATCH`).
  - Google `gg_type`: one type is both a place type in `business_category_gg.json` and an amenity token in the pinned sets (for example the spa, bar, garden, gift-shop, worship and restaurant types).
- Therefore UNIQUE = (`source`, `map_type`, `enum_map_value`, `enum_code`).
- D-60 requires that several google types may point to one `enum_code` (many-to-one). The key allows it because `enum_map_value` is part of the key and `enum_code` is not unique alone. D-60 also requires each google type to resolve to exactly one place type: within the D-42 subset, (`source`, `map_type`, `enum_map_value`) must be unique. This is a data rule on the subset, not a table-wide constraint. No duplicate was seen while reading the 300 rows; a machine check belongs in the D-23 script.
- D-64 requires the lookup to resolve the sector from `enum_code` → `amenity.business_sector_code`. The map table needs no sector column. After the sector filter, (`source`, `map_type`, `enum_map_value`) must give at most one `enum_code` per dictionary. This holds only if `enum_code` is unique per value (Q1).

## Columns

Affected columns only. Portal types are PostgreSQL logical types; exact physical types are Q11. Lakehouse types are Spark SQL types.

### Portal

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `amenity` | `amenity_id` | uuid | no | portal-generated; one value shares it across every `lang` | D-03, D-08; PK part. Load-script conflict: Q9 |
| `amenity` | `lang` | text | no | `vi` / `en` / `ko` key of the JSON labels | D-03; PK part |
| `amenity` | `business_sector_code` | text | no | file name without `.json`, spelled `accommodation` | D-34, D-18 |
| `amenity` | `business_sector` | text | no | `category.<lang>` | D-34 (sector label) |
| `amenity` | `category_group_code` | text | no | name of key 2 | `amenity_design.md` §3; D-34 keeps the name |
| `amenity` | `category_group` | text | no | `<key 2>.field_title.<lang>` | `amenity_design.md` §4; D-34 |
| `amenity` | `enum_group_code` | text | no | last-level field key | D-34 (was `amenity_group_code`) |
| `amenity` | `amenity_group` | text | no | `<field>.field_title.<lang>` | D-57 keeps the name |
| `amenity` | `enum_code` | text | no | `business_sector_code` + `-` + snake(enum); snake rule in `amenity_design.md` §5 | D-28, D-34 |
| `amenity` | `enum_label` | text | no | `<field>.enum.<enum>.<lang>`; for new business categories `enum_label.<lang>` of `business_category_gg.json` | D-34, D-62 |
| `amenity` | `amenity_hash` | uuid (or text, Q11) | no | `uuid_format(md5(concat_ws('\|', business_sector_code, category_group_code, enum_group_code, enum_code, lang)))` | D-03; UNIQUE |
| `amenity` | `is_active` | boolean | no, default `true` | portal | D-03, D-45 |
| `amenity` | `created_at` | timestamp, UTC | no | portal | `amenity_design.md` §3 |
| `amenity` | `updated_at` | timestamp, UTC | no | portal, set on each successful update | D-27, D-46; watermark column (D-63) |
| `amenity` | `enum`, `ingestion_ts`, `deleted_at`, `row_hash` | — | — | — | Not created: D-03, D-45; `row_hash` is renamed `amenity_hash` |
| `amenity_map_source` | `enum_map_id` | uuid | no, default random UUID | portal | D-04, D-34; PK |
| `amenity_map_source` | `enum_code` | text | no | target value | D-04, D-28 |
| `amenity_map_source` | `source` | text | no | `partner` or `google` | D-04, D-12 |
| `amenity_map_source` | `map_type` | text | no | `enum`, `gg_type`, `gg_bool` | D-04, D-43 |
| `amenity_map_source` | `enum_map_value` | text | no | partner: JSON enum verbatim; `gg_type`: google type; `gg_bool`: leaf key | D-04, D-43, D-44 |
| `amenity_map_source` | `is_active` | boolean | no, default `true` | portal | `[PROPOSED]`, Q2 (D-04 is silent) |
| `amenity_map_source` | `created_at`, `updated_at` | timestamp, UTC | no | portal | `[PROPOSED]`, Q2; `updated_at` is needed by D-63 |
| `policy` | `policy_id` | uuid | no | portal-generated, shared across `lang` | D-47; PK part; Q9 |
| `policy` | `lang` | text | no | `vi` / `en` / `ko` | D-47; PK part |
| `policy` | `business_sector_code` | text | no | file name, spelled `accommodation` | D-57, D-18 |
| `policy` | `business_sector` | text | no | `category.<lang>` | D-57 |
| `policy` | `category_group_code` | text | no | `policies`; `other`: `destination_regulations` | `policy_design.md` §3 |
| `policy` | `category_group` | text | yes | `policies.field_title.<lang>` | `policy_design.md` §4, §11 (missing for one sector) |
| `policy` | `policy_group_code` | text | no | key right under `policies` | `[PROPOSED]`, Q8 |
| `policy` | `policy_group` | text | no | `<policy_group_code>.field_title.<lang>` | `[PROPOSED]`, Q8 |
| `policy` | `group_policy_code` | text | no | field key; equals `policy_code` when the field has no enum | D-31, D-55 |
| `policy` | `group_policy` | text | yes | `<field>.field_title.<lang>` | D-31; NULL for fields without `field_title` (`policy_design.md` §11) |
| `policy` | `policy_code` | text | no | field key (D-24) or snake(enum value) (D-31; rule `policy_design.md` §7) | D-24, D-31 |
| `policy` | `policy` | text | yes | enum label, or `field_title.<lang>` for a field without enum; array enum without label uses the enum itself | D-24, D-31; `policy_design.md` §6, §11 |
| `policy` | `enum` | text | yes | original enum value; NULL for a field without enum | D-55 |
| `policy` | `sort_order` | integer | yes | position in the file from 1; NULL for a field without enum | D-55 |
| `policy` | `policy_hash` | same type as `amenity_hash` | no | same form as `amenity_hash`; proposed inputs (`business_sector_code`, `category_group_code`, `policy_group_code`, `group_policy_code`, `policy_code`, `lang`) | D-47; inputs in Q8; UNIQUE |
| `policy` | `is_active`, `created_at`, `updated_at` | boolean; timestamp | no | portal | D-13 (same way as `amenity`), D-27 |
| `policy` | `data_type`, `item_type`, `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex` | — | — | — | Not created: D-15 |

### Bronze and silver L1

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy` | every portal column, same name | uuid, text → `STRING`; boolean → `BOOLEAN`; timestamp → `TIMESTAMP`; integer → `INT` | as read | portal table of the same name | D-36, D-56; mapping declared in the pipeline (D-53). Type result of the activity is `[VERIFY]` (Q10) |
| `brz_pm_*` | `_loaded_at` `[PROPOSED]` | `TIMESTAMP` | no | UTC time of the copy run | Q10; no repository convention for copy-loaded raw (`02_NAMING_CONVENTION.md` §1, §5.2) |
| `brz_pm_*` | `_pipeline_run_id` `[PROPOSED]` | `STRING` | no | `@pipeline().RunId` | Q10; matches `run_id` in `02_NAMING_CONVENTION.md` §4 |
| `brz_pm_*` | `_watermark_from` `[PROPOSED]` | `TIMESTAMP` | yes | lower bound of the read (`watermark − 10 min`); NULL on a full read | D-63; Q10 |
| `brz_pm_*` | write mode | — | — | — | Append only; rows are never updated (`proposal.md` constraint 3, D-63) |
| `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy` | every bronze column, same name and type, including the three technical columns | as bronze | as bronze | `brz_pm_*` of the same suffix | D-38, D-39: 1:1, no business transform, all versions kept. Portal `created_at` / `updated_at` keep their names; no platform audit columns are added (deviation from `02_NAMING_CONVENTION.md` §5.2, Q10) |

### Dictionaries

Latest-version rule (D-38, D-46, D-63), applied when the dictionaries are built and not in L1:

1. For each portal key, keep the L1 row with the greatest `updated_at`. Keys: (`amenity_id`, `lang`) for `slv_pm_amenity`, `enum_map_id` for `slv_pm_amenity_map_source`.
2. Rows tied on key and `updated_at` are overlap re-reads (D-63); any tie beyond that is for the Architect (`proposal.md` §4 point 5).
3. Keep `is_active = true` on both sides (D-45).
4. Join map to value on `enum_code` (D-04).
5. Split by `enum_group_code` using the D-35 set (D-42).

Multi-language shape (D-10): one row per `lang`. A new language adds rows and no column.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `slv_ref_dictionary_amenities` | `source_name` | `STRING` | no | `slv_pm_amenity_map_source.source` | D-12; name kept from the old table so the lookup against `source_name` is unchanged |
| `slv_ref_dictionary_amenities` | `map_type` | `STRING` | no | map `map_type` | D-43: `enum`, `gg_type`, `gg_bool` |
| `slv_ref_dictionary_amenities` | `enum_map_value` | `STRING` | no | map `enum_map_value`, verbatim | D-44: normalization stays in the consumer (partner amenity `trim()`) |
| `slv_ref_dictionary_amenities` | `enum_code` | `STRING` | no | map `enum_code` | D-28 |
| `slv_ref_dictionary_amenities` | `lang` | `STRING` | no | `slv_pm_amenity.lang` | D-10, D-41 |
| `slv_ref_dictionary_amenities` | `business_sector_code` | `STRING` | no | value row | D-34; used for the D-64 filter |
| `slv_ref_dictionary_amenities` | `business_sector`, `category_group`, `amenity_group`, `enum_label` | `STRING` | no | value row, label of `lang` | D-34, D-57 |
| `slv_ref_dictionary_amenities` | `category_group_code`, `enum_group_code` | `STRING` | no | value row | D-34 |
| `slv_ref_dictionary_amenities` | `enum_map_id`, `amenity_id` | `STRING` | no | L1 keys | D-08: carried, never generated in Fabric |
| `slv_ref_dictionary_place_type` | `source_name` | `STRING` | no | map `source` | D-42 |
| `slv_ref_dictionary_place_type` | `map_type` | `STRING` | no | `enum` (partner) or `gg_type` (google) | D-25, D-42 |
| `slv_ref_dictionary_place_type` | `place_type` | `STRING` | no | map `enum_map_value`, verbatim | D-42, D-44 (google `lower(trim())`, partner exact text, in the consumer) |
| `slv_ref_dictionary_place_type` | `enum_code` | `STRING` | no | map `enum_code` | D-28 |
| `slv_ref_dictionary_place_type` | `lang` | `STRING` | no | value row | D-10 |
| `slv_ref_dictionary_place_type` | `business_sector_code` | `STRING` | no | value row | D-34 |
| `slv_ref_dictionary_place_type` | `business_sector` | `STRING` | no | value row, sector label of `lang` | D-34 |
| `slv_ref_dictionary_place_type` | `enum_group_code` | `STRING` | no | value row; always in the D-35 set | D-35 |
| `slv_ref_dictionary_place_type` | `business_category` | `STRING` | no | value `enum_label` of `lang` | D-42 |
| `slv_ref_dictionary_place_type` | `enum_map_id`, `amenity_id` | `STRING` | no | L1 keys | D-08 |
| both dictionaries | `row_hash`, `created_at`, `updated_at`, `deleted_at` | `STRING`, `TIMESTAMP` ×3 | platform | node library | `02_NAMING_CONVENTION.md` §5.2 (silver L2). Portal `updated_at` is not carried, because a business column may not share a technical column name |
| both dictionaries | `is_active` | — | — | — | Not created: only active rows are present (D-45) |

Old → new mapping for every column a consumer reads today (`problem-analysis.md` H2.1, H2.3, H2.4):

| old table | old column | new column |
|---|---|---|
| `ref_dictionary_place_type` | `source_name` | `slv_ref_dictionary_place_type.source_name` |
| `ref_dictionary_place_type` | `place_type` | `place_type` (now with `map_type`) |
| `ref_dictionary_place_type` | `is_active` | dropped; rows present are active |
| `ref_dictionary_place_type` | `business_sector` (code) | `business_sector_code` |
| `ref_dictionary_place_type` | `business_category` | `business_category` of the row with `lang = 'en'` |
| `ref_dictionary_place_type` | `business_category_vi` | `business_category` of the row with `lang = 'vi'` |
| `ref_dictionary_place_type` | `category_group` | dropped (D-30) |
| `ref_dictionary_place_type` | `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | dropped (D-14) |
| `ref_dictionary_place_type` | `updated_at` | platform `updated_at` |
| `ref_dictionary_amenities` | `source_name` | `slv_ref_dictionary_amenities.source_name` |
| `ref_dictionary_amenities` | `is_active` | dropped; rows present are active |
| `ref_dictionary_amenities` | `business_sector` (code) | `business_sector_code` |
| `ref_dictionary_amenities` | `amenity_group` (code) | `enum_group_code`. The name `amenity_group` now holds the label (D-57) |
| `ref_dictionary_amenities` | `amenity_raw` | `map_type` + `enum_map_value`. Google is one leaf key or one type per row; no path, no `json_type` string (D-04, D-43) |
| `ref_dictionary_amenities` | `amenity` | `enum_code` |
| `ref_dictionary_amenities` | `amenity_en` | `enum_label` of `lang = 'en'` |
| `ref_dictionary_amenities` | `amenity_vi` | `enum_label` of `lang = 'vi'` |
| `ref_dictionary_amenities` | `service_flags` | dropped (D-14) |

### Downstream tables

Full column list of `slv_poi_amenity`, `gld_srv_poi_amenity` and `apps.srv_poi_amenity` after the change (`[PROPOSED]`, pending Q6). Types are `STRING` in the lakehouses and `text` in PostgreSQL.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| the three tables | `poi_id` | `STRING` | no | unchanged | `AGENTS.md` §7 |
| the three tables | `business_sector` | `STRING` | no | dictionary `business_sector_code` (the code, as today) | name kept so `srv_poi_*` stay consistent; Q6 |
| the three tables | `enum_group_code` | `STRING` | no | dictionary | replaces old `amenity_group` (code) |
| the three tables | `enum_code` | `STRING` | no | dictionary | replaces old `amenity`; D-48: a row without `enum_code` is not written |
| the three tables | `lang` | `STRING` | no | dictionary | D-41, D-58 |
| the three tables | `amenity_group` | `STRING` | no | dictionary label of `lang` | D-57 |
| the three tables | `enum_label` | `STRING` | no | dictionary label of `lang` | replaces `amenity_en`, `amenity_vi` |
| the three tables | `row_hash`, `created_at`, `updated_at`, `deleted_at` | `STRING`, `TIMESTAMP` ×3 | platform | node library | unchanged (`02_NAMING_CONVENTION.md` §5.2) |
| `apps.srv_poi_amenity` | `ingestion_ts` | timestamp | yes | unchanged | present in `sql/postgres/gld_srv_serve.pg.sql` |
| the three tables | `amenity_raw` | — | — | — | dropped from columns and key; Q6 |
| the three tables | `amenity`, `amenity_en`, `amenity_vi` | — | — | — | replaced as above (D-28, D-41) |
| the three tables | `service_flags` | — | — | — | dropped (D-50, D-65) |
| `slv_poi_entity_non_enrich` | `category_group` | — | — | — | dropped (D-30, D-50) |
| `slv_poi_entity_non_enrich` | `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | — | — | — | dropped (D-50) |
| `slv_poi_entity_non_enrich` | `business_sector` | `STRING` | as today | dictionary `business_sector_code` | D-42 |
| `slv_poi_entity_non_enrich` | `business_category`, `business_category_vi` | `STRING` | as today | dictionary `business_category` of `lang = 'en'` and `'vi'` | kept as today pending Q7 |
| `gld_enr_poi_info` | `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | — | — | — | dropped (D-50) |
| `gld_enr_poi_info` | `service_flag` | — | — | — | dropped (D-50) |
| `NB_GLD_SRV_POI_INFO` `ENTITY_OUT_COLS` | `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | — | — | — | removed from the tuple and from `_require` (D-50). The other 24 names stay |

### Google amenity crosswalk (D-52)

Rules used; nothing else was inferred:

- `map_type`: `FLAG_MATCH` element → `gg_bool`; `TYPE_MATCH` and `JSON_MATCH` element → `gg_type` (D-43).
- `enum_map_value`: for `gg_bool`, the leaf key (D-04). For `gg_type`, one row per token; an element holding several tokens becomes several rows (Conflicts item 5).
- `enum_code`: the seed row's English label equals a JSON enum of the same sector → `business_sector_code-snake(enum)` (D-28). Where the label differs, the status column says how the link was found.
- Status: `OK` exact; `LINK` linked through the partner seed row of the same amenity (to confirm, Q4); `NO_TARGET` no JSON enum; `NOT_PINNED` seed row outside the three sets, so it produces no `slv_poi_amenity` row today.
- Excluded: the 17 google rows of sector `other` (D-29, D-33) and all of `other.json` `ggmap_amentities` (D-11).

`accommodation` (seed group `general_amenities`, then `accessibility`):

| # | seed `amenity_raw` | pinned set | `map_type` | `enum_map_value` | `enum_code` | status |
|---|---|---|---|---|---|---|
| A01 | `parkingOptions.freeStreetParking` | FLAG | `gg_bool` | `freeStreetParking` | — | NO_TARGET |
| A02 | `parkingOptions.valetParking` | FLAG | `gg_bool` | `valetParking` | — | NO_TARGET |
| A03 | `parkingOptions.freeGarageParking` | FLAG | `gg_bool` | `freeGarageParking` | — | NO_TARGET |
| A04 | `parkingOptions.paidGarageParking` | FLAG | `gg_bool` | `paidGarageParking` | — | NO_TARGET |
| A05 | `outdoorSeating` | FLAG | `gg_bool` | `outdoorSeating` | — | NO_TARGET |
| A06 | `restroom` | FLAG | `gg_bool` | `restroom` | — | NO_TARGET |
| A07 | `goodForChildren` | FLAG | `gg_bool` | `goodForChildren` | — | NO_TARGET |
| A08 | `goodForGroups` | FLAG | `gg_bool` | `goodForGroups` | — | NO_TARGET |
| A09 | `liveMusic` | FLAG | `gg_bool` | `liveMusic` | — | NO_TARGET |
| A10 | `swimming_pool` | TYPE | `gg_type` | `swimming_pool` | `accommodation-swimming_pool` | OK |
| A11 | `parkingOptions.freeParkingLot` | FLAG | `gg_bool` | `freeParkingLot` | `accommodation-parking` | OK |
| A12 | `parkingOptions.paidParkingLot` | FLAG | `gg_bool` | `paidParkingLot` | `accommodation-parking` | OK |
| A13 | `json_type in (...)`, the 140-token restaurant list (first element of `JSON_MATCH`) | JSON | `gg_type` | 140 rows, one per token | `accommodation-restaurant` | LINK: the seed line was too long to read; the target comes from the neighbouring seed rows (Q4) |
| A14 | `serves_meals = true` | none | undetermined | `serves_meals` | `accommodation-restaurant` (candidate) | NOT_PINNED; not a key of `FLAG_KEYS` (Q4) |
| A15 | `json_type in (...)`, 11 bar tokens | JSON | `gg_type` | 11 rows | `accommodation-bar` | OK |
| A16 | `servesCocktails` | FLAG | `gg_bool` | `servesCocktails` | `accommodation-bar` | OK |
| A17 | `json_type in (...)`, 12 spa tokens | JSON | `gg_type` | 12 rows | `accommodation-spa_n_wellness` | OK |
| A18 | `json_type in (...)`, 6 gym tokens | JSON | `gg_type` | 6 rows | `accommodation-gym` | OK |
| A19 | `hot_spring` | TYPE | `gg_type` | `hot_spring` | `accommodation-sauna` | OK |
| A20 | `sauna` | TYPE | `gg_type` | `sauna` | `accommodation-sauna` | OK |
| A21 | `garden` | TYPE | `gg_type` | `garden` | `accommodation-garden` | OK |
| A22 | `botanical_garden` | TYPE | `gg_type` | `botanical_garden` | `accommodation-garden` | OK |
| A23 | `meeting_rooms` | TYPE | `gg_type` | `meeting_rooms` | `accommodation-meeting_rooms` | OK |
| A24 | `parkingOptions.freeElectricVehicleParking` | FLAG | `gg_bool` | `freeElectricVehicleParking` | `accommodation-ev_charging_station` | OK |
| A25 | `parkingOptions.paidElectricVehicleParking` | FLAG | `gg_bool` | `paidElectricVehicleParking` | `accommodation-ev_charging_station` | OK |
| A26 | `json_type = 'electric_vehicle_charging_station'` | JSON | `gg_type` | `electric_vehicle_charging_station` | `accommodation-ev_charging_station` | OK |
| A27 | `accessibilityOptions.wheelchairAccessibleSeating` | FLAG | `gg_bool` | `wheelchairAccessibleSeating` | — | NO_TARGET |
| A28 | `accessibilityOptions.wheelchairAccessibleElevator` | FLAG | `gg_bool` | `wheelchairAccessibleElevator` | — | NO_TARGET |
| A29 | `accessibilityOptions.wheelchairAccessibleEntrance` | FLAG | `gg_bool` | `wheelchairAccessibleEntrance` | `accommodation-wheelchair_path` | LINK: the partner seed row of the same amenity carries the `vi` label of that JSON enum |
| A30 | `accessibilityOptions.wheelchairAccessibleRestroom` | FLAG | `gg_bool` | `wheelchairAccessibleRestroom` | `accommodation-grab_rail_toilet` | LINK: same basis |
| A31 | `accessibilityOptions.wheelchairAccessibleParking` | FLAG | `gg_bool` | `wheelchairAccessibleParking` | `accommodation-accessible_parking` | OK |

`f_n_b` (seed groups `specialty_tags`, then `space_and_services`):

| # | seed `amenity_raw` | pinned set | `map_type` | `enum_map_value` | `enum_code` | status |
|---|---|---|---|---|---|---|
| F01–F17 | 17 seed rows, 19 tokens: `dim_sum_restaurant`, `sushi_restaurant`, `dumpling_restaurant`, `tonkatsu_restaurant`, `japanese_curry_restaurant`, `cantonese_restaurant`, `chinese_noodle_restaurant`, `ramen_restaurant`, `yakiniku_restaurant, yakitori_restaurant`, `japanese_izakaya_restaurant`, `korean_barbecue_restaurant`, `pizza_restaurant`, `hamburger_restaurant`, `brunch_restaurant`, `cat_cafe, dog_cafe`, `tapas_restaurant`, `soup_restaurant` | none | `gg_type` | one per token | — | NOT_PINNED and NO_TARGET |
| F18 | `food_stand` | TYPE | `gg_type` | `food_stand` | `f_n_b-street_food` | OK |
| F19 | `street_food_gathering` | TYPE | `gg_type` | `street_food_gathering` | `f_n_b-street_food` | OK |
| F20 | `seafood_restaurant` | TYPE | `gg_type` | `seafood_restaurant` | `f_n_b-seafood` | OK |
| F21 | `oyster_bar_restaurant` | TYPE | `gg_type` | `oyster_bar_restaurant` | `f_n_b-seafood` | OK |
| F22 | `steakhouse` | TYPE | `gg_type` | `steakhouse` | `f_n_b-steakhouse` | OK |
| F23 | `bakery` | TYPE | `gg_type` | `bakery` | `f_n_b-bakery` | OK |
| F24 | `pastry_shop` | TYPE | `gg_type` | `pastry_shop` | `f_n_b-bakery` | OK |
| F25 | `cake_shop` | TYPE | `gg_type` | `cake_shop` | `f_n_b-bakery` | OK |
| F26 | `json_type in (...)`, 11 bar tokens | JSON | `gg_type` | 11 rows | `f_n_b-bar_pub` | LINK: the partner seed row of the same amenity has the JSON enum as `amenity_raw` |
| F27 | `restroom` | FLAG | `gg_bool` | `restroom` | — | NO_TARGET |
| F28 | `goodForChildren` | FLAG | `gg_bool` | `goodForChildren` | — | NO_TARGET |
| F29 | `outdoorSeating = true = true` | none | `gg_bool` | `outdoorSeating` | `f_n_b-outdoor_seating` (candidate) | NOT_PINNED; malformed seed value (Q4) |
| F30 | `accessibilityOptions.wheelchairAccessibleEntrance` | FLAG | `gg_bool` | `wheelchairAccessibleEntrance` | `f_n_b-wheelchair_accessible` | OK |
| F31 | `goodForWatchingSports` | FLAG | `gg_bool` | `goodForWatchingSports` | `f_n_b-sports_screening` | OK |
| F32 | `liveMusic` | FLAG | `gg_bool` | `liveMusic` | `f_n_b-live_music` | OK |
| F33 | `parkingOptions.freeParkingLot, parkingOptions.paidParkingLot = true` | none | `gg_bool` | `freeParkingLot`, `paidParkingLot` | `f_n_b-car_parking` (candidate) | NOT_PINNED; malformed seed value (Q4) |
| F34 | `dineIn` | FLAG | `gg_bool` | `dineIn` | `f_n_b-table_service` | OK |

`attraction` (seed group `facilities_and_services`). Rows T07 to T12 target enums that the JSON file keeps under `specialty_tags`, so `enum_group_code` differs from the seed group.

| # | seed `amenity_raw` | pinned set | `map_type` | `enum_map_value` | `enum_code` | status |
|---|---|---|---|---|---|---|
| T01 | `accessibilityOptions.wheelchairAccessibleEntrance` | none | `gg_bool` | `wheelchairAccessibleEntrance` | — | NOT_PINNED, NO_TARGET |
| T02 | `accessibilityOptions.wheelchairAccessibleParking` | none | `gg_bool` | `wheelchairAccessibleParking` | — | NOT_PINNED, NO_TARGET |
| T03 | `accessibilityOptions.wheelchairAccessibleRestroom` | none | `gg_bool` | `wheelchairAccessibleRestroom` | — | NOT_PINNED, NO_TARGET |
| T04 | `restroom` | none | `gg_bool` | `restroom` | — | NOT_PINNED, NO_TARGET |
| T05 | `goodForChildren` (first seed row) | none | `gg_bool` | `goodForChildren` | — | NOT_PINNED, NO_TARGET |
| T06 | `liveMusic` | none | `gg_bool` | `liveMusic` | — | NOT_PINNED, NO_TARGET |
| T07 | `goodForChildren` (second seed row, `AMENITY_SHARED_RAW`) | none | `gg_bool` | `goodForChildren` | `attraction-family_friendly` | NOT_PINNED, target exact |
| T08 | `goodForGroups` | none | `gg_bool` | `goodForGroups` | `attraction-group` | NOT_PINNED, target exact |
| T09 | `json_type in (...)`, 8 historical tokens | JSON | `gg_type` | 8 rows | `attraction-history` | OK |
| T10 | `json_type = 'art_gallery'` | JSON | `gg_type` | `art_gallery` | `attraction-art` | OK |
| T11 | `json_type = 'planetarium'` | JSON | `gg_type` | `planetarium` | `attraction-science` | OK |
| T12 | `json_type in (...)`, 6 worship tokens | JSON | `gg_type` | 6 rows | `attraction-spiritual` | OK |
| T13 | `parkingOptions.freeParkingLot` | FLAG | `gg_bool` | `freeParkingLot` | `attraction-parking` | OK |
| T14 | `parkingOptions.paidParkingLot` | FLAG | `gg_bool` | `paidParkingLot` | `attraction-parking` | OK |
| T15 | `json_type in ('restaurant', 'cafe', 'coffee_shop')` | JSON | `gg_type` | 3 rows | `attraction-restaurant_cafe` | OK |
| T16 | `json_type = 'gift_shop'` | JSON | `gg_type` | `gift_shop` | `attraction-gift_shop` | OK |

`shopping_n_retail` (seed group `facilities_and_services`):

| # | seed `amenity_raw` | pinned set | `map_type` | `enum_map_value` | `enum_code` | status |
|---|---|---|---|---|---|---|
| S01 | `delivery` | none | `gg_bool` | `delivery` | `shopping_n_retail-shipping_delivery` | NOT_PINNED, target exact |
| S02 | `paymentOptions.acceptsCreditCards` | none | `gg_bool` | `acceptsCreditCards` | `shopping_n_retail-credit_card_visa_master` | NOT_PINNED; LINK through the partner seed row |
| S03 | `parkingOptions.freeParkingLot, parkingOptions.paidParkingLot` | none | `gg_bool` | `freeParkingLot`, `paidParkingLot` | `shopping_n_retail-parking` | NOT_PINNED, target exact |

Reconciliation with the notebook:

- Seed google rows outside `other`: 84 (31 + 34 + 16 + 3).
- Pinned elements: `FLAG_MATCH` 27, `TYPE_MATCH` 14, `JSON_MATCH` 12, total 53. All 53 are in the table.
- The 31 seed rows outside the pinned sets are A14, F01–F17, F29, F33, T01–T08, S01–S03.

### Row counts (D-21)

Counting rule: one value = one key under a field's `enum` object, in the second top-level key of a sector file, after the exclusions of `amenity_design.md` §2. A value is a business category when its `enum_group_code` is in the D-35 set, otherwise an amenity. Portal `amenity` rows = values × 3 languages.

| sector file | values | business category (D-35) | amenity |
|---|---|---|---|
| `accomodation` (code `accommodation`) | 40 | 6 | 34 |
| `attraction` | 35 (42 with the 7 `supported_languages`) | 13 | 22 |
| `event` | 14 | 5 | 9 |
| `f_n_b` | 41 | 16 | 25 |
| `shopping_n_retail` | 36 | 13 | 23 |
| `spa_n_wellness` | 26 | 10 | 16 |
| `tour_n_activities` | 18 | 0 (D-61) | 18 |
| `transport_on_demand` | 10 | 4 | 6 |
| `transport_route_base` | 21 | 6 | 15 |
| `vehicle_rental` | 13 | 5 | 8 |
| subtotal, 10 files | 254 | 78 | 176 |
| `other` (`ggmap_amentities`) | 158 (draft figure, not recounted) | 0 | 158 |
| total, 11 files | 412 (419 with `supported_languages`) | 78 | 334 |

- This reconciles with D-21: 254 + 158 = 412; 412 + 7 = 419.
- `business_category_gg.json` (D-59): 64 new business categories. By sector: `accommodation` 8, `attraction` 11, `f_n_b` 20, `public_poi` 18, `shopping_n_retail` 3, `spa_n_wellness` 3, `transport_on_demand` 1. `label_source` occurs 64 times.
- `gg_type_map`: 300 rows = 101 `json_exact` + 42 `json_alias` + 157 `new`, matching D-59.

Portal rows after the first load. Case A leaves `other.json` and `supported_languages` out; case B loads the 158 `other` values (Q3).

| table | slice | case A | case B |
|---|---|---|---|
| `amenity` | values | 254 + 64 = 318 (142 business category, 176 amenity) | 412 + 64 = 476 |
| `amenity` | rows (× 3 `lang`) | 954 | 1,428 |
| `amenity_map_source` | `partner` / `enum` (D-51) | 254 | 412 |
| `amenity_map_source` | `google` / `gg_type`, place type (D-59) | 300 | 300 |
| `amenity_map_source` | `google` / `gg_type`, amenity, pinned with a target | 215 (14 from `TYPE_MATCH` + 201 from `JSON_MATCH`, of which 140 are A13) | 215 |
| `amenity_map_source` | `google` / `gg_bool`, pinned with a target | 14 (12 `OK` + 2 `LINK`) | 14 |
| `amenity_map_source` | total, minimum | 783 | 941 |
| `amenity_map_source` | pending Q4 | 13 pinned `gg_bool` without target; 9 `gg_bool` rows not pinned with a candidate target (T07, T08, S01, S02, S03 ×2, F29, F33 ×2); A14; 19 `gg_type` tokens and 6 `gg_bool` keys not pinned and without target | same |
| `policy` | values | 168 = 87 fields without enum + 81 enum values, from the 108 fields of `policy_design.md` §2 | same |
| `policy` | rows (× 3 `lang`) | 504 | same |

### Consumer impact at column level

| consumer | old column or object | new |
|---|---|---|
| `NB_SLV_POI_ENTITY_NON_ENRICH` `b1entitybuild` | `SPEC.inputs["dict"]` = `ref_dictionary_place_type` | `slv_ref_dictionary_place_type` (D-40) |
| same | `source_name`, `place_type` | same names, plus `map_type` (`gg_type` for google, `enum` for partner) |
| same | `is_active` | dropped; no filter needed |
| same | `business_sector` | `business_sector_code` |
| same | `business_category`, `business_category_vi` | `business_category` at `lang = 'en'` / `'vi'` (Q7) |
| same | `category_group`, five estimate columns, their guards, the partner derivation | dropped (D-14, D-20, D-30) |
| same, target `slv_poi_entity_non_enrich` | `category_group`, five estimate columns | dropped (D-50) |
| `NB_SLV_POI_AMENITY` `d1amenmatch` | `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`, `resolve_condition` | removed; the condition is `map_type` + `enum_map_value` (D-43) |
| `NB_SLV_POI_AMENITY` `d1amenbuild` | `SPEC.inputs["dict"]` = `ref_dictionary_amenities` | `slv_ref_dictionary_amenities` |
| same | `OUT_COLS` (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags`) | (`poi_id`, `business_sector`, `enum_group_code`, `enum_code`, `lang`, `amenity_group`, `enum_label`) |
| same | `pk` (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`) | (`poi_id`, `enum_code`, `lang`) `[PROPOSED]`, Q6 |
| same | partner row without a dictionary hit (labels NULL) | not written (D-48) |
| `NB_GLD_SRV_POI_AMENITY` | `OUT_COLS`, `pk` | same lists as `slv_poi_amenity` (D-58, D-65) |
| `sql/postgres/gld_srv_serve.pg.sql` `apps.srv_poi_amenity` | `amenity_group` (code), `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags`; PK of four columns | `enum_group_code`, `enum_code`, `lang`, `amenity_group` (label), `enum_label`; PK (`poi_id`, `enum_code`, `lang`); `ingestion_ts` kept |
| `NB_ENR_POI_INFO` cell `36415d3b` | `REQUIRED_COLS["entity"]`: `avg_range_min`, `canonical_candidate` | removed |
| same | `REQUIRED_COLS["amenity"]`: `service_flags`; `_service_flag`; output `service_flag` | removed. The notebook then reads no column of `slv_poi_amenity` except `poi_id`; whether the input stays is for the Architect |
| same | outputs `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | removed, with the checks `avg_range_min_unfixed` and `service_flag IS NULL` |
| `NB_GLD_SRV_POI_INFO` `srvinfobuild` | `ENTITY_OUT_COLS`, `_require` | six names removed (D-50). Effect on `DEST_COLS` not read: Conflicts item 15 |
| `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI` | join on `source_name`, `business_sector`, token = `amenity_raw` / `amenity_en` / `amenity_vi` | token = `enum_map_value` / `enum_label` at `lang` `en` / `vi` (D-49); output columns as `gld_srv_poi_amenity`; Q13 |
| `NB_SETUP_GLD_INIT_DDL` | DDL of `gld_init_srv_poi_amenity` | same columns as the new `gld_srv_poi_amenity` (`02_NAMING_CONVENTION.md` §2.1 rule 9) |
| `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_POI_ENTITY`, `NB_SETUP_POI_AMENITY` | DDL and seed of the two `ref_dictionary_*`; DDL of `slv_poi_amenity`; patch cells for dropped columns | DDL of `slv_pm_*`, `slv_ref_dictionary_*` and the new `slv_poi_amenity`; seed blocks removed (`proposal.md` §6 C6–C8) |
| `services/data-serving-service` `SrvPoiAmenity` | `businessSector`, `amenityGroup`, `amenityRaw`, `amenityEn`, `amenityVi`, `serviceFlags` | maps to the new `apps.srv_poi_amenity` columns; `amenityRaw`, `amenityEn`, `amenityVi`, `serviceFlags` removed; `lang`, `enumCode`, `enumGroupCode`, `enumLabel` added |
| same, `PoiAmenityGroupResponse`, `PoiControllerIntegrationTest`, `PoiServiceTest` | `amenityGroup`, `amenityCode`, the two label fields, `service_flags` | `service_flags` removed (D-65); the remaining output shape is defined in the API task (D-17) |
| seven test files of `problem-analysis.md` H2.9 | pinned DDL, seed, edges, `"dict"` | rewritten to the columns above |

## Lineage

| table | reads |
|---|---|
| `brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy` | portal PostgreSQL table of the same name, rows with `updated_at >= watermark − 10 min` (D-63) |
| `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy` | bronze: `brz_pm_*` of the same suffix |
| `slv_ref_dictionary_amenities`, `slv_ref_dictionary_place_type` | silver: `slv_pm_amenity`, `slv_pm_amenity_map_source` |
| `slv_poi_entity_non_enrich` | silver: its current inputs, with `slv_ref_dictionary_place_type` replacing `ref_dictionary_place_type` |
| `slv_poi_amenity` | silver: `slv_3p_poi_amenity`, `slv_poi_entity_non_enrich`, `slv_pn_business_services`, `slv_pn_business_service_i18ns`, and `slv_ref_dictionary_amenities` replacing `ref_dictionary_amenities` |
| `gld_srv_poi_amenity` | silver: `slv_poi_amenity` |
| `gld_enr_poi_info` | silver: `slv_poi_entity_non_enrich` and its other current inputs |
| `gld_init_srv_poi_amenity`, legacy init of `gld_srv_poi_amenity` | silver: the dictionary, and `slv_pm_amenity` per D-49 (Q13) |
| `apps.srv_poi_amenity` | derived from `gld_srv_poi_amenity` (`AGENTS.md` §7) |

No gold table reads gold. The join of `amenity` with `amenity_map_source` exists only in silver. `slv_pm_policy` has no reader until the `gld_srv_poi_policy` task (D-26).

## Conflicts and questions

1. `enum_code` is not unique once `business_category_gg.json` is loaded. `f_n_b-buffet` and `f_n_b-fine_dining` each exist as a `specialty_tags` value of `f_n_b.json` and as a new `main_cuisine` business category. D-28 reports zero duplicates on the 11 files only. Mapping by `enum_code` (D-04) becomes ambiguous for these two codes, and the D-42 split would treat one map row as both place type and amenity. → Q1.
2. D-04 lists five columns for `amenity_map_source`. D-63 needs `updated_at`, and D-45 needs `is_active`, on every loaded table. → Q2.
3. D-21 counts 412 values including the 158 of `other.json`; D-11, D-29 and D-33 leave sector `other` without amenities from old data; D-51 says every enum of the 11 files maps for partner. Whether the 158 and the 7 `supported_languages` are loaded is undecided. → Q3.
4. 13 pinned flags have no JSON enum; 31 seed rows are outside the pinned sets; two seed values are malformed; one seed value is not a known flag key; A13's label could not be read. → Q4.
5. D-43 says each `JSON_MATCH` element becomes one `gg_type` row. Seven of the twelve elements hold several tokens and cannot be one row with one `enum_map_value`. This design uses one row per token (215 rows). → confirm in Q4.
6. D-64 fixes the sector filter for the partner lookup only. One leaf key and one google type map to amenities of several sectors, so the google lookup needs the same filter. → Q5.
7. D-41 adds `lang` to the grain but does not say whether `amenity_raw` stays in the key. D-34 and D-57 make `amenity_group` and `business_sector` label names at the portal, while the same names are code columns downstream today. → Q6.
8. No decision covers the language shape of `business_category` and `business_category_vi` in `slv_poi_entity_non_enrich` and its readers. → Q7.
9. D-31 and D-55 define `group_policy_code` and `policy_code` but are silent on the draft level `policy_group_code`. The field key `status` occurs under three policy groups of the `accommodation` file, so a hash without that level collides. → Q8.
10. D-23 lets the portal default generate the ID column; D-03 and D-47 require one ID shared by the three `lang` rows. → Q9.
11. No repository convention exists for technical columns of copy-loaded bronze. D-38 (L1 is 1:1) conflicts with the L1 audit-column convention of `02_NAMING_CONVENTION.md` §5.2. The lakehouse types written by the Copy Data Activity are unverified. → Q10.
12. Portal physical types and the owner of the hash computation are not in any file. → Q11.
13. Two `enum_map_value` entries of `gg_type_map` contain ` -> ` between two type names. → Q12.
14. `evidence/results/raw_amenity_place_type_forms.md` is missing from the working tree. The leaf-key storage of D-04 depends on F-01 and F-02. → Q14.
15. Unknown: whether `gld_srv_poi_info` and `apps.srv_poi_info` expose any of the six dropped columns (`DEST_COLS` was not read). → Q14.
16. D-49 makes the two legacy notebooks read labels from L1 `slv_pm_amenity`, which holds every version (D-38). They would have to repeat the latest-version rule. → Q13.
17. Unknown, outside the model: the partner place type is read today only from the key `main_category` (`problem-analysis.md` H2.1). The D-35 set has seven group keys. Which partner keys feed the place type lookup is for the Architect and the implementation task. → Q15.
18. `proposal.md` rows that differ from this design because `decision.md` wins: dictionary names (D-40), bronze names (D-56), L1 keeps all versions (D-38), `lang` in the downstream grain (D-41, D-58), `service_flags` dropped in gold and `apps` (D-65).

## Câu hỏi cho người dùng

**Q1. How should `enum_code` stay unique once the new business categories are loaded?**
- Description: `f_n_b-buffet` and `f_n_b-fine_dining` would each exist in two groups (`specialty_tags` and `main_cuisine`). `amenity_hash` stays unique because it includes `enum_group_code`, but `amenity_map_source.enum_code` no longer points to one value.
- Example: the google type mapped to `f_n_b-buffet` in `gg_type_map` would join both the business category and the partner tag of the same code.
- Recommendation: keep D-28, add UNIQUE (`enum_code`, `lang`) on `amenity`, and rename the two new business categories in `business_category_gg.json` (your choice of codes). Alternative: add `enum_group_code` to `amenity_map_source` and to its business key.

**Q2. Do you confirm the business key and the three extra columns of `amenity_map_source`?**
- Description: the key is UNIQUE (`source`, `map_type`, `enum_map_value`, `enum_code`), because one raw value maps to values of several sectors and to both a place type and an amenity. The extra columns are `is_active`, `created_at`, `updated_at`.
- Example: without `updated_at` the incremental read of D-63 has no column to filter on; without `is_active` a wrong map row cannot be retired under D-27.
- Recommendation: confirm both. The portal should also reject a second place-type row for the same (`source`, `map_type`, `enum_map_value`).

**Q3. Are the 158 `other.json` values and the 7 `supported_languages` values loaded?**
- Description: this decides the `amenity` and `partner` map row counts (954 / 254 or 1,428 / 412).
- Example: D-62 already uses `other.json` only as a label source for 12 new business categories.
- Recommendation: load neither (case A). Sector `other` starts empty as in D-33, and `supported_languages` stays excluded as in the draft.

**Q4. Google amenity rows without a clear target (one grouped question).**
- Description: please decide each group.
  - (a) 13 pinned flags marked `NO_TARGET` (A01–A09, A27, A28, F27, F28).
  - (b) 25 unpinned entries marked `NO_TARGET` (F01–F17, T01–T06).
  - (c) unpinned rows with an exact or candidate target (T07, T08, S01, S02, S03, F29, F33, A14).
  - (d) the three `LINK` targets A29, A30, F26, and A13, whose label could not be read.
  - (e) one `gg_type` row per token instead of one row per `JSON_MATCH` element.
- Example: group (a) produces rows in `slv_poi_amenity` today. Without a map row, those rows disappear at cutover.
- Recommendation:
  - (a) you name an existing enum for each, or the portal adds new values; otherwise they are dropped and listed in the cutover note.
  - (b) do not load; these rows produce nothing today.
  - (c) load T07, T08, S01, S02, S03, F29 and F33 with the listed targets; drop A14.
  - (d) confirm the four targets.
  - (e) confirm one row per token.

**Q5. Does the google amenity lookup filter by the POI's sector like D-64?**
- Description: D-64 covers partner only. The current google branch already joins on `business_sector`.
- Example: `freeParkingLot` maps to the parking value of two sectors. Without the filter a POI would receive both.
- Recommendation: yes, the same rule as D-64 for `gg_bool` and for amenity `gg_type`. A POI with NULL sector gets no row.

**Q6. Key and column names of `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`.**
- Description: two points.
  - (a) Drop `amenity_raw` from the key and columns, so that two raw values hitting one value give one row per `lang`.
  - (b) Keep `business_sector` as the code downstream, and rename the old code column `amenity_group` to `enum_group_code`, with `amenity_group` becoming the label.
- Example: a POI with both parking-lot flags has two rows today. With key (`poi_id`, `enum_code`, `lang`) it has one row per language.
- Recommendation: (a) drop `amenity_raw`; (b) the column list in the Downstream tables section. If Q1 chooses the alternative, the key becomes (`poi_id`, `enum_group_code`, `enum_code`, `lang`).

**Q7. Language shape of the business category on `slv_poi_entity_non_enrich`.**
- Description: the table and its readers carry `business_category` and `business_category_vi` as columns. D-41 covers only the amenity tables.
- Example: a third language would need a third column on the entity table and on every reader of `ENTITY_OUT_COLS`.
- Recommendation: keep the two columns in this change, filled from the `lang = 'en'` and `'vi'` rows, and add `business_category_code` (= `enum_code`) so a later task can move labels out without re-deriving the code.

**Q8. Does `policy` keep the level `policy_group_code` with its label `policy_group`?**
- Description: the same field key occurs under several policy groups of one sector, so (`business_sector_code`, `category_group_code`, `group_policy_code`, `policy_code`, `lang`) is not unique.
- Example: the field `status` under three policy groups of the `accommodation` file.
- Recommendation: keep both columns; `policy_hash` = the D-03 form over (`business_sector_code`, `category_group_code`, `policy_group_code`, `group_policy_code`, `policy_code`, `lang`).

**Q9. How does the D-23 script give one ID to the three `lang` rows?**
- Description: a column default generates a different UUID for each inserted row.
- Example: three INSERT rows of one value would receive three `amenity_id` values and break the (`amenity_id`, `lang`) grain.
- Recommendation: the script generates one random UUID per value and writes it explicitly for `amenity` and `policy`. The default stays only for `amenity_map_source.enum_map_id`. Fabric still generates no key (D-08).

**Q10. Technical columns of bronze and L1.**
- Description: three points.
  - (a) The names `_loaded_at`, `_pipeline_run_id`, `_watermark_from` on `brz_pm_*`.
  - (b) `slv_pm_*` carries them and the portal `created_at` / `updated_at` unchanged, with no `src_` rename and no platform audit columns.
  - (c) The lakehouse types the Copy Data Activity writes for uuid, boolean and timestamp are unverified.
- Example: `02_NAMING_CONVENTION.md` §5.2 renames source audit columns to `src_created_at` / `src_updated_at` on `slv_pn_*`.
- Recommendation: (a) accept the three names as `[PROPOSED]` in §5.2; (b) accept 1:1 because D-38 forbids a transform; (c) run one copy in DEV and record the resulting schema before the DDL is written.

**Q11. Portal physical types and hash ownership.**
- Description: no file states whether IDs and hashes are `uuid` or `text`, whether timestamps are `timestamptz` or `timestamp`, and whether `amenity_hash` / `policy_hash` are generated columns or written by the backend.
- Example: if a hash is written by the backend, a direct SQL edit can leave it stale.
- Recommendation: `uuid` for IDs and hashes, `timestamptz` stored in UTC (D-46), and the hash as a stored generated column so it cannot drift. The portal team confirms.

**Q12. Two google types written with ` -> `.**
- Description: two `enum_map_value` entries of `gg_type_map` hold two type names joined by an arrow. Loaded verbatim (D-44), they match no google type.
- Example: the entry mapped to `attraction-nature_reserve` and the one mapped to `attraction-indoor_entertainment`.
- Recommendation: you state which name is the real google type. Load one row per valid name and fix `business_category_gg.json`.

**Q13. Where do the two legacy init notebooks read labels from?**
- Description: D-49 says L1 `amenity`, which keeps every version. The dictionary already holds the latest active label per `lang`.
- Example: a value relabelled twice has three L1 rows; a notebook reading L1 could match a token against a retired label.
- Recommendation: read `enum_map_value` and `enum_label` (`lang` in `en`, `vi`) from `slv_ref_dictionary_amenities`, and read L1 only if labels of inactive values are required. Please confirm which.

**Q14. Two missing facts.**
- Description: (a) the P-01 result file is not in the working tree; (b) the columns of `gld_srv_poi_info` and `apps.srv_poi_info` that come from the six dropped entity columns were not read.
- Example: if (b) finds one of the six in `DEST_COLS`, the gold table and its PostgreSQL DDL lose a column too.
- Recommendation: (a) restore the file, or confirm that leaf keys are unique across `source_flags_json` groups; (b) probe: search the six names in `NB_GLD_SRV_POI_INFO` (`DEST_COLS`) and `sql/postgres/gld_srv_serve.pg.sql`, and list the hits.

**Q15. Which partner keys feed the place type lookup?**
- Description: the entity notebook reads the partner place type only from `main_category` today. D-35 names seven group keys.
- Example: an `f_n_b` partner POI carries its classification under `main_cuisine`, which the current read path does not look at.
- Recommendation: read the group key of the POI's sector as listed in `business_category_gg.json` → `sectors` (`enum_group_code`); the Architect confirms. The actual partner payload keys are a runtime fact: probe the distinct keys of `amentities` per `business_sector` before fixing the rule.
