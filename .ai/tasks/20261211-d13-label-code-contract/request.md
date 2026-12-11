# Request

Source: `.ai/tasks/20261210-amenity-consumer-cutover/decision.md` D-13, D-14 (user approved 2026-12-11).

## User outcome

Gold serving tables (and their `gld_init_*` copies and PostgreSQL `apps.srv_poi_*`) expose codes in the base columns and language-dependent labels in `*_label` columns, as below. Rerunning the notebooks (main flow, DDL installers, legacy/init notebook) produces the new schema directly: the change is in the notebooks, not only a one-off data migration.

1. `gld_srv_poi_multi_lang`, `gld_init_srv_poi_multi_lang`: add `business_sector_label`, `business_category_label` (label for the row's `lang`, from `slv_ref_dictionary_amenities`).
2. `gld_srv_poi_info`, `gld_init_srv_poi_info`: drop `business_category_code`; `business_category` holds the code (today's `business_category_code` value); `business_sector` holds the code.
3. `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`: `category_group_code` -> `category_group`, `category_group` -> `category_group_label`, `enum_group_code` -> `amenity_group`, `amenity_group` -> `amenity_group_label`, `enum_code` -> `amenity`, `enum_label` -> `amenity_label`; key (`poi_id`, `amenity_group`, `amenity`, `lang`).

User quotes (2026-12-11): "Chạy RUN 10.2 trước. Có thể migrate cột nhưng notebook phải sửa để lần sau chạy lại ra được đúng result mong muốn chứ không chỉ migrate mỗi data"; semantics of info (sector/category are codes, labels per `lang` in multi_lang): "Đúng"; "nếu mở task mới phải chạy đủ workflow".

## Scope

### In scope

- Gold DDL: `NB_CREATE_DDL` (migration cell for existing Fabric tables), `NB_SETUP_INITIAL_DDL`, `NB_SETUP_GLD_INIT_DDL`.
- Gold nodes: `NB_GLD_SRV_POI_INFO`, `NB_GLD_SRV_POI_AMENITY`, `NB_GLD_SRV_POI_MULTI_LANG`.
- `NB_SETUP_LEGACY_GOLD_POI`, both `p_scope` values (`gld_init`, `gld`).
- `sql/postgres/gld_srv_serve.pg.sql` (`apps.srv_poi_info`, `apps.srv_poi_multi_lang`, `apps.srv_poi_amenity`) and its migration note.
- Tests and docs mapping (`docs/context/mapping_gld_srv_poi_*.md`).
- Runtime steps moved from the cutover task (D-14): runbook step 12 (re-enable pipeline schedules and Copy Job, D-08) and step 13 (S5 Phase B on PostgreSQL, with T3). PostgreSQL migrates once, straight to the final schema. Possibly S6 `amdictdroppy` after Phase B (ask the user).

### Out of scope

- `services/data-serving-service` (T3 `poi-amenity-api-enum-fields`): the API maps the old amenity columns. Record it as a T3 dependency; do not change it.
- Silver tables (`slv_poi_amenity`, `slv_poi_entity_non_enrich`, `slv_ref_dictionary_amenities`) unless the model design shows that silver must carry a shared value (AGENTS.md §7); any silver change needs a recorded decision.
- Design-lock decisions D-01..D-97 and T1 decisions.

## Acceptance criteria

- Repo DDL (all installers), NodeSpec `OUT_COLS`/`pk`, legacy notebook output, and PostgreSQL DDL agree on the new column names, order, types and keys; contract tests enforce it.
- `gld_srv_poi_info.business_sector` and `business_category` hold dictionary codes (fallback rules D-92, D-97, D-11 `other` kept); no `business_category_code` column remains.
- multi_lang labels resolve per `lang` from `slv_ref_dictionary_amenities`; missing label behavior is defined by the model design.
- Amenity grain stays one row per (`poi_id`, `amenity_group`, `amenity`, `lang`); no duplicate keys after rename.
- Fabric DEV: existing tables migrated, nodes rerun, legacy notebook PLAN/RUN for both scopes, checks pass; rerun is idempotent.
- PostgreSQL Phase B done once to the final schema; Copy Job and schedules re-enabled; runtime gate pass.

## Constraints

- `poi_id` never includes language. Gold does not read other gold. Shared rules belong in silver.
- Schedules and Copy Job stay paused (D-08) until this task's runtime completes; only manual runs meanwhile.
- Phase B needs T3 inputs (cutover task B-1..B-3: Copy Job mapping/key, `apps` dependants, API build). No T3 task folder exists yet.
- No Fabric table delete/rename without rollback and forward recovery in `runtime-runbook.md`.

## Classification rationale

- Complexity: high. Key and column changes on six gold tables and three `apps` tables; legacy notebook with two scopes.
- Risk: high. Cross-system (Fabric gold -> Copy Job -> PostgreSQL -> API), table recreate on key change, runtime-only proof.
- Architecture: required (key change, cross-system sync, migration ordering).
- Evidence: not required up front; existing evidence of the cutover task covers runtime columns and edges. Architect may return `EVIDENCE_REQUIRED`.
- Runtime proof: required (Fabric DEV, PostgreSQL DEV).
- Reviewer routing: state-correctness, spark-runtime, sql-data, api-contract (diff touches `sql/postgres/gld_srv_serve.pg.sql`), jpa-performance (PK change on `apps.srv_poi_amenity`), risk-gate (risk high).
