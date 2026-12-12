# Review round 1: 20261211-legacy-gold-init-reconcile

## Model and reviewer manifest

EX-REVIEW: `claude-fable-5-2`, `medium`, Claude Code, run manually under the `run_review` contract (read-only tools, repository unchanged before/after). Not through `run-gate`.

- `state-correctness-reviewer`: FIX_REQUIRED (113 s)
- `spark-runtime-reviewer`: FIX_REQUIRED (95 s)
- `sql-data-reviewer`: EVIDENCE_REQUIRED (122 s)
- `risk-gate`: FIX_REQUIRED (84 s)

Gate verdict: `FIX_REQUIRED`

# risk-gate

VERDICT: FIX_REQUIRED

Two P1 are open, both with local fixes and no user decision needed. No P0: neither can damage target data before the fix, because GATE-001 stops every run before the first write. All checks were static; nothing has run on Spark.

| ID | Sev | Evidence | Affected systems | Required resolution |
|---|---|---|---|---|
| GATE-001 | P1 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cell `lgpmain`: `def keep(df):` (line 540) is rebound by `keep = ids.join(LOSE[ws]...)` (line 679) | Legacy init notebook, both scopes, PLAN and RUN | Rename the loop variable; add a name-binding test |
| GATE-002 | P1 | Same cell, stage `media_preflight`: `cover_order = Window.partitionBy("poi_id").orderBy(lang_rank, F.col("lang"), F.col("legacy_poi_id").desc())` (about line 846) | `gld*_srv_poi_media_gallery`, rerun 7.3, PLAN comparison, later PostgreSQL sync and API cover | Make the order total; report duplicates as a metric |

**GATE-001 (P1) — helper `keep` is overwritten by a DataFrame; no PLAN or RUN can complete**

- **Verified in source:** the `def` at line 540 is module level. The module-level loop `for ws in SOURCES:` (line 669) assigns `keep = ids.join(...)` at line 679 and uses it at 680 and 684. The loop runs after the `def` and before the `try`.
- **Confirms:** STATE-001 and SPARK-001; the two specialists agree.
- **Failure timeline:**
  1. Setup runs the source-priority loop at least once, so the global `keep` becomes a DataFrame.
  2. In `gld` RUN the flow lock is acquired.
  3. Stage `map` calls `pm = keep(pm)` and raises `TypeError: 'DataFrame' object is not callable`.
  4. `except` sets FAILED and `finally` releases the lock. Nothing is written.
- **Impact:** every PLAN and RUN in `gld_init` and `gld` fails, so the evidence gates in steps 6 to 10 cannot be run.
- **Why tests passed:** the contract tests are text checks, so a green pytest does not show the cell executes.
- **Fix:**
  - Rename the loop variable on lines 679, 680 and 684 (for example `win_ids`). No test references the old literal `keep = ids`, so the rename breaks nothing.
  - Add a contract test that parses `lgpmain` with `ast` and asserts `keep`, `release`, `mark`, `TIMING` and `_clock` are bound only once, by their definition (no assignment, loop target or `with`/`except` alias).

**GATE-002 (P1) — cover choice is not a total order; the determinism claim rests on the wrong guard**

- **Disagreement resolved:** architecture §7 says the order is deterministic because `legacy_poi_id` is unique under guard `bad_key_n`. That guard checks `map_src`, built from `poi_master`. The window rows come from `poi_detail`, and no uniqueness guard on `poi_detail.poi_id` exists in the notebook. SQL-001 rated this P1 and SPARK-002 rated it P2; I keep P1 because invariants I7 and I9 depend on an unproven fact.
- **Partial cover from existing code:** `det_one` joins only `vi_key` rows into info, so differing duplicates on vi detail rows would surface as an info duplicate key. Duplicates on en/ko detail rows are not guarded anywhere, and those are the rows this change newly reads.
- **Failure timeline:**
  1. `poi_detail` at the pin has two rows for one legacy `poi_id` with different `cover.media_id` A and B.
  2. Both tie on (`lang_rank`, `lang`, `legacy_poi_id`); `row_number()` picks one arbitrarily.
  3. RUN 7.2 commits A as cover.
  4. Rerun 7.3, or a retry after a lost executor recomputes the cached block, picks B.
  5. The MERGE guard on `is_cover` fires, so the media table commits instead of `NOT_COMMITTED`, and the cover flips on `LEGACY_INIT` rows.
  6. After schedules resume, the flip reaches PostgreSQL sync and the API.
- **Fix:**
  - Append `F.col("media_id")` and `F.col("blob_url")` to `cover_order`. Rows that still tie are then identical in every output column, so the result is deterministic on any pin.
  - Update the literal in `test_u1_media_all_langs_cover_order`.
  - Record the correction to architecture §7 and §16.4 through the decision log.
  - Add a PLAN metric for duplicate `poi_detail.poi_id` among mapped rows (for example `media.detail_dup_id_n`) so the PLAN `gld` gate shows it.
  - A probe alone is not sufficient, because it holds only for the probed pin.

**P2/P3 (one line each)**

- GATE-003 (P2): `tests/test_enr_poi_contract.py::test_enr_sql_merge_target_keys` was edited (adds `Optional` to the exec namespace), which is outside the edit list and against the architecture rule that any other failing existing test is a stop; report why it failed (it looks like drift from another task in `NB_LIB_TRANSFORM_SLV_GLD`) and record it, or move it out of this diff.
- GATE-004 (P2, from SPARK-003): about 18 frames, including full-width `pm` and six-JSON-column `DETAIL`, stay persisted across all six MERGEs; check storage and spill at the PLAN timing gate, and narrow columns or release earlier if it spills.
- GATE-005 (P2): the new all-language media read makes `blob_conflict_n` more likely, since a NULL vs set `blob_url` or a differing `source_name` counts as a conflict and stops RUN (SQL-002/003); prd is unmeasured, so PLAN `gld` must show 0 or go to the user as architecture step 7 already says.
- GATE-006 (P3): on `gld` RUN the lock is first refreshed at the map write, after the new `media_preflight` and first cache materialisation, and PLAN takes no lock so it will not show a lock expiry; compare PLAN `stage_s` up to `media_preflight` with `LOCK_TIMEOUT_DEFAULT_MIN`.
- GATE-007 (P3): `mark(name)` is placed before `stage = ...`, whereas architecture §16.1 puts it after; there is no behaviour impact and the test locks the implemented order.
- GATE-008 (P3, from SPARK-004): `parsed`, `cover` and `gallery` are not persisted and are recomputed for two media metrics.

**Residual risks (accepted in D-08/D-10 or handed to D-13; not findings)**

- The node resets `is_active` and `is_recommended` when it overwrites a `poi_id`, so schedules and the Copy Job must stay paused until D-13 lands.
- Manual flag edits on `LEGACY_INIT` rows are reset by every legacy RUN.
- POIs counted in `cover_from_non_vi_n` have a media cover while `info.cover_id` is NULL.
- A legacy non-vi cover can coexist with a node-owned cover row for the same `poi_id` in the gallery table; D-13 should confirm how the serving API handles two cover rows.
- There is no cross-table atomicity across the six commits (unchanged); recovery is a rerun with the same pins, which depends on GATE-002 being fixed.

**Conditions to pass**

1. GATE-001 is fixed and the name-binding test is added and passing.
2. GATE-002 is fixed with a total `cover_order`, the test literal updated, and the architecture correction recorded.
3. GATE-003 is explained and recorded, or removed from this diff.
4. Both contract test files and `python scripts/vv.py verify 20261211-legacy-gold-init-reconcile` pass, with output attached.
5. A re-review round confirms no new P0/P1.

Runtime evidence (PLAN `gld_init`, PLAN `gld`, timing, RUN 7.1/7.2, rerun 7.3 all `NOT_COMMITTED`) stays a later gate and is not approved here.

# state-correctness-reviewer

VERDICT: FIX_REQUIRED

One P1, no P0. P2/P3 count: 0.

| ID | Sev | Evidence | Violated invariant | Failure scenario | Fix direction |
|---|---|---|---|---|---|
| STATE-001 | P1 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`, cell `lgpmain`: `def keep(df):` (file line 540) is rebound by the existing module-level loop `for ws in SOURCES:` → `keep = ids.join(LOSE[ws]...)` (line 679, also used at 680 and 684). First call is `pm = keep(pm)` (line 733). | Architecture I10 and persist rule §16.2 (every pinned frame goes through the `keep` helper), and the run must reach its six commits (I3). | Fact, from Python name binding, not data-dependent. The setup loop always runs at least once and executes after the `def`, so the global `keep` is a DataFrame when the `try` starts. PLAN and RUN both fail at stage `map` with `TypeError: 'DataFrame' object is not callable` on line 733. In `gld` RUN the flow lock is already acquired; `except` sets FAILED and `finally` releases it. Nothing is written, so no target state is damaged, but no PLAN or RUN can complete, including the PLAN comparison gate. The contract tests are text checks and do not catch it. | Remove the name collision. Lowest-risk option: rename the loop variable on lines 679, 680 and 684 (for example `win_ids`), which leaves the `X = keep(X)` pattern that `test_r2_keep_only_pinned_frames` asserts. Add a contract test that `lgpmain` has no assignment `keep = ` (and likewise for `release`, `mark`) outside the `def`. |

Checked with no P0/P1 found (all by reading code; nothing has run on Spark):

- **Persist vs target reads (I1, I2):** every `keep(...)` argument has only pinned sources or `DICT` in its lineage. The second `info_src` keep (line 979) sits before `prev = spark.table(INFO_FQ)`. All target reads (`stored`, `info_existing`, `info_t`, `prev`, `node_codes`, `ml_existing`, `stale_count`, `present_counts`, the `REV_FQ` read) stay lazy.
- **Commit order and boundaries (I3, I4):** six `write_insert_only` calls in order map, info, multi_lang, review, media, amenity with unchanged arguments. The timing lines do not change the order of `spark.sql` → `_commit_lookup` → cleanup → re-raise, so a MERGE error still gets its commit lookup.
- **Media guard (I8):** `blob_conflict_n` is computed and raised in RUN before `write_insert_only(MAP_FQ`. A key with differing `blob_url` (including NULL vs non-NULL) or differing `source_name` lands in that count, so it stops with nothing written.
- **Idempotent rerun (I9):** `is_active` and `is_recommended` are deterministic functions of pinned rows. The cover choice is a total order because `legacy_poi_id` is unique (`bad_key_n` guard). Both flags are in the MERGE change guard and not in `keep_cols`, so the first RUN updates and a same-pin rerun finds no difference.
- **Partial failure:** a crash after k of 6 commits leaves each table consistent with the pins; rerun converges. The `release` calls come after the last consumer of each frame; `finally` still unpersists `CACHED` before releasing the lock.
- **Cross-writer divergence:** the node resets both flags when it overwrites a `poi_id`. This is the limitation already accepted in D-10 and handed to D-13, with schedules paused, so it is not raised as a finding.

# spark-runtime-reviewer

VERDICT: FIX_REQUIRED

One P1, two P2, one P3. Review was static (Read/Grep only); nothing was run on Spark.

| ID | Sev | Evidence | Runtime failure | Fix direction |
|---|---|---|---|---|
| SPARK-001 | P1 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cell `lgpmain`: `def keep(df):` at file line 541 (module level); `keep = ids.join(LOSE[ws]...)` at file line 679 inside the module-level `for ws in SOURCES:` loop; first call `pm = keep(pm)` in stage `map` | The source-priority loop runs after the helper is defined and rebinds the global name `keep` to a DataFrame. Every PLAN and RUN, in both `gld_init` and `gld`, then fails at `pm = keep(pm)` with `TypeError: 'DataFrame' object is not callable`. It fails before any write, so no data is damaged, but the notebook cannot complete and the PLAN comparison gate (steps 6-7) cannot be run. In RUN `gld` the flow lock is acquired first and released in `finally`. The contract tests are text-only and do not catch this. | Rename one side. Least-risk option that keeps the architecture's `keep(` contract and tests: rename the loop variable at lines 679, 680 and 684 (e.g. `win_ids`). Add a test asserting that no `keep = ` assignment exists in `lgpmain`; the same check for `release`, `mark`, `TIMING` currently finds none. |

P2/P3 (one line each):
- SPARK-002 (P2): `cover_order` ends at `legacy_poi_id desc`; I found no uniqueness guard on `poi_detail.poi_id`, so two detail rows for one legacy id with different covers would tie in `row_number` and could break rerun `NOT_COMMITTED` — add `media_id` as the last sort key or run a bounded DEV probe for duplicate `poi_detail.poi_id` at the pins.
- SPARK-003 (P2): about 18 frames, including full-width `pm` (all `poi_master` columns) and `DETAIL` (six JSON columns), stay persisted until `finally`, across all six MERGEs on F16 — select only the needed columns before `keep`, or release `rows`, `hit`, `dest_rows`, `raw_rating`, `review_cnt` after the info stage; check storage and spill at the PLAN timing gate.
- SPARK-004 (P3): `parsed`, `cover` and `gallery` are not persisted, so `from_json`, the window and the explode re-run for `cover_and_gallery_n` and `cover_from_non_vi_n` in stage `media`.

Checked with no finding:
- No kept frame has a target table in its lineage; the last `info_src` keep sits before `prev = spark.table(INFO_FQ)`.
- `release` removes frames from `CACHED` by identity, and `finally` still unpersists `CACHED` before the lock release.
- `mark("end")` runs on both the success and failure paths, so `timing` is in the summary either way.
- The timing lines in `write_insert_only` do not reorder the MERGE, `_commit_lookup` or cleanup.
- The `blob_conflict_n` guard raises before the map write.
- The boolean type guard on `pm_pin` reads schema only and triggers no Spark action.

# sql-data-reviewer

VERDICT: EVIDENCE_REQUIRED

One P1 is open: the new cover window is only deterministic if `poi_detail` has one row per `poi_id`, and nothing proves or guards that. No P0. Two P3 counted, not written up in full.

| ID | Sev | File / anchor | Violated invariant | Counterexample | Fix direction |
|---|---|---|---|---|---|
| SQL-001 | P1 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`, cell `lgpmain`, stage `media_preflight`: `cover_order = Window.partitionBy("poi_id").orderBy(lang_rank, F.col("lang"), F.col("legacy_poi_id").desc())` and `.withColumn("is_cover", F.row_number().over(cover_order) == F.lit(1))` (about line 846 onward) | Deterministic window ordering; architecture I7 (one cover per POI, stable) and I9 (rerun with same pins commits nothing) | See below | See below |

**SQL-001 detail**

- **Why it is unproven:** the window runs over `DETAIL` (from `old("poi_detail")`) joined to `mp`, so its rows are `poi_detail` rows. Architecture §7 justifies determinism with "`legacy_poi_id` is unique per source row (guard `bad_key_n`)", but `bad_key_n` checks `map_src`, which is built from `poi_master`. There is no uniqueness check on `poi_detail.poi_id` anywhere in the notebook. The existing `det_one = det_rows.dropDuplicates()` in stage info suggests duplicates were anticipated.
- **Counterexample:** `poi_detail` at the pin holds two rows for one legacy `poi_id` (lang vi) with `cover.media_id` = A and B. Both rows tie on (`lang_rank`, `lang`, `legacy_poi_id`), so `row_number()` picks A or B arbitrarily.
  - Run 1 writes A `is_cover = true`, B `false`; run 2 with the same pins may flip them.
  - The flip changes `is_cover` and `row_hash` on two `LEGACY_INIT` rows, so the MERGE guard `NOT (t.is_cover <=> s.is_cover)` fires and rerun 7.3 commits instead of `NOT_COMMITTED`.
  - The PLAN comparison for I5 is also unstable.
  - The old code was deterministic in this case: both rows got `is_cover = true`.
  - Identical duplicate rows are harmless, because `groupBy` with `max(is_cover)` collapses them.
- **Minimal read-only probe:** run once per source workspace in `SOURCES`, at the pinned `poi_detail` version (dev pin 799; the prd_batch pin from the PLAN `pins`):
  `SELECT count(*) AS dup_ids FROM (SELECT poi_id FROM <ws>.lh_vv_gold.dbo.poi_detail VERSION AS OF <pin> GROUP BY poi_id HAVING count(*) > 1)`
  - Pass: `dup_ids = 0` in every source.
  - If it is above 0, run the narrower check: among those ids, count ids with `count(DISTINCT get_json_object(poi_media_json, '$.cover.media_id')) > 1`. Pass: 0.
- **Fix direction (either one removes the data dependence):**
  - (a) Make the order total by appending `F.col("media_id")` and `F.col("blob_url")` to `cover_order`, and update the literal in `test_u1_media_all_langs_cover_order` and architecture §16.4.
  - (b) Add a fail-fast guard in `media_preflight` beside `blob_conflict_n`: `DETAIL.groupBy("poi_id").count().where("count > 1").count()`, raising in RUN and reported in PLAN.
  - I prefer (a) with (b) reported as a metric, because (a) holds on future pins and (b) alone only holds for the pin that was probed.

**P2/P3 (one line each)**

- SQL-002 (P3): `media_src` now groups by `source_name` across all languages, so a key that differs only by `source_name` is counted in `blob_conflict_n` and reported as a blob conflict.
- SQL-003 (P3): a `blob_url` that is NULL in one language and set in another for the same (`poi_id`, `media_id`) counts as a conflict and stops RUN; this follows the "no max" rule but is more likely with all-language input, so check `blob_conflict_n` at PLAN `gld`.

**Checked and clean at statement level**

- **R1 `is_active`:** `_inactive` is aggregated per new `poi_id`, so it adds no grain change to `info_src`. NULL counts as active, the boolean dtype guard precedes `EXEC`, and `is_active` is outside `keep_cols`, so the MERGE guard propagates `false`.
- **U6 `is_recommended`:** `master_one` is one row per `_new` through `vi_key`, and `coalesce(old, is_p)` is never NULL.
- **Media target columns:** `_vi` and `lang` do not reach the target, because `to_target` projects target columns only.
- **Cover count:** at most one `is_cover = true` group per POI holds, given SQL-001.
- **Cover consistency:** `info.cover_id` and the media cover agree whenever the vi row has a cover, because `mp` keeps only the winning vi row.
- **MERGE builders:** unchanged; match keys are complete for all six writes.
- **Conflict guard:** the RUN raise on `blob_conflict_n` precedes the map write.
