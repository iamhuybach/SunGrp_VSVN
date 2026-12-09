# Request

## User outcome

Operators change amenity, place type, and policy values on the Web Portal. Those changes reach Fabric bronze and silver L1, and the silver dictionary, without a hand edit in Fabric, without a notebook edit, and without dropping a table.

## Scope

### In scope

Cutover steps 1–4 of `docs/context/master-data-amentity/amenity_design.md` §11:

- Portal seed script D-23 for `amenity`, `amenity_map_source`, and `policy`, including the §13 checks. Policy row shape follows `policy_design.md` §3–§4. The seed is one transaction.
- One Fabric DEV Copy that records Lakehouse types before any `brz_pm_*` or `slv_pm_*` DDL (D-74; §6 and §11 V1–V4).
- DDL for `lh_vv_bronze.dbo.brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy`, `lh_vv_silver.dbo.slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy`, and `slv_ref_dictionary_amenities`, in `notebooks/NB_SETUP_INITIAL_DDL.ipynb` and `notebooks/NB_CREATE_DDL.ipynb`.
- Pipeline `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` for those three portal tables (§6; `policy_design.md` §6). Watermark stays derived from `max(updated_at)` on L1. No `ctrl_mng_watermark` row and no `ctrl_cfg_schema_registry` row.
- Node `NB_SLV_REF_DICTIONARY_AMENITIES` in `PL_VV_TRANS_SLV_TO_ENR_15M` (§7, §10), with `qg_json` metrics including `sector_label_conflicts`. The RECOMPUTE contract and the full-gate hook (V6) are `docs/context/NB_LIB_TRANSFORM_SLV_GLD.md` §4–§5.
- Four new `ctrl_mng_pipeline_config` edges. The two edges from `slv_ref_dictionary_amenities` to `slv_poi_entity_non_enrich` and `slv_poi_amenity` are inactive.
- Step 4 comparison of the new dictionary with the old place-type and amenity dictionaries, left for the user to approve.
- `docs/context/02_NAMING_CONVENTION.md` §1 (`pm` = portal master, D-90) and §5.2 (the three bronze technical columns marked `[PROPOSED]`, D-74).

### Out of scope

- Cutover steps 5–8, including consumer notebooks, gold tables, `apps.srv_poi_*`, and API release (D-17).
- Inactivating edges of `ref_dictionary_amenities` and `ref_dictionary_place_type`.
- `gld_srv_poi_policy` (D-26) and any reader of `slv_pm_policy`.
- Changing D-01..D-97 in `.ai/tasks/20261204-amenity-place-type-design-lock/decision.md`.
- `DROP` of any table.
- Credentials in the pipeline JSON, notebooks, or this repository.
- The `[PROPOSED]` `NB_EXTRACT_POIMGMT_CDC_BRZ_TO_SLV` row in naming §2. D-90 assigns that POI-management proposal a code other than `pm`.

## Acceptance criteria

- The seed script runs the §13 checks in the same transaction. Counts are amenity 1,008, amenity_map_source 812, and policy 504.
- `slv_ref_dictionary_amenities` has 2,436 rows (1,134 with `is_category = true` and 1,302 with `is_category = false`). `qg_json` contains the §10 metrics, including `sector_label_conflicts`.
- V1–V4 and V6 of §11 have results. V2 passes before the first incremental load.
- Consumers are unchanged. The two new consumer edges are inactive. The step 4 comparison is ready for the user to approve.

## Constraints

- Design-lock decisions D-01..D-97 stay as written. A contradiction stops this task at `user_decision`.
- Do not edit consumer notebooks. That work is a later task.
- Credentials stay in the Fabric connection.
- Copy Lakehouse types for `text`, `boolean`, `timestamptz`, and `integer` are unknown until the DEV Copy result is stored. Do not write `brz_pm_*` or `slv_pm_*` DDL before that result.
- Portal PostgreSQL is a different database from the partner source. Do not use the `slv_pn_` prefix (D-05).

## Classification rationale

- Complexity: `high`. The master pipeline owns a derived watermark, a 10-minute overlap, an idle-skip guard, and per-table commit boundaries (§6). The dictionary node orders versions, applies a full gate, quarantines rows, and MERGEs place type and amenity together (§7, §10).
- Risk: `high`. The change is stateful, retried, idempotent only inside the documented boundaries, and crosses the portal and Fabric. It is not `critical`: each boundary reruns, and a lost bronze or L1 copy is recovered with `p_full_reload = true` without touching the dictionary.
- Architecture: required. New table grain and keys, a new pipeline, new orchestration edges, and the dictionary commit boundary.
- Evidence: required. D-74 says the implement task records Copy sink types before DDL. V1–V4 are Copy behaviors. Neither is in the repository, and local checks cannot establish them.
- Runtime proof: required. Acceptance needs the seed counts, the dictionary count, V1–V4, and V6 on Fabric DEV. The literal Copy probe below does not replace the later V2 comparison of portal `max(updated_at)` with L1.
- Reviewer routing: `state-correctness-reviewer` (watermark, partial failure, ordering, idempotency), `spark-runtime-reviewer` (dictionary notebook and V6 hook), `sql-data-reviewer` (DDL, MERGE, grain), `fabric-pipeline-reviewer` (master pipeline and the 15-minute flow). Risk is `high`, so the risk gate is required. No API, security, or JPA reviewer: consumers and `services/data-serving-service` stay unchanged.
- Signal `data_model_change` applies because the task adds tables and columns. `run-author --kind model` waits until the Copy evidence is in `evidence/results/`.
