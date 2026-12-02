RESULT: PASS

## Main brief

### Decision
Build two new hand-run notebooks plus one contract test. Leave every existing notebook, pipeline, and ctrl row unchanged.
`NB_SETUP_GLD_INIT_DDL` creates the six `gld_init_*` tables. Their DDL is copied from the repo, it writes zero seed rows, and `p_apply="false"` is the default. This deviates from §2.1 on purpose (D-07).
`NB_SETUP_GLD_INIT_LEGACY_POI` is a copy of `NB_SETUP_LEGACY_GOLD_POI`. Its targets are the `gld_init_*` tables, it takes no `PL_VV_TRANS_SLV_TO_GLD_30M` flow lock, and it adds an allowlist write guard plus a check that the tables exist.
Conflicts C-1..C-4 are accepted as sandbox deviations (D-10). `load_origin` goes on the five serving tables, not on the map. `DICT_FQ` follows `TARGET_WS`.

### Invariants Main must preserve
- Writes go only to the six `{TARGET_WS}.lh_vv_gold.dbo.gld_init_*` FQs in `INIT_TARGETS`. No `gld_srv_`, `.gld_poi_legacy_id_map`, `ctrl_`, `flow_lock`, or `PL_VV_` appears in the new notebooks' code.
- Serving spec cols equal the `init_tables` cols of the source table plus `('load_origin','STRING',None)`. Map cols equal `legacyidpy` `MAP_COLS`. Nothing else is added.
- The keys and upsert flags of each `write_insert_only` call are identical to `lgpmain`.
- `gilhours`, `gilpure`, and `gilparams` are byte-identical to `lgphours`, `lgppure`, and `lgpparams`.
- `TARGET_WS` matches the IDENT pattern, equals the current workspace, and is not `sgr_visitvn_prd_batch`. Both notebooks check this.
- INIT has no ALTER, DROP, DELETE, TRUNCATE, UPDATE, MERGE, or INSERT. A mismatched existing table raises before DDL when `APPLY` is set.
- `p_apply=false` and `p_mode=PLAN` create no Delta version.
- No `slv_init` string appears anywhere in either new notebook.
- `git diff` on `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_LEGACY_GOLD_POI`, and `pipelines/` is empty.

### Edit list
| # | file | anchor | change | done-when |
|---|---|---|---|---|
| 1 | task-state.yaml scope.files | scope.files | Add `notebooks/NB_SETUP_GLD_INIT_DDL.ipynb`, `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb`, `tests/test_gld_init_legacy_poi_sandbox_contract.py` | All 3 paths are listed |
| 2 | decision.md | ## Quyết định hiện hành | Add rows D-07..D-10 (text in doc `## Decisions taken here`) | 4 rows present before any code edit |
| 3 | tests/test_gld_init_legacy_poi_sandbox_contract.py | new file | The 11 tests in doc `### Contract test` | File exists. Tests fail before steps 4–5 and pass after them. |
| 4 | notebooks/NB_SETUP_GLD_INIT_DDL.ipynb | `gidmd`, `gidparams`, `gidlib` | Markdown, `p_apply = "false"` + `p_target_ws = ""`, `%run NB_LIB_TRANSFORM_SLV_GLD` | Cells exist in that order |
| 5 | same | `gidspecs` | Content of doc `### gidspecs content`. Write all cols in full (verbatim from `init_tables`) + load_origin. Copy `_q`, `create_sql`, `schema_diff` verbatim. | parity tests pass |
| 6 | same | `gidplan` | Guards, `bind(WS)`, plan, `source_drift`, raise on `blocked and APPLY` (doc `### gidplan, gidddl, gidverify, gidexit`) | `test_init_print_only_default_and_order` passes |
| 7 | same | `gidddl`, `gidverify`, `gidexit` | CREATE only the tables marked `CREATE` under `APPLY`. Verify `schema_diff`. Summary JSON with `seed_rows: 0`. | `test_init_no_destructive_or_ctrl_sql` passes |
| 8 | notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb | `gilmd`, `gilparams`, `gillib`, `gilhours`, `gilpure` | Copy from `lgp*`. The markdown is rewritten for the sandbox. | `test_map_logic_cells_verbatim` passes for these cells |
| 9 | same | `gilconst` | Doc `### gilconst content`: six gld_init FQs, `INIT_TARGETS` + prefix guard, no `PL` | `test_map_constants_target_gld_init` passes |
| 10 | same | `gilmain` `write_insert_only` | M1: `if fq not in INIT_TARGETS:`. M2: delete `refresh_flow_lock(PL, EXEC)`. | `test_map_write_guard_allowlist` passes |
| 11 | same | `gilmain` preflight | M3: check that `INIT_TARGETS` + `DICT_FQ` exist before the load_origin loop. M4: guard messages point to `NB_SETUP_GLD_INIT_DDL`. | No `NB_CREATE_DDL` or `legacyidpy` text in gilmain |
| 12 | same | `gilmain` run body | M5 `EXEC = "gil-"`. M6 add `"targets"` to the summary. M7 remove `locked`/`acquire_flow_lock`. M8 remove the `finally:` release block. | `test_map_no_operating_target_or_lock` passes |
| 13 | docs/context/02_NAMING_CONVENTION.md | §1 table, §2.1 rules | Add the `gld_init_` prefix row. Add rule 9 (sandbox exception). Keep the §2.1 heading unchanged. | `test_roles_documented` still passes |
| 14 | docs/context/mapping_legacy_gold_to_gld_srv.md | preamble line 14; new `## Sandbox gld_init_*` | Fix the `load_origin` claim for amenity and media. Add the sandbox section. | Text matches doc `## Documentation edits` |
| 15 | runtime-runbook.md | whole file | Steps 1–8 of doc `### Runtime` | Includes the pre/post snapshot, both notebooks, and the idempotency re-runs |

### Order and stop points
1. Edit #1–#2. STOP (user decision) if the harness does not allow Main to amend scope.files. Ask the user to add the 3 paths.
2. Edit #3 (test first).
3. Edits #4–#7 (INIT notebook).
4. Edits #8–#12 (map notebook). Build it as a JSON copy of `NB_SETUP_LEGACY_GOLD_POI.ipynb`, then rename cell ids and apply M1–M8. Do not hand-retype the logic.
5. Edits #13–#14.
6. Run local verification. STOP if any test outside the new file fails; report the output.
7. Edit #15. STOP for runtime evidence: the user runs the runbook on Fabric DEV. The agent does not run anything.

### Tests and verification
- `python -m pytest tests/test_gld_init_legacy_poi_sandbox_contract.py -q`. Tests: `test_init_specs_six_gld_init_tables`, `test_init_serving_cols_match_initial_ddl`, `test_init_map_cols_match_legacyid`, `test_init_helpers_verbatim`, `test_init_keys_match_map_writes`, `test_init_print_only_default_and_order`, `test_init_no_destructive_or_ctrl_sql`, `test_map_constants_target_gld_init`, `test_map_no_operating_target_or_lock`, `test_map_write_guard_allowlist`, `test_map_logic_cells_verbatim`.
- `python -m pytest tests/test_legacy_gold_poi_init_contract.py tests/test_initial_ddl_contract.py tests/test_enr_poi_contract.py tests/test_gld_srv_poi_contract.py tests/test_srv_poi_serving_contract.py -q`
- `python -m pytest -q`
- `git diff --stat -- notebooks/NB_SETUP_INITIAL_DDL.ipynb notebooks/NB_CREATE_DDL.ipynb notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb pipelines/` (must print nothing)
- `python -c "import json,sys;[json.load(open(p,encoding='utf-8')) for p in sys.argv[1:]]" notebooks/NB_SETUP_GLD_INIT_DDL.ipynb notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb`
- Runtime proof: the user runs doc `### Runtime` steps 1–8 on DEV.

### Read only if needed
- `## Decisions taken here`, `## Alternatives` → rows 2, 4–7 (D-07 placement), 10–12 (D-09 no lock)
- `## Minimum seed` → row 7 (`seed_rows: 0`)
- `### gidspecs content` → row 5
- `### gidplan, gidddl, gidverify, gidexit` → rows 6–7
- `### gilconst content` → row 9
- `### gilmain edits` → rows 10–12
- `## Documentation edits` → rows 13–14
- `## Concurrency`, `## Partial failure`, `## Retry and recovery` → rows 10–12 and 15
- `### Contract test` → row 3
- `### Runtime` → row 15
- `## Rollback and forward recovery` → row 15

# Architecture — 20261202-gld-init-legacy-poi-sandbox

Inputs: `request.md`, `decision.md` D-01..D-06, `model-design.md`. No `proposal.md`, `problem-analysis.md`, or `requirements-analysis.md` exists. Grain, keys, columns, and lineage come from `model-design.md` `## Entities and grain`, `## Keys`, `## Columns`, `## Lineage`. This document does not redefine them. It decides placement, control flow, write safety, and verification, and it resolves `model-design.md` `## Conflicts and questions` C-1..C-4 and Q-1, Q-5.

## Scope

- New INIT notebook `notebooks/NB_SETUP_GLD_INIT_DDL.ipynb`. It creates the six `gld_init_*` tables in `<p_target_ws>.lh_vv_gold.dbo`. Default is print only (`p_apply = "false"`). Seed rows: zero (see `## Minimum seed`).
- New map notebook `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb`. It copies `NB_SETUP_LEGACY_GOLD_POI` with three changes: the targets are the six `gld_init_*` tables, there is no pipeline flow lock, and an allowlist write guard is added. Default is `p_mode = "PLAN"`.
- New contract test `tests/test_gld_init_legacy_poi_sandbox_contract.py`. It pins the DDL to the repo sources, the targets to `gld_init_*`, and the map logic to the original.
- Documentation edits: `docs/context/02_NAMING_CONVENTION.md` (§1 prefix row, §2.1 sandbox exception), `docs/context/mapping_legacy_gold_to_gld_srv.md` (preamble `load_origin` fact fix, sandbox section).
- Task artefacts: `decision.md` rows D-07..D-10 and `runtime-runbook.md`.
- Read-only spec sources, which stay unchanged: `NB_SETUP_INITIAL_DDL.ipynb` `id:init_tables`, `NB_CREATE_DDL.ipynb` `id:legacyidpy`, and `NB_SETUP_LEGACY_GOLD_POI.ipynb`.

Scope amendment required before editing: add `notebooks/NB_SETUP_GLD_INIT_DDL.ipynb`, `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb`, and `tests/test_gld_init_legacy_poi_sandbox_contract.py` to `scope.files`. Those paths are not in `scope.files` today.

## Non-goals

- No `slv_init_*` table. No silver table is written by either notebook. The map only reads `ref_dictionary_amenities` (D-05). Proof: the only silver reference in `id:lgpmain` is `spark.table(DICT_FQ)`, and every write goes through `write_insert_only` to a target FQ.
- No edits to `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_LEGACY_GOLD_POI`, pipeline JSON, `ctrl_*` rows, or operating `slv_*`/`gld_*` data.
- No per-source filter parameter (partner or google only). The request keeps the map logic unchanged (D-03). Each source can be analysed in the init tables by `source_name`.
- No new business columns. No new keys.
- The agent does not run either notebook on Fabric.

## Decisions taken here (Main records them in decision.md before code)

| ID | Decision | Resolves |
|---|---|---|
| D-07 | DDL for `gld_init_*` lives only in `NB_SETUP_GLD_INIT_DDL`. `NB_SETUP_INITIAL_DDL` and `NB_CREATE_DDL` stay unchanged. This is a deliberate deviation from `02_NAMING_CONVENTION.md` §2.1 rule 1: the tables are a hand-run sandbox, not part of the environment definition. The contract test enforces column parity with the repo DDL. | Q-5, §2.1 |
| D-08 | Notebook names are `NB_SETUP_GLD_INIT_DDL` (INIT) and `NB_SETUP_GLD_INIT_LEGACY_POI` (map), following the §2 pattern `NB_SETUP_<LUỒNG>`. | Q-1 |
| D-09 | The map notebook takes no `PL_VV_TRANS_SLV_TO_GLD_30M` flow lock and writes no `ctrl_*` row. Concurrency relies on Delta optimistic concurrency plus a single-operator rule in the runbook. | — |
| D-10 | Accepted deviations for a hand-run sandbox: (a) gold reads old gold and reads `gld_init_poi_legacy_id_map`, as in the original logic (C-1). (b) `load_origin STRING` (nullable, last column) is on all five `gld_init_srv_*` tables and not on the map. This follows `id:legacyidpy` `OWNER_TABLES` and is a technical column, not a business column (C-2, C-3). (c) `DICT_FQ` stays `{TARGET_WS}.lh_vv_silver.dbo.ref_dictionary_amenities` (C-4). | C-1..C-4 |

## Alternatives

| Option | Description | Verdict |
|---|---|---|
| A. Follow §2.1 literally | Add six specs to `init_tables` `TABLE_SPECS` and a patch cell to `NB_CREATE_DDL`. | Rejected. Every empty-environment bootstrap (DEV, PRD) would create sandbox tables. It changes `test_table_inventory_matches_sources` (`len(specs) == 23`) and touches two large shared notebooks. It also conflicts with D-01/D-02, which ask for a separate INIT notebook. |
| B. Self-contained INIT notebook with a literal copy of the specs and a parity test | Selected. | Smallest blast radius. The rollback is one notebook. Drift from the original DDL is caught statically by the test and at runtime by the `source_drift` report. |
| C. `CREATE TABLE … LIKE gld_srv_*` at runtime | Copy the schema from the live operating table. | Rejected. It copies live drift rather than the repo DDL, which the request forbids ("Copy them from the repository DDL"). Support for `LIKE` with 4-part names in Fabric is unproven, and it does not cover the map table's source. |
| D-lock-1. Keep the `PL_VV_TRANS_SLV_TO_GLD_30M` flow lock | As in the original. | Rejected. The lock writes `ctrl_mng_watermark` and blocks the scheduled 30M gold pipeline for the whole sandbox run, yet that pipeline never writes `gld_init_*`. |
| D-lock-2. New sandbox lock row | Seed a `ctrl` lock row. | Rejected. It adds a `ctrl` seed (out of scope, D-06) to protect tables that only one operator writes. |
| D-lock-3. No lock (selected) | Delta optimistic concurrency, plus the runbook rule "one operator, one run". | Accepted. The rationale is under `## Concurrency`. |

## Invariants

1. The INIT and map notebooks write only these six FQs: `{TARGET_WS}.lh_vv_gold.dbo.{gld_init_poi_legacy_id_map, gld_init_srv_poi_info, gld_init_srv_poi_multi_lang, gld_init_srv_poi_review, gld_init_srv_poi_amenity, gld_init_srv_poi_media_gallery}`.
2. The columns of each `gld_init_*` table match the repo DDL of its original table in name, type, nullability, and order: `init_tables` cols + `load_origin STRING` for the five serving tables, and `MAP_COLS` for the map. No column is added, removed, or retyped.
3. The keys are the `write_insert_only` tuples of `id:lgpmain` (`model-design.md` `## Keys`). The new map notebook uses the same tuples and upsert flags.
4. Old gold `sgr_visitvn_prd_batch.lh_vv_gold.dbo` is read at pinned versions only. `TARGET_WS` can never be `sgr_visitvn_prd_batch`.
5. `ref_dictionary_amenities` is read-only from `{TARGET_WS}.lh_vv_silver.dbo`. No `slv_init_*` name appears in either notebook.
6. Neither notebook contains `DROP`, `DELETE`, `TRUNCATE`, `ALTER`, `UPDATE` (outside the MERGE `WHEN MATCHED` of `legacy_upsert_sql`), `INSERT INTO`, `saveAsTable`, `.write`, `ctrl_`, `acquire_flow_lock`, `refresh_flow_lock`, `release_flow_lock`, or `PL_VV_`.
7. INIT with `p_apply = "false"` and map with `p_mode = "PLAN"` create no Delta version on any table.
8. Re-running INIT with apply is a no-op on matching tables. A table that exists but differs from the spec stops the run before any DDL and is never altered.
9. Re-running the map RUN with the same pins inserts zero rows into all six tables. Serving-table updates touch only rows with `load_origin = 'LEGACY_INIT'`.
10. `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_LEGACY_GOLD_POI`, and `pipelines/` have an empty diff.

## State ownership

| State | Owner (writer) | Readers |
|---|---|---|
| Six `gld_init_*` table definitions | `NB_SETUP_GLD_INIT_DDL` (create only) | map notebook preflight |
| Six `gld_init_*` rows | `NB_SETUP_GLD_INIT_LEGACY_POI` (the only writer) | user test queries |
| Old gold tables | not written | map notebook (pinned `VERSION AS OF`) |
| `ref_dictionary_amenities` | existing owners (`NB_SETUP_POI_AMENITY` / `NB_SETUP_INITIAL_DDL`), unchanged | map notebook |
| Operating `gld_srv_*`, `gld_poi_legacy_id_map` | scheduled pipeline and the original setup notebook, unchanged | INIT reads their schema only, for the drift report |
| `ctrl_*` | not touched | — |

No repo consumer finds gold tables by prefix: a grep for `startswith("gld_`, `LIKE 'gld_`, and `SHOW TABLES … gold` found no matches. A `gld_init_` name also does not match `gld_srv_`.

## Grain and keys

See `model-design.md` `## Entities and grain` and `## Keys`. They are unchanged here. Nullable key columns (Q-3: `poi_id` in review and media) are kept as in the original (D-04). The guard against duplicate keys before MERGE (`write_insert_only` `dup` check) stays.

## Minimum seed

Zero rows. The map builds every row from old gold. The amenity join reads the existing silver dictionary. No pipeline edge, watermark, or registry row applies (D-06). The minimum usable state is therefore the six empty tables with the full current schema, including `load_origin`, `poi_name`, `old_address`, `price_*`, `story`, `local_tips`, and `review_summary`. That is exactly what the map preflight requires. INIT reports `"seed_rows": 0`.

## Ordering

1. INIT `p_apply=false` (plan) → INIT `p_apply=true` → INIT `p_apply=true` again (idempotency check).
2. Map `PLAN` → the user reviews the `destination` and `enriched` decisions → map `RUN` with `p_pin_json` copied from the PLAN summary → map `RUN` again with the same pins.
3. Inside the map run, keep the original stage order: preflight → map compute → destination gate → enriched gate → write map → info → multi_lang → review → media → amenity. Every `USER_DECISION` gate runs before the first write.
4. Inside INIT: plan cell (all checks, blocking raise) → DDL cell → verify cell → exit cell.

## Transaction and commit boundaries

- INIT: one Delta commit per `CREATE TABLE IF NOT EXISTS`. There is no cross-table atomicity; a partial INIT is completed by re-running it.
- Map: one MERGE commit per target table, tagged `userMetadata = LEGACY_INIT:gil-<hex>`. `_commit_lookup` reconciles each commit (`COMMITTED`, `NOT_COMMITTED`, or `UNKNOWN`) against `v_pre`. There is no cross-table transaction, the same as the original.

## Idempotency

- INIT: `CREATE TABLE IF NOT EXISTS`. A table that exists and matches the spec is `EXISTS_OK` and gets no DDL. A table that exists but differs is `EXISTS_MISMATCH`, which stops the run under apply; it is never altered.
- Map: the map table uses `insert_only_sql`. The serving tables use `legacy_upsert_sql`, which inserts new keys and updates `LEGACY_INIT` rows only. With the same pins, a re-run inserts 0 rows. Business columns stay equal; `updated_at` and `row_hash` are rewritten on matched `LEGACY_INIT` rows, the same as the original. The `claim_null` branch is inert because every init-table row carries `load_origin = 'LEGACY_INIT'`.

## Concurrency

- The scheduled pipelines do not read or write `gld_init_*`, so they cannot conflict with these notebooks.
- Two concurrent map RUNs: each MERGE reads the whole target (no partition), so a concurrent commit to the same table makes Delta reject the second one with `ConcurrentAppendException`. That notebook fails, and a re-run converges under `## Idempotency`. Duplicate keys cannot be committed.
- INIT running at the same time as the map: the map preflight requires all six tables to exist. If they do not exist yet, the map fails before writing.
- Runbook rule: one operator runs one notebook at a time.

## Retry and recovery

Re-run the same notebook with the same parameters. For the map, reuse the `pins` from the failed run's printed summary as `p_pin_json`, so the retry reads the same old-gold versions. No cleanup is needed between attempts.

## Partial failure

| Failure point | State left | Recovery |
|---|---|---|
| INIT after k of 6 CREATEs | k tables exist | Re-run INIT apply. The k tables are `EXISTS_OK` and the rest are created. |
| Map preflight or USER_DECISION gate | no write | Fix the input or decide, then re-run. |
| Map after the map write, before info | map rows only | Re-run. The map inserts 0 rows and the serving tables fill in. |
| Map at the amenity stage (for example, dictionary unreadable) | map, info, multi_lang, review, and media written | Fix the input and re-run. Inserts are 0 for the done tables and amenity is filled. The new preflight checks that `DICT_FQ` exists before the first write, which narrows this case. |
| Commit status `UNKNOWN` (history error) | unknown | Re-run. The MERGE is idempotent. |

## Observability

- INIT prints and exits with JSON `{status, apply, target_ws, plan{table: CREATE|EXISTS_OK|EXISTS_MISMATCH}, created[], source_drift{table: [] | issues | "SOURCE_ABSENT"}, seed_rows: 0}`.
- Map prints and exits with the original `summary` plus `targets`, and `failed_stage` on error. Per table, the summary carries `candidates`, `to_insert`, `inserted`, `v_pre`, `v_post`, and `commit`. Delta history carries `LEGACY_INIT:gil-<hex>`.
- The runbook captures the operating-table and `ctrl` lock-row versions before and after, as proof of no side effects.

## Security

- `p_target_ws` must match `[A-Za-z][A-Za-z0-9_]*`, must equal the current workspace name, and must not be `sgr_visitvn_prd_batch`. Both notebooks check this. This guards against SQL injection through FQ interpolation and against writing to the old PRD workspace.
- `p_pin_json` values are cast to `int` before `VERSION AS OF`, as in the original.
- No secrets and no external calls. Cross-workspace reads of old gold use the existing access.

## Rollout

The user imports both notebooks into the Fabric DEV workspace and runs them by hand from `runtime-runbook.md`. No pipeline or schedule change. Not promoted to PRD by this task.

## Rollback and forward recovery

- Rollback: the user drops the six `gld_init_*` tables by hand (`DROP TABLE IF EXISTS …`, run outside the notebooks) and removes the two notebooks from the workspace. Operating tables need no rollback because they are untouched.
- Forward recovery for bad sandbox data: `RESTORE TABLE <gld_init_x> TO VERSION AS OF <v_pre>` using the `v_pre` from the summary, or drop the tables and run INIT and map again.
- Code rollback: `git revert` the task commit. There are no shared-file edits besides the two docs.

## INIT notebook design (`NB_SETUP_GLD_INIT_DDL`)

| Cell id | Content |
|---|---|
| `gidmd` | Markdown: purpose, `p_apply` default false, run before `NB_SETUP_GLD_INIT_LEGACY_POI`, no seed rows, no ctrl/silver writes, D-07. |
| `gidparams` | `p_apply = "false"` and `p_target_ws = ""` (parameters cell). |
| `gidlib` | `%run NB_LIB_TRANSFORM_SLV_GLD` (uses `to_bool`, `quote_name`, `table_exists`). |
| `gidspecs` | Pure cell, markers `# BEGIN_GLD_INIT_SPECS` / `# END_GLD_INIT_SPECS`. See `### gidspecs content`. |
| `gidplan` | Guards, binding, plan, drift report, blocking raise. See `### gidplan, gidddl, gidverify, gidexit`. |
| `gidddl` | Create the tables marked `CREATE`, only when `APPLY`. |
| `gidverify` | When `APPLY`: every spec exists and has an empty `schema_diff`. Otherwise raise `Sau khi ghi: …`. |
| `gidexit` | Print the summary JSON and call `notebookutils.notebook.exit`. |

### gidspecs content

```python
# BEGIN_GLD_INIT_SPECS
# Bản sao DDL repo, chỉ đổi tiền tố gld_ -> gld_init_ (D-04, D-07). Không thêm cột nghiệp vụ.
# 5 bảng phục vụ = NB_SETUP_INITIAL_DDL id:init_tables (cột y nguyên) + OWNER (NB_CREATE_DDL id:legacyidpy).
# Map = NB_CREATE_DDL id:legacyidpy MAP_COLS. tests/test_gld_init_legacy_poi_sandbox_contract.py giữ khớp.
PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true'"
OWNER = ("load_origin", "STRING")
GOLD_SCHEMA = "lh_vv_gold.dbo"
INIT_SPECS = [
    {"table": "gld_init_poi_legacy_id_map", "source": "gld_poi_legacy_id_map", "key": ("legacy_poi_id",),
     "partition": None, "comment": None, "props": PROPS,
     "cols": [
        ('legacy_poi_id', 'STRING NOT NULL', None), ('lang', 'STRING', None),
        ('legacy_ingestion_source', 'STRING', None), ('source_id', 'STRING', None),
        ('source_name', 'STRING', None), ('poi_id', 'STRING', None),
        ('poi_id_status', 'STRING NOT NULL', None),
     ]},
    {"table": "gld_init_srv_poi_info", "source": "gld_srv_poi_info", "key": ("poi_id",),
     "partition": None, "comment": None, "props": PROPS,
     "cols": [  # 40 cột y nguyên init_tables gld_srv_poi_info, rồi:
        ('load_origin', 'STRING', None),
     ]},
    {"table": "gld_init_srv_poi_multi_lang", "source": "gld_srv_poi_multi_lang", "key": ("poi_id", "lang"), ...},   # 16 + load_origin
    {"table": "gld_init_srv_poi_review", "source": "gld_srv_poi_review", "key": ("review_id",), ...},               # 14 + load_origin
    {"table": "gld_init_srv_poi_amenity", "source": "gld_srv_poi_amenity",
     "key": ("poi_id", "business_sector", "amenity_group", "amenity_raw"), ...},                                    # 12 + load_origin
    {"table": "gld_init_srv_poi_media_gallery", "source": "gld_srv_poi_media_gallery", "key": ("media_id", "poi_id"), ...},  # 16 + load_origin
]


def bind(ws):
    """Gắn workspace: fq = {ws}.lh_vv_gold.dbo.<table>. ws đã kiểm tra IDENT ở gidplan."""
    return [dict(spec, fq=f"{ws}.{GOLD_SCHEMA}.{spec['table']}") for spec in INIT_SPECS]

# def _q, def create_sql, def schema_diff: chép nguyên văn từ NB_SETUP_INITIAL_DDL id:init_tables.
# END_GLD_INIT_SPECS
```

Main writes every `cols` list out in full, as a verbatim copy of the matching `init_tables` spec, then appends `('load_origin', 'STRING', None)`. The `...` above is shorthand in this document only. The same `partition`, `comment`, and `props` keys apply to each dict.

### gidplan, gidddl, gidverify, gidexit

```python
# gidplan
import json
import re
OLD_WS = "sgr_visitvn_prd_batch"
APPLY = to_bool(p_apply)
WS = (p_target_ws or "").strip()
if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", WS):
    raise RuntimeError("p_target_ws phải là tên workspace đích: chữ, số, _")
if WS == OLD_WS:
    raise RuntimeError("p_target_ws không được là workspace gold cũ")
_ctx = notebookutils.runtime.context
if (_ctx.get("currentWorkspaceName") or _ctx.get("workspaceName")) != WS:
    raise RuntimeError(f"Notebook phải mở ở workspace {WS}")
SPECS = bind(WS)
if len({s["fq"] for s in SPECS}) != 6 or any(not s["table"].startswith("gld_init_") for s in SPECS):
    raise RuntimeError("INIT_SPECS cần đúng 6 bảng gld_init_*")

def _diff(fq, spec):
    detail = spark.sql(f"DESCRIBE DETAIL {quote_name(fq)}").first()
    return schema_diff(spec, spark.table(fq).schema.fields, detail["partitionColumns"] or [])

plan, blocked, drift = {}, [], {}
for spec in SPECS:
    if table_exists(spec["fq"]):
        issues = _diff(spec["fq"], spec)
        plan[spec["table"]] = "EXISTS_MISMATCH" if issues else "EXISTS_OK"
        if issues:
            blocked.append(f"{spec['table']}: {issues}")
    else:
        plan[spec["table"]] = "CREATE"
    src = f"{WS}.{GOLD_SCHEMA}.{spec['source']}"
    drift[spec["table"]] = _diff(src, spec) if table_exists(src) else "SOURCE_ABSENT"  # chỉ báo cáo
print(json.dumps({"apply": APPLY, "target_ws": WS, "plan": plan, "blocked": blocked, "source_drift": drift}, ensure_ascii=False))
if blocked and APPLY:
    raise RuntimeError("Dừng trước khi ghi: bảng gld_init_* lệch DDL, không sửa: " + "; ".join(blocked))

# gidddl
CREATED = []
if APPLY:
    for spec in SPECS:
        if plan[spec["table"]] == "CREATE":
            spark.sql(create_sql(spec))
            CREATED.append(spec["table"])

# gidverify
verify_errors = []
if APPLY:
    for spec in SPECS:
        if not table_exists(spec["fq"]):
            verify_errors.append(f"thiếu {spec['fq']}")
        elif _diff(spec["fq"], spec):
            verify_errors.append(f"{spec['fq']}: {_diff(spec['fq'], spec)}")
    if verify_errors:
        raise RuntimeError("Sau khi ghi: " + "; ".join(verify_errors))

# gidexit
summary = {"status": "SUCCESS", "apply": APPLY, "target_ws": WS, "plan": plan, "created": CREATED,
           "source_drift": drift, "seed_rows": 0}
print(json.dumps(summary, ensure_ascii=False))
notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))
```

`source_drift` reports differences only, because the repo DDL is the source of truth (request constraint). If it is non-empty, the user reviews it in the evidence; it does not block the run. The 4-part `CREATE TABLE IF NOT EXISTS {WS}.lh_vv_gold.dbo.<t>` form is already proven by `id:legacyidpy`.

## Map notebook design (`NB_SETUP_GLD_INIT_LEGACY_POI`)

Copy `NB_SETUP_LEGACY_GOLD_POI.ipynb`. New cell ids: `gilmd`, `gilparams`, `gillib`, `gilconst`, `gilhours`, `gilpure`, `gilmain`. `gilparams`, `gillib`, `gilhours`, and `gilpure` are byte-identical to `lgpparams`, `lgplib`, `lgphours`, and `lgppure`.

### gilconst content

```python
import re

OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo"
TARGET_WS = (p_target_ws or "").strip()
if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", TARGET_WS):
    raise RuntimeError("p_target_ws phải là tên workspace đích: chữ, số, _")
if TARGET_WS == OLD.split(".", 1)[0]:
    raise RuntimeError("p_target_ws không được là workspace gold cũ")
MAP_FQ = f"{TARGET_WS}.lh_vv_gold.dbo.gld_init_poi_legacy_id_map"
INFO_FQ = f"{TARGET_WS}.lh_vv_gold.dbo.gld_init_srv_poi_info"
ML_FQ = f"{TARGET_WS}.lh_vv_gold.dbo.gld_init_srv_poi_multi_lang"
REV_FQ = f"{TARGET_WS}.lh_vv_gold.dbo.gld_init_srv_poi_review"
AMENITY_FQ = f"{TARGET_WS}.lh_vv_gold.dbo.gld_init_srv_poi_amenity"
MEDIA_FQ = f"{TARGET_WS}.lh_vv_gold.dbo.gld_init_srv_poi_media_gallery"
DICT_FQ = f"{TARGET_WS}.lh_vv_silver.dbo.ref_dictionary_amenities"
INIT_TARGETS = (MAP_FQ, INFO_FQ, ML_FQ, REV_FQ, AMENITY_FQ, MEDIA_FQ)
for _fq in INIT_TARGETS:
    if _fq.split(".")[1:3] != ["lh_vv_gold", "dbo"] or not _fq.split(".")[3].startswith("gld_init_"):
        raise RuntimeError(f"Đích phải là lh_vv_gold.dbo.gld_init_*: {_fq}")
```

`PL` is removed.

### gilmain edits (everything else is verbatim from lgpmain)

| # | Original line(s) in lgpmain | Replacement |
|---|---|---|
| M1 | `if not fq.startswith(TARGET_WS + "."):` + `raise RuntimeError(f"Đích không thuộc {TARGET_WS}: {fq}")` | `if fq not in INIT_TARGETS:` + `raise RuntimeError(f"Đích không thuộc gld_init_*: {fq}")` |
| M2 | `refresh_flow_lock(PL, EXEC)` in `write_insert_only` | delete the line |
| M3 | before `for fq in (INFO_FQ, ML_FQ, REV_FQ, AMENITY_FQ, MEDIA_FQ):` | insert `missing = [fq for fq in (*INIT_TARGETS, DICT_FQ) if not table_exists(fq)]` and `if missing: raise RuntimeError("Thiếu bảng " + ", ".join(missing) + ": chạy NB_SETUP_GLD_INIT_DDL p_apply=true trước")` |
| M4 | messages `chạy legacyidpy trước`, `chạy lgpnamepy của NB_CREATE_DDL trước`, `chạy oldpricepy của NB_CREATE_DDL trước`, `chạy srvmlrevpy của NB_CREATE_DDL trước`, `"gld_srv_poi_amenity thiếu load_origin: chạy lại cell legacyidpy"` | point to `NB_SETUP_GLD_INIT_DDL` (`p_apply=true`). The amenity message names `gld_init_srv_poi_amenity`. The check conditions are unchanged. |
| M5 | `EXEC = "lgp-" + uuid.uuid4().hex` | `EXEC = "gil-" + uuid.uuid4().hex` |
| M6 | `summary = {"exec_id": EXEC, ...}` | add `"targets": list(INIT_TARGETS)` |
| M7 | `locked = False`, the `if p_mode == "RUN": ok, who = acquire_flow_lock(...) ... locked = True` block | delete |
| M8 | the `finally:` block with `release_flow_lock` | delete the whole `finally:` block. Keep `except Exception: status = "FAILED"; summary["failed_stage"] = stage; print(...); raise`. |

`gilmd`: a sandbox description: it writes the six `gld_init_*` tables, reads old gold and `{p_target_ws}.lh_vv_silver.dbo.ref_dictionary_amenities`, takes no ctrl lock, has no schedule, and must run after `NB_SETUP_GLD_INIT_DDL`.

After the edits, no string `gld_srv_` and no string `.gld_poi_legacy_id_map"` remains in any code cell of the new notebook.

## Documentation edits

- `02_NAMING_CONVENTION.md` §1 table: below the `gld_srv_` row, add `| | gld_init_<tên bảng gốc bỏ tiền tố gld_> | Bản sandbox chạy tay của bảng gold: schema, grain, khoá giống bảng gốc. Chỉ NB_SETUP_GLD_INIT_* ghi; không pipeline định kỳ, không cạnh ctrl | gld_init_srv_poi_info, gld_init_poi_legacy_id_map |`.
- `02_NAMING_CONVENTION.md` §2.1: add rule 9: `Ngoại lệ sandbox gld_init_*: DDL chỉ nằm ở NB_SETUP_GLD_INIT_DDL, không vào NB_SETUP_INITIAL_DDL / NB_CREATE_DDL (task 20261202-gld-init-legacy-poi-sandbox, D-07). Cột phải giống hệt bảng gốc; tests/test_gld_init_legacy_poi_sandbox_contract.py kiểm tra.` Keep the heading `### 2.1 Hai notebook DDL` unchanged, because `test_roles_documented` asserts it.
- `mapping_legacy_gold_to_gld_srv.md` preamble line 14: replace "và không có `load_origin`" with "và có `load_origin` do cell `legacyidpy` thêm (`OWNER_TABLES`)". This aligns the preamble with §4, §5, and the code (C-2).
- `mapping_legacy_gold_to_gld_srv.md`: append the section `## Sandbox gld_init_*`. `NB_SETUP_GLD_INIT_LEGACY_POI` applies this same mapping. The targets are `<p_target_ws>.lh_vv_gold.dbo.gld_init_*`, with the same columns. The dictionary is `<p_target_ws>.lh_vv_silver.dbo.ref_dictionary_amenities`. No pipeline reads or writes these tables.

## Implementation plan

1. Amend `scope.files` (the three new paths) and record D-07..D-10 in `decision.md` `## Quyết định hiện hành`. Stop here if the harness does not allow the scope amendment.
2. Write `tests/test_gld_init_legacy_poi_sandbox_contract.py` (see `## Verification`). It fails until steps 3–4 are done.
3. Create `NB_SETUP_GLD_INIT_DDL.ipynb` (Synapse PySpark kernel metadata as in `NB_SETUP_LEGACY_GOLD_POI.ipynb`, nbformat 4.5).
4. Create `NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` (copy, then apply the gilconst content and edits M1–M8).
5. Apply the documentation edits.
6. Run the local tests, then write `runtime-runbook.md`.

## Verification

### Contract test `tests/test_gld_init_legacy_poi_sandbox_contract.py` (no Spark)

The helpers are `_notebook`, `_cell`, and `_func`, as in `test_legacy_gold_poi_init_contract.py`. A `_specs()` helper executes the code between `# BEGIN_GLD_INIT_SPECS` and `# END_GLD_INIT_SPECS`.

| Test | Asserts |
|---|---|
| `test_init_specs_six_gld_init_tables` | The tables are exactly the six D-04 names, each `bind("ws")` fq is `ws.lh_vv_gold.dbo.gld_init_*`, and no `slv_init` appears in either new notebook. |
| `test_init_serving_cols_match_initial_ddl` | For each serving spec: `cols == init_tables[lh_vv_gold.dbo.<source>].cols + [("load_origin", "STRING", None)]`, using `exec(init_tables)`. |
| `test_init_map_cols_match_legacyid` | The map spec's `[(n, t) for n, t, _ in cols]` equals the `MAP_COLS` literal of `id:legacyidpy` (`ast.literal_eval` of the assignment). `OWNER` equals legacyidpy's `OWNER`. |
| `test_init_helpers_verbatim` | `_func(gidspecs, "create_sql")`, `_func(gidspecs, "schema_diff")`, and `_func(gidspecs, "_q")` equal the same functions in `init_tables`. |
| `test_init_keys_match_map_writes` | Each spec's `key` appears in the matching `write_insert_only(<X>_FQ, …, <key>, …)` call in `gilmain`. |
| `test_init_print_only_default_and_order` | `gidparams` contains `p_apply = "false"`. The cell order is `gidplan < gidddl < gidverify < gidexit`. `gidddl` contains `if APPLY:`. `blocked and APPLY` raises before `gidddl`. |
| `test_init_no_destructive_or_ctrl_sql` | The INIT code cells have no `ALTER`, `DROP`, `DELETE`, `TRUNCATE`, `UPDATE`, `MERGE`, `INSERT`, `saveAsTable`, `ctrl_`, or `lh_vv_silver`. |
| `test_map_constants_target_gld_init` | `gilconst` has the six `gld_init_` FQs, `INIT_TARGETS`, `OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo"`, and the unchanged `DICT_FQ` line, and has no `PL =`. `gilparams == lgpparams`. |
| `test_map_no_operating_target_or_lock` | The code cells of the map notebook have no `gld_srv_`, `"gld_poi_legacy_id_map`, `.gld_poi_legacy_id_map`, `flow_lock`, `PL_VV_`, `ctrl_`, `saveAsTable`, `.write.`, `DROP`, `DELETE`, or `TRUNCATE`. |
| `test_map_write_guard_allowlist` | `gilmain` contains `if fq not in INIT_TARGETS:`. The `table_exists(fq) for fq in (*INIT_TARGETS, DICT_FQ)` check comes before `EXEC = "gil-"`. |
| `test_map_logic_cells_verbatim` | `gilhours == lgphours` and `gilpure == lgppure`. The lines containing `write_insert_only(`, `stage = `, `old("`, `single_payload(`, or `USER_DECISION` are equal as ordered lists between `lgpmain` and `gilmain`. |

### Commands

- `python -m pytest tests/test_gld_init_legacy_poi_sandbox_contract.py -q`
- `python -m pytest tests/test_legacy_gold_poi_init_contract.py tests/test_initial_ddl_contract.py tests/test_enr_poi_contract.py tests/test_gld_srv_poi_contract.py tests/test_srv_poi_serving_contract.py -q` (the scanners that glob `notebooks/*.ipynb`)
- `python -m pytest -q`
- `git diff --stat -- notebooks/NB_SETUP_INITIAL_DDL.ipynb notebooks/NB_CREATE_DDL.ipynb notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb pipelines/` must print nothing.
- `python -c "import json,sys;[json.load(open(p,encoding='utf-8')) for p in sys.argv[1:]]" notebooks/NB_SETUP_GLD_INIT_DDL.ipynb notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb`

### Runtime (user, Fabric DEV; content for runtime-runbook.md)

1. Pre-snapshot (read only): `DESCRIBE HISTORY … LIMIT 1` for the five `gld_srv_poi_*`, `gld_poi_legacy_id_map`, and `ref_dictionary_amenities`. Also `SELECT lock_exec_id, lock_at, updated_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M'`.
2. INIT `p_apply=false`, `p_target_ws=<DEV ws>`: six `CREATE`, `blocked=[]`. Record `source_drift`. No table exists afterwards.
3. INIT `p_apply=true`: `created` lists six tables and the run succeeds. Run it again: all six are `EXISTS_OK`, `created=[]`, and the `DESCRIBE HISTORY` version of each table is unchanged.
4. Map `p_mode=PLAN`: `destination.decision` and `enriched.decision` are `OK`, `inserted` is 0 everywhere, and the six tables are still at version 0. Copy `pins`.
5. Map `p_mode=RUN` with `p_pin_json=<pins>`: every table slot shows `commit=COMMITTED`.
6. Map `RUN` again with the same pins: `inserted=0` for all six.
7. Post-checks:
   - Key uniqueness per table (`GROUP BY <key> HAVING count(*) > 1` returns 0 rows).
   - `SELECT DISTINCT load_origin` on the five serving tables returns only `LEGACY_INIT`.
   - `SELECT source_name, count(*)` from `gld_init_srv_poi_info` shows the google/partner split.
   - `SHOW TABLES IN lh_vv_silver.dbo LIKE 'slv_init*'` returns nothing.
   - Repeat step 1: every version and lock-row value is unchanged.
8. Paste every summary and probe output into `evidence/`.
