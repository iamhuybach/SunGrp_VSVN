RESULT: PASS

## Main brief

### Decision
- Migrate existing Fabric tables in place. `gld_*_info` and `gld_*_amenity` (4 tables): backup with manifest, DROP, CREATE exact DDL, one `INSERT…SELECT` from the backup with old→new mapping. `slv_poi_amenity` and `gld_*_multi_lang` (3 tables): one `ALTER ADD COLUMNS … AFTER`. The copied old `row_hash` forces exactly one rehash on the next node or legacy run.
- Multi_lang labels: the gold node reads `slv_ref_dictionary_amenities` through a new GLD_30M edge. One `BEGIN_LABEL_RULE` block, byte-identical in the node and the legacy notebook. Precedence per architecture A-2 (D-05, D-06, D-97).
- Silver carries `category_group_code` and `category_group`; on a value conflict silver stops and legacy drops the key. The `d13py` pre-check requires P01 = 0.
- PostgreSQL: one transaction. Recreate `apps.srv_poi_amenity`; `DROP COLUMN IF EXISTS business_category_code` on info; `ADD COLUMN` ×2 on multi_lang. Needs the T3 inputs B-1..B-3.
- Record A-1..A-10 (architecture §3) in `decision.md` as D-08 onward. Add `tests/test_poi_media_amenity_contract.py` and `docs/context/mapping_gld_srv_poi_multi_lang.md` to `scope.files` first.

### Invariants Main must preserve
- Keys: info (`poi_id`); multi_lang (`poi_id`,`lang`); amenity (`poi_id`,`amenity_group`,`amenity`,`lang`); `slv_poi_amenity` key unchanged. `poi_id` never holds a language.
- No `business_category_code` in any gold info DDL, `OUT_COLS`, `ENT_COLS`, legacy info output or PG DDL. Node info: `business_category` = entity `business_category_code`.
- `init_tables`, `INIT_SPECS` (+`load_origin`), `d13constpy` new lists, NodeSpec `OUT_COLS`/`pk` and PG `CREATE` agree on names, order, types and keys (minus gold-only columns).
- A label is NULL only if its code is NULL, or the code is neither in the dictionary nor `other`. Relations are aggregated to unique keys before the join; row counts never change from the label joins.
- Nothing is dropped or altered before every touched table has a valid `_bak_20261211` with its manifest. All writes run under the three `wm_flow__` locks (ENR_15M → GLD_30M → GLD_1H), with `_refresh` before each write.
- The amenity fill keeps `count == vv.bak.rows`, the distinct key count equals the count, and the renamed live key set equals the backup's.
- A second `d13py` run is all SKIP; second forced node runs update 0 rows; a second legacy RUN is all `NOT_COMMITTED`.
- The Copy Job stays paused until the Phase B transaction has committed and the T3 mapping and API are deployed.
- Node MERGE never soft-deletes `LEGACY_INIT` rows; legacy never changes pipeline rows.
- The `BEGIN_LABEL_RULE`…`END_LABEL_RULE` text is identical in `srvmlbuild` and `lgppure`.

### Edit list
| # | file | anchor | change | done-when |
|---|---|---|---|---|
| 0 | `.ai/tasks/…/task-state.yaml` | `scope.files` | add `tests/test_poi_media_amenity_contract.py`, `docs/context/mapping_gld_srv_poi_multi_lang.md` | `vv.py` validate PASS |
| 1 | `notebooks/NB_SLV_POI_AMENITY.ipynb` | `d1amenmatch` | `VALUE_COLS` += `category_group_code`,`category_group` | conflict test passes |
| 2 | same | `d1amenbuild`, `d1amenmd` | `DICT_COLS`, `_values`, agg `min` + `countDistinct` over 5 cols, `OUT_COLS` (arch §8), `null_value_cols` += 2 cols | `OUT_COLS` = `init_tables` minus tech |
| 3 | `notebooks/NB_GLD_SRV_POI_AMENITY.ipynb` | `srvamenitybuild`, `srvamenitymd` | one select-rename (arch §10), new `OUT_COLS`/`pk`, guard on `enum_group_code` in the target | `pk` test |
| 4 | `notebooks/NB_GLD_SRV_POI_INFO.ipynb` | `srvinfobuild`, `srvinfomd` | `ENT_COLS[4]` = `business_category_code` aliased `business_category`; drop trailing code from `ENT_COLS`/select/`OUT_COLS`; guard | no-code-column test |
| 5 | `notebooks/NB_GLD_SRV_POI_MULTI_LANG.ipynb` | `srvmlbuild`, `srvmlmd` | add arch §9 block; `BASE_COLS`; labels after union via entity codes; input `dict` (required); warns; guard | block-identical + inputs tests |
| 6 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` | `init_tables` | 4 specs per arch §8 | DDL test |
| 7 | same | `init_seed_ctrl`, `init_md` | add the dictionary → multi_lang GLD30 edge tuple | edge test |
| 8 | `notebooks/NB_SETUP_GLD_INIT_DDL.ipynb` | `gidspecs` | info, multi_lang, amenity specs | `INIT_SPECS` test |
| 9 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` | `lgppure` | add arch §9 block verbatim | identical test |
| 10 | same | start checks after `load_origin` checks (`lgpmain` top) | stop with `ddl_hint("d13py")` on old schemas | guard test |
| 11 | same | `lgpmain` info stage (after code compute) | `business_category` = code; drop code column; sector `lower(trim)` / NULL; `sector_normalized_n` | test |
| 12 | same | `lgpmain` multi_lang stage | `codes` (node-owned `INFO_FQ` ∪ `info_src`), `old_cat` per (`poi_id`,`lang`), `with_labels(..., "_old_cat")`, count guard, `summary.multi_lang.label` | PLAN shows the counters |
| 13 | same | `lgpmain` amenity stage, `lgpmd` | `values`/`collect_set` += category cols; rename; new `am_key` | key test |
| 14 | `notebooks/NB_CREATE_DDL.ipynb` | new `d13md`, `d13constpy` (after `amdictdroppy`) | constants and `fill_select` (arch §11) | constants tests |
| 15 | same | new `d13py` | state machine, pre-checks incl. `cg_conflict_n`, backups, ADD, REWRITE, edge, before/after JSON (arch §11) | fresh env = all SKIP |
| 16 | same | new `d13rbmd`, `d13rbpy`; one line in `amcutmd` | guarded rollback (arch §12); "do not rerun `amcutpy`" | guard test |
| 17 | `sql/postgres/gld_srv_serve.pg.sql` | whole file | save the `FILE:` block verbatim | PG tests |
| 18 | `tests/*` (7 files) | arch §23 test names | add or update | `pytest` green |
| 19 | `docs/context/mapping_gld_srv_poi_{info,amenity,multi_lang}.md` | field mapping sections | new columns, rules A-2, A-3 | reviewer reads |
| 20 | task `runtime-runbook.md`, `evidence/plan.md`, `decision.md` | — | arch §25, probes P01–P04, A-1..A-10 | gate validates |

### Order and stop points
1. Edit rows 0–20, then run the tests. STOP for local verification and reviewers per the gates.
2. Preconditions: cutover S4 approved (RUN 10.2 done); schedules and Copy Job paused; locks free.
3. Probes P01–P03. **STOP S1 (evidence):** P01 must be 0; otherwise a user decision before deploy.
4. Deploy all notebooks. Run `d13constpy` + `d13py` → `r01_d13.json`; rerun → all SKIP.
5. Installers in PLAN mode (`NB_SETUP_GLD_INIT_DDL` / `NB_SETUP_INITIAL_DDL` `p_apply=false`) agree → `r02`.
6. Forced ENR `slv_poi_amenity`, then GLD_30M info + multi_lang, then GLD_1H amenity.
7. Legacy `gld_init` PLAN→RUN, then `gld` PLAN→RUN; rerun RUN → `NOT_COMMITTED`.
8. Checks R-D13-1..8; forced reruns update 0 rows. **STOP S2 (user):** approve; decide step-12 timing (A-10).
9. **STOP S3 (evidence, T3):** B-1 (Copy Job maps by name, new key, amenity full reload), B-2 (dependants), B-3 (API build), P04 baseline.
10. Phase B: PG backup → transaction → T3 mapping → API deploy → enable Copy Job → one cycle → R11-D13.
11. Step 12: re-enable schedules and Copy Job. **STOP S4 (user):** S6 `amdictdroppy` yes or no.

### Tests and verification
- Run: `python -m pytest -q tests/test_initial_ddl_contract.py tests/test_gld_init_legacy_poi_sandbox_contract.py tests/test_gld_srv_poi_contract.py tests/test_srv_poi_serving_contract.py tests/test_legacy_gold_poi_init_contract.py tests/test_poi_amenity_contract.py tests/test_poi_media_amenity_contract.py`, then `python -m pytest -q tests`.
- New tests:
  - `test_d13_init_tables_target_columns`, `test_d13_seed_dictionary_edge_multi_lang`
  - `test_d13_init_specs_match_init_tables_plus_owner`
  - `test_d13_node_out_cols_match_ddl`, `test_d13_info_has_no_business_category_code`, `test_d13_multi_lang_reads_dictionary`
  - `test_d13constpy_new_cols_equal_installers`, `test_d13constpy_fill_covers_new_columns`, `test_d13_rollback_cell_guarded`
  - `test_d13_pg_matches_gold_minus_gold_only`, `test_d13_pg_amenity_primary_key`, `test_d13_pg_migration_note_present`
  - `test_d13_label_rule_block_identical`, `test_d13_label_precedence_constants`
  - `test_d13_legacy_amenity_key_renamed`, `test_d13_legacy_info_drops_code_column`, `test_d13_legacy_schema_guard_hint`
  - `test_d13_value_cols_include_category_group`, `test_d13_aggregate_conflicts_category_group`, `test_d13_silver_out_cols_and_null_check`
- Updated tests: `test_spec_values`, `test_build_columns_match_ddl` (read `d13constpy` `AMENITY_NEW`, not `amcutpy`).
- Runtime: R-D13-1..8 (Fabric) and R11-D13 (PostgreSQL), as defined in arch §23.

### Read only if needed
- §3 Decisions taken by this design → rows 5, 9, 11–13, 17, 20
- §4 Alternatives and trade-offs → rows 14–16, 17
- §8 Target column lists → rows 2, 3, 6, 8, 14
- §9 Label rule block → rows 5, 9, 12
- §10 Component changes → rows 1–13
- §11 Migration cells → rows 14, 15
- §12 Rollback cell → row 16
- §13 Ordering, §17 Retry and recovery, §21 Rollback and forward recovery, §24 Probes, §25 Runbook requirements → row 20 and stop points
- §23 Verification → row 18

# Architecture: 20261211-d13-label-code-contract

Inputs: `request.md`, `model-design.md` (MD), `decision.md` D-01..D-07, and the cutover task's `runtime-runbook.md` steps 10 to 13 (named by the request). Repo facts come from `NB_GLD_SRV_POI_AMENITY` `srvamenitybuild`, `NB_GLD_SRV_POI_MULTI_LANG` `srvmlbuild`, `NB_GLD_SRV_POI_INFO` `srvinfobuild`, `NB_SLV_POI_AMENITY` `d1amenmatch`/`d1amenbuild`, `NB_SETUP_GLD_INIT_DDL` `gidspecs`/`gidplan`, `NB_SETUP_INITIAL_DDL` `init_tables`/`init_seed_ctrl`, `NB_CREATE_DDL` `amcutpy`/`legacyidpy`/`lgpnamepy`, `NB_SETUP_LEGACY_GOLD_POI` `lgppure`/`lgpmain` (info, multi_lang and amenity stages), `NB_LIB_TRANSFORM_SLV_GLD` `sql_merge_target`, and `sql/postgres/gld_srv_serve.pg.sql`. Grain, keys and column semantics are cited from MD `## Entities and grain`, `## Keys` and `## Columns`; this document does not redefine them.

## 1. Scope

- Silver `slv_poi_amenity`: add `category_group_code` and `category_group` (D-03).
- Gold `gld_srv_poi_info`, `gld_srv_poi_multi_lang`, `gld_srv_poi_amenity`, and their `gld_init_*` copies: the code/label contract of MD `## Columns`.
- DDL installers (`NB_SETUP_INITIAL_DDL`, `NB_SETUP_GLD_INIT_DDL`), plus a one-time migration and rollback for existing Fabric tables in `NB_CREATE_DDL` (new cells `d13md`, `d13constpy`, `d13py`, `d13rbmd`, `d13rbpy`).
- `NB_SETUP_LEGACY_GOLD_POI`, both `p_scope` values.
- One new control edge: `PL_VV_TRANS_SLV_TO_GLD_30M`, `slv_ref_dictionary_amenities` → `gld_srv_poi_multi_lang`.
- `sql/postgres/gld_srv_serve.pg.sql` (final `apps` schema and its migration note) and the PostgreSQL DEV Phase B.
- Cutover runbook steps 12 and 13 (D-14). S6 (`amdictdroppy`) is asked of the user only.
- Contract tests and the mapping docs.

**Scope additions Main must make in `task-state.yaml` before editing:**

- `tests/test_poi_media_amenity_contract.py`: it asserts the old amenity `pk` and treats `amcutpy` `TABLE_COLS` as the current amenity DDL (`test_build_columns_match_ddl`, lines 101–129), so it would fail.
- `docs/context/mapping_gld_srv_poi_multi_lang.md`: it gains two columns.

## 2. Non-goals

- `services/data-serving-service` and the Copy Job configuration (T3; MD item 15). This design states only what T3 must provide (§13, stop S3).
- `slv_ref_dictionary_amenities`, `slv_poi_entity_non_enrich`, `NB_LIB_TRANSFORM_SLV_GLD`, and design-lock D-01..D-97.
- Production rollout. This task is DEV only; production repeats the runbook in its own window (§20).
- Adding `story`, `local_tips` or `review_summary` to `apps.srv_poi_multi_lang` (MD item 13; see A-6).
- `ctrl_cfg_schema_registry`: it seeds only bronze source schemas (`init_cfg_*` cells; no row names any table touched here). Not applicable: no registry row describes these tables (MD item 1).

## 3. Decisions taken by this design (Main records them in `decision.md` as D-08 onward)

| ID | MD item | Decision |
|---|---|---|
| A-1 | 6 | **Option A.** `NB_GLD_SRV_POI_MULTI_LANG` reads `slv_ref_dictionary_amenities` (a silver read, so allowed) through a new GLD_30M edge. The label rule is one code block (`BEGIN_LABEL_RULE`/`END_LABEL_RULE`), duplicated byte-for-byte into `NB_SETUP_LEGACY_GOLD_POI` `lgppure`; a test enforces that the two copies are identical. Option B (persist labels in silver) is rejected in §4. |
| A-2 | 12, 11 + D-05/D-06 | **Relations.** Sector relation keyed (`business_sector_code`, `lang`), label `min(business_sector)` over all live rows of both `is_category` values (D-97). Category relation keyed (`business_sector_code`, `enum_code`, `lang`) over live `is_category = true` rows, label `min(enum_label)`. The sector is part of the key because the entity and legacy codes are both derived within the POI's sector (D-69, D-07). Both relations are aggregated before the join. **Precedence.** `business_sector_label` = sec[sector, lang] → sec[sector, en] → `'other'` if sector = `other` → NULL. `business_category_label` = cat[sector, code, lang] → sec[code, lang] (D-92 fallback code is a sector code) → *legacy old label for that lang (legacy rows only, D-06)* → cat[sector, code, en] → sec[code, en] → `'other'` if code = `other` → NULL. A NULL code always gives a NULL label. |
| A-3 | 8 | Legacy `business_sector` = `lower(trim(poi_master.business_sector))` of the chosen row, or NULL when blank. This is the same normalisation the D-07 lookup already uses, so `info.business_sector` and `amenity.business_sector` hold the same dictionary code. PLAN reports `sector_normalized_n`. |
| A-4 | 10 | **Positions.** Amenity follows MD `## Columns` (codes and key first, then labels). Multi_lang labels go after `review_summary` and before `row_hash` in gold and init. In `apps` they go after `experience` in the repo `CREATE` and at the physical end in migrated DBs (A-9). `slv_poi_amenity` adds its two columns after `enum_label`. Info drops `business_category_code`. |
| A-5 | 4 | **`category_group` conflict and nullability.** `category_group_code` and `category_group` join the per-key `VALUE_COLS`. Silver stops on conflict (`value_cols_conflict`, QualityGateError); legacy drops the key and counts it in `label_drop_n`. Both columns are nullable in DDL; silver `block_checks` `null_value_cols` adds them, which works because the dictionary columns are NOT NULL. `d13py` pre-checks the dictionary conflict (P01) so the ENR_15M flow cannot start failing after deploy. |
| A-6 | 13 | `apps.srv_poi_multi_lang` gains only the two labels. `story`, `local_tips` and `review_summary` stay gold-only, as in today's repo. |
| A-7 | — | **Fabric migration method.** `gld_*_info` and `gld_*_amenity` (4 tables) are recreated: backup with manifest, DROP, CREATE with the exact DDL, then one `INSERT … SELECT` from the backup that maps old columns to new. `slv_poi_amenity` and `gld_*_multi_lang` (3 tables) get one `ALTER TABLE … ADD COLUMNS (… AFTER …)`. Old `row_hash` values are copied as they are. Because the hashed JSON contains column names (MD `row_hash` rows), they can never equal a new hash, so the next node or legacy run rehashes every row exactly once. |
| A-8 | — | **Migrated-row values before the first rerun.** Info `business_category` ← old `business_category_code`. Amenity `amenity_group` ← `enum_group_code`, `amenity` ← `enum_code`, `amenity_group_label` ← `amenity_group`, `amenity_label` ← `enum_label`; `category_group` and `category_group_label` are NULL. Multi_lang labels are NULL. The forced node runs and the legacy RUN fill them. |
| A-9 | 9 | **PostgreSQL.** One transaction: recreate `apps.srv_poi_amenity` (key change); `ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code` (DEV never got the column); `ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN` ×2, placed physically at the end. Precondition: the Copy Job maps by column name (B-1); otherwise stop. |
| A-10 | — | **Step 12 timing.** The default follows D-08/D-14: pipeline schedules and the Copy Job stay paused until Phase B passes. Stop S2 offers the user an alternative: re-enable the pipeline schedules after the Fabric proof, keeping only the Copy Job paused until Phase B. This is safe because `apps` is protected by the paused Copy Job; it needs a user decision because it changes D-08. |

## 4. Alternatives and trade-offs

**Fabric migration: rename in place (Delta column mapping) vs recreate and refill (selected) vs recreate empty and recompute.**

- *Column mapping:* `delta.columnMapping.mode = 'name'` allows RENAME/DROP COLUMN as atomic metadata commits. However, it upgrades the table protocol (reader 2 / writer 5), which can break the Copy Job, the SQL analytics endpoint and Direct Lake readers. The repo avoids it: `enrgldpy` rewrites, and the note at `NB_CREATE_DDL` line 2722 calls column mapping a manual exception. Rejected.
- *Overwrite with `overwriteSchema`:* a single commit, but nullability and table properties of the written schema come from the DataFrame, so the NOT NULL key columns can be lost and `gidplan`/`schema_diff` would then report a mismatch. Rejected.
- *Recreate empty and recompute (the `amcutpy` precedent):* loses `created_at`, the soft-deleted history and the `LEGACY_INIT` rows until the legacy RUN, so the R11 counts against `apps` could not match. Rejected.
- *Recreate and refill from the manifest backup (selected):* exact DDL, keeps every row and its timestamps, and goes through the same backup/manifest path the D-10 precedent already proved. Cost: three commits per table, with a window in which the table is missing or empty. That window is safe because schedules and the Copy Job are paused and all three flow locks are held. Every intermediate state is recognisable, so a rerun resumes it (§11).

**Multi_lang labels: gold reads the dictionary (A) vs silver persists labels (B).**

- B needs a new silver table, or per-`lang` columns on a `poi_id`-grained entity, which is a grain mismatch. That is a larger silver change than the user approved (D-03 covers only `slv_poi_amenity`).
- The label precedence (D-05 `en` fallback, the `'other'` literal, D-06 legacy label) is presentation logic owned by this one gold table, which AGENTS.md §7 allows. The only reused part is the D-97 aggregation, and it is kept to one text block enforced by a test.
- A adds one silver edge and no gold → gold read. Selected.

**Category relation key with or without the sector.** Without the sector, an `enum_code` repeated across sectors would give an arbitrary `min` label. With the sector, a code that does not belong to the POI's sector misses the category relation, falls to the sector relation, and otherwise is reported as `label_missing`. Selected: with the sector (A-2).

**PostgreSQL multi_lang: ADD COLUMN (selected) vs recreate for exact physical order.** Recreating needs a full reload through a Copy Job whose mode is unknown (B-1), and it loses rows that were soft-deleted earlier. ADD COLUMN keeps every row. The order difference is already a documented precedent in the PG header ("Nạp dữ liệu phải theo tên cột").

## 5. Invariants

- I-1 **Keys.** `poi_id` never contains a language. Keys: info (`poi_id`); multi_lang (`poi_id`, `lang`); amenity (`poi_id`, `amenity_group`, `amenity`, `lang`); `slv_poi_amenity` (`poi_id`, `enum_group_code`, `enum_code`, `lang`), unchanged.
- I-2 **Amenity rename.** The amenity rename is 1-1: the set of live keys after migration and before any node run equals the backup's live keys, renamed. The fill keeps the row count (`count(fq) == vv.bak.rows`) and the keys distinct.
- I-3 **Info codes.** No `business_category_code` column exists in any gold info table, the info `OUT_COLS`, the PG DDL, or the legacy info output. For node rows, `business_category` = entity `business_category_code` and `business_sector` = entity `business_sector`.
- I-4 **Label nullability.** A label is NULL only if its code is NULL, or the code is neither in the dictionary nor `other` (counted as `*_label_missing`).
- I-5 **Same contract everywhere.** Repo DDL (`init_tables`, `INIT_SPECS`, the `d13constpy` target lists), NodeSpec `OUT_COLS`/`pk`, the legacy output (built by `to_target` from the target's own columns), and the PG `CREATE` agree on names, order, types and keys, minus gold-only columns.
- I-6 **No early destructive step.** Nothing is dropped or altered before every table touched has a valid `_bak_20261211` with its manifest. Every write happens under the three `wm_flow__` locks taken by the cell (ENR_15M → GLD_30M → GLD_1H).
- I-7 **One rehash.** After the forced reruns, a second forced node run updates 0 rows, a second legacy RUN reports every stage `NOT_COMMITTED`, and a second `d13py` reports every item `SKIP`.
- I-8 **Copy Job stays paused.** The Copy Job does not run from `d13py` until the Phase B transaction has committed and the T3 mapping and API are in place.
- I-9 **Ownership.** Node MERGE never soft-deletes `LEGACY_INIT` rows. Legacy writes never change pipeline rows (`sql_merge_target` `owner_col`, `legacy_upsert_sql`).
- I-10 **Shared label rule.** The `BEGIN_LABEL_RULE` block is identical in the node and the legacy notebook.

## 6. State ownership

| State | Writer | Notes |
|---|---|---|
| `slv_poi_amenity` rows | `NB_SLV_POI_AMENITY` (ENR_15M) | Schema change by `d13py` only |
| `gld_srv_poi_*` pipeline rows (`load_origin` NULL) | Gold nodes (GLD_30M info and multi_lang; GLD_1H amenity) | |
| `gld_srv_poi_*` `LEGACY_INIT` rows; all `gld_init_*` rows | `NB_SETUP_LEGACY_GOLD_POI` (`gld` / `gld_init`) | |
| Schemas of the 7 tables, `_bak_20261211` tables, the new edge row | `d13py` / `d13rbpy` | |
| `wm_flow__` locks | Lib flows; `d13py`/`d13rbpy` (prefix `d13-`, `d13rb-`); legacy `gld` (GLD_30M) | |
| `apps.srv_poi_*` schema | Phase B transaction (human, `psql`) | |
| `apps` rows | Copy Job (T3 configuration) | |

## 7. Grain and keys

Unchanged; see MD `## Entities and grain` and `## Keys`. The relations joined to multi_lang are unique on their keys (`groupBy` before the join), so the joins cannot multiply rows. The legacy stage keeps its existing `ml_src.count() != n_ml` guard. The node relies on the lib's pk-duplicate check before MERGE.

## 8. Target column lists

- **`slv_poi_amenity`:** `poi_id`, `business_sector`, `enum_group_code`, `enum_code`, `lang`, `amenity_group`, `enum_label`, `category_group_code`, `category_group`, `row_hash`, `created_at`, `updated_at`, `deleted_at`. Silver `OUT_COLS` = the first 9.
- **`gld_srv_poi_amenity`:** `poi_id STRING NOT NULL`, `business_sector`, `category_group`, `amenity_group STRING NOT NULL`, `amenity STRING NOT NULL`, `lang STRING NOT NULL`, `category_group_label`, `amenity_group_label`, `amenity_label`, `row_hash`, `created_at`, `updated_at`, `deleted_at` (+ `load_origin` in the migrated table and in init). `OUT_COLS` = the first 9; `pk` = (`poi_id`, `amenity_group`, `amenity`, `lang`).
- **`gld_srv_poi_multi_lang`:** today's list with `business_sector_label`, `business_category_label` inserted after `review_summary`. `OUT_COLS` = today's 12 + the 2 labels.
- **`gld_srv_poi_info`:** today's `init_tables` list without `business_category_code`. `OUT_COLS` drops its last item.
- **`gld_init_*`:** the same as gold + `load_origin` last, as in `INIT_SPECS` today.
- **`apps`:** see the `FILE:` block.

## 9. Label rule block (verbatim in both notebooks)

This is used by edit rows 5 and 8. Comments are in Vietnamese (AGENTS.md §1).

```python
# BEGIN_LABEL_RULE
# [THÊM 11/12] 20261211-d13-label-code-contract: nhãn theo lang của mã ngành / mã loại (D-05, D-06, D-97, A-2).
# Bản giống hệt: NB_GLD_SRV_POI_MULTI_LANG id:srvmlbuild và NB_SETUP_LEGACY_GOLD_POI id:lgppure (test giữ khớp).
OTHER_CODE = "other"
FALLBACK_LANG = "en"
SECTOR_LABEL_ORDER = ("_sec_lang", "_sec_en", "_sec_other")
CATEGORY_LABEL_ORDER = ("_cat_lang", "_catsec_lang", "_cat_legacy", "_cat_en", "_catsec_en", "_cat_other")
LABEL_DICT_COLS = ("business_sector_code", "business_sector", "enum_code", "enum_label", "lang", "is_category")


def label_relations(d):
    """d: dòng live của từ điển. Trả (sec, cat); mỗi khoá đúng một dòng (gộp trước join, D-97)."""
    sec = (d.groupBy(F.col("business_sector_code").alias("_k_code"), F.col("lang").alias("_k_lang"))
            .agg(F.min("business_sector").alias("_label")))
    cat = (d.where(F.col("is_category"))
            .groupBy(F.col("business_sector_code").alias("_k_sector"), F.col("enum_code").alias("_k_code"),
                     F.col("lang").alias("_k_lang"))
            .agg(F.min("enum_label").alias("_label")))
    return sec, cat


def _rel_join(left, rel, out, keys):
    r = F.broadcast(rel.select(*[F.col(k).alias(out + k) for k, _v in keys], F.col("_label").alias(out)))
    cond = None
    for k, v in keys:
        term = F.col(out + k) == v
        cond = term if cond is None else cond & term
    return left.join(r, cond, "left").drop(*[out + k for k, _v in keys])


def with_labels(df, sec, cat, sector_col, category_col, legacy_col=None):
    """Thêm business_sector_label, business_category_label theo cột lang của dòng. Không đổi số dòng."""
    s, c, lang, en = F.col(sector_col), F.col(category_col), F.col("lang"), F.lit(FALLBACK_LANG)
    out = _rel_join(df, sec, "_sec_lang", [("_k_code", s), ("_k_lang", lang)])
    out = _rel_join(out, sec, "_sec_en", [("_k_code", s), ("_k_lang", en)])
    out = _rel_join(out, cat, "_cat_lang", [("_k_sector", s), ("_k_code", c), ("_k_lang", lang)])
    out = _rel_join(out, cat, "_cat_en", [("_k_sector", s), ("_k_code", c), ("_k_lang", en)])
    out = _rel_join(out, sec, "_catsec_lang", [("_k_code", c), ("_k_lang", lang)])
    out = _rel_join(out, sec, "_catsec_en", [("_k_code", c), ("_k_lang", en)])
    legacy = (F.when(c.isNotNull() & (F.trim(F.col(legacy_col)) != ""), F.col(legacy_col))
              if legacy_col else F.lit(None).cast("string"))
    out = (out.withColumn("_sec_other", F.when(s == OTHER_CODE, F.lit(OTHER_CODE)))
              .withColumn("_cat_other", F.when(c == OTHER_CODE, F.lit(OTHER_CODE)))
              .withColumn("_cat_legacy", legacy))
    return (out.withColumn("business_sector_label", F.coalesce(*[F.col(x) for x in SECTOR_LABEL_ORDER]))
               .withColumn("business_category_label", F.coalesce(*[F.col(x) for x in CATEGORY_LABEL_ORDER]))
               .drop(*SECTOR_LABEL_ORDER, *CATEGORY_LABEL_ORDER))
# END_LABEL_RULE
```

The node passes no `legacy_col`, so `_cat_legacy` is NULL and drops out of the precedence. In legacy, `legacy_col` carries the old per-`lang` `business_category` (D-06).

**Metrics.** Node: `ctx.warn` for `multi_lang_sector_label_missing` (sector code non-null, label null), `multi_lang_category_label_missing`, and `multi_lang_label_en_fallback` (label came from an `_en` slot). Legacy: the same three numbers plus `category_from_legacy_n` in `summary["multi_lang"]["label"]`.

## 10. Component changes

**`NB_SLV_POI_AMENITY`**

- `d1amenmatch`: `VALUE_COLS` += `category_group_code`, `category_group`. `aggregate_conflicts` follows automatically.
- `d1amenbuild`:
  - `DICT_COLS` += both columns; `_values` selects both;
  - the aggregation adds `F.min` for both and includes both in `countDistinct` (`_n`);
  - `OUT_COLS` per §8;
  - the `block_checks` `null_value_cols` SQL adds `OR category_group_code IS NULL OR category_group IS NULL`;
  - update `d1amenmd`.
- Key, inputs and edges are unchanged.

**`NB_GLD_SRV_POI_AMENITY` `srvamenitybuild`**

- `build` = one select:
  - `poi_id`, `business_sector`;
  - `category_group_code` AS `category_group`;
  - `enum_group_code` AS `amenity_group`;
  - `enum_code` AS `amenity`;
  - `lang`;
  - `category_group` AS `category_group_label`;
  - `amenity_group` AS `amenity_group_label`;
  - `enum_label` AS `amenity_label`.

  This is a single `select` over input columns, so the name swaps cannot collide.
- `OUT_COLS` and `pk` per §8.
- Guard: if the target exists and has `enum_group_code`, raise `ConfigError("… chạy d13py của NB_CREATE_DDL")`.
- Update `srvamenitymd`.

**`NB_GLD_SRV_POI_INFO` `srvinfobuild`**

- `ENT_COLS`: replace `business_category` with `business_category_code` at index 4, and drop the trailing `business_category_code`.
- In the `build` select, replace `*ENT_COLS[:5]` with `*ENT_COLS[:4], F.col("business_category_code").alias("business_category")`, and remove `F.col("business_category_code")` near `cover_blob_url`.
- `OUT_COLS` drops its last item.
- `ENTITY_OUT_COLS` is unchanged: it mirrors the entity.
- Guard: if the target has `business_category_code`, raise `ConfigError` (run `d13py`).
- Update `srvinfomd` line 20.

**`NB_GLD_SRV_POI_MULTI_LANG` `srvmlbuild`**

- Add the §9 block at the top of the cell.
- `BASE_COLS` = today's `OUT_COLS`; `_i18n_only` and P1 keep using `BASE_COLS`.
- `OUT_COLS = BASE_COLS + ("business_sector_label", "business_category_label")`.
- `_require(ent, ("poi_id", "source_name", "business_sector", "business_category_code"), …)`.
- `d = ctx.input("dict")` (live rows); require `LABEL_DICT_COLS`.
- After `p1.unionByName(p2)`:
  1. left-join `ent.select("poi_id", F.col("business_sector").alias("_sc"), F.col("business_category_code").alias("_cc"))` on `poi_id`;
  2. `with_labels(…, "_sc", "_cc")`;
  3. emit the warn counts;
  4. `.select(*OUT_COLS)`.
- `SPEC.inputs` += `"dict": "slv_ref_dictionary_amenities"`; `required_inputs` += `"dict"`.
- Guard: if the target lacks `business_category_label`, raise `ConfigError` (run `d13py`).
- Update `srvmlmd`.
- Before coding, Main checks in the lib how `ctx.input` maps roles to edges and whether a missing `wm_e__` row is created on first read. `amcutpy` deleted `wm_e__` rows and the flows recovered, which indicates on-demand creation. If the lib needs a seeded watermark row, seed it in `d13py` the way `init_seed_write` `_merge_watermark` does.

**`NB_SETUP_INITIAL_DDL`**

- `init_tables`: four specs per §8 (`slv_poi_amenity`, gold info, multi_lang, amenity), with comments `[SỬA 11/12] 20261211-d13-label-code-contract`.
- `init_seed_ctrl`: add `(_GLD30, _S, 'slv_ref_dictionary_amenities', _G, 'gld_srv_poi_multi_lang', 1, 1, 'RECOMPUTE', None, None, 'NB_GLD_SRV_POI_MULTI_LANG')`.
- `init_md`: add a line.

**`NB_SETUP_GLD_INIT_DDL` `gidspecs`:** the three specs per §8, with the `[SỬA]` comment. The rest is unchanged: `gidplan` keeps blocking `EXISTS_MISMATCH`, and existing init tables are migrated by `d13py`.

**`NB_SETUP_LEGACY_GOLD_POI`**

- `lgppure`: add the §9 block verbatim.
- `lgpconst` / start checks: after the `load_origin` checks, stop with `ddl_hint("d13py")` if any of these holds:
  - `INFO_FQ` has `business_category_code`;
  - `ML_FQ` lacks `business_category_label`;
  - `AMENITY_FQ` lacks `amenity`.
- **Info stage.** After `business_category_code` is computed:
  - `business_category` = the computed code (overwrite);
  - drop `business_category_code`;
  - `business_sector` = `F.when(sector_blank, NULL).otherwise(lower(trim(business_sector)))` (A-3);
  - add `summary.info.category_code.sector_normalized_n`.

  The `CMP` and `cross_lang_diff_n` logic runs earlier and is unchanged.
- **Multi_lang stage**, after the existing enriched joins and before `present_counts`:
  1. `codes` = `INFO_FQ` live rows with `load_origin IS NULL`, selecting (`poi_id`, `business_sector` → `_sc`, `business_category` → `_cc`); union `info_src` codes anti-joined on those `poi_id`. This is the same "info after RUN" view the existing parent logic uses.
  2. `old_cat` = `pm` joined to `mp` on `pm.poi_id = mp.legacy_poi_id`, grouped by (`mp.poi_id`, `pm.lang`), with `min` of non-blank `pm.business_category` as `_old_cat`. Metric `legacy_label_multi_n` counts keys with more than one distinct value.
  3. `ml_src = with_labels(ml_src.join(codes, "poi_id", "left").join(old_cat, ["poi_id", "lang"], "left"), sec, cat, "_sc", "_cc", "_old_cat")`, where `sec, cat = label_relations(DICT.where(deleted_at IS NULL))`.
  4. Re-assert the row count (existing pattern); drop the helper columns. `to_target` picks the label columns by name.
- **Amenity stage:**
  - `values` += `category_group_code`, `category_group`;
  - the `collect_set` struct adds both;
  - after `am_src`, select-rename as in the gold node;
  - `am_key` = (`poi_id`, `amenity_group`, `amenity`, `lang`) for `stale_count` and `write_insert_only`;
  - `label_drop_n` is computed before the rename (same key values).
- `lgpmd`: update line 14.

**`NB_CREATE_DDL`:** new cells after `amdictdroppy` (§11, §12). `amcutmd` gets one line: "after `d13py`, `amcutpy` stops on DRIFT; do not rerun it".

## 11. Migration cells `d13constpy` + `d13py`

`d13constpy` holds only constants and pure functions, so tests can `exec` it.

```python
# [THÊM 11/12] 20261211-d13-label-code-contract: hằng số migration (không ghi).
BAK = "_bak_20261211"
FLOWS = ("PL_VV_TRANS_SLV_TO_ENR_15M", "PL_VV_TRANS_SLV_TO_GLD_30M", "PL_VV_TRANS_SLV_TO_GLD_1H")
LEASE_MINUTES = 90
S, G = "lh_vv_silver.dbo", "lh_vv_gold.dbo"
DICT_FQ = f"{S}.slv_ref_dictionary_amenities"
INFO_OLD = [...]      # init_tables gld_srv_poi_info hiện tại (còn business_category_code) + ('load_origin','STRING')
INFO_NEW = [...]      # §8 + ('load_origin','STRING'); test: == init_tables + load_origin == INIT_SPECS
AMENITY_OLD = [...]   # = amcutpy TABLE_COLS gld_srv_poi_amenity
AMENITY_NEW = [...]   # §8 + load_origin
REWRITE = {           # fq: (old_cols, new_cols, fill {cột mới: cột nguồn trong bak | None}, key)
    f"{G}.gld_srv_poi_info": (INFO_OLD, INFO_NEW, {"business_category": "business_category_code"}, ("poi_id",)),
    f"{G}.gld_init_srv_poi_info": (INFO_OLD, INFO_NEW, {"business_category": "business_category_code"}, ("poi_id",)),
    f"{G}.gld_srv_poi_amenity": (AMENITY_OLD, AMENITY_NEW, AMENITY_FILL, ("poi_id", "amenity_group", "amenity", "lang")),
    f"{G}.gld_init_srv_poi_amenity": (AMENITY_OLD, AMENITY_NEW, AMENITY_FILL, ("poi_id", "amenity_group", "amenity", "lang")),
}
AMENITY_FILL = {"category_group": None, "amenity_group": "enum_group_code", "amenity": "enum_code",
                "category_group_label": None, "amenity_group_label": "amenity_group", "amenity_label": "enum_label"}
ADD = {  # fq: (old_cols, [(cột, kiểu, AFTER)])
    f"{S}.slv_poi_amenity": (SLV_AM_OLD, [("category_group_code", "STRING", "enum_label"),
                                          ("category_group", "STRING", "category_group_code")]),
    f"{G}.gld_srv_poi_multi_lang": (ML_OLD, [("business_sector_label", "STRING", "review_summary"),
                                             ("business_category_label", "STRING", "business_sector_label")]),
    f"{G}.gld_init_srv_poi_multi_lang": (ML_INIT_OLD, [...same...]),
}
INIT_SET = tuple(fq for fq in (*REWRITE, *ADD) if ".gld_init_" in fq)
EDGE = ("PL_VV_TRANS_SLV_TO_GLD_30M", "slv_ref_dictionary_amenities", "gld_srv_poi_multi_lang")
EDGE_TEMPLATE_SRC = "slv_poi_entity_non_enrich"   # copy các trường còn lại từ cạnh cùng pl/trg này


def fill_select(new_cols, fill):
    """SELECT list cho INSERT từ bak: cột mới <- cột nguồn cùng tên, hoặc theo fill; None -> NULL đúng kiểu."""
    out = []
    for name, dtype in new_cols:
        src = fill.get(name, name)
        typ = dtype.replace(" NOT NULL", "")
        out.append(f"CAST(NULL AS {typ}) AS `{name}`" if src is None else f"`{src}` AS `{name}`")
    return out
```

Old-column note:

- `ML_OLD` / `ML_INIT_OLD` = today's names. The state check uses names only; positions come from `AFTER`.
- The state of a REWRITE table compares name sets.
- The `fill` mapping must cover every new column whose name is absent from the old set; a test asserts this.

`d13py` flow. Copy `_create_sql`, `_exists`, `_names`, `_count`, `_schema_hash`, `_version`, `_bak_info`, `_bak_issue`, `_backup`, `_require_bak`, `_acquire`, `_release` and `_refresh` from `amcutpy`, with `LOCK = "d13-" + uuid` and `BAK` from `d13constpy`.

1. Acquire the `FLOWS` locks in order, inside `try`/`finally: _release(held)`.
2. **State per table.**
   - REWRITE:
     - `OLD` (names = old set);
     - `MISSING` (needs a valid backup unless it is in `INIT_SET` and `init_absent`);
     - `NEW_EMPTY` (names = new, count 0, backup rows > 0);
     - `NEW` (names = new, and there is no backup or count = `vv.bak.rows`);
     - otherwise `DRIFT`.
   - ADD: `OLD` (no added column), `NEW` (all added columns, type string); otherwise `DRIFT`.
   - `init_absent` = every `INIT_SET` table missing and without a backup. A partially absent init set without backups is an issue.
   - Edge: `ABSENT` (0 rows), `DONE` (1 row, `is_active = 1`); otherwise an issue. The template edge must be exactly 1 row.
3. **Pre-checks; stop before any write with `Dừng trước khi ghi: …`:**
   - `gld_srv_poi_info` exists;
   - no `DRIFT`;
   - each existing backup is valid (`_bak_issue`, with `source_old` = state `OLD`);
   - the dictionary has `category_group_code`, `category_group`, `business_sector` and live `is_category` {true, false};
   - **`cg_conflict_n = 0`**: live `is_category = false` rows grouped by (`business_sector_code`, `enum_group_code`, `enum_code`, `lang`) with `countDistinct(category_group_code, category_group) > 1`.

   Print `{"d13": "before", …}` with states, counts, backups, edge rows and `cg_conflict_n`.
4. **Backups.** For every table in state `OLD` without a backup, `_backup`; then `_require_bak` for every `OLD` table. No ALTER or DROP happens before all of them pass.
5. **ADD.** For each `OLD` table: `_refresh()`, then one `ALTER TABLE fq ADD COLUMNS (`a` STRING AFTER `x`, `b` STRING AFTER `a`)`.
6. **REWRITE**, per table:
   - `OLD` → `_require_bak`, `_refresh`, `DROP TABLE`;
   - then `MISSING` → `CREATE` (exact new DDL, `PROPS`);
   - then `NEW_EMPTY` (or just created) with backup rows > 0 → `_refresh`, `INSERT INTO fq (cols) SELECT fill_select(...) FROM fq_bak`;
   - then verify `count == vv.bak.rows` and that the distinct key count equals the count, else raise.
7. **Edge.** If `ABSENT`: `_refresh`, then insert one row copied from the template, with `src_tbl` replaced and a new `id` allocated the way the most recent edge cell does (`pmedgepy`). Verify `DONE`.
8. **After.** Snapshot; every table `NEW` (or absent under `init_absent`) and the edge `DONE`, else raise. Print `{"d13": "after", …}` and save it as `evidence/results/r01_d13.json`.

On an environment freshly built from `NB_SETUP_INITIAL_DDL` and `NB_SETUP_GLD_INIT_DDL`, every item is `NEW`/`DONE` and the cell writes nothing.

## 12. Rollback cell `d13rbpy`

- Guard: `CONFIRM = ""`; the cell raises unless it equals `"D13_ROLLBACK"`, which prevents an accidental run-all.
- Same locks.
- Pre-check: every table that exists or is missing has a valid backup (`_bak_issue(…, False)`); otherwise stop before writing.

Order:

1. Edge: set `is_active = 0` for the `EDGE` row.
2. For each of the 7 tables: `_refresh`; DROP if it exists; CREATE with the **old** DDL; `INSERT INTO fq SELECT <old cols> FROM fq_bak`; verify count = `vv.bak.rows`.

DROP + CREATE + INSERT is used for the ADD tables too, so rollback does not depend on Delta history surviving VACUUM. Print a before/after JSON (`r09_d13_rollback.json`). Backups are kept.

## 13. Ordering (runtime)

Each step is a runbook step; "STOP" means Main does not continue without the named input.

0. **Preconditions.**
   - Cutover S4 approved: RUN 10.2 and R10 done ("Chạy RUN 10.2 trước").
   - Schedules for ENR_15M, GLD_30M and GLD_1H paused, and the Copy Job paused (D-08).
   - Three `wm_flow__` locks free.
   - Repo tests green.
1. **Probes P01–P03** (read-only, §24). **STOP S1 (evidence):** P01 = 0; otherwise a user decision on the conflict rule before any deploy.
2. Deploy all changed notebooks in one Git sync. Nothing runs, because the schedules are paused.
3. `NB_CREATE_DDL`: run `d13constpy`, then `d13py`, saving `r01_d13.json`. Rerun `d13py`: all `SKIP`.
4. Installer agreement:
   - `NB_SETUP_GLD_INIT_DDL` `p_apply=false` `p_target_ws=sgr_visitvn_dev`: all 6 `EXISTS_OK`, `source_drift` empty for the 3 changed tables;
   - `NB_SETUP_INITIAL_DDL` `p_apply=false`: no schema diff for the 4 changed tables and the edge present.

   Save as `r02_installers.json`.
5. Silver: a manual ENR_15M run with `p_force_nodes=slv_poi_amenity`.
6. Gold: GLD_30M with `p_force_nodes=gld_srv_poi_info,gld_srv_poi_multi_lang`; GLD_1H with `p_force_nodes=gld_srv_poi_amenity`. Silver must come first, or gold amenity rehashes twice.
7. Legacy, after step 6 because the `gld` scope reads node-owned info codes:
   - `p_scope=gld_init`: PLAN → Main reviews → RUN;
   - `p_scope=gld`: PLAN → review → RUN with the PLAN `pins`;
   - rerun RUN `gld` with the same pins: all stages `NOT_COMMITTED`.
8. Runtime checks R-D13-1..8 (§23). Rerun steps 5 and 6 forced: 0 rows updated. **STOP S2 (user):** approve the Fabric results, and decide step-12 timing (A-10).
9. **STOP S3 (evidence from T3):**
   - B-1: Copy Job mapping is by name, excludes gold-only columns, uses the new amenity key and write mode, and can full-reload amenity into an empty table;
   - B-2: the list of `apps` dependants;
   - B-3: an API build that reads the new columns;
   - P04 PostgreSQL baseline.
10. **Phase B** (PostgreSQL DEV), with the Copy Job still paused:
    1. Back up `apps.srv_poi_amenity` as `apps.srv_poi_amenity_bak_20261211` and compare counts.
    2. Run the transaction in the PG header note (`BEGIN` … `COMMIT`).
    3. T3 applies the Copy Job mapping and key.
    4. Deploy the API (T3).
    5. Enable the Copy Job and run one cycle.
    6. R11-D13; save `r05_phase_b.txt`.
11. **Step 12:** re-enable the pipeline schedules and the Copy Job schedule (or earlier, per the S2 decision).
12. **STOP S4 (user):** S6 `amdictdroppy` yes or no; if yes, run it per the cutover runbook.

## 14. Transaction and commit boundaries

| Unit | Atomicity | Boundary |
|---|---|---|
| Backup CTAS + manifest | 2 commits; a missing manifest is detected (`_bak_issue`) and the backup must then be dropped by hand per runbook | Per table |
| ALTER ADD COLUMNS (2 columns) | 1 Delta commit | Per table |
| REWRITE | DROP, CREATE, INSERT = 3 commits; INSERT is all-or-nothing | Per table; resumable by state |
| Edge insert | 1 commit | After all tables are `NEW` |
| Node MERGE | 1 commit per node | Per node |
| Legacy RUN | 1 MERGE per stage (existing) | Per stage; `v_pre`/`v_post` in the summary |
| PG Phase B | 1 PostgreSQL transaction (transactional DDL) | All three `apps` tables together |
| Copy Job cycle | Per T3 configuration | Not controlled here |

## 15. Idempotency

- **`d13py`:** a state machine; `NEW`/`DONE` items are skipped, and a rerun after success writes nothing.
- **Nodes:** RECOMPUTE MERGE updates only rows whose `row_hash` changed (`sql_merge_target`). The second run updates 0 rows.
- **Legacy:** the upsert guard compares every mutable column including `row_hash`. The first RUN after migration updates every `LEGACY_INIT` row once; the second is `NOT_COMMITTED`.
- **PG:** the transaction is not rerunnable after success (the `CREATE` fails and the whole transaction rolls back, changing nothing). The runbook runs a pre-query first: `apps.srv_poi_amenity` has the column `amenity` → already done, skip.
- **`d13rbpy`:** rerunnable; each run rebuilds from the backup.

## 16. Concurrency

- `d13py`/`d13rbpy` hold the ENR_15M, GLD_30M and GLD_1H locks in fixed order (the same order as `amcutpy`). They refresh the lease before every write, and `_refresh` raises if a lock is lost.
- Legacy `gld` holds GLD_30M (existing behaviour; it also writes amenity, which the GLD_1H flow owns. This exposure is unchanged and covered by paused schedules plus manual sequencing).
- Manual forced runs go through the orchestrator, which takes the flow lock.
- During migration the SQL endpoint and Copy Job see a missing or empty table. This is acceptable in DEV with the Copy Job paused.
- Production must schedule a window (§20).

## 17. Retry, recovery and partial failure

| Failure point | State left | Recovery |
|---|---|---|
| Pre-check fails | Nothing written | Fix the cause; rerun |
| Backup CTAS fails or manifest missing | Partial `_bak` | Drop that `_bak` by hand (runbook), rerun |
| After some ALTERs or rewrites, before the end | Mix of `NEW`/`OLD`/`NEW_EMPTY` | Rerun `d13py`: resumes per state. Nodes stay unrun; new code would raise `ConfigError` on old targets |
| `INSERT` fill fails | `NEW_EMPTY` | Rerun: fills from the backup |
| Lock lost mid-cell | Raise; locks released in `finally` | Rerun after the other holder ends; manual unlock per the cutover runbook "Gỡ khoá thủ công" with prefix `d13-` |
| Silver stops on `value_cols_conflict` | Silver unchanged (no commit); gold has NULL category columns | P01 should prevent this. Forward: user decision on the rule; or rollback |
| Gold node fails | That node's table unchanged since migration | Rerun forced |
| Legacy RUN fails mid-stage | Earlier stages committed | Rerun RUN with the same pins (existing) |
| PG transaction fails | `apps` unchanged | Fix, retry |
| Copy Job cycle fails after Phase B | `apps` in the new schema, partly loaded | Pause the Copy Job, fix the mapping (T3), rerun the cycle; R11 decides |

## 18. Observability

- `d13py` before/after JSON: states, counts, backup manifests, edge rows, `cg_conflict_n`, `init_absent`.
- Node warnings: `multi_lang_*_label_missing` and `multi_lang_label_en_fallback`; silver `value_cols_conflict`.
- Legacy PLAN/RUN summary:
  - `info.category_code.sector_normalized_n`;
  - `multi_lang.label` {`sector_missing_n`, `category_missing_n`, `en_fallback_n`, `category_from_legacy_n`, `legacy_label_multi_n`};
  - `amenity.label_drop_n`, `dup_key_n`.
- `ctrl_log_table_run` rows for the forced runs (status, rows updated).
- Evidence files: `r01_d13.json`, `r02_installers.json`, `r03_nodes.json`, `r04_legacy_d13.json`, `r05_phase_b.txt`, plus `p01`–`p04` results.

## 19. Security

- No secrets or production extracts in artifacts. PostgreSQL credentials stay outside the repo; `psql` uses the operator's environment.
- Dynamic SQL in `d13py`/`d13rbpy` is built only from constants and catalog names (no user input). `CONFIRM` guards the rollback.
- The legacy `p_target_ws` validation is unchanged.
- No new grants. The `apps` transaction drops and recreates only the dependants on the B-2 list.

## 20. Rollout

- DEV only in this task, in the order of §13.
- Production follows the same runbook in a user-approved window, with the production legacy source (`p_target_ws=sgr_visitvn_prd_batch`) and production T3 inputs. That rollout is recorded as a follow-up, not executed here.
- The API (T3) and Phase B must ship in the same window: after Phase B the old API reads a schema it does not know, and after the first Copy cycle `business_category` holds codes.

## 21. Rollback and forward recovery

Forward recovery (fix the code, rerun the step) is preferred at every point. Rollback levels:

- **RB-1** (after `d13py`, no node runs yet): `d13rbpy`; redeploy the previous notebooks (revert the task commit with user approval); no reruns needed.
- **RB-2** (after node or legacy runs, before Phase B): RB-1 + forced runs with the old code (ENR `slv_poi_amenity`; GLD_30M info and multi_lang; GLD_1H amenity). `LEGACY_INIT` rows come back from the backups. `apps` is untouched (Copy Job paused).
- **RB-3** (after Phase B):
  1. Pause the Copy Job.
  2. PG reverse transaction: DROP the new `apps.srv_poi_amenity`; recreate it from the P04 `pg_dump -s` DDL; `INSERT … SELECT` from `apps.srv_poi_amenity_bak_20261211`; `ALTER TABLE apps.srv_poi_multi_lang DROP COLUMN business_sector_label, DROP COLUMN business_category_label`.
  3. RB-2.
  4. Revert the T3 mapping and API.
  5. One Copy cycle restores the info labels.

  Requires user approval.
- **Backup retention.** Keep `_bak_20261211` (7 Fabric tables, 1 PG table) until the user approves cleanup after the production rollout. Cleanup is a separate approved step.
- The task's `runtime-runbook.md` must list per table: backup name, rollback command, and forward recovery (AGENTS.md §8).

## 22. Implementation plan

1. Update `scope.files` (§1).
2. Edit the notebooks in the order of the Main brief edit list.
3. Save the PG file from the `FILE:` block.
4. Update the tests and docs.
5. Run the tests.
6. Write the task's `runtime-runbook.md` (§13, §17, §21, probes) and `evidence/plan.md`.
7. Record A-1..A-10 in `decision.md`.
8. Local verification gate, then reviewers.

## 23. Verification

**Static.** Add or update these tests (no Spark), then run `python -m pytest -q tests`:

- `tests/test_initial_ddl_contract.py`
  - `test_d13_init_tables_target_columns`: the four specs equal §8.
  - `test_d13_seed_dictionary_edge_multi_lang`.
- `tests/test_gld_init_legacy_poi_sandbox_contract.py`
  - `test_d13_init_specs_match_init_tables_plus_owner`.
- `tests/test_gld_srv_poi_contract.py`
  - `test_d13_node_out_cols_match_ddl` (info, multi_lang, amenity; `pk`).
  - `test_d13_info_has_no_business_category_code` (`OUT_COLS`, `ENT_COLS`, `init_tables`, `INIT_SPECS`, PG, `d13constpy` `INFO_NEW`).
  - `test_d13_multi_lang_reads_dictionary` (`SPEC.inputs`, `required_inputs`).
  - `test_d13constpy_new_cols_equal_installers` (`REWRITE`/`ADD` new lists equal `init_tables` + `load_origin`, and `INIT_SPECS`).
  - `test_d13constpy_fill_covers_new_columns` (every new column not in the old list is in `fill`).
  - `test_d13_rollback_cell_guarded` (`CONFIRM` check present).
- `tests/test_srv_poi_serving_contract.py`
  - `test_d13_pg_matches_gold_minus_gold_only`.
  - `test_d13_pg_amenity_primary_key`.
  - `test_d13_pg_migration_note_present`.
- `tests/test_legacy_gold_poi_init_contract.py`
  - `test_d13_label_rule_block_identical` (`srvmlbuild` vs `lgppure`).
  - `test_d13_label_precedence_constants` (`SECTOR_LABEL_ORDER`, `CATEGORY_LABEL_ORDER` per A-2).
  - `test_d13_legacy_amenity_key_renamed`.
  - `test_d13_legacy_info_drops_code_column`.
  - `test_d13_legacy_schema_guard_hint`.
- `tests/test_poi_amenity_contract.py`
  - `test_d13_value_cols_include_category_group`.
  - `test_d13_aggregate_conflicts_category_group` (two rows differing only in `category_group_code` → a conflict).
  - `test_d13_silver_out_cols_and_null_check`.
- `tests/test_poi_media_amenity_contract.py`
  - Update `test_spec_values` (new `pk`).
  - Update `test_build_columns_match_ddl` to read `d13constpy` `AMENITY_NEW` instead of `amcutpy`.

**Runtime (Fabric DEV; SQL in the runbook).**

- **R-D13-1.** `DESCRIBE` of the 7 tables equals §8 (names, types, nullability); every `_bak_20261211` exists with its manifest.
- **R-D13-2.** Before nodes: for each REWRITE table, count = backup rows, and the distinct key count = count. For amenity, the renamed live key set equals the backup's live key set.
- **R-D13-3.** Info: 0 node rows where `business_category` ≠ entity `business_category_code` or `business_sector` ≠ entity `business_sector`. Every non-null `business_sector` is a dictionary sector code or `other`.
- **R-D13-4.** Multi_lang:
  - label null ⇔ code null, or the code is in the `*_label_missing` counters;
  - for a sample of `lang`, `business_sector_label` = the dictionary `min(business_sector)`;
  - legacy rows with code `other` and an old label carry the old label (D-06).
- **R-D13-5.** Amenity:
  - `dup_key_n` = 0;
  - `category_group` non-null on live rows;
  - live count compared with the backup (difference explained by source changes, expected 0 with paused flows).
- **R-D13-6.** `slv_poi_amenity`: `category_group_code` and `category_group` non-null on live rows.
- **R-D13-7.** Idempotency: forced reruns update 0 rows; legacy second RUN `NOT_COMMITTED`; `d13py` rerun all `SKIP`.
- **R-D13-8.** Installers in PLAN mode agree (step 4).

**PostgreSQL R11-D13** (after one Copy cycle):

- `n` and `deleted_n` of `apps.srv_poi_info`, `apps.srv_poi_multi_lang` and `apps.srv_poi_amenity` equal the gold counts;
- the `apps.srv_poi_amenity` PK is (`poi_id`, `amenity_group`, `amenity`, `lang`);
- `information_schema.columns` shows no `business_category_code` and both labels present;
- the label non-null counts equal gold.

## 24. Probes

| ID | Where | Query intent | Blocks |
|---|---|---|---|
| P01 | Fabric SQL endpoint, silver | Live `is_category = false` dictionary rows, grouped by (`business_sector_code`, `enum_group_code`, `enum_code`, `lang`), having `count(DISTINCT concat_ws('\u001f', category_group_code, category_group)) > 1`. Report n and the top 20 | S1: deploy. Must be 0 (A-5) |
| P02 | Fabric | Distinct `lang` of `slv_enr_poi_info_multi_lang` and of i18n `locale` with no dictionary row for that `lang`; `en` coverage of sector and category codes | Informative for the expected `en_fallback` / `label_missing` counts at S2 |
| P03 | Fabric | Schemas and counts of the 7 tables; no `_bak_20261211`; three locks free; template edge exactly 1; new edge absent | Step 3 (baseline, `r00_d13_baseline.txt`) |
| P04 | PostgreSQL DEV | `pg_dump -s -t apps.srv_poi_amenity -t apps.srv_poi_info -t apps.srv_poi_multi_lang`; counts; `pg_depend` dependants (cross-check with B-2) | S3: Phase B and RB-3 |

## 25. Runbook requirements (Main writes `runtime-runbook.md`, in Vietnamese)

- Steps from §13 with stops S1–S4.
- Backup table list.
- §17 recovery table.
- §21 rollback levels with exact commands.
- Manual unlock for prefixes `d13-` / `d13rb-`.
- Evidence file names (§18).
- Cutover steps 12 and 13 moved here (D-14); the cutover runbook result table row "Phase B + R11 (S5)" points to this task.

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
-- DB đã có bảng trước 20261211-d13-label-code-contract (thay ghi chú của 20261210-amenity-consumer-cutover; D-14 của task đó: apps migrate một lần, thẳng tới schema cuối):
--   chỉ chạy trong cửa sổ phát hành API của task poi-amenity-api-enum-fields, theo runtime-runbook.md của task 20261211-d13-label-code-contract,
--   khi Copy Job đang dừng và đã có cấu hình Copy Job (map theo tên cột, khóa amenity mới) cùng danh sách đối tượng phụ thuộc.
--   Trước transaction: CREATE TABLE apps.srv_poi_amenity_bak_20261211 AS TABLE apps.srv_poi_amenity; so số dòng với bảng gốc.
--   Một transaction: BEGIN; gỡ đối tượng phụ thuộc theo danh sách; DROP TABLE apps.srv_poi_amenity; chạy đúng khối CREATE TABLE apps.srv_poi_amenity dưới đây;
--   ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code;
--   ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN business_sector_label text, ADD COLUMN business_category_label text;
--   tạo lại đối tượng phụ thuộc; COMMIT;
--   ADD COLUMN đặt hai cột nhãn ở cuối bảng (sau ingestion_ts): thứ tự vật lý khác CREATE TABLE dưới đây. Copy Job phải map theo tên cột.
--   Sau migration, apps.srv_poi_info.business_category đổi từ nhãn sang mã ở chu kỳ Copy Job đầu tiên: deploy API mới trước khi bật Copy Job.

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
    business_sector_label text,
    business_category_label text,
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
    category_group text,
    amenity_group text NOT NULL,
    amenity text NOT NULL,
    lang text NOT NULL,
    category_group_label text,
    amenity_group_label text,
    amenity_label text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id, amenity_group, amenity, lang)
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
