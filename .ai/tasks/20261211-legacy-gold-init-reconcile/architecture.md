RESULT: PASS

## Main brief

### Decision

PASS. Four changes in `NB_SETUP_LEGACY_GOLD_POI` only: R1 `is_active` from legacy (any mapped row inactive), U6 `is_recommended` = old flag then partner rule, U1 media from all languages with one cover per POI (vi, en, ko) and a conflict guard before the first write, R2 additive persist of pinned-only frames plus timing in the summary.
MERGE SQL builders, pins, lock, soft delete and commit order are untouched. Flags stay source-authoritative on `LEGACY_INIT` rows (a legacy RUN re-asserts them); durable `false` after a node overwrite is D-13.
No `model-design.md` needed: no table, column, grain or key changes. Count folding, UDF replacement and shuffle-partition changes are deferred to phase 2 (user stop).

### Invariants Main must preserve

- No `keep(...)` on a frame whose lineage reads a target table (`spark.table(`, any `*_FQ`); every target read stays lazy.
- `legacy_upsert_sql`, `map_sync_sql`, `insert_only_sql` are byte-identical to the current version.
- Six `write_insert_only` calls in order map, info, multi_lang, review, media, amenity, with the same arguments as today.
- With the same pins and target state, every key of `p10_plan_summary_before.json` keeps its value, except `exec_id`, `media.candidates`, `media.cover_and_gallery_n`, and `media.soft_delete_n` on `gld`.
- `info.new_inactive_n` equals `info.old_inactive_n`; `media.is_active` stays constant `true`.
- At most one `is_cover = true` row per `poi_id` and one row per (`media_id`, `poi_id`) in `media_src`.
- In RUN, `blob_conflict_n > 0` raises before `write_insert_only(MAP_FQ`.
- The multi_lang stage contains exactly one literal `.persist(` (the `lab` line); new frames use `keep(`.
- Every kept frame is in `CACHED`; `finally` still unpersists `CACHED` before releasing the lock.
- Existing tests pass unchanged except the two literal updates in row 17; any other failing existing test is a stop, not an edit.

### Edit list

| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` | `lgppure`, after `DEST_ACCEPT` | Add `MEDIA_LANG_ORDER = ("vi", "en", "ko")` | Constant present; label block untouched |
| 2 | same | `lgpmain`, imports and after `_commit_lookup` | `import time`; add `keep`, `release`, `TIMING`, `_clock`, `mark` (full doc §16.1) | Helpers match §16.1 |
| 3 | same | `lgpmain`, `write_insert_only` | Record `TIMING["dup_check_s"][slot]` and `TIMING["merge_s"][slot]`; no change to SQL choice, `_commit_lookup`, cleanup, raise order | Function differs only by timing lines |
| 4 | same | `lgpmain`, after the `destination_ids` type check | Raise when `pm_pin` dtype of `is_active` or `is_recommended` is not `boolean` | Guard is before `EXEC = (` |
| 5 | same | `lgpmain`, `summary = {` | Add `"timing": TIMING` | Key present on success and failure |
| 6 | same | `lgpmain`, every `stage = "..."` inside `try`; `except`; end of `try` body | `mark(stage)` on the next line; `mark("end")` first in `except` and last in the `try` body | `timing.stage_s` has every stage; `map` accumulates |
| 7 | same | `lgpmain`, stages map, vi_key, destination, enriched | `X = keep(X)` lines for `pm`, `map_src`, `vi_key`, `vi_lost`, `mp` (after the anti-join), `dest_rows` (second assignment), `ai`, `hit`; definition lines unchanged | `VI_KEY_BLOCK` test still passes |
| 8 | same | `lgpmain`, stage vi_key | `lost_row_inactive_n`: count of `pm` rows left-semi joined to `vi_lost` with `is_active = false`; later stored in `summary["info"]` | Key in summary |
| 9 | same | `lgpmain`, new `stage = "media_preflight"` between stage enriched and the second `stage = "map"` | Insert the block of full doc §16.4 (`DETAIL`, cover order, `media_src`, `blob_conflict_n`, RUN raise) | Block index < `write_insert_only(MAP_FQ` |
| 10 | same | `lgpmain`, stage info, first `info_src` select | `F.lit(True).alias("is_active")` becomes `(F.col("_inactive") == F.lit(0)).alias("is_active")`; add `new_inactive_n = info_src.where("NOT is_active").count()` beside `old_inactive_n` | `F.lit(True).alias("is_active")` absent from stage info |
| 11 | same | `lgpmain`, stage info | `keep` on `rows`, first `info_src` (after `.dropDuplicates()`), `info_src` after the `master_one` join (before `prev =`), `raw_rating`, `review_cnt`; `detail = DETAIL.select(<same columns>)` | No `keep(` between `prev = spark.table(INFO_FQ)` and `stage = "multi_lang"` except `raw_rating`, `review_cnt` |
| 12 | same | `lgpmain`, stage info, rating block | Add `recommended_from_old_n = info_src.where("is_recommended IS NOT NULL").count()` before the rating join; `.withColumn("is_recommended", F.coalesce(F.col("is_recommended"), is_p))` | Old literal `.withColumn("is_recommended", is_p)` gone |
| 13 | same | `lgpmain`, stage multi_lang | `keep` on `joined`, `ml_src` (after `picked.dropDuplicates()`), `enr_one`, `rs_one`, `old_cat` (after `.drop("_old_n")`); `release(...)` of these five on the line after `lab.unpersist()` | GATE-004 test passes unchanged |
| 14 | same | `lgpmain`, stage review | `keep` on `rev`, `rev_src`; `release(rev, rev_src)` after the write branch | Write call unchanged |
| 15 | same | `lgpmain`, stage media | Remove old `parsed`/`cover`/`gallery`/`media_src` definitions; keep `media_df`, existing three summary keys, `stale_count`, write call; add `blob_conflict_n`, `non_vi_only_n`, `cover_from_non_vi_n`; `release(media_src)` after the write branch | `.groupBy("poi_id", "media_id", "blob_url", "source_name")` appears once (in preflight) |
| 16 | same | `lgpmain`, stage amenity; `lgpmd` | `amenity_base` reads `DETAIL` instead of `old("poi_detail")`; `keep` on `enums`, `am_src`. `lgpmd`: describe R1, U6, U1, timing (Vietnamese) | Amenity logic otherwise unchanged |
| 17 | `tests/test_legacy_gold_poi_init_contract.py` | `test_init_rating_review_recommended`, `test_init_media_one_row_is_cover` | Update the `is_recommended` literal to the coalesce line; extend the media test with `MEDIA_LANG_ORDER`, `cover_order`, `_vi` | Both pass |
| 18 | same | new tests | Add the seven tests named under Tests | All pass |
| 19 | `tests/test_gld_init_legacy_poi_sandbox_contract.py` | new `test_r2_sql_builders_unchanged_commit_order` | Assert the order of the six `write_insert_only(<FQ>` calls and that `media_preflight` precedes the map write; edit an existing test here only if the new stage marker breaks it, and report which | Passes |
| 20 | `docs/context/mapping_legacy_gold_to_gld_srv.md` | §1 rows 24 and 26; §4; §5; "Cột gold cũ không có dòng" | Per full doc §16.5 | Text matches code |
| 21 | `docs/context/mapping_gld_srv_poi_info.md` | §1.1, near the `is_active` (D-1) bullet | One bullet: `LEGACY_INIT` rows take both flags from legacy; node constants until D-13 | Present |

`mapping_gld_srv_poi_multi_lang.md` and `mapping_gld_srv_poi_amenity.md`: no edit expected.

### Order and stop points

1. Rows 1 to 6 (helpers, timing), then run the tests.
2. Rows 7, 11, 13, 14, 16 (persist only), then run the tests.
3. Rows 8, 10, 12 (R1, U6); rows 9, 15 (U1); rows 17 to 19; rows 20, 21.
4. `pytest` and `vv.py verify`. **STOP** if an existing test other than the two in row 17 fails: report, do not edit it.
5. **STOP (review gate)**: EX-REVIEW is not supported by `run-gate`; report to the user.
6. **STOP (evidence, user runs)**: PLAN `gld_init` with `p_pin_json` = `pins` of `p10_plan_summary_before.json`, before any RUN. Expect: all old keys equal except the listed media keys; `new_inactive_n` 3768; `recommended_from_old_n` 8381 (within 2); `lost_row_inactive_n` 0; `media.candidates` 140463; `non_vi_only_n` 817; `blob_conflict_n` 0. Any other difference stops.
7. **STOP (evidence, user runs)**: PLAN `gld` with the same pins. **User decision** if `blob_conflict_n` > 0, `lost_row_inactive_n` > 0, or `media.soft_delete_n` cannot be explained (was 226).
8. **STOP (user decision)** if PLAN `timing.total_s` leaves no room for six MERGEs inside 360 s (`gld_init`) or 900 s (`gld`): phase 2 options in full doc §16.7.
9. Record `DESCRIBE HISTORY` versions of all six targets; RUN 7.1; re-run p09a and p09d. **STOP** on any miss.
10. Record versions; RUN 7.2; rerun 7.3 (all `NOT_COMMITTED`). **STOP** on any commit or `dup_key_n` > 0.
11. Result note for D-13: node keep-false rule needed before schedules resume; manual flag edits on `LEGACY_INIT` rows are reset by a legacy RUN; `cover_from_non_vi_n` POIs have `info.cover_id` NULL by D-08.

### Tests and verification

Commands:

- `python -m pytest tests/test_legacy_gold_poi_init_contract.py tests/test_gld_init_legacy_poi_sandbox_contract.py -q`
- `python scripts/vv.py verify 20261211-legacy-gold-init-reconcile`

New tests in `tests/test_legacy_gold_poi_init_contract.py`:

- `test_r1_is_active_from_legacy_any_lang`: `(F.col("_inactive") == F.lit(0)).alias("is_active")` in stage info; `F.lit(True).alias("is_active")` absent before `stage = "multi_lang"`; `"new_inactive_n"` and `"lost_row_inactive_n"` present; boolean type guard before `EXEC = (`.
- `test_u6_is_recommended_old_flag_then_partner`: coalesce line present; `"recommended_from_old_n"` index < the coalesce line; `master_cols = ["is_recommended", "destination_name"]` kept.
- `test_u1_media_all_langs_cover_order`: `MEDIA_LANG_ORDER == ("vi", "en", "ko")` by exec of the constant; `mp.select("legacy_poi_id", "poi_id", "lang", "source_name")` in the block; `cover_order` orders by `lang_rank`, `lang`, `legacy_poi_id` desc; `parsed = det.select(` absent.
- `test_u1_media_guard_before_first_write`: index of `stage = "media_preflight"` and of the `blob_conflict_n` raise < index of `write_insert_only(MAP_FQ`; the raise is under `p_mode == "RUN"`.
- `test_r2_keep_only_pinned_frames`: for every `keep(` call, the argument text has no `_FQ` and no `spark.table(`; none of `stored`, `compared`, `info_existing`, `info_new`, `info_t`, `node_any`, `parents`, `prev`, `kept`, `cat_hit`, `info_out`, `node_codes`, `codes`, `ml_existing`, `ml_new` appears as `X = keep(X)`; between `prev = spark.table(INFO_FQ)` and `stage = "multi_lang"` the only kept names are `raw_rating`, `review_cnt`.
- `test_r2_timing_in_summary`: `"timing": TIMING` in the summary literal; `mark(stage)` count equals the count of `stage = "` assignments inside the `try`; `TIMING["merge_s"][slot]` inside `write_insert_only`.
- `test_r2_sql_builders_unchanged`: exec `legacy_upsert_sql`, `map_sync_sql`, `insert_only_sql` and compare the SQL for one fixed input with a literal expected string captured from the current code before editing.

Runtime checks: steps 6 to 10 above; p09a `is_active.different` = 0 and `is_recommended.different` = 0; p09d `lost_only_on_non_vi_rows` = 0 and `lost_poi_without_vi_row` = 0; `timing.total_s` ≤ 360 (`gld_init` RUN) and ≤ 900 (`gld` RUN).

### Read only if needed

| Full-document heading | Justifies rows |
|---|---|
| §3.1 R1 and U6: who owns the flag | 8, 10, 12, 20, 21; step 11 |
| §3.2, §3.3 U1 media source, cover, guard position | 9, 15 |
| §3.4 R2: how to stop recomputation | 7, 11, 13, 14, 16 |
| §4 Invariants, §5 State ownership (question 14 answer) | 11, 13; `test_r2_keep_only_pinned_frames` |
| §12 Partial failure, §15 Rollout, rollback | steps 9, 10 |
| §13 Observability (expected values) | 5, 6, 8, 10, 12, 15; steps 6, 7 |
| §16.1 Helpers | 2, 3, 5, 6 |
| §16.2 Persist points | 7, 11, 13, 14, 16 |
| §16.4 Media block | 1, 9, 15, 16 |
| §16.5 Docs | 20, 21 |
| §16.7 Phase 2 | step 8 |

# Architecture: 20261211-legacy-gold-init-reconcile

Lane: Architect under EX-ARCH (`claude-fable-5-2`). Inputs read: `problem-analysis.md`, `handoffs/d13-node-request.md`, `evidence/results/p09a`, `p09d`, `p10_*`, `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (cells `lgpconst`, `lgppure`, `lgpmain`), both test files, `docs/context/mapping_legacy_gold_to_gld_srv.md`. `proposal.md` and `model-design.md` do not exist.

`model-design.md` is not required: no table, column, grain or key changes. `gld*_srv_poi_info` stays one row per `poi_id`; `gld*_srv_poi_media_gallery` stays one row per (`media_id`, `poi_id`) (`mapping_legacy_gold_to_gld_srv.md` §1, §5). Only values (`is_active`, `is_recommended`) and the media row set change. If Main finds that a fix needs a new column or marker, stop and run `python scripts/vv.py run-author 20261211-legacy-gold-init-reconcile --kind model`.

Timing numbers below marked "estimate" are not measured. The measured baseline is `p10_stage_timing.json`.

## 1. Scope

Four changes, all inside `NB_SETUP_LEGACY_GOLD_POI` (cells `lgppure`, `lgpmain`, `lgpmd`), its two tests and the mapping docs:

| ID | Change | Decision |
|---|---|---|
| R1 | `info.is_active` = false when any mapped legacy row of the POI is inactive | D-04 |
| U6 | `info.is_recommended` = old flag of the `vi_key` row, partner rule when the old flag is NULL | D-06 |
| U1 | Media from all languages, one cover per POI in order vi, en, ko; conflict guard before the first write | D-06, D-08, D-09 (c) |
| R2 | Persist pinned-only DataFrames; per-stage and per-MERGE timing in the summary | D-05, D-07, D-09 (b), (d) |

Plus doc corrections (D-06 defects in `mapping_legacy_gold_to_gld_srv.md` row 24, row 26, §4, §5).

## 2. Non-goals

- `NB_GLD_SRV_POI_INFO`, DDL, PostgreSQL, `services/data-serving-service`, `NB_LIB_TRANSFORM_SLV_GLD`. Durability of `false` after a node overwrite belongs to D-13 (`handoffs/d13-node-request.md`). The acceptance item "false after a node run" cannot be met by this task alone; the result note for D-13 must say so.
- U2, U4, U5: current behavior kept. U3: other task.
- No change to `legacy_upsert_sql`, `map_sync_sql`, `insert_only_sql`, pins, lock, soft delete, hard delete of map rows, commit order.
- Not in this round: folding `count()` actions, replacing Python UDFs, changing `spark.sql.shuffle.partitions` (see §16, phase 2).

## 3. Decisions and alternatives

### 3.1 R1 and U6: who owns the flag on a `LEGACY_INIT` row (D-09 (a))

| Option | Behavior | Verdict |
|---|---|---|
| A. Source-authoritative (current MERGE, flags stay mutable columns) | Every RUN writes the value computed from the pinned legacy source onto `LEGACY_INIT` rows. A manual `true` on a row whose legacy source is inactive returns to `false`. A manual `false` on a row whose legacy source is active returns to `true`. | **Selected** |
| B. False-sticky MERGE (`t.flag = s.flag AND coalesce(t.flag, true)`) | `false` on the target never returns to `true` through this flow. Needs a new branch in `legacy_upsert_sql`, a change guard per sticky column, and leaves `row_hash` inconsistent with the stored row. | Rejected for now |
| C. Flags in `keep_cols` | Existing rows are never updated, so RUN 7.1 would not fix the 3768 rows. | Rejected |

Trade-off: A changes no MERGE logic, keeps rerun 7.3 `NOT_COMMITTED`, and matches H2 of `problem-analysis.md`. Its cost: manual edits of these two flags on `LEGACY_INIT` rows do not survive a legacy RUN. No "reactivate" signal is defined (D-04 (3)), so there is no writer today that B would protect. B needs the same durable marker the node needs; design it once in D-13. This keeps current rerun behavior, so D-09 (a) needs no new user decision; the result note must state the limitation.

Rule details fixed here:

- Inactive = at least one row of `rows` (legacy rows joined to `mp`: status `OK`, `vi_key` losers removed, winning source only per D-12) has `is_active = false`. NULL counts as active (same as today's `old_inactive_n`).
- Rows of `vi_key` losers do not vote (consistent with D-08 and mapping §1). A new metric `lost_row_inactive_n` counts inactive loser rows. Dev expects 0 (`vi_key_lost_n` = 0); `gld` has one loser. If it is > 0 at PLAN, stop for the user.
- `is_recommended` = `coalesce(old flag of the vi_key row, lower(trim(source_name)) = 'partner')`. POIs without a vi row have no old flag and get the partner rule.
- `media.is_active` stays constant `true`.

### 3.2 U1: media source and cover

Selected (D-08, refined): media rows come from `poi_detail` of every legacy row in `mp` (all languages). One cover per POI: among rows with a non-null `cover.media_id`, order by language (vi, en, ko, then other languages by name), then `legacy_poi_id` descending; the first is the cover. Every other entry is gallery (`is_cover = false`) unless it is the same `media_id` as the chosen cover. The second tie-break is needed because nothing guarantees one en or ko row per new `poi_id`.

Challenge to D-08: `info.cover_id` still comes from the `vi_key` row only. A POI whose cover comes from en or ko has a media row with `is_cover = true` and `info.cover_id` NULL. I keep D-08 (changing `info.cover_id` changes info values outside the agreed list) and add metric `cover_from_non_vi_n` so the user sees the size at PLAN. Upper bound on dev: 144 POIs.

Rejected: reading only vi plus a fallback language (loses gallery items that exist only on en or ko, which is the 811-key defect).

### 3.3 U1: conflict guard position (D-09 (c))

Today a (`poi_id`, `media_id`) with two `blob_url` values is found by the duplicate-key check inside `write_insert_only` for media, after map, info, multi_lang and review are committed. Dev has 0 such keys; prd is not measured.

Selected: build and persist `media_src` in a new stage `media_preflight` placed before the map write, count conflicts there, raise in RUN when > 0, report in PLAN. The media stage and its commit stay in the same position. The existing duplicate check in `write_insert_only` stays as second line.

Rejected: leave the guard at the media write (partial commit of four tables before a predictable stop).

### 3.4 R2: how to stop recomputation

Baseline: 83 `count()` actions each re-run an unpersisted lineage; info and multi_lang are 67% (`gld_init`) and 80% (`gld`) of PLAN.

| Option | Verdict |
|---|---|
| P1. Additive persist of DataFrames whose lineage reads only pinned sources; no metric code changes | **Selected, phase 1** |
| P2. Fold counts into one aggregate per stage | Deferred to phase 2. Gain is the per-action overhead only once P1 is in place; it rewrites metric code and widens review |
| P3. Persist final `info_src` (lineage includes `INFO_FQ`) | Rejected. Delta MERGE into `INFO_FQ` invalidates cached plans that read it; the frame would be recomputed inside multi_lang, and correctness would rest on runtime cache-invalidation behavior |
| P4. `localCheckpoint` or temp Delta tables | Rejected. Lost executor fails the run with truncated lineage (dynamic allocation is on); temp tables are writes outside `TARGETS` |
| P5. Move the `prev` join to the end and persist everything before it | Rejected for phase 1. Faster, but reorders guards that tests lock (`n_before`, `destination_changed_n`) |

Trade-off of P1: after the persist point `info_src` still re-runs a short tail (join to the target read, three small joins, the category lookup) per action. Estimate 2 to 6 s per action instead of 10 to 78 s. In exchange, the diff is additive lines only and the "same summary for the same pins" proof is direct.

D-05 (c) and (d) are not selected: with AQE coalescing on, the partition count is second-order, and UDF cost is unmeasured (question 12). Under P1 each UDF runs once per run.

## 4. Invariants

- I1. No persisted DataFrame has a target table (`MAP_FQ`, `INFO_FQ`, `ML_FQ`, `REV_FQ`, `MEDIA_FQ`, `AMENITY_FQ`) in its lineage if that table is written between the persist and the frame's last use. The existing `lab` persist complies (it reads `INFO_FQ` after the info commit and is released before any later write to `INFO_FQ`; none exists).
- I2. Every read of a target table stays lazy and unpersisted, so each action sees the same target state as today: pre-write before the commit, post-write after.
- I3. Commit order is map, info, multi_lang, review, media, amenity. Six `write_insert_only` calls, same arguments as today.
- I4. `legacy_upsert_sql`, `map_sync_sql`, `insert_only_sql` are byte-identical to the current version.
- I5. For the same pins and the same target state, every key present in `p10_plan_summary_before.json` has the same value, except `exec_id`, `media.candidates`, `media.cover_and_gallery_n`, and `media.soft_delete_n` on `gld`.
- I6. `info.is_active` = NOT inactive (rule §3.1); `new_inactive_n` = `old_inactive_n`.
- I7. At most one row with `is_cover = true` per `poi_id` in `media_src`; at most one row per (`media_id`, `poi_id`).
- I8. In RUN, a media key conflict raises before the map write.
- I9. Rerun with the same pins commits nothing (all stages `NOT_COMMITTED`).
- I10. Every persisted frame is in `CACHED` and released at the latest in `finally`.

## 5. State ownership

| State | Writer | After this task |
|---|---|---|
| `LEGACY_INIT` rows of the five `srv` tables, all `gld_init_*` rows | `NB_SETUP_LEGACY_GOLD_POI` | Unchanged. `is_active` and `is_recommended` are now derived from legacy data and re-asserted every RUN |
| Rows with `load_origin` NULL | Node pipeline | Never touched, except the existing media claim (`claim_null`) |
| `is_active` / `is_recommended` after the node takes over a `poi_id` | Node (constants today) | Open in D-13. Until then the first node run sets them back to `true` / partner rule. Schedules must stay paused until D-13 lands the keep-false rule |
| Map rows | This notebook | Unchanged |

Answer to `problem-analysis.md` question 14 (D-09 (b)): after the info MERGE, multi_lang reads `INFO_FQ` post-write, by design (`parents`, `node_codes`). The values multi_lang takes from the info lineage are `poi_id`, `business_sector`, `business_category`. None depends on the target: the only target-derived column in `info_src` is `destination_id` (through `prev`), which `keep_cols` preserves and multi_lang does not read. Node rows are not changed by this flow, so `node_any` and `node_codes` are equal before and after. Result: pre-write and post-write evaluation give the same multi_lang input. I1 and I2 keep this property without relying on it.

## 6. Grain and keys

Unchanged. Info: `poi_id`. Multi_lang: (`poi_id`, `lang`). Review: `review_id`. Media: (`media_id`, `poi_id`). Amenity: (`poi_id`, `amenity_group`, `amenity`, `lang`). Map: `legacy_poi_id`. Source: mapping doc §1 to §5 and the `write_insert_only` calls. Media `groupBy("poi_id", "media_id", "blob_url", "source_name")` stays, so two `blob_url` for one key still surface as a duplicate key.

## 7. Ordering

Stage order after the change: preflight, map (metrics), vi_key, destination, enriched, **media_preflight (new)**, map (write), info, multi_lang, review, media, amenity. `media_preflight` reads only pinned sources. Within the cover choice the order is deterministic (language rank, language name, `legacy_poi_id` descending); `legacy_poi_id` is unique per source row (guard `bad_key_n`).

## 8. Transaction and commit boundaries

Six independent Delta commits, one MERGE each, tagged `LEGACY_INIT:<exec_id>`. No cross-table atomicity (unchanged). `media_preflight` adds no commit. Timing code must not wrap or reorder the `try` around `spark.sql(sql)` and `_commit_lookup`.

## 9. Idempotency

Unchanged mechanism: the MERGE updates a `LEGACY_INIT` row only when a mutable column or `row_hash` differs or the row is soft-deleted. First RUN after the change updates the rows whose `is_active`, `is_recommended` or labels differ and inserts the new media keys; the second RUN with the same pins finds no difference. Cover choice and the persisted frames are deterministic, so the MERGE source is the same on rerun.

## 10. Concurrency

Unchanged. `gld`: flow lock `PL_VV_TRANS_SLV_TO_GLD_30M`, refreshed before each write. `gld_init`: no lock, single manual operator. Schedules and Copy Job stay paused. Cached executors are held until release; no other effect on other sessions.

## 11. Retry and recovery

Retry = rerun with the same `p_pin_json`. A lost executor recomputes cached blocks from lineage (reason P4 was rejected). A session restart loses all caches and nothing else.

## 12. Partial failure

| Failure point | State | Recovery |
|---|---|---|
| Before the map write (includes the media conflict guard, type guard) | Nothing written | Fix cause, PLAN again |
| After k of 6 commits | First k tables at the new state, rest at the old state; each table is self-consistent with the pins | Rerun same pins; committed tables report `NOT_COMMITTED` |
| Info committed, multi_lang failed | Info rows inactive, labels of multi_lang old | Same rerun |
| Persist or unpersist error | Raised as stage failure, or recorded in `summary["unpersist_error"]` | Rerun |
| Rollback wanted | Pre-RUN versions recorded per target | §15 |

## 13. Observability

New summary keys (additive):

- `timing`: `{"stage_s": {<stage>: s}, "merge_s": {<slot>: s}, "dup_check_s": {<slot>: s}, "total_s": s}`. The clock starts at the top of `lgpmain`. A stage visited twice (`map`) accumulates. Filled on success and on failure.
- `info.new_inactive_n`, `info.recommended_from_old_n`, `info.lost_row_inactive_n`.
- `media.non_vi_only_n` (keys with no occurrence on a vi row), `media.cover_from_non_vi_n`, `media.blob_conflict_n` (set in `media_preflight`).

Expected on dev `gld_init`, pins of PLAN 7.1: `new_inactive_n` 3768; `recommended_from_old_n` 8381 (within 2, for the two POIs without a vi row); `lost_row_inactive_n` 0; `media.candidates` 140463; `non_vi_only_n` 817; `blob_conflict_n` 0.

## 14. Security

No new access, secret or external call. Evidence stays counts only. `destination.raw_samples` in the summary can hold legacy ids: remove the list before saving a summary under `evidence/results/` if it is not empty.

## 15. Rollout, rollback, forward recovery

Rollout (the user runs Fabric; agents do not):

1. Local: edits, `pytest`, `vv.py verify`, review gate (EX-REVIEW is manual: stop and report).
2. PLAN `gld_init`, then PLAN `gld`, with `p_pin_json` = `pins` of `p10_plan_summary_before.json`, before any RUN. Compare per I5 and check §13 expectations.
3. Record `DESCRIBE HISTORY` versions of the six targets; RUN 7.1; re-run p09a and p09d.
4. Record versions; RUN 7.2; rerun 7.3.

Rollback: `RESTORE TABLE ... TO VERSION AS OF <pre-RUN version>` for all six targets of the scope together (the map has hard deletes; restoring a subset leaves parents and children at different states). On `gld`, restore only while the pipeline is paused and no node commit happened after the RUN; otherwise use forward recovery.

Forward recovery (preferred): fix the notebook and rerun with the same pins. Reverting the notebook commit and running again returns `is_active` to `true` on `LEGACY_INIT` rows (option A) and soft-deletes the 817 non-vi media keys.

## 16. Implementation plan

### 16.1 Helpers (cell `lgpmain`, next to `_commit_lookup`)

```python
def keep(df):
    """R2/I1: chỉ dùng cho DataFrame có lineage đọc nguồn pin (VERSION AS OF) hoặc DICT. Không dùng cho bảng đích."""
    df = df.persist(StorageLevel.MEMORY_AND_DISK)
    CACHED.append(df)
    return df

def release(*dfs):
    for df in dfs:
        try:
            df.unpersist()
        except Exception as exc:
            summary["unpersist_error"] = str(exc)[:200]
        if df in CACHED:
            CACHED.remove(df)

TIMING = {"stage_s": {}, "merge_s": {}, "dup_check_s": {}}
_clock = {"name": "preflight", "t": time.time(), "t0": time.time()}

def mark(name):
    now = time.time()
    prev = _clock["name"]
    TIMING["stage_s"][prev] = round(TIMING["stage_s"].get(prev, 0.0) + now - _clock["t"], 2)
    TIMING["total_s"] = round(now - _clock["t0"], 2)
    _clock.update(name=name, t=now)
```

`import time` at the top of the cell. `keep` is first called inside the `try` (stage map), after `CACHED = []`; do not move `CACHED = []`. `summary["timing"] = TIMING` when `summary` is created. Call `mark(stage)` on the line after every `stage = "..."` assignment inside the `try`, and `mark("end")` as the first statement of `except` and as the last statement of the `try` body. In `write_insert_only`: measure the duplicate check into `TIMING["dup_check_s"][slot]` and the `spark.sql(sql)` call into `TIMING["merge_s"][slot]` (set in a `finally` around the existing inner `try`, or directly after it; `_commit_lookup` stays where it is).

### 16.2 Persist points (rule: add a new line `X = keep(X)` after the existing definition; do not edit the definition line)

| Frame | After which existing line | Release |
|---|---|---|
| `pm` | `pm = old("poi_master")` | `finally` |
| `map_src` | end of the `map_src = (...)` statement | `finally` |
| `vi_key` | end of the verbatim `vi_key` block | `finally` |
| `vi_lost` | its definition | `finally` |
| `mp` | `mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")` | `finally` |
| `dest_rows` | second assignment (with `destination_id`) | `finally` |
| `ai`, `hit` | their definitions | `finally` |
| `DETAIL` | new, §16.4 | `finally` |
| `media_src` | new, §16.4 | after the media write |
| `rows` | end of `rows = pm.join(...)` | `finally` |
| `info_src` (first version, after `.dropDuplicates()`) | before `present_counts(info_src, INFO_FQ, ...)` | `finally` |
| `info_src` (after `info_src = info_src.join(master_one, "poi_id", "left")`) | before `prev = spark.table(INFO_FQ)...` | `finally` |
| `raw_rating`, `review_cnt` | their definitions | `finally` |
| `joined`, `ml_src` (after `ml_src = picked.dropDuplicates()`), `enr_one`, `rs_one`, `old_cat` (after `.drop("_old_n")`) | their definitions | with `lab.unpersist()` after the multi_lang write |
| `rev`, `rev_src` | their definitions | after the review write |
| `enums`, `am_src` | their definitions | `finally` |

Forbidden as `keep` arguments (I1): `stored`, `compared`, `info_existing`, `info_new`, `info_t`, `node_any`, `parents`, `prev`, `kept`, any `info_src` assigned after `prev`, `cat_hit`, `info_out`, `node_codes`, `codes`, `ml_existing`, `ml_new`, anything built from `spark.table(`.

`old("poi_master")` is still called separately for `map_src` and `arrived` (required separate lineage, `test_d12_map_src_has_own_lineage`). Spark may serve them from the `pm` cache by plan equality; nothing depends on that.

The multi_lang stage must still contain exactly one literal `.persist(` (the `lab` line). `keep(` is the only form allowed for the new frames there.

### 16.3 R1, U6 (stage info)

- Setup, next to the `destination_ids` type check: raise when `dict(pm_pin.dtypes)` does not give `boolean` for `is_active` or `is_recommended`.
- In the first `info_src` select: `F.lit(True).alias("is_active")` becomes `(F.col("_inactive") == F.lit(0)).alias("is_active")`. `_inactive` stays for the metric and is still dropped before `to_target`.
- `summary["info"]["new_inactive_n"] = info_src.where("NOT is_active").count()` next to `old_inactive_n`.
- Stage vi_key: `lost_row_inactive_n` = count of `pm` rows joined (left semi, on `pm.poi_id = vi_lost.legacy_poi_id`) with `is_active = false`; store it and write it into `summary["info"]` when that dict is created.
- Before the rating join: `summary["info"]["recommended_from_old_n"] = info_src.where("is_recommended IS NOT NULL").count()`.
- `.withColumn("is_recommended", is_p)` becomes `.withColumn("is_recommended", F.coalesce(F.col("is_recommended"), is_p))`.
- `detail = old("poi_detail").select(...)` becomes `detail = DETAIL.select(...)` with the same column list. `det` stays an inner join to `vi_key` and still feeds `cover_id` and `cover_blob_url`.

### 16.4 Media block (U1, D-08)

`lgppure`: add `MEDIA_LANG_ORDER = ("vi", "en", "ko")`.

`lgpmain`, between the end of stage `enriched` and the second `stage = "map"`:

```python
    stage = "media_preflight"
    mark(stage)
    DETAIL = keep(old("poi_detail").select(
        "poi_id", "poi_address_json", "poi_contact_json", "poi_content_json",
        "poi_opening_hours_json", "poi_media_json", "amenities_json"))
    media_schema = "STRUCT<cover:STRUCT<media_id:STRING,blob_url:STRING>,gallery:ARRAY<STRUCT<media_id:STRING,blob_url:STRING>>>"
    lang_rank = F.coalesce(*[F.when(F.col("lang") == F.lit(l), F.lit(i)) for i, l in enumerate(MEDIA_LANG_ORDER)],
                           F.lit(len(MEDIA_LANG_ORDER)))
    parsed = (DETAIL.select(F.col("poi_id").alias("legacy_poi_id"), "poi_media_json")
              .join(mp.select("legacy_poi_id", "poi_id", "lang", "source_name"), "legacy_poi_id", "inner")
              .select("poi_id", "legacy_poi_id", "lang", "source_name",
                      F.from_json("poi_media_json", media_schema).alias("parsed")))
    cover_order = Window.partitionBy("poi_id").orderBy(lang_rank, F.col("lang"), F.col("legacy_poi_id").desc())
    cover_all = (parsed.select("poi_id", "legacy_poi_id", "lang", "source_name",
                               F.col("parsed.cover.media_id").alias("media_id"),
                               F.col("parsed.cover.blob_url").alias("blob_url"))
                 .where("media_id IS NOT NULL")
                 .withColumn("is_cover", F.row_number().over(cover_order) == F.lit(1)))
    cover = cover_all.where("is_cover")
    gallery = (parsed.select("poi_id", "lang", "source_name", F.explode_outer("parsed.gallery").alias("g"))
               .select("poi_id", "lang", "source_name", F.col("g.media_id").alias("media_id"),
                       F.col("g.blob_url").alias("blob_url"), F.lit(False).alias("is_cover"))
               .where("media_id IS NOT NULL"))
    media_src = keep(cover_all.drop("legacy_poi_id").unionByName(gallery)
                     .groupBy("poi_id", "media_id", "blob_url", "source_name")
                     .agg(F.max(F.col("is_cover").cast("int")).cast("boolean").alias("is_cover"),
                          F.lit(True).alias("is_active"),
                          F.max(F.when(F.col("lang") == F.lit("vi"), 1).otherwise(0)).alias("_vi")))
    blob_conflict_n = media_src.groupBy("poi_id", "media_id").count().where("count > 1").count()
    if p_mode == "RUN" and blob_conflict_n:
        raise RuntimeError(f"media guard: blob_conflict_n={blob_conflict_n}: dừng trước mọi ghi")
```

Stage media: delete the old `parsed`, `cover`, `gallery`, `media_src` definitions. Keep `media_df = to_target(media_src, MEDIA_FQ, batch_ts)` (`to_target` selects target columns, so `_vi` is not written), the three existing summary keys with their current expressions, `stale_count`, and the write call unchanged. Add `"blob_conflict_n": blob_conflict_n`, `"non_vi_only_n": media_src.where("_vi = 0").count()`, `"cover_from_non_vi_n": cover.where("lang <> 'vi'").count()`. After the write branch: `release(media_src)`.

Stage amenity: `old("poi_detail")` in `amenity_base` becomes `DETAIL`. Amenity stays vi-only (U4).

### 16.5 Docs

`mapping_legacy_gold_to_gld_srv.md`: row 24 (old flag of the `vi_key` row, NULL then partner rule); row 26 (false when any mapped legacy row is inactive, NULL is active, losers do not vote, re-asserted every RUN, node part pending D-13); §4 header paragraph and table (`slv_ref_dictionary_amenities`, `deleted_at IS NULL`, `is_category = false`, key (`poi_id`, `amenity_group`, `amenity`, `lang`), per the code); §5 (all languages, cover order, conflict stops before any write, `info.cover_id` still from the vi row); "Cột gold cũ không có dòng" list: remove `is_active`, `is_recommended` from the `poi_master` list. `mapping_gld_srv_poi_info.md` §1.1: one bullet for `LEGACY_INIT` rows (`is_active`, `is_recommended` from legacy; node still writes constants until D-13). No change needed in `mapping_gld_srv_poi_multi_lang.md` and `mapping_gld_srv_poi_amenity.md` unless Main finds text that contradicts the code.

### 16.6 Tests

Existing tests keep passing unchanged, except two literal-shape updates: `test_init_rating_review_recommended` (new `is_recommended` line) and any assertion on `old("poi_detail").select(` or on the old media `parsed = det.select(` if one exists. A changed assertion must be replaced by one at least as strict. If any other existing test fails, stop and report instead of editing it.

New tests are listed in the brief. All are text or pure-function checks (no Spark).

### 16.7 Phase 2 (only if D-07 is missed after phase 1; each item is a user stop)

1. Fold counts taken on the same DataFrame object into one aggregate.
2. Memoize `table_columns` and `_history_version` inside the notebook (setup is 59 s and 120 s).
3. Persist `ids` in the source-priority loop.
4. Native replacement of `destination_ids_shape` only.
5. Lower `spark.sql.shuffle.partitions`.

If the MERGE time itself (now visible in `timing.merge_s`) exceeds the budget, no item above helps; report to the user.

## 17. Verification

Local:

- `python -m pytest tests/test_legacy_gold_poi_init_contract.py tests/test_gld_init_legacy_poi_sandbox_contract.py -q`
- `python scripts/vv.py verify 20261211-legacy-gold-init-reconcile`

Runtime (user), in order:

| Step | Check | Stop when |
|---|---|---|
| PLAN `gld_init`, pins of the before file | I5 on every key of `p10_plan_summary_before.json` `gld_init`; §13 expected values; `timing` present | Any unexplained difference |
| PLAN `gld`, pins of the before file | I5; `blob_conflict_n` = 0; `lost_row_inactive_n`; `media.soft_delete_n` explained (was 226; question 8); `timing.total_s` | Conflict > 0, loser inactive > 0, soft delete unexplained |
| Timing projection | PLAN `total_s` leaves room for six MERGEs within 360 s / 900 s | Projection misses: phase 2 decision |
| RUN 7.1 | SUCCESS; `timing.total_s` ≤ 360; p09a `is_active.different` = 0, `new_inactive_n` = 3768, `is_recommended.different` = 0; p09d `lost_only_on_non_vi_rows` = 0 and `lost_poi_without_vi_row` = 0 | Any miss |
| RUN 7.2 | SUCCESS; `timing.total_s` ≤ 900; every `dup_key_n` = 0 | Any miss |
| Rerun 7.3 | All six `commit` = `NOT_COMMITTED` | Any commit |

p09a and p09d compare against `gld_init`; after U6 the p09a bucket `old_null_new_value` stays 18418 by design.

Open items carried to the result note for D-13: node keep-false rule before schedules resume; number of inactive legacy POIs already owned by the node on `gld` (question 1); manual flag edits on `LEGACY_INIT` rows are not durable (option A).
