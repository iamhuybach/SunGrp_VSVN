# Request

Task `20261210-amenity-consumer-cutover` (T2). Source: user chat, 2026-12-10.

## User outcome

Cutover steps 5-8 of `docs/context/master-data-amentity/amenity_design.md` §11: every consumer listed in §9 "Consumer phải sửa" reads `lh_vv_silver.dbo.slv_ref_dictionary_amenities` (filtered by `is_category`) instead of `ref_dictionary_amenities` and `ref_dictionary_place_type`; the amenity tables move to the new key and columns; `business_category_code` appears on the POI info chain; the two inactive T1 edges are activated; the two legacy init notebooks are rerun; the two old dictionaries are removed last.

## Scope

### In scope

- Consumers (§9): `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, `NB_GLD_SRV_POI_AMENITY`, `NB_ENR_POI_INFO` (cell `36415d3b`), `NB_GLD_SRV_POI_INFO`, `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI`, `NB_SETUP_GLD_INIT_DDL`, `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_POI_ENTITY`, `NB_SETUP_POI_AMENITY`, and the notebook/pipeline tests that pin DDL, seed, edges, or `"dict"`.
- Key and column change: `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`, `gld_init_srv_poi_amenity` to key (`poi_id`, `enum_group_code`, `enum_code`, `lang`) and the §9 column set.
- Add `business_category_code` to `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`, `apps.srv_poi_info` (and the init table of `gld_srv_poi_info`).
- Activate the two inactive edges from T1 (`slv_ref_dictionary_amenities` -> `slv_poi_entity_non_enrich`, -> `slv_poi_amenity`); deactivate the old `ref_dictionary_*` edges.
- Delete `wm_e__` rows of every recreated table; rerun `NB_SETUP_GLD_INIT_LEGACY_POI` and `NB_SETUP_LEGACY_GOLD_POI`; remove `ref_dictionary_amenities` and `ref_dictionary_place_type` last.
- `sql/postgres/gld_srv_serve.pg.sql`, `tests/test_srv_poi_serving_contract.py`.
- `docs/context/mapping_gld_srv_poi_amenity.md`, `docs/context/mapping_gld_srv_poi_info.md` (updated before review).
- `runtime-runbook.md` with rollback and forward recovery for every recreated or removed table.

### Out of scope

- `services/data-serving-service/` (task `poi-amenity-api-enum-fields`, T3).
- Dictionary node, master pipeline, portal (T1, `20261208-amenity-policy-master-ingest`, closed).
- Portal map additions for D-87 backlog (97 fallback POI).

## Acceptance criteria

- Each consumer reads the correct `is_category` condition; sector label follows D-97; unmatched POI get the D-92 fallback.
- New key (`poi_id`, `enum_group_code`, `enum_code`, `lang`); `wm_e__` rows of recreated tables are deleted.
- `runtime-runbook.md` has rollback and forward recovery for every recreated or removed table (`AGENTS.md` §8).
- `docs/context/mapping_gld_srv_poi_amenity.md` and `mapping_gld_srv_poi_info.md` are updated before review.
- `apps.srv_poi_amenity` changes in the same release as the API of task `poi-amenity-api-enum-fields` (T3).
- Runtime results match the T1 S9 reconciliation (`20261208-amenity-policy-master-ingest/evidence/results/r04_step4_compare.md` h5: 97 POI move to fallback, 534 POI move from `other` to a new match).

## Constraints

- No parallel run of old and new dictionaries (D-52).
- Do not edit `services/data-serving-service` (T3).
- V5 and V7 (`amenity_design.md` §11 `[VERIFY]`) must have results before the Architect gate.
- Settled sources, read only: `amenity_design.md`; `.ai/tasks/20261204-amenity-place-type-design-lock/decision.md`; `.ai/tasks/20261208-amenity-policy-master-ingest/decision.md`, `evidence/results/r04_step4_compare.md`, `architecture.md` §5.5.
- Main lane runs under exception `EX-MAIN` (Claude Code, `claude-opus-5-5`, `medium`), see `decision.md`.

## Classification rationale

- Complexity: high. Key and grain change on three amenity tables plus PostgreSQL, column change on four info tables, edge switch in `ctrl_mng_pipeline_config`, `wm_e__` reset, cross-pipeline order (ENR 15M -> GLD 30M -> Copy Job -> API release).
- Risk: high. Stateful recompute and watermark state, cross-system (Fabric, PostgreSQL `apps`, API release coupling), runtime-only proof. Not critical: every recreated table is derived and rebuildable by `RECOMPUTE` from silver; the old dictionaries are removed only after a backup step in the runbook.
- Architecture: required. Table key and grain change; PostgreSQL sync shape changes; edge/orchestration change; cutover order and rollback.
- Evidence: required. V5 (NB_00 behavior for children of a failed node) and V7 (gold -> `apps` transfer carries `deleted_at` and supports the new key) cannot be established from the repository; the transfer job is outside the repo (D-11 of `20261116-enr-lang-destination-from-bronze`). Current runtime schemas, `wm_e__` rows, and active `ref_dictionary_*` edges are needed for the runbook.
- Runtime proof: required (cutover steps 5-8, S9 reconciliation).
- Reviewer routing: `state-correctness-reviewer` (edges, `wm_e__`, cutover order, recovery), `spark-runtime-reviewer` (notebooks, Delta recreate), `sql-data-reviewer` (MERGE keys, joins, grain, PostgreSQL DDL), `fabric-pipeline-reviewer` (edge config, NB_00 DAG), `api-contract-reviewer` (diff touches `sql/postgres/gld_srv_serve.pg.sql`), `jpa-performance-reviewer` (primary key = index change on `apps.srv_poi_amenity`), `risk-gate` (risk high).
