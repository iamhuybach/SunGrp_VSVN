RESULT: PASS

## Main brief

### Decision
Option A. `build` in `NB_GLD_SRV_POI_INFO` reads its own target and keeps `is_active = false`; every other row is `true`.
A new last cell in `NB_CREATE_DDL` (`PLAN`, `APPLY`, `ROLLBACK`) corrects old-inactive rows the node already owns, in one tagged MERGE.
Rollback uses the difference between versions `v_apply - 1` and `v_apply`. No backup table and no DDL, so `model-design.md` is not needed.
Deploy and prove the fixed node first, then APPLY, then the forced node run.

### Invariants Main must preserve
- A `poi_id` whose current target row is `false` stays `false` in the build, whether that row is live, soft-deleted or `LEGACY_INIT`. Filter only on `is_active`.
- A new row, a current `true` or a current NULL gives `true`, with the same `row_hash` input as today.
- `is_active` stays in `row_hash`. No `hash_exclude`, no new entry in `SPEC.inputs`, no library change.
- The backfill updates only rows with `load_origin IS NULL`, in the old-inactive set, and not already `false`. Soft-deleted rows are included.
- APPLY and ROLLBACK set only `is_active` and `updated_at`. `row_hash` and `deleted_at` are not touched.
- Both write only while holding `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M`, with `_refresh()` immediately before the MERGE.
- All pre-checks run before any write, and APPLY repeats them under the lock.
- Zero candidates means no MERGE and no commit.
- ROLLBACK touches only rows changed by the named APPLY commit that are still `false`.
- With default parameters the cell raises before any SQL.

### Edit list
| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | `notebooks/NB_GLD_SRV_POI_INFO.ipynb` | `srvinfobuild`, new `_was_inactive(ctx)` | Add the helper from §7: `current_target()`, `_require`, filter `false`, `distinct()`, warning `is_active_no_prior_state` when the target is missing or empty | `test_info_is_active_retains_false` passes |
| 2 | same | `srvinfobuild`, `build`, after the INT range guard | Left-join the helper result on `poi_id`; use a NULL boolean column when it returns `None` | No fan-out; `_was_inactive` is not in `OUT_COLS` |
| 3 | same | `srvinfobuild`, `build`, output select | Replace `F.lit(True).alias("is_active")` with the `when/otherwise` expression, same position | The constant is gone |
| 4 | same | `srvinfobuild`, `build`, `extra` aggregate | Add `is_active_false_kept` | The metric appears in `qg_json` |
| 5 | same | `srvinfobuild`, `SPEC` | Add `reads_self=True` | `test_node_specs` passes unchanged |
| 6 | same | `srvinfomd` | Replace the "hằng `true`" line with the keep-`false` rule and its limit | Text matches the mapping |
| 7 | `notebooks/NB_CREATE_DDL.ipynb` | new last cell `actkeepmd` | `[THÊM 12/12]` heading with the task id, the three actions and their parameters | Cell is second to last |
| 8 | same | new last cell `actkeeppy`, pure block | `old_inactive_sql`, `apply_sql`, `rollback_sql` from §8.2 between `# BEGIN_ACTKEEP_PURE` and `# END_ACTKEEP_PURE` | SQLite and SQL contract tests pass |
| 9 | same | `actkeeppy`, body | Parameters §8.1, pre-checks G1–G6 §8.3, APPLY §8.4, ROLLBACK §8.5; lock helpers in the shape of `d13rbpy` with one flow | `test_actkeep_cell_guarded` passes |
| 10 | `tests/test_gld_srv_poi_contract.py` | `test_info_is_active_literal_true` | Replace with `test_info_is_active_retains_false` | Passes |
| 11 | same | `test_d13_rollback_cell_guarded` | Limit the D-13 slice to its five cells; assert the two new cells are last | Passes |
| 12 | same | end of file | Add the three `test_actkeep_*` tests from §15.1 | Pass |
| 13 | `docs/context/mapping_gld_srv_poi_info.md` | §1.1, the two `is_active` bullets | Describe the rule, takeover from `LEGACY_INIT`, the limits (§6) and the recovery order after table recreation (§11) | No text says the node writes a constant |
| 14 | same | §1.2, row `is_active` | Transform: `false` when the current row is `false`, otherwise `true`. Leave the source cell empty | Mapping assertion passes |

Traps:
- `test_node_specs` forbids `deleted` and `lh_vv_gold` in code lines of `srvinfobuild`, including trailing comments.
- New cell ids must not match `d(13|20)[a-z]*`.
- Find the APPLY commit by exact tag **and** `operation = 'MERGE'`; auto-compaction can carry the same tag.
- Print `v_apply` before evaluating post-checks.

### Order and stop points
1. Edit rows 1–14, run the tests and `vv.py verify`.
2. Specialist review and risk gate.
3. Request the runbook: `python scripts/vv.py run-author 20261212-gld-info-is-active-retention --kind runbook`, based on §9, §11, §13, §15.2.
4. **STOP, user:** confirm that the legacy task finished RUN 7.3. Collect `pins` and `info.old_inactive_n` from its RUN 7.2 summary. Schedules and Copy Job stay paused.
5. User deploys both notebooks in one Git sync, then runs the node with `p_mode = DRY_RUN`, `p_force = true`.
6. **STOP, evidence:** the log must contain `is_active_false_kept`. If not, the old node is still deployed.
7. User runs the cell with `ACTION = "PLAN"`.
8. **STOP, evidence:** G1–G6 pass and Main has reviewed the candidate counts. The measured 1374 predates RUN 7.2, so explain any difference.
9. User runs APPLY, then APPLY again. The second must report 0 rows and no new version.
10. User runs the node: DRY_RUN, forced RUN, then a second forced RUN with the first run's input versions in `p_pinned_json`.
11. **STOP, evidence:** R1–R5 in §15.2.
12. **STOP, user decision, only if `takeover_false_n = 0`:** accept that takeover of an inactive `LEGACY_INIT` row is proven by code and tests, not by this run.
13. Report to D-13 so it can continue to its step 11.

ROLLBACK recreates flags that D-04 calls wrong, so it always needs a user decision.

### Tests and verification
Tests in `tests/test_gld_srv_poi_contract.py`:
- `test_info_is_active_retains_false`
- `test_actkeep_old_inactive_sql_semantics`
- `test_actkeep_merge_sql_contract`
- `test_actkeep_cell_guarded`
- `test_d13_rollback_cell_guarded` (changed)
- `test_node_specs` (unchanged, must pass)

Commands:
- `python -m pytest tests/test_gld_srv_poi_contract.py -q`
- `python -m pytest tests -q`
- `python scripts/vv.py verify 20261212-gld-info-is-active-retention`

Runtime pass criteria:
- `info.node_old_inactive_still_true_n = 0` and `info.r1_mismatch_n = 0` in `p11_post_run_checks.py`, scope `gld`, with the RUN 7.2 pins.
- Second APPLY: 0 rows.
- First forced RUN: counts equal the DRY_RUN just before it. They need not equal the backfill count.
- Retention query: `lost_false_n = 0` and `gained_false_n = 0`.
- Second forced RUN with pinned inputs: 0 inserted, 0 updated, 0 deactivated.

### Read only if needed
- §4 Alternatives: why no flag table, ledger table or hash rewrite (rows 1–5, 8–9).
- §7 Node design: code for rows 1–5.
- §8 Backfill design: code, pre-checks and sequences for rows 7–9.
- §10 Transactions, idempotency, concurrency: why the lock and `_refresh()` are mandatory (row 9).
- §11 Failure and recovery, §13 Rollout: runbook input and the limits in row 13.
- §15 Verification: test assertions (rows 10–12) and the R4 query.
- §17 Residual risks: includes the follow-up that the API does not filter on `is_active`.

# Architecture: 20261212-gld-info-is-active-retention

## 1. Decision

1. `NB_GLD_SRV_POI_INFO.build` reads its own target through `ctx.current_target()`. A `poi_id` whose current row has `is_active = false` is returned as `false`; every other row is returned as `true`. This is option A.
2. A new cell at the end of `NB_CREATE_DDL` (`actkeepmd`, `actkeeppy`) has three actions: `PLAN` (read-only), `APPLY`, `ROLLBACK`. `APPLY` is one Delta MERGE that sets only `is_active` and `updated_at` on node-owned, old-inactive rows.
3. The rollback record is the APPLY commit itself. It is tagged through `userMetadata`, and the changed rows are the difference between versions `v - 1` and `v`. No backup or ledger table is created.
4. The fixed node is deployed and proven before APPLY. APPLY runs before the first real node run.

No table, column, grain or key changes, so `model-design.md` is not required. Grain and key stay as in `docs/context/mapping_gld_srv_poi_info.md` §1.1 (one row per `poi_id`) and `SPEC.pk = ("poi_id",)`.

## 2. Scope and non-goals

In scope: the four files in `scope.files`, plus the Vietnamese runbook, written by the Author lane.

Non-goals:

- `is_recommended`, a reactivation signal, and API filtering on `is_active`.
- `NB_SETUP_LEGACY_GOLD_POI`, the shared library, and files of the two source tasks.
- Any DDL or PostgreSQL change.

Known follow-up outside scope: `docs/context/mapping_legacy_gold_to_gld_srv.md` row 26 still says the node writes `true`. The owner of that file should correct it at closeout.

## 3. Facts the design relies on

| Fact | Source |
|---|---|
| MATCHED writes every build column and clears `load_origin`. It fires on a hash difference, a soft-deleted row, or a non-NULL owner. | `sql_merge_target` in `NB_LIB_TRANSFORM_SLV_GLD` |
| `current_target()` returns `spark.table(trg)`, including soft-deleted rows, or `None` when the table does not exist. | `NodeContext.current_target`, `read_current` |
| `reads_self` is only a declaration. No library code branches on it. | Grep of the library |
| A manual node RUN takes the flow lock of `PL_VV_TRANS_SLV_TO_GLD_30M`. The legacy `gld` RUN takes the same lock. | `run_node`; `USE_LOCK`, `PL` in `NB_SETUP_LEGACY_GOLD_POI` |
| The legacy info MERGE does not claim node-owned rows (`claim_null` is left at `False`). | `write_insert_only(INFO_FQ, …)` |
| The SQL view `chk_row` matches the notebook's source priority and `vi_key` rule. One `legacy_poi_id` has exactly one language (`bad_key_n` guard), so dropping the losing `vi` row is equivalent to the notebook's anti-join on `legacy_poi_id`. | `p11_post_run_checks.py`; `lgpmain` stages `map` and `vi_key` |
| `test_node_specs` forbids the tokens `lh_vv_gold` and `deleted` in non-comment lines of `srvinfobuild`. | `tests/test_gld_srv_poi_contract.py` |
| `test_d13_rollback_cell_guarded` requires `d13rbpy` to be the last cell of `NB_CREATE_DDL`. | same file |
| No VACUUM is scheduled today. | `docs/context/99_PAIN_POINTS.md` F8 |

## 4. Alternatives

### 4.1 Where the state lives

| Option | For | Against | Result |
|---|---|---|---|
| A. Current target row | No DDL, edge or owner. Atomic with the row it describes. Covers node-owned and `LEGACY_INIT` rows with one rule. | Lost if the table is recreated. `false` is permanent until a signal exists. | **Selected** |
| B. Flag table in silver | Survives recreation of gold. | Needs DDL, an edge, an owner, a lock and a writer for a set that no live source updates. Two stores can disagree. | Rejected now. Reconsider when a reactivation signal exists. |
| C. Read the old gold in every build | Always derived from source. | Cross-workspace read every 30 minutes, gold reading gold, pins that expire. | Rejected |
| D. Keep `false` inside `sql_merge_target` | No self-read. | The stored value and `row_hash` disagree, so those rows look changed or stay wrong; it also affects every node. | Rejected |

The main weakness of A, state loss on recreation, has a recovery: APPLY re-derives the set from the old gold (§13).

### 4.2 Rollback record

| Option | For | Against | Result |
|---|---|---|---|
| Tagged commit plus time travel | One atomic commit. `diff(v - 1, v)` is exactly what that commit changed. No new table. | Needs the data files of `v - 1`; after a VACUUM past retention it is unavailable. | **Selected** |
| Ledger or backup table | Not limited by retention. | Two commits, so a crash between them records rows that were never changed. Adds a table and a cleanup duty. | Rejected |
| `RESTORE` | Simple. | Also reverts later node and legacy writes. | Rejected |

### 4.3 `row_hash` in the backfill

The backfill leaves `row_hash` unchanged. The stored hash was computed with `is_active = true`, and the node will compute one with `false`, so the next forced run rewrites those rows once and stores a correct hash. Recomputing the hash in the cell would copy library logic into a second writer for no gain. Setting it to NULL has the same effect as leaving it, but changes one more column.

## 5. Invariants

- **I1** If the current target row of a `poi_id` has `is_active = false`, whether live, soft-deleted or `LEGACY_INIT`, the build returns `false` for it.
- **I2** Otherwise the build returns `true`: new row, current `true`, or current NULL. The hash input of these rows is byte-identical to today's.
- **I3** The node never turns `false` into `true`. Only a legacy RUN (its own `LEGACY_INIT` rows) or an explicit ROLLBACK does.
- **I4** The backfill updates only rows with `load_origin IS NULL`, in the old-inactive set, whose flag is not `false`. It includes soft-deleted rows and does not change `deleted_at`.
- **I5** The backfill changes only `is_active` and `updated_at`.
- **I6** Old-inactive means any `USED` old row has `is_active = false`, at the pins of RUN 7.2.
- **I7** APPLY and ROLLBACK write only while holding the GLD_30M flow lock, refreshed immediately before the MERGE.
- **I8** With zero candidates no MERGE runs and no commit is created.
- **I9** ROLLBACK changes only rows that the named APPLY commit changed and that are still `false`.
- **I10** No node run happens between RUN 7.2 and deployment of the fixed node (D-25).

## 6. State ownership

| Row | Who may set `false` | Who may set `true` |
|---|---|---|
| `LEGACY_INIT` | Legacy RUN, from the old gold | Legacy RUN, when the old gold changes |
| Node-owned (`load_origin` NULL) | APPLY; carried over at takeover | Nobody today (D-03); ROLLBACK only as an operator action |
| New `poi_id` | — | Node on insert |

The node is a carrier of `false`, not a source of it.

Limits to document:

- If the old gold reactivates a POI after the node owns it, gold stays `false`.
- If the old gold deactivates a POI after the node owns it, gold stays `true` until APPLY is run with newer pins.
- A manual change to `true` on a node-owned row survives node runs, but a later APPLY sets it back to `false`.

## 7. Node design (`srvinfobuild`)

Reference shape:

```python
def _was_inactive(ctx):
    # D-04 / D-03: false của dòng hiện có là trạng thái bền (kể cả dòng đã xoá mềm, dòng LEGACY_INIT).
    cur = ctx.current_target()
    if cur is None or cur.limit(1).count() == 0:
        ctx.warn("is_active_no_prior_state", 1)
    if cur is None:
        return None
    _require(cur, ("poi_id", "is_active"), "bảng đích")
    return (cur.where(F.col("is_active") == F.lit(False)).select("poi_id").distinct()
            .withColumn("_was_inactive", F.lit(True)))
```

In `build`, after the INT range guard and before the output select:

```python
    kept = _was_inactive(ctx)
    rows = (rows.withColumn("_was_inactive", F.lit(None).cast("boolean")) if kept is None
            else rows.join(kept, "poi_id", "left"))
```

The output expression replaces the constant at the same position:

```python
F.when(F.col("_was_inactive").isNotNull(), F.lit(False)).otherwise(F.lit(True)).alias("is_active")
```

Add to the existing `extra` aggregate, so that no extra job is needed:

```python
F.sum(F.when(~F.col("is_active"), 1).otherwise(0)).alias("is_active_false_kept")
```

Add `reads_self=True` to `SPEC`.

Design points:

- Only the `false` rows are joined, after `distinct()`. The join cannot fan out, and the set is small (about 4,000 POIs by the latest PLAN).
- `_was_inactive` must not reach `OUT_COLS`; the final `select(*OUT_COLS)` already guarantees this.
- Filter only on `is_active`. Adding an owner or soft-delete condition would break I1.
- `SPEC.inputs` is unchanged. The target is not an input edge; `build_dag` rejects self-edges.
- `is_active` stays inside `row_hash`. Do not use `hash_exclude`.
- Keep the token `deleted` out of code lines, including trailing comments.

## 8. Backfill design (`actkeeppy`)

### 8.1 Parameters

| Name | Default | Meaning |
|---|---|---|
| `ACTION` | `"PLAN"` | `PLAN`, `APPLY` or `ROLLBACK`; any other value raises |
| `PINS_JSON` | `""` | The `pins` object copied from the RUN 7.2 summary. Required for PLAN and APPLY. |
| `EXPECT_OLD_INACTIVE_N` | `None` | `info.old_inactive_n` from the same summary. Required for APPLY. |
| `ROLLBACK_VERSION` | `None` | `v_apply` printed by APPLY. Required for ROLLBACK. |

Pins are not hard-coded: RUN 7.2 has not been reported yet, and a stale constant would derive a different set. With the defaults the cell raises before any SQL, so run-all cannot write.

### 8.2 Pure block

Keep the SQL builders between `# BEGIN_ACTKEEP_PURE` and `# END_ACTKEEP_PURE`, with no Spark use, so tests can execute them. The derivation uses only syntax that both Spark and SQLite accept, so the tests can run it on real rows.

```python
def old_inactive_sql(pm, idmap):
    """pm: pr (1 = nguồn ưu tiên), legacy_poi_id, lang, ingestion_source, source_id, created_at, is_active."""
    return f"""
WITH ids AS (SELECT DISTINCT source_id, legacy_ingestion_source, poi_id FROM {idmap} WHERE poi_id_status = 'OK'),
m AS (SELECT p.pr, p.legacy_poi_id, p.lang, p.created_at, p.is_active, i.poi_id
      FROM {pm} p JOIN ids i ON p.source_id = i.source_id AND p.ingestion_source = i.legacy_ingestion_source),
hl AS (SELECT DISTINCT legacy_poi_id AS h_legacy FROM {pm} WHERE pr = 1),
hn AS (SELECT DISTINCT poi_id AS h_new FROM m WHERE pr = 1),
w AS (SELECT m.* FROM m LEFT JOIN hl ON m.legacy_poi_id = hl.h_legacy LEFT JOIN hn ON m.poi_id = hn.h_new
      WHERE m.pr = 1 OR (hl.h_legacy IS NULL AND hn.h_new IS NULL)),
r AS (SELECT w.*, row_number() OVER (PARTITION BY poi_id, lang
                                     ORDER BY created_at DESC NULLS LAST, legacy_poi_id DESC) AS rn FROM w)
SELECT poi_id, max(CASE WHEN is_active = false THEN 1 ELSE 0 END) AS old_inactive
FROM r WHERE lang IS NULL OR lang <> 'vi' OR rn = 1 GROUP BY poi_id"""


def apply_sql(fq, view):
    return f"""
MERGE INTO {fq} t USING {view} s ON t.poi_id = s.poi_id
WHEN MATCHED AND t.load_origin IS NULL AND NOT (t.is_active <=> false)
THEN UPDATE SET t.is_active = false, t.updated_at = current_timestamp()"""


def rollback_sql(fq, view):
    return f"""
MERGE INTO {fq} t USING {view} s ON t.poi_id = s.poi_id
WHEN MATCHED AND t.is_active <=> false AND NOT (s.old_active <=> false)
THEN UPDATE SET t.is_active = s.old_active, t.updated_at = current_timestamp()"""
```

`pm` is a temp view: the UNION ALL of `{ws}.lh_vv_gold.dbo.poi_master VERSION AS OF {pin}`, with `pr = 1` for `sgr_visitvn_prd_batch` and `pr = 2` for `sgr_visitvn_dev`. `idmap` is `lh_vv_gold.dbo.gld_poi_legacy_id_map`. The APPLY view is this result filtered to `old_inactive = 1`.

### 8.3 Pre-checks

PLAN reports all of them. APPLY re-evaluates them while holding the lock and raises `Dừng trước khi ghi` on any failure.

| # | Check | Protects against |
|---|---|---|
| G1 | Both workspaces have an integer `poi_master` pin | Wrong or partial pins |
| G2 | Target has `poi_id`, `is_active` (boolean), `updated_at`, `deleted_at`, `load_origin`; each pinned `poi_master.is_active` is boolean | Schema drift |
| G3 | `legacy_poi_id` is unique within each pinned source, and `poi_id` is unique in the target | Wrong `vi_key` result, MERGE fan-out |
| G4 | Old-inactive count equals `EXPECT_OLD_INACTIVE_N` | Derivation that differs from the legacy notebook |
| G5 | `legacy_mismatch_n = 0`: for every live `LEGACY_INIT` row in the set, `is_active` equals the derived flag | APPLY before RUN 7.2, or with other pins |
| G6 | `inactive_absent_n = 0`: every old-inactive `poi_id` exists in the target | A POI that the node would later insert as `true` |

G5 enforces the runtime hold from the data: before RUN 7.2 the 2,608 measured `LEGACY_INIT` rows are still `true`, so APPLY refuses to run.

PLAN also prints `candidate_live_n`, `candidate_soft_deleted_n`, `candidate_null_n`, `node_old_inactive_n`, the target head version and the current lock owner. PLAN takes no lock.

### 8.4 APPLY sequence

1. Acquire the lock row `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M` with owner `actkeep-<uuid>`. Use the `_acquire`, `_refresh`, `_release` shape of `d13rbpy` with one flow and `LEASE_MINUTES = 90`.
2. Derive and persist the set, run G1–G6, count candidates.
3. With zero candidates: print `updated_n = 0` and finish without a MERGE.
4. `_refresh()`, set `userMetadata = ACTKEEP:APPLY:<uuid>`, run the MERGE, unset the setting.
5. Find the commit in `DESCRIBE HISTORY` by exact tag **and** `operation = 'MERGE'`. Auto-compaction in the same session can carry the same tag, so the tag alone is not a unique key.
6. Print JSON with `v_apply`, `v_before = v_apply - 1` and `updated_n` **before** evaluating post-checks, so a failed check never hides the version.
7. Post-checks on `diff(v_before, v_apply)`:
   - `updated_n` equals the candidate count and the number of rows whose flag changed;
   - `other_col_changed_n = 0` over all columns except `is_active` and `updated_at`, null-safe;
   - row counts are equal;
   - remaining candidates, live and soft-deleted, are 0.
8. `finally`: unset `userMetadata` if still set, unpersist, release the lock.

### 8.5 ROLLBACK sequence

1. Acquire the lock.
2. Require that history version `ROLLBACK_VERSION` is a `MERGE` whose tag starts with `ACTKEEP:APPLY:`.
3. Build the change set: rows whose `is_active` differs null-safely between `v - 1` and `v`, with `old_active` taken from `v - 1`. If time travel fails, raise before writing.
4. `_refresh()`, tag `ACTKEEP:ROLLBACK:<v>:<uuid>`, run the MERGE. Skip it when no row qualifies.
5. Post-check: no row in the change set is still `false`, and the updated count equals the qualifying count.

If APPLY committed more than once, roll back each version, newest first. ROLLBACK restores the flag value; `updated_at` moves forward on purpose so that downstream incremental copies see the change.

## 9. Ordering

1. Legacy task reports RUN 7.3 done and the user confirms. Schedules and Copy Job stay paused.
2. Deploy the node and `NB_CREATE_DDL` in one Git sync.
3. Node `DRY_RUN`, forced. The metric `is_active_false_kept` in its log proves the fixed code is deployed.
4. Backfill PLAN, review, APPLY, then APPLY again (0 rows).
5. Node `DRY_RUN`, then RUN forced, then RUN forced again with pinned inputs.
6. Checks in §15.2. D-13 then continues to its step 11.

APPLY before a run of the old node would be undone. A run of the fixed node before APPLY is harmless but leaves the old-inactive rows `true`, so it costs one extra forced run.

## 10. Transactions, idempotency, concurrency

**Commit boundaries.** The node run is one MERGE. APPLY is one MERGE. ROLLBACK is one MERGE. No step needs two data commits to be correct. Lock updates are separate commits and carry no business state.

**Idempotency.** `false` is absorbing in the node: applying the rule to its own output gives the same output. After one forced run the stored hash matches, so a second run over the same inputs updates 0 rows. APPLY and ROLLBACK are conditional on the current value, so a rerun finds no candidates.

**Lost update.** Without a lock, this sequence would lose a `false`: the node reads `true`, APPLY commits `false`, then the node merges its computed `true`. The flow lock closes the window because the node, the legacy `gld` RUN and the cell all take the same row. The node refreshes ownership before every MERGE attempt. The cell must do the same.

**Lazy self-read.** `run_node` persists the build result, but an evicted partition can be recomputed against a later snapshot. Under the lock the only later snapshot is the node's own commit, where every `false` is still `false`, so recomputation is safe. Nothing in `run_node` reads the build DataFrame after the MERGE; keep it that way.

**Lease.** The lock expires after 90 minutes. The cell does one filtered scan of two pinned tables and one small MERGE. If it loses the lease, `_refresh()` raises before writing.

## 11. Failure and recovery

| Failure | State | Recovery |
|---|---|---|
| A pre-check fails | Nothing written, lock released | Fix the cause; rerun |
| Session dies before the MERGE commits | Nothing written; lock held until expiry | Wait for expiry or release by the runbook; rerun APPLY |
| Session dies after the commit, before output | Flags correct; version not printed | Find `ACTKEEP:APPLY:` in `DESCRIBE HISTORY`; rerun APPLY gives 0 |
| Post-check fails after the commit | Committed; versions already printed | Read the printed counts; ROLLBACK with `v_apply` if the change is wrong |
| Node fails before its MERGE | Target unchanged | Rerun |
| Node MERGE is retried after an unknown outcome | Either old or new state | Same result, because the rule is absorbing |
| Old node runs by mistake after APPLY | Rows in its build become `true`, including rows taken over from `LEGACY_INIT` | Deploy the fixed node, then APPLY with the same pins. Those rows are node-owned, so APPLY covers them. |
| Target table recreated or emptied | Flags lost; node warns `is_active_no_prior_state` | Legacy RUN, then APPLY, before any node run |
| Pinned `poi_master` version no longer readable | APPLY raises before writing | New legacy PLAN and RUN with current pins, then APPLY with those pins |

## 12. Observability

- Node: `qg_json.metrics.is_active_false_kept` on every run. A drop between consecutive runs means `false` rows left the build or state was lost; compare with `deactivated`.
- Node: warning `is_active_no_prior_state` when the target is missing or empty. It is expected only in a new environment.
- Cell: one JSON line for pre-checks, one for the commit, one for post-checks. Store them under `evidence/results/`. Counts and versions only, no POI identifiers.
- Delta history: the tags `ACTKEEP:APPLY:` and `ACTKEEP:ROLLBACK:` are the durable audit trail.

## 13. Rollout, rollback and forward recovery

Rollout follows §9.

**Rollback of the data.** ROLLBACK with `v_apply`. It can run before or after node runs. The fixed node passes the restored `true` through, and the next forced run corrects the hash once. This re-creates the state that D-04 calls wrong, so it needs a user decision.

**Rollback of the node.** Redeploying the old notebook is not neutral: its next run writes `true` over every built row. Keep the schedule paused if this is ever needed, and treat it as a step towards a corrected node followed by APPLY.

**Preferred direction: forward.** Fixed node plus APPLY reaches the correct state from any starting point, as long as the pinned old gold is readable.

**Window.** ROLLBACK needs the files of `v_apply - 1`. Do not VACUUM `gld_srv_poi_info` until D-13 closes. If maintenance is introduced, its retention is the rollback window.

## 14. Security

No secrets, personal data or new permissions. The cell reads `poi_master` in `sgr_visitvn_prd_batch` and `sgr_visitvn_dev`, the same access the legacy notebook already uses. It writes only `gld_srv_poi_info` and the flow-lock row.

## 15. Verification

### 15.1 Local tests (`tests/test_gld_srv_poi_contract.py`)

| Test | Asserts |
|---|---|
| `test_info_is_active_retains_false` (replaces `test_info_is_active_literal_true`) | The literal constant is gone. The `when/otherwise` expression occurs once. `_was_inactive` uses `ctx.current_target()`, filters only `is_active`, applies `distinct()`. `hash_exclude` is absent. `SPEC` has `reads_self=True`. `is_active` still follows `is_bookable` in `OUT_COLS`. `is_active_false_kept` and `is_active_no_prior_state` are present. The mapping row states the keep-`false` rule. |
| `test_actkeep_old_inactive_sql_semantics` | Executes `old_inactive_sql` in SQLite: one inactive language is enough; NULL is active; prd wins over dev by old id and by new id; a losing `vi` row is ignored; `MISSING_EVIDENCE` map rows are ignored. |
| `test_actkeep_merge_sql_contract` | APPLY and ROLLBACK set exactly `is_active` and `updated_at`. APPLY requires `load_origin IS NULL`. Both contain only `WHEN MATCHED`. |
| `test_actkeep_cell_guarded` | `ACTION` defaults to `PLAN` and `PINS_JSON` to empty; validation precedes the first `spark.sql(`; each MERGE is preceded by `_refresh()`; the commit lookup filters `operation`; the JSON print precedes the post-check raise; `finally` releases the lock; no `DROP`, `DELETE`, `TRUNCATE`, `RESTORE`, `ALTER TABLE`, `CREATE TABLE`, `INSERT`. |
| `test_d13_rollback_cell_guarded` (changed) | The D-13 cells are still contiguous after `amdictdroppy`, and `actkeepmd`, `actkeeppy` are the last two cells. |

`test_node_specs` must pass unchanged.

### 15.2 Runtime checks (Fabric DEV, run by the user)

**R1.** `p11_post_run_checks.py` with `SCOPE = "gld"` and the RUN 7.2 pins, before APPLY and after the node run. After: `info.node_old_inactive_still_true_n = 0` and `info.r1_mismatch_n = 0`.

**R2.** Second APPLY prints `updated_n = 0`, and the head version is unchanged.

**R3.** Forced node RUN: `inserted`, `updated` and `deactivated` equal the DRY_RUN taken just before it. Do not expect `updated` to equal the backfill count; new silver data also counts.

**R4.** Retention across the forced run, with the versions before and after it:

```sql
WITH a AS (SELECT poi_id, is_active, load_origin FROM lh_vv_gold.dbo.gld_srv_poi_info VERSION AS OF <v_before_run>),
b AS (SELECT poi_id, is_active, load_origin FROM lh_vv_gold.dbo.gld_srv_poi_info VERSION AS OF <v_after_run>)
SELECT count_if(a.is_active = false) AS false_before_n,
       count_if(a.is_active = false AND NOT (b.is_active <=> false)) AS lost_false_n,
       count_if(NOT (a.is_active <=> false) AND b.is_active = false) AS gained_false_n,
       count_if(a.is_active = false AND a.load_origin = 'LEGACY_INIT' AND b.load_origin IS NULL) AS takeover_false_n
FROM a LEFT JOIN b ON a.poi_id = b.poi_id
```

`lost_false_n` and `gained_false_n` must be 0. `takeover_false_n` may be 0 if no inactive `LEGACY_INIT` row is in the build. In that case takeover is proven only by code and tests, because the build never looks at the owner; record that and let the user accept it.

**R5.** Second forced RUN with `p_pinned_json` set to the `v` values of the first run's `src_versions_json`: inserted, updated and deactivated are all 0. Pinning is needed because extraction into silver may still be running.

**R6.** Compare the node's `duration_ms` with earlier runs. The added work is one filtered scan of the target and one small join; its cost on F16 has not been measured.

ROLLBACK is not exercised on DEV by default, since it would recreate the wrong flags. If the user wants runtime proof, run ROLLBACK and then APPLY again before step 5 of §9.

## 16. Implementation plan

1. Edit `srvinfobuild` and `srvinfomd` (§7).
2. Append `actkeepmd` and `actkeeppy` to `NB_CREATE_DDL` (§8). Cell ids must not match `d(13|20)[a-z]*`.
3. Update tests (§15.1).
4. Update the mapping document: the two `is_active` bullets in §1.1, the `is_active` row in §1.2, and the limits from §6 with the recreation rule from §11.
5. Run `vv.py verify`, then the review and risk gates.
6. Request the runbook from the Author lane, using §9, §11, §13 and §15.2.

## 17. Residual risks

| Risk | Handling |
|---|---|
| `false` is permanent for node-owned rows | Accepted by the user (D-03); documented |
| State is lost if the table is recreated | Warning metric and the recovery order in §11 |
| Rollback window ends at VACUUM | No VACUUM is scheduled; hold it until D-13 closes |
| The serving API does not filter `srv_poi_info.is_active` (GATE-011 of the legacy task) | Out of scope; inactive POIs are still returned by the API after this task |
