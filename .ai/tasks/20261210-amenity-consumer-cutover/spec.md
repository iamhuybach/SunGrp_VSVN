RESULT: PASS

## Main brief

### Decision
- Recreate `slv_poi_entity_non_enrich`, `slv_poi_amenity`, `lh_vv_gold.enr.gld_enr_poi_info`, `gld_srv_poi_amenity` (+`load_origin`), `gld_init_srv_poi_amenity`. ADD COLUMN only on `gld_srv_poi_info`, `gld_init_srv_poi_info`, `apps.srv_poi_info`.
- One locked, resumable cell `amcutpy` in `NB_CREATE_DDL` does backups, the edge switch (63/66/78 off, 130/131 on), the `wm_e__` reset (4 targets) and the DDL. `amdictdroppy` drops the old dictionaries at step 8.
- ENR drops its `slv_poi_amenity` input (edge 78 off). Partner amenity keeps `facilities.specialty_tags` (AD-7).
- `apps` changes only in Phase B, inside the T3 window. It is blocked on P02 A/C (D-04). The Copy Job stays paused across the gap.
- S0 first: add `tests/test_gld_srv_poi_contract.py` to `scope.files`. It pins info `OUT_COLS`.

### Invariants Main must preserve
- No ENR_15M, GLD_30M or GLD_1H run between notebook deploy and `amcutpy` SUCCESS. `amcutpy` takes the three `wm_flow__` locks in that order, only when `lock_exec_id IS NULL`.
- GLD_30M and GLD_1H do not run until an ENR_15M SUCCESS that started after `amcutpy` has `output_versions_json` with entity and amenity (pins carry no table id).
- `SPEC.inputs` equals the active edges. Role `dict` = `slv_ref_dictionary_amenities`; ENR has no `amenity` role. `SPEC` keyword arguments other than `build` are literals.
- Entity matches `is_category=true` rows and builds the D-97 label from all live rows (min, before the join). Amenity and legacy read `is_category=false`. No D-35 literal outside the dictionary node.
- Amenity: unique (`poi_id`,`enum_group_code`,`enum_code`,`lang`); one row per dictionary lang; sector = entity sector; NULL `business_sector`/`amenity_group`/`enum_label` blocked; only key columns NOT NULL.
- Every DROP or ALTER is preceded by `<fq>_bak_20261210` with an equal row count.
- `wm_e__` is deleted only for the 4 prefixes, using `substr(...)=` and never `LIKE`. `gld_srv_poi_info` wm rows are kept.
- `ESTIMATE_COLS = ()` stays defined. `SOURCE_AS_GOOGLE = ("sgm",)` stays before `F.lower(F.trim("source_name")) == GOOGLE`. No "sgm" text in `NB_CREATE_DDL`, `NB_SETUP_INITIAL_DDL` or `NB_SETUP_POI_AMENITY`.
- `ENT_COLS` appends `business_category_code` at the end (`ENT_COLS[:5]` is positional). Info `OUT_COLS` appends it after `cover_blob_url`.
- After this task, no consumer or legacy notebook matches `(?<!slv_)ref_dictionary_(amenities|place_type)`.

### Edit list
| # | file | anchor | change | done-when |
|---|---|---|---|---|
| 0 | task-state `scope.files` | — | add `tests/test_gld_srv_poi_contract.py` | `vv.py validate` PASS |
| 1 | NB_SLV_POI_ENTITY_NON_ENRICH | `b1entityjson` | add `CLASSIFICATION`, `place_type_value` (App. A1) | pure-function test passes |
| 2 | same | `b1entitybuild` | §5.1, App. A2: dictionary lookup, D-92/D-97, partner path, metrics, SPEC | entity tests pass |
| 3 | same | `b1entitymd` | describe new lookup | text review |
| 4 | NB_SLV_POI_AMENITY | `d1amenmatch` | delete pinned sets and resolvers; add `aggregate_conflicts` | `test_amenity_no_pinned_match_sets` |
| 5 | same | `d1amenbuild` | §5.2, App. B; new `OUT_COLS`/pk/`block_checks` | amenity tests pass |
| 6 | same | `d1amenmd` | text | review |
| 7 | NB_GLD_SRV_POI_AMENITY | `srvamenitybuild` | new `OUT_COLS`, literal pk | `test_node_specs` |
| 8 | NB_ENR_POI_INFO | `36415d3b` | §5.4: drop amenity role, `service_flag`, estimates, `business_category_vi`; add code after `business_category` | ENR tests |
| 9 | NB_GLD_SRV_POI_INFO | `srvinfobuild` | §5.5 | serving and gld_srv tests |
| 10 | NB_SETUP_GLD_INIT_LEGACY_POI | `gilconst`, `gilmd` | `DICT_FQ` → slv dictionary | grep test |
| 11 | same | `gilmain` amenity (+info after AD-9) | App. C; new key write | legacy tests |
| 12 | NB_SETUP_LEGACY_GOLD_POI | `lgpconst`, `lgpmd` | same as #10 | grep test |
| 13 | same | `lgpmain` amenity (+info after AD-9) | App. C | legacy tests |
| 14 | NB_SETUP_GLD_INIT_DDL | `gidspecs` | amenity new shape; info + code (from `init_tables`) | sandbox tests |
| 15 | NB_SETUP_INITIAL_DDL | `init_tables` | §5.7; 28 specs | `test_amcut_specs_equal_init_tables` |
| 16 | same | `init_seed_ctrl` | delete 3 rows, 130/131 active | `test_cutover_edge_state_in_seed` |
| 17 | same | `init_seed_place_type`, `init_seed_amenity`, `init_plan`, `init_seed_write`, `init_verify`, `init_exit`, `init_md` | remove dictionary seeds; literal 28 | `test_no_ref_dictionary_specs_or_seed` |
| 18 | NB_CREATE_DDL | `dictseedmd`, `dictseedpy` | delete cells | test updated |
| 19 | same | new `amcutmd`/`amcutpy` after `pmedgepy` | §5.8, App. D; md lists superseded cells | `test_amcut_cell_contract` |
| 20 | same | new `amdictdropmd`/`amdictdroppy` | §5.9, App. E | `test_amdictdrop_cell_contract` |
| 21 | NB_SETUP_POI_ENTITY | `a1setupseed`, `a1setupmerge`, `a1setupplan`, `a1setupddl`, `a1setupedges`, `a1setupexit`, `a1setupmd` | §5.7 AD-6 | entity setup tests |
| 22 | NB_SETUP_POI_AMENITY | `c1setup*` (same set) | §5.7 AD-6; new `slv_poi_amenity` DDL | amenity setup tests |
| 23 | sql/postgres/gld_srv_serve.pg.sql | whole file | FILE block verbatim | serving tests |
| 24 | docs/context/mapping_gld_srv_poi_amenity.md | §0, §1 | §5.11 | review |
| 25 | docs/context/mapping_gld_srv_poi_info.md | §1.1, §1.2 | §5.11; row order = `OUT_COLS` | `test_mapping_targets_match_out_cols` |
| 26 | tests (9 in-scope files + #0) | per §16 | rewrite or add the named tests | full pytest green |
| 27 | runtime-runbook.md (task) | all | §8, §12, §13, R1-R11, P05; per-table backup, rollback, forward | reviewer accepts |

### Order and stop points
1. S0 scope add (#0). STOP if any other out-of-scope test fails later; add it to scope, never weaken it.
2. Edits #1-#25, then tests #26, then runbook #27.
3. Local verification, then specialist reviews (STOP: review).
4. S2 (user): Copy Job pause scope and window; P05 answers whether info copy may run. Pause master pipeline (recommended).
5. Stop the 3 schedules, wait for the locks, deploy notebooks, run `amcutpy` (save `r01_amcut.json`), run `NB_SETUP_GLD_INIT_DDL p_apply=true`.
6. ENR_15M `p_force_run=true` until SUCCESS (2 h box, else rollback RB-A). Run R1-R7. STOP S3 (user: R1 against h5, R2 partner, R3 lost amenities).
7. GLD_30M and GLD_1H forced runs; R8, R9.
8. STOP S4a (user AD-9, with P05). Legacy init, then legacy gold: PLAN, review, RUN, with GLD schedules stopped. R10. STOP S4.
9. Resume schedules.
10. STOP S5: T3 ready (P02 A, C; B-1..B-3). Phase B (§5.10), then R11.
11. STOP S6 (user), then `amdictdroppy`, then evidence.

### Tests and verification
- `python -m pytest tests -q` (full suite, including out-of-scope `test_3p_sgm_identity_contract.py` and `test_pm_master_ingest_contract.py::test_dict_d35_only_here`).
- New tests:
  - `test_poi_entity_contract.py`: `test_entity_reads_slv_ref_dictionary_only`, `test_place_type_value_cases`, `test_entity_sector_label_min_before_join`, `test_entity_no_estimate_or_category_group`, `test_entity_fallback_rules`, `test_setup_entity_edges_switched`.
  - `test_poi_amenity_contract.py`: `test_amenity_spec_new_key`, `test_amenity_no_pinned_match_sets`, `test_amenity_dict_is_category_false`, `test_amenity_partner_specialty_tags_group`, `test_aggregate_conflicts_cases`, `test_setup_amenity_ddl_and_edges`.
  - `test_enr_poi_contract.py`: `test_enr_drops_estimates_and_service_flag`, `test_enr_business_category_code_after_business_category`; update `test_info_spec_inputs_match_active_edges`.
  - `test_initial_ddl_contract.py`: `test_no_ref_dictionary_specs_or_seed`, `test_cutover_edge_state_in_seed`, `test_amcut_cell_contract`, `test_amcut_specs_equal_init_tables`, `test_amdictdrop_cell_contract`, `test_no_consumer_reads_old_dictionaries`.
  - `test_srv_poi_serving_contract.py`: `T3_PENDING` in `test_entities_match_gold_columns_types_and_keys`; `test_amenity_enum_label_order_across_layers`.
  - `test_poi_media_amenity_contract.py`: `test_node_specs`, `test_build_columns_match_ddl` (against `amcutpy`), `test_amenity_cutover_edges`.
  - `test_legacy_gold_poi_init_contract.py`: rewrite `test_amenity_enum_values_and_dictionary_join`, `test_init_amenity_label_drop_full_key`.
  - `test_pm_master_ingest_contract.py`: update `test_pm_edges_match_seed_shape`.
  - `test_gld_srv_poi_contract.py` (after S0): update `test_build_columns_match_ddl`.
- Runtime: R1-R11 and the V5 observation (§16), saved to `evidence/results/r01..r06`.

### Read only if needed
- §3 model-design answers → #2, #5, #8, #11, #13, #14
- §4 Invariants → all rows
- §5.1 and Appendices A1, A2 → #1, #2
- §5.2 and Appendix B → #4, #5
- §5.3, §5.4, §5.5 → #7, #8, #9
- §5.6 and Appendix C → #10-#13 (AD-9)
- §5.7 → #14-#18, #21, #22
- §5.8 and Appendix D → #19
- §5.9 and Appendix E → #20
- §5.10 and the FILE block → #23, Phase B
- §5.11 → #24, #25
- §8, §9, §12, §13 → #27
- §14 Alternatives → review answers
- §16 Verification → #26, #27
- §17 Risks → S3 review

# Architecture: 20261210-amenity-consumer-cutover (T2, cutover steps 5-8)

Verdict basis. The repository, P01-P04 and the ledger hold enough to design every change in this task. EV-V7 is only partly closed: Copy Job write mode, key and mapping, and the `apps` dependants (P02 A and C) are unknown. D-04 assigns them to T3 and requires this design to make them blocking conditions of the `apps` step. Section 5.10 does that, so the gap does not block the Fabric-side design. Open items in `model-design.md` `## Conflicts and questions` are answered in section 3. One answer, AD-9, needs a user decision before step 7. One repository gap needs a scope change before editing: S0 in section 15.

## 1. Scope

- Consumer notebooks switch from `ref_dictionary_place_type` / `ref_dictionary_amenities` to `lh_vv_silver.dbo.slv_ref_dictionary_amenities`: `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI`. Downstream shape follows in `NB_GLD_SRV_POI_AMENITY`, `NB_ENR_POI_INFO` (cell `36415d3b`) and `NB_GLD_SRV_POI_INFO` (`srvinfobuild`).
- New amenity grain (`poi_id`, `enum_group_code`, `enum_code`, `lang`) on `slv_poi_amenity`, `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity` and `apps.srv_poi_amenity`.
- `business_category_code` added to `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`, `gld_init_srv_poi_info` and `apps.srv_poi_info`.
- Edge switch in `ctrl_mng_pipeline_config` (ENR_15M): 63, 66 and 78 off; 130 and 131 on.
- `wm_e__` reset for recreated node targets.
- Legacy reruns.
- Removal of the two old dictionaries.
- DDL and installer notebooks.
- `sql/postgres/gld_srv_serve.pg.sql`.
- Mapping docs and tests.
- Content requirements for `runtime-runbook.md`.

## 2. Non-goals

- `services/data-serving-service`, the API output, the Copy Job configuration and `apps` dependants. These belong to T3 (D-01, D-04).
- The dictionary node, the master pipeline and the portal (T1).
- The D-87 portal map backlog and the D-32 free partner labels.
- Widening the partner amenity read beyond `facilities.specialty_tags` (AD-7).
- Reworking the library pin model (`last_output_versions` has no table id). This design adds an operational guard instead (I-2).
- Rewriting historical `NB_CREATE_DDL` migration cells other than removing `dictseedmd`/`dictseedpy`.

## 3. Answers to `model-design.md` `## Conflicts and questions`

| Item | Decision |
|---|---|
| 1 Proposal / registry | No proposal is needed. `amenity_design.md` §9 and `model-design.md` stand in for it. `ctrl_cfg_schema_registry` has no row for any affected table (only `init_tables` and `init_seed_ctrl` mention them), so the registry does not change. |
| 2 Repo DDL | Read in this design: `init_tables`, `init_seed_ctrl`, `gidspecs`, `pmedgepy`, and the lib `ensure_target` / `sql_merge_target` / `edge_status` / `last_output_versions` / `_resolve_node`. |
| 3, 4, 13 Copy Job, gold-only columns | Blocking conditions of Phase B (section 5.10). Not assumed. |
| 5 Recreate vs ADD COLUMN | AD-1: recreate `slv_poi_entity_non_enrich`, `slv_poi_amenity`, `lh_vv_gold.enr.gld_enr_poi_info`, `gld_srv_poi_amenity` and `gld_init_srv_poi_amenity`. Use `ADD COLUMN` only for `gld_srv_poi_info`, `gld_init_srv_poi_info` and `apps.srv_poi_info`. `apps.srv_poi_amenity` is recreated in Phase B. |
| 6 Keys | `NodeSpec.pk` = (`poi_id`,) for the entity (`b1entitybuild`), ENR (`36415d3b`) and gold info. One `business_category_code` per `poi_id` follows directly. |
| 7 Nullability | Repo convention (`gld_srv_serve.pg.sql` header): only key columns are NOT NULL. In Lakehouse and PG, `business_sector`, `amenity_group` and `enum_label` are nullable. Node `block_checks` reject NULL values (I-5). |
| 8 Position | Recreated tables place `business_category_code` right after `business_category`. ADD-COLUMN tables append it after the last business column (`cover_blob_url`) in canonical DDL. Physically it lands at the end (after `load_origin` / `ingestion_ts`). Every load maps by name (PG header rule). |
| 9 Edge 78 | After `service_flag` is dropped, `NB_ENR_POI_INFO` reads nothing from `slv_poi_amenity`. Remove the `amenity` role and deactivate edge 78. `_resolve_node` requires `spec.inputs` to equal the active edges. |
| 10 `load_origin` | Kept on `gld_srv_poi_amenity`, `gld_srv_poi_info` and both `gld_init_*` tables. Lib `OWNER_COL`: node MERGE never soft-deletes rows with non-NULL owner, and claims a row (sets NULL) on first match. Node rows are NULL; legacy rows are `LEGACY_INIT`. Not in `apps`. |
| 11 Partner amenity path | AD-7: keep `$.facilities.specialty_tags` (i18n `vi`, then svc, D-11). Match only dictionary rows with `enum_group_code = 'specialty_tags'`. |
| 12 Legacy notebooks | Section 5.6. AD-9 covers legacy info `business_category_code` (user decision). |
| 14 Other-language labels | No table in scope stores them. The reader is T3 (D-17). Not blocking. |
| 15 Row counts | Verified by R1-R10 (section 16), not by fixed totals. |
| 16 | D-05: `live_n` NULL is a probe constant. Not used. |
| 17 Orphan `wm_e__` (edges 63, 66) | Deleted with the target-prefix reset (AD-4). |

Further decisions:

- AD-2: one idempotent cutover cell `amcutpy` holds all three flow locks.
- AD-3: GLD pin guard (I-2).
- AD-5: Copy Job pause and same-window recommendation.
- AD-6: retire the `ref_dictionary_*` parts of `NB_SETUP_POI_*`.
- AD-8: the step-8 cell `amdictdroppy`.

## 4. Invariants

- I-1 No run of ENR_15M, GLD_30M or GLD_1H between notebook deployment and `amcutpy` SUCCESS. `amcutpy` takes `wm_flow__` for ENR_15M, GLD_30M and GLD_1H, in that order. It only takes a lock that is NULL (no lease takeover), and holds all three for every write.
- I-2 After `amcutpy`, GLD_30M and GLD_1H must not run until an ENR_15M `ctrl_log_run` row has `status = 'SUCCESS'`, `started_at` later than `amcutpy` end, and an `output_versions_json` with `slv_poi_entity_non_enrich` and `slv_poi_amenity`. Reason: `last_output_versions` pins version numbers without a table id, so a pre-cutover pin on a recreated table either reads a wrong snapshot or fails.
- I-3 For every consumer, `SPEC.inputs` equals its active edges. Entity and amenity have role `dict` = `slv_ref_dictionary_amenities`. ENR has no `amenity` role. Migrated environments have edges 63, 66 and 78 at `is_active = 0` and 130, 131 at 1. A fresh seed has no 63, 66 or 78 rows and has 130, 131 active.
- I-4 Dictionary filters:
  - Entity: `is_category = true` for matching. All live rows for the D-97 label.
  - Amenity and legacy: `is_category = false`.
  - No file under `notebooks`, `pipelines`, `sql` or `scripts` other than the dictionary node contains the D-35 literal (`test_dict_d35_only_here`).
- I-5 Amenity tables:
  - Unique (`poi_id`, `enum_group_code`, `enum_code`, `lang`).
  - Each matched value has one row per dictionary `lang` of that value.
  - `business_sector` equals the entity `business_sector` of the POI.
  - No place type value (`is_category = true` pair) appears.
  - No NULL in `business_sector`, `amenity_group` or `enum_label`.
- I-6 Before any DROP or ALTER, a backup `<fq>_bak_20261210` exists with a row count equal to its source. Only the tables listed in AD-1 change, by the method AD-1 assigns.
- I-7 `wm_e__` rows are deleted only for the targets `slv_poi_entity_non_enrich`, `slv_poi_amenity`, `gld_enr_poi_info` and `gld_srv_poi_amenity`. Deletion uses an exact prefix match (`substr(...) = 'wm_e__<trg>__'`), never `LIKE`. No `wm_e__gld_srv_poi_info__*` row is deleted.
- I-8 Phase A does not touch `apps`. The Copy Job activities for `srv_poi_amenity` (and `srv_poi_info` unless P05 clears it) stay paused from step 5 until Phase B. Phase B starts only after P02 (A) and (C) have results in T3.
- I-9 `ref_dictionary_*` are dropped only by `amdictdroppy`, after user approval S6 and verified backups. After this task, no consumer or legacy notebook names them. Tests match the regex `(?<!slv_)ref_dictionary_(amenities|place_type)`.
- I-10 Out-of-scope tests stay green without weakening:
  - `test_3p_sgm_identity_contract.py`: `SOURCE_AS_GOOGLE = ("sgm",)` comes before `F.lower(F.trim("source_name")) == GOOGLE` in the entity notebook. The text "sgm" does not occur in `NB_CREATE_DDL`, `NB_SETUP_INITIAL_DDL` or `NB_SETUP_POI_AMENITY`.
  - `SPEC` keyword arguments other than `build` stay Python literals.
  - `ESTIMATE_COLS` stays defined (as `()`) in `b1entitybuild`.

## 5. Design

### 5.1 `NB_SLV_POI_ENTITY_NON_ENRICH`

`b1entityjson` adds the pure function `place_type_value(text, category_group_code, enum_group_code)` and the constant `CLASSIFICATION = "classification"` (D-94) (Appendix A1).

`b1entitybuild` (Appendix A2):

- `CATEGORY_COLS = ("business_sector", "business_category", "business_category_code")` and `ESTIMATE_COLS = ()`. `OUT_COLS` keeps the same concatenation. Remove `ESTIMATE_TYPES`, `OTHER_GROUP`, `main_category_of`, the D3/D9 `category_group` inference (D-20), the `is_active` filter, the old-dictionary `ConfigError` checks and `dict_estimate_null`.
- Dictionary: `ctx.input("dict")` returns live rows (lib default). Raise `ConfigError` if a `DICT_COLS` column is missing. `cat_en` = rows with `is_category` and `lang = 'en'`. D-97: `sector_en` = `groupBy(business_sector_code).agg(min(business_sector))` over every live row with `lang = 'en'`, both `is_category` values. It is aggregated before any join.
- Google (D-42, D-92):
  - Map `cat_en` rows with `source_name = 'google'` and `map_type = 'gg_type'`, keyed by `lower(trim(enum_map_value))`.
  - Defensive `QualityGateError` when one key maps to more than one struct.
  - Match order is unchanged: `primary_type` first, then the first matching `types_json` element by position.
  - `business_sector` = matched `business_sector_code`, else `other`. `business_category_code` = matched `enum_code`, else `business_sector`. `business_category` = matched `enum_label`, else the D-97 label of the sector, else `other`.
- Partner (D-80, D-84, D-85, D-91, D-94):
  - `paths` = distinct (`business_sector_code`, `category_group_code`, `enum_group_code`) of `cat_en` rows with `source_name = 'partner'` and `map_type = 'enum'`. A sector with more than one path raises `QualityGateError` (structural, §2: one place-type group per sector).
  - The POI joins `paths` on its `business_sector`. `primary_type` = `place_type_value(_am, cg, eg).value`, exact text. `_am` is selected as today.
  - Match `cat_en` partner rows on (`business_sector_code`, `enum_map_value`). Defensive QG on duplicates.
  - `business_category_code` = `enum_code`, else `business_sector`. `business_category` = `enum_label`, else the D-97 label, else `business_sector` (current branch fallback). NULL sector gives NULL for both (accepted, §8).
- Metrics: `google_*` as today plus `google_fallback`; `partner_place_matched`, `partner_place_fallback`, `partner_sector_null`, `partner_place_status` (by status), `partner_vehicle_types_multi` (`n > 1`, D-85), `partner_key_outside_sector` (POIs with a value at another sector's path, D-84), `dict_category_en_rows`.
- `SPEC` (literal):
  - `inputs["dict"] = "slv_ref_dictionary_amenities"`, other roles unchanged.
  - `block_checks` add `("category_code_without_label", "business_category_code IS NOT NULL AND business_category IS NULL")`.
  - `warn_checks` replace `partner_primary_type_unmatched` with `("place_type_fallback", "business_category_code <=> business_sector")`.
  - `pk=("poi_id",)`.

### 5.2 `NB_SLV_POI_AMENITY`

`d1amenmatch`: delete `FLAG_KEYS`, `OBJECT_KEYS`, `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`, `resolve_condition`, `is_legacy_form`, `match_conditions`, `legacy_blocks_write`, `match_coverage`, `partner_multi_match` (D-43). Keep `PARTNER`, `PARTNER_TAGS` and add `aggregate_conflicts(rows)` (pure, for tests).

`d1amenbuild` (Appendix B):

- Google facts:
  - `gg_bool`: the leaf key of every `source_flags_json` object whose value is the string `true`.
  - `gg_type`: each `types_json` element of google entity rows, exact, as today.
  - Sector comes from the entity.
  - Join dictionary rows with `is_category = false`, `source_name = 'google'`, the same `map_type` and `enum_map_value`, and `business_sector_code` = POI sector (D-69).
- Partner facts: the current extraction (D-11). Join dictionary rows with `is_category = false`, `source_name = 'partner'`, `map_type = 'enum'`, `enum_group_code = 'specialty_tags'`, `business_sector_code` = POI sector, and `enum_map_value = trim(tag)` (D-64, AD-7). A NULL sector no longer raises QG: count it as `partner_sector_null` (§8).
- The join returns one row per dictionary `lang`. Aggregate to `KEY` with `min()` of `business_sector`, `amenity_group` and `enum_label`. If `countDistinct` of these over a key is above 1, raise `QualityGateError("value_cols_conflict")`.
- Unmatched values produce no row (D-48). Metric `unmatched_by_source_sector` (top 50) and warn.
- `OUT_COLS = ("poi_id", "business_sector", "enum_group_code", "enum_code", "lang", "amenity_group", "enum_label")`.
- `SPEC` literal:
  - `pk=("poi_id", "enum_group_code", "enum_code", "lang")`.
  - `inputs["dict"]="slv_ref_dictionary_amenities"`.
  - `block_checks=(("null_value_cols", "business_sector IS NULL OR amenity_group IS NULL OR enum_label IS NULL"),)`.
- An empty result is still valid (soft-delete).

### 5.3 `NB_GLD_SRV_POI_AMENITY` (`srvamenitybuild`)

`OUT_COLS` as in 5.2. `pk=("poi_id", "enum_group_code", "enum_code", "lang")` literal. The build is still a 1-1 select.

### 5.4 `NB_ENR_POI_INFO` (`36415d3b`)

- `REQUIRED_COLS["entity"]` drops `avg_range_min` and `canonical_candidate`. `REQUIRED_COLS["amenity"]` is removed.
- Delete `_service_flag` and the `am` join.
- The select drops `business_category_vi`, `category_group`, the five estimate columns and `service_flag`. It adds `F.col("e.business_category_code").alias("business_category_code")` right after `business_category`.
- `SPEC.inputs` has no `amenity`. Remove `block_checks` `json_text_null` and `warn_checks` `avg_range_min_unfixed`.
- Edge 78 goes off (5.8).

### 5.5 `NB_GLD_SRV_POI_INFO` (`srvinfobuild`)

- `ENT_COLS` appends `"business_category_code"` at the end. Do not insert it: `*ENT_COLS[:5]` is positional.
- `ENTITY_OUT_COLS` = the new entity `OUT_COLS`: the seven names removed, `business_category_code` added after `business_category`.
- The output select adds `F.col("business_category_code")`.
- `OUT_COLS` appends `business_category_code` after `cover_blob_url`.
- `FROM_ENTITY` is unchanged (`full_address`, `ward`, `city`, `lat`, `lng`).
- On the first run, `ensure_target` would add the column itself. `amcutpy` adds it first, so that the column exists before any node run.

### 5.6 Legacy notebooks (`gilconst`, `gilmain`; `lgpconst`, `lgpmain`; markdown `gilmd`, `lgpmd`)

- `DICT_FQ = f"{TARGET_WS}.lh_vv_silver.dbo.slv_ref_dictionary_amenities"`. Filter `deleted_at IS NULL AND NOT is_category`. No L1 read (D-77).
- Amenity stage (Appendix C). The three current match methods are kept (D-49):
  - (a) token = `lower(trim(enum_map_value))`, `map_type <> 'gg_bool'`, token not `true`.
  - (b) token = `lower(trim(enum_label))` with `lang` in (`en`, `vi`).
  - (c) token `true` and the last segment of `_path` = `lower(trim(enum_map_value))` with `map_type = 'gg_bool'`. Leaf keys are unique (F-01).
  - Every method also requires equal `source_name` and `lower(trim(business_sector))` = `lower(trim(business_sector_code))`.
- Hits reduce to (`poi_id`, sector code, `enum_group_code`, `enum_code`), then expand to every live `lang` of that value with `business_sector` (= code), `amenity_group` and `enum_label`.
- Keys whose value columns conflict are dropped and counted (`label_drop_n`, same rule as today). `dup_key_n` must be 0.
- Write: `write_insert_only(AMENITY_FQ, to_target(...), ("poi_id", "enum_group_code", "enum_code", "lang"), "amenity", "amenity", True)`. `to_target` derives columns from the new table.
- AD-9, info stage: legacy `business_category_code` (user decision S4a).
  - Option A (recommended if P05 shows the legacy `business_sector` values are dictionary sector codes): code = the `enum_code` of the `is_category = true` row whose `lower(trim(enum_label))` (`lang` in `en`, `vi`) equals `lower(trim(legacy business_category))` within the same sector, else the legacy `business_sector` (D-92 analogue), else NULL.
  - Option B: NULL.
  - Both write only `LEGACY_INIT` rows (`legacy_upsert_sql`). Until the user decides, keep B. B is what `to_target` produces when the source lacks the column.

### 5.7 DDL and installer notebooks

`NB_SETUP_INITIAL_DDL` is the fresh-environment path.

- `init_tables`:
  - Delete the specs of `ref_dictionary_place_type` and `ref_dictionary_amenities`. The literal 30 becomes 28 in `init_plan`.
  - Entity spec: drop the seven columns and add `('business_category_code','STRING',None)` after `business_category`.
  - ENR spec: drop the seven columns and `service_flag`, add `business_category_code` after `business_category`.
  - `slv_poi_amenity` and `gld_srv_poi_amenity`: `poi_id STRING NOT NULL`, `business_sector STRING`, `enum_group_code STRING NOT NULL`, `enum_code STRING NOT NULL`, `lang STRING NOT NULL`, `amenity_group STRING`, `enum_label STRING`, then the tech columns.
  - `gld_srv_poi_info`: `business_category_code STRING` after `cover_blob_url`.
- `init_seed_ctrl`: delete the rows `ref_dictionary_place_type → slv_poi_entity_non_enrich`, `ref_dictionary_amenities → slv_poi_amenity` and `slv_poi_amenity → gld_enr_poi_info`. Set both `slv_ref_dictionary_amenities → consumer` rows to `is_active` 1. Any total-count literal drops by 3.
- Delete `init_seed_place_type` and `init_seed_amenity`. Remove their uses in `init_plan`, `init_seed_write` (`_merge_place_type`, `_merge_amenities`, the seed MERGE table entries), `init_verify`, `init_exit` and the `init_md` text.
- `NB_SETUP_GLD_INIT_DDL` `gidspecs`: specs follow the new `init_tables` plus `load_origin`. It stays non-destructive (`test_init_no_destructive_or_ctrl_sql`). `amcutpy` drops the old `gld_init_srv_poi_amenity` and adds the info column; `p_apply=true` then creates the amenity table.
- `NB_CREATE_DDL`:
  - Delete `dictseedmd` and `dictseedpy` (pure `ref_dictionary_*` DDL and seed, §9).
  - Append `amcutmd`/`amcutpy` (5.8) and `amdictdropmd`/`amdictdroppy` (5.9) after `pmedgepy`.
  - Leave historical cells. `amcutmd` lists `nonenrpy`, `amenpnpy`, `mvpoipy`, `ohpasspy` and `pmedgepy` as superseded: do not rerun. `pmedgepy` fails closed on the changed payload.
- `NB_SETUP_POI_ENTITY` and `NB_SETUP_POI_AMENITY` (AD-6, §9):
  - Remove the `ref_dictionary_*` DDL, seed and merge cells (`a1setupseed`, `a1setupmerge`, `c1setupseed`, `c1setupmerge`) and the seed parts of the plan, DDL and exit cells.
  - `c1setupddl` creates only the new `slv_poi_amenity`.
  - Edge cells: UPSERT `slv_ref_dictionary_amenities → consumer` (active) and RETIRE `ref_dictionary_* → consumer`.
  - `NB_SETUP_POI_ENTITY` also UPSERTs `slv_ref_dictionary_amenities → slv_poi_amenity` in place of the `(9, ref_dictionary_amenities…)` row. Keep `setup_edge_issues` identical in both.

### 5.8 Cutover cell `amcutpy` (Appendix D)

Order inside the cell. Every step re-checks state, so a rerun resumes:

1. Acquire the three locks (I-1). Capture each prior `status` and restore it on release.
2. Preconditions, all before any write:
   - The dictionary has live rows with both `is_category` values.
   - The edge phase is all PRE or all POST, each pair `n = 1`.
   - Each table state is OLD, NEW or MISSING; MISSING requires a backup. A DRIFT state stops the cell.
   - A backup of an OLD table must match its count.
   - ADD-COLUMN target types are correct.
   - On failure, raise `"Dừng trước khi ghi: …"`.
3. Print a JSON snapshot: edges, the `wm_e__` rows under the four prefixes, states, counts. The runbook saves it as evidence.
4. Backups: CTAS for every OLD table and both ADD-COLUMN tables. Verify counts.
5. Edge switch: one `UPDATE` (a single Delta commit) on the five pairs, then verify.
6. One `DELETE` of `wm_e__` by exact prefix (I-7), then verify.
7. Recreate: `DROP TABLE` and `CREATE TABLE` with `TABLE_COLS`, for each OLD or MISSING table. `gld_srv_poi_amenity` includes `load_origin STRING` last.
8. `ALTER TABLE … ADD COLUMNS (business_category_code STRING)` on `gld_srv_poi_info` and `gld_init_srv_poi_info` if missing. A missing `gld_init_*` table is skipped and logged.
9. `DROP TABLE` `gld_init_srv_poi_amenity` if OLD.
10. Post-verify everything, then release locks in `finally`.

`TABLE_COLS` must equal the `init_tables` specs (plus `load_origin`); tests check this.

### 5.9 Step-8 cell `amdictdroppy` (Appendix E)

1. Take the ENR_15M lock.
2. Preconditions:
   - Edges are POST.
   - No active `ctrl_mng_pipeline_config` row in any pipeline has `src_tbl` or `trg_tbl` in the two old names.
   - The latest SUCCESS `ctrl_log_table_run` of `slv_poi_entity_non_enrich` and `slv_poi_amenity` has `src_versions_json` containing `slv_ref_dictionary_amenities` and no old name.
3. Create backups if absent (CTAS) and verify counts (175 / 387 at P03).
4. `DROP TABLE IF EXISTS` both.
5. Post-verify that both are absent and both backups are present.

A rerun with both tables absent and both backups present is a no-op.

### 5.10 PostgreSQL and Phase B (T3 coupling)

`gld_srv_serve.pg.sql`: the FILE block below. `apps.srv_poi_amenity` has the new columns and PK. `apps.srv_poi_info` gets `business_category_code text` after `cover_blob_url`. The header records the migration rule.

Phase B runs in the T3 release window. Blocking conditions, all owned by T3 (D-04):

- B-1 Copy Job maps by column name, carries soft-deleted rows, excludes gold-only columns (`load_origin`, `old_address`, `price_*`), and keys `srv_poi_amenity` on the new PK (P02 A).
- B-2 The list of `apps` dependants (indexes, views, FKs, grants) on both tables (P02 C).
- B-3 The API build reads the new columns.

Steps:

1. Copy Job paused.
2. `CREATE TABLE apps.srv_poi_amenity_bak_20261210 AS TABLE apps.srv_poi_amenity`.
3. In one transaction: drop the dependants, `DROP TABLE apps.srv_poi_amenity`, run the CREATE block, recreate the dependants, `ALTER TABLE apps.srv_poi_info ADD COLUMN business_category_code text`, COMMIT.
4. T3 updates the Copy Job mapping and key.
5. Deploy the API.
6. Resume the Copy Job, run it once, run R11.

The PK change replaces the amenity index. The leading `poi_id` still serves per-POI reads. Rows grow about ×3 (one per `lang`). T3 confirms the query plan (jpa-performance-reviewer).

### 5.11 Docs (before review)

- `mapping_gld_srv_poi_amenity.md`:
  - §0 describes the new `slv_poi_amenity`: inputs, the four branches, sector filter, aggregation, `is_category = false`, D-48 logging, no pinned sets.
  - §1 describes the new gold columns and key, `load_origin` ownership, and legacy rows from `NB_SETUP_LEGACY_GOLD_POI`.
- `mapping_gld_srv_poi_info.md` §1.1 and §1.2:
  - Add the row `slv_poi_entity_non_enrich.business_category_code | string | transform 1-1 | business_category_code`, last before `created_at`, matching `OUT_COLS`.
  - Note that `business_category` follows D-92/D-97.
  - Note the `ENTITY_OUT_COLS` change.
  - Note that the first run after the column is added changes `row_hash` for every live row.

### 5.12 Tests

See section 16 for names. Rule: a test that pinned an old shape is rewritten to pin the new shape against the same source of truth (`init_tables`, `amcutpy`, PG file). It is never deleted without a replacement, except the seed-content tests of removed seed cells.

## 6. State ownership

| State | Owner (writer) | Changed by this task |
|---|---|---|
| `slv_ref_dictionary_amenities` | T1 dictionary node | No (read) |
| `slv_poi_entity_non_enrich`, `slv_poi_amenity` | ENR_15M nodes | Recreated by `amcutpy`; rows by node |
| `lh_vv_gold.enr.gld_enr_poi_info` | ENR_15M `NB_ENR_POI_INFO` | Recreated; rows by node |
| `gld_srv_poi_info` | GLD_30M node (`load_origin` NULL) + `NB_SETUP_LEGACY_GOLD_POI` (`LEGACY_INIT`) | ADD COLUMN; rows by both |
| `gld_srv_poi_amenity` | GLD_1H node + legacy gold notebook | Recreated; rows by both |
| `gld_init_srv_poi_*` | `NB_SETUP_GLD_INIT_DDL` (DDL) + `NB_SETUP_GLD_INIT_LEGACY_POI` (rows) | Amenity dropped/recreated; info ADD COLUMN |
| `ctrl_mng_pipeline_config` edges 63, 66, 78, 130, 131 | `amcutpy` (migrated), `init_seed_ctrl` (fresh) | `is_active` only |
| `ctrl_mng_watermark` `wm_e__` (4 prefixes), `wm_flow__` (3) | NB_00 / lib; `amcutpy` holds locks | Rows deleted; locks transient |
| `apps.srv_poi_amenity`, `apps.srv_poi_info` | Copy Job (T3 config) | Phase B only |
| `ref_dictionary_*` | none after the cutover | Dropped by `amdictdroppy` |
| Backups `*_bak_20261210` | `amcutpy` / `amdictdroppy` / runbook (PG) | Created; dropped after retention (user) |

## 7. Grain and keys

Grain and keys follow `model-design.md` `## Entities and grain` and `## Keys`. This design changes neither. It adds:

- The node `pk` literals (5.2, 5.3).
- The entity, ENR and info key `poi_id` (item 6).
- The PG PK = `NodeSpec.pk` order (`poi_id`, `enum_group_code`, `enum_code`, `lang`).
- `poi_id` formulas are unchanged and never contain `lang` (`AGENTS.md` §7).

## 8. Ordering

Event order, enforced by I-1 and I-2 and by the runbook:

1. Stop schedules. Pause the Copy Job (S2) and the master pipeline (recommended; keeps the dictionary stable for R1).
2. Wait until `wm_flow__` ENR_15M, GLD_30M and GLD_1H all have `lock_exec_id IS NULL`.
3. Deploy notebooks.
4. `amcutpy`.
5. `NB_SETUP_GLD_INIT_DDL p_apply=true`.
6. ENR_15M `p_force_run=true` until SUCCESS (DAG: dictionary → entity → {amenity, ENR}).
7. R1-R7, stop S3.
8. GLD_30M and GLD_1H forced runs (pins come from the new ENR run).
9. R8-R9.
10. Legacy init: PLAN, review, RUN. Then legacy gold: PLAN, review, RUN. GLD_1H and GLD_30M schedules stay stopped (the legacy gold notebook takes only the GLD_30M lock but writes a GLD_1H table).
11. R10, stop S4.
12. Resume schedules and the master pipeline.
13. Phase B (S5, T3).
14. S6, then `amdictdroppy`.

Node-before-legacy is preferred: legacy then inserts only keys that node rows lack. The reverse order converges to the same state (owner claim).

## 9. Transactions, idempotency, concurrency, retry and recovery, partial failure

### 9.1 Commit boundaries

| Unit | Atomic | Interrupted state | Recovery |
|---|---|---|---|
| Edge switch | 1 Delta commit (5 rows) | PRE or POST only | Rerun `amcutpy` |
| `wm_e__` delete | 1 commit | Rows present or absent | Rerun; absence = NEW_EDGE (safe) |
| Per-table DROP+CREATE | 2 operations | Table MISSING | Rerun creates (backup required) |
| ADD COLUMN | 1 commit | Present or absent | Rerun |
| Node MERGE | 1 commit per target | Previous version kept; edge not advanced | Next RUN |
| Legacy MERGE per stage | 1 commit per table | Stage committed or not (`_commit_lookup`) | Rerun; insert-only/upsert |
| PG Phase B | 1 transaction | All or nothing | Retry the transaction |

There is no cross-table transaction. Correctness relies on locks (I-1), the pin guard (I-2), and the fact that every table is either rebuildable by RECOMPUTE or backed up.

### 9.2 Idempotency

- `amcutpy` is a state machine (OLD/NEW/MISSING; PRE/POST).
- Node RECOMPUTE gives diff 0 on unchanged input.
- Legacy writes are insert-only or LEGACY_INIT-only upserts at the same pins (runbook: reuse `p_pin_json` from the last successful run).
- `amdictdroppy` and the PG backup are guarded by existence checks.

### 9.3 Concurrency

- Flows cannot start while `amcutpy` holds the locks.
- `amcutpy` refuses held locks and never takes over a lease.
- The legacy gold notebook runs only while GLD schedules are stopped.
- The master pipeline may run safely, because the dictionary node is inside the stopped ENR_15M. Pausing it only stabilises R1.

### 9.4 Retry and recovery

- V5 (EV-V5): if the dictionary node fails, the direct children entity and amenity (edges 130, 131) get no row (NOT_RUN) and rerun on the next RUN. Consumers never read a half-built dictionary, since its MERGE is one commit.
- If ENR_15M does not reach SUCCESS within the window (2 h recommended), run rollback RB-A. GLD stays stopped (I-2) and `apps` is untouched (I-8), so nothing is published meanwhile.

### 9.5 Partial failure

| Case | Effect | Action |
|---|---|---|
| `amcutpy` stops before writes | Nothing changed | Fix, rerun |
| `amcutpy` stops mid-way | Mixed table states, locks released | Do not start flows; rerun `amcutpy` |
| Entity QG (gg_type or partner duplicates, path multi) | Entity empty, children NOT_RUN | Fix the portal map (forward) or RB-A |
| Amenity `value_cols_conflict` | Amenity empty | Fix the portal; rerun ENR |
| ENR SUCCESS but R1-R3 rejected at S3 | Silver/ENR rebuilt, gold not yet | RB-A or forward fix |
| GLD info fails | Gold info keeps the added column; values old until a run | Rerun GLD_30M |
| Legacy RUN fails mid-stage | Earlier stages committed | Rerun (idempotent) |
| Phase B transaction fails | `apps` unchanged | Retry; Copy Job stays paused |
| `amdictdroppy` fails after one DROP | One dictionary dropped, its backup exists | Rerun |

## 10. Observability

- `amcutpy` prints the before snapshot and an `after` JSON (states, counts, deleted wm ids, edge rows). Saved as `evidence/results/r01_amcut.json`.
- Node `qg_json` metrics from 5.1 and 5.2. Fallback counts (D-92), NULL sector, vehicle-type arrays, out-of-sector keys and unmatched-by-source/sector values (D-48) cover §10 "Consumer".
- Runtime checks R1-R11 (section 16), saved as `evidence/results/r02..r06`.
- Lock and run state: `ctrl_log_run`, `ctrl_log_table_run` (consumer rows with `src_versions_json`).

## 11. Security

- No new credentials and no connection change.
- Dictionary text (portal data) is used only as DataFrame join values and as JSON dictionary keys inside the pure function. It is never placed into SQL or JSONPath strings.
- `amcutpy` and `amdictdroppy` use only constant identifiers.
- Backups of `gld_srv_poi_info` hold business phone and email. They stay in the same lakehouse under the same access, are never exported, and are dropped after the retention the user approves.
- PG backup tables get no extra grants.
- Evidence stores aggregates and at most 50 sample keys.

## 12. Rollout

- DEV first. The runbook (requirements in section 13) is repeated per environment.
- Phase A, Fabric (steps 5-7): recommended in the same window as Phase B (T3), to keep the Copy Job pause short.
- Phase B (step 6 `apps` part) and step 8 follow.
- Before runtime: Main records the user's confirmation S2, the Copy Job pause scope (P05, the operational question of whether the info activity can keep running), and the window.

## 13. Rollback and forward recovery

`runtime-runbook.md` must contain, per table, a backup step, a rollback and a forward recovery (`AGENTS.md` §8).

- RB-A (after Phase A, before Phase B). The pre-cutover DDL comes from commit `04a827c` `init_tables` plus `load_origin` for `gld_srv_poi_amenity`.
  1. Stop schedules.
  2. Redeploy the notebooks of commit `04a827c`.
  3. Edge UPDATE back to 63/66/78 = 1 and 130/131 = 0.
  4. Delete `wm_e__` under the four prefixes.
  5. For each recreated table: DROP, then CREATE with the pre-cutover DDL, then `INSERT INTO … SELECT <cols by name> FROM <fq>_bak_20261210`.
  6. `UPDATE gld_srv_poi_info SET business_category_code = NULL`. The column stays: dropping it would require column mapping. The old build ignores it (WARN).
  7. `gld_init_srv_poi_amenity`: same restore from backup.
  8. Forced ENR run, then GLD runs. Expect diff 0.
  9. Resume the Copy Job.
- RB-B (after Phase B, before step 8). Run RB-A, plus in PG one transaction: drop the new `apps.srv_poi_amenity`, create the old DDL (this file at `04a827c`), `INSERT … SELECT` from `apps.srv_poi_amenity_bak_20261210`, recreate dependants, `ALTER TABLE apps.srv_poi_info DROP COLUMN business_category_code`. T3 restores the old API and Copy Job.
- RB-C (after step 8). First recreate both dictionaries with the `04a827c` DDL and `INSERT … SELECT` from their backups, then RB-B or RB-A.
- Forward recovery: fix the portal map or the node or legacy code, redeploy, force-run. Never edit table rows by hand (§11).
- Backup retention: until the T3 release plus a user-chosen period. Dropping backups needs user approval.

## 14. Alternatives

| Decision | Selected | Rejected and why |
|---|---|---|
| `gld_srv_poi_info` change | ADD COLUMN | Recreate loses 37k legacy rows and their mapping. ADD is the precedent (`is_active`, cover, price) and leaves the Copy shape additive |
| Dropping entity/ENR columns | Recreate (RECOMPUTE-rebuildable, no legacy rows) | Keeping stale columns breaks §9. `DROP COLUMN` needs an irreversible column-mapping protocol upgrade |
| Gold amenity | Recreate + legacy rerun (D-19) | In-place migration still needs re-matching with the new dictionary |
| Cutover mechanics | One locked, resumable cell | Manual SQL: no lock, no preconditions, error-prone order |
| Edge dirtiness | Delete target `wm_e__` (§11) + `p_force_run` | `p_force_nodes` alone leaves stale wm rows of inactive edges and depends on operator lists |
| Copy Job during the gap | Paused; same window recommended | Running it with unknown mapping (D-04) risks a broken or garbage `apps.srv_poi_amenity` |
| Partner amenity path (AD-7) | Keep `facilities.specialty_tags` | Generalising to every field has no evidence of payload forms (P-01d covers place types only) and widens S9-approved impact |
| Legacy info code (AD-9) | User decision; A if P05 supports it | Silently inventing a rule |
| `NB_SETUP_POI_*` (AD-6) | Remove `ref_dictionary_*` parts, switch edges | Full retirement deviates from §9 wording |
| Pin hazard (I-2) | Operational gate | Changing the lib pin format is out of scope |

## 15. Implementation plan and stop points

- S0 (Main, before editing): `tests/test_gld_srv_poi_contract.py` is outside `scope.files`. Its `test_build_columns_match_ddl` pins `NB_GLD_SRV_POI_INFO` `OUT_COLS` against historical `oldpricepy`, so it fails once `business_category_code` is added. Add it to scope (`task-state.yaml`), then validate. If the full suite reveals other out-of-scope failures, stop and add them the same way. Never weaken them.
- Edits in the order of the brief's edit list, then local tests (section 16), then reviews.
- Runtime: S1 notebooks reviewed; S2 user confirms the Copy Job pause scope and window (P05); S3 R1-R7 approval (includes the partner place-type measurement owed by S9 "Duyệt"); S4a AD-9 decision; S4 R8-R10 approval; S5 T3 ready (P02 A, C; B-1..B-3); S6 approval to drop dictionaries.
- P05 (read-only, DEV gold endpoint) for AD-9: distinct legacy `business_sector` values in `gld_srv_poi_info WHERE load_origin='LEGACY_INIT'` against distinct `business_sector_code` of the dictionary; match rate of `lower(trim(business_category))` against `enum_label` (`en`, `vi`, `is_category = true`).

## 16. Verification

### Local (pytest)

The full suite must pass: `python -m pytest tests -q`.

New or rewritten tests:

- `test_poi_entity_contract.py`:
  - `test_entity_reads_slv_ref_dictionary_only`
  - `test_place_type_value_cases`: direct path, `classification`, array first, empty array, non-string, invalid and NULL JSON, exact text.
  - `test_entity_sector_label_min_before_join`
  - `test_entity_no_estimate_or_category_group`
  - `test_entity_fallback_rules`: AST or string checks of the coalesce order.
  - `test_setup_entity_edges_switched`
  - Rewrite or remove the seed tests that read `a1setupseed`, `dictseedpy` and `nonenrpy`.
- `test_poi_amenity_contract.py`:
  - `test_amenity_spec_new_key`
  - `test_amenity_no_pinned_match_sets`
  - `test_amenity_dict_is_category_false`
  - `test_amenity_partner_specialty_tags_group`
  - `test_aggregate_conflicts_cases`
  - `test_setup_amenity_ddl_and_edges`
  - Delete the seed-content tests of the removed `c1setupseed`.
- `test_enr_poi_contract.py`:
  - Update `test_info_spec_inputs_match_active_edges` and `test_gold_ddl_matches_mapping`.
  - Add `test_enr_drops_estimates_and_service_flag` and `test_enr_business_category_code_after_business_category`.
- `test_poi_media_amenity_contract.py`: `test_node_specs` (new pk) and `test_build_columns_match_ddl` (amenity against `amcutpy` `TABLE_COLS` instead of `amenddlpy`). Rewrite `test_amenity_untouched` as `test_amenity_cutover_edges`.
- `test_srv_poi_serving_contract.py`:
  - `test_gold_and_pg_columns_and_types_match` (unchanged, must pass).
  - `test_entities_match_gold_columns_types_and_keys` gets `T3_PENDING`, which expires itself. For `srv_poi_amenity` it asserts the Java entity still equals the pre-cutover column set and pk. For `srv_poi_info` it excludes only `business_category_code` and asserts Java lacks it. Either assertion fails once T3 changes Java, which forces T3 to remove the entry.
  - Replace `test_amenity_en_order_across_layers` with `test_amenity_enum_label_order_across_layers` (gold spec, `amcutpy`, PG; no Java).
- `test_initial_ddl_contract.py`:
  - `test_no_ref_dictionary_specs_or_seed`: 28 specs, no seed cells.
  - `test_cutover_edge_state_in_seed`
  - `test_amcut_cell_contract`: lock order and NULL-only acquire; "Dừng trước khi ghi" before the first write; backup before DROP; `substr` and no `LIKE`; DROP limited to the listed tables; `finally` release.
  - `test_amcut_specs_equal_init_tables`
  - `test_amdictdrop_cell_contract`
  - Update `test_ref_seed_blocks_identical` and `test_enr_initial_edge_state`.
- `test_gld_init_legacy_poi_sandbox_contract.py`: existing tests pass with the new specs (`test_init_serving_cols_match_initial_ddl`, `test_init_keys_match_map_writes`, `test_init_no_destructive_or_ctrl_sql`).
- `test_legacy_gold_poi_init_contract.py`: rewrite `test_amenity_enum_values_and_dictionary_join` (three methods, `is_category = false`, `deleted_at IS NULL`) and `test_init_amenity_label_drop_full_key` (new key).
- `test_pm_master_ingest_contract.py`: update `test_pm_edges_match_seed_shape`: `pmedgepy` keeps 0, `init_seed_ctrl` has 1. `test_dict_d35_only_here` is unchanged.
- `test_gld_srv_poi_contract.py` (after S0): `test_build_columns_match_ddl` takes the info columns from `amcutpy`/`init_tables`. `test_partner_without_destination_branch` is unchanged and passes with `ESTIMATE_COLS = ()`.
- Cross-cutting test in `test_initial_ddl_contract.py`: `test_no_consumer_reads_old_dictionaries` (regex in I-9 over the four consumer and two legacy notebooks).

### Runtime checks (DEV; queries in the runbook; aggregates only)

- R1, google place type. Backup against new entity, `deleted_at IS NULL`. Old side: `business_category = 'other'`. New side: `business_category_code <=> business_sector` (fallback). Expect old_other→match = 534 and old_real→fallback = 97 when `slv_3p_poi` and the dictionary versions equal the S9 run. Otherwise report the deltas with the versions read.
- R2, partner place type (first measurement): counts matched / fallback / NULL sector, by sector. Top 50 unmatched `primary_type` values. `partner_vehicle_types_multi` and `partner_key_outside_sector`.
- R3, amenity POI coverage against backup. Every POI that lost all rows must be explained by: sector moved to `other` (D-92/D-87; the 97 R1 POIs lose sector-filtered amenities, which is new impact and needs user review), only free partner labels (D-32), or only unmapped google keys (D-87). Unexplained = 0, or reviewed.
- R4: rows per (`poi_id`, `enum_group_code`, `enum_code`) = the dictionary `lang` count of that value. Mismatches = 0.
- R5: no amenity row whose (`enum_group_code`, `enum_code`) exists with `is_category = true`.
- R6: amenity `business_sector` = entity `business_sector`. Mismatches = 0.
- R7: ENR count = entity count, and `business_category_code` matches the entity 1-1.
- R8: in `gld_srv_poi_info`, node rows (`load_origin IS NULL`) match the entity on `business_category`/`business_category_code`. Legacy rows follow AD-9.
- R9: `gld_srv_poi_amenity` node rows EXCEPT `slv_poi_amenity` live rows = 0, both ways.
- R10: legacy summaries: `dup_key_n = 0`, `label_drop_n` reported, `LEGACY_INIT` amenity rows > 0, no key collision with node rows.
- R11 (Phase B): `apps` `n` and `deleted_n` equal gold for both tables after one Copy cycle.
- V5 observation: if any dictionary failure happens during the window, record that neither consumer has a row in that exec.

## 17. Risks

- The 97 google POIs moving to fallback lose sector-filtered amenities (D-69). r04 did not show this. It is reviewed at S3; the remedy is portal maps (D-87).
- `last_output_versions` without a table id (I-2) remains a latent library hazard after this task. Recommend a backlog item.
- The Copy Job pause stales `apps`. Minimise the gap (AD-5).

## Appendix A1: `place_type_value` (`b1entityjson`)

```python
CLASSIFICATION = "classification"  # D-94: hằng định dạng duy nhất


def place_type_value(text, category_group_code, enum_group_code):
    """Giá trị place type partner: <cg>.<eg>, không có thì <cg>.classification.<eg> (D-80, D-94).
    Chuỗi giữ đúng chữ (D-84). Mảng lấy phần tử đầu (D-85).
    Output: (value | None, status, độ dài mảng | 1 | 0)."""
    if text is None:
        return None, JSON_NULL, 0
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None, JSON_INVALID, 0
    if not isinstance(doc, dict) or not category_group_code or not enum_group_code:
        return None, JSON_NO_VALUE, 0
    group = doc.get(category_group_code)
    if not isinstance(group, dict):
        return None, JSON_NO_VALUE, 0
    value = group.get(enum_group_code)
    nested = group.get(CLASSIFICATION)
    if value is None and isinstance(nested, dict):
        value = nested.get(enum_group_code)
    if value is None:
        return None, JSON_NO_VALUE, 0
    if isinstance(value, list):
        first = value[0] if value else None
        return (first, JSON_OK, len(value)) if isinstance(first, str) else (None, JSON_NOT_STRING, len(value))
    return (value, JSON_OK, 1) if isinstance(value, str) else (None, JSON_NOT_STRING, 0)
```

## Appendix A2: entity lookup (`b1entitybuild`, changed parts)

```python
CATEGORY_COLS = ("business_sector", "business_category", "business_category_code")
ESTIMATE_COLS = ()  # D-50: bỏ cột ước tính; giữ tên để OUT_COLS giữ cấu trúc
DICT_COLS = ("source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang", "is_category",
             "business_sector_code", "business_sector", "category_group_code", "enum_label")
OUT_COLS = POI_COLS + CONTACT_COLS + ADDRESS_COLS + CATEGORY_COLS + ESTIMATE_COLS + HOURS_COLS + DETAIL_COLS
place_type_of = F.udf(place_type_value, "struct<value:string,status:string,n:int>")


def _dictionary(ctx):
    d = ctx.input("dict")
    missing = [c for c in DICT_COLS if c not in d.columns]
    if missing:
        raise ConfigError(f"slv_ref_dictionary_amenities thiếu cột {missing}")
    d = d.select(*DICT_COLS)
    cat_en = d.where(F.col("is_category") & (F.col("lang") == "en"))
    # D-97: một nhãn mỗi (business_sector_code, 'en'), mọi dòng live cả hai is_category; gộp trước join.
    sector_en = (d.where(F.col("lang") == "en").groupBy(F.col("business_sector_code").alias("business_sector"))
                 .agg(F.min("business_sector").alias("_sector_label")))
    return cat_en, F.broadcast(sector_en)


def _google(ctx, poi, cat_en, sector_en):
    g = (cat_en.where((F.col("source_name") == GOOGLE) & (F.col("map_type") == "gg_type"))
         .select(F.lower(F.trim("enum_map_value")).alias("_k"),
                 F.struct(F.col("business_sector_code").alias("business_sector"),
                          F.col("enum_code").alias("business_category_code"),
                          F.col("enum_label").alias("business_category")).alias("_cat"))
         .distinct())
    dup = g.groupBy("_k").count().where("count > 1").count()
    if dup:
        raise QualityGateError(f"slv_ref_dictionary_amenities: {dup} gg_type place type khớp > 1 giá trị")
    g = F.broadcast(g)
    # by_primary, by_types, addr, contact, hours, metrics: giữ như hiện hành.
    ...
    def pick(c):
        return F.when(F.col("_p").isNotNull(), F.col(f"_p.{c}")).when(F.col("_m").isNotNull(), F.col(f"_m.{c}"))
    out = out.withColumn("business_sector", F.coalesce(pick("business_sector"), F.lit(OTHER))).join(
        sector_en, "business_sector", "left")
    return out.select(*POI_COLS, *CONTACT_COLS, *ADDRESS_COLS, "business_sector",
                      F.coalesce(pick("business_category"), F.col("_sector_label"), F.lit(OTHER)).alias("business_category"),
                      F.coalesce(pick("business_category_code"), F.col("business_sector")).alias("business_category_code"),
                      *HOURS_COLS, "phone", F.lit(None).cast("string").alias("email"),
                      F.lit(None).cast("string").alias("holiday_exceptions"))


def _partner_place(base, cat_en, sector_en):
    pn = cat_en.where((F.col("source_name") == PARTNER) & (F.col("map_type") == "enum"))
    paths = pn.select(F.col("business_sector_code").alias("business_sector"),
                      "category_group_code", "enum_group_code").distinct()
    multi = paths.groupBy("business_sector").count().where("count > 1").count()
    if multi:
        raise QualityGateError(f"slv_ref_dictionary_amenities: {multi} ngành có > 1 đường dẫn place type partner")
    pmap = pn.select(F.col("business_sector_code").alias("business_sector"),
                     F.col("enum_map_value").alias("primary_type"),
                     F.struct(F.col("enum_code").alias("business_category_code"),
                              F.col("enum_label").alias("business_category")).alias("_pc")).distinct()
    if pmap.groupBy("business_sector", "primary_type").count().where("count > 1").count():
        raise QualityGateError("slv_ref_dictionary_amenities: giá trị place type partner khớp > 1 mã")
    return (base.join(F.broadcast(paths), "business_sector", "left")
            .withColumn("_pt", place_type_of(F.col("_am"), F.col("category_group_code"), F.col("enum_group_code")))
            .withColumn("primary_type", F.col("_pt.value"))
            .join(F.broadcast(pmap), ["business_sector", "primary_type"], "left")
            .join(sector_en, "business_sector", "left"))
# cols: "business_category_code": coalesce(_pc.business_category_code, business_sector)
#       "business_category": coalesce(_pc.business_category, _sector_label, business_sector)
```

In `build`, the `sgm → google` mapping and the line `google = _google(ctx, src.where(F.lower(F.trim("source_name")) == GOOGLE).select(*POI_COLS), cat_en, sector_en)` keep their current order (I-10).

## Appendix B: amenity build (`d1amenbuild`, core)

```python
KEY = ("poi_id", "enum_group_code", "enum_code", "lang")
OUT_COLS = ("poi_id", "business_sector", "enum_group_code", "enum_code", "lang", "amenity_group", "enum_label")
DICT_COLS = ("source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang", "is_category",
             "business_sector_code", "amenity_group", "enum_label")
GG_MAP_TYPES = ("gg_bool", "gg_type")
PARTNER_GROUP = "specialty_tags"  # D-11: chỉ đọc $.facilities.specialty_tags


def _values(d, source, map_types, group=None):
    v = d.where(~F.col("is_category") & (F.col("source_name") == source) & F.col("map_type").isin(*map_types))
    if group:
        v = v.where(F.col("enum_group_code") == group)
    return v.select("map_type", "enum_map_value", F.col("business_sector_code").alias("business_sector"),
                    "enum_group_code", "enum_code", "lang", "amenity_group", "enum_label")


def build(ctx):
    d = ctx.input("dict")
    missing = [c for c in DICT_COLS if c not in d.columns]
    if missing:
        raise ConfigError(f"slv_ref_dictionary_amenities thiếu cột {missing}")
    src = ctx.input("amenity").select("poi_id", "source_flags_json")
    top = src.select("poi_id", F.explode(F.from_json("source_flags_json", "map<string,string>")).alias("_top", "_obj"))
    flags = (top.select("poi_id", F.explode(F.from_json("_obj", "map<string,string>")).alias("_leaf", "_v"))
             .where(F.col("_v") == "true")
             .select("poi_id", F.lit("gg_bool").alias("map_type"), F.col("_leaf").alias("enum_map_value")))
    ent = ctx.input("entity").where(F.lower(F.trim("source_name")) == GOOGLE).select("poi_id", "business_sector", "types_json")
    types = ent.select("poi_id", F.lit("gg_type").alias("map_type"),
                       F.explode(F.from_json("types_json", "array<string>")).alias("enum_map_value"))
    gfacts = flags.unionByName(types).dropDuplicates().join(ent.select("poi_id", "business_sector"), "poi_id")
    pfacts, pm = _partner_facts(ctx)  # (poi_id, business_sector, map_type='enum', enum_map_value=trim(tag)); metrics
    on = ["map_type", "enum_map_value", "business_sector"]
    hits = (gfacts.join(F.broadcast(_values(d, GOOGLE, GG_MAP_TYPES)), on)
            .unionByName(pfacts.join(F.broadcast(_values(d, PARTNER, ("enum",), PARTNER_GROUP)), on)))
    unmatched = (gfacts.withColumn("_src", F.lit(GOOGLE)).unionByName(pfacts.withColumn("_src", F.lit(PARTNER)))
                 .join(hits.select(*on).distinct(), on, "left_anti")
                 .groupBy("_src", "business_sector").count().orderBy(F.desc("count")).limit(50).collect())
    out = (hits.groupBy(*KEY).agg(F.min("business_sector").alias("business_sector"),
                                  F.min("amenity_group").alias("amenity_group"),
                                  F.min("enum_label").alias("enum_label"),
                                  F.countDistinct("business_sector", "amenity_group", "enum_label").alias("_n"))
           .persist())
    ctx.cached.append(out)
    conflict = out.where("_n > 1").count()
    if conflict:
        raise QualityGateError(f"slv_poi_amenity: value_cols_conflict {conflict} khóa")
    ctx.metrics.update(unmatched_by_source_sector={f"{r['_src']}|{r['business_sector']}": r["count"] for r in unmatched}, **pm)
    ctx.warn("unmatched_values", sum(r["count"] for r in unmatched))
    return out.select(*OUT_COLS)
```

## Appendix C: legacy amenity stage (both legacy notebooks)

```python
dictionary = (spark.table(DICT_FQ).where(F.col("deleted_at").isNull() & ~F.col("is_category"))
              .select("source_name", "map_type", "enum_group_code", "enum_code", "lang", "business_sector_code",
                      "amenity_group", "enum_label",
                      F.lower(F.trim("business_sector_code")).alias("_sector"),
                      F.lower(F.trim("enum_map_value")).alias("_raw"),
                      F.lower(F.trim("enum_label")).alias("_label")))
tok, path = F.col("e._token"), F.col("e._path")
raw = (tok != F.lit("true")) & (F.col("d.map_type") != F.lit("gg_bool")) & (tok == F.col("d._raw"))
label = (tok != F.lit("true")) & F.col("d.lang").isin("en", "vi") & (tok == F.col("d._label"))
flag = (tok == F.lit("true")) & (F.col("d.map_type") == F.lit("gg_bool")) & (
    F.element_at(F.split(path, "\\."), -1) == F.col("d._raw"))
hit = (enums.alias("e").join(dictionary.alias("d"),
           (F.col("e.source_name") == F.col("d.source_name"))
           & (F.lower(F.trim(F.col("e.business_sector"))) == F.col("d._sector")) & (raw | label | flag), "inner")
       .select(F.col("e.poi_id").alias("poi_id"), F.col("d.business_sector_code").alias("_sc"),
               F.col("d.enum_group_code").alias("enum_group_code"), F.col("d.enum_code").alias("enum_code"))
       .distinct())
values = dictionary.select(F.col("business_sector_code").alias("_sc"), "enum_group_code", "enum_code", "lang",
                           F.col("business_sector_code").alias("business_sector"), "amenity_group", "enum_label").distinct()
am_key = ["poi_id", "enum_group_code", "enum_code", "lang"]
rows = hit.join(values, ["_sc", "enum_group_code", "enum_code"]).drop("_sc")
rows = rows.withColumn("_labels_n", F.size(F.collect_set(
    F.struct("business_sector", "amenity_group", "enum_label")).over(Window.partitionBy(*am_key))))
am_src = rows.where(F.col("_labels_n") == 1).drop("_labels_n").dropDuplicates()
# summary: enum_n, candidates, label_drop_n (khóa am_key có _labels_n > 1), dup_key_n; ghi:
# write_insert_only(AMENITY_FQ, to_target(am_src, AMENITY_FQ, batch_ts),
#                   ("poi_id", "enum_group_code", "enum_code", "lang"), "amenity", "amenity", True)
```

## Appendix D: `amcutpy` (reference; Main completes `TABLE_COLS` from `init_tables`)

```python
# [THÊM 10/12] 20261210-amenity-consumer-cutover: cutover bước 6 (amenity_design.md mục 11). Chạy lại được.
import json
import uuid

CFG = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config"
WM = "lh_vv_ctrl.dbo.ctrl_mng_watermark"
ENR = "PL_VV_TRANS_SLV_TO_ENR_15M"
FLOWS = (ENR, "PL_VV_TRANS_SLV_TO_GLD_30M", "PL_VV_TRANS_SLV_TO_GLD_1H")  # thứ tự lấy khoá cố định
LEASE_MINUTES = 90
LOCK = "amcut-" + uuid.uuid4().hex
BAK = "_bak_20261210"
PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true'"
DICT_FQ = "lh_vv_silver.dbo.slv_ref_dictionary_amenities"
EDGE_SWITCH = (  # (src_tbl, trg_tbl, trước, sau)
    ("ref_dictionary_amenities", "slv_poi_amenity", 1, 0),
    ("ref_dictionary_place_type", "slv_poi_entity_non_enrich", 1, 0),
    ("slv_poi_amenity", "gld_enr_poi_info", 1, 0),
    ("slv_ref_dictionary_amenities", "slv_poi_entity_non_enrich", 0, 1),
    ("slv_ref_dictionary_amenities", "slv_poi_amenity", 0, 1),
)
WM_TARGETS = ("slv_poi_entity_non_enrich", "slv_poi_amenity", "gld_enr_poi_info", "gld_srv_poi_amenity")
TABLE_COLS = {  # = NB_SETUP_INITIAL_DDL init_tables; gld_srv_poi_amenity thêm load_origin cuối
    "lh_vv_silver.dbo.slv_poi_entity_non_enrich": [...],
    "lh_vv_silver.dbo.slv_poi_amenity": [...],
    "lh_vv_gold.enr.gld_enr_poi_info": [...],
    "lh_vv_gold.dbo.gld_srv_poi_amenity": [...] + [("load_origin", "STRING")],
}
OLD_NAMES = {...}  # tên cột trước cutover theo P03 (2a, 3a) và P04, mỗi bảng ở TABLE_COLS và DROP_ONLY
ADD_COLS = {"lh_vv_gold.dbo.gld_srv_poi_info": ("business_category_code", "STRING"),
            "lh_vv_gold.dbo.gld_init_srv_poi_info": ("business_category_code", "STRING")}
DROP_ONLY = ("lh_vv_gold.dbo.gld_init_srv_poi_amenity",)


def _create_sql(fq, cols):
    body = ",\n    ".join(f"`{n}` {t}" for n, t in cols)
    return f"CREATE TABLE IF NOT EXISTS {fq} (\n    {body}\n) USING DELTA\nTBLPROPERTIES ({PROPS})"


def _names(fq):
    return {f.name.lower() for f in spark.table(fq).schema.fields}


def _state(fq, new_names):
    if not spark.catalog.tableExists(fq):
        return "MISSING"
    have = _names(fq)
    if have == {n.lower() for n in new_names}:
        return "NEW"
    return "OLD" if have == {n.lower() for n in OLD_NAMES[fq]} else "DRIFT"


def _acquire(pl):
    wid = f"wm_flow__{pl}"
    prev = spark.sql(f"SELECT status FROM {WM} WHERE watermark_id = '{wid}'").first()
    spark.sql(f"UPDATE {WM} SET lock_exec_id = '{LOCK}', lock_at = current_timestamp(), updated_at = current_timestamp() "
              f"WHERE watermark_id = '{wid}' AND lock_exec_id IS NULL")
    owner = spark.sql(f"SELECT lock_exec_id FROM {WM} WHERE watermark_id = '{wid}'").first()
    if not owner or owner["lock_exec_id"] != LOCK:
        raise RuntimeError(f"{pl} đang giữ khoá ({None if owner is None else owner['lock_exec_id']}): chờ flow xong")
    return prev["status"] if prev else None


def _refresh():
    spark.sql(f"UPDATE {WM} SET lock_at = current_timestamp() WHERE lock_exec_id = '{LOCK}'")
    n = spark.sql(f"SELECT count(*) AS n FROM {WM} WHERE lock_exec_id = '{LOCK}'").first()["n"]
    if n != len(FLOWS):
        raise RuntimeError("mất khoá trước khi ghi")


def _edges():
    pairs = " OR ".join(f"(src_tbl = '{s}' AND trg_tbl = '{t}')" for s, t, _b, _a in EDGE_SWITCH)
    rows = spark.sql(f"SELECT src_tbl, trg_tbl, max(is_active) AS a, min(is_active) AS b, count(*) AS n FROM {CFG} "
                     f"WHERE pl_name = '{ENR}' AND ({pairs}) GROUP BY src_tbl, trg_tbl").collect()
    got = {(r["src_tbl"], r["trg_tbl"]): (r["a"], r["n"]) for r in rows if r["a"] == r["b"]}
    if all(got.get((s, t)) == (b, 1) for s, t, b, _a in EDGE_SWITCH):
        return "PRE", pairs
    if all(got.get((s, t)) == (a, 1) for s, t, _b, a in EDGE_SWITCH):
        return "POST", pairs
    return None, pairs

# Luồng chính (try / finally), theo mục 5.8:
#  held = {pl: _acquire(pl) for pl in FLOWS}  (lỗi ở khoá sau -> nhả các khoá đã giữ)
#  issues: từ điển có dòng live is_category true và false; _edges() khác None; _state mỗi bảng; MISSING cần BAK;
#          OLD có BAK thì count bằng nhau; ADD_COLS đúng kiểu nếu đã có; DROP_ONLY không DRIFT
#  if issues: raise RuntimeError("Dừng trước khi ghi: " + "; ".join(issues))
#  print(json.dumps(before, default=str))   # cạnh, dòng wm_e__ theo 4 tiền tố, trạng thái, số dòng
#  _refresh(); CTAS f"CREATE TABLE {fq}{BAK} AS SELECT * FROM {fq}" cho bảng OLD và bảng ADD_COLS chưa có BAK; so count
#  if phase == "PRE": _refresh(); UPDATE {CFG} SET is_active = CASE WHEN src_tbl = 'slv_ref_dictionary_amenities'
#                     THEN 1 ELSE 0 END WHERE pl_name = '{ENR}' AND ({pairs}); _edges() phải là POST
#  _refresh(); DELETE FROM {WM} WHERE substr(watermark_id, 1, len(p)) = p (OR theo p = f"wm_e__{t}__" của WM_TARGETS)
#  mỗi fq của TABLE_COLS: _refresh(); OLD -> DROP TABLE fq; OLD | MISSING -> spark.sql(_create_sql(fq, cols))
#  ADD_COLS: bảng có và thiếu cột -> ALTER TABLE fq ADD COLUMNS (`business_category_code` STRING); bảng không có -> ghi log
#  DROP_ONLY: OLD -> DROP TABLE (NB_SETUP_GLD_INIT_DDL p_apply=true tạo lại)
#  hậu kiểm: mọi TABLE_COLS là NEW, cạnh POST, 0 dòng wm theo tiền tố, cột đã thêm; print(json.dumps(after))
#  finally: UPDATE {WM} SET lock_exec_id = NULL, lock_at = NULL, status = <trạng thái cũ>, updated_at = current_timestamp()
#           WHERE watermark_id = 'wm_flow__<pl>' AND lock_exec_id = '{LOCK}' cho từng pl đã giữ
```

## Appendix E: `amdictdroppy` (reference outline)

```python
# [THÊM 10/12] 20261210-amenity-consumer-cutover: cutover bước 8. Chỉ chạy sau duyệt S6.
OLD_DICTS = ("lh_vv_silver.dbo.ref_dictionary_amenities", "lh_vv_silver.dbo.ref_dictionary_place_type")
OLD_NAMES_T = ("ref_dictionary_amenities", "ref_dictionary_place_type")
CONSUMERS = ("slv_poi_entity_non_enrich", "slv_poi_amenity")
# 1. Khoá wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M (chỉ khi NULL), như _acquire của amcutpy.
# 2. Điều kiện, trước mọi lệnh ghi:
#    - EDGE_SWITCH (chép từ amcutpy) ở POST.
#    - count(*) FROM CFG WHERE is_active = 1 AND (src_tbl IN OLD_NAMES_T OR trg_tbl IN OLD_NAMES_T) = 0.
#    - Dòng SUCCESS mới nhất trong ctrl_log_table_run của mỗi CONSUMERS: src_versions_json chứa
#      'slv_ref_dictionary_amenities' và không chứa tên cũ (regex (?<!slv_)ref_dictionary_).
#    - Mỗi bảng: có -> BAK (nếu có) cùng count; không có -> BAK phải có.
# 3. Bảng có, chưa có BAK: CTAS BAK, so count.
# 4. DROP TABLE IF EXISTS mỗi bảng; hậu kiểm: bảng không còn, BAK còn; in JSON; nhả khoá ở finally.
```

FILE: sql/postgres/gld_srv_serve.pg.sql
-- PostgreSQL DDL cho 6 bảng gold serving, schema apps. Bảng thứ sáu là bản copy serving của lh_vv_gold.dbo.gld_poi_legacy_id_map (NB_CREATE_DDL cell legacyidpy MAP_COLS: legacy_poi_id, lang, legacy_ingestion_source, source_id, source_name, poi_id, poi_id_status). lang là ngôn ngữ của legacy_poi_id. Task 20261029-pg-ddl-gld-srv-serve.
-- Nguồn cột: lh_vv_gold.dbo.gld_srv_poi_* (NB_SETUP_INITIAL_DDL cell init_tables, NB_CREATE_DDL).
-- Ngoại lệ (20261116-srv-poi-info-is-active D-3): ingestion_ts chỉ có ở PostgreSQL, trên mọi bảng apps, ngay sau deleted_at. Gold không có cột này; repo không có job ghi.
-- Khóa chính theo NodeSpec.pk của notebook NB_GLD_SRV_POI_* tương ứng. Ngoại lệ: khóa apps.srv_poi_legacy_id_map lấy từ MERGE key lgpmain, không từ NodeSpec.
-- Ánh xạ kiểu Fabric -> PostgreSQL (decision.md D-TYPE, D-BIGINT):
--   STRING       -> text
--   BOOLEAN      -> boolean
--   INT          -> integer
--   BIGINT       -> int8
--   DOUBLE       -> double precision
--   DECIMAL(p,s) -> numeric(p,s)
--   TIMESTAMP    -> timestamp without time zone
--   Kiểu khác    -> MISSING
-- NOT NULL chỉ ở cột gold NOT NULL; đó đều là cột khóa chính, trừ poi_id_status của apps.srv_poi_legacy_id_map (NOT NULL nhưng không phải khóa chính).
-- apps.srv_poi_review không có cột lang (decision.md D-LANG). Gold gld_srv_poi_review vẫn giữ lang.
-- Schema apps phải có sẵn. File không tạo schema, index, view hay quyền.
-- Chạy: psql -v ON_ERROR_STOP=1 -f <file>. Chạy lại sẽ lỗi "already exists" và rollback, không đổi gì.
-- DB đã có apps.srv_poi_info trước 20261108-gld-srv-poi-info-cover: chạy tay ALTER TABLE apps.srv_poi_info ADD COLUMN cover_id text, ADD COLUMN cover_blob_url text;
-- DB đã có bảng trước 20261112-poi-destination-name-api: chạy tay BEGIN; ALTER TABLE apps.srv_poi_info ADD COLUMN destination_name text; ALTER TABLE apps.srv_poi_review ADD COLUMN source_name text; COMMIT;
-- DB đã có bảng trước 20261116-enr-lang-destination-from-bronze: chạy tay ALTER TABLE apps.srv_poi_multi_lang RENAME COLUMN cost_vnd TO cost; (runbook B5.2).
--   ALTER TABLE apps.srv_poi_info ADD COLUMN is_active boolean;
--   ALTER TABLE apps.<srv_poi_info | srv_poi_multi_lang | srv_poi_amenity | srv_poi_media_gallery | srv_poi_review> ADD COLUMN ingestion_ts timestamp without time zone;
-- DB đã có bảng trước 20261125-legacy-init-destination-and-poi-name: chạy tay ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN poi_name text;
-- DB đã có bảng trước 20261125-practical-info-query-legacy-poi-id: chạy tay đúng khối CREATE TABLE apps.srv_poi_legacy_id_map.
-- DB đã có apps.srv_poi_legacy_id_map trước 20261201-practical-info-echo-input-id và thiếu lang: chạy tay
--   ALTER TABLE apps.srv_poi_legacy_id_map ADD COLUMN lang text, ADD COLUMN legacy_ingestion_source text, ADD COLUMN source_id text, ADD COLUMN source_name text;
--   ADD COLUMN đặt cột ở cuối bảng: thứ tự vật lý khác CREATE TABLE dưới đây. Nạp dữ liệu phải theo tên cột.
-- DB đã có bảng trước 20261210-amenity-consumer-cutover: chỉ chạy trong cửa sổ phát hành API của task poi-amenity-api-enum-fields, theo runtime-runbook.md của task cutover, sau khi có cấu hình Copy Job và danh sách đối tượng phụ thuộc (P02 A, C). Một transaction:
--   ALTER TABLE apps.srv_poi_info ADD COLUMN business_category_code text;
--   apps.srv_poi_amenity đổi khóa (poi_id, enum_group_code, enum_code, lang): sao lưu bảng trước, DROP đối tượng phụ thuộc, DROP TABLE apps.srv_poi_amenity, chạy đúng khối CREATE TABLE apps.srv_poi_amenity dưới đây, tạo lại đối tượng phụ thuộc.

BEGIN;

CREATE TABLE apps.srv_poi_info (
    poi_id text NOT NULL,
    poi_name text,
    source_name text,
    business_sector text,
    business_category text,
    subcategory_tags text,
    destination_id text,
    destination_name text,
    full_address text,
    street text,
    ward text,
    district text,
    city text,
    country_code text,
    postal_code text,
    lat double precision,
    lng double precision,
    phone text,
    email text,
    website_url text,
    operating_status text,
    is_verified boolean,
    is_recommended boolean,
    is_bookable boolean,
    is_active boolean,
    operating_hours text,
    holiday_exceptions text,
    rating_overall numeric(4, 2),
    rating_count integer,
    review_count integer,
    cover_id text,
    cover_blob_url text,
    business_category_code text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id)
);

CREATE TABLE apps.srv_poi_multi_lang (
    poi_id text NOT NULL,
    lang text NOT NULL,
    poi_name text,
    source_name text,
    time_to_spend text,
    best_time text,
    cost text,
    description text,
    experience text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id, lang)
);

CREATE TABLE apps.srv_poi_amenity (
    poi_id text NOT NULL,
    business_sector text,
    enum_group_code text NOT NULL,
    enum_code text NOT NULL,
    lang text NOT NULL,
    amenity_group text,
    enum_label text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id, enum_group_code, enum_code, lang)
);

CREATE TABLE apps.srv_poi_media_gallery (
    media_id text NOT NULL,
    poi_id text NOT NULL,
    source_name text,
    photo_api_uri text,
    display_order integer,
    width_px integer,
    height_px integer,
    photographer text,
    blob_url text,
    thumbnail_url text,
    is_cover boolean,
    is_active boolean,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (media_id, poi_id)
);

CREATE TABLE apps.srv_poi_review (
    review_id text NOT NULL,
    poi_id text,
    rating_overall numeric(4, 2),
    rating_count int8,
    title text,
    review_text text,
    rating numeric(4, 2),
    review_date text,
    author_name text,
    source_name text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (review_id)
);

CREATE TABLE apps.srv_poi_legacy_id_map (
    legacy_poi_id text NOT NULL,
    lang text,
    legacy_ingestion_source text,
    source_id text,
    source_name text,
    poi_id text,
    poi_id_status text NOT NULL,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (legacy_poi_id)
);

COMMIT;
END_FILE
