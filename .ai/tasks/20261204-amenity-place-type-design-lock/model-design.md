# Model design — 20261204-amenity-place-type-design-lock

## Scope

Base task: `20261204-amenity-place-type-design-lock` (documents only, D-02). This file is the data model for the accepted proposal, amended to the ledger D-01..D-97 after review round 1 (SQL-001): one merged dictionary (D-96) and the single-valued sector-label rule (D-97).

- `proposal.md` §1 (table boundaries), §4 (incremental flow, column side only), §5 (dictionary replacement), §6 (consumers), §7 (policy), and the rows of `## Dòng thay đổi`. `## ctrl_cfg_schema_registry` stays "not applicable" (D-53).
- `decision.md` → `Quyết định hiện hành`: D-03, D-04, D-08, D-10 to D-15, D-18, D-21, D-24, D-27 to D-31, D-33 to D-36, D-38 to D-87, D-91 to D-97. Where `proposal.md`, `architecture.md` or the earlier version of this file differs, `decision.md` wins.
- `architecture.md` §3 (invariants I1–I10), §5 (recomputed totals), §6.1 (technical column values), §6.2 (dictionary build steps), §12 (quarantine cases) are cited, not redefined. They still describe two dictionaries; they are read here with D-96 / D-97 applied, and the Architect re-runs after this lane. D-88 to D-90 are architecture decisions and are only referenced.
- Not in scope: invariants, state ownership, commit boundaries, ordering, watermark storage, retry, recovery, rollout (Architect).

How facts were obtained in this read-only run:

- No JSON file was re-read in this run. Enum keys, groups, per-sector counts and the google crosswalk are carried unchanged from the previous version of this file; they agree with the totals of `architecture.md` §5 and with the "checked and consistent" list of `reviews/round-1.md` §3.
- The merged dictionary total is rebuilt only from the components behind the old 1,134 and 1,302 totals (§Row counts). No new count was made.
- `evidence/results/raw_amenity_place_type_forms.md` §Facts now carries F-01..F-11 and P-01d as cited by D-84, D-85, D-87, D-94. Facts are used only as worded there.
- Policy counts come from `policy_design.md` §2 and `architecture.md` §5; they were not recounted.

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `amenity` | Portal PostgreSQL | one value × one `lang` (place type included, D-03, D-35) | none (portal) |
| `amenity_map_source` | Portal PostgreSQL | one raw value of one `source` and `map_type`, mapped to one value identified by (`enum_group_code`, `enum_code`) (D-04, D-66) | none (portal) |
| `policy` | Portal PostgreSQL | one `policy_code` × one `lang` (D-47) | none (portal) |
| `lh_vv_bronze.dbo.brz_pm_amenity` | bronze | one portal row read in one load; append only (D-56, D-63) | none; Copy Data Activity in `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` (D-36, D-89) |
| `lh_vv_bronze.dbo.brz_pm_amenity_map_source` | bronze | same | same |
| `lh_vv_bronze.dbo.brz_pm_policy` | bronze | same | same |
| `lh_vv_silver.dbo.slv_pm_amenity` | silver L1 | one bronze row; every version kept (D-38, D-39, D-74) | none; Copy activity of the same pipeline (`architecture.md` §6.1) |
| `lh_vv_silver.dbo.slv_pm_amenity_map_source` | silver L1 | same | same |
| `lh_vv_silver.dbo.slv_pm_policy` | silver L1 | same; no downstream reader in this task (D-47, D-26) | same |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | silver | one active map row × one `lang`; place type rows and amenity rows together, told apart by `is_category` (D-40, D-91 a, D-96) | `NB_SLV_REF_DICTIONARY_AMENITIES` in `PL_VV_TRANS_SLV_TO_ENR_15M` (D-96; pattern `NB_<UPPER(trg_tbl)>`, `02_NAMING_CONVENTION.md` §2) |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | silver L2 | unchanged | `NB_SLV_POI_ENTITY_NON_ENRICH` |
| `lh_vv_silver.dbo.slv_poi_amenity` | silver L2 | one POI × one amenity value (`enum_group_code`, `enum_code`) × one `lang` (D-41, D-70) | `NB_SLV_POI_AMENITY` |
| `lh_vv_gold.dbo.gld_srv_poi_amenity` | gold | same as `slv_poi_amenity` (D-58, D-70) | `NB_GLD_SRV_POI_AMENITY` |
| `apps.srv_poi_amenity` | serving PostgreSQL | same as gold (D-58, D-70) | none; DDL in `sql/postgres/gld_srv_serve.pg.sql` |
| `lh_vv_gold.enr.gld_enr_poi_info` | gold | unchanged | `NB_ENR_POI_INFO` |
| `gld_srv_poi_info` | gold | unchanged; one column added (D-95) | `NB_GLD_SRV_POI_INFO` |
| `apps.srv_poi_info` | serving PostgreSQL | unchanged; one column added (D-95) | none; DDL in `sql/postgres/gld_srv_serve.pg.sql` |
| `gld_init_srv_poi_amenity` and the legacy init of `gld_srv_poi_amenity` | gold (hand-run) | same as `gld_srv_poi_amenity` | `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI`; DDL in `NB_SETUP_GLD_INIT_DDL` |

Retired: `lh_vv_silver.dbo.ref_dictionary_amenities`, `lh_vv_silver.dbo.ref_dictionary_place_type` (D-40).

Not created: `slv_ref_dictionary_place_type` and node `NB_SLV_REF_DICTIONARY_PLACE_TYPE` (D-40, D-96). No table, edge, consumer or cutover step refers to them.

## Keys

`poi_id` is unchanged and never includes language. Formula source: `AGENTS.md` §7 (third party `uuid_format(md5(concat(source_name, source_id)))`, `HASH_MD5_UUID`; partner `uuid_md5(id, lit('partner'))`). Adding `lang` to a grain adds a separate key column.

| table | primary key | business key (UNIQUE) | foreign key |
|---|---|---|---|
| `amenity` | (`amenity_id`, `lang`) (D-03) | `amenity_hash`, equal to uniqueness of (`business_sector_code`, `category_group_code`, `enum_group_code`, `enum_code`, `lang`). `enum_code` alone is not unique (D-66) | none |
| `amenity_map_source` | `enum_map_id` (D-04) | (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`) (D-66) | Logical reference (`enum_group_code`, `enum_code`) → `amenity`. Not declarable as a PostgreSQL FK because the target pair repeats per `lang` |
| `policy` | (`policy_id`, `lang`) (D-47) | `policy_hash` over (`business_sector_code`, `category_group_code`, `policy_group_code`, `group_policy_code`, `policy_code`, `lang`) (D-72) | none |
| `brz_pm_*` | none (append-only raw) | none | none |
| `slv_pm_*` | none; every version kept (D-38). Version identity: portal PK + `updated_at`; identical duplicates are possible because of the D-63 overlap | none | none |
| `slv_ref_dictionary_amenities` | (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`) (D-91 a, D-96). `is_category` is not a key column: it is a function of `enum_group_code`, which is in the key | same | logical: `enum_map_id`, `amenity_id` carried from L1 (D-08) |
| `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` | (`poi_id`, `enum_group_code`, `enum_code`, `lang`) (D-70). `amenity_raw` is in neither key nor columns | same | `poi_id` → POI; logical (`enum_group_code`, `enum_code`, `lang`) → rows of `slv_ref_dictionary_amenities` with `is_category = false`. The triple is not unique there (several map rows per value) |
| `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`, `apps.srv_poi_info` | unchanged | unchanged | logical: `business_category_code` → `enum_code` of rows with `is_category = true`, or a `business_sector_code` on the D-92 fallback |

Why the map key carries `enum_group_code` and `enum_code` (D-66):

- `enum_map_value` is not unique per (`source`, `map_type`). Facts from the files:
  - Partner: the same enum text exists in several sector files (for example the Wi-Fi and parking values); each sector yields its own `enum_code` (D-28).
  - Google `gg_bool`: one leaf key maps to amenities of several sectors (the two parking-lot keys map to the parking value of four sectors in the crosswalk below).
  - Google `gg_type`: one type is both a place type in `gg_type_map` and an amenity token of the crosswalk, and one token maps to amenities of two sectors (the bar tokens, the restaurant token).
- `enum_code` is not unique per value: two `f_n_b` codes exist under both `specialty_tags` (`f_n_b.json`) and `main_cuisine` (`business_category_gg.json`). The pair (`enum_group_code`, `enum_code`) identifies one value; the map joins on that pair and never on `enum_code` alone (D-66, `architecture.md` I4).
- Many-to-one stays allowed: several google types may point to one value (D-60).

Consequences of the merge (D-96):

- A google type that is both a place type and an amenity token now has rows of both kinds in one table. The key still separates them (different `enum_group_code` / `enum_code`). Every consumer therefore filters `is_category` before it matches; a lookup without that filter is wrong.
- A lookup by `enum_code` + `lang` (D-82) must also filter `is_category = true`, because of the two `f_n_b` codes above.

Data rules on subsets, not table-wide constraints (checked by the seed assertions of `architecture.md` §17 and quarantined at build time per `architecture.md` §12). After D-96 both rules are evaluated on the `is_category = true` rows of the merged table only:

- Google place type: among rows with `is_category = true`, `source_name = 'google'`, `map_type = 'gg_type'`, one `enum_map_value` resolves to exactly one place type (D-60). An `is_category = false` row with the same `enum_map_value` does not count as a second place type and is not quarantined by this rule.
- Partner place type: among rows with `is_category = true`, `source_name = 'partner'`, within (`business_sector_code`, `enum_group_code`), one `enum_map_value` resolves to one `enum_code`.
- Amenity lookups (`is_category = false`) are filtered by the POI's sector (D-64, D-69); the map table needs no sector column because the sector comes from the joined value row.

## Columns

Affected columns only. Portal types are the locked physical types of D-75. Lakehouse types are Spark SQL types.

### Portal

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `amenity` | `amenity_id` | text | no | random UUID, one per value, written explicitly by the D-23 script for the three `lang` rows; no column default | D-03, D-08, D-73, D-75; PK part |
| `amenity` | `lang` | text | no | `vi` / `en` / `ko` key of the JSON labels | D-03; PK part |
| `amenity` | `business_sector_code` | text | no | file name without `.json`, spelled `accommodation`; `public_poi` from `business_category_gg.json` | D-34, D-18, D-61 |
| `amenity` | `business_sector` | text | no | `category.<lang>`; `sectors.<sector>.business_sector.<lang>` for `business_category_gg.json` | D-34 (sector label) |
| `amenity` | `category_group_code` | text | no | name of key 2; `sectors.<sector>.category_group_code` for new business categories; D-81 for the 18 new amenities | `amenity_design.md` §3; D-34, D-81 |
| `amenity` | `category_group` | text | no | `<key 2>.field_title.<lang>` | `amenity_design.md` §4; D-34 |
| `amenity` | `enum_group_code` | text | no | last-level field key; `sectors.<sector>.enum_group_code` for new business categories; D-81 for the 18 new amenities | D-34, D-35, D-81 |
| `amenity` | `amenity_group` | text | no | `<field>.field_title.<lang>` | D-57 keeps the name |
| `amenity` | `enum_code` | text | no | `business_sector_code` + `-` + snake(enum); snake rule in `amenity_design.md` §5. New google amenities: `business_sector_code` + `-` + snake_case(leaf key) | D-28, D-34, D-68 a, D-79 |
| `amenity` | `enum_label` | text | no | `<field>.enum.<enum>.<lang>`; `enum_label.<lang>` of `business_category_gg.json` for new business categories; labels of D-81 for the 18 new amenities | D-34, D-62, D-81 |
| `amenity` | `amenity_hash` | text | no | `uuid_format(md5(concat_ws('\|', business_sector_code, category_group_code, enum_group_code, enum_code, lang)))`. Whether it is a generated column or written by the backend is decided by the Portal team; Fabric only reads the value | D-03, D-75, D-83; UNIQUE |
| `amenity` | `is_active` | boolean | no, default `true` | portal | D-03, D-45 |
| `amenity` | `created_at` | timestamptz (UTC) | no | portal | `amenity_design.md` §3; D-75 |
| `amenity` | `updated_at` | timestamptz (UTC) | no | portal, set on each successful update | D-27, D-46, D-75; watermark column (D-63) |
| `amenity` | `enum`, `ingestion_ts`, `deleted_at`, `row_hash` | — | — | — | Not created: D-03, D-45; `row_hash` is named `amenity_hash` |
| `amenity_map_source` | `enum_map_id` | text | no, default portal-generated random UUID | portal | D-04, D-34, D-73, D-75; PK |
| `amenity_map_source` | `enum_group_code` | text | no | group of the target value. Partner: the field key of the enum. Google place type: `sectors.<business_sector_code>.enum_group_code` (`gg_type_map` rows carry none; `architecture.md` §5). Google amenity: column `enum_group_code` of the crosswalk below | D-66 |
| `amenity_map_source` | `enum_code` | text | no | target value | D-04, D-28, D-66 |
| `amenity_map_source` | `source` | text | no | `partner` or `google` | D-04, D-12 |
| `amenity_map_source` | `map_type` | text | no | `enum`, `gg_type`, `gg_bool` | D-04, D-43 |
| `amenity_map_source` | `enum_map_value` | text | no | partner: JSON enum key verbatim; `gg_type`: google type; `gg_bool`: leaf key | D-04, D-43, D-44, D-84 |
| `amenity_map_source` | `is_active` | boolean | no, default `true` | portal | D-66, D-45 |
| `amenity_map_source` | `created_at`, `updated_at` | timestamptz (UTC) | no | portal | D-66, D-27, D-63, D-75 |
| `policy` | `policy_id` | text | no | random UUID, one per `policy_code`, written explicitly by the D-23 script for the three `lang` rows | D-47, D-73, D-75; PK part |
| `policy` | `lang` | text | no | `vi` / `en` / `ko` | D-47; PK part |
| `policy` | `business_sector_code` | text | no | file name, spelled `accommodation` | D-57, D-18 |
| `policy` | `business_sector` | text | no | `category.<lang>` | D-57 |
| `policy` | `category_group_code` | text | no | `policies`; `other`: `destination_regulations` | `policy_design.md` §3 |
| `policy` | `category_group` | text | yes | `policies.field_title.<lang>` | `policy_design.md` §4, §11 (missing for one sector) |
| `policy` | `policy_group_code` | text | no | key right under `policies` | D-72 |
| `policy` | `policy_group` | text | no | `<policy_group_code>.field_title.<lang>` | D-72 |
| `policy` | `group_policy_code` | text | no | field key; equals `policy_code` when the field has no enum | D-31, D-55 |
| `policy` | `group_policy` | text | yes | `<field>.field_title.<lang>` | D-31; NULL for fields without `field_title` (`policy_design.md` §11) |
| `policy` | `policy_code` | text | no | field key (D-24) or snake(enum value) (D-31; rule `policy_design.md` §7) | D-24, D-31 |
| `policy` | `policy` | text | yes | enum label, or `field_title.<lang>` for a field without enum; array enum without label uses the enum itself | D-24, D-31; `policy_design.md` §6, §11 |
| `policy` | `enum` | text | yes | original enum value; NULL for a field without enum | D-55 |
| `policy` | `sort_order` | integer | yes | position in the file from 1; NULL for a field without enum | D-55 |
| `policy` | `policy_hash` | text | no | D-03 form over (`business_sector_code`, `category_group_code`, `policy_group_code`, `group_policy_code`, `policy_code`, `lang`); owner per D-83 | D-47, D-72, D-75, D-83; UNIQUE |
| `policy` | `is_active` | boolean | no, default `true` | portal | D-13 |
| `policy` | `created_at`, `updated_at` | timestamptz (UTC) | no | portal | D-13, D-27, D-75 |
| `policy` | `data_type`, `item_type`, `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex` | — | — | — | Not created: D-15 |

### Bronze and silver L1

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy` | every portal column, same name | expected: text → `STRING`; boolean → `BOOLEAN`; timestamptz → `TIMESTAMP`; integer → `INT` | as read | portal table of the same name | D-36, D-56; explicit mapping declared in the pipeline (D-53). The types the Copy Data Activity actually writes are recorded from one DEV copy before the DDL is written, in the implementation task (D-74; `architecture.md` §17 V2) |
| `brz_pm_*` | `_loaded_at` | `TIMESTAMP` | no | value defined in `architecture.md` §6.1 step 3 | D-74. Entered as `[PROPOSED]` in `02_NAMING_CONVENTION.md` §5.2 by the implementation task |
| `brz_pm_*` | `_pipeline_run_id` | `STRING` | no | `@pipeline().RunId` | D-74; same convention entry |
| `brz_pm_*` | `_watermark_from` | `TIMESTAMP` | yes | lower bound of the read; NULL on a full read | D-63, D-74; same convention entry |
| `brz_pm_*` | write mode | — | — | — | Append only; rows are never updated (`proposal.md` constraint 3, D-63) |
| `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy` | every bronze column, same name and type, including the three technical columns | as bronze | as bronze | `brz_pm_*` of the same suffix | D-38, D-39, D-74: 1:1, no business transform, all versions kept. Portal `created_at` / `updated_at` keep their names; no `src_` rename and no platform audit columns |

### Dictionary

One table, one node (D-96). Build steps: `architecture.md` §6.2 steps 1–5, read with D-96 applied to step 5. Model-relevant content:

1. Latest version per portal key ((`amenity_id`, `lang`) for `slv_pm_amenity`; `enum_map_id` for `slv_pm_amenity_map_source`), ordered `updated_at` DESC, `_loaded_at` DESC, `_pipeline_run_id` DESC.
2. Completeness gate (I9) before any filter.
3. `is_active = true` on both sides (D-45).
4. Inner join map to value on (`enum_group_code`, `enum_code`); one row per `lang` of the value.
5. No split. Compute `is_category`; apply the two quarantine rules of §Keys to the `is_category = true` rows (plus the map-row-joins-several-values case of `architecture.md` §12, which applies to all rows); write one table.

Multi-language shape (D-10): one row per `lang`. A new language adds rows and no column.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `slv_ref_dictionary_amenities` | `source_name` | `STRING` | no | `slv_pm_amenity_map_source.source` | D-12; name kept from the old tables; key part |
| `slv_ref_dictionary_amenities` | `map_type` | `STRING` | no | map `map_type` | D-43: `enum`, `gg_type`, `gg_bool`. Rows with `is_category = true` carry only `enum` (partner) or `gg_type` (google) (D-25, D-42); key part |
| `slv_ref_dictionary_amenities` | `enum_map_value` | `STRING` | no | map `enum_map_value`, verbatim | D-96: the one raw column; the name `place_type` is not used. D-44: normalization stays in the consumer; key part |
| `slv_ref_dictionary_amenities` | `enum_group_code` | `STRING` | no | map `enum_group_code` (equal to the value's by the join) | D-66, D-91 a; key part; last segment of the D-80 path for `is_category = true` rows |
| `slv_ref_dictionary_amenities` | `enum_code` | `STRING` | no | map `enum_code` | D-28, D-66; key part; feeds `business_category_code` for `is_category = true` rows (D-71) |
| `slv_ref_dictionary_amenities` | `lang` | `STRING` | no | `slv_pm_amenity.lang` | D-10, D-41; key part |
| `slv_ref_dictionary_amenities` | `is_category` | `BOOLEAN` | no | computed by the node: `true` when `enum_group_code` is in the D-35 set, else `false` | D-96. The D-35 set is written only in `NB_SLV_REF_DICTIONARY_AMENITIES`; consumers filter on this column and never repeat the set |
| `slv_ref_dictionary_amenities` | `business_sector_code` | `STRING` | no | value row | D-34; sector filter of D-64 / D-69; entity `business_sector` for a matched place type (D-42); pair key of the D-97 label rule |
| `slv_ref_dictionary_amenities` | `business_sector` | `STRING` | no | value row, sector label of `lang` | D-34; input of the D-97 label rule |
| `slv_ref_dictionary_amenities` | `category_group_code` | `STRING` | no | value row | D-34, D-91 b, D-96: on every row. For `is_category = true` rows it is the first segment of the D-80 / D-94 path; no path is pinned in a notebook |
| `slv_ref_dictionary_amenities` | `category_group` | `STRING` | no | value row, label of `lang` | D-34, D-96: on every row |
| `slv_ref_dictionary_amenities` | `amenity_group` | `STRING` | no | value row, label of `lang` | D-57, D-96: on every row |
| `slv_ref_dictionary_amenities` | `enum_label` | `STRING` | no | value row, label of `lang` | D-34, D-96: the one label column. For `is_category = true` rows it is the business category label; the dictionary has no `business_category` column |
| `slv_ref_dictionary_amenities` | `enum_map_id` | `STRING` | no | L1 key of the map row | D-08, I1: carried, never generated in Fabric |
| `slv_ref_dictionary_amenities` | `amenity_id` | `STRING` | no | L1 key of the value row | D-08, I1 |
| `slv_ref_dictionary_amenities` | `row_hash` | `STRING` | platform | node library | `02_NAMING_CONVENTION.md` §5.2 (silver L2) |
| `slv_ref_dictionary_amenities` | `created_at`, `updated_at`, `deleted_at` | `TIMESTAMP` ×3 | platform | node library | `02_NAMING_CONVENTION.md` §5.2. Portal `created_at` / `updated_at` are not carried, because a business column may not share a technical column name |
| `slv_ref_dictionary_amenities` | `is_active` | — | — | — | Not created: only active rows are live (D-45); a deactivated value is soft-deleted through `deleted_at` (`architecture.md` §12) |
| `slv_ref_dictionary_amenities` | `place_type`, `business_category` | — | — | — | Not created (D-96) |

Old → new mapping for every column a consumer reads today (`problem-analysis.md` H2.1, H2.3, H2.4). Every new column is in `slv_ref_dictionary_amenities`.

| old table | old column | new column |
|---|---|---|
| `ref_dictionary_place_type` | (table) | rows with `is_category = true` |
| `ref_dictionary_place_type` | `source_name` | `source_name` |
| `ref_dictionary_place_type` | `place_type` | `enum_map_value`, with `map_type` (`gg_type` google, `enum` partner); `enum_group_code`, `enum_code`, `lang` complete the key |
| `ref_dictionary_place_type` | `is_active` | dropped; live rows are active |
| `ref_dictionary_place_type` | `business_sector` (code) | `business_sector_code` |
| `ref_dictionary_place_type` | `business_category` | `enum_label` of the row with `lang = 'en'`; code in `enum_code` |
| `ref_dictionary_place_type` | `business_category_vi` | `enum_label` of the row with `lang = 'vi'` (dictionary only; the entity and gold columns are dropped, D-71, D-95) |
| `ref_dictionary_place_type` | `category_group` (old meaning) | dropped (D-30). The new `category_group_code` / `category_group` are the JSON key 2 and its label, a different meaning |
| `ref_dictionary_place_type` | `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | dropped (D-14) |
| `ref_dictionary_place_type` | `updated_at` | platform `updated_at` |
| `ref_dictionary_amenities` | (table) | rows with `is_category = false` |
| `ref_dictionary_amenities` | `source_name` | `source_name` |
| `ref_dictionary_amenities` | `is_active` | dropped; live rows are active |
| `ref_dictionary_amenities` | `business_sector` (code) | `business_sector_code` |
| `ref_dictionary_amenities` | `amenity_group` (code) | `enum_group_code`. The name `amenity_group` now holds the label (D-57, D-70) |
| `ref_dictionary_amenities` | `amenity_raw` | `map_type` + `enum_map_value`. Google is one leaf key or one type per row; no path, no `json_type` string (D-04, D-43) |
| `ref_dictionary_amenities` | `amenity` | (`enum_group_code`, `enum_code`) |
| `ref_dictionary_amenities` | `amenity_en` | `enum_label` of `lang = 'en'` |
| `ref_dictionary_amenities` | `amenity_vi` | `enum_label` of `lang = 'vi'` |
| `ref_dictionary_amenities` | `service_flags` | dropped (D-14) |

### Sector label for the unmatched place type fallback (D-92, D-97)

This is a derived read of the dictionary, not a new table.

- Relation: (`business_sector_code`, `lang`) → `sector_label`, where `sector_label` = `min(business_sector)` over every live row of `slv_ref_dictionary_amenities` with that pair, both `is_category = true` and `is_category = false`.
- Grain: exactly one row per (`business_sector_code`, `lang`). A join on that pair cannot fan out, so it cannot raise the duplicate-key `QualityGateError` of `slv_poi_entity_non_enrich` (`reviews/round-1.md` SQL-001).
- Determinism: the result depends only on the set of live dictionary rows; the same dictionary state gives the same label on every rerun, also while a sector-label edit has reached only some value rows (D-46).
- Why both `is_category` values: a sector may have rows of one kind only (`tour_n_activities` has no business category, D-61; `public_poi` has business categories only, §Row counts).
- A sector with no live dictionary row has no label; the D-92 branch fallback applies.
- Dictionary-node metric in `qg_json` (D-97): the number of (`business_sector_code`, `lang`) pairs with more than one distinct `business_sector` among the live rows written by the node. Zero means the `min()` picks among equal labels. Name `[PROPOSED]` `sector_label_conflicts`; the Architect fixes the name with the other metrics of `architecture.md` §13.

### Downstream tables

Full column list of `slv_poi_amenity`, `gld_srv_poi_amenity` and `apps.srv_poi_amenity` after the change (D-70). Types are `STRING` in the lakehouses and `text` in PostgreSQL. "Dictionary" means rows of `slv_ref_dictionary_amenities` with `is_category = false`.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| the three tables | `poi_id` | `STRING` | no | unchanged | `AGENTS.md` §7; key part |
| the three tables | `business_sector` | `STRING` | no | dictionary `business_sector_code` (the code) | D-70 |
| the three tables | `enum_group_code` | `STRING` | no | dictionary | D-70; key part; replaces the old code column `amenity_group` |
| the three tables | `enum_code` | `STRING` | no | dictionary | D-70; key part; replaces old `amenity`. D-48: a row without a dictionary hit is not written |
| the three tables | `lang` | `STRING` | no | dictionary | D-41, D-58; key part |
| the three tables | `amenity_group` | `STRING` | no | dictionary label of `lang` | D-57, D-70 |
| the three tables | `enum_label` | `STRING` | no | dictionary label of `lang` | replaces `amenity_en`, `amenity_vi` (D-41) |
| the three tables | `row_hash`, `created_at`, `updated_at`, `deleted_at` | `STRING`, `TIMESTAMP` ×3 | platform | node library | unchanged (`02_NAMING_CONVENTION.md` §5.2) |
| `apps.srv_poi_amenity` | `ingestion_ts` | timestamp | yes | unchanged | present in `sql/postgres/gld_srv_serve.pg.sql` |
| the three tables | `amenity_raw` | — | — | — | absent from key and columns (D-70). Two raw values that map to one value give one row per `lang` (I7) |
| the three tables | `amenity`, `amenity_en`, `amenity_vi` | — | — | — | replaced as above (D-28, D-41) |
| the three tables | `service_flags` | — | — | — | absent (D-50, D-65) |
| the three tables | `is_category` | — | — | — | not carried; every row comes from an `is_category = false` dictionary row |
| `slv_poi_entity_non_enrich` | `business_sector` | `STRING` | as today | `business_sector_code` of the matched dictionary row with `is_category = true` | D-42, D-96. Unmatched POI: the branch's current value (the google branch writes `other`, D-92) |
| `slv_poi_entity_non_enrich` | `business_category_code` | `STRING` | yes | `enum_code` of the matched dictionary row with `is_category = true` | D-71, D-95. Unmatched POI: the POI's `business_sector_code` (D-92); google branch with sector `other`: `other`. Accepted: a partner POI with NULL sector has NULL (D-92) |
| `slv_poi_entity_non_enrich` | `business_category` | `STRING` | as today | `enum_label` of the matched dictionary row with `is_category = true` at `lang = 'en'` | D-82, D-96. Unmatched POI: `sector_label` of (`business_sector_code`, `'en'`) by the D-97 rule; no label for the sector: branch fallback `other` (D-92). Other languages: for a matched POI, look up `enum_label` by `business_category_code` + `lang` with `is_category = true`, taking distinct (`enum_code`, `lang`, `enum_label`) because several map rows share one code; for an unmatched POI, `sector_label` of (`business_sector_code`, `lang`) |
| `slv_poi_entity_non_enrich` | `business_category_vi` | — | — | — | dropped (D-71) |
| `slv_poi_entity_non_enrich` | `category_group` | — | — | — | dropped (D-30, D-50) |
| `slv_poi_entity_non_enrich` | `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | — | — | — | dropped (D-50) |
| `gld_enr_poi_info` | `business_category_code` | `STRING` | yes | `slv_poi_entity_non_enrich.business_category_code` | added (D-95) |
| `gld_enr_poi_info` | `business_category_vi` | — | — | — | dropped (D-95) |
| `gld_enr_poi_info` | `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | — | — | — | dropped (D-50) |
| `gld_enr_poi_info` | `service_flag` | — | — | — | dropped (D-50) |
| `gld_srv_poi_info` | `business_category_code` | `STRING` | yes | `slv_poi_entity_non_enrich.business_category_code`, through `ENT_COLS`, `ENTITY_OUT_COLS`, `OUT_COLS` of `NB_GLD_SRV_POI_INFO` | added (D-95) |
| `apps.srv_poi_info` | `business_category_code` | text | yes | `gld_srv_poi_info` | added (D-95); DDL in `sql/postgres/gld_srv_serve.pg.sql`. API field: API task (D-17) |
| `NB_GLD_SRV_POI_INFO` `ENTITY_OUT_COLS` | `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`, `business_category_vi` | — | — | — | removed from the tuple and from `_require` (D-50, D-95). None of the seven is in `DEST_COLS` or in `sql/postgres/gld_srv_serve.pg.sql`, so `gld_srv_poi_info` and `apps.srv_poi_info` lose no column (D-78, D-95) |

Lookup inputs (column side only; the rule text belongs to the design files). All four branches read `slv_ref_dictionary_amenities`.

| branch | dictionary filter | raw value | rule |
|---|---|---|---|
| google place type | `is_category = true`, `source_name = 'google'`, `map_type = 'gg_type'`; not sector-filtered | `primary_type`, then `types_json` elements, `lower(trim())` | D-42, D-44, D-96, I6 |
| partner place type | `is_category = true`, `source_name = 'partner'`, `map_type = 'enum'`, `business_sector_code` = POI sector | value at `<category_group_code>.<enum_group_code>` of the partner payload; when that key is absent, at `<category_group_code>.classification.<enum_group_code>`. Both codes are read from the dictionary rows of the POI's sector; `classification` is the one format constant, with no column in the master or the dictionary. The value is the JSON enum key, exact text. `vehicle_types` (sector `transport_route_base`): first array element | D-80, D-84, D-85, D-91 b, D-94 (F-08, F-09) |
| google amenity | `is_category = false`, `source_name = 'google'`, `map_type` in (`gg_bool`, `gg_type`), `business_sector_code` = POI sector | leaf key equal to `true`; `types_json` element | D-43, D-69, D-96 |
| partner amenity | `is_category = false`, `source_name = 'partner'`, `map_type = 'enum'`, `business_sector_code` = POI sector | enum text, `trim()` | D-44, D-64, D-96 |

A POI with NULL sector matches nothing in the three sector-filtered branches (D-64, D-69). Unmatched amenity values write no row and are logged (D-48, D-87). An unmatched place type gives the D-92 / D-97 fallback above and is logged.

### Google amenity crosswalk (D-52, D-68, D-79, D-81, D-86, D-93)

Rules used; nothing else was inferred:

- `map_type`: `FLAG_MATCH` element and every boolean leaf key → `gg_bool`; `TYPE_MATCH` and `JSON_MATCH` element → `gg_type` (D-43). A14 is `gg_bool` (D-93).
- `enum_map_value`: for `gg_bool`, the leaf key as written in the seed (D-04, D-68 a). For `gg_type`, one row per token (D-68 e).
- `enum_group_code`: the group of the target enum in the sector JSON file; for a new value, the group fixed by D-81. `category_group_code` is `facilities` for `accommodation`, `f_n_b`, `attraction` and `store_profile` for `shopping_n_retail`.
- Outcome: `LOAD` = map row to an existing JSON value; `LOAD, new value` = map row plus a new `amenity` value (3 `lang` rows, labels in D-81); `NO ROW` = not loaded.
- Excluded: the google rows of sector `other` (D-29, D-33) and all of `other.json` `ggmap_amentities` (D-11, D-67).
- Google leaf keys and google types with no row here or in `gg_type_map` are Portal configuration backlog (D-87; F-03, F-05); the two lists are written in `amenity_design.md`, not in this file.
- Every row of this crosswalk becomes a dictionary row with `is_category = false`.

`accommodation`:

| # | seed `amenity_raw` | `map_type` | `enum_map_value` | `enum_group_code` | `enum_code` | outcome |
|---|---|---|---|---|---|---|
| A01 | `parkingOptions.freeStreetParking` | `gg_bool` | `freeStreetParking` | `general_amenities` | `accommodation-free_street_parking` | LOAD, new value (D-68 a) |
| A02 | `parkingOptions.valetParking` | `gg_bool` | `valetParking` | `general_amenities` | `accommodation-valet_parking` | LOAD, new value |
| A03 | `parkingOptions.freeGarageParking` | `gg_bool` | `freeGarageParking` | `general_amenities` | `accommodation-free_garage_parking` | LOAD, new value |
| A04 | `parkingOptions.paidGarageParking` | `gg_bool` | `paidGarageParking` | `general_amenities` | `accommodation-paid_garage_parking` | LOAD, new value |
| A05 | `outdoorSeating` | `gg_bool` | `outdoorSeating` | `general_amenities` | `accommodation-outdoor_seating` | LOAD, new value |
| A06 | `restroom` | `gg_bool` | `restroom` | `general_amenities` | `accommodation-restroom` | LOAD, new value |
| A07 | `goodForChildren` | `gg_bool` | `goodForChildren` | `general_amenities` | `accommodation-good_for_children` | LOAD, new value |
| A08 | `goodForGroups` | `gg_bool` | `goodForGroups` | `general_amenities` | `accommodation-good_for_groups` | LOAD, new value |
| A09 | `liveMusic` | `gg_bool` | `liveMusic` | `general_amenities` | `accommodation-live_music` | LOAD, new value |
| A10 | `swimming_pool` | `gg_type` | `swimming_pool` | `general_amenities` | `accommodation-swimming_pool` | LOAD |
| A11 | `parkingOptions.freeParkingLot` | `gg_bool` | `freeParkingLot` | `general_amenities` | `accommodation-parking` | LOAD |
| A12 | `parkingOptions.paidParkingLot` | `gg_bool` | `paidParkingLot` | `general_amenities` | `accommodation-parking` | LOAD |
| A13 | `json_type in (...)`, the 140-token restaurant list | `gg_type` | 140 rows, one per token | `general_amenities` | `accommodation-restaurant` | LOAD (D-68 d) |
| A14 | `serves_meals = true` | `gg_bool` | `serves_meals` | `general_amenities` | `accommodation-restaurant` | LOAD (D-68 c, D-93) |
| A15 | `json_type in (...)`, 11 bar tokens | `gg_type` | 11 rows | `general_amenities` | `accommodation-bar` | LOAD |
| A16 | `servesCocktails` | `gg_bool` | `servesCocktails` | `general_amenities` | `accommodation-bar` | LOAD |
| A17 | `json_type in (...)`, 12 spa tokens | `gg_type` | 12 rows | `general_amenities` | `accommodation-spa_n_wellness` | LOAD |
| A18 | `json_type in (...)`, 6 gym tokens | `gg_type` | 6 rows | `general_amenities` | `accommodation-gym` | LOAD |
| A19 | `hot_spring` | `gg_type` | `hot_spring` | `general_amenities` | `accommodation-sauna` | LOAD |
| A20 | `sauna` | `gg_type` | `sauna` | `general_amenities` | `accommodation-sauna` | LOAD |
| A21 | `garden` | `gg_type` | `garden` | `general_amenities` | `accommodation-garden` | LOAD |
| A22 | `botanical_garden` | `gg_type` | `botanical_garden` | `general_amenities` | `accommodation-garden` | LOAD |
| A23 | `meeting_rooms` | `gg_type` | `meeting_rooms` | `general_amenities` | `accommodation-meeting_rooms` | LOAD |
| A24 | `parkingOptions.freeElectricVehicleParking` | `gg_bool` | `freeElectricVehicleParking` | `general_amenities` | `accommodation-ev_charging_station` | LOAD |
| A25 | `parkingOptions.paidElectricVehicleParking` | `gg_bool` | `paidElectricVehicleParking` | `general_amenities` | `accommodation-ev_charging_station` | LOAD |
| A26 | `json_type = 'electric_vehicle_charging_station'` | `gg_type` | `electric_vehicle_charging_station` | `general_amenities` | `accommodation-ev_charging_station` | LOAD |
| A27 | `accessibilityOptions.wheelchairAccessibleSeating` | `gg_bool` | `wheelchairAccessibleSeating` | `accessibility` | `accommodation-wheelchair_accessible_seating` | LOAD, new value (D-68 a) |
| A28 | `accessibilityOptions.wheelchairAccessibleElevator` | `gg_bool` | `wheelchairAccessibleElevator` | `accessibility` | `accommodation-wheelchair_accessible_elevator` | LOAD, new value |
| A29 | `accessibilityOptions.wheelchairAccessibleEntrance` | `gg_bool` | `wheelchairAccessibleEntrance` | `accessibility` | `accommodation-wheelchair_path` | LOAD (D-68 d) |
| A30 | `accessibilityOptions.wheelchairAccessibleRestroom` | `gg_bool` | `wheelchairAccessibleRestroom` | `accessibility` | `accommodation-grab_rail_toilet` | LOAD (D-68 d) |
| A31 | `accessibilityOptions.wheelchairAccessibleParking` | `gg_bool` | `wheelchairAccessibleParking` | `accessibility` | `accommodation-accessible_parking` | LOAD |

`f_n_b`:

| # | seed `amenity_raw` | `map_type` | `enum_map_value` | `enum_group_code` | `enum_code` | outcome |
|---|---|---|---|---|---|---|
| F01–F17 | 17 seed rows, 19 `gg_type` tokens | — | — | — | — | NO ROW as amenity (D-79); the 19 tokens are already place type rows of `gg_type_map` |
| F18 | `food_stand` | `gg_type` | `food_stand` | `specialty_tags` | `f_n_b-street_food` | LOAD |
| F19 | `street_food_gathering` | `gg_type` | `street_food_gathering` | `specialty_tags` | `f_n_b-street_food` | LOAD |
| F20 | `seafood_restaurant` | `gg_type` | `seafood_restaurant` | `specialty_tags` | `f_n_b-seafood` | LOAD |
| F21 | `oyster_bar_restaurant` | `gg_type` | `oyster_bar_restaurant` | `specialty_tags` | `f_n_b-seafood` | LOAD |
| F22 | `steakhouse` | `gg_type` | `steakhouse` | `specialty_tags` | `f_n_b-steakhouse` | LOAD (kept, D-86) |
| F22b | not in the seed | `gg_type` | `steak_house` | `specialty_tags` | `f_n_b-steakhouse` | LOAD (D-86) |
| F23 | `bakery` | `gg_type` | `bakery` | `specialty_tags` | `f_n_b-bakery` | LOAD |
| F24 | `pastry_shop` | `gg_type` | `pastry_shop` | `specialty_tags` | `f_n_b-bakery` | LOAD |
| F25 | `cake_shop` | `gg_type` | `cake_shop` | `specialty_tags` | `f_n_b-bakery` | LOAD |
| F26 | `json_type in (...)`, 11 bar tokens | `gg_type` | 11 rows | `specialty_tags` | `f_n_b-bar_pub` | LOAD (D-68 d) |
| F27 | `restroom` | `gg_bool` | `restroom` | `space_and_services` | `f_n_b-restroom` | LOAD, new value (D-68 a) |
| F28 | `goodForChildren` | `gg_bool` | `goodForChildren` | `space_and_services` | `f_n_b-good_for_children` | LOAD, new value |
| F29 | `outdoorSeating = true = true` | `gg_bool` | `outdoorSeating` | `space_and_services` | `f_n_b-outdoor_seating` | LOAD (D-68 c) |
| F30 | `accessibilityOptions.wheelchairAccessibleEntrance` | `gg_bool` | `wheelchairAccessibleEntrance` | `space_and_services` | `f_n_b-wheelchair_accessible` | LOAD |
| F31 | `goodForWatchingSports` | `gg_bool` | `goodForWatchingSports` | `space_and_services` | `f_n_b-sports_screening` | LOAD |
| F32 | `liveMusic` | `gg_bool` | `liveMusic` | `space_and_services` | `f_n_b-live_music` | LOAD |
| F33 | `parkingOptions.freeParkingLot, parkingOptions.paidParkingLot = true` | `gg_bool` | 2 rows: `freeParkingLot`, `paidParkingLot` | `space_and_services` | `f_n_b-car_parking` | LOAD (D-68 c) |
| F34 | `dineIn` | `gg_bool` | `dineIn` | `space_and_services` | `f_n_b-table_service` | LOAD |

`attraction` (T07 to T12 target enums that `attraction.json` keeps under `specialty_tags`):

| # | seed `amenity_raw` | `map_type` | `enum_map_value` | `enum_group_code` | `enum_code` | outcome |
|---|---|---|---|---|---|---|
| T01 | `accessibilityOptions.wheelchairAccessibleEntrance` | `gg_bool` | `wheelchairAccessibleEntrance` | `facilities_and_services` | `attraction-wheelchair_accessible_entrance` | LOAD, new value (D-79) |
| T02 | `accessibilityOptions.wheelchairAccessibleParking` | `gg_bool` | `wheelchairAccessibleParking` | `facilities_and_services` | `attraction-wheelchair_accessible_parking` | LOAD, new value |
| T03 | `accessibilityOptions.wheelchairAccessibleRestroom` | `gg_bool` | `wheelchairAccessibleRestroom` | `facilities_and_services` | `attraction-wheelchair_accessible_restroom` | LOAD, new value |
| T04 | `restroom` | `gg_bool` | `restroom` | `facilities_and_services` | `attraction-restroom` | LOAD, new value |
| T05 | `goodForChildren` (first seed row) | — | — | — | — | NO ROW (D-79); the key is loaded through T07 |
| T06 | `liveMusic` | `gg_bool` | `liveMusic` | `facilities_and_services` | `attraction-live_music` | LOAD, new value |
| T07 | `goodForChildren` (second seed row) | `gg_bool` | `goodForChildren` | `specialty_tags` | `attraction-family_friendly` | LOAD (D-68 c) |
| T08 | `goodForGroups` | `gg_bool` | `goodForGroups` | `specialty_tags` | `attraction-group` | LOAD (D-68 c) |
| T09 | `json_type in (...)`, 8 historical tokens | `gg_type` | 8 rows | `specialty_tags` | `attraction-history` | LOAD |
| T10 | `json_type = 'art_gallery'` | `gg_type` | `art_gallery` | `specialty_tags` | `attraction-art` | LOAD |
| T11 | `json_type = 'planetarium'` | `gg_type` | `planetarium` | `specialty_tags` | `attraction-science` | LOAD |
| T12 | `json_type in (...)`, 6 worship tokens | `gg_type` | 6 rows | `specialty_tags` | `attraction-spiritual` | LOAD |
| T13 | `parkingOptions.freeParkingLot` | `gg_bool` | `freeParkingLot` | `facilities_and_services` | `attraction-parking` | LOAD |
| T14 | `parkingOptions.paidParkingLot` | `gg_bool` | `paidParkingLot` | `facilities_and_services` | `attraction-parking` | LOAD |
| T15 | `json_type in ('restaurant', 'cafe', 'coffee_shop')` | `gg_type` | 3 rows | `facilities_and_services` | `attraction-restaurant_cafe` | LOAD |
| T16 | `json_type = 'gift_shop'` | `gg_type` | `gift_shop` | `facilities_and_services` | `attraction-gift_shop` | LOAD |

`shopping_n_retail`:

| # | seed `amenity_raw` | `map_type` | `enum_map_value` | `enum_group_code` | `enum_code` | outcome |
|---|---|---|---|---|---|---|
| S01 | `delivery` | `gg_bool` | `delivery` | `facilities_and_services` | `shopping_n_retail-shipping_delivery` | LOAD (D-68 c) |
| S02 | `paymentOptions.acceptsCreditCards` | `gg_bool` | `acceptsCreditCards` | `facilities_and_services` | `shopping_n_retail-credit_card_visa_master` | LOAD (D-68 c) |
| S03 | `parkingOptions.freeParkingLot, parkingOptions.paidParkingLot` | `gg_bool` | 2 rows: `freeParkingLot`, `paidParkingLot` | `facilities_and_services` | `shopping_n_retail-parking` | LOAD (D-68 c) |

Reconciliation of the crosswalk with `architecture.md` §5:

| slice | accommodation | f_n_b | attraction | shopping_n_retail | total |
|---|---|---|---|---|---|
| `gg_bool`, existing value, pinned today (A11, A12, A16, A24, A25, A29–A31; F30–F32, F34; T13, T14) | 8 | 4 | 2 | 0 | 14 |
| `gg_bool`, new value, D-68 a (A01–A09, A27, A28; F27, F28) | 11 | 2 | 0 | 0 | 13 |
| `gg_bool`, D-68 c (A14; F29, F33 ×2; T07, T08; S01, S02, S03 ×2) | 1 | 3 | 2 | 4 | 10 |
| `gg_bool`, new value, D-79 (T01–T04, T06) | 0 | 0 | 5 | 0 | 5 |
| `gg_bool` total | 20 | 9 | 9 | 4 | 42 |
| `gg_type` from `TYPE_MATCH` (A10, A19–A23; F18–F25) | 6 | 8 | 0 | 0 | 14 |
| `gg_type` from `JSON_MATCH` tokens (A13 140, A15 11, A17 12, A18 6, A26 1; F26 11; T09 8, T10 1, T11 1, T12 6, T15 3, T16 1) | 170 | 11 | 20 | 0 | 201 |
| `gg_type`, D-86 (`steak_house`) | 0 | 1 | 0 | 0 | 1 |
| `gg_type` amenity total | 176 | 20 | 20 | 0 | 216 |

No two rows of the crosswalk share (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`). The token lists of A13, A15, A17, A18, F26, T09 and T12 were not re-read; uniqueness across their tokens is a seed assertion (`architecture.md` §17).

### Row counts (first load)

Totals are those of `architecture.md` §5 (D-67, D-68, D-79, D-86, D-93), with the two dictionary totals added into one (D-96). Counting rule: one value = one key under a field's `enum` object, in the second top-level key of a sector file, after the exclusions of `amenity_design.md` §2. A value is a business category when its `enum_group_code` is in the D-35 set, otherwise an amenity. Not loaded: `other.json` and `attraction` `supported_languages` (D-67).

Values of `amenity` by sector:

| sector code | JSON business category | JSON amenity | new business category (`business_category_gg.json`, D-59) | new amenity (D-68 a, D-79) | values |
|---|---|---|---|---|---|
| `accommodation` | 6 | 34 | 8 | 11 | 59 |
| `attraction` | 13 | 22 | 11 | 5 | 51 |
| `event` | 5 | 9 | 0 | 0 | 14 |
| `f_n_b` | 16 | 25 | 20 | 2 | 63 |
| `shopping_n_retail` | 13 | 23 | 3 | 0 | 39 |
| `spa_n_wellness` | 10 | 16 | 3 | 0 | 29 |
| `tour_n_activities` | 0 (D-61) | 18 | 0 | 0 | 18 |
| `transport_on_demand` | 4 | 6 | 1 | 0 | 11 |
| `transport_route_base` | 6 | 15 | 0 | 0 | 21 |
| `vehicle_rental` | 5 | 8 | 0 | 0 | 13 |
| `public_poi` (D-61) | 0 | 0 | 18 | 0 | 18 |
| total | 78 | 176 | 64 | 18 | 336 |

| table | slice | how built | rows |
|---|---|---|---|
| `amenity` | values | 254 JSON (78 + 176) + 64 new business categories + 18 new amenities = 336; 142 business category (78 + 64), 194 amenity (176 + 18) | 336 values |
| `amenity` | rows | 336 × 3 `lang` | 1,008 |
| `amenity_map_source` | `partner` / `enum` | every enum of the 10 loaded files (D-51, D-67): 78 place type + 176 amenity | 254 |
| `amenity_map_source` | `google` / `gg_type`, place type | `gg_type_map`: 101 `json_exact` + 42 `json_alias` + 157 `new` (D-59, D-76) | 300 |
| `amenity_map_source` | `google` / `gg_type`, amenity | 14 + 201 + 1 (crosswalk reconciliation) | 216 |
| `amenity_map_source` | `google` / `gg_bool` | 14 + 13 + 10 + 5 (crosswalk reconciliation; A14 included, D-93) | 42 |
| `amenity_map_source` | total | 254 + 300 + 216 + 42 | 812 |
| `policy` | values | 87 fields without enum + 81 enum values | 168 |
| `policy` | rows | 168 × 3 `lang` | 504 |
| `slv_ref_dictionary_amenities` | `is_category = true` | (78 partner `enum` + 300 google `gg_type`) = 378 map rows × 3 `lang`; the old place type dictionary total | 1,134 |
| `slv_ref_dictionary_amenities` | `is_category = false` | (176 partner `enum` + 216 google `gg_type` + 42 google `gg_bool`) = 434 map rows × 3 `lang`; the old amenity dictionary total | 1,302 |
| `slv_ref_dictionary_amenities` | total | 378 + 434 = 812 map rows (equal to the `amenity_map_source` total) × 3 `lang` = 1,134 + 1,302 | 2,436 |

The dictionary total assumes every seed row is active, every map row joins exactly one value per `lang`, and no row is quarantined (`architecture.md` §5, §17). The 64 new business categories and the 18 new amenities have google map rows only (D-51 covers the JSON enums).

### Consumer impact at column level

| consumer | old column or object | new |
|---|---|---|
| `NB_SLV_REF_DICTIONARY_AMENITIES` (new node) | — | builds the one dictionary; the only place where the D-35 set is written (D-96); writes the D-97 metric to `qg_json` |
| `NB_SLV_POI_ENTITY_NON_ENRICH` `b1entitybuild` | `SPEC.inputs["dict"]` = `ref_dictionary_place_type` | `slv_ref_dictionary_amenities`, rows with `is_category = true` (D-40, D-96) |
| same | `source_name`, `place_type` | `source_name`, `enum_map_value`, plus `map_type` (`gg_type` for google, `enum` for partner) |
| same | `is_active` | dropped; no filter needed |
| same | `business_sector` | `business_sector_code` |
| same | `business_category`, `business_category_vi` | entity `business_category` = `enum_label` at `lang = 'en'`; `business_category_code` = `enum_code` (D-71, D-82, D-96) |
| same | partner `primary_type` read from `main_category` only | value at `<category_group_code>.<enum_group_code>`, else `<category_group_code>.classification.<enum_group_code>`, both codes from the `is_category = true` rows of the POI's sector; `vehicle_types` first element (D-80, D-84, D-85, D-94) |
| same | unmatched POI | `business_category_code` = POI `business_sector_code`; `business_category` = D-97 `sector_label` at `lang = 'en'`, read from all dictionary rows of that sector (both `is_category` values); no label: branch fallback `other` / `other` (D-92, D-97) |
| same | `category_group`, five estimate columns, their guards, the partner derivation | dropped (D-14, D-20, D-30) |
| same, target `slv_poi_entity_non_enrich` | `category_group`, five estimate columns, `business_category_vi` | dropped (D-50, D-71); `business_category_code` added (D-95) |
| `NB_SLV_POI_AMENITY` `d1amenmatch` | `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`, `resolve_condition` | removed; the condition is `map_type` + `enum_map_value` (D-43) |
| `NB_SLV_POI_AMENITY` `d1amenbuild` | `SPEC.inputs["dict"]` = `ref_dictionary_amenities` | `slv_ref_dictionary_amenities`, rows with `is_category = false` (D-96) |
| same | `OUT_COLS` (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags`) | (`poi_id`, `business_sector`, `enum_group_code`, `enum_code`, `lang`, `amenity_group`, `enum_label`) |
| same | `pk` (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`) | (`poi_id`, `enum_group_code`, `enum_code`, `lang`) (D-70) |
| same | google and partner lookups | both filtered by the POI's sector (D-64, D-69) |
| same | partner row without a dictionary hit (labels NULL) | not written (D-48) |
| `NB_GLD_SRV_POI_AMENITY` | `OUT_COLS`, `pk` | same lists as `slv_poi_amenity` (D-58, D-65, D-70) |
| `sql/postgres/gld_srv_serve.pg.sql` `apps.srv_poi_amenity` | `amenity_group` (code), `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags`; PK of four columns | `enum_group_code`, `enum_code`, `lang`, `amenity_group` (label), `enum_label`; PK (`poi_id`, `enum_group_code`, `enum_code`, `lang`); `ingestion_ts` kept |
| `sql/postgres/gld_srv_serve.pg.sql` `apps.srv_poi_info` | — | `business_category_code text` added (D-95) |
| `NB_ENR_POI_INFO` cell `36415d3b` | `REQUIRED_COLS["entity"]`: `avg_range_min`, `canonical_candidate` | removed |
| same | output `business_category_vi` | removed; output `business_category_code` added from the entity (D-95) |
| same | `REQUIRED_COLS["amenity"]`: `service_flags`; `_service_flag`; output `service_flag` | removed. Whether the `slv_poi_amenity` input stays: `architecture.md` §6.3 |
| same | outputs `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | removed, with the checks `avg_range_min_unfixed` and `service_flag IS NULL` |
| `NB_GLD_SRV_POI_INFO` `srvinfobuild` | `ENTITY_OUT_COLS`, `_require` | six D-50 names and `business_category_vi` removed (D-50, D-95). `business_category_code` added to `ENT_COLS`, `ENTITY_OUT_COLS`, `OUT_COLS` (D-95). `gld_srv_poi_info` and `apps.srv_poi_info` lose no column (D-78) and gain `business_category_code` |
| `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI` | dictionary `ref_dictionary_amenities`; join on `source_name`, `business_sector`, token = `amenity_raw` / `amenity_en` / `amenity_vi` | read `slv_ref_dictionary_amenities` rows with `is_category = false` only, never L1 (D-77, D-96); token = `enum_map_value`, or `enum_label` at `lang` `en` / `vi` (D-49); output columns and key as `gld_srv_poi_amenity` |
| `NB_SETUP_GLD_INIT_DDL` | DDL of `gld_init_srv_poi_amenity` | same columns as the new `gld_srv_poi_amenity` (`02_NAMING_CONVENTION.md` §2.1 rule 9); the init table of `gld_srv_poi_info` gains `business_category_code` (D-95) |
| `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_POI_ENTITY`, `NB_SETUP_POI_AMENITY` | DDL and seed of the two `ref_dictionary_*`; DDL of `slv_poi_amenity`; patch cells for dropped columns | DDL of `brz_pm_*`, `slv_pm_*`, the one `slv_ref_dictionary_amenities` and the new `slv_poi_amenity`; `business_category_code` on `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info` (D-95); seed blocks removed (`proposal.md` §6 C6–C8) |
| `services/data-serving-service` `SrvPoiAmenity` | `businessSector`, `amenityGroup`, `amenityRaw`, `amenityEn`, `amenityVi`, `serviceFlags` | maps to the new `apps.srv_poi_amenity` columns; `amenityRaw`, `amenityEn`, `amenityVi`, `serviceFlags` removed; `lang`, `enumCode`, `enumGroupCode`, `enumLabel` added |
| same, `PoiAmenityGroupResponse`, `PoiControllerIntegrationTest`, `PoiServiceTest` | `amenityGroup`, `amenityCode`, the two label fields, `service_flags` | `service_flags` removed (D-65); the remaining output shape, and any field for `business_category_code`, are defined in the API task (D-17, D-95) |
| seven test files of `problem-analysis.md` H2.9 | pinned DDL, seed, edges, `"dict"` | rewritten to the columns above, one dictionary |

## Lineage

| table | reads |
|---|---|
| `brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy` | portal PostgreSQL table of the same name (D-63; read window in `architecture.md` §6.1) |
| `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy` | bronze: `brz_pm_*` of the same suffix |
| `slv_ref_dictionary_amenities` | silver: `slv_pm_amenity`, `slv_pm_amenity_map_source` |
| `slv_poi_entity_non_enrich` | silver: its current inputs, with `slv_ref_dictionary_amenities` replacing `ref_dictionary_place_type` (`is_category = true` rows for matching; all rows for the D-97 sector label) |
| `slv_poi_amenity` | silver: `slv_3p_poi_amenity`, `slv_poi_entity_non_enrich`, `slv_pn_business_services`, `slv_pn_business_service_i18ns`, and `slv_ref_dictionary_amenities` (`is_category = false` rows) replacing `ref_dictionary_amenities` |
| `gld_srv_poi_amenity` | silver: `slv_poi_amenity` |
| `gld_enr_poi_info` | silver: `slv_poi_entity_non_enrich` and its other current inputs |
| `gld_srv_poi_info` | silver: `slv_poi_entity_non_enrich` (source of `business_category_code`, D-95); its other current inputs are unchanged and were not re-read in this run |
| `gld_init_srv_poi_amenity`, legacy init of `gld_srv_poi_amenity` | silver: `slv_ref_dictionary_amenities` (live rows, `is_category = false`) replacing `ref_dictionary_amenities`; their other current inputs unchanged. They do not read `slv_pm_amenity` (D-77) |
| `apps.srv_poi_amenity` | derived from `gld_srv_poi_amenity` (`AGENTS.md` §7) |
| `apps.srv_poi_info` | derived from `gld_srv_poi_info` (`AGENTS.md` §7) |

No gold table reads gold. The join of `amenity` with `amenity_map_source` exists only in the one silver dictionary node (I4, D-96). `slv_pm_policy` has no reader until the `gld_srv_poi_policy` task (D-26).

Edges of `PL_VV_TRANS_SLV_TO_ENR_15M` that follow from this lineage (D-96; edge mechanics belong to the Architect):

| source | target |
|---|---|
| `slv_pm_amenity` | `slv_ref_dictionary_amenities` |
| `slv_pm_amenity_map_source` | `slv_ref_dictionary_amenities` |
| `slv_ref_dictionary_amenities` | `slv_poi_entity_non_enrich` |
| `slv_ref_dictionary_amenities` | `slv_poi_amenity` |

Four edges replace the six of `architecture.md` §6.2. No edge names `slv_ref_dictionary_place_type`. The edges of the two retired `ref_dictionary_*` tables go inactive at cutover (`architecture.md` §6.2, §15).

## Conflicts and questions

None.

Superseded text, already settled by the ledger; no decision is needed:

- `architecture.md` §3 (I4, I10), §4, §5, §6.2, §12 name two dictionaries, two nodes, a split in build step 5 and six edges. D-96 / D-97 win; the Architect re-runs after this lane.
- `docs/context/master-data-amentity/amenity_design.md` still names `slv_ref_dictionary_place_type` and "the two dictionaries" in its dictionary, lookup and consumer sections. Main updates it after the Architect round (`decision.md` → `Xử lý findings`, SQL-001).
- `proposal.md` rows that differ because `decision.md` wins: one merged dictionary and its name (D-40, D-96), bronze names (D-56), L1 keeps all versions (D-38), `lang` in the downstream grain (D-41, D-58), `service_flags` dropped in gold and `apps` (D-65), map join on (`enum_group_code`, `enum_code`) (D-66), labels carried in the dictionary per `lang` (D-41).
- Q1–Q4 of the previous version are answered by D-92, D-94, D-95 and the saved P-01 rerun, and are removed.
- The `qg_json` metric of D-97 has a definition in the ledger but no name; this file proposes one (`[PROPOSED]`, §Sector label) for the Architect to fix. It changes no table or column.

## Câu hỏi cho người dùng

None.
