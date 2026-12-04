RESULT: PASS

## Main brief

### Decision
Parent = `lh_vv_silver.dbo.slv_3p_poi` (D-01). Mechanism (D-02): a new input role `poi` and edge `slv_3p_poi` → both nodes; `gate_parent` (`left_semi` on `poi_id`) on the review frame and only on the google media frame; `poi` added to `required_inputs`; a non-blocking warning `orphan_poi_dropped`.
`ctrl_cdc_state` (D-03): delete the `src_tbl='brz_3rd_crawler_poi_stream'` rows of the orphan entity keys in the same runbook step. Roll back by re-insert from the version; never RESTORE (partner shares the table).
DEV config (D-04): runbook `INSERT … WHERE NOT EXISTS` while GLD_30M is paused. No NB_CREATE_DDL patch (out of scope).
Order (D-05): gate deploy and RUN → clean baseline → silver delete → RECOMPUTE with zero expected row change.

### Invariants Main must preserve
- After the RUN, no live non-`LEGACY_INIT` row in `gld_srv_poi_review` or in google `slv_poi_media_info` has a `poi_id` absent from `slv_3p_poi`.
- Rows with `load_origin='LEGACY_INIT'` do not change; their live counts equal the R0 capture.
- The partner media branch code is unchanged; `partner_media(i18n, services, ctx)` gets no gated frame.
- An empty `slv_3p_poi` → both nodes FAILED before any write (`poi` in `required_inputs`).
- The seed edges of each node equal `SPEC.inputs` exactly; the gate rows are appended at the END of `PIPELINE_CONFIG_ROWS`.
- The gate code contains no `deleted`, no `.cast(`, and no `.count()`; it adds exactly one `.first()` per notebook.
- The silver delete uses `MERGE … WHEN MATCHED THEN DELETE`, sourced from the orphan set at the recorded version and anti-joined against the current parent; `slv_3p_poi` count and version stay unchanged.
- The post-delete orphan query returns 0 for all 8 children; `ctrl_cdc_state` has 0 rows for the orphan key set.
- The post-delete RECOMPUTE changes 0 rows in every ENR, GLD_30M and GLD_1H node.
- Every runbook write is idempotent; reruns reuse the recorded versions and never re-capture them.

### Edit list
| # | file | anchor | change | done-when |
|---|---|---|---|---|
| 1 | notebooks/NB_GLD_SRV_POI_REVIEW.ipynb | `srvrvbuild` `gate_parent` (new) | add the helper from §8.1 | the function exists with `left_semi` and `left_anti` |
| 2 | notebooks/NB_GLD_SRV_POI_REVIEW.ipynb | `srvrvbuild` `build` | `poi=ctx.input("poi")`, `_require(poi,("poi_id",),"slv_3p_poi")`, `rv=gate_parent(rv,poi,ctx)` before `rv.select(` | the gate call comes before the select |
| 3 | notebooks/NB_GLD_SRV_POI_REVIEW.ipynb | `srvrvbuild` `SPEC` | inputs `+ "poi": "slv_3p_poi"`; `required_inputs=("review","poi")` | test_review_node_spec passes |
| 4 | notebooks/NB_GLD_SRV_POI_REVIEW.ipynb | `srvrvmd` | one line on the parent gate (§8.2) | the line exists |
| 5 | notebooks/NB_SLV_POI_MEDIA_INFO.ipynb | `slvmediabuild` `gate_parent` (new) | same helper (§8.1) | the function exists |
| 6 | notebooks/NB_SLV_POI_MEDIA_INFO.ipynb | `slvmediabuild` `build` | `poi=ctx.input("poi")`, `_require`, `media=gate_parent(media,poi,ctx)` before `google_media(media)` | partner call unchanged |
| 7 | notebooks/NB_SLV_POI_MEDIA_INFO.ipynb | `slvmediabuild` `SPEC` | inputs `+ "poi"`; `required_inputs=("media_3p","i18n","poi")` | test_node_specs passes |
| 8 | notebooks/NB_SLV_POI_MEDIA_INFO.ipynb | `slvmediamd` | one line (§8.3) | the line exists |
| 9 | notebooks/NB_SETUP_INITIAL_DDL.ipynb | `init_seed_ctrl` `PIPELINE_CONFIG_ROWS` end | append the comment and 2 rows (§8.4) | seed length 101 |
| 10 | tests/test_gld_srv_poi_contract.py | `test_review_node_spec`; new `test_review_parent_gate` | per §8.5 | pass |
| 11 | tests/test_poi_media_amenity_contract.py | `test_node_specs`, `test_media_build_static` (`.first()`==3); new `test_media_parent_gate` | per §8.5 | pass |
| 12 | tests/test_initial_ddl_contract.py | `ORPHAN_GATE_EDGES` const; `test_pipeline_config_rows_match_sources` (extend, 101); `test_review_edges_inactive_in_seed`; `test_gld_srv_review_patch_guards`; new `test_orphan_gate_edges_seed` | per §8.5 | pass |
| 13 | docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md | §10 table, query; §11 "Thiết kế" row | insert §19.1 text | rule and query present |
| 14 | docs/context/03_OPERATOR_GUIDE.md | §2.7, §2.11, §2.12.2 | insert §19.2 rows and subsection | lineage matches code |
| 15 | decision.md (task) | Quyết định hiện hành | D-01..D-05 rows | ledger filled |
| 16 | runtime-runbook.md (task, Vietnamese) | whole | R0–R11 from §15, SQL from §18, rollback §16 | every check has an expected value or "record" |

### Order and stop points
1. Rows 1–12; run the tests. STOP on failure (evidence).
2. Rows 13–16; run `vv.py verify`.
3. Reviews and the risk gate.
4. User runs R0–R3 in DEV (gate deploy, DRY_RUN, RUN). STOP: the user records R2 DRY_RUN diffs and the R3 checks (evidence).
5. R4 baseline RUN of ENR, GLD_30M, GLD_1H.
6. R5 pre-checks. STOP if any count ≠ evidence (contact, price, opening_hours, rating, amenity 271, distinct across the five 271; review 1; media 1; address 0; state rows for `slv_3p_poi` 0): user decision.
7. R6 delete: needs the user's explicit go (destructive). STOP on `numTargetRowsDeleted` ≠ R5 count.
8. R7–R9 checks; R10 unfreeze; R11 PostgreSQL after sync. The user records results, then `gates.runtime`.

### Tests and verification
- `python -m pytest tests/test_gld_srv_poi_contract.py::test_review_node_spec tests/test_gld_srv_poi_contract.py::test_review_parent_gate -q`
- `python -m pytest tests/test_poi_media_amenity_contract.py::test_node_specs tests/test_poi_media_amenity_contract.py::test_media_build_static tests/test_poi_media_amenity_contract.py::test_media_parent_gate -q`
- `python -m pytest tests/test_initial_ddl_contract.py::test_pipeline_config_rows_match_sources tests/test_initial_ddl_contract.py::test_review_edges_inactive_in_seed tests/test_initial_ddl_contract.py::test_gld_srv_review_patch_guards tests/test_initial_ddl_contract.py::test_orphan_gate_edges_seed -q`
- `python -m pytest tests -q`
- `python scripts/vv.py verify 20261204-3p-orphan-child-cleanup`

### Read only if needed
- §3 Decisions, §4 Alternatives → rows 15, 2, 6
- §8.1 Gate helper → rows 1, 5
- §8.2 / §8.3 → rows 2–8
- §8.4 → row 9; §8.5 → rows 10–12
- §12 Concurrency, §13 Partial failure, §15 Rollout → row 16
- §16 Rollback, §18 SQL templates → row 16
- §19 Docs content → rows 13–14
- §17 Risks (media orphan may be partner; promotion needs NB_CREATE_DDL) → rows 15–16

# Architecture: 20261204-3p-orphan-child-cleanup

Model design: not required. No table, column, grain or key changes. The node grain stays as each `NodeSpec.pk`, and the silver L1 grain stays as the key in `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md` §8. `model-design.md` is therefore not a blocking input.

## 1. Scope

1. **Parent gate (P2).** `NB_GLD_SRV_POI_REVIEW` (`srvrvbuild`) and the google branch of `NB_SLV_POI_MEDIA_INFO` (`slvmediabuild`) get a new input role `poi` -> `slv_3p_poi`. A 3P row passes only when a row of the pinned `slv_3p_poi` version has its `poi_id` (`left_semi`). The number of distinct dropped `poi_id` goes into `qg_json` as the warning `orphan_poi_dropped`. Two new edges go into `PIPELINE_CONFIG_ROWS` (`init_seed_ctrl`), and the same two rows are inserted into DEV `ctrl_mng_pipeline_config` by a runbook step.
2. **Silver L1 cleanup (P3).** A runbook step that the user runs by hand in Fabric DEV. It deletes the orphan rows from the 7 `slv_3p_poi_*` children that have orphans. It also deletes the `ctrl_cdc_state` rows (`src_tbl = 'brz_3rd_crawler_poi_stream'`) of the same orphan entities. It captures versions before the delete, asserts the counts against the evidence, and rolls back by re-insert from the captured version.
3. **Recurrence rule (docs).** An operator rule plus the orphan check query, in `NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md` §10 and `03_OPERATOR_GUIDE.md` §2.12.2. Lineage rows for the new join go in §2.7 and §2.11.
4. Tests: `test_gld_srv_poi_contract.py`, `test_poi_media_amenity_contract.py`, `test_initial_ddl_contract.py`.

## 2. Non-goals

- No change to the 3P extract, `build_merge_sql`, or `NB_LIB_TRANSFORM_SLV_GLD` (MERGE, owner rule D-04, `_resolve_node`).
- No direct write to gold or to PostgreSQL `apps.srv_poi_*`. Gold converges only through the existing MERGE soft delete.
- No change to `LEGACY_INIT` rows or to D-04.
- No `NB_CREATE_DDL` patch cell; that file is outside `scope.files` (see D-04 and §15 Rollout). Promotion beyond DEV is out of this task.
- `mapping_gld_srv_poi_review.md` and `mapping_poi_media_info.md` are outside scope. Their column mapping does not change; the join note is a follow-up (§17).
- Partner (`slv_pn_*`), `notebooks_lgc/`, commit and push.

## 3. Decisions (Main records them in `decision.md`)

| ID | Topic | Decision |
|---|---|---|
| D-01 | Parent set | `lh_vv_silver.dbo.slv_3p_poi` (all rows; silver L1 has no `deleted_at`). |
| D-02 | Mechanism | A new edge and input role `poi` on both nodes. `left_semi` on `poi_id` before any projection (review) or on the google branch only (media). `poi` is in `required_inputs`. Dropped orphan POIs are counted with `ctx.warn("orphan_poi_dropped", n)`; this is not a block. |
| D-03 | `ctrl_cdc_state` | Delete, in the same runbook step, every `ctrl_cdc_state` row with `src_tbl = 'brz_3rd_crawler_poi_stream'` whose `entity_key` is in the global orphan set (any `trg_tbl`). Also delete state rows keyed by the row key of orphan review and media rows (only relevant for an old `state_key = row` history). Roll back by re-insert from the captured version; `RESTORE` is forbidden because partner shares the table. |
| D-04 | DEV config apply | Runbook SQL `INSERT … WHERE NOT EXISTS` on the natural key, in a window where GLD_30M is paused and its flow lock is free. Code and config switch together in that window. |
| D-05 | Order | Gate first (deploy and RECOMPUTE, so the gate is proven on its own), then a clean-baseline run, then the silver delete, then RECOMPUTE with an expected zero downstream row change. |

## 4. Alternatives

**Parent set.**

| Option | For | Against | Verdict |
|---|---|---|---|
| `slv_3p_poi` | It is the exact parent in the request's invariant. Written by the extract (FL_00 DOC), so it is a leaf source in GLD_30M with no new node ordering. The gate and the cleanup check use the same set. | It does not align reviews with what serving `info` shows. | **Selected** |
| `slv_poi_entity_non_enrich` (live) | Matches `gld_srv_poi_info`. | The entity may drop 3P POIs for its own rules (place type, priority). Gating on it would soft-delete reviews and media of valid 3P POIs, which this request does not want; no evidence sizes that set. It also couples the GLD_30M nodes to the ENR_15M node's state. | Rejected |

**Mechanism.**

| Option | Verdict |
|---|---|
| New edge and `left_semi` in `build` (D-02) | **Selected.** Uses the existing pinned-version reads and edge watermark. A parent change marks the node dirty, so a late parent commit heals on the next run. |
| Fail the node (`QualityGateError`) when an orphan exists | Rejected. The extract commits its 9 tables in parallel, not atomically. A node that pins versions mid-extract could see a child before its parent and would then block serving refresh. Dropping the row and re-adding it on the next run is safe. |
| Delete branch in the extract MERGE | Out of scope. |
| Gate only by cleaning silver (no code change) | Rejected. It does not prevent recurrence. |

**`ctrl_cdc_state` keep vs delete.** Keeping is harmless today, because the orphan entities are not in bronze. But if those entities come back with `crawled_at` ≤ the stored state (for example, old raw re-ingested), the stale check skips the children while the parent (which has no state) is inserted. That creates a parent-without-child gap. Deleting keeps "state row exists ⇔ entity exists in silver", which is the same principle as the item-3 rule. The cost is a write on a shared ctrl table. This is mitigated by an `src_tbl`-scoped predicate, the pause window, and re-insert rollback. **Delete selected.**

## 5. Invariants

- I1. After this task, `gld_srv_poi_review` and the google rows of `slv_poi_media_info` contain no live row whose `poi_id` is not in `slv_3p_poi`, except rows with `load_origin IS NOT NULL`.
- I2. No row with `load_origin = 'LEGACY_INIT'` changes. The gate only removes source rows, and the MERGE never soft-deletes a row that has an owner, so a LEGACY row can only stop being matched; it cannot be modified. Live LEGACY_INIT counts in `gld_srv_poi_info` and `gld_srv_poi_review` stay equal to the R0 capture.
- I3. The partner media branch is byte-for-byte unchanged. The gate never touches rows with `source_name = 'partner'`.
- I4. An empty `slv_3p_poi` fails both nodes before any write (`required_inputs`). It never causes a mass soft delete.
- I5. `spec.inputs` and the active edges match exactly in the seed and in DEV. A mismatch raises `ConfigError` in `_resolve_node` before any write (fail-closed).
- I6. The silver delete removes only rows whose `poi_id` is absent from the current `slv_3p_poi` and was in the orphan set at the captured versions. `slv_3p_poi`'s row count and version do not change.
- I7. After the delete: the orphan query returns 0 for all 8 children, and `ctrl_cdc_state` has 0 rows for the global orphan set.
- I8. The post-delete RECOMPUTE changes 0 rows (inserted, updated, soft-deleted) in every ENR, GLD_30M and GLD_1H node.
- I9. Every runbook write is idempotent. A rerun with the recorded versions is a no-op once applied.

## 6. State ownership

| State | Owner | This task |
|---|---|---|
| `slv_3p_poi*` | 3P extract (MERGE, never deletes) | A one-off hand DELETE (MERGE … DELETE) in the runbook only. |
| `ctrl_cdc_state` (partition `src_tbl`) | Extract `commit_state`; shared with partner | A one-off delete limited to `src_tbl = 'brz_3rd_crawler_poi_stream'`. |
| `ctrl_mng_pipeline_config` | `NB_SETUP_INITIAL_DDL` seed and patch cells | Seed: 2 rows appended. DEV: 2 rows inserted by the runbook. |
| `ctrl_mng_watermark` edge rows | `NB_00` `advance_edges` | No edits. The new edges start with no watermark, so they are dirty and the node runs on the next orchestration. |
| `gld_srv_poi_review`, `slv_poi_media_info`, `gld_srv_poi_media_gallery` | Node MERGE | Converge through the existing soft delete. |
| `apps.srv_poi_*` | External sync by `updated_at` | Read-only checks. |

## 7. Grain and keys

No change. `gld_srv_poi_review` pk `review_id`; `slv_poi_media_info` pk (`media_id`, `poi_id`). Silver L1 keys: `poi_id` for the DOC tables, `review_id` for review, `media_dedup_key` for media. `ctrl_cdc_state` entity key with `state_key = doc` is `poi_id` for every table (`03_OPERATOR_GUIDE.md` §1.6). The gate joins on `poi_id` only, and `slv_3p_poi` is unique on `poi_id`, so `left_semi` can drop rows but never duplicate them.

## 8. Code design

### 8.1 Gate helper (same body in both notebooks, defined in the build cell)

```python
def gate_parent(df, poi, ctx):
    """Giữ dòng có poi_id trong slv_3p_poi (left_semi). Đếm poi_id mồ côi bị bỏ vào qg_json."""
    keys = poi.select("poi_id").where(F.col("poi_id").isNotNull()).distinct()
    dropped = df.join(keys, "poi_id", "left_anti").agg(F.countDistinct("poi_id").alias("n")).first()["n"]
    ctx.warn("orphan_poi_dropped", dropped)
    return df.join(keys, "poi_id", "left_semi")
```

Constraints from the existing tests: do not use the token `deleted`, `.cast(`, or `.count()`, and add no other `.first()`. A `NULL` `poi_id` is dropped by `left_semi`. The extract already rejects a `NULL` doc key, so in practice there are none.

### 8.2 `NB_GLD_SRV_POI_REVIEW` / `srvrvbuild`

- `build`: `poi = ctx.input("poi")`. Add `_require(poi, ("poi_id",), "slv_3p_poi")` after the existing `_require` calls. After `_types(...)` and before `review = rv.select(...)`, add `rv = gate_parent(rv, poi, ctx)`. Rating handling is unchanged.
- `SPEC`: `inputs={"review": "slv_3p_poi_review", "rating": "slv_3p_poi_rating", "poi": "slv_3p_poi"}`, `required_inputs=("review", "poi")`.
- `srvrvmd`: add one line: "Chỉ giữ review có `poi_id` trong `slv_3p_poi` (left_semi, vai trò `poi`). poi_id mồ côi bị bỏ được đếm ở cảnh báo `orphan_poi_dropped`."

### 8.3 `NB_SLV_POI_MEDIA_INFO` / `slvmediabuild`

- `build`: `poi = ctx.input("poi")`; add `_require(poi, ("poi_id",), "slv_3p_poi")`; set `media = gate_parent(media, poi, ctx)` before `google_media(media)`. `partner_media(...)` is unchanged.
- `SPEC`: `inputs` adds `"poi": "slv_3p_poi"`; `required_inputs=("media_3p", "i18n", "poi")`.
- `slvmediamd`: one line: "Nhánh google chỉ giữ ảnh có `poi_id` trong `slv_3p_poi` (left_semi, vai trò `poi`); nhánh partner không đổi."

### 8.4 `NB_SETUP_INITIAL_DDL` / `init_seed_ctrl`

Append at the end of `PIPELINE_CONFIG_ROWS`, after the `gld_srv_product_offer` block. Appending at the end keeps the existing positional tests (`test_srv_poi_serving_contract` price-edge position) valid.

```python
    # [THÊM 04/12] 20261204-3p-orphan-child-cleanup: cổng cha slv_3p_poi cho review và media.
    (_GLD30, _S, 'slv_3p_poi', _G, 'gld_srv_poi_review', 1, 1, 'RECOMPUTE', None, None, 'NB_GLD_SRV_POI_REVIEW'),
    (_GLD30, _S, 'slv_3p_poi', _S, 'slv_poi_media_info', 1, 1, 'RECOMPUTE', None, None, 'NB_SLV_POI_MEDIA_INFO'),
```

`slv_3p_poi` is not a RECOMPUTE target anywhere (it is FL_00 DOC), so the cadence-owner check in `test_pl_cadence_seed` is unaffected. Each node keeps exactly one pipeline, one `load_mode` and one `nb_name`.

### 8.5 Tests

`tests/test_gld_srv_poi_contract.py`
- `test_review_node_spec`: `inputs` gains `"poi": "slv_3p_poi"`; `required_inputs == ("review", "poi")`.
- New `test_review_parent_gate`: `srvrvbuild` defines `gate_parent` with `"left_semi"` and `"left_anti"`. `build` calls `gate_parent(rv, poi, ctx)` before `rv.select(`. The source contains `ctx.warn("orphan_poi_dropped"`.

`tests/test_poi_media_amenity_contract.py`
- `test_node_specs`: the media `inputs` add `poi`; `required_inputs == ("media_3p", "i18n", "poi")`.
- `test_media_build_static`: `source.count(".first()") == 3`. Add a comment explaining that the third is the gate count.
- New `test_media_parent_gate`: inside `build`, `gate_parent(media, poi, ctx)` comes before `google_media(media)`. `partner_media(i18n, services, ctx)` is called with no gated frame. `gate_parent` uses `left_semi`.

`tests/test_initial_ddl_contract.py`
- Module constant `ORPHAN_GATE_EDGES` = the 2 tuples from §8.4, with literal pipeline and schema strings.
- `test_pipeline_config_rows_match_sources`: `expected.extend(ORPHAN_GATE_EDGES)` after the `gldprdddlpy` loop; `len(expected) == 101`.
- `test_review_edges_inactive_in_seed`: `active == {"slv_3p_poi_review", "slv_3p_poi_rating", "slv_3p_poi"}`.
- `test_gld_srv_review_patch_guards`: compare `got` after filtering `row[2] != "slv_3p_poi"`; then assert the gate row equals `ORPHAN_GATE_EDGES[0]`.
- New `test_orphan_gate_edges_seed`: each gate row appears exactly once. No row has `trg_tbl == "slv_3p_poi"` with a `load_mode` in (`RECOMPUTE`, `APPEND`). The `PL_VV_TRANS_SLV_TO_GLD_30M` edges of the two nodes have role sets equal to the `SPEC.inputs` values (parse `_spec` of both notebooks).

## 9. Ordering

Runtime order (D-05): R0 capture → R1 freeze → R2 gate deploy and RUN → R3 gate checks → R4 baseline (all edges clean) → R5 pre-delete checks and versions → R6 delete → R7 post-delete checks → R8 RECOMPUTE → R9 downstream checks → R10 unfreeze → R11 PostgreSQL checks. Within R6: the 7 child tables first (any order), then `ctrl_cdc_state` last. The state key set is computed from the captured child versions, so it stays valid after the children are deleted.

Pipeline order: no node-to-node edge is added. `slv_3p_poi` is a leaf source for GLD_30M. A child version committed before its parent within one extract run drops that child for one cycle at most; the parent edge then becomes dirty and the next run adds it back.

## 10. Transaction and commit boundaries

- Node: unchanged. One MERGE commit per node run, after the QG.
- Runbook R6: one Delta commit per table (7 children and 1 `ctrl_cdc_state`). There is no cross-table atomicity. Every step is idempotent and safe in any partial state (§13).
- DEV config insert: one commit. Code publish and config insert happen in the same paused window. A gap between them is fail-closed (I5).

## 11. Idempotency

- Gate: deterministic for pinned versions. A rerun gives the same frame, so the MERGE is a no-op.
- Delete: `MERGE … WHEN MATCHED THEN DELETE`. The source is the orphan set at the recorded version, anti-joined against the current parent. A rerun matches 0 rows. Never re-capture versions after R6 has started; reuse the recorded ones.
- Config insert: `WHERE NOT EXISTS` on (`pl_name`, `src_schema`, `src_tbl`, `trg_schema`, `trg_tbl`).
- Rollback inserts: anti-join on the table key, so a rerun inserts 0 rows.

## 12. Concurrency

- Pause the GLD_30M, ENR_15M and GLD_1H triggers, and the FL_00 trigger (partner extract writes `ctrl_cdc_state`). Before each write step, confirm that no `RUNNING` row exists in `ctrl_log_run` for these pipelines or for `src_tbl = 'brz_3rd_crawler_poi_stream'`, and that the flow lock row has a NULL or expired `lock_exec_id`. The 3P extract has no pipeline activity (§10 of the extract doc), so it only needs the check.
- Each R6 step asserts that the current version of `slv_3p_poi` equals the recorded `v_P`. If it does not → STOP.
- The `ctrl_cdc_state` MERGE predicate starts with the literal partition `t.src_tbl = 'brz_3rd_crawler_poi_stream'`. On `ConcurrentModificationException`, rerun the step (idempotent).

## 13. Retry, recovery and partial failure

| Failure point | State | Action |
|---|---|---|
| R2: config inserted, notebook not published (or the reverse) | Both nodes raise `ConfigError` before any write | Finish the missing half, or roll back the other half. No data change. |
| R2 RUN fails in one node | That node's MERGE was not committed; the edge did not advance | Fix and rerun NB_00. |
| R4/R5 count mismatch | Nothing written | STOP for a user decision; take a new probe. |
| R6 fails after k of 7 tables | k tables clean; state not deleted | Rerun R6 with the recorded versions. Clean tables match 0; the rest proceed. |
| R6 child tables done, state step failed | State rows remain (harmless; the same as the keep alternative) | Rerun the state step. |
| R8 a node fails | No commit for that node | Rerun NB_00 after the fix. |
| R9 shows non-zero row changes | Unexpected downstream effect | STOP; compare node `diff` in `ctrl_log_table_run`. Roll back silver (§16) if the delete caused it. |

## 14. Observability

- `ctrl_log_table_run.qg_json.warns.orphan_poi_dropped` for `gld_srv_poi_review` and `slv_poi_media_info`. A value > 0 means the parent is missing for that many POIs; persistent non-zero values mean recurrence. Expected values in R2 DRY_RUN: review = the count of orphan review POIs (evidence: 1), media = the count of orphan google media POIs (evidence: 1). They are 0 after R6.
- The node diff counts (inserted, updated, soft-deleted) in `ctrl_log_table_run` prove I8.
- `DESCRIBE HISTORY` `operationMetrics.numTargetRowsDeleted` per R6 commit must equal the R5 orphan row count.
- The orphan check query (§19) is the standing post-extract check.

## 15. Rollout (DEV)

The runbook (Vietnamese, written by Main in `runtime-runbook.md`) follows §9. Key SQL is in §18. Expected values come from evidence only:
- R0 capture (no writes): live LEGACY_INIT counts in `gld_srv_poi_info` and `gld_srv_poi_review`, plus the set of LEGACY_INIT orphan `poi_id` (evidence: 4). Live non-LEGACY review rows with `poi_id` not in `slv_3p_poi` (evidence: 5 rows, 1 POI = `55b1a432-428e-a792-b9c2-f85147b7fa72`). Live `slv_poi_media_info` rows with `poi_id` not in `slv_3p_poi`, **split by `source_name`**. Evidence reports 1 orphan POI without a source split, and partner `poi_id` are never in `slv_3p_poi`; only `google` counts toward I1. Also record `gld_srv_poi_media_gallery` live rows for those google POIs.
- R2: publish both notebooks; insert the 2 config rows; verify that each node's active edges equal its `spec.inputs`. Run NB_00 `PL_VV_TRANS_SLV_TO_GLD_30M` with `p_mode = PLAN`, then `DRY_RUN` (record the review soft-delete count; expected 5 attributable to the leak POI), then `RUN`.
- R3: I1 holds; I2 counts equal R0.
- R4: run NB_00 ENR_15M, then GLD_30M, then GLD_1H with `RUN`, so every edge is clean before the delete.
- R5: assertions (STOP on mismatch). Distinct orphan `poi_id` per child: address 0; contact, price, opening_hours, rating, amenity 271 each, and 271 distinct across those five; review 1; media 1. `slv_3p_poi` has 0 state rows for the global set. Record per table the version, row count and orphan row count; record the global orphan set size; record the review and media orphan `poi_id` (UUID only); record the `ctrl_cdc_state` version and the matching state rows by `trg_tbl`. Run `SHOW TBLPROPERTIES` to note the retention: the rollback window ends when `VACUUM` removes the deleted files.
- R8: NB_00 ENR_15M, GLD_30M, GLD_1H `RUN`.
- R11: after the next sync, `apps.srv_poi_review` has 0 live rows for the leak POI, and `apps.srv_poi_media_gallery` has 0 live rows for the google orphan POI. Live rows for the 4 LEGACY POIs equal the pre-run count.

Promotion beyond DEV needs the same two config rows. The repository convention for existing environments is an `NB_CREATE_DDL` patch cell, which is outside this task's scope. This is a recorded follow-up (§17).

## 16. Rollback and forward recovery

- **Gate rollback:** in a paused window, `UPDATE ctrl_mng_pipeline_config SET is_active = 0` for the two gate rows and republish the previous notebooks together. Gold rows already soft-deleted come back only if their source rows still exist. **Forward recovery is preferred:** fix the code and rerun; the MERGE revives a wrongly soft-deleted row (`deleted_at IS NOT NULL` counts as changed) once its source row returns.
- **Silver rollback:** re-insert from `v_T` (§18.4). Allow `RESTORE TABLE … TO VERSION AS OF v_T` only when the table's latest commit is the R6 delete itself. Re-inserted orphans do not leak again downstream, because the gate holds.
- **`ctrl_cdc_state` rollback:** re-insert from `v_S`, limited to the orphan key set (§18.4). Never `RESTORE`: it would revert partner commits.
- **Config rollback:** `is_active = 0`. Do not delete the row; the seed keeps history.
- All rollback must finish within the Delta file retention recorded in R5.

## 17. Risks and follow-ups

- The media orphan in `slv_poi_media_info` may be a partner POI (see §15 R0). The design is unaffected; acceptance checks count only `source_name = 'google'`.
- Edge promotion to UAT/PROD needs an `NB_CREATE_DDL` patch cell (out of scope).
- The mapping docs for review and media do not mention the parent join (out of scope).
- During a full reload after a wipe, a partially loaded parent can soft-delete reviews and media for POIs not yet reloaded; they heal on the next run. The operator rule therefore requires GLD_30M to stay paused until the reload and the orphan check finish.

## 18. Runbook SQL (templates; Main copies them into `runtime-runbook.md`)

### 18.1 DEV config insert (R2)

```sql
INSERT INTO lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
  (id, pl_name, src_schema, src_tbl, trg_schema, trg_tbl, is_active, priority, load_mode, align_path, dedup_order, nb_name)
SELECT COALESCE((SELECT MAX(id) FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config), 0) + t.seq,
       'PL_VV_TRANS_SLV_TO_GLD_30M', 'lh_vv_silver.dbo', 'slv_3p_poi', t.trg_schema, t.trg_tbl,
       1, 1, 'RECOMPUTE', CAST(NULL AS STRING), CAST(NULL AS STRING), t.nb_name
FROM VALUES
  (1, 'lh_vv_gold.dbo', 'gld_srv_poi_review', 'NB_GLD_SRV_POI_REVIEW'),
  (2, 'lh_vv_silver.dbo', 'slv_poi_media_info', 'NB_SLV_POI_MEDIA_INFO')
  AS t(seq, trg_schema, trg_tbl, nb_name)
WHERE NOT EXISTS (
  SELECT 1 FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config c
  WHERE c.pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M' AND c.src_schema = 'lh_vv_silver.dbo'
    AND c.src_tbl = 'slv_3p_poi' AND c.trg_schema = t.trg_schema AND c.trg_tbl = t.trg_tbl);
```

Before inserting, confirm that the existing active edges of both nodes have `pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M'`. If they do not, STOP.

### 18.2 Child delete (R6), one per table with orphans > 0

```sql
-- assert: current version of slv_3p_poi = v_P (recorded in R5)
MERGE INTO lh_vv_silver.dbo.<T> AS t
USING (
  SELECT DISTINCT c.poi_id
  FROM lh_vv_silver.dbo.<T> VERSION AS OF <v_T> c
  LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON c.poi_id = p.poi_id
) AS s
ON t.poi_id = s.poi_id
WHEN MATCHED THEN DELETE;
```

`<T>` ∈ contact, price, opening_hours, rating, amenity, review, media. Skip address (0 orphans) so no empty commit is made. After each table, check `numTargetRowsDeleted` against the R5 orphan row count.

### 18.3 `ctrl_cdc_state` delete (R6, last)

```sql
CREATE OR REPLACE TEMP VIEW orphan_state_keys AS
WITH o AS (
  SELECT poi_id, CAST(NULL AS STRING) AS row_key, CAST(NULL AS STRING) AS trg_tbl FROM lh_vv_silver.dbo.slv_3p_poi_contact VERSION AS OF <v_contact>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_price VERSION AS OF <v_price>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours VERSION AS OF <v_oh>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_rating VERSION AS OF <v_rating>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_amenity VERSION AS OF <v_amenity>
  UNION ALL SELECT poi_id, review_id, 'slv_3p_poi_review' FROM lh_vv_silver.dbo.slv_3p_poi_review VERSION AS OF <v_review>
  UNION ALL SELECT poi_id, media_dedup_key, 'slv_3p_poi_media' FROM lh_vv_silver.dbo.slv_3p_poi_media VERSION AS OF <v_media>
), orphan AS (
  SELECT o.* FROM o LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON o.poi_id = p.poi_id
)
SELECT DISTINCT poi_id AS entity_key, CAST(NULL AS STRING) AS trg_tbl FROM orphan
UNION
SELECT DISTINCT row_key, trg_tbl FROM orphan WHERE row_key IS NOT NULL;

MERGE INTO lh_vv_ctrl.dbo.ctrl_cdc_state AS t
USING orphan_state_keys AS s
ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
   AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
WHEN MATCHED THEN DELETE;
```

R5 records the count of state rows matched by this view, split by `trg_tbl` and by key kind. The delete count must equal it. If a row key equals a `poi_id`, the MERGE raises a multiple-match error; this is fail-closed, so STOP.

### 18.4 Rollback re-insert

```sql
-- silver child <T>, key <K> (poi_id | review_id | media_dedup_key)
INSERT INTO lh_vv_silver.dbo.<T>
SELECT b.* FROM lh_vv_silver.dbo.<T> VERSION AS OF <v_T> b
LEFT ANTI JOIN lh_vv_silver.dbo.<T> c ON b.<K> = c.<K>
WHERE b.poi_id NOT IN (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi VERSION AS OF <v_P>);

-- ctrl_cdc_state (orphan_state_keys recreated from the same recorded versions)
INSERT INTO lh_vv_ctrl.dbo.ctrl_cdc_state
SELECT b.* FROM lh_vv_ctrl.dbo.ctrl_cdc_state VERSION AS OF <v_S> b
JOIN orphan_state_keys s
  ON b.src_tbl = 'brz_3rd_crawler_poi_stream' AND b.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR b.trg_tbl = s.trg_tbl)
LEFT ANTI JOIN lh_vv_ctrl.dbo.ctrl_cdc_state c
  ON c.src_tbl = b.src_tbl AND c.trg_tbl <=> b.trg_tbl AND c.entity_key = b.entity_key;
```

Note: in the `ctrl_cdc_state` re-insert, the `LEFT ANTI JOIN` applies to the output of the inner join. Spark accepts this chained join. If the column list has changed since the captured version, `b.*` fails closed; in that case list the columns explicitly.

## 19. Docs content (Vietnamese, inserted by Main)

### 19.1 `NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md` §10

New rows for the table:

| Việc | Cách |
|---|---|
| Tạo lại / xoá dữ liệu một bảng `slv_3p_poi*` | Không làm riêng một bảng. MERGE extract không xoá, nên bảng con giữ `poi_id` mà cha mới không còn. Làm cả 9 bảng active (`slv_3p_poi`, `_address`, `_contact`, `_price`, `_opening_hours`, `_rating`, `_amenity`, `_review`, `_media`) cùng mọi dòng `ctrl_cdc_state` có `src_tbl = 'brz_3rd_crawler_poi_stream'`, trong một cửa sổ. |
| Thứ tự | 1) Kiểm bronze còn đủ raw cần nạp lại. 2) Tạm dừng trigger FL_00, ENR_15M, GLD_30M, GLD_1H; không có lần chạy `RUNNING`. 3) `DELETE FROM` cả 9 bảng (giữ lịch sử Delta, không `DROP` / `CREATE OR REPLACE`) và `DELETE FROM lh_vv_ctrl.dbo.ctrl_cdc_state WHERE src_tbl = 'brz_3rd_crawler_poi_stream'`. 4) Chạy extract `full_reload = True`. 5) Chạy câu kiểm tra mồ côi bên dưới: mọi dòng = 0. 6) Mở lại trigger. |
| Cảnh báo `orphan_poi_dropped` > 0 | `gld_srv_poi_review` / `slv_poi_media_info` đã bỏ dòng con không có cha trong `slv_3p_poi`. Chạy câu kiểm tra mồ côi. |

Orphan check query (in the same section, after the reject query):

```sql
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_address' AS trg_tbl, COUNT(DISTINCT c.poi_id) AS orphan_poi FROM lh_vv_silver.dbo.slv_3p_poi_address c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_contact', COUNT(DISTINCT c.poi_id) FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(DISTINCT c.poi_id) FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(DISTINCT c.poi_id) FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(DISTINCT c.poi_id) FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(DISTINCT c.poi_id) FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(DISTINCT c.poi_id) FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(DISTINCT c.poi_id) FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id;
```

In §11, update the "Thiết kế" row: "Bảng con chỉ upsert … Bảng con có thể giữ `poi_id` không còn ở cha khi cha bị tạo lại; L2 `gld_srv_poi_review` và nhánh google `slv_poi_media_info` lọc theo `slv_3p_poi` [20261204]."

### 19.2 `03_OPERATOR_GUIDE.md`

- §2.7: add a table row `| slv_3p_poi | left_semi theo poi_id trên slv_3p_poi_review (cổng cha) |` and one `<tr>` arrow row `slv_3p_poi → gld_srv_poi_review`.
- §2.11: add a row `| slv_3p_poi | left_semi theo poi_id, chỉ nhánh google |` and the arrow row.
- §2.12.2: after the arrow table, add the subsection "Quy tắc xoá / tạo lại bảng 3rd-party", with the same three rules as §19.1 and a link to the extract doc §10 for the query (do not duplicate it).

## 20. Verification

Local:
- `python -m pytest tests/test_gld_srv_poi_contract.py tests/test_poi_media_amenity_contract.py tests/test_initial_ddl_contract.py -q`
- `python -m pytest tests -q` (to catch the other seed consumers: `test_srv_poi_serving_contract`, `test_enr_poi_contract`, `test_gld_srv_product_offer_contract`, `test_poi_amenity_contract`, `test_slv_pn_product_l2_contract`)
- `python scripts/vv.py verify 20261204-3p-orphan-child-cleanup`

Runtime (DEV, user): R0–R11 with recorded values. Pass means I1, I2, I6, I7 and I8 hold, plus the PostgreSQL checks in R11.
