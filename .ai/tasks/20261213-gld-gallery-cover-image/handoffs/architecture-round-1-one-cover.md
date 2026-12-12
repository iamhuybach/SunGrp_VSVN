RESULT: PASS

## Main brief

### Decision
Refined option C: one atomic MERGE. The gallery `build` emits silver rows plus live `LEGACY_INIT` rows from its own target, and ranks them in one window per POI.
Legacy rows carry a transient flag `_keep_owner`. A new optional `NodeSpec.keep_owner_flag` lets the library update them without clearing `load_origin`.
The shared library must change: only code inside `run_node` holds the lock and runs before the node log that advances edges. Other nodes keep their current code path.
Option A is rejected: its second write can fail after `SUCCESS` is logged, and then nothing retries it.
No DDL, edge, silver or info change. No evidence blocks the code; `p01` must run before the first write.

### Invariants Main must preserve
- No POI has more than one live cover, and no live cover lacks an image (`coalesce(trim(blob_url), '') <> ''`).
- Every POI with a live image has one cover. It is a node row when any live node row has an image.
- A legacy row that silver does not emit keeps `load_origin`, `deleted_at`, `created_at` and all business columns except `is_cover`.
- A flagged row never inserts, never revives a soft-deleted row and never changes an unowned row.
- `_keep_owner` is never stored, hashed or inserted.
- A changed legacy row gets a recomputed `row_hash` and a new `updated_at`.
- A second forced run has diff 0 and creates no commit.
- With `keep_owner_flag = None`, `sql_merge_target` and `diff_counts` are not edited and existing golden tests pass unchanged.
- The node reads only `slv_poi_media_info` and its own target.
- `SPEC` values in the gallery notebook stay literals, because tests use `ast.literal_eval`.

### Edit list
| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | `.ai/tasks/20261213-gld-gallery-cover-image/task-state.yaml` | `scope.files` | Add `notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb`, `docs/context/NB_LIB_TRANSFORM_SLV_GLD.md`, `docs/context/mapping_legacy_gold_to_gld_srv.md` | state validates |
| 2 | `.ai/tasks/20261213-gld-gallery-cover-image/decision.md` | `## Quyết định hiện hành` | Record the single-MERGE choice and the reason for the library change | row present, in Vietnamese |
| 3 | `notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb` | `926a3f9c`, `NodeSpec` | Last field `keep_owner_flag: Optional[str] = None` | other specs unaffected |
| 4 | same | `926a3f9c`, after `sql_merge_target` | Add `sql_merge_keep_owner` (document 10.1) | `test_merge_keep_owner_sql` passes |
| 5 | same | `926a3f9c`, after `_diff_counts_flag` | Add `_diff_counts_keep_owner` (document 10.2) | `test_diff_counts_keep_owner_static` passes |
| 6 | same | `926a3f9c`, `add_row_hash` | Validate the flag; exclude it from the hash; keep pinned literals | `test_add_row_hash_flag_rules` still passes |
| 7 | same | `926a3f9c`, `quality_gate` | Block `keep_owner_null` when the flag is set | existing flag tests pass |
| 8 | same | `926a3f9c`, `persist_schema` | Drop both flag columns; unchanged schema when both are None | wiring test passes |
| 9 | same | `926a3f9c`, `merge_target` | Exclude the flag from `cols`; keep the pinned call; override `sql` when the flag is set | wiring test passes |
| 10 | same | `926a3f9c`, `run_node` | Reject `APPEND`; name check; choose diff function; write `qg.keep_owner`; raise on `owned_skipped` before `ensure_target` (document 10.3) | `test_keep_owner_wiring` passes |
| 11 | same | markdown `191e1851` | Describe the flag in Vietnamese | text present |
| 12 | `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb` | `srvgallerybuild` | Replace build and `SPEC` (document 9) | gallery tests pass |
| 13 | same | markdown `srvgallerymd` | Replace "Bản 1-1" with the cover rule | text matches mapping §2 |
| 14 | `tests/test_poi_media_amenity_contract.py` | `test_node_specs`, `test_gold_copy_one_to_one` | Update the gallery contract; keep `OUT_COLS` equality | pass |
| 15 | same | new tests | Six tests named below | pass |
| 16 | `docs/context/mapping_poi_media_info.md` | `# 2.` | Rule, window order, image definition, ownership, forced run after a legacy RUN. Keep the key text (`media_id`, `poi_id`) | mapping tests pass |
| 17 | `docs/context/03_OPERATOR_GUIDE.md` | `### 2.5` | Self-read, rule, new `qg_json` fields, `entity_rows` includes legacy rows, forced run after a legacy RUN | reviewed |
| 18 | `docs/context/NB_LIB_TRANSFORM_SLV_GLD.md` | `### §6 node` | `NodeSpec` field and the two new functions | reviewed |
| 19 | `docs/context/mapping_legacy_gold_to_gld_srv.md` | `## 5.` | One note: force the gallery node after every RUN with scope `gld` | reviewed |
| 20 | `.ai/tasks/20261213-gld-gallery-cover-image/evidence/probes/p02_cover_after.py` | new file | Checks V-1 to V-5, counts only | parses; no `blob_url` printed |
| 21 | `.ai/tasks/20261213-gld-gallery-cover-image/runtime-runbook.md` | whole file | Vietnamese runbook from document 18, 19 and 20 | baseline, deploy, DRY_RUN, RUN, checks, rerun, rollback present |

### Order and stop points
1. Rows 1 and 2. Tell the user that the shared library is now in scope and why.
2. Rows 3 to 11, then run the existing library tests. **Stop** if a golden SQL test needs editing: the default path must not change.
3. Rows 12 to 19, then rows 20 and 21.
4. Verify, specialist review, risk gate.
5. **Stop, user decision:** choose a runtime window. Schedules and Copy Job stay paused, and the is_active runbook must be either not started or fully finished. Do not redeploy the library between its steps.
6. **Stop, evidence:** user runs `p01`; record `V0` and `I0` before any write.
7. Deploy the library first, then the gallery notebook. Run `NB_GLD_SRV_POI_AMENITY` as a forced `DRY_RUN` as the library regression check.
8. Gallery forced `DRY_RUN`. **Stop** if any block is non-zero or `owned_skipped > 0`.
9. Gallery forced `RUN`, then `p02`. **Stop** on any non-zero violation and use document 19.
10. Second forced `RUN`: 0 changes and the same `trg_version`.

Rollback is `RESTORE` to `V0` under the flow lock, only while no other data commit exists and the Copy Job has not read the new version. Otherwise use the forward path in document 19, because `RESTORE` brings back old `updated_at` values.

### Tests and verification
Update: `test_node_specs`, `test_gold_copy_one_to_one`.

New: `test_gallery_cover_order_static`, `test_gallery_owned_rows_static`, `test_merge_keep_owner_sql`, `test_diff_counts_keep_owner_static`, `test_keep_owner_wiring`, `test_gallery_mapping_text`.

```
python -m pytest tests/test_poi_media_amenity_contract.py tests/test_legacy_gold_poi_init_contract.py tests/test_slv_pn_product_l2_contract.py tests/test_srv_poi_serving_contract.py tests/test_enr_poi_contract.py -q
python scripts/vv.py verify 20261213-gld-gallery-cover-image
```

There is no local Spark. Ranking and MERGE behavior are proven only on DEV by `p02` and the second forced run.

### Read only if needed
| Heading in `architecture.md` | Edit rows |
|---|---|
| `## 2. Scope` and `## 8. Alternatives` | 1, 2 |
| `## 7. Cover rule and ordering` | 12, 13, 16, 17 |
| `## 9. Gallery build code` | 12, 14 |
| `## 10. Library contract: keep_owner_flag` | 3 to 11, 15, 18 |
| `### Legacy RUN after this task` | 16, 17, 19, 21 |
| `## 18. Rollout`, `## 19. Rollback and forward recovery` | 21 |
| `## 20. Verification`, `#### Expected cover query` | 15, 20, 21 |

# Architecture: one cover with an image per POI in `gld_srv_poi_media_gallery`

## 1. Decision summary

Use a refined option C: one atomic MERGE.

1. The gallery `build` reads silver and its own target. It emits every silver row plus every live owned (`LEGACY_INIT`) row that silver does not emit, and ranks both sets in one window per `poi_id`. At most one row per POI gets `is_cover = true`, that row has an image, and node rows win over legacy rows.
2. Owned rows carry a transient boolean, `_keep_owner = true`. A new optional field, `NodeSpec.keep_owner_flag`, tells the shared library to update those rows without taking ownership.
3. Node and legacy covers change in the same Delta commit. There is no second write, no second lock and no half-applied state.
4. With `keep_owner_flag = None` (every other node), the library runs its existing functions and produces the same SQL text as today.

Evidence verdict: no probe blocks the design. The rule holds for any distribution of images. `p01` is the runtime baseline and must run before the first write.

## 2. Scope

| File | Reason | Already in `scope.files` |
|---|---|---|
| `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb` | cover rule | yes |
| `tests/test_poi_media_amenity_contract.py` | contract, including the new library tests | yes |
| `docs/context/mapping_poi_media_info.md` §2 | rule | yes |
| `docs/context/03_OPERATOR_GUIDE.md` §2.5 | operation | yes |
| `notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb` cell `926a3f9c` and its markdown cell `191e1851` | `keep_owner_flag` | **no, Main adds it** |
| `docs/context/NB_LIB_TRANSFORM_SLV_GLD.md` §6 node | library contract | **no, Main adds it** |
| `docs/context/mapping_legacy_gold_to_gld_srv.md` §5 | follow-up step after a legacy RUN | **no, Main adds it** |

**Why the library must change.** Only code inside `run_node` holds the flow lock and runs before the node log is written. `orchestrate` advances edges from `ctrl_log_table_run` (`collect_outcomes`, `advance_edges`), not from the notebook exit. A write placed in a notebook cell after `run_node` could therefore fail while the node is logged `SUCCESS`. The edge would advance and nothing would retry the write. A manual run has also released the lock by then.

None of the three added files is in the scope of `20261212-gld-info-is-active-retention`.

## 3. Non-goals

- `gld_srv_poi_info`, its `cover_id` and `cover_blob_url`, silver, DDL, edges, `NB_SETUP_LEGACY_GOLD_POI`, `gld_init_*`, API and PostgreSQL.
- Preserving ownership when silver emits the same key as a legacy row. The existing rule stays: the node takes that row, and soft-deletes it if silver later stops emitting it.
- Recording which legacy row was the original cover. That needs a new column.

## 4. Invariants

"Has an image" means `coalesce(trim(blob_url), '') <> ''`. "Live" means `deleted_at IS NULL AND coalesce(is_active, true)`.

- I-1: no POI has more than one live cover.
- I-2: no live cover lacks an image.
- I-3: every POI with a live image has exactly one live cover.
- I-4: if a live node row of the POI has an image, the cover is a node row.
- I-5: an owned row that silver does not emit keeps `load_origin`, `deleted_at`, `created_at` and every business column except `is_cover`.
- I-6: `_keep_owner` is never stored, hashed or inserted. A flagged row never inserts, never revives a soft-deleted row and never changes an unowned row.
- I-7: a second forced run on unchanged inputs has diff 0 and creates no commit.
- I-8: with `keep_owner_flag = None`, the SQL of `sql_merge_target` and the counts of `diff_counts` are unchanged.
- I-9: the node reads only `slv_poi_media_info` and its own target.

## 5. State ownership

| State | Owner | May also be changed by |
|---|---|---|
| Node rows (`load_origin` NULL) | gallery node | legacy `claim_null`, only when `row_hash` is equal (existing) |
| `LEGACY_INIT` rows: existence, content, `load_origin` | legacy RUN | the node, when silver emits the same key (existing) |
| `is_cover` of live `LEGACY_INIT` rows | **gallery node, derived** | legacy RUN resets it to the source value. A forced gallery run must follow |
| `row_hash`, `updated_at` | the writer of the row | |

This narrows D-13 I-9 without breaking it. The node still never soft-deletes or claims an unmatched legacy row. It only recomputes one derived flag, as D-01 requires.

## 6. Grain and keys

Unchanged: one row per (`media_id`, `poi_id`), and the same MERGE key. No table, column, grain or key changes, so no `model-design.md` is required. `_keep_owner` is a transient build column, like `deleted_flag` in L2 nodes.

## 7. Cover rule and ordering

One window per `poi_id` over the union of node and owned rows:

| Order | Expression | Purpose |
|---|---|---|
| 1 | eligible (live and has an image) first | I-2, I-3 |
| 2 | `_keep_owner` false first | I-4 |
| 3 | `coalesce(is_cover, false)` true first | keeps the incoming cover |
| 4 | `display_order` ascending, NULL last | silver and API order |
| 5 | `media_id` ascending | unique within a POI, so the order is total |

`is_cover = (row_number = 1) AND eligible`.

Rank 3 does two jobs:

- **Node rows.** If the silver cover has an image it stays the cover. Silver chose it with `_pos`, which gold does not have, so dropping this rank could pick a different image on ties. It also keeps the gallery aligned with `info.cover_id` wherever the silver cover has an image. When the silver cover has no image, the fallback is `display_order`, then `media_id`.
- **Legacy rows.** The current legacy cover stays, so repeated runs do not move it.

### Node image that disappears later

The POI falls back to its legacy images. If the original legacy cover was demoted earlier, no row carries the mark, so the legacy image with the lowest `media_id` wins (legacy `display_order` is NULL). The result is valid and stable but may differ from the original cover. A legacy RUN followed by a forced gallery run restores the original choice. At most 1293 POIs can have images on both sides today, so this is the upper bound of the effect at the measured state.

## 8. Alternatives

| Option | Result | Reason |
|---|---|---|
| A: MERGE, then UPDATE in a notebook cell | rejected | The second write runs without the lock on a manual run. In an orchestrated run it can fail after `SUCCESS` is logged, and the edge still advances |
| A2: MERGE, then a hook inside `run_node` | viable, not chosen | The library change is smaller and recovery works, but it has two commits, a visible two-cover state, a second count and a second quality gate, and SQL that must reproduce `row_hash` |
| A3: UPDATE inside `build` | rejected | It writes before the quality gate and makes `build` impure. If the MERGE then fails, POIs stay without a cover |
| B: emit legacy rows as normal rows | rejected | The first MATCHED clears `load_origin`. Later runs cannot recognize the rows and would soft-delete them |
| C with a target-only clause | not possible | `NOT MATCHED BY SOURCE` sees only target columns and cannot know whether the POI has a node image |
| **C refined: flagged source rows** | **chosen** | One commit, one lock, one quality gate over the complete final state, and the existing "diff 0 means no commit" rule applies |

Trade-off accepted: more library lines than A2, and one extra read of the gallery per run. The risk is contained by separate functions for the new path and by the existing golden SQL tests.

Two smaller choices:

- **Emit all owned live rows, not only the changed ones.** `unique_checks` and `block_checks` then validate the final table before any write.
- **Separate functions instead of new branches in `sql_merge_target` and `diff_counts`.** Other nodes keep their code path, and the literal call strings pinned by tests stay valid.

## 9. Gallery build code

Replaces the body of cell `srvgallerybuild` after `_require`. The `SPEC` values must stay literals, because tests read them with `ast.literal_eval`.

```python
from pyspark.sql import Window

# OUT_COLS and _require stay as they are.


def _eligible():
    """Ảnh được làm cover: dòng còn hiệu lực và blob_url khác NULL, khác trắng (D-01)."""
    return (F.coalesce(F.col("is_active"), F.lit(True))
            & (F.coalesce(F.trim(F.col("blob_url")), F.lit("")) != F.lit("")))


def owned_rows(ctx, media):
    """Dòng có chủ (LEGACY_INIT) còn sống mà silver không phát. Khoá silver có phát thì node nhận dòng như cũ."""
    cur = ctx.current_target()
    if cur is None or OWNER_COL not in cur.columns:
        return None
    live = cur.where(F.col(OWNER_COL).isNotNull() & F.col("deleted_at").isNull()).select(*OUT_COLS)
    return live.join(media.select("media_id", "poi_id"), ["media_id", "poi_id"], "left_anti").select(*OUT_COLS)


def pick_cover(rows):
    """Mỗi POI tối đa một cover có ảnh: node trước legacy, giữ cover đang có, rồi display_order, media_id."""
    order = Window.partitionBy("poi_id").orderBy(
        F.when(_eligible(), F.lit(0)).otherwise(F.lit(1)), F.col("_keep_owner").asc(),
        F.coalesce(F.col("is_cover"), F.lit(False)).desc(),
        F.col("display_order").asc_nulls_last(), F.col("media_id").asc())
    return rows.withColumn("is_cover", (F.row_number().over(order) == F.lit(1)) & _eligible())


def build(ctx):
    media = ctx.input("media")
    _require(media, OUT_COLS, "slv_poi_media_info")
    rows = media.select(*OUT_COLS).withColumn("_keep_owner", F.lit(False))
    owned = owned_rows(ctx, media)
    if owned is not None:
        rows = rows.unionByName(owned.withColumn("_keep_owner", F.lit(True)))
    return pick_cover(rows).select(*OUT_COLS, "_keep_owner")


SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_media_gallery",
    inputs={"media": "slv_poi_media_info"},
    pk=("media_id", "poi_id"),
    build=build,
    required_inputs=("media",),
    unique_checks=(("one_cover_per_poi", ("poi_id",), "is_cover"),),
    block_checks=(("cover_without_image", "is_cover AND coalesce(trim(blob_url), '') = ''"),),
    soft_delete_set={"is_active": "false"},
    reads_self=True,
    write_mode="MERGE",
    keep_owner_flag="_keep_owner",
)
```

The `deleted_at IS NULL` filter in `owned_rows` matters. Soft-deleted legacy rows must stay unmatched and untouched.

## 10. Library contract: `keep_owner_flag`

### 10.1 Merge SQL

New function directly after `sql_merge_target`, which is not edited:

```python
def sql_merge_keep_owner(fq: str, view: str, cols: list, pk: tuple, soft_delete_set: dict, keep_flag: str,
                         owner_col: Optional[str] = None) -> str:
    """MERGE cho build có dòng giữ chủ (NodeSpec.keep_owner_flag). Dòng cờ false: như sql_merge_target.
    Dòng cờ true: chỉ sửa dòng đích đang sống và có chủ, không đổi chủ, không INSERT, không hồi sinh."""
    on = " AND ".join(f"t.`{c}` = s.`{c}`" for c in pk)
    keep = f"s.`{keep_flag}`"
    hash_changed = "t.`row_hash` IS NULL OR t.`row_hash` <> s.`row_hash`"
    sets = [f"t.`{c}` = s.`{c}`" for c in cols if c not in pk]
    sets += ["t.`row_hash` = s.`row_hash`", "t.`updated_at` = current_timestamp()"]
    node_sets = sets + ["t.`deleted_at` = NULL"]
    changed = f"{hash_changed} OR t.`deleted_at` IS NOT NULL"
    sd_when = "t.`deleted_at` IS NULL"
    nl = ",\n    "
    owned = ""
    if owner_col:
        node_sets.append(f"t.`{owner_col}` = CAST(NULL AS STRING)")
        changed += f" OR t.`{owner_col}` IS NOT NULL"
        sd_when += f" AND t.`{owner_col}` IS NULL"
        owned = (f"WHEN MATCHED AND {keep} AND t.`deleted_at` IS NULL AND t.`{owner_col}` IS NOT NULL "
                 f"AND ({hash_changed}) THEN UPDATE SET\n    {nl.join(sets)}\n")
    ins_cols = [f"`{c}`" for c in cols] + ["`row_hash`", "`created_at`", "`updated_at`", "`deleted_at`"]
    ins_vals = [f"s.`{c}`" for c in cols] + ["s.`row_hash`", "current_timestamp()", "current_timestamp()",
                                             "CAST(NULL AS TIMESTAMP)"]
    sd = ["t.`deleted_at` = current_timestamp()", "t.`updated_at` = current_timestamp()"]
    sd += [f"t.`{c}` = {expr}" for c, expr in soft_delete_set.items()]
    return (f"MERGE INTO {quote_name(fq)} AS t\nUSING {view} AS s\nON {on}\n"
            f"WHEN MATCHED AND NOT {keep} AND ({changed}) THEN UPDATE SET\n    {nl.join(node_sets)}\n"
            f"{owned}"
            f"WHEN NOT MATCHED AND NOT {keep} THEN INSERT ({', '.join(ins_cols)})\nVALUES ({', '.join(ins_vals)})\n"
            f"WHEN NOT MATCHED BY SOURCE AND {sd_when} THEN UPDATE SET\n    {nl.join(sd)}\n")
```

### 10.2 Diff counts

New function after `_diff_counts_flag`. Each count mirrors one clause of 10.1.

```python
def _diff_counts_keep_owner(src: DataFrame, trg_fq: str, pk: tuple, keep_flag: str) -> dict:
    """Đếm đúng các nhánh của sql_merge_keep_owner. owned_skipped > 0: đích đã đổi sau khi build đọc."""
    t = read_current(trg_fq)
    pk = list(pk)
    if t is None:
        return {"target_exists": False, "inserted": src.where(~F.col(keep_flag)).count(), "updated": 0,
                "deactivated": 0, "owned_rows": 0, "owned_updated": 0,
                "owned_skipped": src.where(F.col(keep_flag)).count()}
    own = F.col(OWNER_COL) if OWNER_COL in {c.lower() for c in t.columns} else F.lit(None).cast("string")
    s = src.select(*pk, F.col("row_hash").alias("_s_hash"), F.col(keep_flag).alias("_s_keep"), F.lit(1).alias("_s_in"))
    tt = t.select(*pk, F.col("row_hash").alias("_t_hash"), F.col("deleted_at").alias("_t_del"),
                  own.alias("_t_own"), F.lit(1).alias("_t_in"))
    j = s.join(tt, pk, "full_outer")
    s_in, t_in = F.col("_s_in").isNotNull(), F.col("_t_in").isNotNull()
    keep = s_in & F.coalesce(F.col("_s_keep"), F.lit(False))
    node = s_in & ~F.coalesce(F.col("_s_keep"), F.lit(False))
    hc = F.col("_t_hash").isNull() | (F.col("_t_hash") != F.col("_s_hash"))
    owned_ok = t_in & F.col("_t_del").isNull() & F.col("_t_own").isNotNull()

    def n(cond):
        return F.sum(F.when(cond, 1).otherwise(0))

    r = j.agg(
        n(node & ~t_in).alias("ins"),
        n(node & t_in & (hc | F.col("_t_del").isNotNull() | F.col("_t_own").isNotNull())).alias("upd"),
        n(keep).alias("own_rows"), n(keep & owned_ok & hc).alias("own_upd"), n(keep & ~owned_ok).alias("own_skip"),
        n(~s_in & t_in & F.col("_t_del").isNull() & F.col("_t_own").isNull()).alias("dea"),
    ).first()
    own_upd = int(r["own_upd"] or 0)
    return {"target_exists": True, "inserted": int(r["ins"] or 0), "updated": int(r["upd"] or 0) + own_upd,
            "deactivated": int(r["dea"] or 0), "owned_rows": int(r["own_rows"] or 0), "owned_updated": own_upd,
            "owned_skipped": int(r["own_skip"] or 0)}
```

### 10.3 Wiring

All edits are in cell `926a3f9c`.

| Function | Change |
|---|---|
| `NodeSpec` | add as last field: `keep_owner_flag: Optional[str] = None` |
| `add_row_hash` | when set: valid name (`_flag_name_ok`), column present, boolean, not in `pk`, not a technical column, not combined with `deleted_flag`, otherwise `ConfigError`. Exclude it from the hashed columns. Keep the literals `if spec.deleted_flag is not None:` and `c != spec.deleted_flag` |
| `quality_gate` | when set: block `keep_owner_null` if the flag is NULL in any row |
| `persist_schema` | drop both flag columns. Return the schema unchanged when both are None |
| `merge_target` | exclude the flag from `cols`. Keep the pinned `sql_merge_target(...)` call, then replace `sql` with `sql_merge_keep_owner(...)` when the flag is set |
| `run_node` | reject the flag with `APPEND`; call `reject_deleted_flag(spec.keep_owner_flag)` for the name check; choose the diff function; write the metric; stop on `owned_skipped` |

```python
        diff = (diff_counts(df, trg_fq, spec.pk, spec.deleted_flag) if spec.keep_owner_flag is None
                else _diff_counts_keep_owner(df, trg_fq, spec.pk, spec.keep_owner_flag))
        if spec.keep_owner_flag is not None:
            res["qg"]["keep_owner"] = {k: diff[k] for k in ("owned_rows", "owned_updated", "owned_skipped")}
            if diff["owned_skipped"]:
                raise QualityGateError(f"{trg_fq}: {diff['owned_skipped']} dòng có chủ đã đổi sau khi build đọc; chạy lại node")
```

### 10.4 `row_hash` and `updated_at`

A changed legacy row gets a recomputed `row_hash` and `updated_at = now`. Any change reader that uses either column therefore sees the new cover.

The legacy loader hashes the business columns in table order with the same `_hash_expr`. The contract test pins table order to `OUT_COLS`, so a legacy row whose cover does not change should keep its hash and not be written. Check V-4 proves this on DEV. If the physical column order differed, the first run would rewrite all legacy hashes once. Covers would still be correct, but the operator must stop and explain it.

## 11. Transaction and commit boundaries

- One commit on the gallery per run, or none when the diff is 0.
- The quality gate and the diff run before the commit, on the same persisted DataFrame that the MERGE uses.
- The node log, edge advance and lock release remain separate commits on ctrl tables, as today.

## 12. Idempotency

After one run, each POI's cover is the first row by the same order, because the incoming cover ranks first within its owner group. Recomputing gives the same flags, hashes match, the diff is 0 and the MERGE is skipped.

## 13. Concurrency

- The build's self-read, diff and MERGE all happen while `run_node` holds `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M`. The legacy RUN with scope `gld` uses the same lock.
- `merge_target` refreshes and checks the lock before every attempt, so a run that lost the lock fails before writing.
- `with_retry` reuses the already built DataFrame. That is safe only because the lock excludes other writers. A manual write that bypasses the lock is not supported.
- A DRY_RUN during another run reads without the lock. Its counts may be stale, and it writes nothing.

## 14. Failure, retry and recovery

| Failure | State | Recovery |
|---|---|---|
| Before the MERGE commits | table unchanged, node `FAILED`, edge not advanced | NB_00 retries on its next run. A manual run is repeated with `p_force = true` |
| After the commit, before the node log | table correct, NB_00 sees `NOT_RUN`, edge not advanced | next run has diff 0 and makes no commit |
| `one_cover_per_poi` or `cover_without_image` blocks | table unchanged | code defect: stop and fix |
| `owned_skipped > 0` | table unchanged | another writer bypassed the lock: find it, then rerun |
| New gallery notebook with the old library | `NodeSpec` raises `TypeError` before any write | deploy the library |
| Silver empty | existing `required_inputs` gate fails the run | existing procedure |

Partial application of covers is not possible, because there is one commit.

### Legacy RUN after this task

A legacy RUN with scope `gld` resets demoted legacy rows to the source flag, because it compares all columns. Two-cover POIs return. Silver has not changed, so the gallery node would not be a candidate and nothing repairs this automatically.

**Required step:** after every legacy RUN with scope `gld`, run the gallery node with `p_force = true` before the Copy Job or any reader uses the table. A rerun of the legacy RUN also no longer reports 0 updated media rows. Its count equals the rows whose flag the node had changed.

## 15. Observability

- `ctrl_log_table_run.qg_json.keep_owner`: `owned_rows`, `owned_updated`, `owned_skipped`.
- `qg_json.blocks`: `one_cover_per_poi`, `cover_without_image`, `keep_owner_null`. All must be 0.
- `entity_rows` of this node now includes owned rows, and `updated_rows` includes owned updates. Document both in the operator guide.

## 16. Security

No new access, secret or external call. Probes return counts only and never print `blob_url`, because the values may be signed URLs.

## 17. Performance

The run adds one read of the gallery, one anti join on the key and one window per `poi_id`. The DataFrame is persisted once, as today. Duration is not predicted: compare `duration_ms` in `ctrl_log_table_run` with earlier runs, against the 20-minute node timeout of the gold orchestrator.

## 18. Rollout

1. Preconditions: schedules and Copy Job paused; flow lock free; the is_active runbook either not started or fully finished. Its pinned steps run nodes that use this library, so the library must not be redeployed between them.
2. Run `p01` and save `r01_cover_before.json`. Record gallery version `V0` and `gld_srv_poi_info` version `I0`.
3. Deploy the library, then the gallery notebook.
4. Library regression check: run `NB_GLD_SRV_POI_AMENITY` with `p_mode = DRY_RUN`, `p_force = true`. Expect `SUCCESS` and no `keep_owner` in its `qg_json`.
5. Gallery `DRY_RUN`, `p_force = true`. Expect `SUCCESS`, all blocks 0 and `owned_skipped = 0`. Keep `owned_updated` for V-4.
6. Gallery `RUN`, `p_force = true`. Record `V1 = trg_version` and the silver version from `src_versions_json`.
7. Run the checks in section 20.
8. Gallery `RUN`, `p_force = true` again. Expect 0 inserted, updated and deactivated, and `trg_version` unchanged.

No DDL, seed or edge change is needed. Manual runs do not advance edges, so the next NB_00 run may recompute the node once with diff 0.

## 19. Rollback and forward recovery

**Before the Copy Job has read `V1` (expected case):**

1. Redeploy the old gallery notebook. The new library may stay, because it is inert without the flag.
2. In one cell that loads the library, acquire the flow lock. Confirm that every commit after `V0` is either this task's MERGE or maintenance. Run `RESTORE TABLE lh_vv_gold.dbo.gld_srv_poi_media_gallery TO VERSION AS OF <V0>`. Release the lock in `finally`.
3. Confirm the live covers equal `VERSION AS OF V0` in both directions.
4. If silver changed after `V0`, run the old node once with `p_force = true`.

`RESTORE` needs the files of `V0`, so it must run before VACUUM removes them.

**After other writes, or after the Copy Job has read `V1`:** do not use RESTORE. It brings back old `updated_at` values, and a reader that follows `updated_at` would miss the reversal. Instead:

1. Redeploy the old gallery notebook.
2. Under the flow lock, MERGE from `VERSION AS OF V0` into live rows that are `LEGACY_INIT` on both sides and whose `is_cover` differs. Set `is_cover` and `row_hash` from `V0`, and `updated_at = current_timestamp()`.
3. Run the old node with `p_force = true`. It resets node rows to the silver flag.

If `V0` is no longer readable, a legacy RUN with scope `gld` replaces step 2, because it resets legacy flags from its source.

**Old node after the new one, without rollback:** no legacy row is lost, because the old MERGE leaves unmatched owned rows alone. Demoted legacy rows stay demoted while empty node covers return, so some POIs would show a cover without an image. Do not leave this state.

## 20. Verification

### Local

Tests in `tests/test_poi_media_amenity_contract.py`:

| Test | Asserts |
|---|---|
| `test_node_specs` (update) | gallery has the exact `unique_checks`, `block_checks`, `reads_self` and `keep_owner_flag` of section 9 |
| `test_gold_copy_one_to_one` (update) | gallery `OUT_COLS` still equals silver. The forbidden-token loop covers amenity only |
| `test_gallery_cover_order_static` (new) | order of the five window keys, and `is_cover` combined with `_eligible()` |
| `test_gallery_owned_rows_static` (new) | owner not NULL, `deleted_at` NULL, `left_anti`, no `ctx.input` other than `media`, no write call |
| `test_merge_keep_owner_sql` (new) | four clauses in order. The owned clause does not set `load_origin` or `deleted_at`. INSERT requires `NOT` flag. The flag never appears as a target column. With `owner_col = None` there is no owned clause |
| `test_diff_counts_keep_owner_static` (new) | mirrors the clauses, including `owned_skipped` |
| `test_keep_owner_wiring` (new) | default None; excluded from hash, schema and `cols`; rejected with `APPEND` and with `deleted_flag`; `owned_skipped` check precedes `ensure_target` |
| `test_gallery_mapping_text` (new) | §2 states the rule and the forced run after a legacy RUN |

Existing tests that must pass unchanged: `test_merge_default_sql_golden`, `test_run_node_flag_wiring`, `test_quality_gate_flag_null_block`, `test_merge_target_passes_owner_only_when_column_present`, `test_diff_counts_mirrors_owner`, and the serving contract tests.

There is no local Spark, so ranking and MERGE behavior are proven only on DEV.

### Runtime

Main writes `evidence/probes/p02_cover_after.py` with `V0`, `V1`, `SV` (silver version read) and `I0` as parameters. Output is counts only.

| ID | Check | Expected |
|---|---|---|
| V-1 | I-1, I-2, I-3 and I-4 on live rows at `V1` | 0 violations each |
| V-2 | expected cover (SQL below) against actual at `V1` | `extra_n`, `missing_n`, `mismatch_n`, `owner_mismatch_n` = 0 |
| V-3 | legacy rows live at `V0` that silver does not emit: still live and `LEGACY_INIT` at `V1`, all business columns except `is_cover` equal | 0 violations |
| V-4 | the same rows: `row_hash` or `updated_at` changed while `is_cover` did not | 0. Rows with a changed `is_cover` = `owned_updated` |
| V-5 | `gld_srv_poi_info` version | equals `I0` |
| V-6 | second forced run | 0 changes, same version |

#### Expected cover query

```sql
WITH node AS (
  SELECT media_id, poi_id, blob_url, display_order, coalesce(is_cover, false) AS c, coalesce(is_active, true) AS a, 0 AS own
  FROM lh_vv_silver.dbo.slv_poi_media_info VERSION AS OF {SV} WHERE deleted_at IS NULL),
leg AS (
  SELECT media_id, poi_id, blob_url, display_order, coalesce(is_cover, false) AS c, coalesce(is_active, true) AS a, 1 AS own
  FROM lh_vv_gold.dbo.gld_srv_poi_media_gallery VERSION AS OF {V0} WHERE deleted_at IS NULL AND load_origin IS NOT NULL),
u AS (
  SELECT * FROM node
  UNION ALL
  SELECT l.* FROM leg l LEFT ANTI JOIN node n ON n.media_id = l.media_id AND n.poi_id = l.poi_id),
f AS (SELECT *, a AND coalesce(trim(blob_url), '') <> '' AS img FROM u),
e AS (
  SELECT media_id, poi_id, own, img AND row_number() OVER (
           PARTITION BY poi_id ORDER BY CASE WHEN img THEN 0 ELSE 1 END, own, c DESC,
                                        display_order ASC NULLS LAST, media_id) = 1 AS cov
  FROM f),
g AS (
  SELECT media_id, poi_id, coalesce(is_cover, false) AS cov, load_origin IS NOT NULL AS owned
  FROM lh_vv_gold.dbo.gld_srv_poi_media_gallery VERSION AS OF {V1} WHERE deleted_at IS NULL)
SELECT count_if(e.media_id IS NULL) AS extra_n, count_if(g.media_id IS NULL) AS missing_n,
       count_if(e.cov <> g.cov) AS mismatch_n, count_if((e.own = 1) <> g.owned) AS owner_mismatch_n
FROM e FULL OUTER JOIN g ON e.media_id = g.media_id AND e.poi_id = g.poi_id
```

V-2 repeats the same rule, so it detects implementation errors, not a wrong rule. V-1 and V-3 are the independent checks.

## 21. Implementation plan

1. Add the three files to `scope.files` and record the library decision in `decision.md`.
2. Library: section 10, plus the two library documents.
3. Gallery notebook: section 9 and its markdown cell.
4. Tests, then the mapping and operator guide.
5. `p02`, the Vietnamese runbook with sections 18 and 19, then `verify`, review, risk gate and runtime.

## 22. Residual risks

- A legacy RUN without the forced gallery run brings two covers back. The control is procedural, because `NB_SETUP_LEGACY_GOLD_POI` is out of scope.
- The gallery and `info` can show different covers, as accepted in the request.
- A legacy fallback cover can differ from the original one (section 7).
