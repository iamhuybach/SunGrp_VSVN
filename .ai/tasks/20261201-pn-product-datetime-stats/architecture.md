RESULT: PASS

## Main brief

### Decision
- Rebuild each of the nine tables once with `CREATE OR REPLACE TABLE AS SELECT` from direct Parquet of a pinned version. This is the only compliant method e5 proved to reset the sidecar.
- Restore true instants. Pinned sources: posts v8, products v7 (v8 holds the marker), the other seven v7. No marker 9999.
- Git moves to `EPOCH_AUTO_TS` (18 rows plus lib), matching the DEV registry. Never sync a lib without this rule while the DEV registry holds it.
- The repair lives in a new notebook, `NB_SETUP_PN_PRODUCT_TS`, default plan-only. Not in `NB_CREATE_DDL`.
- Needs user decisions U1, U2 and U3 before any code (see stop points).

### Invariants Main must preserve
- Non-target columns and the row multiset equal the pinned source: `exceptAll` is empty in both directions.
- Target value is `timestamp_millis(unix_seconds(c))` only when `unix_seconds(c)` is in `[1e12, 9999999999999]`, else unchanged. After repair, zero values `> 9999999999`.
- Any `BLOCKED` table in the selected set means no write at all. Plan mode takes no lock and writes nothing.
- A write requires: policy `EXCEPTION`, registry 18/18 AUTO, watermark lock owned (never stolen, even if expired), head version rechecked.
- One tagged CRTAS commit per table at exactly `v_before + 1`. Any failed post-check or canary stops before the next table.
- Schema and `delta.*` properties are equal before and after. An unknown property blocks.
- `EPOCH_FN` keeps exactly three keys. SQL of the existing rules is unchanged.
- Lib is promoted before registry; registry is demoted before lib.
- Canary collects `SELECT *`, runs `LIMIT 1` count, `limit(1).count()` and MIN/MAX. `noop` is not a canary (p2 D1 passed on broken tables).
- No `timeParserPolicy` set, VACUUM, DROP, `_stats` change, seed rerun on DEV, or edit to the sale notebook, transform lib, offer notebook or pipelines.

### Edit list
Set `scope.files` in `task-state.yaml` to the files below first; it is empty now.

| # | file | anchor | change | done-when |
|---|---|---|---|---|
| 1 | `notebooks/NB_LIB_EXTRACT_RAWDATA.ipynb` | cell `2b674d7f`: `CONVERT_RULES`, `TIME_RULES` | Add `EPOCH_AUTO_TS` and `EPOCH_AUTO_RULE`; leave `EPOCH_FN` alone | Rule accepted by `build_table_specs` |
| 2 | same | cell `2b674d7f`: `time_rule_sql` | AUTO branch before the `EPOCH_FN[rule]` lookup | SQL matches doc 17.1 |
| 3 | same | cell `2b674d7f`: `unset_raw_sql` | Zero token is unset for AUTO | `0` is not cast-null |
| 4 | same | cell `2b674d7f`: `UTC_SELF_CHECK` | Eight AUTO cases | All eight present |
| 5 | same | markdown `6c534aea` | Name the rule in the `CONVERT_RULES` row | Text present |
| 6 | `notebooks/NB_CREATE_DDL.ipynb` | cell `28e2be98`: `TABLE_CONFIGS` | 18 entries to `EPOCH_AUTO_TS` | Counts AUTO 18, S_TS 22, MS_TS 11 |
| 7 | same | cell `0f228dc1`: `KNOWN_RULES`, `time_rules` | Add the rule | `validate_rows` passes |
| 8 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` | `init_cfg_partner` | Same 18 entries | Equal to row 6 |
| 9 | same | `init_registry_pure` | Same as row 7 | Existing contract test passes |
| 10 | `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb` | new: markdown, parameters, one code cell | Plan/apply repair per doc 6, 11, 17.3 | Contract tests pass |
| 11 | `tests/test_l1_ts_contract.py` | `test_partner_epoch_rules_and_rename` | Expect AUTO for `src_*` of the nine tables | Passes, exactly 18 |
| 12 | `tests/test_pn_product_ts_contract.py` | new | Tests below | Pass |
| 13 | `.ai/tasks/20261201-pn-product-datetime-stats/evidence/probes/e6_canary_nine_tables.py` | new | Read-only canary plus sidecar check | Ends `E6_PASS` or `E6_FAIL` |
| 14 | `.ai/tasks/20261201-pn-product-datetime-stats/evidence/probes/e7_rule_agreement.py` | new | Read-only registry and lib agreement | Prints AUTO SQL, `EPOCH_FN` keys, 18 rows |
| 15 | `docs/context/02_NAMING_CONVENTION.md` | `convert_rule` row (line 147) | Add the rule | Text present |
| 16 | `docs/context/03_OPERATOR_GUIDE.md` | rule table (line 106) | Add a row: 13 digits ms, up to 10 digits s, else NULL and cast-null | Text present |
| 17 | `docs/context/NB_LIB_EXTRACT_RAWDATA.md` | `CONVERT_RULES` row (line 128) | Add the rule | Text present |
| 18 | `docs/context/CTRL_TABLES_CONTEXT.md` | line 310, epoch entry | Name the 18 columns as AUTO | Text present |
| 19 | `docs/context/NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV.md` | line 144 | Same | Text present |
| 20 | `docs/context/mapping_slv_pn_product.md` | 18 rows and note 4 | AUTO for the nine tables only | Out-of-scope rows still `EPOCH_S_TS` |
| 21 | `.ai/tasks/20261201-pn-product-datetime-stats/runtime-runbook.md` | whole file, through `run-author --kind runbook` | Order below, with rollback and lock release | Restore order precedes the enable step |

### Order and stop points
1. **STOP U1, U2, U3 (user decision).** U1: restore products real instants from v7 (recommended) or keep the marker. U2: approve CRTAS on all nine tables. U3: approve git to `EPOCH_AUTO_TS`. Record in `decision.md`. If U1 is "keep marker", or U2 or U3 is refused, return to the Architect.
2. Rows 1-20, local tests, `vv.py verify`, reviews, risk gate, runbook.
3. User commits and deploys the lib from that commit. Both schedules stay off. No git sync of HEAD `09babe3` before this.
4. **STOP e7 (evidence).** Lib SQL equals git, registry 18/22/11. Any difference: do not continue and do not edit the registry.
5. Run the repair notebook in plan mode for nine tables. **STOP (evidence).** Expect nine `PLANNED`. Any `BLOCKED`, including a missing products v7 file: return to the Architect.
6. Apply `p_tables = "slv_pn_product_attributes"`, then e6 on it in a new session. **STOP (evidence).** Canary fail: write nothing else, run e4, return to the Architect.
7. Apply with empty `p_tables`. Order: posts, products, the rest; the pilot is skipped as `DONE`.
8. New session, e6 on nine. **STOP (evidence).** `E6_PASS` is required.
9. Apply a second time. Expect nine `DONE` and no new commit. Do this before any extract run.
10. One manual `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, then e6 in a new session. Finish steps 5-9 first: version 10 writes a checkpoint and may drop old log JSON. Record `NO_DATA` if that happens.
11. One manual `PL_VV_TRANS_SLV_TO_GLD_30M`. **STOP (runtime gate).** `NB_SLV_PN_PRODUCT_SALE` must be SUCCESS. Offer SUCCESS is not proof.
12. Enable FL_00, then 30M, only after user acceptance. Check e4 on the first three runs. No VACUUM before acceptance.

Failure handling: forward recovery is a rerun, because the source is pinned. `RESTORE` is not the default; it needs Architect confirmation, for one table. If the session dies holding the lock, confirm nothing is running, then clear only `WHERE lock_exec_id = '<printed exec_id>'`.

### Tests and verification
`tests/test_pn_product_ts_contract.py`:
- `test_auto_rule_sql_boundaries`: extract `time_rule_sql` by AST; exact AUTO SQL; also assert the S/MS/US SQL is unchanged.
- `test_auto_rule_not_in_epoch_fn`: exactly three keys; AUTO in `TIME_RULES` and `CONVERT_RULES`.
- `test_auto_rule_zero_is_unset`: `unset_raw_sql` covers AUTO.
- `test_auto_self_check_cases`: 10, 11, 12, 13 and 14 digits, `0`, negative, non-numeric.
- `test_registry_auto_rows_exactly_nine_tables`: 18 rows; counts 18/22/11; `NB_CREATE_DDL` equals `NB_SETUP_INITIAL_DDL`.
- `test_out_of_scope_rules_unchanged`: hotel, `validity_*`, `product_post_translations` and `product_attribute_value_translations` keep their rule.
- `test_repair_defaults_to_plan`: `p_apply = "false"`.
- `test_repair_pins`: nine tables; posts (8, 8), products (8, 7), others (7, 7).
- `test_repair_has_no_forbidden_statement`: no `conf.set` of `timeParserPolicy`, and no DROP TABLE, RESTORE, VACUUM, `INSERT OVERWRITE`, DELETE, TRUNCATE, or registry write.
- `test_repair_fixed_expr`: exact CASE SQL and range constants.
- `test_repair_lock_contract`: acquire only when `lock_exec_id IS NULL`, read back, refresh per table, release in `finally` filtered by own exec id.
- `test_repair_plan_before_write`: full plan and `BLOCKED` check precede the first `rebuild` call.
- `test_repair_retry_only_own_commits`: the `PN_TS_REBUILD:` tag is required above the expected head.
- `test_repair_canary_not_noop`: canary collects `SELECT *` and has no `noop`.
- `test_protected_notebooks_untouched_contract`: sale notebook and transform lib contain no `timeParserPolicy`.

Commands:
```
python -m pytest tests/test_pn_product_ts_contract.py tests/test_l1_ts_contract.py tests/test_initial_ddl_contract.py tests/test_3p_raw_rules.py -q
python -m pytest tests -q
python scripts/vv.py verify 20261201-pn-product-datetime-stats
```
Runtime output files under `evidence/results/`: `e7_rule_agreement.txt`, `pn_ts_plan.txt`, `pn_ts_apply_pilot.txt`, `e6_pilot.txt`, `pn_ts_apply_all.txt`, `e6_after_repair.txt`, `pn_ts_apply_rerun.txt`, `e6_after_extract.txt`.

### Read only if needed
- `6. Pinned versions and state classification`: rows 10, 12 (status order, source gates, products v7/v8 comparison).
- `7. User decisions required`: stop 1.
- `11. Concurrency` and `12. Retry, recovery and partial failure`: rows 10, 21.
- `15. Rollout, rollback and forward recovery`: row 21.
- `16. Alternatives`: only if U1-U3 is questioned.
- `17.1` (code): rows 1-4. `17.2`: rows 6-9. `17.3` (code, over 15 lines): row 10. `17.4`: rows 13-14. `17.5`: rows 15-20.
- `18. Verification`: acceptance mapping for row 21.

# Architecture: 20261201-pn-product-datetime-stats

## 1. Scope and selected design

Nine `lh_vv_silver.dbo` tables (listed in `request.md` §Scope), columns `src_created_at` and `src_updated_at`.

1. **Data and stats.** Rebuild each table once with SQL `CREATE OR REPLACE TABLE ... AS SELECT` (CRTAS). The source is the direct Parquet files of a pinned Delta version. Milliseconds that were stored as seconds become the true instant. One Delta commit per table.
2. **Rule.** Git adopts `EPOCH_AUTO_TS` for the 18 registry rows and in `NB_LIB_EXTRACT_RAWDATA`. DEV registry already holds it (e3). The DEV lib is replaced by the git build that contains the rule. The registry is not moved back to `EPOCH_S_TS`.
3. **Vehicle.** A new one-time notebook, `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb`, with `p_apply = "false"` by default. It is not a cell of `NB_CREATE_DDL`, so nobody has to open a notebook whose Run all is forbidden.
4. **Proof.** A fresh-session canary under `EXCEPTION`, then one manual extract run, the canary again, then one manual `PL_VV_TRANS_SLV_TO_GLD_30M`.

No table, column, grain, key or type changes, so `model-design.md` is not required (D-3).

### Evidence that carries the design

- e5: `INSERT OVERWRITE` keeps the bad sidecar. CRTAS resets it and reads `READ_OK`, with `collect` and `inject` still `true`.
- e1, e2, e4: the bad string is in `_delta_log/_stats/_latest_v1`, and only on the two columns.
- History of the seven v7 tables: v5 was a CRTAS on the real table, and the sidecar at `deltaVersion` 5 is clean. CRTAS has already run on these real tables.
- p2: direct Parquet read works. Every bad value is in `[1e12, 9999999999999]` `unix_seconds`, so `timestamp_millis(unix_seconds(c))` is an exact inverse. p2 covers three tables; the plan output shows `odd_all = 0` for all nine.
- p3: the nine tables contain only NULL, 10-digit and 13-digit tokens in bronze.
- p2 D1: `noop` writes and BIGINT aggregates **succeeded** on broken tables. They are not a valid canary.

Hypothesis, not proven and not relied on: sidecar maxima merge as strings. `"58774" > "2026"` keeps the bad value on posts, and `"58774" < "9999"` hides it on products. A clean-looking products sidecar is therefore not proof of correct data.

## 2. Non-goals

Hotel tables, `validity_*`, `product_post_translations`, `product_attribute_value_translations`. No `timeParserPolicy` change. No edit to `NB_SLV_PN_PRODUCT_SALE`, `NB_LIB_TRANSFORM_SLV_GLD`, `NB_GLD_SRV_PRODUCT_OFFER`, or any pipeline JSON. No VACUUM, no `_stats` deletion, no change to the extended stats properties, no RESTORE in the normal path, no registry reseed on DEV.

## 3. Invariants

- I1. Non-target columns and row multiset of each table are byte-equal in value to the pinned source version.
- I2. Target value = `CASE WHEN unix_seconds(c) BETWEEN 1000000000000 AND 9999999999999 THEN timestamp_millis(unix_seconds(c)) ELSE c END` over the pinned source. No marker is produced.
- I3. After repair: zero values with `unix_seconds > 9999999999` in the two columns, marker included.
- I4. No write happens unless the whole selected set planned clean, the watermark lock is owned, and the head version was rechecked just before the write.
- I5. Each table is one CRTAS commit with `userMetadata = PN_TS_REBUILD:<exec_id>:<table>`.
- I6. Any failed post-check or canary stops before the next table.
- I7. `EPOCH_AUTO_TS` is never added to `EPOCH_FN`. The other epoch rules produce identical SQL before and after.
- I8. Registry containing `EPOCH_AUTO_TS` implies the deployed lib supports it, at every moment. Lib is promoted before registry; registry is demoted before lib.
- I9. Schema (name, type, nullability, comment) and the `delta.*` property map are equal before and after.
- I10. `deleted`, audit columns, CDC state, `last_src_version` and `last_success_at` are not changed.

## 4. State ownership

| State | Owner | This task |
|---|---|---|
| Nine silver tables | Partner extract MERGE | Repair notebook, only while it owns the extract lock |
| `_delta_log/_stats` | Fabric engine | Read only; reset as an effect of CRTAS |
| `ctrl_mng_watermark` `wm_transform_partner_raw_data` | Extract | Only `lock_exec_id`, `lock_at`, `updated_at` |
| `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M` | Orchestrator | Read only; `lock_exec_id` must be NULL |
| `ctrl_cfg_schema_registry` | Git `TABLE_CONFIGS` | Read only on DEV; assert 18 `EPOCH_AUTO_TS` |
| CDC state and edge watermarks | Extract, orchestrator | Untouched |

Downstream effect: the orchestrator sees `DATA_CHANGED`, or `TABLE_RECREATED` if CRTAS changes the table id. Both mark the edge dirty (`edge_status`), so sale and offer run. Neither consumer reads the two columns, and both are `RECOMPUTE` consumers.

## 5. Grain and keys

Unchanged. The notebook reads key columns from the registry (`is_key`, `key_order`) and asserts `count(*) = count(distinct keys)` for source and result.

## 6. Pinned versions and state classification

| Table | Expected head | Source version | Reason |
|---|---|---|---|
| `slv_pn_product_posts` | 8 | 8 | Data already true instants; only the sidecar is bad |
| `slv_pn_products` | 8 | 7 | v8 replaced recoverable values with marker `253402300799` |
| other seven | 7 | 7 | Never rewritten |

Evaluate in this order. State is measured, never read from a flag:

1. `DONE`: current data has zero over-limit values, latest sidecar is clean on both columns, canary passes. Action: skip.
2. `PLANNED`: head equals expected head and all source gates pass.
3. `PLANNED_RETRY`: head is above expected head, and every commit above it carries the `PN_TS_REBUILD:` tag. Source stays the pinned version.
4. `BLOCKED`: anything else, including any foreign commit, missing log JSON or missing source file.

Source gates, all fail-closed:

- `_delta_log/<v>.json` contiguous from 0 to the head. No deletion vector, no partition, reader 1, writer 2, all columns nullable, no map type.
- Active files replayed at the head equal `inputFiles()` by base name.
- Property keys are a subset of the six `delta.*` keys observed in e5. An unknown property blocks.
- `odd = 0`: no over-limit value outside the millisecond range and no over-limit value with a sub-second part.
- Keys unique.
- Products only: v7 and v8 are equal on all other columns, both directions with `exceptAll`. Per key, a non-bad v7 value equals v8, and a bad v7 value corresponds to `unix_seconds = 253402300799` in v8.

Products v7 file existence is unmeasured. The plan run measures it before any write. If it is missing, products is `BLOCKED`. Return to the Architect; do not clamp, and do not rebuild from another source.

## 7. User decisions required

| Stop | Question | Recommendation |
|---|---|---|
| U1 | Products: restore real instants from v7, or keep marker 9999? | Restore. The marker loses 21/21 known values that are exactly recoverable, and the sidecar may only look clean. It also makes posts and products inconsistent |
| U2 | Approve one CRTAS on each of the nine tables, including the seven unwritten ones? | Approve. No compliant alternative in section 16 clears the sidecar |
| U3 | Approve git moving to `EPOCH_AUTO_TS`? | Approve. With `EPOCH_S_TS` the next 13-digit CDC event recreates the failure |

Answers go in `decision.md` before implementation. If U1 is "keep marker", this design returns to the Architect. Invariants I2, I3 and the source pin change.

## 8. Ordering

1. Both schedules remain off. No Fabric git sync of the current HEAD: its lib lacks the rule, and `build_table_specs` would raise `ConfigError` for the partner source.
2. Git change (lib, `TABLE_CONFIGS` in both notebooks, validators, tests, docs, repair notebook).
3. Deploy the lib from that commit, then run e7 (registry and lib agreement).
4. Deploy the repair notebook. Run plan for nine tables.
5. Apply the pilot `slv_pn_product_attributes` (16 rows, not an input of product sale). New session: e6 for that table.
6. Apply all nine. Order: posts, products, then the rest. The pilot is `DONE` and skipped.
7. New session: e6 on all nine tables.
8. One manual `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, then e6 in a new session.
9. One manual `PL_VV_TRANS_SLV_TO_GLD_30M`.
10. Re-enable FL_00, then 30M.

Repair comes after the lib deploy so that no extract can run with a different rule between the two. The DEV lib already holds `EPOCH_AUTO_TS` today, but its text is not in git and is not accepted as final.

## 9. Transaction and commit boundaries

Atomic unit: one table. There is no nine-table transaction. CRTAS commits data, schema and properties together; e5 shows the sidecar following in the same operation. Readers see the old or the new snapshot. Source Parquet files are only logically removed, so reading them while replacing the same table is safe as long as nobody runs VACUUM. No `DROP` is issued.

## 10. Idempotency

I2 is idempotent: results are at most 10 digits and fall outside the CASE range. The source is pinned by version, so a retry rebuilds the same content rather than transforming its own output. A second full run returns `DONE` for nine tables and creates no commit.

## 11. Concurrency

- Schedules off and no manual extract run during apply.
- Lock: `UPDATE ... SET lock_exec_id = <exec>, lock_at = current_timestamp(), updated_at = current_timestamp() WHERE watermark_id = 'wm_transform_partner_raw_data' AND lock_exec_id IS NULL`, then read back the owner. An expired lock is **not** stolen; stop and let the user resolve it.
- Before each table: refresh `lock_at` with `WHERE lock_exec_id = <exec>`, read back, recheck head version.
- Release in `finally`, only where `lock_exec_id = <exec>`.
- The post-check asserts the tagged commit is exactly `v_before + 1`. This catches an unexpected writer that raced the CRTAS.
- Pilot and full apply use different exec ids. Never open two apply sessions.

## 12. Retry, recovery and partial failure

| Failure | State left | Recovery |
|---|---|---|
| Plan gate fails | Nothing written | Fix the cause or return to the Architect |
| CRTAS throws before commit | Table unchanged | Rerun; `PLANNED` |
| Session dies after commit, before checks | Table rebuilt | Rerun; `DONE` or `PLANNED_RETRY` |
| Content post-check fails | One table suspect, later tables untouched | Stop; do not enable schedules; section 15 |
| Content passes, canary fails | Correct data, unreadable table | Stop all tables; run e4; return to the Architect. Do not retry CRTAS in a loop |
| Session killed with lock held | Lock remains | Confirm no session is running, then clear only `WHERE lock_exec_id = '<exec printed>'` |
| Foreign commit on a pending table | `BLOCKED` | Return to the Architect |
| Extract fails with `CastNullError` | Pre-MERGE, watermark kept | A token of 11, 12 or at least 14 digits arrived. Investigate; do not switch to `WARN` without a decision |
| Extract fails with unsupported rule | Nothing merged | Wrong lib deployed; redeploy the git lib. Do not change the registry |

Deadline: Delta writes a checkpoint at version 10, and log cleanup may then remove JSON older than the retention. Plan prints the source file base names. Complete section 8 steps 5 to 7 before step 8 so the pinned log is still complete.

## 13. Observability

- Plan and apply print one line per table: status, head, source version, rows, bad counts, odd, pre-canary, after version, sidecar `deltaVersion` and min/max, post-canary. The last line is `PN_TS_DONE` with a JSON summary.
- No row values, keys, names or prices are printed. Timestamps appear only as min/max strings.
- `DESCRIBE HISTORY` always uses `LIMIT`. The commit tag makes each write traceable.
- The first three scheduled runs after enabling: read the latest sidecar with e4 and check that neither column has a 5-digit year.

## 14. Security

No secrets or personal data. `SELECT *` in the canary is collected and discarded; at most 450 rows, never displayed. Table names are compared with a closed nine-name set before they enter SQL. DEV only.

## 15. Rollout, rollback and forward recovery

Rollout is section 8. It applies to DEV only. Any other environment: lib first, then reseed the partner registry cell, then measure. The expected-head map is DEV-specific and blocks elsewhere by design.

**Rollback of lib or registry.** Registry to `EPOCH_S_TS` first (18 rows, guarded by current value `EPOCH_AUTO_TS`), then lib. Both schedules must be off, because `EPOCH_S_TS` reintroduces year 58774. Use only with a user decision.

**Rollback of a table.** `RESTORE` returns unreadable data, so it is not the default. It is allowed only for a content post-check failure, only for that table, only to the printed `v_before`, and only after the Architect confirms. Restoring the seven tables or posts recreates the known broken state. Restoring products returns the marker state.

**Forward recovery (default).** Rerun the notebook; the source is pinned. If pinned files are gone, the remaining authority is bronze CDC through an extract `full_reload`. That needs its own design because it rewrites all columns.

No VACUUM on the nine tables until the user accepts the runtime gate.

## 16. Alternatives

| Alternative | Verdict |
|---|---|
| `INSERT OVERWRITE` | Rejected: e5 A1 stays `READ_FAIL`; posts v8 is the same failure |
| `DROP` + `CREATE` | Works in e5. Rejected: loses history and the retry source, has a missing-table window, AGENTS §8 |
| Delete `_stats`, or set `extended.inject=false` | Rejected: forbidden without a new decision; engine-owned files; leaves a permanent deviation |
| Recompute via `ANALYZE` or a manual sidecar edit | Rejected: unproven and engine-internal |
| `LEGACY` / `CORRECTED` policy | Rejected: forbidden; hides wrong values |
| Keep marker 9999 | Rejected as default: data loss; U1 |
| Extract `full_reload` of nine tables | Rejected: MERGE does not reset the sidecar, replays CDC for every column, larger blast radius |
| Registry back to `EPOCH_S_TS` in DEV | Satisfies AC3 equality but recreates the defect on the next event |
| `EPOCH_MS_TS` for the whole column | Forbidden; corrupts 10-digit tokens |
| Source from `VERSION AS OF` | Rejected: goes through the Delta reader that injects stats. Direct Parquet is proven |

Trade-off accepted: CRTAS drops table metadata not restated and may change the table id. The closed property set, schema equality and dirty-edge semantics cover this.

## 17. Implementation plan

### 17.1 `NB_LIB_EXTRACT_RAWDATA` rule

Cell `2b674d7f` (section 6 `convert_utils`):

```python
CONVERT_RULES["EPOCH_AUTO_TS"] = None          # thêm khoá trong dict, không gán rời
TIME_RULES = ("EPOCH_S_TS", "EPOCH_MS_TS", "EPOCH_US_TS", "EPOCH_AUTO_TS", "ISO_UTC_TS")
EPOCH_AUTO_RULE = "EPOCH_AUTO_TS"              # EPOCH_FN giữ nguyên 3 khoá

# trong time_rule_sql, trước fn = EPOCH_FN[rule]
if rule == EPOCH_AUTO_RULE:
    n = f"{CAST_FN}({col} AS BIGINT)"
    digits = f"{col} RLIKE '^[0-9]+$'"
    return (f"CASE WHEN {n} = 0 THEN NULL "
            f"WHEN {digits} AND length({col}) = 13 THEN timestamp_millis({n}) "
            f"WHEN {digits} AND length({col}) <= 10 THEN timestamp_seconds({n}) END")

# unset_raw_sql
if c.convert_rule in EPOCH_FN or c.convert_rule == EPOCH_AUTO_RULE:
    return f"coalesce({CAST_FN}(`{c.raw_col}` AS BIGINT) = 0, false)"
```

Append to `UTC_SELF_CHECK`, all with rule `EPOCH_AUTO_TS`: `"1791562801123"` -> `1791562801123`; `"1791562801"` -> `1791562801000`; `"0"` -> None; `"17915628011"` -> None; `"253402214400"` -> None; `"17915628011234"` -> None; `"-1791562801"` -> None; `"abc"` -> None.

Semantics: 13 digits is milliseconds, at most 10 digits is seconds, zero is NULL and not cast-null, everything else is NULL and counts as cast-null. `cast_null_policy = FAIL` makes the last case loud. No change is needed in `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV`: it uses `is_time` and `unset_raw_sql`.

### 17.2 Registry in git

Set `"rule": "EPOCH_AUTO_TS"` on exactly 18 entries in `TABLE_CONFIGS`, identically in `NB_CREATE_DDL` cell `28e2be98` and `NB_SETUP_INITIAL_DDL` cell `init_cfg_partner`. Add the rule to `KNOWN_RULES` and `time_rules` in `NB_CREATE_DDL` cell `0f228dc1` and in `init_registry_pure`. Expected counts over partner rows: AUTO 18, S_TS 22, MS_TS 11, which equals e3. Do not rerun the seed cell on DEV. `seed_registry` is a `replaceWhere` over the whole source.

### 17.3 Repair notebook core

`NB_SETUP_PN_PRODUCT_TS.ipynb`: cell 0 markdown (Vietnamese), cell 1 parameters `p_apply = "false"`, `p_tables = ""`, cell 2 code. No `%run`. No `spark.conf` write other than the commit metadata key. Normative core:

```python
from urllib.parse import unquote
from pyspark.sql import functions as F

S, WM = "lh_vv_silver.dbo.", "lh_vv_ctrl.dbo.ctrl_mng_watermark"
LOCK_ID = "wm_transform_partner_raw_data"
META_KEY = "spark.databricks.delta.commitInfo.userMetadata"
COLS = ("src_created_at", "src_updated_at")
LIMIT_S, MS_LO, MS_HI, MARKER = 9999999999, 1000000000000, 9999999999999, 253402300799
# bảng -> (version hiện hành mong đợi, version nguồn)
PINS = {
    "slv_pn_product_posts": (8, 8), "slv_pn_products": (8, 7),
    "slv_pn_product_variants": (7, 7), "slv_pn_product_business_service_relation": (7, 7),
    "slv_pn_product_attributes": (7, 7), "slv_pn_product_attribute_values": (7, 7),
    "slv_pn_product_translations": (7, 7), "slv_pn_product_attribute_translations": (7, 7),
    "slv_pn_product_variant_translations": (7, 7),
}
PROPS_OK = {"delta.autoOptimize.autoCompact", "delta.autoOptimize.optimizeWrite", "delta.minReaderVersion",
            "delta.minWriterVersion", "delta.stats.extended.collect", "delta.stats.extended.inject"}
LOG_SCHEMA = ("add struct<path:string,deletionVector:struct<storageType:string>>, remove struct<path:string>")


def fixed_expr(c):
    u = f"unix_seconds(`{c}`)"
    return f"CASE WHEN {u} BETWEEN {MS_LO} AND {MS_HI} THEN timestamp_millis({u}) ELSE `{c}` END AS `{c}`"


def active_files(loc, version):
    """Dựng lại tập file đang dùng ở một version từ JSON log. Thiếu JSON thì lỗi, không đoán."""
    live = set()
    for v in range(version + 1):
        rows = spark.read.schema(LOG_SCHEMA).json(f"{loc}/_delta_log/{v:020d}.json").collect()
        live -= {r["remove"]["path"] for r in rows if r["remove"] is not None}
        for r in rows:
            if r["add"] is not None:
                if r["add"]["deletionVector"] is not None:
                    raise RuntimeError("deletion vector")
                live.add(r["add"]["path"])
    return [p if "://" in p else f"{loc}/{unquote(p)}" for p in sorted(live)]


def frame_at(fq, loc, version):
    return spark.read.schema(spark.table(fq).schema).parquet(*active_files(loc, version))


def expected_frame(fq, loc, version):
    src = frame_at(fq, loc, version)
    return src.selectExpr(*[fixed_expr(c) if c in COLS else f"`{c}`" for c in src.columns])


def canary(fq):
    """noop không phải canary: p2 cho thấy noop chạy được trên bảng hỏng."""
    try:
        n = len(spark.sql(f"SELECT * FROM {fq}").collect())
        spark.sql(f"SELECT COUNT(*) FROM (SELECT * FROM {fq} LIMIT 1)").collect()
        spark.table(fq).limit(1).count()
        for c in COLS:
            spark.sql(f"SELECT CAST(MIN(`{c}`) AS STRING), CAST(MAX(`{c}`) AS STRING) FROM {fq}").collect()
        return f"OK n={n}"
    except Exception as exc:
        return "FAIL " + str(exc).split("\n")[0][:160]


def rebuild(fq, name, loc, source_v, exec_id, props):
    frame = expected_frame(fq, loc, source_v).coalesce(1)
    view = f"_pn_ts_{name}"
    frame.createOrReplaceTempView(view)
    cols = ", ".join(f"`{c}`" for c in frame.columns)
    prop_sql = ", ".join(f"'{k}' = '{v}'" for k, v in sorted(props.items()))
    spark.conf.set(META_KEY, f"PN_TS_REBUILD:{exec_id}:{name}")
    try:
        spark.sql(f"CREATE OR REPLACE TABLE {fq} USING DELTA TBLPROPERTIES ({prop_sql}) AS SELECT {cols} FROM {view}")
    finally:
        spark.conf.unset(META_KEY)
        spark.catalog.dropTempView(view)
```

Rules for the rest of the cell:

- Start: `spark.conf.get("spark.sql.legacy.timeParserPolicy")` without a default must return `EXCEPTION`, else raise. Recheck at the end. Print `exec_id` before taking the lock.
- `p_apply` accepts only `"true"` or `"false"`. `p_tables` empty means all nine; unknown names raise.
- Registry gate before lock: exactly 18 active rows for the nine tables and two columns, all `EPOCH_AUTO_TS`, `src_tbl = partner_raw_data`, `data_type = timestamp`. Otherwise raise.
- Plan the complete selected set. With apply, any `BLOCKED` means raise with no write. Plan mode takes no lock and writes nothing.
- The canary on current products collects year 9999 into Python and may overflow. Treat any exception as `FAIL`; it is informational before the write.
- Apply re-plans after the lock is held, then runs the per-table sequence: own-lock refresh, head recheck, `rebuild`, post-check, print.
- Post-check: tagged commit is `v_before + 1` and its operation starts with `CREATE OR REPLACE TABLE`. `frame_at(after)` and `expected_frame(pinned)` have empty `exceptAll` in both directions. Keys unique. Zero `unix_seconds > LIMIT_S`. Schema equal by name, type, nullability and comment. Property map equal. Latest sidecar `deltaVersion` is at least the new version, and both min and max match `^[0-9]{4}-` without prefix `9999`. Canary `OK`.
- `_last_stats` gives the sidecar file index, not the table version. Match by the `deltaVersion` column.
- If the sidecar directory does not exist after the write, that is a failure, not a pass.
- `finally`: release the lock, and print whether the release matched.

### 17.4 Probes

- `evidence/probes/e6_canary_nine_tables.py`: read-only, new session. Policy must be `EXCEPTION`. For the nine tables, or a name list, print canary, over-limit count, latest sidecar `deltaVersion`, min and max. End with `E6_PASS` or `E6_FAIL`.
- `evidence/probes/e7_rule_agreement.py`: read-only. `%run NB_LIB_EXTRACT_RAWDATA`, `assert_utc_format()`. Print `time_rule_sql("c", "EPOCH_AUTO_TS")`, sorted `EPOCH_FN` keys, registry counts (18/22/11) and the 18 rows. Compare the printed SQL with the string from the local test. If it differs, stop.

### 17.5 Documents

Describe `EPOCH_AUTO_TS` in the convert-rule entries of `02_NAMING_CONVENTION.md` §5-series line for `convert_rule`, `03_OPERATOR_GUIDE.md` rule table, `NB_LIB_EXTRACT_RAWDATA.md` `CONVERT_RULES`, `CTRL_TABLES_CONTEXT.md` epoch entry, and `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV.md` epoch entry. In `mapping_slv_pn_product.md`, change the 18 rows of the nine tables and close note 4 for them only. The out-of-scope tables keep `EPOCH_S_TS`.

## 18. Verification

Local: the tests named in the Main brief, full pytest, then `python scripts/vv.py verify`.

Runtime acceptance:

| AC | Proof |
|---|---|
| 1 | e6 `E6_PASS` on nine tables in a new session, after repair and again after the extract run |
| 2 | Pipeline run id; node log `NB_SLV_PN_PRODUCT_SALE` SUCCESS. Offer SUCCESS is not counted as proof. `git diff` shows no edit to the sale notebook or the transform lib |
| 3 | e7 output equals git; restore order present in `runtime-runbook.md` before the enable step |
| 4 | Apply output: posts and products `REBUILT` with pinned sources 8 and 7; second apply: nine `DONE`, zero commits |

If the manual extract returns `NO_DATA`, record it. The behaviour of a MERGE on top of a rebuilt table is then observed on the first run with events, through section 13 monitoring.

`NB_GLD_SRV_PRODUCT_OFFER` sets `LEGACY`. Evidence of AC1 must come from a session where that notebook never ran.

## 19. Residual risks

- CRTAS on the real table differs from scratch behaviour. Mitigation: one 16-row pilot, then stop.
- DEV registry or lib changes between e3 and apply. Mitigation: e7 and the registry gate.
- The source later sends 11, 12 or at least 14 digit tokens. Extract fails loudly and keeps the watermark.
- Other tables on `EPOCH_S_TS` start receiving 13-digit tokens. Out of scope; section 13 monitoring covers only the nine tables.
