# Model design: 20261208-amenity-policy-master-ingest

## Scope

Base task: `20261208-amenity-policy-master-ingest`, cutover steps 1–4 of `docs/context/master-data-amentity/amenity_design.md` §11 (ledger row `SCOPE`). Consumers do not change. The two new edges from `slv_ref_dictionary_amenities` to `slv_poi_entity_non_enrich` and `slv_poi_amenity` exist but stay inactive.

This revision keeps the Fabric model of the previous round, with the answers AD-1..AD-5 applied. It adds the three portal PostgreSQL tables `amenity`, `amenity_map_source` and `policy` as entities that Team Data designs, under D-98.

Model source. This task has no `proposal.md`, `problem-analysis.md` or `requirements-analysis.md`, so this design does not cite `proposal.md` `## Dòng thay đổi` or `## ctrl_cfg_schema_registry`. These sources replace them:

- `amenity_design.md` §1 (system boundary, owners), §3 (portal `amenity`), §4 (portal `amenity_map_source`), §6 (Fabric load), §7 (dictionary), §10 (`qg_json`), §11 (cutover steps 1–4), §13 (seed checks, row counts, items left for later).
- `policy_design.md` §1 (model), §3 (portal `policy`), §4 (`policy_code`), §6 (policy load stops at L1).
- Design-lock ledger `.ai/tasks/20261204-amenity-place-type-design-lock/decision.md` `## Quyết định hiện hành`, read only. This design does not change D-01..D-97. Rows used: D-03, D-08, D-10, D-12, D-23, D-27, D-35, D-38, D-39, D-43, D-44, D-45, D-46, D-47, D-53, D-55, D-56, D-63, D-66, D-72, D-73, D-74, D-75, D-83 (except its owner sentence, which D-98 replaces), D-90, D-91, D-96, D-97.
- Task ledger `.ai/tasks/20261208-amenity-policy-master-ingest/decision.md` `## Quyết định hiện hành`: D-74, OBS-COPY-1, OBS-V1, V1-ACCEPT, AD-1, AD-2, AD-3, AD-4, AD-5, SCOPE, D-98, D-99, D-100, D-101.
- `architecture.md` §5.6 (portal seed) and §6 (state ownership), read for consistency only.

Ownership split (D-98):

- **Team Data** owns the design, DDL and seed data of portal `amenity`, `amenity_map_source` and `policy`.
- **Team Portal** manages the rows after seed: Portal FE/BE edits them.
- Any schema change to these three tables goes through Team Data.
- D-98 replaces three statements:
  - the sentence "Portal DDL belongs to the Portal team" in `architecture.md`;
  - the owner value "Portal" for these three tables in the owner column of `amenity_design.md` §1;
  - the D-83 sentence that the Portal team decides whether the hash is a generated column or computed by the backend.
- D-98 keeps the D-03 / D-72 hash formulas and the D-75 `text` type.
- `policy_design.md` §1 has no owner column today. The same owner split applies to `policy`.

Provisional portal DDL path: `sql/postgres/portal_master_ddl.pg.sql` (SCOPE). The Architect confirms the path. It is not `sql/postgres/gld_srv_serve.pg.sql`.

This design does not write DDL or seed SQL. Seed row counts stay 1,008 / 812 / 504 (§13).

`ctrl_cfg_schema_registry`: no rows (D-53). The pipeline declares the Copy column mapping. `ctrl_mng_watermark` gets no row for `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`; its watermark comes from `max(updated_at)` of `slv_pm_<t>` (§6, D-63).

Out of scope here:

- `slv_poi_amenity`, `slv_poi_entity_non_enrich`, gold, `apps` and the API.
- Removing `ref_dictionary_*` (cutover steps 5–8).
- Any dictionary or consumer for `slv_pm_policy` (D-26, D-47).
- The portal choices that are still open: D-99, D-100 and D-101 (see `## Conflicts and questions`).

## Entities and grain

All Fabric tables written here are Delta tables under `Tables/dbo` of their Lakehouse. The portal tables are PostgreSQL tables of the Web Portal database, in the schema that D-99 selects.

| table | layer | grain | node notebook |
|---|---|---|---|
| portal `amenity` | Portal PostgreSQL (source system) | One value × one `lang`; place types share the table (§1, §3, D-03) | None. Team Data DDL (D-98); seed script D-23 inserts the rows once; Portal FE/BE edits them afterwards |
| portal `amenity_map_source` | Portal PostgreSQL (source system) | One raw value of one `source` and `map_type`, mapped to one (`enum_group_code`, `enum_code`) (§1, §4, D-04) | None. Team Data DDL (D-98); seed script D-23; Portal FE/BE edits rows, including google maps |
| portal `policy` | Portal PostgreSQL (source system) | One `policy_code` × one `lang` (`policy_design.md` §1) | None. Team Data DDL (D-98); seed script D-23; Portal FE/BE edits rows |
| `lh_vv_bronze.dbo.brz_pm_amenity` | Bronze | One portal `amenity` row read in one load. Append only, no dedupe (§1, §6) | None. Activity `Copy_BRZ` of pipeline `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` (§6, D-89) |
| `lh_vv_bronze.dbo.brz_pm_amenity_map_source` | Bronze | One portal `amenity_map_source` row read in one load. Append only | None. `Copy_BRZ`, same pipeline |
| `lh_vv_bronze.dbo.brz_pm_policy` | Bronze | One portal `policy` row read in one load. Append only (`policy_design.md` §6) | None. `Copy_BRZ`, same pipeline |
| `lh_vv_silver.dbo.slv_pm_amenity` | Silver L1 | Exactly the rows of `brz_pm_amenity`, every version kept. Full overwrite from bronze (§1, §6, D-38); the table id may change (V1-ACCEPT) | None. Activity `Copy_L1`, same pipeline |
| `lh_vv_silver.dbo.slv_pm_amenity_map_source` | Silver L1 | Exactly the rows of `brz_pm_amenity_map_source`, every version kept | None. `Copy_L1`, same pipeline |
| `lh_vv_silver.dbo.slv_pm_policy` | Silver L1 | Exactly the rows of `brz_pm_policy`, every version kept. Last layer for policy (`policy_design.md` §6) | None. `Copy_L1`, same pipeline |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | Silver (reference, `RECOMPUTE` node) | One active map row × one `lang`. Place type rows and amenity rows share the table and differ by `is_category` (§7, D-96) | `NB_SLV_REF_DICTIONARY_AMENITIES` in `PL_VV_TRANS_SLV_TO_ENR_15M` |

Existing ctrl tables get new rows but no schema change:

- `ctrl_mng_pipeline_config` gets four `RECOMPUTE` edges (§7):
  - two active inbound edges, `slv_pm_amenity` → dictionary and `slv_pm_amenity_map_source` → dictionary;
  - two inactive outbound edges (`SCOPE`).
- `ctrl_log_table_run` gets the dictionary node's run row. §10 and AD-4 / AD-5 define the `qg_json` content.

Portal access role. The Fabric connection uses a read-only PostgreSQL role:

- It has SELECT only, on exactly `amenity`, `amenity_map_source` and `policy`.
- This design names no role and records no password or secret.
- The seed writer role is separate (`architecture.md` §5.6). Conflict item 6 covers who runs the seed.

## Keys

`poi_id`: no affected table has `poi_id`. The `AGENTS.md` §7 formulas do not apply in this scope:

- third party: `uuid_format(md5(concat(source_name, source_id)))`;
- partner: `uuid_format(md5(concat(id, 'partner')))`.

Fabric does not generate, change or check any portal key or hash. It only carries them (D-08). Portal keys and hashes are produced on the portal side. Generated versus explicit hash is D-100, which is open.

**Portal `amenity`**
- Primary key: (`amenity_id`, `lang`) (§3). `amenity_id` is `text` holding a UUID, with a random UUID default. The seed writes the id explicitly and uses the same value for all 3 `lang` rows of a value (D-73).
- Business key: UNIQUE `amenity_hash` (§3, D-03).
  - Formula: `uuid_format(md5(concat_ws('|', business_sector_code, category_group_code, enum_group_code, enum_code, lang)))`.
  - This is equivalent to UNIQUE (`business_sector_code`, `category_group_code`, `enum_group_code`, `enum_code`, `lang`).
  - The formula and the `text` type stay as they are (D-75). How the hash is produced is D-100, which is open.
- Foreign keys: none.

**Portal `amenity_map_source`**
- Primary key: `enum_map_id`, `text` holding a UUID, with a random UUID default (§4 row 1). The seed leaves it to the default (`architecture.md` §5.6).
- Business key: UNIQUE (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`) (§4, D-66).
- Foreign keys: none declared (§4). The logical reference (`enum_group_code`, `enum_code`) → `amenity` exists per `lang`. The seed checks it (§13), and the dictionary node checks it again.

**Portal `policy`**
- Primary key: (`policy_id`, `lang`) (`policy_design.md` §3). `policy_id` is `text` holding a UUID, with a random UUID default. The seed writes the id explicitly and uses the same value for all 3 `lang` rows (D-73).
- Business key: UNIQUE `policy_hash` (`policy_design.md` §3, D-72).
  - Formula: `uuid_format(md5(concat_ws('|', business_sector_code, category_group_code, policy_group_code, group_policy_code, policy_code, lang)))`.
  - How the hash is produced is D-100, which is open.
- Foreign keys: none.

**`brz_pm_amenity`, `slv_pm_amenity`**
- Primary key: none declared. These tables hold versions and may contain exact duplicate rows because of the 10-minute overlap (§6).
- Version identity: portal PK (`amenity_id`, `lang`) + `updated_at` (§6).
- Portal business key carried: `amenity_hash`, as above. Fabric does not enforce it.
- Foreign keys: none.

**`brz_pm_amenity_map_source`, `slv_pm_amenity_map_source`**
- Primary key: none declared.
- Version identity: portal PK `enum_map_id` + `updated_at` (§6).
- Portal business key carried: the D-66 key.
- Foreign keys: none.

**`brz_pm_policy`, `slv_pm_policy`**
- Primary key: none declared.
- Version identity: portal PK (`policy_id`, `lang`) + `updated_at` (§6, `policy_design.md` §3).
- Portal business key carried: `policy_hash`.
- Foreign keys: none.

**`slv_ref_dictionary_amenities`**
- Business key and node primary key: (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`). This is the D-66 map key × `lang` (§7, D-91, D-96). `is_category` is not part of the key.
- Change detection: `row_hash` per `02_NAMING_CONVENTION.md` §5.2. The write is one MERGE by `row_hash`, and `is_category` is inside the hashed content (§7 step 8).
- Carried logical references, not enforced:
  - `enum_map_id` → `slv_pm_amenity_map_source.enum_map_id`;
  - (`amenity_id`, `lang`) → `slv_pm_amenity` (`amenity_id`, `lang`);
  - the join pair (`enum_group_code`, `enum_code`) between the two L1 tables (§7 step 4).
- A row in L1 whose portal PK or `updated_at` is NULL is a structural error and raises `QualityGateError` (AD-2).

## Columns

### Portal PostgreSQL tables

PostgreSQL types come from `amenity_design.md` §3 and §4 and `policy_design.md` §3. All IDs and hashes are `text`, and timestamps are `timestamptz` stored in UTC (D-75). Nullability follows the "NULL" column of those sections. In the `nullable` column below, "no" means the column is `NOT NULL`.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `amenity` | `amenity_id` | `text` (UUID) | no | Seed: one random UUID per value, written explicitly for all 3 `lang` rows. Default: random UUID | §3 row 1; D-73; PK with `lang`; UUID default from author input. Conflict item 4 |
| `amenity` | `lang` | `text` | no | Seed: key `vi` / `en` / `ko` | §3 row 2; PK with `amenity_id` |
| `amenity` | `business_sector_code` | `text` | no | Seed: file name | §3 row 3; D-18 |
| `amenity` | `business_sector` | `text` | no | Seed: `category.<lang>` | §3 row 4 |
| `amenity` | `category_group_code` | `text` | no | Seed: key 2 name | §3 row 5 |
| `amenity` | `category_group` | `text` | no | Seed: `<key 2>.field_title.<lang>` | §3 row 6 |
| `amenity` | `enum_group_code` | `text` | no | Seed: last key name | §3 row 7; D-22 |
| `amenity` | `amenity_group` | `text` | no | Seed: `<field>.field_title.<lang>` | §3 row 8; D-57 |
| `amenity` | `enum_code` | `text` | no | Seed: §5 rule | §3 row 9; §5 |
| `amenity` | `enum_label` | `text` | no | Seed: `<field>.enum.<enum>.<lang>` or `business_category_gg.json` | §3 row 10 |
| `amenity` | `amenity_hash` | `text` | no | §3 row 11 formula. Generated or explicit is D-100 | §3 row 11; D-03; D-75; UNIQUE. Conflict items 1, 2 |
| `amenity` | `is_active` | `boolean` | no, default `true` | Portal | §3 row 12; D-45 |
| `amenity` | `created_at` | `timestamptz` | no | Portal; UTC | §3 row 13; D-75. Conflict item 5 |
| `amenity` | `updated_at` | `timestamptz` | no | Set on each successful update, UTC. Mechanism is D-101 | §3 row 14; D-46; D-63 watermark; index for the Copy query. Conflict items 3, 7 |
| `amenity_map_source` | `enum_map_id` | `text` (UUID) | no, default random UUID | Column default; seed does not write it | §4 row 1; `architecture.md` §5.6; PK. Conflict item 4 |
| `amenity_map_source` | `source` | `text` | no | Seed / Portal | §4 row 2; D-12 |
| `amenity_map_source` | `map_type` | `text` | no | Seed / Portal | §4 row 3; D-43 |
| `amenity_map_source` | `enum_map_value` | `text` | no | Seed / Portal, verbatim | §4 row 4; D-44 |
| `amenity_map_source` | `enum_group_code` | `text` | no | Seed / Portal | §4 row 5; D-66 |
| `amenity_map_source` | `enum_code` | `text` | no | Seed / Portal | §4 row 6 |
| `amenity_map_source` | `is_active` | `boolean` | no, default `true` | Portal | §4 row 7; D-45 |
| `amenity_map_source` | `created_at` | `timestamptz` | no | Portal; UTC | §4 row 8; D-75. Conflict item 5 |
| `amenity_map_source` | `updated_at` | `timestamptz` | no | UTC. Mechanism is D-101 | §4 row 9; D-63 watermark; index for the Copy query. Conflict items 3, 7 |
| `policy` | `policy_id` | `text` (UUID) | no | Seed: one random UUID per value, written for all 3 `lang` rows. Default: random UUID | `policy_design.md` §3 row 1; D-47; D-73; PK with `lang`. Conflict item 4 |
| `policy` | `lang` | `text` | no | Seed: key `vi` / `en` / `ko` | `policy_design.md` §3 row 2 |
| `policy` | `business_sector_code` | `text` | no | Seed: file name | `policy_design.md` §3 row 3; D-18; D-57 |
| `policy` | `business_sector` | `text` | no | Seed: `category.<lang>` | `policy_design.md` §3 row 4; D-57 |
| `policy` | `category_group_code` | `text` | no | Seed | `policy_design.md` §3 row 5 |
| `policy` | `category_group` | `text` | yes | Seed; NULL for `attraction` | `policy_design.md` §3 row 6 |
| `policy` | `policy_group_code` | `text` | no | Seed | `policy_design.md` §3 row 7; D-72 |
| `policy` | `policy_group` | `text` | no | Seed | `policy_design.md` §3 row 8; D-72 |
| `policy` | `group_policy_code` | `text` | no | Seed | `policy_design.md` §3 row 9; D-31; D-55 |
| `policy` | `group_policy` | `text` | yes | Seed; NULL when the file has no `field_title` | `policy_design.md` §3 row 10 |
| `policy` | `policy_code` | `text` | no | Seed: §4 rule | `policy_design.md` §3 row 11; §4 |
| `policy` | `policy` | `text` | yes | Seed | `policy_design.md` §3 row 12; D-24 |
| `policy` | `enum` | `text` | yes | Seed; NULL for fields without an enum | `policy_design.md` §3 row 13; D-55 |
| `policy` | `sort_order` | `integer` | yes | Seed; NULL for fields without an enum | `policy_design.md` §3 row 14; D-55 |
| `policy` | `policy_hash` | `text` | no | `policy_design.md` §3 row 15 formula. Generated or explicit is D-100 | `policy_design.md` §3 row 15; D-72; D-75; UNIQUE. Conflict items 1, 2 |
| `policy` | `is_active` | `boolean` | no, default `true` | Portal | `policy_design.md` §3 row 16 |
| `policy` | `created_at` | `timestamptz` | no | Portal; UTC | `policy_design.md` §3 row 17; D-75. Conflict item 5 |
| `policy` | `updated_at` | `timestamptz` | no | UTC. Mechanism is D-101 | `policy_design.md` §3 row 18; D-63 watermark; index for the Copy query. Conflict items 3, 7 |

Portal constraints and indexes, without names:

- `amenity`:
  - PK (`amenity_id`, `lang`);
  - UNIQUE (`amenity_hash`);
  - an index on (`updated_at`) for the Copy query `updated_at >= lower` (§6 step 3).
- `amenity_map_source`:
  - PK (`enum_map_id`);
  - UNIQUE (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`) (D-66);
  - an index on (`updated_at`).
  - No FK to `amenity` (§4).
- `policy`:
  - PK (`policy_id`, `lang`);
  - UNIQUE (`policy_hash`);
  - an index on (`updated_at`).
- No row is hard-deleted. Rows stop being used through `is_active = false` (D-27, D-45).

### Fabric tables

Spark types for `brz_pm_*` and `slv_pm_*` come from OBS-COPY-1 only:

| Portal type | Spark type |
|---|---|
| `text` | `string` |
| `boolean` | `boolean` |
| `timestamptz` | `timestamp` |
| `integer` | `int` |
| Copy-added columns | `string` |

Every column that Copy writes is nullable (OBS-COPY-1, AD-3), even where the portal column is `NOT NULL`. `brz_pm_*` and `slv_pm_*` have the same column list and no `TBLPROPERTIES` (AD-3).

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `brz_pm_amenity` | `amenity_id` | `string` | yes | portal `amenity.amenity_id` | §3 row 1; D-73; OBS-COPY-1 |
| `brz_pm_amenity` | `lang` | `string` | yes | portal `amenity.lang` | §3 row 2; OBS-COPY-1 |
| `brz_pm_amenity` | `business_sector_code` | `string` | yes | portal `amenity.business_sector_code` | §3 row 3; OBS-COPY-1 |
| `brz_pm_amenity` | `business_sector` | `string` | yes | portal `amenity.business_sector` | §3 row 4; OBS-COPY-1 |
| `brz_pm_amenity` | `category_group_code` | `string` | yes | portal `amenity.category_group_code` | §3 row 5; OBS-COPY-1 |
| `brz_pm_amenity` | `category_group` | `string` | yes | portal `amenity.category_group` | §3 row 6; OBS-COPY-1 |
| `brz_pm_amenity` | `enum_group_code` | `string` | yes | portal `amenity.enum_group_code` | §3 row 7; OBS-COPY-1 |
| `brz_pm_amenity` | `amenity_group` | `string` | yes | portal `amenity.amenity_group` | §3 row 8; D-57; OBS-COPY-1 |
| `brz_pm_amenity` | `enum_code` | `string` | yes | portal `amenity.enum_code` | §3 row 9; §5; OBS-COPY-1 |
| `brz_pm_amenity` | `enum_label` | `string` | yes | portal `amenity.enum_label` | §3 row 10; OBS-COPY-1 |
| `brz_pm_amenity` | `amenity_hash` | `string` | yes | portal `amenity.amenity_hash` | §3 row 11; D-08; OBS-COPY-1 |
| `brz_pm_amenity` | `is_active` | `boolean` | yes | portal `amenity.is_active` | §3 row 12; D-45; OBS-COPY-1 |
| `brz_pm_amenity` | `created_at` | `timestamp` | yes | portal `amenity.created_at` | §3 row 13; §6 "same name"; D-74; OBS-COPY-1 |
| `brz_pm_amenity` | `updated_at` | `timestamp` | yes | portal `amenity.updated_at` | §3 row 14; D-63 watermark; OBS-COPY-1 |
| `brz_pm_amenity` | `_loaded_at` | `string` | yes | Always `formatDateTime(pipeline().TriggerTime, 'yyyy-MM-ddTHH:mm:ss.ffffffZ')`; not an `additionalColumns` entry | §6 step 3; D-74; AD-1; OBS-COPY-1 |
| `brz_pm_amenity` | `_pipeline_run_id` | `string` | yes | Copy `additionalColumns`: `@pipeline().RunId` | §6 step 3; D-74; AD-1; OBS-COPY-1 |
| `brz_pm_amenity` | `_watermark_from` | `string` | yes | Literal `lower`, or NULL on a full read; not an `additionalColumns` entry | §6 step 3; D-74; AD-1; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `enum_map_id` | `string` | yes | portal `amenity_map_source.enum_map_id` | §4 row 1; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `source` | `string` | yes | portal `amenity_map_source.source` | §4 row 2; D-12; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `map_type` | `string` | yes | portal `amenity_map_source.map_type` | §4 row 3; D-43; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `enum_map_value` | `string` | yes | portal `amenity_map_source.enum_map_value`, verbatim | §4 row 4; D-44; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `enum_group_code` | `string` | yes | portal `amenity_map_source.enum_group_code` | §4 row 5; D-66; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `enum_code` | `string` | yes | portal `amenity_map_source.enum_code` | §4 row 6; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `is_active` | `boolean` | yes | portal `amenity_map_source.is_active` | §4 row 7; D-45; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `created_at` | `timestamp` | yes | portal `amenity_map_source.created_at` | §4 row 8; D-74; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `updated_at` | `timestamp` | yes | portal `amenity_map_source.updated_at` | §4 row 9; D-63; OBS-COPY-1 |
| `brz_pm_amenity_map_source` | `_loaded_at`, `_pipeline_run_id`, `_watermark_from` | `string` ×3 | yes | Same values as on `brz_pm_amenity` | §6 step 3; D-74; AD-1; OBS-COPY-1 |
| `brz_pm_policy` | `policy_id` | `string` | yes | portal `policy.policy_id` | `policy_design.md` §3 row 1; D-73; OBS-COPY-1 |
| `brz_pm_policy` | `lang` | `string` | yes | portal `policy.lang` | `policy_design.md` §3 row 2; OBS-COPY-1 |
| `brz_pm_policy` | `business_sector_code` | `string` | yes | portal `policy.business_sector_code` | `policy_design.md` §3 row 3; D-57; OBS-COPY-1 |
| `brz_pm_policy` | `business_sector` | `string` | yes | portal `policy.business_sector` | `policy_design.md` §3 row 4; OBS-COPY-1 |
| `brz_pm_policy` | `category_group_code` | `string` | yes | portal `policy.category_group_code` | `policy_design.md` §3 row 5; OBS-COPY-1 |
| `brz_pm_policy` | `category_group` | `string` | yes (also nullable in the portal) | portal `policy.category_group` | `policy_design.md` §3 row 6; OBS-COPY-1 |
| `brz_pm_policy` | `policy_group_code` | `string` | yes | portal `policy.policy_group_code` | `policy_design.md` §3 row 7; D-72; OBS-COPY-1 |
| `brz_pm_policy` | `policy_group` | `string` | yes | portal `policy.policy_group` | `policy_design.md` §3 row 8; OBS-COPY-1 |
| `brz_pm_policy` | `group_policy_code` | `string` | yes | portal `policy.group_policy_code` | `policy_design.md` §3 row 9; D-31; D-55; OBS-COPY-1 |
| `brz_pm_policy` | `group_policy` | `string` | yes (also nullable in the portal) | portal `policy.group_policy` | `policy_design.md` §3 row 10; OBS-COPY-1 |
| `brz_pm_policy` | `policy_code` | `string` | yes | portal `policy.policy_code` | `policy_design.md` §3 row 11, §4; OBS-COPY-1 |
| `brz_pm_policy` | `policy` | `string` | yes (also nullable in the portal) | portal `policy.policy` | `policy_design.md` §3 row 12; D-24; OBS-COPY-1 |
| `brz_pm_policy` | `enum` | `string` | yes (also nullable in the portal) | portal `policy.enum` | `policy_design.md` §3 row 13; D-55; OBS-COPY-1 |
| `brz_pm_policy` | `sort_order` | `int` | yes (also nullable in the portal) | portal `policy.sort_order` | `policy_design.md` §3 row 14; D-55; OBS-COPY-1 |
| `brz_pm_policy` | `policy_hash` | `string` | yes | portal `policy.policy_hash` | `policy_design.md` §3 row 15; D-72; D-08; OBS-COPY-1 |
| `brz_pm_policy` | `is_active` | `boolean` | yes | portal `policy.is_active` | `policy_design.md` §3 row 16; OBS-COPY-1 |
| `brz_pm_policy` | `created_at` | `timestamp` | yes | portal `policy.created_at` | `policy_design.md` §3 row 17; D-74; OBS-COPY-1 |
| `brz_pm_policy` | `updated_at` | `timestamp` | yes | portal `policy.updated_at` | `policy_design.md` §3 row 18; D-63; OBS-COPY-1 |
| `brz_pm_policy` | `_loaded_at`, `_pipeline_run_id`, `_watermark_from` | `string` ×3 | yes | Same rules as on `brz_pm_amenity` | `policy_design.md` §6; D-74; AD-1; OBS-COPY-1 |
| `slv_pm_amenity` | every column of `brz_pm_amenity` | same as bronze | yes | `brz_pm_amenity`, the whole table | §6 "1:1, same names and types"; no `src_` rename, no audit column (D-38, D-74); AD-3; OBS-COPY-1 |
| `slv_pm_amenity_map_source` | every column of `brz_pm_amenity_map_source` | same as bronze | yes | `brz_pm_amenity_map_source`, the whole table | §6; D-38; D-74; AD-3; OBS-COPY-1 |
| `slv_pm_policy` | every column of `brz_pm_policy` | same as bronze | yes | `brz_pm_policy`, the whole table | `policy_design.md` §6; D-38; D-39; D-74; AD-3; OBS-COPY-1 |
| `slv_ref_dictionary_amenities` | `source_name` | `STRING` | no | `slv_pm_amenity_map_source.source` | §7; key column; AD-2 |
| `slv_ref_dictionary_amenities` | `map_type` | `STRING` | no | `slv_pm_amenity_map_source.map_type` | §7; D-43; key column; AD-2 |
| `slv_ref_dictionary_amenities` | `enum_map_value` | `STRING` | no | `slv_pm_amenity_map_source.enum_map_value`, verbatim | §7; D-44; D-96; key column; AD-2 |
| `slv_ref_dictionary_amenities` | `enum_group_code` | `STRING` | no | map row; equal on both sides of the join | §7; D-66; D-80; key column; AD-2 |
| `slv_ref_dictionary_amenities` | `enum_code` | `STRING` | no | map row | §7; D-71; key column; AD-2 |
| `slv_ref_dictionary_amenities` | `lang` | `STRING` | no | `slv_pm_amenity.lang` | §7; D-10; D-41; key column; AD-2 |
| `slv_ref_dictionary_amenities` | `is_category` | `BOOLEAN` | no | node: `true` when `enum_group_code` is in the D-35 set | §7; D-35; D-96; AD-2. Not a key column; part of the `row_hash` content |
| `slv_ref_dictionary_amenities` | `business_sector_code` | `STRING` | no | `slv_pm_amenity` value row | §7; D-42; D-97; AD-2 |
| `slv_ref_dictionary_amenities` | `business_sector` | `STRING` | no | `slv_pm_amenity` value row | §7; D-97; AD-2 |
| `slv_ref_dictionary_amenities` | `category_group_code` | `STRING` | no | `slv_pm_amenity` value row | §7; D-80; D-91; D-94; AD-2 |
| `slv_ref_dictionary_amenities` | `category_group` | `STRING` | no | `slv_pm_amenity` value row | §7; AD-2 |
| `slv_ref_dictionary_amenities` | `amenity_group` | `STRING` | no | `slv_pm_amenity` value row | §7; D-57; AD-2 |
| `slv_ref_dictionary_amenities` | `enum_label` | `STRING` | no | `slv_pm_amenity` value row | §7; D-96; AD-2. The only label column |
| `slv_ref_dictionary_amenities` | `enum_map_id` | `STRING` | no | `slv_pm_amenity_map_source.enum_map_id` | §7; D-08; AD-2. Carried, not generated |
| `slv_ref_dictionary_amenities` | `amenity_id` | `STRING` | no | `slv_pm_amenity.amenity_id` | §7; D-08; AD-2. Carried, not generated |
| `slv_ref_dictionary_amenities` | `row_hash` | `STRING` | yes | node library | §7; `02_NAMING_CONVENTION.md` §5.2; AD-2 (technical columns are nullable) |
| `slv_ref_dictionary_amenities` | `created_at`, `updated_at`, `deleted_at` | `TIMESTAMP` ×3 | yes | node library | §7; `02_NAMING_CONVENTION.md` §5.2; AD-2. Portal `created_at` / `updated_at` are not carried over |

Columns that must not exist on `slv_ref_dictionary_amenities`:

- `place_type` and `business_category` (D-96);
- `is_active` (D-45). Inactive rows are absent. Rows that stop being produced are soft-deleted through `deleted_at` (§7).

`ctrl_log_table_run.qg_json` for the dictionary node has no schema change. Its metrics are:

- From §10:
  - `l1_rows`;
  - `l1_duplicate_versions`;
  - `version_conflict`;
  - `orphan_map_rows`;
  - `inactive_rows`;
  - `l1_max_updated_at`;
  - `category_rows`;
  - `amenity_rows`;
  - `sector_label_conflicts` (D-97).
- `quarantined_rows`: an object with the keys `map_multi_value`, `gg_type_multi_category` and `partner_value_multi_code`. Each count is in output rows, map × `lang` (AD-4).
- `l1_max_loaded_at` (AD-5).

The row counters are `inserted_rows`, `updated_rows` and `deactivated_rows`. The ENR gate reason is `PM_MASTER_CHANGED` (AD-5).

## Lineage

| table | bronze read | silver read | gold read |
|---|---|---|---|
| portal `amenity` | None. Initial rows: seed script D-23 from the 11 JSON files and `business_category_gg.json` (§1, `architecture.md` §5.6). After seed: Portal FE/BE (D-98) | None | None |
| portal `amenity_map_source` | None. Initial rows: seed script D-23, from the same files plus the google crosswalk and token sets named in `architecture.md` §5.6. After seed: Portal FE/BE | None | None |
| portal `policy` | None. Initial rows: seed script D-23, from the `policies` keys of 10 files and `destination_regulations` of `other.json` (`policy_design.md` §2). After seed: Portal FE/BE | None | None |
| `brz_pm_amenity` | None. Source: portal PostgreSQL `amenity`, an explicit column list filtered by `updated_at >= lower`, read with the read-only role (§6 step 3) | None | None |
| `brz_pm_amenity_map_source` | None. Source: portal PostgreSQL `amenity_map_source` (§6 step 3) | None | None |
| `brz_pm_policy` | None. Source: portal PostgreSQL `policy` (`policy_design.md` §6) | None | None |
| `slv_pm_amenity` | `lh_vv_bronze.dbo.brz_pm_amenity`, the whole Lakehouse table, not through the SQL endpoint (§6 step 4) | None | None |
| `slv_pm_amenity_map_source` | `lh_vv_bronze.dbo.brz_pm_amenity_map_source`, the whole table (§6 step 4) | None | None |
| `slv_pm_policy` | `lh_vv_bronze.dbo.brz_pm_policy`, the whole table (`policy_design.md` §6) | None | None |
| `slv_ref_dictionary_amenities` | None | `slv_pm_amenity` and `slv_pm_amenity_map_source` through `ctx.input` (§7). It also reads its own live rows for the completeness gate (§7 step 2) | None |

Notes:

- **Pipeline control reads.** `Lookup_WM` and `Lookup_L1_FP` read `slv_pm_<t>` through the `lh_vv_silver` SQL analytics endpoint (§6 steps 1–2). These are control reads, not data lineage.
- **Gold.** No affected table is gold, and no affected table reads gold.
- **Unchanged consumers.** `slv_poi_entity_non_enrich` and `slv_poi_amenity` still read `ref_dictionary_place_type` / `ref_dictionary_amenities`. Their edges from `slv_ref_dictionary_amenities` are inactive (`SCOPE`).
- **Policy.** `slv_pm_policy` has no reader (D-26, D-47).
- **Readers address tables by name.** All readers resolve `slv_pm_*` by table name, never by table id (V1-ACCEPT).

## Conflicts and questions

Items 1–8 of the previous round are answered in `architecture.md` §3. AD-1..AD-5 record the answers that change the model, and the Fabric tables above apply them. The items below are new.

1. **D-100: how the hash is produced. Open; this design does not pick.** The two options in the ledger:
   - (a) `generated`: `amenity_hash` and `policy_hash` are `GENERATED ALWAYS AS (…) STORED`.
   - (b) `explicit`: the seed writes the hash, and Portal BE computes it on each edit.

   What stays the same under either option: the §3 formula, the `text` type, `NOT NULL` and `UNIQUE`. The seed preflight in `architecture.md` §5.6 already supports both through `--hash-mode`.

   The user must choose one value for D-100.
2. **Hash expression under D-100 (a).**
   - The design formulas use `uuid_format(…)`, which is a Spark/platform name, not a PostgreSQL function. `architecture.md` §5.6 writes the explicit form as `md5(concat_ws('|', …))::uuid::text`.
   - PostgreSQL accepts only immutable expressions in a generated column. The files do not show that `concat_ws` and the `::uuid::text` cast are accepted there, or that an equivalent expression gives the same value.

   Question for the Architect: what is the exact PostgreSQL expression for option (a)? It must produce byte-for-byte the same value as the explicit form.
3. **D-101: how `updated_at` is set. Open; this design does not pick.** The two options in the ledger:
   - (a) a `BEFORE UPDATE` trigger sets `now()`;
   - (b) Portal BE sets it.

   What stays the same under either option: the column is `timestamptz`, `NOT NULL`, UTC, set on each successful update (D-46), and it is the watermark column (D-63).

   The user must choose one value for D-101.
4. **UUID default expression on the ID columns.**
   - Only `amenity_design.md` §4 row 1 states a default, "random UUID", for `enum_map_id`. §3 row 1 and `policy_design.md` §3 row 1 have the seed write `amenity_id` and `policy_id` explicitly. The UUID default on all three IDs comes from the author input.
   - No file names the PostgreSQL function or extension for the default, or the cast to `text`.
   - Question: what is the default expression? It depends on the portal PostgreSQL version and the extensions installed there.
5. **`created_at` default.**
   - §3, §4 and `policy_design.md` §3 say only `NOT NULL`, UTC, source "Portal". No default is given.
   - Question: should `created_at` have a column default, or must the seed and Portal BE always write it?
6. **Owner text in `architecture.md` and the design docs versus D-98.**
   - `architecture.md` §6 still lists the owner of the portal tables as "Portal".
   - `architecture.md` §5.6 says "the portal DBA runs" the seed with a write role. Under D-98, Team Data owns the seed data.
   - `amenity_design.md` §1 (owner column), §3 (D-83 sentence), §13 ("Để lại cho task sau", D-83 line) and `policy_design.md` §3 (D-83 sentence) still say the Portal team decides the hash or owns the tables.

   Questions:
   - Who runs the seed, and with which write role? (Do not record any role name or secret here.)
   - Does the Architect update `architecture.md` §5.6 and §6?
   - Are the edits to `amenity_design.md` and `policy_design.md` part of this task? Both files are in `scope.files`.
7. **D-99: portal schema. Open; this design does not pick.** The two options are `public` or another name.

   What D-99 affects:
   - the schema qualifier of the three tables in `sql/postgres/portal_master_ddl.pg.sql`;
   - the Copy source queries (§6 step 3);
   - the seed preflight (`architecture.md` §5.6);
   - the read-only grants.

   The user must choose one value for D-99.
8. **Read-only role grants beyond SELECT.**
   - The author input allows SELECT on the three tables only.
   - In PostgreSQL, a role also needs `USAGE` on the schema to read tables in that schema, unless that schema is already usable by the role. The files do not say whether this is granted, or who grants it.
   - Question for the Architect: does the DDL file grant schema `USAGE` to the read-only role, or does the portal DBA grant it?
9. **Constraint and index names, and CHECK constraints.**
   - The files give no names for the PK, UNIQUE and `updated_at` indexes.
   - The files declare no CHECK constraint on `lang` (`vi` / `en` / `ko`), on `source` (D-12) or on `map_type` (D-43).
   - Questions: should the DDL use names from a convention? Are CHECK constraints wanted? This design adds none.
10. **Final DDL path.** `sql/postgres/portal_master_ddl.pg.sql` is provisional (SCOPE). The Architect confirms the path.
