RESULT: PASS

## Main brief

### Decision
- Recompute only `is_cover` in `build` of `NB_GLD_SRV_POI_MEDIA_GALLERY`: imaged rows first, then the silver cover, then `display_order` NULL last, then `media_id`. The first row is the cover only if it has an image.
- No self-read, second write, library change or `LEGACY_INIT` rule.
- Correct existing rows with one forced run pinned to P0, the silver version of the last successful gallery `RUN`. The pin makes counts predictable and rollback exact.
- One API case can still return a blank cover (R-1): blank legacy cover, node cover with NULL `display_order`. It is counted; the user decides if it is not 0.

### Invariants Main must preserve
- At most one node cover per `poi_id`, and never on a row whose `blob_url` is NULL or blank after `trim`.
- Every POI with a node image has a node cover.
- `build` returns every live silver row; every column except `is_cover` is 1-1.
- `OUT_COLS` order and the BOOLEAN type of `is_cover` do not change, or every `row_hash` changes.
- `SPEC` contains literals only. Two test files read it with `ast.literal_eval`.
- `LEGACY_INIT` rows that silver does not emit stay unchanged in every column.
- One MERGE per run. A second run with the same pin changes 0 rows and creates no commit.
- No edits to `NB_LIB_TRANSFORM_SLV_GLD`, silver, info, DDL or `services/`.

### Edit list
| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb` | cell `srvgallerybuild` | Replace the source with full doc §4.1 (`HAS_IMAGE`, `COVER_SQL`, new `build`, three check tuples) | Cell id, metadata and formatting kept; row 4-8 tests pass |
| 2 | same | cell `srvgallerymd` | Text from §17 | Says 1-1 except `is_cover` |
| 3 | `tests/test_poi_media_amenity_contract.py` | `test_node_specs` | Replace the "no `unique_checks`, no `block_checks`" line for gallery with exact equality on the three tuples; keep the amenity assertions | Passes |
| 4 | same | `test_gold_copy_one_to_one` | Comment only: 1-1 except `is_cover` | Existing assertions pass unchanged |
| 5 | same | new `test_gallery_cover_rule_semantics` | Run `COVER_SQL` in sqlite with the §16 cases | Passes |
| 6 | same | new `test_gallery_api_pick_with_legacy_rows` | Node output plus legacy rows in API order, one case per §5 row, R-1 included | Passes |
| 7 | same | new `test_gallery_build_changes_only_is_cover` | AST and token checks from §16 | Passes |
| 8 | same | new `test_gallery_cover_docs` | Checks on mapping §2 from §16 | Passes |
| 9 | `docs/context/mapping_poi_media_info.md` | `# 2. Table: gld_srv_poi_media_gallery` | Text from §17; keep the MERGE key sentence | `test_media_key_mapping_text` and row 8 pass |
| 10 | `docs/context/03_OPERATOR_GUIDE.md` | `### 2.5` | First paragraph from §17; keep the tables | States the force requirement |
| 11 | task `evidence/probes/p02_cover_rule.py` | new file | Code from §13 | `COVER` equals `COVER_SQL`; prints counts only |
| 12 | task `runtime-runbook.md` | whole file, Vietnamese | Steps from §12.3, key table from §13, failures from §10, rollback from §14 | Covers baseline, deploy, forced run, checks, rerun, rollback |
| 13 | task `resume.md`, `decision.md` | status and history | Replace the round 1 next actions; record R-1 to R-5 and the D-13 items of §18 | No mention of `keep_owner_flag` as pending work |

Rows 11-13 are task artifacts, so `scope.files` does not change. The current `resume.md` still describes round 1: do not follow its edit list or its question about the library.

### Order and stop points
1. Rows 1-11, then the local tests. If `test_srv_poi_serving_contract.py` needs an edit, `SPEC` has a non-literal: fix `SPEC`, not the test.
2. Rows 12-13, `vv.py verify`, then review.
3. User runs p01 (read-only) -> `r01_cover_before.json`.
4. User records P0, `V_BEFORE`, the info version, the edge watermark and earlier durations -> `r02_baseline.json`. **STOP (evidence)** if P0 is not readable or the edge watermark is greater than P0.
5. User runs p02 `BEFORE` -> `r03_rule_before.json`.
   - **STOP (evidence)** if any drift key or `takeover_image_lost_n` is not 0.
   - **STOP (user decision)** if `pick_order_risk_n` is greater than 0. Recommendation: accept the count and send a nonblank `blob_url` condition to T3. Do not hold the deploy, because no API pick gets worse on the same input.
6. **STOP (user decision)** on the runtime window. Run steps 7-10 fully before step 2 of the is_active runbook, or fully after its `r13_log_lock.json`. Schedules and Copy Job stay paused, and the flow lock must be NULL.
7. User deploys on a commit they approve and records the old commit hash, then runs `DRY_RUN`, forced, pinned P0 -> `r04_dryrun.json`. **STOP (Main, then user approval to write):** `updated` must equal `plan.updated_n`, with 0 inserted and 0 deactivated, and the four check names present in `qg_json`.
8. `RUN`, forced, pinned P0 -> `r05_run1.json`; then p02 `AFTER` -> `r06_rule_after.json`.
9. Same `RUN` again -> `r07_run2.json`: 0/0/0 and no new version.
10. Check log, lock, history and the unchanged info version -> `r08_log_lock.json`. Reset the notebook parameters. Report to D-13 before its step 8 forced rerun, step 10.4 and step 11.

Rollback runs only on a user decision: redeploy the old cell, then a forced run with the same P0, then p02 `ROLLBACK`. If an unpinned or `NB_00` gallery run has happened since, do not pin P0 (§14). Never use Delta `RESTORE`.

### Tests and verification
- `python -m pytest tests/test_poi_media_amenity_contract.py tests/test_srv_poi_serving_contract.py -q`
- `python scripts/vv.py verify 20261213-gld-gallery-cover-image`
- New tests: `test_gallery_cover_rule_semantics`, `test_gallery_api_pick_with_legacy_rows`, `test_gallery_build_changes_only_is_cover`, `test_gallery_cover_docs`.
- Runtime pass, p02 `AFTER`:
  - `node_multi_cover_n`, `node_cover_blank_n`, `node_img_no_cover_n` = 0;
  - `legacy_lost_n`, `legacy_gained_n`, `node_other_changed_n` = 0;
  - `node_cover_changed_n` = `flip_off_n + flip_on_n`;
  - `pick_order_risk_n` = 0 or accepted by the user.
- Performance: each run under 30 minutes, with no OOM, fetch failure or throttling.
- Not proven locally: Spark execution of `COVER_SQL` and of p02. The `DRY_RUN` and p02 `BEFORE` are the first proof.

### Read only if needed
| Full document heading | Edit rows |
|---|---|
| `## 4. Cover rule` (cell code, check meanings) | 1, 3, 7 |
| `## 5. Question 1: what the API picks` | 6, 12 |
| `## 6. Residual cases` | 12, 13 |
| `## 8. Question 3: later events` (legacy RUN, lost image, takeover) | 12 |
| `## 10. Retry, recovery, partial failure` | 12 |
| `## 12. Rollout` (P0 query, window, steps) | 12 |
| `## 13. Probe p02` (code, expected values) | 11, 12 |
| `## 14. Question 4: rollback and forward recovery` | 12 |
| `## 16. Tests` | 3-8 |
| `## 17. Documentation text` | 2, 9, 10 |
| `## 18. Items to hand to D-13` | 13 |

# Architecture: node cover with an image in `gld_srv_poi_media_gallery`

Round 2. It replaces the round 1 design (`handoffs/architecture-round-1-one-cover.md`), following D-01 and D-04. Nothing here has run on Fabric. Every expected value below is derived from code or is a prediction that the probe must confirm.

## 1. Decision

`build` of `NB_GLD_SRV_POI_MEDIA_GALLERY` stays a pure function of one pinned version of `slv_poi_media_info`. It returns the same rows and columns and recomputes only `is_cover`, with one window per `poi_id`:

1. rows with an image first;
2. then the silver cover;
3. then `display_order` ascending, NULL last;
4. then `media_id` ascending.

`is_cover` is true only for the first row, and only when that row has an image. "Has an image" means `coalesce(trim(blob_url), '') <> ''` everywhere: build, quality checks, probes.

Existing rows are corrected by one forced run, pinned to the silver version that the gallery was last built from (P0). With that pin the run's diff is the cover flips, plus any rows that a legacy RUN had claimed.

The proposed design in `request.md` is accepted. Four points are added:

- the P0 pin, which isolates the effect and makes rollback exact (§12, §14);
- a proof of which API cases are covered, with one remaining case (§5);
- a collation-independent count for that case, because PostgreSQL may order `media_id` differently from Spark (§5);
- one residual the request does not list: a POI with legacy images but no live cover on either side (§6).

## 2. Scope and non-goals

In scope: cells `srvgallerymd` and `srvgallerybuild`, the contract tests, `mapping_poi_media_info.md` §2, `03_OPERATOR_GUIDE.md` §2.5, the runbook and one new read-only probe.

Non-goals:

- exactly one cover per POI in the table;
- writes to `LEGACY_INIT` rows that silver does not emit;
- changes to the shared library, silver, info, DDL, pipeline edges, the API, or PostgreSQL;
- turning on schedules or Copy Job (D-27, owned by D-13).

Grain and keys do not change, so no `model-design.md` is needed.

## 3. Invariants

| ID | Invariant | Enforced by |
|---|---|---|
| I-1 | At most one node cover per `poi_id` | `row_number() = 1`; `unique_checks.one_cover_per_poi` |
| I-2 | No node cover without an image | Image predicate in the rule; `block_checks.cover_without_image` |
| I-3 | Every POI with a node image has a node cover | Image rows sort first; sqlite test; probe p02 |
| I-4 | `build` output has the silver live rows 1-1, and every column except `is_cover` equals silver | Select over `OUT_COLS`, no filter, no join; AST test; probe p02 |
| I-5 | `LEGACY_INIT` rows that silver does not emit are unchanged in every column | `sql_merge_target` owner guard (existing); probe p02 |
| I-6 | Same silver version gives the same output, so a second pinned run changes 0 rows | No clock, no self-read, total order ending in `media_id`, which is unique within a POI after `pk_duplicate` |
| I-7 | `OUT_COLS` order and the BOOLEAN type of `is_cover` do not change | `row_hash` is `sha2(to_json(struct(cols)))`; reordering would rewrite the whole table |
| I-8 | One MERGE, one commit, per run | No second write in the notebook |

## 4. Cover rule

### 4.1 Cell `srvgallerybuild`

Full replacement of the cell source. Keep the cell id, metadata and notebook formatting.

```python
OUT_COLS = ("media_id", "poi_id", "source_name", "photo_api_uri", "display_order", "width_px", "height_px",
            "photographer", "blob_url", "thumbnail_url", "is_cover", "is_active")
# [SỬA 13/12] 20261213-gld-gallery-cover-image (D-01): chỉ chọn cover trong các ảnh có blob_url, tối đa một cover mỗi POI.
# Cover của silver được ưu tiên khi có ảnh (silver xếp bằng _pos, gold không có cột này). POI không có ảnh thì không có cover.
HAS_IMAGE = "coalesce(trim(blob_url), '') <> ''"
COVER_SQL = (f"{HAS_IMAGE} AND row_number() OVER (PARTITION BY poi_id ORDER BY "
             f"CASE WHEN {HAS_IMAGE} THEN 0 ELSE 1 END, is_cover DESC NULLS LAST, "
             "display_order ASC NULLS LAST, media_id ASC) = 1")


def _require(df, cols, name):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ConfigError(f"gld_srv_poi_media_gallery: {name} thiếu {missing}")


def build(ctx):
    media = ctx.input("media")
    _require(media, OUT_COLS, "slv_poi_media_info")
    return media.select(*[F.expr(COVER_SQL).alias(c) if c == "is_cover" else F.col(c) for c in OUT_COLS])


SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_media_gallery",
    inputs={"media": "slv_poi_media_info"},
    pk=("media_id", "poi_id"),
    build=build,
    required_inputs=("media",),
    unique_checks=(("one_cover_per_poi", ("poi_id",), "is_cover"),),
    block_checks=(("cover_without_image", "is_cover AND coalesce(trim(blob_url), '') = ''"),
                  ("is_cover_null", "is_cover IS NULL")),
    warn_checks=(("cover_no_display_order", "is_cover AND display_order IS NULL"),),
    soft_delete_set={"is_active": "false"},
    write_mode="MERGE",
)
```

Notes:

- The rule is a SQL string so that the contract test can run the exact production expression in sqlite. The repo has no Spark in its tests.
- `SPEC` keeps literals only. `_spec` in the test file and `gold_tables()` in `test_srv_poi_serving_contract.py` read it with `ast.literal_eval`; a name or f-string there breaks both.
- `F` comes from `%run NB_LIB_TRANSFORM_SLV_GLD`.
- `is_cover` inside the expression is the silver column. The alias does not shadow it, because the window resolves against the child.
- `trim` removes spaces only. Tabs or newlines count as an image. This matches p01.

### 4.2 Why the silver cover comes second

When the silver cover has an image, it already has the lowest `display_order` of the POI, because silver sorts by `display_order`, `_pos`, `media_id`. So this term only settles ties that silver settled with `_pos`. When the silver cover has no image, `_pos` is not needed: only partner rows have `_pos`, and silver drops partner elements with a blank `url`, so a partner cover always has an image.

### 4.3 Quality checks

| Check | Type | Meaning |
|---|---|---|
| `one_cover_per_poi` | block | I-1, same name as silver |
| `cover_without_image` | block | I-2 |
| `is_cover_null` | block | A NULL flag would hide a row from the API filter |
| `cover_no_display_order` | warn, counted in `qg_json` | Upper bound, per run, of POIs where a legacy cover can sort before the node cover (§5) |

The block checks cannot fire while the rule is intact. They protect against a later edit. "Image but no cover" (I-3) is not row-level and would need another scan on each run, so it is checked by the sqlite test and probe p02 instead.

The four names in `qg_json` also prove which notebook version ran.

## 5. Question 1: what the API picks

`findActiveCoversByPoiIdIn` reads live rows with `is_cover = true`, ordered by `display_order` NULL last, then `media_id`. `PoiService` keeps the first row per POI. Legacy rows have `display_order` NULL.

| Node image | Legacy cover | API pick | Has an image |
|---|---|---|---|
| yes, `display_order` set | any | node | yes |
| yes, `display_order` NULL | with image | either, by `media_id` | yes |
| yes, `display_order` NULL | none | node | yes |
| yes, `display_order` NULL | **without image** | either, by `media_id` | **only if the node row sorts first (R-1)** |
| no | with image | legacy | yes |
| no | without image | legacy | no (R-2 if another legacy image exists) |
| no | none | null | no (R-3 if a legacy image exists) |

So exactly one case can break the second acceptance criterion: **R-1**. The node cover has a NULL `display_order` only when every imaged node row of that POI has one, because `display_order` NULL sorts last among imaged rows.

**Collation.** In R-1 and in the tie rows, the winner depends on how the database compares `media_id`. Spark compares bytes; PostgreSQL uses the database collation, which has not been checked. Probe p02 therefore reports two numbers: `pick_blank_avoidable_n` (Spark order) and `pick_order_risk_n` (any POI where a blank cover ties with, or precedes, an imaged cover on `display_order`). Only `pick_order_risk_n = 0` proves the API outcome.

**The change never makes a pick worse on the same silver input.** If the old pick was a node row with an image, that row was the silver cover and stays the node cover. If it was a legacy row with an image, that row stays a cover, and any node cover that now sorts before it has an image. This does not cover key takeover, which is existing behavior (§8).

Visible change for consumers: a POI with no image at all used to return a cover object with a null `file_key`. It now returns `cover: null`, unless it has a blank legacy cover. `practical_info.md` already documents null.

## 6. Residual cases

| ID | Case | Key in p02 | Owner of a real fix |
|---|---|---|---|
| R-1 | Blank legacy cover can win over an imaged node cover with NULL `display_order` | `pick_order_risk_n`, `pick_blank_avoidable_n` | T3: add a nonblank `blob_url` condition to the cover queries |
| R-2 | No node image, blank legacy cover, another legacy image exists | `legacy_cover_blank_other_img_n` | Legacy source or T3 |
| R-3 | No node image, no live cover, a legacy image exists | `no_cover_legacy_img_n` | Legacy source or T3 |
| R-4 | Two covers, both allowed by D-01 | `two_cover_n` | None needed |
| R-5 | Legacy cover with an image wins over the node cover | `legacy_beats_node_n` | None needed |

R-3 is not in the request. It can happen when the node took over the row that was the legacy cover.

If `pick_order_risk_n` is greater than 0, the user must accept it, because the acceptance criterion says "every POI". Recommendation: accept the count and send the query condition to T3 through D-13. Do not hold the deploy, because §5 shows that no pick gets worse.

## 7. State ownership, grain, keys, ordering

- Grain and MERGE key: (`media_id`, `poi_id`), unchanged.
- Node rows: `load_origin` NULL. The node owns every column of these rows.
- Legacy rows: `load_origin = 'LEGACY_INIT'`, owned by `NB_SETUP_LEGACY_GOLD_POI`.
- `is_cover` in silver and in gallery now differ on purpose. Silver keeps "first media row". Gallery means "first media row with an image". `gld_srv_poi_info` still reads silver, so its `cover_id` can differ from the gallery cover.
- The gallery has no child node, so the commit triggers no other node.
- The order within a POI is total, so ties cannot change between runs.

## 8. Question 3: later events

**A legacy RUN.** It never sees a demoted legacy row, because this design writes none. It updates only `LEGACY_INIT` rows. It can claim a live node row when `row_hash` is equal; both writers hash the same business columns, so equal hash means equal content, including `is_cover`. A claim therefore changes the owner, not the cover. The next node run takes the row back and counts it in `updated`. Consequences:

- no forced gallery run is needed after a legacy RUN;
- checks on node rows are valid only after a node run, because claimed rows are temporarily not node rows;
- zero-change reruns are guaranteed only with no legacy RUN in between.

**A node image disappears.** Silver changes, the edge becomes dirty, and the node recomputes. It picks the next imaged node row, or none. The legacy cover was never touched, so the API falls back to it. No repair step exists or is needed.

**A node image appears.** The same path promotes it.

**Key takeover (existing behavior).** When silver emits the key of a `LEGACY_INIT` row, the MERGE takes the row and writes silver values, so a legacy `blob_url` can become NULL. Any normal node run already does this. The runbook counts it before the first write (`takeover_image_lost_n`) and stops if it is not 0.

## 9. Transaction, idempotency, concurrency

- **Commit boundary:** one MERGE from a persisted DataFrame. Readers see all flips or none.
- **Idempotency:** MATCHED fires only when `row_hash` differs, the row is soft-deleted, or it has an owner. A second run with the same P0 finds no difference, skips the MERGE and creates no commit.
- **Concurrency:** a manual `RUN` takes `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M` and refreshes it before the MERGE. Legacy RUN (`gld`), `actkeeppy` and `NB_00` use the same lock. `DRY_RUN` takes no lock and writes one log row.
- **Force is required:** a code change does not make the edge dirty, so an unforced run returns `NO_DATA` and leaves old covers in place.
- **Watermark:** a manual run does not advance `wm_e__gld_srv_poi_media_gallery__slv_poi_media_info`. If silver is newer than P0, the next `NB_00` run catches up with the new rule.

## 10. Retry, recovery, partial failure

| Failure | State | Action |
|---|---|---|
| Error before the MERGE (config, quality gate, lost lock) | Table unchanged, log `FAILED` | Fix the cause, rerun with the same P0 |
| Transient MERGE conflict | Library retries and refreshes the lock first | None. If the first try did commit, the retry matches no changed row |
| Session dies, commit unknown | Old or new state, never mixed | Check the Delta history, then rerun with the same P0. Counts are 0 if it had committed |
| Lock left behind | `lock_exec_id` set, no live session | Confirm in Monitor hub, wait 90 minutes from `lock_at`, rerun. Do not edit the lock row |
| Commit done, log write failed | Covers correct, no log row | Record the version from history, then do the second run as proof |
| P0 no longer readable | Run fails before writing | Use the current silver version as P0. Rollback is then not exact (§14); Main tells the user before the write |
| Old notebook runs after the fix | Blank node covers return | Redeploy the new cell and force a run |

## 11. Observability, performance, security

- `ctrl_log_table_run`: counts, `trg_version`, `src_versions_json`, and the four check names in `qg_json`.
- Cost: one added shuffle and sort by `poi_id`, plus one `groupBy` for the unique check. Silver already runs the same window on the same rows. Skew is limited by the number of images per POI. F16 cost is not measured, so compare `duration_ms` with earlier runs. Stop limits: 30 minutes, any OOM, fetch failure or throttling.
- The MERGE sets `updated_at` on flipped rows, so an incremental copy can see them.
- Security: probes print counts and versions only, no URL or ID. No new secret or permission.

## 12. Rollout

### 12.1 P0

P0 is the silver version read by the last successful `RUN` of the gallery node. Reading it from the log isolates the effect of the new rule from silver changes.

```sql
SELECT exec_id, started_at, trg_version, duration_ms, inserted_rows, updated_rows, deactivated_rows, src_versions_json
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl = 'gld_srv_poi_media_gallery' AND status = 'SUCCESS'
  AND get_json_object(qg_json, '$.mode') = 'RUN'
ORDER BY started_at DESC LIMIT 5;
```

`p_pinned_json` = `{"lh_vv_silver.dbo.slv_poi_media_info": <P0>}`. Do not paste `src_versions_json` itself; the parameter accepts only `{table: version}`.

Read the edge watermark too. If its `last_src_version` is greater than P0, stop and let Main check that only maintenance commits lie between them. Otherwise the pinned run could leave the gallery behind a watermark that `NB_00` treats as consumed.

### 12.2 Order relative to other work

- **The is_active runbook.** Its closed window is from step 2 (it captures its own P0) to its last log check (`r13_log_lock.json`). Run the gallery runtime steps fully before or fully after that window. The two tasks write different tables and the gallery is not an input of info, so the only shared resource is the flow lock. Even so, the request forbids interleaving. If the user wants to use the wait between its steps 3 and 4, that is a user decision.
- **D-13.** Finish this task before the forced rerun of D-13 step 8, Copy Job step 10.4 and schedule step 11.
- **Deploy.** Deploying runs nothing while schedules are paused. One Git sync may carry both tasks. Record the hash of the commit that held the old gallery cell; rollback needs it.
- Probe p01 and p02 phase `BEFORE` are read-only and can run at any time. Repeat p02 if the gallery version moved since.

### 12.3 Runtime steps

| Step | Action | Evidence | Pass condition |
|---|---|---|---|
| 0 | Schedules and Copy Job paused, flow lock NULL, no VACUUM on gallery or `slv_poi_media_info` | `r02_baseline.json` | All confirmed |
| 1 | Run p01 | `r01_cover_before.json` | `multi_split_ok` true |
| 2 | Record P0, `V_BEFORE` (gallery), info version, watermark, last durations | `r02_baseline.json` | P0 readable |
| 3 | p02 `BEFORE` | `r03_rule_before.json` | §13 table, column BEFORE |
| 4 | Deploy the gallery notebook | `r02_baseline.json` | Cell contains `COVER_SQL` |
| 5 | Node `DRY_RUN`, forced, pinned P0 | `r04_dryrun.json` | Four check names in `qg_json`; counts equal p02 |
| 6 | **Stop:** Main compares, user approves the write | | |
| 7 | Node `RUN`, forced, pinned P0 | `r05_run1.json` | Counts equal step 5 |
| 8 | p02 `AFTER` | `r06_rule_after.json` | §13 table, column AFTER |
| 9 | Node `RUN` again, same parameters | `r07_run2.json` | 0 inserted, 0 updated, 0 deactivated, no new version |
| 10 | Check log, lock, history; reset parameters to defaults | `r08_log_lock.json` | Lock NULL, one new MERGE; `p_pinned_json` empty, `p_force` `"false"` |

## 13. Probe p02

Save as `evidence/probes/p02_cover_rule.py`. It simulates the new rule from silver and checks the real table afterwards with the same queries. `COVER` must be a copy of `COVER_SQL`.

```python
# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark gắn lh_vv_gold. Chỉ đọc, chỉ tạo temp view, chỉ in số đếm.
# BEFORE: dự đoán kết quả của quy tắc mới trên silver P0. AFTER: kiểm bảng thật. ROLLBACK: so với V_BEFORE.
import json
G = "lh_vv_gold.dbo.gld_srv_poi_media_gallery"
S = "lh_vv_silver.dbo.slv_poi_media_info"
PHASE, P0, V_BEFORE, V_AFTER = "BEFORE", None, None, None   # điền số version; V_AFTER chỉ dùng cho AFTER và ROLLBACK
assert PHASE in ("BEFORE", "AFTER", "ROLLBACK") and P0 is not None and V_BEFORE is not None
assert PHASE == "BEFORE" or V_AFTER is not None
IMG = "coalesce(trim(blob_url), '') <> ''"
COVER = (f"{IMG} AND row_number() OVER (PARTITION BY poi_id ORDER BY CASE WHEN {IMG} THEN 0 ELSE 1 END, "
         "is_cover DESC NULLS LAST, display_order ASC NULLS LAST, media_id ASC) = 1")
BIZ = ("source_name", "photo_api_uri", "display_order", "width_px", "height_px", "photographer", "blob_url",
       "thumbnail_url", "is_active")
LIVE = "deleted_at IS NULL AND coalesce(is_active, true)"


def one(sql):
    return {k: int(v or 0) for k, v in spark.sql(sql).first().asDict().items()}


def diff(a, b):
    return "(" + " OR ".join(f"NOT ({a}.{c} <=> {b}.{c})" for c in BIZ) + ")"


spark.sql(f"""SELECT media_id, poi_id, {', '.join(BIZ)}, is_cover AS old_cover, ({COVER}) AS new_cover, {IMG} AS img
FROM {S} VERSION AS OF {int(P0)} WHERE deleted_at IS NULL""").createOrReplaceTempView("cr_src")
spark.sql(f"SELECT *, {IMG} AS img FROM {G} VERSION AS OF {int(V_BEFORE)}").createOrReplaceTempView("cr_old")
out = {"phase": PHASE, "p0": P0, "v_before": V_BEFORE, "v_after": V_AFTER}

if PHASE == "BEFORE":
    spark.sql(f"""SELECT s.poi_id IS NOT NULL AS s_in, t.poi_id IS NOT NULL AS t_in, t.load_origin IS NOT NULL AS own,
    t.deleted_at IS NOT NULL AS del, s.old_cover, s.new_cover, t.is_cover AS t_cover, s.img AS s_img, t.img AS t_img,
    {diff('s', 't')} AS biz FROM cr_src s FULL OUTER JOIN cr_old t
    ON s.media_id = t.media_id AND s.poi_id = t.poi_id""").createOrReplaceTempView("cr_j")
    node = "s_in AND t_in AND NOT own AND NOT del"
    out["plan"] = one(f"""SELECT count_if(s_in AND NOT t_in) AS inserted_n,
    count_if(t_in AND NOT s_in AND NOT own AND NOT del) AS deactivated_n,
    count_if(s_in AND t_in AND NOT own AND del) AS revived_n,
    count_if({node} AND biz) AS content_drift_n,
    count_if({node} AND NOT (t_cover <=> old_cover)) AS old_cover_drift_n,
    count_if(s_in AND t_in AND own) AS takeover_n,
    count_if(s_in AND t_in AND own AND NOT del AND t_img AND NOT s_img) AS takeover_image_lost_n,
    count_if({node} AND t_cover AND NOT new_cover) AS flip_off_n,
    count_if({node} AND NOT coalesce(t_cover, false) AND new_cover) AS flip_on_n,
    count_if(s_in AND t_in AND (own OR del OR biz OR NOT (t_cover <=> new_cover))) AS updated_n FROM cr_j""")
    final = f"""SELECT poi_id, media_id, display_order, new_cover AS cov, img, false AS leg FROM cr_src
    UNION ALL SELECT t.poi_id, t.media_id, t.display_order, coalesce(t.is_cover, false), t.img, true
    FROM cr_old t LEFT ANTI JOIN cr_src s ON s.media_id = t.media_id AND s.poi_id = t.poi_id
    WHERE t.load_origin = 'LEGACY_INIT' AND t.deleted_at IS NULL AND coalesce(t.is_active, true)"""
else:
    spark.sql(f"SELECT *, {IMG} AS img FROM {G} VERSION AS OF {int(V_AFTER)}").createOrReplaceTempView("cr_new")
    final = f"""SELECT poi_id, media_id, display_order, coalesce(is_cover, false) AS cov, img,
    load_origin IS NOT NULL AS leg FROM cr_new WHERE {LIVE}"""
    keep = """t LEFT ANTI JOIN cr_src s ON s.media_id = t.media_id AND s.poi_id = t.poi_id
    WHERE t.load_origin = 'LEGACY_INIT'"""
    out["isolation"] = one(f"""SELECT
    (SELECT count(*) FROM (SELECT t.* FROM cr_old {keep} EXCEPT ALL SELECT t.* FROM cr_new {keep})) AS legacy_lost_n,
    (SELECT count(*) FROM (SELECT t.* FROM cr_new {keep} EXCEPT ALL SELECT t.* FROM cr_old {keep})) AS legacy_gained_n""")
    out["isolation"] |= one(f"""SELECT count_if(b.poi_id IS NULL OR b.deleted_at IS NOT NULL OR b.load_origin IS NOT NULL
    OR {diff('a', 'b')}) AS node_other_changed_n, count_if(NOT (a.is_cover <=> b.is_cover)) AS node_cover_changed_n,
    count_if(NOT a.img) AS node_blank_before_n, count_if(NOT b.img AND b.deleted_at IS NULL) AS node_blank_after_n
    FROM cr_old a LEFT JOIN cr_new b ON a.media_id = b.media_id AND a.poi_id = b.poi_id
    WHERE a.load_origin IS NULL AND a.deleted_at IS NULL""")

spark.sql(final).createOrReplaceTempView("cr_final")
BIG = "coalesce(CAST(display_order AS BIGINT), 9223372036854775807)"
out["rule"] = one(f"""WITH r AS (SELECT *, row_number() OVER (PARTITION BY poi_id, cov
ORDER BY display_order ASC NULLS LAST, media_id) AS rn FROM cr_final),
p AS (SELECT poi_id, count_if(cov AND NOT leg) AS nc, count_if(cov AND NOT leg AND img) AS nci, count_if(NOT leg AND img) AS ni,
count_if(cov AND leg) AS lc, count_if(cov AND leg AND img) AS lci, count_if(leg AND img) AS li,
count_if(cov AND rn = 1 AND img) AS pick_img, count_if(cov AND rn = 1 AND leg) AS pick_leg,
min(CASE WHEN cov AND img THEN {BIG} END) AS o_img, min(CASE WHEN cov AND NOT img THEN {BIG} END) AS o_blank
FROM r GROUP BY poi_id)
SELECT count(*) AS poi_n, count_if(nc > 1) AS node_multi_cover_n, count_if(nc > nci) AS node_cover_blank_n,
count_if(ni > 0 AND nci = 0) AS node_img_no_cover_n,
count_if((ni > 0 OR lci > 0) AND pick_img = 0) AS pick_blank_avoidable_n,
count_if(o_blank <= o_img) AS pick_order_risk_n,
count_if(ni = 0 AND lc > 0 AND lci = 0 AND li > 0) AS legacy_cover_blank_other_img_n,
count_if(ni = 0 AND nc + lc = 0 AND li > 0) AS no_cover_legacy_img_n,
count_if(nc > 0 AND pick_leg = 1) AS legacy_beats_node_n, count_if(nc + lc > 1) AS two_cover_n,
count_if(ni + li = 0) AS no_image_n, count_if(pick_img = 1) AS api_cover_with_image_n FROM p""")
print(json.dumps(out, ensure_ascii=False, indent=1))
```

| Key | BEFORE | AFTER |
|---|---|---|
| `plan.inserted_n`, `deactivated_n`, `revived_n`, `content_drift_n`, `old_cover_drift_n` | 0. Not 0 means the gallery is not the old rule on P0: stop | |
| `plan.takeover_image_lost_n` | 0, otherwise stop | |
| `plan.updated_n` | Equals `flip_off_n + flip_on_n + takeover_n`; equals `updated` of the `DRY_RUN` | |
| `rule.node_multi_cover_n`, `node_cover_blank_n`, `node_img_no_cover_n` | 0 | 0 |
| `rule.pick_order_risk_n`, `pick_blank_avoidable_n` | 0, otherwise the user decides (R-1) | Equals BEFORE |
| Other `rule` keys | Record | Equals BEFORE |
| `isolation.legacy_lost_n`, `legacy_gained_n`, `node_other_changed_n` | | 0 |
| `isolation.node_cover_changed_n` | | Equals `flip_off_n + flip_on_n` |
| `isolation.node_blank_before_n`, `node_blank_after_n` | | Equal when `takeover_n` = 0; otherwise record the difference |

`node_blank_*` both start from node rows of `V_BEFORE`, so taken-over rows do not enter either count. A difference therefore always needs an explanation.

If `updated` of the `DRY_RUN` differs from `plan.updated_n` while the drift keys are 0, stored `row_hash` values differ from what the library computes today. Stop and send Main both files.

`gld_srv_poi_info` is checked by comparing its version in step 2 and step 10.

## 14. Question 4: rollback and forward recovery

Forward is preferred: the new rule is correct on any silver version, and a rerun repairs any state.

**Rollback:**

1. Schedules paused, lock NULL.
2. Redeploy the old gallery cell from the recorded commit. The user does this; agents do not touch Git history.
3. `DRY_RUN` forced with the same P0. Expected `updated` = `flip_off_n + flip_on_n`, 0 inserted, 0 deactivated.
4. `RUN` forced with the same P0.
5. p02 phase `ROLLBACK` with the new version as `V_AFTER`: `node_cover_changed_n` = 0, `node_other_changed_n` = 0 and both legacy keys 0. The `rule` keys show the old defect again, which is expected.

This is exact because the old `build` is also a pure function of silver at P0.

Limits:

- It is exact only while P0 is readable and no unpinned gallery run or `NB_00` run has happened since. After such a run, **do not pin P0**: the edge watermark would be ahead of the table, and `NB_00` could leave it stale. Roll back unpinned instead; covers then follow the old rule on current silver.
- Rows taken over from legacy keep `load_origin` NULL. Their content was equal or was counted before the write. A later legacy RUN can claim equal rows again.
- `updated_at` moves forward, which a copy needs.

Do not use Delta `RESTORE`. It would also undo later legacy writes and move `updated_at` back.

## 15. Alternatives

| Option | Why not |
|---|---|
| Round 1: `keep_owner_flag` in the shared library | Gives one cover per POI, but changes every node's library. Rejected by the user (D-04) |
| Second UPDATE after `run_node` | Can fail after the node is logged `SUCCESS`, outside the lock, and is never retried. Not needed without the one-cover rule |
| Fix `with_cover` in silver | Also changes info covers. Outside D-02 |
| Set `is_cover` false when blank, without choosing another row | Simpler, but a POI whose second image is valid would lose its node cover. Fails I-3 |
| Order by image, `display_order`, `media_id` without the silver cover | Would change valid partner covers when `display_order` ties |
| Write a `display_order` for the node cover to remove R-1 | Changes gallery order for users and breaks the 1-1 copy for a case that may not exist |
| API-only: filter blank covers in the query | Good complement for R-1 to R-3, but alone it returns no cover when the node has a later imaged row and there is no legacy cover. Outside scope; goes to T3 |
| Unpinned first run | Mixes silver changes with cover flips, so counts cannot be predicted and rollback is not exact |

Trade-off accepted: gallery and info can disagree on the cover, and a small API-side residual may remain. In return, the change is stateless, stays in one cell and needs no library or legacy write.

## 16. Tests

All in `tests/test_poi_media_amenity_contract.py`, no Spark. sqlite runs `COVER_SQL` unchanged: `SELECT media_id, (<COVER_SQL>) FROM m`. Get the string with `_exec_names(source, {"HAS_IMAGE", "COVER_SQL"})`, because `_assign` cannot evaluate f-strings.

`test_node_specs`: replace the line that asserts the gallery has no `unique_checks` and no `block_checks` with exact equality on the three check tuples of §4.1. Keep the amenity assertions.

`test_gold_copy_one_to_one`: existing assertions still hold. Update the comment: the gallery is 1-1 in rows and columns except `is_cover`.

New tests:

| Test | Cases |
|---|---|
| `test_gallery_cover_rule_semantics` | Silver cover with image is kept; silver cover blank, next image by `display_order` wins; `blob_url` NULL, `''` and `'  '` are all blank; no image gives no cover; tie on `display_order` is won by the silver cover, then by `media_id`; imaged row with NULL `display_order` loses to one with a value; two POIs are independent; the result is never NULL |
| `test_gallery_api_pick_with_legacy_rows` | Node output plus legacy rows through the API order, one case per row of the §5 table, including R-1 as a documented failing pick |
| `test_gallery_build_changes_only_is_cover` | In `build`, `COVER_SQL` is used only for `is_cover`; no `current_target`, `reads_self`, `spark.sql`, `join`, `where`; the `HAS_IMAGE` operand `coalesce(trim(blob_url), '')` appears in the `cover_without_image` condition |
| `test_gallery_cover_docs` | Mapping §2 names `COVER_SQL`, `blob_url`, `LEGACY_INIT` and the silver difference, and no longer says `select(*OUT_COLS)` |

`test_srv_poi_serving_contract.py` must pass without edits. If it fails, `SPEC` contains a non-literal.

## 17. Documentation text

Mapping §2, first paragraph, replace the "Bản 1-1" sentence with:

> Cùng số dòng và cùng cột với `slv_poi_media_info`; mọi cột 1-1, trừ `is_cover`.
>
> `is_cover` ([SỬA 13/12] 20261213-gld-gallery-cover-image): tính lại bằng `COVER_SQL` ở cell `srvgallerybuild`. Trong mỗi `poi_id`, xếp dòng có ảnh trước (`blob_url` khác NULL và khác rỗng sau `trim`), rồi cover của silver, rồi `display_order` tăng, NULL cuối, rồi `media_id` tăng. Dòng đầu là cover khi có ảnh. POI không có ảnh node thì không có cover node. Vì vậy `is_cover` của gallery có thể khác `is_cover` của silver, và khác `cover_id` của `gld_srv_poi_info` (lấy từ silver).
>
> Node không đọc và không chọn cover cho dòng `LEGACY_INIT`. Một POI có thể có hai cover: một của node, một của `LEGACY_INIT`.
>
> Kiểm tra: chặn `one_cover_per_poi`, `cover_without_image`, `is_cover_null`; cảnh báo `cover_no_display_order`.

Operator guide §2.5, replace the first paragraph with:

> Ghi bằng `MERGE`. Không join. Đọc một bảng, giữ nguyên dòng và cột, chỉ tính lại `is_cover`: mỗi POI tối đa một cover của node và cover đó phải có `blob_url`. Dòng `LEGACY_INIT` mà silver không có thì không bị đổi, nên một POI có thể còn thêm cover legacy. Đổi quy tắc trong notebook không tự kích hoạt node: phải chạy với `p_force = "true"`. Cell `srvgallerybuild`, hàm `build`, notebook `NB_GLD_SRV_POI_MEDIA_GALLERY`.

Markdown cell `srvgallerymd`: replace "Bản 1-1 của `slv_poi_media_info`." with "Bản 1-1 của `slv_poi_media_info`, trừ `is_cover`: chỉ chọn trong các ảnh có `blob_url` (20261213-gld-gallery-cover-image)."

## 18. Items to hand to D-13

Not edited here, because the files are out of scope:

- `mapping_gld_srv_poi_info.md` §1.1 and the comment in `_cover` of `NB_GLD_SRV_POI_INFO` say the info cover is the same row the gallery projects. That is no longer always true.
- T3: the fallback rule already recorded in `cover-fix-request.md`, plus a nonblank `blob_url` condition in both cover queries if R-1, R-2 or R-3 is not 0.
- The PostgreSQL collation of `media_id` is not known. It matters only if `pick_order_risk_n` is greater than 0.

## 19. Evidence limits

- p01 and p02 have not run. The rule holds for any distribution; the counts of R-1 to R-5 and of the flips are unknown.
- p02 has not been executed on Fabric Spark. A syntax error there is a probe defect, not a design failure.
- Retention of `slv_poi_media_info` at P0 is not checked. Step 2 checks it.
