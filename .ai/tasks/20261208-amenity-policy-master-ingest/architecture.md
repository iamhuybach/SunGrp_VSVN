RESULT: PASS

## Main brief

### Decision
Round-1 design stands. Round 2 adds the portal DDL that D-98 gives to Team Data, in `sql/postgres/portal_master_ddl.pg.sql`. It is one transaction with a preflight and a post-verify, and its only schema literal is one `SET LOCAL search_path` line. It contains no grants: they live in a runbook template that has no DELETE grant.
The hash expression is `md5(a || '|' || … )::uuid::text`. `concat_ws` is not immutable, so PostgreSQL rejects it in a generated column.
Recommendations for the user at S1: D-99 `public` if P06 is clean, D-100 generated, D-101 `BEFORE INSERT OR UPDATE` trigger.
Fix the current `pmddlpy`: it calls the undefined `p_apply`/`to_bool` (NameError) and has no preflight.

### Invariants Main must preserve
- Three column lists agree on names and order: portal DDL, the Copy `cols` per table, and `brz_pm_*`/`slv_pm_*` minus the 3 STRING technical columns (I12).
- The schema literal is identical in the DDL `search_path` line, the seed `search_path` line, and the pipeline `v_portal_schema` default. It matches `^[a-z_][a-z0-9_]{0,62}$` (I13).
- Portal SQL files: one BEGIN/COMMIT; no DROP, GRANT, ALTER, CREATE SCHEMA, role names, or secrets. A rerun raises in the preflight and changes nothing.
- The hash formula is byte-equal to `uuid_md5` format (lowercase 8-4-4-4-12). The seed proves it with `formula_parity` and `python_parity`.
- `brz_pm_*`/`slv_pm_*` are nullable, OBS-COPY-1 types, no TBLPROPERTIES. The dictionary has NOT NULL business columns.
- No ctrl row for the master pipeline. Watermark = L1 `MAX(updated_at)` − 10 min. `p_tables` is never interpolated.
- The full gate runs before the `is_active` filter. The D-35 set appears only in the dictionary notebook.
- Exactly 4 new edges (2 active, 2 inactive). No existing edge, consumer, gold, `apps`, or `NB_LIB` change.
- No portal hard delete: the backend role gets SELECT, INSERT, UPDATE only.
- Design-lock D-01..D-97 untouched. Doc edits are limited to the full doc §5.8.

### Edit list
| # | file | anchor | change | done-when |
|---|---|---|---|---|
| 1 | `sql/postgres/portal_master_ddl.pg.sql` (new) | whole file | Full doc §5.7.2 with `<D-99>` filled in and the S1 variants applied | `test_portal_ddl_contract` green; r00 committed |
| 2 | `scripts/portal_master_seed/gen_portal_master_seed.py` | whole file | §5.6: required `--schema` and `--hash-mode`; `search_path`; `LOCK … EXCLUSIVE`; never write `created_at`/`updated_at`/`enum_map_id`; `python_parity` and `formula_parity` checks | seed tests green |
| 3 | `sql/postgres/portal_master_seed.pg.sql` | generated | Regenerate after S1 | r01 committed |
| 4 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` | `init_tables`, `init_seed_ctrl`, `init_plan` | Done; verify 30 specs, 105 rows | tests green |
| 5 | `notebooks/NB_CREATE_DDL.ipynb` | `pmddlpy` | Rewrite per §5.2: `TABLE_COLS`, `_want`/`_schema`, preflight raise, `CREATE TABLE IF NOT EXISTS`, post-verify; remove `p_apply`/`to_bool` | `test_pmddlpy_self_contained` green |
| 6 | `notebooks/NB_CREATE_DDL.ipynb` | new `pmedgemd`, `pmedgepy` | §5.5: lock, preconditions, insert-only MERGE, post-verify | rerun is a no-op; 2 active / 2 inactive |
| 7 | `notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb` (new) | `dictparam` … `dictexit` | §5.3 and §12 | DRY_RUN 2,436 (1,134 / 1,302) |
| 8 | `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/…json` (new) | whole file | §5.1, §5.1.a, §5.1.b. `v_portal_schema` is a variable (default `''` until S1, then D-99) and is checked in `Validate_Binding` | contract tests green |
| 9 | `pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/…json` | `Get_Flow_Gate_ENR` SQL | §5.4: CTEs `pm`, `dict`; reason `PM_MASTER_CHANGED` | P02 passed; existing gate test green |
| 10 | `docs/context/02_NAMING_CONVENTION.md` | §1, §5.2 | Done; verify | text present |
| 11a | `docs/context/master-data-amentity/amenity_design.md` | §1 owner cells and new bullet; §6 bronze technical row; §13 D-83 line | §5.8 exact text (owner, AD-1 types, delete line) | text present |
| 11b | same | §3 bullet "Kiểu `text` cho ID và hash"; §1 bullet `Schema <D-99>` | §5.8 with the S1 values | text matches ledger |
| 12a | `docs/context/master-data-amentity/policy_design.md` | §1 new owner bullet | §5.8 | text present |
| 12b | same | §3 bullet "Kiểu `text` cho ID và hash" | §5.8 with the S1 values | text matches ledger |
| 13 | `tests/test_initial_ddl_contract.py` | existing pm tests plus new `test_pmddlpy_self_contained` | §17 | green |
| 14 | `tests/test_pm_master_ingest_contract.py` (new) | whole file | §17, including `test_pm_cols_match_portal_ddl` and `test_pm_portal_schema_variable` (after S1) | green |
| 15 | `tests/test_portal_master_seed.py` (new) | whole file | §17, including `test_portal_ddl_contract`, `test_portal_schema_consistent`, `test_seed_hash_parity_sample` | green |
| 16 | `.ai/tasks/…/decision.md` | `## Quyết định hiện hành` | Add AD-6 (DDL path, `search_path` line, grants in runbook, names, the single CHECK) and AD-7 (hash expression, `gen_random_uuid()::text` defaults, `now()` defaults). Fill D-99..D-101 at S1 with the user's values only | rows present |
| 17 | `.ai/tasks/…/runtime-runbook.md` | whole file | S1–S9; P06 SQL; grants template §5.7.4; P07; BE contract §5.7.5; R4/R5; edge rollback SQL; step-4 queries | reviewed |

### Order and stop points
1. Rows 4–7, 9, 10, 11a, 12a, 13, 16 (AD-6/AD-7 only), 17, plus the tests of rows 14–15 that do not depend on S1.
2. **STOP S1 (user decision + evidence):** the user sets D-99, D-100, and D-101. Team Data runs P06 (§5.7.6) and stores `evidence/results/p06_portal_catalog.txt`. S1 blocks rows 1–3, 8, 11b, 12b, and the S1 tests.
3. Rows 1–3, 8, 11b, 12b; then the full local test run.
4. **S2 (runtime, portal DEV):** create the schema if it is not `public` (admin); run the DDL and store r00; apply the grants; run P07 through the Fabric connection; run the seed and store r01. **Stop on any failed check.**
5. **STOP S3 (evidence) P04:** Copy Append into the scratch table `brz_pm_ddl_probe`; the schema must stay unchanged.
6. **S4:** run `pmddlpy` on DEV; wait for endpoint visibility.
7. **STOP S5 (evidence) P02/P03:** P02 blocks the row 9 deploy; P03 blocks the row 8 deploy.
8. **S6:** deploy row 8 and run `p_full_reload`. **STOP until R4 (V2) passes on all 3 tables.** Then an idle run (3 skips), one DEV edit (trigger proof: `updated_at` = server time; window-only load), and R5.
9. **S7:** `p_selftest = true` (V6), then a DRY_RUN with the expected counts.
10. **S8:** `pmedgepy`; deploy row 9; watch 2 ENR cycles; enable the 30-minute schedule.
11. **STOP S9 (user decision):** `r04_step4_compare.md` for the user to approve.

### Tests and verification
- `python -m pytest tests/test_initial_ddl_contract.py tests/test_pm_master_ingest_contract.py tests/test_portal_master_seed.py tests/test_pipeline_precheck_contract.py -q`
- `test_initial_ddl_contract.py`: `test_table_inventory_matches_sources`, `test_columns_match_sources`, `test_pipeline_config_rows_match_sources`, `test_pm_l1_equals_bronze_contract`, `test_pm_dictionary_ddl_contract`, `test_pm_edges_two_active_two_inactive`, `test_pmddlpy_self_contained`.
- `test_pm_master_ingest_contract.py`: `test_pm_pipeline_shape`, `test_pm_guard_and_queries`, `test_pm_no_guid_no_credentials`, `test_pm_expression_calls_binary`, `test_pm_p_tables_not_interpolated`, `test_pm_cols_match_portal_ddl`, `test_pm_portal_schema_variable`, `test_dict_node_contract`, `test_dict_d35_only_here`, `test_enr_gate_pm_reason`.
- `test_portal_master_seed.py`: `test_seed_counts`, `test_seed_ids_shared_across_lang`, `test_seed_snake_examples`, `test_seed_hash_formula`, `test_seed_hash_parity_sample`, `test_seed_sql_single_transaction_and_checks`, `test_seed_quotes_escaped`, `test_portal_ddl_contract`, `test_portal_schema_consistent`.
- Runtime evidence in `evidence/results/`: p06, r00 (plus P07), r01, P02–P04, R4, R5 (trigger proof), V6, DRY_RUN and first RUN `qg_json`, the 2 gate reasons, r04.
- Then: `python scripts/vv.py run-gate 20261208-amenity-policy-master-ingest`.

### Read only if needed
- §3.2 Round 2 answers: rows 1, 2, 16.
- §4 Invariants (I11–I13): rows 1, 8, 14, 15.
- §5.1, §5.1.a, §5.1.b: row 8.
- §5.2 Fabric DDL: rows 4, 5, 13.
- §5.3 and §12: row 7.
- §5.4: rows 9, 14.
- §5.5: rows 4, 6, 13.
- §5.6 Portal seed: rows 2, 3, 15.
- §5.7.1–§5.7.3 Portal DDL and variants: rows 1, 15.
- §5.7.4 Grants and P07, §5.7.5 BE contract, §5.7.6 P06: row 17 and stop S1/S2.
- §5.8 Design-doc text: rows 11a, 11b, 12a, 12b.
- §6 State ownership, §8 Ordering, §9.1–§9.5: rows 6–8, 17.
- §13 Alternatives: justification for rows 1, 2, 8, 9.
- §15 Rollback: row 17.
- §16 Plan and stops; §17 Verification: Order, and rows 13–15.

# Architecture: 20261208-amenity-policy-master-ingest (round 2)

Risk `high`. This design covers cutover steps 1–4 of `amenity_design.md` §11. Grain, keys, and columns come from `model-design.md` (`## Entities and grain`, `## Keys`, `## Columns`). This round adds the portal PostgreSQL DDL that D-98 gives to Team Data. It answers the new `model-design.md` `## Conflicts and questions` items 1–10 (§3.2), and it replaces the round-1 statements that D-98 overrides: "Portal DDL belongs to the Portal team", the owner column in §6, and "the portal DBA runs the seed". It does not change D-01..D-97.

Why the verdict is PASS:
- Round 1 still holds. OBS-COPY-1 fixes the Fabric types, V1 is accepted (V1-ACCEPT), V2–V4 passed on the probe, and the library already has the V6 hook.
- D-98 makes the portal DDL a design item for this task. §5.7 designs it in full, and Main writes it after stop S1.
- D-99, D-100, and D-101 are user decisions, not missing evidence. Each one is an isolated variant in §5.7: one literal line for the schema, one column clause per hash, one trigger block. §16 names the rows each decision blocks and gives a recommendation for each. Fabric-only rows do not wait for them.
- Probe P06 replaces P05. It is a read-only catalog query and runs before the DDL.

Defect found in the current working tree. The `pmddlpy` cell in `NB_CREATE_DDL` calls `to_bool(p_apply)`. `NB_CREATE_DDL` defines neither `p_apply` nor `to_bool` (it does not `%run NB_LIB_TRANSFORM_SLV_GLD`), so the cell raises `NameError`. The cell also has no preflight and no post-verify. Edit row 5 rewrites the cell to the §5.2 contract.

## 1. Scope

1. **Portal DDL (D-98, new this round).** `sql/postgres/portal_master_ddl.pg.sql` creates portal `amenity`, `amenity_map_source`, and `policy`, plus the `updated_at` trigger if D-101 selects one. It runs in one transaction with a preflight check and a post-verify. Grants are a runbook template, not part of this file.
2. **Portal seed (D-23).** A Python generator writes one `.sql` file that runs as a single transaction with the §13 checks. Counts are amenity 1,008, amenity_map_source 812, and policy 504.
3. **Seven Fabric tables.** DDL for `brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy`, `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy`, and `slv_ref_dictionary_amenities`. It goes in `NB_SETUP_INITIAL_DDL` (empty environment) and in patch cells of `NB_CREATE_DDL`.
4. **Master pipeline.** `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`, per §6 and D-88/D-89.
5. **Dictionary node.** `NB_SLV_REF_DICTIONARY_AMENITIES`, a `RECOMPUTE` node in `PL_VV_TRANS_SLV_TO_ENR_15M`, including the V6 full gate.
6. **Edges.** Four new `ctrl_mng_pipeline_config` edges. The two outbound edges are inactive.
7. **ENR 15M flow gate.** A new wake-up reason for portal master changes (§5.4).
8. **Step 4 comparison.** Read-only, for the user to approve.
9. **Docs.** `02_NAMING_CONVENTION.md` §1 and §5.2 (done). D-98 owner text and the D-100/D-101 sentences in `amenity_design.md` and `policy_design.md`, plus the bronze technical-column types in `amenity_design.md` §6 (AD-1) (§5.8).

## 2. Non-goals

- Cutover steps 5–8: no consumer notebook, gold, `apps.*`, or API change.
- No change to the `ref_dictionary_*` edges, and no reader of `slv_pm_policy`.
- No `DROP` of any table, whether Fabric or portal. No `ctrl_mng_watermark` or `ctrl_cfg_schema_registry` row for the master pipeline (D-53).
- No change to `NB_LIB_TRANSFORM_SLV_GLD`. If the V6 runtime proof fails, stop. Do not patch the library inside this task.
- No credentials, role names, or passwords in the repository. Grants use placeholders that are filled in at run time (§5.7.4).
- No Portal FE/BE code. The backend contract (§5.7.5) is handed over in the runbook.
- No `NB_EXTRACT_POIMGMT_CDC_BRZ_TO_SLV` row (naming §2).
- No edit to the design-lock ledger D-01..D-97. D-98 replaces only the owner text and the D-83 owner sentence in the design docs.

## 3. Answers to `model-design.md` `## Conflicts and questions`

### 3.1 Round 1 (unchanged; recorded as AD-1..AD-5)

| # | Answer | Recorded as |
|---|---|---|
| 1 | `_loaded_at` and `_watermark_from` stay `string` (OBS-COPY-1). `_loaded_at` is always `formatDateTime(pipeline().TriggerTime, 'yyyy-MM-ddTHH:mm:ss.ffffffZ')`. The value is fixed-width UTC, so string order equals time order. `_watermark_from` is the `lower` literal or a real NULL. Both columns are `text` literals in the portal query. Only `_pipeline_run_id` uses Copy `additionalColumns`. | AD-1 |
| 2 | The dictionary DDL declares `NOT NULL` on the 6 key columns, `is_category`, and the other business columns. Technical columns are nullable. An L1 row with a NULL portal PK or a NULL `updated_at` raises `QualityGateError`. | AD-2 |
| 3 | The naming convention edits are in scope (§11). | — |
| 4 | `brz_pm_*` and `slv_pm_*` DDL equals the Copy output: OBS-COPY-1 types, all columns nullable, no TBLPROPERTIES, the same column list in both layers. The tables must exist before `Lookup_WM` and before the ENR `plan_run`. | AD-3 |
| 5 | A table id that changes on overwrite is safe. `edge_status` returns `TABLE_RECREATED`, which counts as dirty. A pinned version newer than the recreated table gives `ConfigError`, and `LAST_RUN_NOT_OK` reruns the node. | — |
| 6 | `hash_exclude = ()`. | — |
| 7 | `qg_json.metrics.quarantined_rows` is `{map_multi_value, gg_type_multi_category, partner_value_multi_code}`. Counts are output rows (map × `lang`). | AD-4 |
| — | Gate reason `PM_MASTER_CHANGED`. Metric `l1_max_loaded_at`. | AD-5 |

### 3.2 Round 2 (portal entities, D-98)

| # | Answer | Recorded as |
|---|---|---|
| 1 | D-100 is a user decision. **Recommendation: `generated`.** A generated hash cannot drift from its five or six columns, Portal BE never implements the formula, and UNIQUE always tests the real business key. If the user picks `explicit`, the DDL adds a CHECK constraint that equals the formula (§5.7.2 variant B). Correctness then does not depend on the backend either. | D-100 (user, S1) |
| 2 | Exact PostgreSQL expression, used for both modes: `md5(c1 \|\| '\|' \|\| c2 \|\| … \|\| '\|' \|\| lang)::uuid::text`. <br>• Why not `concat_ws`: `concat_ws` is `STABLE` (variadic `"any"`), and PostgreSQL rejects it in a generated column ("generation expression is not immutable"). <br>• Why `\|\|` is valid: `text \|\| text` (textcat), `md5(text)`, and the I/O casts `text→uuid→text` are immutable. <br>• Equivalence: `concat_ws` skips NULLs. Every hashed column is `NOT NULL` (amenity §3 rows 2, 3, 5, 7, 9; policy §3 rows 2, 3, 5, 7, 9, 11), so the two forms give the same bytes. <br>• Output format: `::uuid::text` gives lowercase 8-4-4-4-12, the same format as `uuid_md5` in `NB_LIB` (`regexp_replace(md5(...), '^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5')`), i.e. `uuid_format`. <br>• Proof: the DDL fails closed if the expression is not accepted. The seed checks stored hashes against `md5(concat_ws(...))::uuid::text` and against Python-computed literals for a sample of rows (§5.6). | AD-7 |
| 3 | D-101 is a user decision. **Recommendation: trigger, `BEFORE INSERT OR UPDATE`.** It sets `updated_at := now()` and keeps `created_at` on UPDATE. The watermark (D-63) is correct only if every write path advances `updated_at`. A trigger also covers manual SQL fixes and future tools. If the backend sets the value, a missed path stays invisible until `p_full_reload`. The trigger also fires on INSERT, so a backend-supplied stale timestamp cannot hide a new row. | D-101 (user, S1) |
| 4 | Default `gen_random_uuid()::text`. It is built in from PostgreSQL 13; the DDL preflight requires `server_version_num >= 130000`. Main keeps the default on all three ids, as the author input asks. Risk: a backend that relies on the default for each `lang` row of a new value gets different ids per `lang`, which breaks D-73. The runbook backend contract (§5.7.5) requires one id per value, written on every `lang` row. The seed writes `amenity_id` and `policy_id` explicitly and checks that each value has one id. | AD-7 |
| 5 | `created_at timestamptz NOT NULL DEFAULT now()` and `updated_at timestamptz NOT NULL DEFAULT now()`. The seed and the backend omit both columns. Under the D-101 trigger, `created_at` is kept on UPDATE. | AD-7 |
| 6 | Team Data runs the DDL and the seed on DEV with a Team Data role that owns the tables. The server administrator provides the role; its name is not recorded. Table ownership by the Team Data role means the Portal BE role cannot `ALTER`, which enforces "schema change through Team Data" (D-98). This document replaces round-1 §5.6 and §6 (see §5.6 and §6 below). The edits to `amenity_design.md` and `policy_design.md` are in this task, limited to §5.8. | AD-6 |
| 7 | D-99 is a user decision. **Recommendation: `public`, unless P06 shows an object named `amenity`, `amenity_map_source`, `policy`, or `pm_set_updated_at` in `public`.** In that case use a dedicated schema. `public` needs no schema creation and matches the default search path of most backend ORMs. The value must match `^[a-z_][a-z0-9_]{0,62}$` (no quoting anywhere). | D-99 (user, S1) |
| 8 | Grants are not in the DDL file: role names differ by environment and must not be invented. The runbook template (§5.7.4) grants: <br>• Fabric read role: `USAGE` on the schema and `SELECT` on the 3 tables; <br>• Portal BE role: `USAGE`, `SELECT`, `INSERT`, `UPDATE`, and no `DELETE` or `TRUNCATE`. This enforces "no hard delete" (D-27, D-45), which the watermark cannot detect. <br>Probe P07 verifies the read role from the Fabric connection. | AD-6 |
| 9 | Names: `<t>_pkey`, `amenity_hash_key`, `policy_hash_key`, `amenity_map_source_bk_key`, `<t>_updated_at_idx`, `<t>_set_updated_at`, `amenity_map_source_type_ck`, and under variant B `<t>_hash_formula_ck`. Exactly one CHECK, the `source`/`map_type` pairing in §4 (D-12, D-43): `partner`↔`enum`, `google`↔`gg_type` or `gg_bool`. A typo there would silently match nothing in the dictionary. No CHECK on `lang`, because D-10 says a new language is new rows and must not need a schema change. No FK from map to amenity (§4: per-`lang` grain). | AD-6 |
| 10 | Path confirmed: `sql/postgres/portal_master_ddl.pg.sql`. The seed stays in `sql/postgres/portal_master_seed.pg.sql`. | AD-6 |

## 4. Invariants

- I1. Only the portal generates keys and hashes. Fabric never writes or derives `amenity_id`, `enum_map_id`, `policy_id`, or `*_hash` (D-08, D-83).
- I2. `brz_pm_*` is append-only. `slv_pm_<t>` is an exact copy of `brz_pm_<t>` as of the last successful `Copy_L1`.
- I3. Watermark = `MAX(updated_at)` of `slv_pm_<t>` through the SQL endpoint, minus 10 minutes. No ctrl row stores it. `p_full_reload = true` reads the full table and bypasses the guard.
- I4. Portal queries interpolate only pipeline-computed timestamps and `v_portal_schema` (a variable that matches the identifier regex and cannot be overridden at run time). `p_tables` is never interpolated.
- I5. One dictionary MERGE writes the place type rows and the amenity rows together, only through `run_node` under the ENR flow lock.
- I6. The full gate runs before any filter. A live dictionary key missing from the latest L1 versions fails the node with no MERGE.
- I7. The D-35 set appears only in `NB_SLV_REF_DICTIONARY_AMENITIES` (D-96).
- I8. Exactly four new edges. The two outbound edges stay `is_active = 0`. No existing edge changes.
- I9. Consumers, gold, and `apps` are unchanged. `slv_pm_policy` has no reader.
- I10. Every boundary reruns safely (§9). No cell or SQL file alters, drops, or overwrites an existing object whose shape differs; it stops instead.
- I11 (new). Every portal write advances `updated_at` to server time, and no portal row is hard-deleted. Under D-101 (a) the trigger enforces the first part. Grants enforce the second.
- I12 (new). Three things must agree on names and order: the portal column list (DDL), the Copy `cols` list per table, and the `brz_pm_*`/`slv_pm_*` column list minus the 3 technical columns. Types map `text`→`STRING`, `boolean`→`BOOLEAN`, `timestamptz`→`TIMESTAMP`, `integer`→`INT`.
- I13 (new). The schema literal is identical in three places: the `SET LOCAL search_path` line of the DDL, the same line of the seed, and the `v_portal_schema` default in the pipeline.

## 5. Design

### 5.1 Master pipeline `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`

Use the ARM-style layout of the existing pipelines (`resources[0].properties`).

Settings:
- `concurrency: 1`.
- Pipeline parameters: `p_full_reload` (bool, default false), `p_tables` (string, default `amenity,amenity_map_source,policy`), and `workspace_id`, `lh_vv_bronze_id`, `lh_vv_silver_id` (string, no GUID defaults).
- Template parameters `conn_portal_pg` and `conn_lh_vv_silver_by_sqlep`, used in `externalReferences.connection`.

Variables:
- `v_portal_schema`: default = the D-99 value. Until S1 the default is `''`, and `Validate_Binding` fails closed. It is a variable, not a parameter, so a trigger cannot override it.
- `v_tables_cfg`: an Array of three objects, in this order: amenity, amenity_map_source, policy.

Each `v_tables_cfg` object is `{"t": "<table>", "cols": "<portal column list in §5.7 DDL order>", "translator": <TabularTranslator, source name = sink name, every portal column + 3 technical columns>}`.

Activity graph. Use `dependsOn` `Succeeded` only, and no `Switch` (repository tests).

1. `Validate_Binding` (IfCondition). If any of `workspace_id`, `lh_vv_bronze_id`, `lh_vv_silver_id`, or `variables('v_portal_schema')` is empty or contains `PENDING`, run `Fail_Bad_Binding`. Every `or` call has exactly two arguments.
2. `Filter_Tables` (Filter). Items: `@variables('v_tables_cfg')`. Condition: `@contains(split(replace(pipeline().parameters.p_tables, ' ', ''), ','), item().t)`.
3. `If_Bad_Tables`. If `@not(equals(length(activity('Filter_Tables').output.Value), length(split(replace(pipeline().parameters.p_tables, ' ', ''), ','))))`, run `Fail_Bad_Tables`.
4. `ForEach_Table`. `isSequential: true`; items `@activity('Filter_Tables').output.Value`. A failed iteration does not stop the next table, and the pipeline ends Failed.
   - `Lookup_WM` (SQL endpoint `lh_vv_silver`, `firstRowOnly`). SQL in §5.1.a.
   - `Lookup_SRC_FP` (portal) and `Lookup_L1_FP` (endpoint). Both depend on `Lookup_WM`.
   - `If_Load`. Expression: `@or(pipeline().parameters.p_full_reload, not(and(equals(activity('Lookup_SRC_FP').output.firstRow.n, activity('Lookup_L1_FP').output.firstRow.n), and(equals(activity('Lookup_SRC_FP').output.firstRow.mx, activity('Lookup_L1_FP').output.firstRow.mx), equals(activity('Lookup_SRC_FP').output.firstRow.sm, activity('Lookup_L1_FP').output.firstRow.sm)))))`. The True branch runs `Copy_BRZ`, then `Copy_L1`. The False branch is empty.
5. Policies:
   - Lookups: timeout `0.00:05:00`, retry 2, interval 60 seconds.
   - Copies: timeout `0.00:15:00`, retry 2, interval 60 seconds.
6. `Copy_BRZ`:
   - Source: `AzurePostgreSqlSource` on `conn_portal_pg`, with the §5.1.b query.
   - `additionalColumns`: only `_pipeline_run_id = @pipeline().RunId`.
   - Sink: `LakehouseTableSink`, table `@concat('brz_pm_', item().t)`, `tableActionOption: Append`, `translator: @item().translator`.
7. `Copy_L1`:
   - Source: `LakehouseTableSource` on `brz_pm_<t>`, the whole table.
   - Sink: `LakehouseTableSink` on `slv_pm_<t>`, `tableActionOption: OverwriteSchema`, `enableTimestampNtz: false`, no translator.

#### 5.1.a Lookup SQL

Let `L` = `if(pipeline().parameters.p_full_reload, '', activity('Lookup_WM').output.firstRow.lower_iso)`.

`Lookup_WM` (T-SQL, endpoint):
```
SELECT COALESCE(CONVERT(varchar(40), DATEADD(MINUTE, -10, MAX(updated_at)), 127), '') AS lower_iso
FROM dbo.slv_pm_<t>
```

`Lookup_SRC_FP` (PostgreSQL). The `WHERE` line is present only when `L` is not empty.
```
SELECT count(*)::text AS n,
       COALESCE(max(e)::text, '') AS mx,
       COALESCE(sum(e)::text, '') AS sm
FROM (SELECT (extract(epoch FROM date_trunc('second', updated_at)))::bigint * 1000000
           + (extract(microseconds FROM updated_at))::bigint % 1000000 AS e
      FROM <v_portal_schema>.<t>
      WHERE updated_at >= '<L>+00:00'::timestamptz) s
```

`Lookup_L1_FP` (T-SQL). The last `AND` is present only when `L` is not empty.
```
SELECT CAST(COUNT_BIG(*) AS varchar(20)) AS n,
       COALESCE(CAST(MAX(e) AS varchar(20)), '') AS mx,
       COALESCE(CAST(SUM(CAST(e AS decimal(38,0))) AS varchar(40)), '') AS sm
FROM (SELECT DATEDIFF_BIG(MICROSECOND, CAST('1970-01-01T00:00:00' AS datetime2(6)), updated_at) AS e
      FROM dbo.slv_pm_<t>
      WHERE _loaded_at = (SELECT MAX(_loaded_at) FROM dbo.slv_pm_<t>)
        AND updated_at >= CAST('<L>' AS datetime2(6))) s
```
Both sides render integers as plain decimal text and render empty as `''`, so `equals` is exact.

#### 5.1.b `Copy_BRZ` query

```
SELECT <item().cols>,
       '<formatDateTime(pipeline().TriggerTime, 'yyyy-MM-ddTHH:mm:ss.ffffffZ')>'::text AS _loaded_at,
       <if L empty: NULL::text | else: '<L>+00:00'::text> AS _watermark_from
FROM <v_portal_schema>.<item().t>
[WHERE updated_at >= '<L>+00:00'::timestamptz]
```
Build it with `concat` and `if(empty(L), …)`. Every `and`/`or` call has exactly two arguments.

### 5.2 Fabric DDL

Columns are those of `model-design.md` `## Columns` → `### Fabric tables`, in that order.

`brz_pm_<t>` and `slv_pm_<t>`:
- Identical column lists: the portal columns, then `_loaded_at STRING`, `_pipeline_run_id STRING`, `_watermark_from STRING`.
- Types are only `STRING`, `BOOLEAN`, `TIMESTAMP`, and `INT`. No `NOT NULL`.
- `props: None`.

`slv_ref_dictionary_amenities`:
- Columns, in order: `source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`, `is_category` (BOOLEAN), `business_sector_code`, `business_sector`, `category_group_code`, `category_group`, `amenity_group`, `enum_label`, `enum_map_id`, `amenity_id`. All are NOT NULL.
- Then `row_hash STRING`, `created_at TIMESTAMP`, `updated_at TIMESTAMP`, `deleted_at TIMESTAMP` (nullable).
- `props: PROPS`.

`NB_CREATE_DDL` cell `pmddlpy`: rewrite it to this contract. It must be self-contained: no `p_apply` or `to_bool`, because the notebook defines neither.
- `TABLE_COLS = {fq: [(name, spark_type, nullable), ...]}` for the 7 tables. `_want(cols)` gives `[(name, type, nullable)]`. `_schema(fq)` reads `spark.table(fq).schema` the same way, as existing patch cells do.
- Preflight before any write: for each fq that exists with `_schema(fq) != _want(...)`, collect an issue. If there are any issues, `raise RuntimeError` listing them.
- Write: `CREATE TABLE IF NOT EXISTS`. Use `TBLPROPERTIES (PROPS)` only for the dictionary.
- Post-verify: all 7 tables exist and equal `_want`. Otherwise raise.
- No flow lock.

`NB_SETUP_INITIAL_DDL`: 7 specs in `init_tables` (30 total), and the literal 30 in `init_plan`. Done; verify only.

### 5.3 Dictionary node `NB_SLV_REF_DICTIONARY_AMENITIES` (code in §12)

Cells, following `NB_LIB_TRANSFORM_SLV_GLD.md` §5:
- `dictparam` (tag `parameters`): the 8 standard parameters plus `p_selftest = "false"`.
- `dictlib`: `%run NB_LIB_TRANSFORM_SLV_GLD`.
- `dictbuild`: constants, pure functions, `build`, and `SPEC`.
- `dictselftest`: the V6 self-test on in-memory frames, then `notebookutils.notebook.exit`. It does nothing unless `p_selftest` is true.
- `dictnode`: `RES = run_node(...)`.
- `dictexit`: `notebookutils.notebook.exit(finish_node(RES))`.

V6 hook: `ctx.current_target()` returns the live dictionary. A `QualityGateError` raised in `build` aborts before `diff_counts` and the MERGE. `run_node` writes FAILED, and the edges do not advance.

`SPEC`:
- `trg_tbl="slv_ref_dictionary_amenities"`.
- `inputs={"amenity": "slv_pm_amenity", "map": "slv_pm_amenity_map_source"}`.
- `pk=KEY`, `required_inputs=("amenity", "map")`.
- `block_checks=(("null_business_column", <OR of IS NULL over NON_KEY_REQUIRED>),)`.
- `warn_checks=(("category_gg_bool", "is_category AND map_type = 'gg_bool'"),)`.
- `hash_exclude=()`, `soft_delete_set={}`.

The 0-row output guard is inside `build`.

### 5.4 ENR 15M gate (`Get_Flow_Gate_ENR`)

The master pipeline writes no `ctrl_log_run` and owns no edge, so `up_pl` never contains it. Add two CTEs and one reason to the existing SQL:

```
pm AS (
    SELECT MAX(v) AS pm_loaded_at FROM (
        SELECT MAX(_loaded_at) AS v FROM lh_vv_silver.dbo.slv_pm_amenity
        UNION ALL
        SELECT MAX(_loaded_at) AS v FROM lh_vv_silver.dbo.slv_pm_amenity_map_source
    ) AS x
),
dict AS (
    SELECT MAX(JSON_VALUE(l.qg_json, '$.metrics.l1_max_loaded_at')) AS seen,
           MAX(CASE WHEN c.n > 0 THEN 1 ELSE 0 END) AS edge_on
    FROM (SELECT COUNT(*) AS n FROM dbo.ctrl_mng_pipeline_config
          WHERE pl_name = '@{pipeline().Pipeline}' AND trg_tbl = 'slv_ref_dictionary_amenities' AND is_active = 1) AS c
    LEFT JOIN dbo.ctrl_log_table_run AS l
        ON l.pl_name = '@{pipeline().Pipeline}' AND l.trg_tbl = 'slv_ref_dictionary_amenities'
       AND l.status = 'SUCCESS' AND JSON_VALUE(l.qg_json, '$.mode') = 'RUN'
)
```
- Insert `WHEN dict.edge_on = 1 AND pm.pm_loaded_at > COALESCE(dict.seen, '') THEN 'PM_MASTER_CHANGED'` after `UPSTREAM_CHANGED` and before `IDLE_BACKSTOP`.
- Add `pm.pm_loaded_at, dict.seen` to the select list and `CROSS JOIN pm CROSS JOIN dict` to the FROM.
- The gate is inert when the inbound edges are inactive.
- Prerequisites: the `slv_pm` tables are visible on the endpoint, and P02 passes.

### 5.5 Edges (`pmedgemd` and `pmedgepy` in `NB_CREATE_DDL`; `init_seed_ctrl`)

`EDGES` (`seq, src_tbl, trg_schema, trg_tbl, load_mode, nb_name, priority, is_active`):
```
(1, 'slv_pm_amenity', 'lh_vv_silver.dbo', 'slv_ref_dictionary_amenities', 'RECOMPUTE', 'NB_SLV_REF_DICTIONARY_AMENITIES', 1, 1)
(2, 'slv_pm_amenity_map_source', 'lh_vv_silver.dbo', 'slv_ref_dictionary_amenities', 'RECOMPUTE', 'NB_SLV_REF_DICTIONARY_AMENITIES', 1, 1)
(3, 'slv_ref_dictionary_amenities', 'lh_vv_silver.dbo', 'slv_poi_entity_non_enrich', 'RECOMPUTE', None, 1, 0)
(4, 'slv_ref_dictionary_amenities', 'lh_vv_silver.dbo', 'slv_poi_amenity', 'RECOMPUTE', None, 1, 0)
```

`pmedgepy` follows `gldprdddlpy`:
- Take the lock `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M` with a 90-minute lease.
- Preconditions, all checked before any write:
  - the `nb_name` column exists;
  - `slv_pm_amenity` and `slv_pm_amenity_map_source` exist and have at least 1 row;
  - the dictionary schema equals `_want`;
  - no active edge into the dictionary belongs to another pipeline;
  - every existing row for these (src, trg) pairs equals the wanted payload, with `n == 1`.
- Write: one insert-only MERGE (`COALESCE(MAX(id),0)+seq`, `is_active` from the row).
- Post-verify, then release the lock in `finally`.
- `init_seed_ctrl` already holds the same 4 rows (105 in total). Done.

Empty environment: the runbook order is init, then the master full load, then the ENR schedule.

### 5.6 Portal seed (D-23), revised for D-98..D-101

Generator: `scripts/portal_master_seed/gen_portal_master_seed.py`.

Inputs:
- The 11 JSON files and `business_category_gg.json`.
- The google crosswalk in `.ai/tasks/20261204-amenity-place-type-design-lock/model-design.md` `### Google amenity crosswalk`.
- `TYPE_MATCH`/`JSON_MATCH` token sets, read from `notebooks/NB_SLV_POI_AMENITY.ipynb` (read only).

Flags:
- `--schema` (required; must match `^[a-z_][a-z0-9_]{0,62}$`).
- `--hash-mode generated|explicit` (required; equals D-100).

Rules: §5 and `policy_design.md` §4 for codes. One random UUID per value, written on all 3 `lang` rows (D-73). Deterministic row order. Quotes doubled. UTF-8.

Output `sql/postgres/portal_master_seed.pg.sql`:
1. `\set ON_ERROR_STOP on`, `BEGIN;`, `SET LOCAL TimeZone = 'UTC';`, `SET LOCAL search_path TO <schema>;`.
2. `LOCK TABLE amenity, amenity_map_source, policy IN EXCLUSIVE MODE;`. This blocks concurrent backend writes between the preflight and the inserts. Reads, including Fabric lookups, still work.
3. Preflight `DO` block. It raises unless all of these hold:
   - `current_schema()` is not NULL;
   - the 3 tables exist with exactly the §5.7 columns (41 in total);
   - each table has 0 rows, which makes a rerun a no-op;
   - `information_schema.columns.is_generated` for `amenity_hash` and `policy_hash` is `ALWAYS` when the mode is `generated`, and `NEVER` when it is `explicit`.
4. INSERTs:
   - The seed never writes `created_at`, `updated_at`, or `enum_map_id`; defaults and the trigger fill them.
   - The hash columns are written only in `explicit` mode, with the Python-computed value.
5. Checks `DO` block, each raising a named message:
   - no duplicate `amenity_hash`, `policy_hash`, or D-66 key;
   - one id per value across exactly 3 langs (amenity and policy);
   - each map row matches exactly one value per `lang` in (`vi`, `en`, `ko`);
   - D-35 uniqueness for google `gg_type` and partner tuples;
   - one place type pair per sector;
   - counts 1,008 / 812 / 504 and the 378 / 434 split;
   - `formula_parity`: every stored hash equals `md5(concat_ws('|', …))::uuid::text`;
   - `python_parity`: for the first 3 amenity rows and the first 3 policy rows in generator order, the stored hash equals the literal the generator computed as `str(uuid.UUID(hashlib.md5('|'.join(parts).encode('utf-8')).hexdigest()))`.
6. `COMMIT;`

Run order: Team Data runs it with the table-owner role, after the §5.7 DDL and the grants (S2). The Fabric read role never writes.

### 5.7 Portal DDL `sql/postgres/portal_master_ddl.pg.sql` (D-98)

#### 5.7.1 Shape

- One transaction. psql run command (header comment): `psql -v ON_ERROR_STOP=1 -f sql/postgres/portal_master_ddl.pg.sql`.
- Schema: one `SET LOCAL search_path TO <D-99>;` line. All objects are unqualified, so this line is the only place D-99 appears. If the schema does not exist, `current_schema()` is NULL and the preflight raises. `gen_random_uuid` and `now` resolve from `pg_catalog`, which is always searched first.
- The file does not create the schema. If D-99 is not `public`, the server administrator creates it and grants `CREATE` on it to the Team Data role (runbook S2).
- No GRANT, no role name, no DROP, no ALTER of existing objects. A rerun hits the preflight, raises, and rolls back with nothing changed, as `gld_srv_serve.pg.sql` documents for itself.

#### 5.7.2 Reference content (recommended variants: D-100 A = generated, D-101 A = trigger)

Main saves this after S1, with `<D-99>` replaced and the variants chosen by the user applied. Comments may be in Vietnamese, following repository style. The SQL text must keep this structure.

```sql
-- DDL portal master: amenity, amenity_map_source, policy. Chủ sở hữu team Data (D-98). Task 20261208-amenity-policy-master-ingest.
-- Nguồn cột: amenity_design.md §3, §4; policy_design.md §3; model-design.md ## Columns.
-- D-99 schema, D-100 hash, D-101 updated_at: xem decision.md của task.
-- Chạy: psql -v ON_ERROR_STOP=1 -f sql/postgres/portal_master_ddl.pg.sql (role team Data, schema đã có).
-- Chạy lại: preflight raise, rollback, không đổi gì. File không GRANT, không DROP, không tạo schema.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path TO <D-99>;

DO $$
BEGIN
    IF current_schema() IS NULL THEN
        RAISE EXCEPTION 'pm_ddl: schema trong search_path không tồn tại';
    END IF;
    IF current_setting('server_version_num')::int < 130000 THEN
        RAISE EXCEPTION 'pm_ddl: cần PostgreSQL >= 13 (gen_random_uuid)';
    END IF;
    IF current_setting('server_encoding') <> 'UTF8' THEN
        RAISE EXCEPTION 'pm_ddl: server_encoding phải là UTF8 (md5 của hash)';
    END IF;
    IF to_regclass('amenity') IS NOT NULL OR to_regclass('amenity_map_source') IS NOT NULL
       OR to_regclass('policy') IS NOT NULL
       OR EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
                  WHERE n.nspname = current_schema() AND p.proname = 'pm_set_updated_at') THEN
        RAISE EXCEPTION 'pm_ddl: đối tượng đã tồn tại trong schema %', current_schema();
    END IF;
END $$;

CREATE TABLE amenity (
    amenity_id           text        NOT NULL DEFAULT gen_random_uuid()::text,
    lang                 text        NOT NULL,
    business_sector_code text        NOT NULL,
    business_sector      text        NOT NULL,
    category_group_code  text        NOT NULL,
    category_group       text        NOT NULL,
    enum_group_code      text        NOT NULL,
    amenity_group        text        NOT NULL,
    enum_code            text        NOT NULL,
    enum_label           text        NOT NULL,
    amenity_hash         text        NOT NULL GENERATED ALWAYS AS (
        md5(business_sector_code || '|' || category_group_code || '|' || enum_group_code
            || '|' || enum_code || '|' || lang)::uuid::text) STORED,
    is_active            boolean     NOT NULL DEFAULT true,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT amenity_pkey PRIMARY KEY (amenity_id, lang),
    CONSTRAINT amenity_hash_key UNIQUE (amenity_hash)
);
CREATE INDEX amenity_updated_at_idx ON amenity (updated_at);

CREATE TABLE amenity_map_source (
    enum_map_id     text        NOT NULL DEFAULT gen_random_uuid()::text,
    source          text        NOT NULL,
    map_type        text        NOT NULL,
    enum_map_value  text        NOT NULL,
    enum_group_code text        NOT NULL,
    enum_code       text        NOT NULL,
    is_active       boolean     NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT amenity_map_source_pkey PRIMARY KEY (enum_map_id),
    CONSTRAINT amenity_map_source_bk_key
        UNIQUE (source, map_type, enum_map_value, enum_group_code, enum_code),
    CONSTRAINT amenity_map_source_type_ck CHECK (
        (source = 'partner' AND map_type = 'enum')
        OR (source = 'google' AND map_type IN ('gg_type', 'gg_bool')))
);
CREATE INDEX amenity_map_source_updated_at_idx ON amenity_map_source (updated_at);

CREATE TABLE policy (
    policy_id            text        NOT NULL DEFAULT gen_random_uuid()::text,
    lang                 text        NOT NULL,
    business_sector_code text        NOT NULL,
    business_sector      text        NOT NULL,
    category_group_code  text        NOT NULL,
    category_group       text,
    policy_group_code    text        NOT NULL,
    policy_group         text        NOT NULL,
    group_policy_code    text        NOT NULL,
    group_policy         text,
    policy_code          text        NOT NULL,
    policy               text,
    enum                 text,
    sort_order           integer,
    policy_hash          text        NOT NULL GENERATED ALWAYS AS (
        md5(business_sector_code || '|' || category_group_code || '|' || policy_group_code
            || '|' || group_policy_code || '|' || policy_code || '|' || lang)::uuid::text) STORED,
    is_active            boolean     NOT NULL DEFAULT true,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT policy_pkey PRIMARY KEY (policy_id, lang),
    CONSTRAINT policy_hash_key UNIQUE (policy_hash)
);
CREATE INDEX policy_updated_at_idx ON policy (updated_at);

-- D-101 A: trigger gán updated_at theo giờ server; giữ created_at khi UPDATE.
CREATE FUNCTION pm_set_updated_at() RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
    NEW.updated_at := now();
    IF TG_OP = 'UPDATE' THEN
        NEW.created_at := OLD.created_at;
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER amenity_set_updated_at BEFORE INSERT OR UPDATE ON amenity
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();
CREATE TRIGGER amenity_map_source_set_updated_at BEFORE INSERT OR UPDATE ON amenity_map_source
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();
CREATE TRIGGER policy_set_updated_at BEFORE INSERT OR UPDATE ON policy
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n FROM information_schema.columns
     WHERE table_schema = current_schema()
       AND table_name IN ('amenity', 'amenity_map_source', 'policy');
    IF n <> 41 THEN RAISE EXCEPTION 'pm_ddl: cần 41 cột, có %', n; END IF;
    SELECT count(*) INTO n FROM information_schema.columns
     WHERE table_schema = current_schema()
       AND column_name IN ('amenity_hash', 'policy_hash') AND is_generated = 'ALWAYS';
    IF n <> 2 THEN RAISE EXCEPTION 'pm_ddl: hash generated cần 2, có %', n; END IF;
    SELECT count(*) INTO n FROM information_schema.triggers
     WHERE trigger_schema = current_schema()
       AND trigger_name IN ('amenity_set_updated_at', 'amenity_map_source_set_updated_at', 'policy_set_updated_at');
    IF n <> 6 THEN RAISE EXCEPTION 'pm_ddl: trigger cần 6 dòng (3 bảng x INSERT, UPDATE), có %', n; END IF;
END $$;

COMMIT;
```

Variant D-100 B (`explicit`):
- Replace each `GENERATED ALWAYS AS (…) STORED` clause with nothing, leaving `amenity_hash text NOT NULL`.
- Add `CONSTRAINT amenity_hash_formula_ck CHECK (amenity_hash = md5(<same expression>)::uuid::text)`, and the same for `policy_hash_formula_ck`.
- In the post-verify, the generated count becomes `0`, and a check of `information_schema.check_constraints` for the 2 `_hash_formula_ck` names is added.

Variant D-101 B (backend sets it):
- Remove the function, the 3 triggers, and the trigger check in the post-verify.
- Remove `pm_set_updated_at` from the preflight.
- Add to the post-verify: `SELECT count(*) FROM information_schema.triggers WHERE trigger_schema = current_schema() AND event_object_table IN (…)` must be `0`.
- The §5.7.5 backend contract becomes mandatory for `updated_at`.

#### 5.7.3 Correctness notes

- Text types and NOT NULL follow `model-design.md` `### Portal PostgreSQL tables` exactly.
- Column order equals model order, which is also the Copy `cols` order (I12).
- `enum` and `policy` are legal unquoted column names in PostgreSQL; `enum` is an unreserved keyword.
- Generated columns are computed after BEFORE triggers, so the variants compose.
- `now()` is the transaction start time. A backend transaction that commits more than 10 minutes after it starts is missed until the row's next edit (accepted risk, D-63).
- Under variant A, an UPDATE that changes nothing still advances `updated_at`. That adds one identical version. `latest` removes it, and the dictionary MERGE is a no-op.

#### 5.7.4 Grants template (runbook only; placeholders, never committed with real names)

```sql
-- Server admin. Replace <s>, <fabric_read_role>, <portal_be_role> at run time; do not commit the values.
GRANT USAGE ON SCHEMA <s> TO <fabric_read_role>, <portal_be_role>;
GRANT SELECT ON <s>.amenity, <s>.amenity_map_source, <s>.policy TO <fabric_read_role>;
GRANT SELECT, INSERT, UPDATE ON <s>.amenity, <s>.amenity_map_source, <s>.policy TO <portal_be_role>;
-- No DELETE, no TRUNCATE for any non-owner role (D-27, D-45).
```

P07 (runtime, through the Fabric portal connection, as a one-off Lookup):
```sql
SELECT has_schema_privilege('<s>', 'USAGE') AS u,
       has_table_privilege('<s>.amenity', 'SELECT') AND has_table_privilege('<s>.amenity_map_source', 'SELECT')
         AND has_table_privilege('<s>.policy', 'SELECT') AS r,
       has_table_privilege('<s>.amenity', 'INSERT,UPDATE,DELETE,TRUNCATE')
         OR has_table_privilege('<s>.amenity_map_source', 'INSERT,UPDATE,DELETE,TRUNCATE')
         OR has_table_privilege('<s>.policy', 'INSERT,UPDATE,DELETE,TRUNCATE') AS w
```
Pass: `u` and `r` are true, and `w` is false.

#### 5.7.5 Portal BE contract (runbook section, handed over to Team Portal)

- A new value is one backend-generated UUID, written as `amenity_id` (or `policy_id`) on every `lang` row, in one transaction with its map rows (D-73).
- Never DELETE. Retire a row with `is_active = false` (D-27, D-45).
- Do not write `created_at`. Under D-101 B, set `updated_at = now()` on every INSERT and UPDATE.
- Under D-100 A, never write `amenity_hash` or `policy_hash`; PostgreSQL rejects a non-default value. Under D-100 B, compute them with the §3.2 item 2 formula; the CHECK rejects a mismatch.
- Map rows use the allowed `source`/`map_type` pairs only.
- A schema change is a Team Data change to `portal_master_ddl.pg.sql` or a later patch file (D-98).

#### 5.7.6 P06 (evidence, read-only, Team Data, before D-99 is confirmed)

```sql
SELECT current_setting('server_version_num') AS v, current_setting('server_encoding') AS enc;
SELECT n.nspname, c.relname, c.relkind
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relname IN ('amenity', 'amenity_map_source', 'policy') ORDER BY 1, 2;
SELECT n.nspname, p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE p.proname = 'pm_set_updated_at';
SELECT nspname FROM pg_namespace WHERE nspname !~ '^pg_' AND nspname <> 'information_schema' ORDER BY 1;
```
Store the output in `evidence/results/p06_portal_catalog.txt`. Pass:
- `v >= 130000`;
- `enc = UTF8`;
- no object with these names in the schema chosen for D-99.

### 5.8 Design-doc text (D-98, D-100, D-101, AD-1)

Edit only these lines. The Vietnamese text below is exact. Values marked `<…>` are filled in from the S1 ledger rows.

`amenity_design.md` §1 table, rows `amenity`, `amenity_map_source`, `policy`: change the "Chủ sở hữu" cell from `Portal` to `Team Data: thiết kế, DDL, seed (D-98); team Portal quản lý dòng sau seed`. The "Ai ghi" cells stay as they are.

`amenity_design.md` §1, add after the "Quy tắc chung" bullets:
`- DDL ba bảng portal ở `sql/postgres/portal_master_ddl.pg.sql`, do team Data sở hữu; đổi schema phải qua team Data (D-98). Schema `<D-99>`.`

`amenity_design.md` §3, replace the bullet that starts "Kiểu `text` cho ID và hash":
`- Kiểu `text` cho ID và hash, `timestamptz` lưu UTC (D-75). `amenity_hash` là <cột `GENERATED ALWAYS AS (md5(… || '|' || …)::uuid::text) STORED` | cột do seed và Portal BE ghi, có CHECK đúng công thức> (D-100); `updated_at` do <trigger `BEFORE INSERT OR UPDATE` gán `now()` | Portal BE gán> (D-101). Fabric chỉ đọc giá trị đã có (D-83).`

`amenity_design.md` §6 "Cột từng tầng", bronze technical row: change `_loaded_at` (`TIMESTAMP`) to `STRING`, and `_watermark_from` (`TIMESTAMP`, NULL khi đọc toàn bộ) to `STRING`, NULL khi đọc toàn bộ. Append to the rule cell: `Kiểu theo OBS-COPY-1, AD-1`.

`amenity_design.md` §13 "Để lại cho task sau": delete the line "Cách tính `amenity_hash` / `policy_hash` (cột generated hay backend) do team Portal quyết (D-83)."

`policy_design.md` §1, add bullet:
`- Chủ sở hữu: team Data thiết kế, DDL và dữ liệu khởi tạo; team Portal quản lý dòng sau seed; đổi schema phải qua team Data (D-98).`

`policy_design.md` §3, replace the bullet that starts "Kiểu `text` cho ID và hash" with the same sentence as amenity §3, using `policy_hash`.

## 6. State ownership

| State | Owner | Writer | Commit unit |
|---|---|---|---|
| Portal schema objects (tables, constraints, indexes, trigger) | Team Data (D-98) | `portal_master_ddl.pg.sql`, run by the Team Data owner role | One transaction |
| Portal grants | Server admin | Runbook template §5.7.4 | Per statement |
| Portal rows: initial | Team Data | Seed, once | One transaction |
| Portal rows: after seed | Team Portal | Portal FE/BE (SELECT, INSERT, UPDATE only) | One row per edit (D-46); a new value is 3 rows plus map rows |
| `updated_at` | Portal DB (D-101 A) or Portal BE (D-101 B) | Trigger, or the backend | With the row |
| `brz_pm_<t>` | Data platform | `Copy_BRZ` only | One Delta append |
| `slv_pm_<t>` and the derived watermark | Data platform | `Copy_L1` only | One overwrite (the table id may change) |
| `slv_ref_dictionary_amenities` | Data platform | `run_node`, under the ENR flow lock | One MERGE |
| Edge mailbox `wm_e__*` for the 2 inbound edges | Library | `advance_edges` | MERGE |
| `ctrl_mng_pipeline_config` rows | Data platform | `pmedgepy` / `init_seed_write` | Insert-only MERGE |
| ENR gate decision | Stateless | Derived each run | — |

## 7. Grain and keys

See `model-design.md` `## Entities and grain` and `## Keys`. No new key. This design enforces:
- The portal PK and UNIQUE constraints exactly as listed in `model-design.md` `## Columns` → "Portal constraints and indexes". Names are in §3.2 item 9.
- Fabric version identity: `row_number` over the portal PK, ordered by `updated_at DESC, _loaded_at DESC, _pipeline_run_id DESC`.
- The dictionary PK is the 6-column `KEY`. The library's `pk_null` and `pk_duplicate` gates enforce it.

## 8. Ordering

- **Portal.** Order: DDL, then grants, then seed, then the first Fabric read. The seed preflight requires that the DDL has committed. P07 requires the grants. The master pipeline is deployed only after the seed commits (S6).
- **Master pipeline.** Tables run in sequence (amenity, map, policy). Within a table: WM, then FP, then BRZ, then L1.
- **Master vs ENR.** No coordination. A recreated table with a smaller version gives `ConfigError` and a retry. Otherwise the node reads the new table. The gate fires again while `l1_max_loaded_at` lags.
- **Amenity before map.** A half-loaded cross-table edit drops orphan map rows for one cycle (`orphan_map_rows`). The full gate keeps live keys.
- **Rollout:** §16.

## 9. Transactions, idempotency, concurrency, retry, partial failure

### 9.1 Transaction and commit boundaries

- Portal DDL: one transaction.
- Seed: one transaction, with an EXCLUSIVE table lock.
- Portal edit: one row (D-46).
- `Copy_BRZ`: one Delta append.
- `Copy_L1`: one Delta overwrite.
- Dictionary: one MERGE.
- Edges: one MERGE.
- No boundary spans two of these.

### 9.2 Idempotency

- DDL rerun: the preflight raises, the transaction rolls back, nothing changes.
- Seed rerun: the "tables empty" check raises and rolls back.
- Bronze rerun: adds exact duplicates, which `latest` removes.
- L1 rerun: overwrites to the same content.
- Dictionary rerun: MERGE gives 0/0/0.
- `pmedgepy` rerun: the preflight passes on equal rows and inserts nothing.
- `pmddlpy` rerun: `IF NOT EXISTS` plus an equal schema means nothing is written.

### 9.3 Concurrency

- Master pipeline: `concurrency: 1` queues runs.
- Dictionary: writes only under the ENR flow lock. A manual run without the lock is DRY_RUN only.
- `pmedgepy`: holds the ENR flow lock.
- Seed vs backend: the EXCLUSIVE lock blocks writers.
- Backend vs Fabric reads: MVCC; Fabric sees only committed rows.

### 9.4 Retry and recovery

| Event | Effect | Recovery |
|---|---|---|
| DDL error (version, encoding, collision, expression) | Rollback; nothing created | Fix the cause or the D-99 choice; rerun |
| Seed check fails | Rollback | Fix the generator; rerun |
| Lookup fails (including permission denied) | That table's iteration fails; nothing written | Retry 2×60 s; fix grants (P07); next run |
| `Copy_BRZ` fails before commit | Nothing written | Retry; the watermark has not moved |
| `Copy_BRZ` committed but reported failed | Duplicate batch in bronze | Version selection removes it |
| `Copy_L1` fails | L1 keeps the previous table | Next run rereads the same window |
| Endpoint metadata lag | `lower` too early, or table absent or empty | Extra overlap, a retry, or a full read; all safe |
| Row committed more than 10 min after its `updated_at` | Missed until its next edit or `p_full_reload` | Accepted (D-63) |
| Backend bypasses `updated_at` (D-101 B only) | Missed indefinitely | R4 freshness check; `p_full_reload` |
| Hard delete by an owner or admin | The row stays in L1 and in the dictionary | Forbidden (grants). Recovery: `p_full_reload` after the portal is fixed forward (re-insert, then `is_active = false`) |
| Node: L1 incomplete | Full gate fails; the dictionary is unchanged | `p_full_reload = true` |
| Node: typo-class portal errors | Quarantined and counted; success | Fix on the portal |
| Node: structural NULL, NULL business column, 0 rows | `QualityGateError` | Investigate |

### 9.5 Partial failure

- DDL committed, grants missing: the Fabric lookups fail visibly. Apply the grants, then rerun.
- DDL committed, seed failed: the tables are empty. Rerun the seed.
- Seed committed, pipeline not yet deployed: no effect on Fabric.
- One table's iteration fails, others succeed: the pipeline is Failed. The next run reprocesses only the stale table, because each watermark is per table.
- Bronze committed, L1 failed: the watermark stays at the old batch, which self-heals.

## 10. Observability

- **Portal:**
  - `r00_portal_ddl.txt`: `\d+` of the 3 tables, the post-verify notices, the P07 result.
  - `r01_seed.txt`: counts and named checks.
  - Any failure raises a named `pm_ddl:` or check message.
- **Master pipeline:**
  - Fabric run history and alerts.
  - The `If_Load` output per table.
  - `rowsCopied` per Copy.
  - `_loaded_at`, `_pipeline_run_id`, and `_watermark_from` on every row.
  - R4 freshness check.
- **Dictionary:** `ctrl_log_table_run` counts and `qg_json.metrics`:
  - per-table: `l1_rows`, `l1_duplicate_versions`, `version_conflict`, `inactive_rows`, `l1_max_updated_at`;
  - scalars: `orphan_map_rows`, `category_rows`, `amenity_rows`, `sector_label_conflicts`, `l1_max_loaded_at`;
  - `quarantined_rows`;
  - `qg.warns.category_gg_bool`.
- **ENR gate:** `gate_reason`, `pm_loaded_at`, `seen`.

## 11. Naming convention text

Done in the working tree, following the round-1 text: §1 rows `brz_pm_<bảng portal>` and `slv_pm_<bảng portal>`, the first-row exception `trừ brz_pm_ (D-56)`, and §5.2 `[PROPOSED]` with the STRING technical columns. Verify only.

## 12. Dictionary build code (`dictbuild`, reference implementation)

```python
CATEGORY_GROUPS = ("main_category", "core_competency", "main_cuisine", "business_category",
                   "business_model", "vehicle_types", "business_type")          # D-35; only here (D-96)
KEY = ("source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang")
VALUE_COLS = ("business_sector_code", "business_sector", "category_group_code", "category_group",
              "amenity_group", "enum_label")
OUT_COLS = KEY + ("is_category",) + VALUE_COLS + ("enum_map_id", "amenity_id")
NON_KEY_REQUIRED = ("is_category",) + VALUE_COLS + ("enum_map_id", "amenity_id")
TECH_L1 = ("_loaded_at", "_pipeline_run_id", "_watermark_from")
ORDER = (F.col("updated_at").desc(), F.col("_loaded_at").desc(), F.col("_pipeline_run_id").desc())

def latest(df, pk, name, m):
    bad = df.where(" OR ".join(f"{c} IS NULL" for c in pk + ("updated_at",))).count()
    if bad:
        raise QualityGateError(f"{name}: {bad} dòng L1 thiếu khoá portal hoặc updated_at")
    content = [c for c in df.columns if c not in TECH_L1]
    h = df.withColumn("_h", F.sha2(F.to_json(F.struct(*content)), 256))
    grp = h.groupBy(*pk, "updated_at", "_h").count()
    m["l1_rows"][name] = df.count()
    m["l1_duplicate_versions"][name] = grp.agg(F.sum(F.col("count") - 1)).first()[0] or 0
    m["version_conflict"][name] = (grp.groupBy(*pk, "updated_at").count()
                                   .where("count > 1").count())
    m["l1_max_updated_at"][name] = str(df.agg(F.max("updated_at")).first()[0])
    w = Window.partitionBy(*pk).orderBy(*ORDER)
    return df.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")

def full_gate(live, am, mp):
    """V6: khoá live không còn trong phiên bản L1 mới nhất -> (thiếu enum_map_id, thiếu (amenity_id, lang))."""
    if live is None:
        return 0, 0
    live = live.where("deleted_at IS NULL")
    a = live.select("amenity_id", "lang").distinct().join(am.select("amenity_id", "lang"), ["amenity_id", "lang"], "left_anti").count()
    b = live.select("enum_map_id").distinct().join(mp.select("enum_map_id"), "enum_map_id", "left_anti").count()
    return b, a

def quarantine(j):
    q = {}
    multi = j.groupBy("enum_map_id", "lang").count().where("count > 1").select("enum_map_id", "lang")
    q["map_multi_value"] = j.join(multi, ["enum_map_id", "lang"], "left_semi").count()
    j = j.join(multi, ["enum_map_id", "lang"], "left_anti")
    cat = F.col("is_category")
    gg = (j.where(cat & (F.col("source_name") == "google") & (F.col("map_type") == "gg_type"))
           .groupBy("enum_map_value").agg(F.countDistinct("enum_group_code", "enum_code").alias("n"))
           .where("n > 1").select("enum_map_value"))
    gg_rows = j.where(cat & (F.col("source_name") == "google") & (F.col("map_type") == "gg_type")).join(gg, "enum_map_value", "left_semi")
    q["gg_type_multi_category"] = gg_rows.count()
    j = j.join(gg_rows.select(*KEY), list(KEY), "left_anti")
    pn = (j.where(cat & (F.col("source_name") == "partner") & (F.col("map_type") == "enum"))
           .groupBy("business_sector_code", "enum_group_code", "enum_map_value")
           .agg(F.countDistinct("enum_code").alias("n")).where("n > 1").drop("n"))
    pn_rows = (j.where(cat & (F.col("source_name") == "partner") & (F.col("map_type") == "enum"))
                .join(pn, ["business_sector_code", "enum_group_code", "enum_map_value"], "left_semi"))
    q["partner_value_multi_code"] = pn_rows.count()
    return j.join(pn_rows.select(*KEY), list(KEY), "left_anti"), q

def build(ctx):
    m = {k: {} for k in ("l1_rows", "l1_duplicate_versions", "version_conflict", "inactive_rows", "l1_max_updated_at")}
    am_raw, mp_raw = ctx.input("amenity"), ctx.input("map")
    m["l1_max_loaded_at"] = max(x for x in (am_raw.agg(F.max("_loaded_at")).first()[0],
                                            mp_raw.agg(F.max("_loaded_at")).first()[0], "") if x is not None)
    am = latest(am_raw, ("amenity_id", "lang"), "amenity", m).persist()
    mp = latest(mp_raw, ("enum_map_id",), "amenity_map_source", m).persist()
    ctx.cached = getattr(ctx, "cached", []) + [am, mp]
    miss_map, miss_am = full_gate(ctx.current_target(), am, mp)
    if miss_map or miss_am:
        raise QualityGateError(f"full_gate: thiếu enum_map_id={miss_map}, (amenity_id, lang)={miss_am}; giữ từ điển cũ")
    m["inactive_rows"] = {"amenity": am.where("NOT is_active").count(), "amenity_map_source": mp.where("NOT is_active").count()}
    a, p = am.where("is_active"), mp.where("is_active")
    langs = a.select("lang").distinct()
    m["orphan_map_rows"] = (p.crossJoin(langs)
                            .join(a.select("enum_group_code", "enum_code", "lang"), ["enum_group_code", "enum_code", "lang"], "left_anti").count())
    j = (p.alias("p").join(a.alias("a"), ["enum_group_code", "enum_code"])
         .select(F.col("p.source").alias("source_name"), "p.map_type", "p.enum_map_value", "enum_group_code", "enum_code",
                 "a.lang", F.col("enum_group_code").isin(*CATEGORY_GROUPS).alias("is_category"),
                 *[f"a.{c}" for c in VALUE_COLS], "p.enum_map_id", "a.amenity_id"))
    out, m["quarantined_rows"] = quarantine(j)
    out = out.select(*OUT_COLS)
    m["category_rows"] = out.where("is_category").count()
    m["amenity_rows"] = out.where("NOT is_category").count()
    if m["category_rows"] + m["amenity_rows"] == 0:
        raise QualityGateError("dau_ra_rong: từ điển ra 0 dòng")
    m["sector_label_conflicts"] = (out.groupBy("business_sector_code", "lang")
                                   .agg(F.countDistinct("business_sector").alias("n")).where("n > 1").count())
    ctx.metrics.update(m)
    return out
```

Notes for Main:
- Check the imports (`Window`) against what `NB_LIB` already imports.
- `run_node`'s `finally` unpersists the frames in `ctx.cached`.
- `dictselftest`: live keys {m1, m2} and latest map {m1}. Assert that `full_gate(...) == (1, 0)` and that the gate path raises `QualityGateError`. Then exit.

## 13. Alternatives

| Decision | Selected | Rejected and why |
|---|---|---|
| Pipeline shape | Sequential ForEach over a fixed cfg, filtered by `p_tables` | Static chains with `Completed` (can report false success; restricted by repo tests). `Switch` (banned). Invoke per table (extra artifacts) |
| Technical columns | `text` literals in the query, plus `_pipeline_run_id` as an additional column | All three as additional columns: NULL is not expressible |
| `Copy_L1` mode | `OverwriteSchema` (probed) | `Overwrite` (not probed) |
| pm DDL | Repository DDL equal to the Copy output | Copy-created tables: the lookups and `plan_run` need the tables first |
| ENR wake-up | `PM_MASTER_CHANGED` | Backstop timer (latency). Time window (misses slow commits). Ctrl row from the master pipeline (no Spark) |
| Full gate | Inside `build` | Library change (blast radius) |
| Portal schema in SQL files | One `SET LOCAL search_path` line; unqualified names | Qualified names everywhere (D-99 repeated about 20 times; easy to miss one). psql `-v` variable (not expanded inside `DO $$` bodies; an unset variable becomes literal text) |
| Portal hash (D-100) | Recommend generated. The fallback is explicit with a CHECK | Explicit without a CHECK: the backend can store a wrong hash, so UNIQUE stops protecting the business key. `concat_ws` in a generated column: not immutable, rejected by PostgreSQL |
| `updated_at` (D-101) | Recommend a `BEFORE INSERT OR UPDATE` trigger | Backend-set: any missed write path is silently lost for incremental loads. UPDATE-only trigger: a backend-supplied stale INSERT timestamp can fall behind the watermark |
| Grants | Runbook template; no DELETE or TRUNCATE for the backend | In the DDL file: role names differ per environment and must not be invented. A DELETE-blocking trigger: redundant with grants, and owners can drop triggers anyway |
| CHECK constraints | `source`/`map_type` pairing only | `lang` CHECK (conflicts with D-10). `enum_code` prefix CHECK (not proven for every business-category value). FK from map to amenity (per-`lang` grain, §4) |
| ID defaults | `gen_random_uuid()::text` on all ids (author input), plus a backend contract | No default on `amenity_id`/`policy_id`: safer for D-73, but it contradicts the author input. The risk is mitigated by the contract and the seed check |

## 14. Security

- **Credentials.** The Fabric portal connection holds the credentials. Connection ids are template parameters. No GUIDs or secrets in the JSON.
- **Read role.** `USAGE` plus `SELECT` on 3 tables only. P07 proves it has no write privilege.
- **Backend role.** `SELECT`, `INSERT`, `UPDATE`; no `DELETE` or `TRUNCATE`; not the table owner, so no `ALTER`.
- **Team Data role.** Owns the tables, runs the DDL and seed, and is not used by Fabric.
- **Interpolation.** I4. The `v_portal_schema` regex is enforced by a test. `p_tables` only filters.
- **SQL files.** No role names, passwords, or personal data. The seed holds master labels only.
- **Trigger function.** `SET search_path = pg_catalog` blocks search-path hijacking.
- **Dictionary node.** Uses portal text as data, never as SQL.

## 15. Rollout, rollback, forward recovery

Rollout order: §16. Schedules stay off until the stop point that enables them.

Rollback (no DROP):
- **Portal DDL or seed on DEV, before any Fabric read:** whether to reset is a user decision. If approved, Team Data runs the reset by hand, outside the repository files. This task contains no DROP.
- **Portal after Fabric reads:** forward only (`is_active = false`, new rows, or an ALTER patch file reviewed by Team Data).
- **Master pipeline:** disable the schedule.
- **Dictionary:** under the ENR lock, set the 2 inbound edges to `is_active = 0` (runbook SQL, `gldprdddlpy` lock pattern). The gate becomes inert.
- **Gate:** redeploy the previous `PL_VV_TRANS_SLV_TO_ENR_15M.json` from git.

Forward recovery:
- Portal data errors: fix on the portal.
- Lost bronze or L1: `p_full_reload = true`.
- Node bug: fix it, then run with `p_force`.
- A missed edit (D-63 or backend bypass): `p_full_reload = true`.

## 16. Implementation plan, probes, and stop points

- **Local rows that do not depend on S1** (edit rows 4–7, 9, 11a, 12a, 13, 14 without the S1 test, 16, 17).
- **STOP S1 (user decision + evidence).**
  - The user fills in D-99, D-100, and D-101 in `decision.md`.
  - Team Data runs P06 (§5.7.6) and stores `evidence/results/p06_portal_catalog.txt`.
  - D-99 must be consistent with P06.
  - S1 blocks:
    - row 1 (portal DDL);
    - rows 2–3 (seed generator flags and the generated SQL);
    - row 8 (`v_portal_schema` default);
    - rows 11b and 12b (the doc sentences that name D-99/D-100/D-101);
    - the S1-dependent tests in rows 14–15.
  - Recommendations: D-99 `public` (if P06 is clean), D-100 generated, D-101 trigger.
- **Local rows after S1:** rows 1–3, 8, 11b, 12b, and the S1 tests, then the full local test run.
- **S2 (runtime, portal DEV).**
  - The admin creates the schema if it is not `public`.
  - Team Data runs the DDL and stores `r00_portal_ddl.txt`.
  - The admin applies the §5.7.4 grants.
  - P07 runs through the Fabric connection (result appended to r00).
  - Team Data runs the seed and stores `r01_seed.txt`.
  - **Stop if any check fails.**
- **STOP S3 (evidence) P04.** Copy Append from the portal into the Spark-created scratch table `brz_pm_ddl_probe`. Pass: Succeeded, with the schema unchanged. This blocks running `pmddlpy` on the real names.
- **S4 (runtime).** Run `pmddlpy` on DEV. Wait until the endpoint shows the 7 tables.
- **STOP S5 (evidence) P02/P03.** The gate SQL through the `lh_vv_ctrl` connection (blocks row 10), and the Lookup SQL on the endpoint (blocks the pipeline deploy).
- **S6 (runtime).** Deploy the master pipeline. Run `p_full_reload = true`. **Stop:** R4 (V2) must pass for all 3 tables. Then:
  - an idle run (3 skips);
  - one DEV edit, which loads only that window and proves the trigger: `updated_at` advanced to server time;
  - R5.
- **S7 (runtime).** Deploy the notebook. Run `p_selftest = true` (V6). Then a DRY_RUN: 2,436 rows (1,134 / 1,302), quarantine 0, orphans 0.
- **S8 (runtime).** Run `pmedgepy`. Deploy row 10. Watch 2 ENR cycles (`PM_MASTER_CHANGED`, then `NO_DATA`). Enable the 30-minute schedule.
- **STOP S9 (user decision).** `r04_step4_compare.md` (round-1 queries (a) and (b)). The user approves.

## 17. Verification

Local:
- `python -m pytest tests/test_initial_ddl_contract.py tests/test_pm_master_ingest_contract.py tests/test_portal_master_seed.py tests/test_pipeline_precheck_contract.py -q`

Tests:
- `test_initial_ddl_contract.py`:
  - `test_table_inventory_matches_sources` (30);
  - `test_columns_match_sources`;
  - `test_pipeline_config_rows_match_sources` (105);
  - `test_pm_l1_equals_bronze_contract`;
  - `test_pm_dictionary_ddl_contract`;
  - `test_pm_edges_two_active_two_inactive`;
  - `test_pmddlpy_self_contained`: no `p_apply` or `to_bool`; has preflight, `IF NOT EXISTS`, and post-verify.
- `test_pm_master_ingest_contract.py`:
  - `test_pm_pipeline_shape`, `test_pm_guard_and_queries`, `test_pm_no_guid_no_credentials`, `test_pm_expression_calls_binary`, `test_pm_p_tables_not_interpolated`;
  - `test_pm_cols_match_portal_ddl` (I12);
  - `test_pm_portal_schema_variable`: a variable, not a parameter; regex; checked in `Validate_Binding`;
  - `test_dict_node_contract`, `test_dict_d35_only_here`, `test_enr_gate_pm_reason`.
- `test_portal_master_seed.py`:
  - `test_seed_counts`, `test_seed_ids_shared_across_lang`, `test_seed_snake_examples`, `test_seed_hash_formula`, `test_seed_sql_single_transaction_and_checks`, `test_seed_quotes_escaped`;
  - `test_seed_hash_parity_sample`;
  - `test_portal_ddl_contract`:
    - exactly 41 columns, in model order, with model nullability;
    - the PK, UNIQUE, CHECK, and index names in §3.2 item 9;
    - one `BEGIN`/`COMMIT`;
    - exactly one `search_path` line;
    - no `DROP`, `GRANT`, `ALTER`, `CREATE SCHEMA`, or `concat_ws` inside a `GENERATED` clause;
    - the variant matches D-100 and D-101 in the ledger;
  - `test_portal_schema_consistent` (I13).

Runtime evidence in `evidence/results/`:
- p06, r00 (DDL plus P07), r01 (seed);
- P02–P04;
- R4 (V2), R5 (including the trigger proof);
- V6 self-test;
- DRY_RUN and first RUN `qg_json`;
- the gate reasons over 2 cycles;
- r04.

Then run `python scripts/vv.py run-gate 20261208-amenity-policy-master-ingest`.
