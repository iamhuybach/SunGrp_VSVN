# Review round 2: 20261211-legacy-gold-init-reconcile

## Model and reviewer manifest

EX-REVIEW: `claude-fable-5-2`, `medium`, Claude Code, run manually under the `run_review` contract (read-only tools, repository unchanged before/after). Not through `run-gate`.

- `state-correctness-reviewer`: PASS (93 s)
- `spark-runtime-reviewer`: PASS (115 s)
- `sql-data-reviewer`: PASS (67 s)
- `risk-gate`: PASS (137 s)

Gate verdict: `PASS`

# risk-gate

VERDICT: PASS

No open P0/P1. Both round-1 P1s are resolved in source and I found no regression from the fixes. This is a source-only review: I ran no tests and nothing has run on Spark. The "pytest 581 pass, vv.py verify PASS" result is the claim recorded in decision.md, not something I reproduced. The PLAN comparison (architecture.md steps 6-8) remains the runtime gate.

## Round-1 P0/P1 status

| ID | Sev | Status | Evidence (`notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`, cell `lgpmain`) |
|---|---|---|---|
| GATE-001 | P1 | RESOLVED | Lines 679, 680, 684 use `win_ids`. A search for any `keep =` assignment in the notebook returns nothing; `def keep(df)` at line 540 is the only binding. `CACHED = []` (line 723) precedes the first `keep()` call inside the `try`. `test_gate001_helpers_never_rebound` guards recurrence by AST. |
| GATE-002 | P1 | RESOLVED | Lines 845-846: `Window.partitionBy("poi_id").orderBy(lang_rank, lang, legacy_poi_id desc, media_id, blob_url)`. The only column of `cover_all` outside the order is `source_name`, which is fixed per `legacy_poi_id` by the `bad_key_n` guard on `map_src`. Remaining ties are fully identical rows, so `media_src` (group by + `max(is_cover)`) is the same on rerun and on cache recompute. `detail_dup_id_n` is computed at line 864 and reported at line 1289. |

## Regression check of the fixes

- **Commit boundary:** the `blob_conflict_n` RUN raise (lines 866-867) is still before `write_insert_only(MAP_FQ`. The fixes add no write and reorder no guard.
- **Write payload:** `to_target` (lines 495-503) selects only target business columns, so `_vi` and `lang` reach neither the MERGE nor `row_hash`.
- **Persisted lineage:** the second `info_src` keep (line 982) sits before `prev = spark.table(INFO_FQ)` (line 983). `DETAIL`, `parsed` and `media_src` read only `old("poi_detail")` and the kept `mp`.
- **Cleanup and lock:** `finally` (lines 1392-1403) unpersists `CACHED` before releasing the lock. `release()` filters by identity, so the later second `unpersist` is harmless.
- **Existing rows' cover:** `vi_key` plus the `vi_lost` anti-join leave one vi row per new `poi_id` in `mp`, and vi has rank 0. An existing `LEGACY_INIT` cover therefore keeps `is_cover = true`; all-language media only adds rows.
- **Serving API:** `SrvPoiMediaGalleryRepository` returns covers as an ordered `List` (lines 28-35), so more than one `is_cover = true` row per POI does not fail a request.
- **Specialists:** no disagreement between the three specialist reports, the code, and decision.md.

## Findings (count: 0 P0, 0 P1, 1 P2, 3 P3)

| ID | Sev | Evidence | Failure timeline | Affected systems | Required resolution |
|---|---|---|---|---|---|
| GATE-009 | P2 | Line 864 `detail_dup_id_n` is metric-only; architecture.md steps 6-7 give no expected value or stop rule. | `poi_detail` at a pin has two different rows for one mapped id. Media cover is chosen deterministically. Info's `det_one` then has two rows for that `poi_id`, and the info duplicate-key check raises after the map commit. | Init notebook RUN on `gld`; map and info targets | Add `detail_dup_id_n = 0` to the PLAN expectations for both scopes; non-zero goes to the user before RUN. Non-blocking for this gate. |
| GATE-010 | P3 | architecture.md §7 and §16.4 still show the three-column `cover_order`, and §16.1 the `mark`-after-`stage` order. | None at runtime; decision.md lines 30-31 record the deviation. | Task documents | Leave as recorded, or align at close-out. |
| GATE-011 | P3 | In `services/data-serving-service/src/main`, `is_active` of `srv_poi_info` appears only as the entity column (`SrvPoiInfo.java:101`); no query filters on it. | After RUN and sync, the 3768 inactive POIs carry `false` in PostgreSQL but are still served. | PostgreSQL sync, serving API | Out of scope (architecture §2); put it in the D-13 result note. |
| GATE-012 | P3 | The media MERGE key is (`media_id`, `poi_id`), and U1 now gives an en/ko cover to POIs with no vi cover. | On `gld`, a POI whose node row already has `is_cover = true` under another `media_id` gets a second cover row. The API picks by `displayOrder`, then `mediaId`. | `gld_srv_poi_media_gallery`, API cover | Observe on PLAN/RUN `gld`. The same exposure existed for vi covers; U1 widens it by at most `cover_from_non_vi_n`. |

GATE-009: PLAN gate has no stop rule for `detail_dup_id_n` (P2).
GATE-010: architecture.md code samples lag the round-2 fixes (P3).
GATE-011: serving API does not filter `srv_poi_info.is_active` (P3).
GATE-012: a legacy en/ko cover can coexist with a node cover on `gld` (P3).

## Residual risks

- **No cross-table atomicity** across the six commits (unchanged, accepted). Recovery is a rerun with the same pins, which now holds because the MERGE source is deterministic.
- **Node overwrite:** flags on `LEGACY_INIT` rows return to node constants on the first node run. This relies on schedules staying paused until D-13, which is procedural and not enforced in code.
- **Round-1 backlog still open:** GATE-004 (cache memory and spill on F16 unmeasured), GATE-005 (`blob_conflict_n` on prd unmeasured; RUN self-stops), GATE-006 (lock refreshed only at the first write; lease is 90 minutes).
- **Timing budget:** the 360 s / 900 s RUN targets are unproven until PLAN `timing` is read (step 8).

## Conditions for this PASS to hold

1. The diff is unchanged from what was reviewed. Any further edit to `lgpmain` or `lgppure` needs a new round.
2. `pytest` on the two contract test files and `vv.py verify` pass on the final tree.
3. No RUN before both PLAN comparisons (steps 6-7) meet the I5 and §13 expectations. `blob_conflict_n > 0`, `lost_row_inactive_n > 0`, `detail_dup_id_n > 0`, or an unexplained `media.soft_delete_n` goes to the user.
4. Node schedules and the Copy Job stay paused through RUN 7.1, 7.2 and 7.3. Rerun 7.3 must report `NOT_COMMITTED` on all six targets.

# state-correctness-reviewer

VERDICT: PASS

No open P0/P1. Both round-1 P1 findings are resolved in source, and I found no state-transition regression from the fixes. Nothing has run on Spark; this is a source-only review, and the PLAN comparison remains the runtime gate.

## Round-1 P0/P1 status

| ID | Sev | Status | Evidence in `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`, cell `lgpmain` |
|---|---|---|---|
| GATE-001 | P1 | RESOLVED | The loop variable is now `win_ids` (lines 679, 680, 684). `def keep(df)` (line 540) is the only binding of `keep`; every later use is a call. `test_gate001_helpers_never_rebound` guards helper names against rebinding. |
| GATE-002 | P1 | RESOLVED | `cover_order` (lines 845-846) orders by `lang_rank, lang, legacy_poi_id desc, media_id, blob_url` within `poi_id`. The only remaining ties are rows identical in every column that reaches `media_src`, so whichever `row_number` picks, the `groupBy(poi_id, media_id, blob_url, source_name)` + `max(is_cover)` output is the same. Rerun with the same pins therefore produces the same MERGE source. `detail_dup_id_n` is reported in `summary["media"]` (line 1289). |

## Regression check of the fixes

- **Commit order and boundaries:** six `write_insert_only` calls remain in order map, info, multi_lang, review, media, amenity. The `blob_conflict_n` RUN guard still raises before `write_insert_only(MAP_FQ`.
- **Persisted lineage:** every `keep(...)` frame reads only pinned sources (`old()` with `VERSION AS OF`, or `DICT`). I traced `rows`, both `info_src` keeps (lines 910, 982), `raw_rating`, `review_cnt`, `old_cat`, `rev`, `rev_src`, `media_src`, `enums` and `am_src`; none includes a `*_FQ` or `spark.table(` read. The second `info_src` keep sits before `prev = spark.table(INFO_FQ)`. Target reads (`present_counts`, `stale_count`, `info_t`, `parents`, `node_codes`, `prev`) stay lazy.
- **Rename side effects:** `win_ids` feeds `WIN[ws]` and `new_ids` exactly as before, so source-priority state (`LOSE`, `WIN`, `higher_new`) is unchanged.
- **Cache release:** `release()` removes by identity and each released frame is used only before its release point (`cover` and `gallery` are read before `release(media_src)`). `finally` still unpersists `CACHED` before releasing the lock.
- **Lock lease:** `media_preflight` lengthens the window between lock acquire and the first refresh, but the lease is 90 minutes and `refresh_flow_lock` raises on lost ownership before each MERGE. A stale owner cannot write.
- **Failure path:** `mark("end")` in `except` only does dict arithmetic and cannot mask the original error. Timing lines in `write_insert_only` do not reorder `spark.sql`, `_commit_lookup` or the re-raise.

No cross-table atomicity across the six commits (unchanged, accepted). Recovery is still a rerun with the same pins, which now holds because GATE-002 is fixed.

## P2/P3 (count: 0 P2, 2 P3)

- STATE-001 (P3): `detail_dup_id_n` is metric-only; a RUN with duplicate `poi_detail` rows per legacy id proceeds (deterministically) rather than stopping, so the operator must read the PLAN value.
- STATE-002 (P3): `detail_dup_id_n` and the `cover`/`gallery` metrics recompute the unpersisted `parsed` lineage; this costs time only, with no state effect.

# spark-runtime-reviewer

VERDICT: PASS

Both round-1 P1s are resolved in source, and I found no P0/P1 regression from the fixes. Nothing has run on Spark; this is a source read only, and the PLAN comparison remains the runtime gate.

## Round-1 P0/P1 status

| ID | Sev | Status | Evidence in `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`, cell `lgpmain` |
|---|---|---|---|
| GATE-001 / SPARK-001 | P1 | RESOLVED | The loop variable is now `win_ids` (lines 679, 680, 684). `def keep` (line 540) is never reassigned anywhere in the cell, and neither are `release`, `mark`, `write_insert_only`, `TIMING` or `_clock`. `keep()` is first called at line 733, after `CACHED = []` (line 723). `test_gate001_helpers_never_rebound` locks this by AST. |
| GATE-002 / SPARK-002 | P1 | RESOLVED | `cover_order` (lines 845-846) now orders by `lang_rank, lang, legacy_poi_id DESC, media_id, blob_url` within `poi_id`. `lang` and `source_name` are functions of `legacy_poi_id` (guard `bad_key_n`, line 744), so any two rows that still tie are identical in every column of `cover_all`. Whichever one `row_number()` picks, `media_src` after `groupBy(...).agg(max(is_cover))` is the same on rerun or on cache recompute after executor loss. `detail_dup_id_n` is computed at line 864 and reported at line 1289. |

## Regression check of the fixes (no P0/P1)

- **Cover and gallery recompute:** `cover` and `gallery` are not persisted and are recomputed from cached `DETAIL` and `mp` in stage `media` (lines 1285-1291). With the total order, the recomputed `cover` matches the persisted `media_src`.
- **Column resolution:** `parsed` renames `DETAIL.poi_id` to `legacy_poi_id` before the join, so `poi_id` resolves only to the `mp` side. `cover_all.drop("legacy_poi_id")` and `gallery` have the same six columns for `unionByName`.
- **Write payload:** `_vi` does not reach the MERGE, because `to_target` selects target columns only.
- **Lazy target reads:** every `keep()` argument has pinned-only lineage. The second `info_src` keep (line 982) is before `prev = spark.table(INFO_FQ)` (line 983). No target table is in a persisted lineage, so a Delta commit does not invalidate these caches.
- **Cleanup:** `release()` rebuilds `CACHED` by identity outside the `finally` iteration. `lab` and released frames get a second, idempotent `unpersist` in `finally`, which still runs before lock release. The RUN raise on `blob_conflict_n` (line 866) goes through the same `except`/`finally`.
- **Timing and exit:** the timing lines in `write_insert_only` are outside the `spark.sql`/`_commit_lookup` ordering. `timing` is in the exit JSON on success and in the printed summary on failure. There is no NO_DATA path in this notebook.

## P2/P3 (count: 0 P2, 3 P3)

- SPARK-003 (P3): `detail_dup_id_n` (line 864) adds one more action on un-persisted `parsed`; `parsed` is re-joined and re-parsed for it, for `media_src`, and for three `cover`/`gallery` counts in stage `media`.
- SPARK-004 (P3): `hit`, `dest_rows`, `rows`, the first `info_src`, `raw_rating` and `review_cnt` stay cached until `finally` although their last consumer is in stage `info`; `hit` stores the wide `ai` columns a second time.
- SPARK-005 (P3): `pm = keep(old("poi_master"))` and `DETAIL` cache full-width rows on first action, where the uncached plans pruned columns; check `timing.stage_s` for `vi_key` and `media_preflight` in the PLAN comparison.

# sql-data-reviewer

VERDICT: PASS

No open P0/P1. Both round-1 P1s are resolved in source, and I found no regression from the fixes. Nothing has run on Spark; this is statement-level proof from reading the `lgpmain` cell only.

## Round-1 P0/P1 status

**GATE-001 (P1): resolved.**
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb:679-684`: the loop variable is now `win_ids` (`win_ids = ids.join(LOSE[ws]...)`, `WIN[ws] = win_ids.select(...)`, `new_ids = win_ids.where(...)`).
- `def keep(df)` at line 540 is the only binding of `keep`; a search for assignments to `keep`, `release` and `mark` in the notebook returns none.
- The rename is semantically identical: same left-anti join, same `WIN`/`new_ids` derivation, so source-priority grain is unchanged.
- `test_gate001_helpers_never_rebound` (AST: no Store of a function name) covers recurrence.

**GATE-002 (P1): resolved.**
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb:845-846`: `cover_order = Window.partitionBy("poi_id").orderBy(lang_rank, F.col("lang"), F.col("legacy_poi_id").desc(), F.col("media_id"), F.col("blob_url"))`.
- The ordered columns plus the partition key cover every column of `cover_all` except `source_name`.
- `source_name` is functionally determined by `legacy_poi_id`, because `mp` derives from `map_src`, which is guarded at one row per `legacy_poi_id` (`bad_key_n` raise).
- Any remaining tie under `row_number()` is therefore between fully identical rows, including NULL `blob_url` or NULL `lang`.
- Whichever tied row gets rank 1, the downstream results are the same:
  - `media_src` (group by `poi_id`, `media_id`, `blob_url`, `source_name`, `max(is_cover)`),
  - `cover.select("poi_id","media_id")` for `cover_and_gallery_n`,
  - `cover.where("NOT (lang <=> 'vi')")` for `cover_from_non_vi_n`.
- The determinism claim no longer depends on `poi_detail.poi_id` being unique.
- `detail_dup_id_n` is computed at line 864 and emitted in `summary["media"]` at line 1289.

## Regression check on the fixes

- Appending `media_id`, `blob_url` to the order leaves the vi, en, ko, other-lang, then `legacy_poi_id` desc precedence of D-08 unchanged; they only break ties after it.
- Still at most one `is_cover = true` per `poi_id`: one rank-1 row per partition, and a second `blob_url` for the same `media_id` is caught by `blob_conflict_n`.
- `detail_dup_id_n` is a read-only count on `parsed` (pinned lineage); it adds no write and no guard reorder.
- The `blob_conflict_n` RUN raise still precedes `write_insert_only(MAP_FQ`.
- The `win_ids` rename touches no join key or cardinality.

## P2/P3 (counts: P2 = 0, P3 = 2)

- SQL-001 (P3): `media.detail_dup_id_n` is reported, but the PLAN gate in `architecture.md` (steps 6-7) gives no expected value or stop criterion for it.
- SQL-002 (P3): `blob_conflict_n` also counts a (`poi_id`, `media_id`) split by `source_name`, not only by `blob_url`; it stops safely but the metric name and error text are narrower than what is counted.
