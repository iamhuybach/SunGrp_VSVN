RESULT: PASS

## Main brief

### Decision
Grain, keys, and DDL do not change. Move the `vi_key` block as-is to a new `stage = "vi_key"` before `destination`. Then filter the losing vi legacy rows out of `mp` once (D-03). Remove every `single_payload` and every `USER_DECISION` stop, and apply D-04, D-05, D-07, D-10, D-13, and D-14 with `dropDuplicates`, `rank`, or `groupBy`. No new tie-breakers.
Payload differences with no ledger rule fail closed through the existing duplicate-key guard, and each target reports `dup_key_n` in PLAN. Edit `lgppure` and `lgpmain` first, then mirror them into `gilpure` and `gilmain` (lockstep tests).

### Invariants Main must preserve
- The `vi_key` lines from `vi_rows = (` through `.select("poi_id", "_new", "source_name"))` are byte-identical to today. The only change: `summary["info"]["vi_key_collision_n"] = …` becomes `vi_collision_n = …`.
- `mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")` comes before `stage = "destination"`. The map write still uses `map_src`.
- No `single_payload` or `USER_DECISION` remains in any of the four cells. No `F.size(...) == 1` keep or drop remains, except the amenity `_labels_n` (D-14).
- Every `write_insert_only` PK tuple is unchanged.
- Info takes CMP, `poi_name`, `district`, and `destination_id` from the vi row (the `vi_key` winner). A `poi_id` with no vi row uses its non-vi rows, collapsed (A-1).
- A `destination_ids` shape outside `DEST_ACCEPT` is stored as the raw string, with no stop.
- Review: `rank()` over `rating_count desc_nulls_last, rating_overall desc_nulls_last`, keep rank 1.
- Media: groupBy (`poi_id`, `media_id`, `blob_url`, `source_name`) with `max(is_cover)`. No `max` on `blob_url` or `source_name`.
- `gilpure == lgppure`. The marker lines of `gilmain` equal those of `lgpmain`.
- Every target summary has `dup_key_n`.

### Edit list
| # | file | anchor | change | done-when |
|---|---|---|---|---|
| 1 | notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb | `lgppure` `def single_payload` | delete the function | no `single_payload` in the cell |
| 2 | same | `lgppure` `destination_ids_shape` docstring | new docstring (doc §9 C9) | docstring says the raw string is stored (D-05) |
| 3 | notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb | `gilpure` | copy `lgppure` exactly | `test_map_logic_cells_verbatim` passes |
| 4 | NB_SETUP_LEGACY_GOLD_POI | `lgpmain` after `map_rows = stored.unionByName(...)` | insert C1 `stage = "vi_key"`; delete the old `mp=`/`vi_rows`…`vi_key` lines in info | block is before `stage = "destination"` |
| 5 | same | `lgpmain` `stage = "destination"` | replace with C2 | no raise; `dest_one` keyed by `legacy_poi_id` |
| 6 | same | `lgpmain` `stage = "enriched"` | C8: delete `e["decision"]` and the RUN raise | metrics kept |
| 7 | same | `lgpmain` `stage = "info"` | C3a–C3h | `rows`/`agg`/`info_src` as in C3; det/master/enr/rating use `.dropDuplicates()`; `dup_key_n` set |
| 8 | same | `lgpmain` `stage = "multi_lang"` | C4 | `ml_src = picked.dropDuplicates()`; NULL-on-many removed |
| 9 | same | `lgpmain` `stage = "review"` | C5 | rank pick; `picked_n`, `dup_key_n`, `lost_present_n` |
| 10 | same | `lgpmain` `stage = "media"` | C6 | groupBy 4 columns; `cover_and_gallery_n` |
| 11 | same | `lgpmain` `stage = "amenity"` | C7 | `_labels_n` window over the full PK; write tuple literal unchanged |
| 12 | NB_SETUP_GLD_INIT_LEGACY_POI | `gilmain` same stages as 4–11 | same text; keep sandbox-only lines (write guard, messages) | marker-line test passes |
| 13 | docs/context/mapping_legacy_gold_to_gld_srv.md | §1 line 18, rows 4–7/22/23/25/29–31; §2 line 66, rows 3/10–12; §3 line 90; §4 line 114; §5 line 135, rows 9/11 | text from doc §21 | the doc describes the new `lgpmain` |
| 14 | tests/test_legacy_gold_poi_init_contract.py | tests listed in doc §23 | modify 6, add 9 | pytest passes |
| 15 | tests/test_gld_init_legacy_poi_sandbox_contract.py | new `test_sandbox_vi_key_block_and_no_conflict_branches` | same asserts on `gilmain`/`gilpure` | pytest passes |

### Order and stop points
1. Record A-1 (no-vi info rows: non-vi rows collapsed; a remaining difference hits the duplicate guard) and A-2 (stale loser reviews are reported, not deleted) in decision.md `## Giả định còn lại`. If the user objects → **stop, user decision**.
2. Rows 1–3.
3. Rows 4–11, then row 12.
4. Rows 14–15. Run pytest. On failure, fix and rerun; do not move on.
5. Row 13.
6. Write `runtime-runbook.md` from doc §19 and the §17 expected values.
7. Reviews: sql-data, spark-runtime, state-correctness. Then the risk gate.
8. The operator runs the sandbox PLAN at the evidence pins.
   - **Stop R1 (evidence):** every `dup_key_n` = 0 and the §17 expected values match.
   - If `info.no_vi_n > 0` and `info.dup_key_n > 0` → **user decision**; no RUN.
9. Sandbox RUN, then rerun. **Stop R2 (evidence):** no `UNKNOWN` commits; the rerun has `inserted = 0`.
10. `NB_SETUP_LEGACY_GOLD_POI` PLAN, RUN, rerun, with the same stops. **Stop R3 (user decision):** if `review.lost_present_n > 0`, the user decides on cleanup in a separate task.

### Tests and verification
- `python -m pytest tests/test_legacy_gold_poi_init_contract.py tests/test_gld_init_legacy_poi_sandbox_contract.py tests/test_srv_poi_serving_contract.py -q`
- Modified: `test_init_target_workspace_param`, `test_init_destination_full_array_before_writes`, `test_init_ml_poi_name_per_lang`, `test_init_enriched_gate_before_writes` → `test_init_enriched_metrics_no_stop`, `test_init_ml_story_tips_per_lang`, `test_init_ml_review_summary`.
- Added (legacy file): `test_init_vi_key_block_verbatim`, `test_init_vi_key_losers_left_out`, `test_init_no_conflict_branches`, `test_init_info_from_vi_key_row`, `test_init_review_pick_d13`, `test_init_media_one_row_is_cover`, `test_init_amenity_label_drop_full_key`, `test_init_dup_key_reported_every_target`.
- Added (sandbox file): `test_sandbox_vi_key_block_and_no_conflict_branches`.
- Unchanged and must still pass: `test_map_logic_cells_verbatim`, `test_map_rerun_skips_unchanged_serving_rows`, `test_init_keys_match_map_writes`, `test_init_rating_review_recommended`, `test_init_old_tables_allowlist`.
- Runtime expectations at pins 1597/799/837/145/134/2709:
  - `review.candidates` 358565, `review.picked_n` 565
  - `media.candidates` 139646, `media.cover_and_gallery_n` 26278
  - `amenity.label_drop_n` 127, `amenity.candidates` 33987
  - `multi_lang.candidates` ≤ 70332
  - all `dup_key_n` 0

### Read only if needed
- §9 Code C1–C9 → rows 1–12
- §3 Inputs and accepted deviations (A-1, A-2) → order step 1, row 7
- §4 Invariants, §7 Alternatives → rows 7–11
- §10 Ordering, §11 Transaction, §15 Partial failure, §16 Residual fail-closed guards → rows 4–12, stops R1–R3
- §12 Idempotency, §13 Concurrency, §14 Retry → runbook (step 6)
- §17 Observability → rows 5–11 summary keys, runbook expectations
- §19 Rollout, §20 Rollback → steps 6–10
- §21 Mapping doc changes → row 13
- §23 Verification → rows 14–15

# Architecture: 20261203-legacy-init-keep-only-old-poi-collision

## 1. Scope

- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cells `lgppure`, `lgpmain`; `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` cells `gilpure`, `gilmain`. The same logical change in both. `gilpure` stays byte-identical to `lgppure`. The marker lines of `gilmain` stay equal to those of `lgpmain` (`test_map_logic_cells_verbatim`).
- `docs/context/mapping_legacy_gold_to_gld_srv.md`: only the lines named in §21.
- `tests/test_legacy_gold_poi_init_contract.py`, `tests/test_gld_init_legacy_poi_sandbox_contract.py`.
- Grain and keys: none change. `model-design.md` `## Outcome` in `## Scope`, plus `## Entities and grain` and `## Keys`. No DDL file enters scope.

## 2. Non-goals

- Changing the `vi_key` window, sort columns, or `row_number = 1`, or turning the collision into a stop (D-01).
- Changing the legacy gold sources, pins handling, `ref_dictionary_amenities`, target tables, or `write_insert_only` / `legacy_upsert_sql` / `insert_only_sql`.
- Deleting rows already written by earlier runs. §15 reports them but does not remove them.
- Adding a selection rule for a column the ledger does not cover (`model-design.md` `## Conflicts and questions` item 5). Those cases fail closed (§16).
- Artifacts of task `20261202-gld-init-legacy-poi-sandbox`. Running either notebook on Fabric DEV (operator only).

## 3. Inputs and accepted deviations

- Ledger rows D-01 to D-14 are binding. Evidence: `evidence/results/p_legacy_init_same_key_payload.txt` (D-08) and `..._diff.txt` (D-09). The probe applied the same D-03 filter (`kept` = map minus `vi_key` losers), so its counts predict this design at the same pins.
- `model-design.md` open items:
  - Item 1, gold reads gold: accepted deviation, unchanged.
  - Item 2, info `rating_count` / `review_count`: decision.md `## Giả định còn lại` says the doc follows the code. §21 does that.
  - Item 3, review: follow D-13.
  - Item 4, media: follow D-10.
  - Item 5, columns with no rule: fail closed with the existing duplicate-key guard. decision.md `## Giả định còn lại` last bullet already accepts this.
- New design assumption A-1 (Main records it in decision.md `## Giả định còn lại` before editing):
  - A new `poi_id` with no `lang = vi` map row has no `vi_key` row, so D-04 cannot apply.
  - Its info row comes from its non-vi rows, as today, with `poi_name`/`district` NULL. Identical rows collapse to one.
  - If the rows still differ, there is no rule. The info frame then holds two rows for the key, PLAN reports `info.dup_key_n > 0`, and RUN stops in `write_insert_only` before MERGE.
  - This is not measured at the evidence pins. An older pin (task 20261120 run summary) had `no_vi_n = 0`. Runtime stop R1 checks it.
- New design assumption A-2: review rows that earlier runs wrote from losing vi legacy rows stay in the target. The notebook reports `review.lost_present_n` and deletes nothing.

## 4. Invariants

1. The `vi_key` lines (from `vi_rows = (mp.where(F.col("lang") == "vi")` through `.select("poi_id", "_new", "source_name"))`) are byte-identical to today. The only change is that the line `summary["info"]["vi_key_collision_n"] = …` becomes `vi_collision_n = …`. The block moves as a unit.
2. D-03:
   - Every target frame reads `mp` after `mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")`, or reads `vi_key`.
   - The map write still uses `map_src`, so every legacy row stays in the map.
   - Non-vi legacy rows are never removed.
3. No `single_payload(`, no `USER_DECISION`, and no `F.size(...) == 1` keep or drop in `lgpmain`, `gilmain`, `lgppure`, or `gilpure`. The one exception is the amenity label rule (D-14), which uses `_labels_n`.
4. The PK tuple passed to each `write_insert_only` is unchanged: map `legacy_poi_id`; info `poi_id`; multi_lang (`poi_id`, `lang`); review `review_id`; amenity (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`); media (`media_id`, `poi_id`).
5. Info:
   - A `poi_id` with a vi row takes `source_name`, CMP, `poi_name`, `district`, and `destination_id` from the `vi_key` legacy row (D-04).
   - Detail, master, enriched, and rating values join only through `vi_key`, as today.
6. `destination_id` (D-05):
   - Accepted shapes are normalized with `to_json(from_json(.., array<string>))`.
   - Any other shape is stored as the raw `destination_ids` string. Nothing stops on shape.
7. Review: one row per `review_id`. `rank()` over `rating_count desc_nulls_last, rating_overall desc_nulls_last` keeps rank 1 (D-13). No extra tie-breaker is invented.
8. Media: one row per (`media_id`, `poi_id`). `is_cover` is true if any source entry is cover (D-10). `blob_url` and `source_name` are grouping columns, not `max`.
9. Amenity: keys are the full PK. A key with more than one (`amenity`, `amenity_en`, `amenity_vi`) set is not written (D-14). Differences in `service_flags` are not dropped; they fail closed.
10. Each run is deterministic at fixed pins:
    - Every window has a total order (`vi_key`) or uses `rank` (review).
    - Every other collapse is `dropDuplicates()` or `groupBy` on all payload columns.
    - PLAN and RUN at the same pins and the same dictionary snapshot produce the same frames.

## 5. State ownership

| State | Owner | Writer | This task |
|---|---|---|---|
| `gld_init_*` (6) | sandbox init | `NB_SETUP_GLD_INIT_LEGACY_POI` | more rows inserted; `LEGACY_INIT` rows updated when values change |
| `gld_srv_poi_*` (5) | pipeline; `load_origin = LEGACY_INIT` rows owned by init | `NB_SETUP_LEGACY_GOLD_POI` (only `LEGACY_INIT` rows; media also claims `load_origin IS NULL AND row_hash =`) | same; pipeline rows untouched (unchanged MERGE) |
| `gld_poi_legacy_id_map` / `gld_init_poi_legacy_id_map` | init | insert-only | unchanged |
| legacy gold, `ref_dictionary_amenities` | other systems | read-only | unchanged |
| flow lock `PL` | `lgpmain` | `acquire_flow_lock` / `release_flow_lock` | unchanged; sandbox has no lock |

## 6. Grain and keys

Unchanged. See `model-design.md` `## Entities and grain` and `## Keys`. This design only changes which source rows reach each key and how identical rows collapse.

## 7. Alternatives and selected trade-offs

| Decision | Options | Selected | Why |
|---|---|---|---|
| Where D-03 applies | (a) move `vi_key` ahead of `destination` and filter `mp` once; (b) filter at each use | (a) | One filter point is easy to test. With (b) a future use could miss the filter. Moving the block keeps every expression unchanged. |
| Payload differences with no rule | (a) collapse identical rows, keep the existing duplicate-key guard, report `dup_key_n` in PLAN; (b) pick a row with `row_number`; (c) drop the key | (a) | (b) invents a rule ("không bịa"). (c) is the behavior the request removes. At the evidence pins (a) never fires (D-08, D-09). |
| D-13 ties | (a) `rank()`, so a full tie with other differing columns fails closed; (b) `row_number` with an extra column | (a) | (b) adds an unratified tie-breaker and is non-deterministic without one. D-09 shows that only `rating_count`/`rating_overall` differ. |
| D-14 | (a) window `collect_set` of the label triple over the full PK; (b) `single_payload` with `service_flags` in the payload | (a) | (b) would also drop keys whose `service_flags` differ, which D-14 does not authorize. A window partition treats NULL `amenity_group` as one group. A join-based anti-filter would not. |
| Info for no-vi `poi_id` | (a) non-vi rows, collapsed (A-1); (b) no info row; (c) apply the `vi_key` order to non-vi rows | (a) | (b) loses rows, and `parents` would also drop their multi_lang rows. (c) invents a rule. (a) is today's behavior whenever the rows agree. |
| Stale loser reviews from earlier runs | (a) report; (b) delete in the notebook | (a) | Deleting in serving gold is destructive and out of scope. It needs a separate user decision. |
| Dead `single_payload` helper | keep or delete | delete in both pure cells | It has no callers, and deleting it makes invariant 3 testable. |

## 8. Design per target

- **vi_key stage (new, before `destination`)**: §9 C1. It computes the collision count and `vi_lost` (vi legacy rows that are not winners), then filters `mp`.
- **destination**: C2. It reads `mp`. Raw string for shapes that are not accepted. No `single_payload`, no stop. `dest_one` is keyed by `legacy_poi_id` and joined to the info source row.
- **enriched**: C8. Metrics stay. `decision` and the RUN raise are removed (D-07).
- **info**: C3. Source rows are `rows.lang = 'vi'` (after D-03 this is exactly the `vi_key` row), or every row when the `poi_id` has no vi row (A-1). `.dropDuplicates()`. Detail, master, enriched, and rating lose `single_payload` and become `.dropDuplicates()`.
- **multi_lang**: C4. `picked.dropDuplicates()`. `poi_name` is carried on the row. Story/local_tips and the non-blank review_summary are collapsed with `dropDuplicates`. The NULL-on-many rules are removed.
- **review**: C5. D-13 `rank`, `picked_n`, `dup_key_n`, `lost_present_n`.
- **media**: C6. `groupBy(poi_id, media_id, blob_url, source_name)` with `max(is_cover)`.
- **amenity**: C7. `_labels_n` window over the full PK.
- **pure cells**: C9.

## 9. Code

Indentation is the 4-space `try:` body of the main cell. Apply identical text in `lgpmain` and `gilmain`.

### C1 vi_key stage

Insert directly after `map_rows = stored.unionByName(fresh_only.select(*id_cols))` and before `stage = "destination"`. Delete the old copies of these lines in the info stage: `mp = map_rows.where(...)` and `vi_rows` through `vi_key`. Keep `detail = old("poi_detail")…` in place.

```python
    stage = "vi_key"
    mp = map_rows.where("poi_id_status = 'OK'")
    vi_rows = (mp.where(F.col("lang") == "vi")
               .select(F.col("legacy_poi_id").alias("poi_id"), F.col("poi_id").alias("_new"), "source_name"))
    vi_collision_n = vi_rows.groupBy("_new").count().where("count > 1").count()
    arrived = old("poi_master").where(F.col("lang") == "vi").select("poi_id", "created_at")
    vi_order = Window.partitionBy("_new").orderBy(F.col("created_at").desc_nulls_last(), F.col("poi_id").desc())
    vi_key = (vi_rows.join(arrived, "poi_id", "left")
              .withColumn("_rn", F.row_number().over(vi_order))
              .where(F.col("_rn") == 1)
              .select("poi_id", "_new", "source_name"))
    vi_lost = (vi_rows.join(vi_key.select("poi_id"), "poi_id", "left_anti")
               .select(F.col("poi_id").alias("legacy_poi_id")))
    vi_lost_n = vi_lost.count()
    mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")
```

### C2 destination stage

Replace the whole stage body, from `stage = "destination"` up to `stage = "enriched"`.

```python
    stage = "destination"
    shape_udf = F.udf(destination_ids_shape, "string")
    lp = pm.select(F.col("poi_id").alias("_lp"), F.col("destination_ids").alias("_ids"))
    dest_rows = (mp.select("legacy_poi_id", "poi_id")
                 .join(lp, F.col("legacy_poi_id") == F.col("_lp"))
                 .withColumn("_shape", shape_udf(F.col("_ids"))))
    accepted = F.col("_shape").isin(*DEST_ACCEPT)
    dest_rows = dest_rows.withColumn(
        "destination_id",
        F.when(accepted, F.to_json(F.from_json(F.col("_ids"), "array<string>"))).otherwise(F.col("_ids")))
    shape_n = {r["_shape"]: int(r["n"]) for r in
               dest_rows.groupBy("_shape").agg(F.count(F.lit(1)).alias("n")).collect()}
    summary["destination"] = {
        "shape": shape_n,
        "raw_kept_n": sum(n for k, n in shape_n.items() if k not in DEST_ACCEPT),
        "raw_samples": [r["legacy_poi_id"] for r in dest_rows.where(~accepted)
                        .select("legacy_poi_id").orderBy("legacy_poi_id").limit(5).collect()],
    }
    dest_one = dest_rows.select("legacy_poi_id", "destination_id")
```

### C3 info stage

C3a replaces `mp = …` (moved to C1) through `info_src = agg.where(keep).select(…)`. `CMP`, `g`, `cast_fail_n`, and its raise stay as they are. The `rows` select gains `mp["legacy_poi_id"]`.

```python
    stage = "info"
    CMP = ["business_sector", "business_category", "subcategory_tags", "operating_status",
           "is_verified", "is_bookable", "rating_overall", "rating_count"]
    g = mp["source_name"] == F.lit("google")
    rows = pm.join(mp, pm["poi_id"] == mp["legacy_poi_id"]).select(
        mp["poi_id"], mp["legacy_poi_id"], mp["source_name"], pm["lang"], pm["poi_name"], pm["district"],
        pm["is_active"].alias("_old_active"),
        *[pm[c] for c in CMP[:6]],
        pm["rating_overall"].alias("_raw_rating"), pm["rating_count"].alias("_raw_count"),
        F.when(g, pm["rating_overall"].cast("decimal(4,2)")).alias("rating_overall"),
        F.when(g, pm["rating_count"].cast("int")).alias("rating_count"))
    # cast_fail_n and its raise: unchanged
    agg = rows.groupBy("poi_id").agg(
        F.size(F.collect_set(F.struct("source_name", *CMP))).alias("_cmp_n"),
        F.max(F.when(F.col("lang") == "vi", 1).otherwise(0)).alias("_has_vi"),
        F.max(F.when(F.col("_old_active") == F.lit(False), 1).otherwise(0)).alias("_inactive"))
    is_vi = F.col("lang") == F.lit("vi")
    info_src = (rows.join(agg, "poi_id")
                .where(is_vi | (F.col("_has_vi") == 0))
                .join(dest_one, "legacy_poi_id", "left")
                .select("poi_id", "source_name", *CMP,
                        F.when(is_vi, F.col("poi_name")).alias("poi_name"),
                        F.when(is_vi, F.col("district")).alias("district"),
                        "destination_id", F.lit(True).alias("is_active"), "_inactive")
                .dropDuplicates())
```

C3b: in `summary["info"] = {…}`:
- Replace `"cmp_conflict_n"` and `"vi_conflict_n"` with `"cross_lang_diff_n": agg.where("_cmp_n > 1").count()`.
- Change `"no_vi_n"` to `agg.where("_has_vi = 0").count()`.
- Add `"vi_key_collision_n": vi_collision_n, "vi_key_lost_n": vi_lost_n`.
- Keep every other key.

C3c, detail: replace the three `det_ok, det_bad = …` / `det_one = …` / `detail_conflict_n` lines with `det_one = det_rows.dropDuplicates()`.

C3d, master: replace the four `master_ok…` / `master_one = …` / `master_conflict_n` lines with `master_one = master_rows.select("poi_id", *master_cols).dropDuplicates()`. Keep the `master_cols = [...]` line.

C3e: delete `info_src = info_src.join(dest_one, "poi_id", "left")`. The destination is already joined in C3a. The `prev` / `_keep_dest` block is unchanged.

C3f, enriched info: replace the `ei_ok, ei_bad = …` statement and the following join with `info_src = info_src.join(enr_info.dropDuplicates(), "poi_id", "left")`. Delete `summary["info"]["enriched_info_conflict_n"] = …`.

C3g, rating: replace the `r_ok, r_bad = …` / `rating_one = …` lines with `rating_one = raw_rating.drop("_raw").dropDuplicates()`. Delete `"rating_conflict_n": r_bad.count(),` from the `summary["info"].update`.

C3h: directly after the `info guard` raise, add:

```python
    summary["info"]["dup_key_n"] = info_src.groupBy("poi_id").count().where("count > 1").count()
```

### C4 multi_lang stage

Replace from `pay = ["source_name", *ML_PAY, "experience"]` through `ml_src = ml_src.join(rs_one, ["poi_id", "lang"], "left")` and the `n_ml` guard.

```python
    picked = joined.where(mp["legacy_poi_id"].isNotNull() & display["lang"].isNotNull()).select(
        mp["poi_id"], mp["lang"], mp["source_name"], *[display[c] for c in ML_PAY],
        display["experiences"].alias("experience"), F.col("_pm_name").alias("poi_name"))
    ml_src = picked.dropDuplicates()
    n_ml = ml_src.count()
    enr_ml = (ai.join(mp, (ai["_ai_id"] == mp["legacy_poi_id"]) & (ai["_ai_lang"] == mp["lang"]))
              .select(mp["poi_id"], mp["lang"], "story", F.col("local_tips_or_neighborhood").alias("local_tips")))
    enr_one = enr_ml.dropDuplicates()
    ml_src = ml_src.join(enr_one, ["poi_id", "lang"], "left")
    rs = (ai.join(mp, (ai["_ai_id"] == mp["legacy_poi_id"]) & (ai["_ai_lang"] == mp["lang"]))
          .select(mp["poi_id"], mp["lang"], F.col("ref_review_summary").alias("_rs")))
    rs_one = (rs.select("poi_id", "lang",
                        F.when(F.trim(F.col("_rs")) != "", F.col("_rs")).alias("review_summary"))
              .where("review_summary IS NOT NULL").dropDuplicates())
    ml_src = ml_src.join(rs_one, ["poi_id", "lang"], "left")
    summary_ml_base["enriched_ml_dup_n"] = enr_one.groupBy("poi_id", "lang").count().where("count > 1").count()
    summary_ml_base["review_summary_dup_n"] = rs_one.groupBy("poi_id", "lang").count().where("count > 1").count()
    if ml_src.count() != n_ml:
        summary["multi_lang"] = summary_ml_base
        raise RuntimeError("multi_lang guard: enriched join changed rows")
```

In `summary["multi_lang"] = {…}`:
- Remove `"conflict_n"`, `"name_conflict_n"`, `"enriched_ml_conflict_n"`, and `"review_summary_conflict_n"`.
- Add `"dup_key_n": ml_src.groupBy("poi_id", "lang").count().where("count > 1").count()`.
- Keep the other keys. `enr_one` and `rs_one` still expose `story`, `local_tips`, and `review_summary` for the `*_unplaced_n` metrics.

### C5 review stage

`rev = reviews.select(…)` stays and gains a trailing `.dropDuplicates()`. Replace `rev_ok, rev_bad = …` through `summary["review"]["conflict_n"] = …` with:

```python
    rev_order = Window.partitionBy("review_id").orderBy(
        F.col("rating_count").desc_nulls_last(), F.col("rating_overall").desc_nulls_last())
    rev_src = rev.withColumn("_rk", F.rank().over(rev_order)).where(F.col("_rk") == 1).drop("_rk")
    summary["review"]["candidates"] = rev_src.count()
    summary["review"]["picked_n"] = rev.groupBy("review_id").count().where("count > 1").count()
    summary["review"]["dup_key_n"] = rev_src.groupBy("review_id").count().where("count > 1").count()
    lost_ids = (old("poi_review").select("review_id", F.col("poi_id").alias("legacy_poi_id"))
                .join(vi_lost, "legacy_poi_id", "left_semi").select("review_id")
                .join(rev_src.select("review_id"), "review_id", "left_anti"))
    summary["review"]["lost_present_n"] = (
        spark.table(REV_FQ).where("load_origin = 'LEGACY_INIT' AND deleted_at IS NULL")
        .join(lost_ids, "review_id", "left_semi").count())
```

The write call is unchanged.

### C6 media stage

Replace the `media_src = …` statement and the `summary["media"]` assignment.

```python
    media_src = (cover.unionByName(gallery)
                 .groupBy("poi_id", "media_id", "blob_url", "source_name")
                 .agg(F.max(F.col("is_cover").cast("int")).cast("boolean").alias("is_cover"),
                      F.lit(True).alias("is_active")))
    media_df = to_target(media_src, MEDIA_FQ, batch_ts)
    summary["media"] = {
        "candidates": media_src.count(),
        "cover_and_gallery_n": cover.select("poi_id", "media_id").intersect(
            gallery.select("poi_id", "media_id")).count(),
        "dup_key_n": media_src.groupBy("poi_id", "media_id").count().where("count > 1").count(),
    }
```

### C7 amenity stage

Replace from `pay = ["amenity_group", …]` through `am_src = am_ok.select(…)`, and the `summary["amenity"]` dict. The `load_origin` raise and the write call are unchanged; the write keeps its literal PK tuple.

```python
    am_key = ["poi_id", "business_sector", "amenity_group", "amenity_raw"]
    am_w = Window.partitionBy(*am_key)
    hit = hit.withColumn(
        "_labels_n", F.size(F.collect_set(F.struct("amenity", "amenity_en", "amenity_vi")).over(am_w)))
    am_src = hit.where(F.col("_labels_n") == 1).drop("_labels_n").dropDuplicates()
    # (existing load_origin raise stays here)
    summary["amenity"] = {
        "enum_n": enums.count(),
        "candidates": am_src.count(),
        "label_drop_n": hit.where(F.col("_labels_n") > 1).select(*am_key).dropDuplicates().count(),
        "dup_key_n": am_src.groupBy(*am_key).count().where("count > 1").count(),
    }
```

### C8 enriched stage

Delete these two statements and keep the `e = summary["enriched"] = {…}` metrics:
- `e["decision"] = "USER_DECISION" if …`
- `if p_mode == "RUN" and e["decision"] != "OK": raise RuntimeError(f"USER_DECISION ai_enriched_poi: {e}")`

### C9 pure cells

In `lgppure`:
- Delete `def single_payload(…)` and its two body lines.
- In `destination_ids_shape`, change the docstring to `"""Lớp shape của poi_master.destination_ids. NULL / EMPTY / STRINGS được chuẩn hoá; lớp khác ghi nguyên chuỗi (D-05)."""`.

Then copy `lgppure` to `gilpure` byte-for-byte.

## 10. Ordering

Per run:
1. `preflight`, plus the lock for `lgpmain` RUN.
2. `map` compute.
3. `vi_key` (new).
4. `destination`.
5. `enriched`.
6. `map` write.
7. `info`, then `multi_lang`, `review`, `media`, `amenity`.

Steps 1–5 never write. Info must commit before multi_lang, because `parents` reads live `INFO_FQ` rows plus `info_new`. The other tables do not depend on each other's commits. `vi_key` is evaluated lazily several times. It is stable because its order is total: `legacy_poi_id` is unique in `vi_rows`, since map source and stored rows are checked for duplicate `legacy_poi_id`.

## 11. Transaction and commit boundaries

- Each `write_insert_only` is one Delta MERGE, so one commit per table, tagged `LEGACY_INIT:{EXEC}`. Nothing is atomic across tables.
- `_commit_lookup` decides `COMMITTED`, `NOT_COMMITTED`, or `UNKNOWN` per slot, unchanged.
- The duplicate guard runs inside `write_insert_only` before MERGE. A guard failure on table N leaves tables before N committed.

## 12. Idempotency

- Fixed `p_pin_json` makes the sources immutable. The frames are deterministic (invariant 10), so a rerun produces the same rows.
- The map is insert-only. The other targets use upsert on `LEGACY_INIT` rows only, with the same per-notebook MERGE as today. In `gilmain` the change predicate makes an unchanged rerun a no-op. `lgpmain` keeps its current MERGE; data converges, but it may write a new version.
- `destination_id` stays `keep_cols`, so existing `LEGACY_INIT` info rows keep their stored value. `destination_changed_n` reports how many differ.
- The amenity dictionary is read live, not pinned. PLAN and RUN must run back to back (§19).
- Expected first-run effects on targets written by the old code:
  - Keys the old code dropped are inserted.
  - multi_lang rows that had NULL `poi_name`/story/tips/summary because of the NULL-on-many rules now get values.
  - Info `review_count` falls where losing vi reviews were counted before.
  - All of these are upserts on `LEGACY_INIT` rows only.

## 13. Concurrency

- Unchanged:
  - `lgpmain` RUN holds flow lock `PL` and releases it in `finally`.
  - The sandbox has no lock (`test_map_no_operating_target_or_lock`). The runbook forbids two concurrent sandbox runs. If they collide, Delta's optimistic concurrency makes one MERGE fail, and a rerun converges.
- The two notebooks write disjoint tables.

## 14. Retry and recovery

- Rerun the same notebook with the same `p_pin_json`. There is no manual cleanup between attempts.
- If a slot shows `commit = UNKNOWN`, check `DESCRIBE HISTORY` for `LEGACY_INIT:{EXEC}`, then rerun.
- A guard failure (§16) is not retried. It is a stop for a user decision under D-02.

## 15. Partial failure

| Failure point | Committed | State | Recovery |
|---|---|---|---|
| preflight to enriched (incl. vi_key, destination, cast guard) | nothing | no change | fix, rerun |
| map MERGE | maybe map | insert-only | rerun |
| info guard / info duplicate guard | map | info not written; ML and the rest not attempted | user decision (§16), rerun |
| multi_lang guard / duplicate | map, info | ML not written | same |
| review / media / amenity duplicate | earlier tables | later tables not written | same; the rerun skips or updates committed tables |
| lock release error (`lgpmain`) | all | `unlock_error` in summary | existing handling |

Stale data from earlier runs (A-2): review rows of losing vi legacy rows remain. `review.lost_present_n` counts them. Removing them needs a separate, approved task.

## 16. Residual fail-closed guards

These are not conflict branches. They fire only when a pin shows a difference that has no ledger rule (D-02). Each has a PLAN metric, so the operator sees it before RUN.

| Guard | Fires when | PLAN metric | Count at evidence pins |
|---|---|---|---|
| `write_insert_only` duplicate PK (all tables) | the final frame has two different payloads on one PK | `<slot>.dup_key_n` | 0 for info vi keys, ML, detail, and rating (D-08); 0 for review, amenity, and media after D-13, D-14, D-10 (D-09) |
| info no-vi | rows of a no-vi `poi_id` differ (A-1) | `info.no_vi_n`, `info.dup_key_n` | not measured; stop R1 |
| info `n_before` | enriched or rating has two rows for one `poi_id` | raise message | 0 (`ai` pin guard; `rating_vi_winner` 0) |
| multi_lang `n_ml` | story/local_tips or non-blank summary differ for one (`poi_id`, `lang`) | `enriched_ml_dup_n`, `review_summary_dup_n` | 0 (the probe's multi_lang payload included these) |

The data-quality guards (cast, over-int, pin uniqueness, map duplicate `legacy_poi_id`, DDL preflight) are unchanged.

## 17. Observability

Exit and print JSON per slot.

| Slot | Removed | Added or changed |
|---|---|---|
| destination | `stop_n`, `conflict_n`, `stop_samples`, `conflict_samples`, `decision` | `raw_kept_n`, `raw_samples` (legacy ids only) |
| enriched | `decision` | – |
| info | `cmp_conflict_n`, `vi_conflict_n`, `detail_conflict_n`, `master_conflict_n`, `enriched_info_conflict_n`, `rating_conflict_n` | `cross_lang_diff_n`, `vi_key_lost_n`, `dup_key_n`; `no_vi_n` recomputed; `vi_key_collision_n` kept |
| multi_lang | `conflict_n`, `name_conflict_n`, `enriched_ml_conflict_n`, `review_summary_conflict_n` | `dup_key_n`, `enriched_ml_dup_n`, `review_summary_dup_n` |
| review | `conflict_n` | `picked_n`, `dup_key_n`, `lost_present_n` |
| media | – | `cover_and_gallery_n`, `dup_key_n` |
| amenity | `conflict_n` | `label_drop_n`, `dup_key_n` |

Expected values at the evidence pins (`poi_master` 1597, `poi_detail` 799, `poi_enrichment_display` 837, `poi_review` 145, `poi_rating` 134, `ai_enriched_poi` 2709):

| Metric | Expected | Note |
|---|---|---|
| `review.candidates` | 358565 | |
| `review.picked_n` | 565 | |
| `review.dup_key_n` | 0 | |
| `media.candidates` | 139646 | |
| `media.cover_and_gallery_n` | 26278 | |
| `media.dup_key_n` | 0 | |
| `amenity.candidates` | 33987 | 34114 − 127 |
| `amenity.label_drop_n` | 127 | |
| `amenity.dup_key_n` | 0 | |
| `multi_lang.candidates` | ≤ 70332 | after `parents` |
| `multi_lang.dup_key_n` | 0 | |
| `info.dup_key_n` | 0 | gated by R1 |

The amenity numbers also depend on the live dictionary.

## 18. Security

No new sources, targets, credentials, or SQL built from strings. The summary carries counts and legacy ids only; no names, text, or URLs. The raw `destination_ids` string (D-05) goes only to the target column. Workspace and target allowlist guards are unchanged.

## 19. Rollout

1. Local:
   - Make the edits.
   - Run pytest (§23).
   - Run the reviewers `sql-data-reviewer`, `spark-runtime-reviewer`, and `state-correctness-reviewer`, then the risk gate.
2. The operator follows `runtime-runbook.md`. Main writes that file; it is a task artifact. Use the sandbox first, because it never touches `gld_srv_*`.
   - a. `NB_SETUP_GLD_INIT_LEGACY_POI` PLAN with `p_pin_json` = the evidence pins.
     - **Stop R1:** every `dup_key_n` must be 0 and §17 must hold. If `info.no_vi_n > 0` and `info.dup_key_n > 0`, the user decides a rule and RUN does not proceed.
   - b. Sandbox RUN, started right after PLAN.
     - **Stop R2:** every slot must show `COMMITTED` or `NOT_COMMITTED`, never `UNKNOWN` unresolved.
   - c. Sandbox RUN again at the same pins. Expected: all `inserted = 0` and, in `gilmain`, no update commits.
   - d. `NB_SETUP_LEGACY_GOLD_POI` PLAN, then RUN, then RUN again, with the same pins and the same stops.
     - **Stop R3:** if `review.lost_present_n > 0`, the user decides on cleanup in a separate task. This does not block the RUN result.

## 20. Rollback and forward recovery

- Code: `git revert` the commit. Both notebooks and tests revert together, because the lockstep tests require it.
- Data:
  - Rows inserted or updated by a run are `LEGACY_INIT`-owned, and the summary records `v_pre`/`v_post` per table.
  - Preferred: forward recovery. Fix the rule and rerun; the upsert corrects `LEGACY_INIT` rows.
  - A rerun cannot remove extra inserted keys. Removing them needs Delta `RESTORE` to `v_pre` or a targeted delete. Both are destructive. On `gld_srv_*` they also discard any pipeline commits made after `v_pre`.
  - Only with explicit user approval, after checking `DESCRIBE HISTORY`.
- The sandbox `gld_init_*` tables have no consumers, so restoring them is lower risk but still needs user approval.

## 21. Mapping doc changes (`docs/context/mapping_legacy_gold_to_gld_srv.md`)

| Line / row | New text (Vietnamese, replace the cell or sentence) |
|---|---|
| line 18 (§1 intro) | `` `poi_id` mới có nhiều `poi_id` cũ `lang = vi` thì `vi_key` chọn một dòng: `created_at` mới hơn trước, `created_at` null xếp sau, cùng `created_at` thì `poi_id` cũ lớn hơn theo thứ tự chữ. Các `poi_id` cũ `lang = vi` còn lại vẫn có dòng trong `gld_poi_legacy_id_map` nhưng không ghi vào năm bảng. Cột info lấy từ dòng `poi_master` mà `vi_key` chọn, kể cả khi các lang khác lệch. `poi_id` mới không có dòng `lang = vi` thì lấy các dòng lang khác; dòng giống hệt gộp làm một, còn lệch thì notebook dừng trước MERGE vì khoá trùng. `old_address`, `price_level`, `price_min`, `price_max` lấy dòng `ai_enriched_poi` của dòng `vi_key`. `` |
| rows 4, 5, 22, 23, 25 | `Cùng tên. Dòng `vi_key`` |
| row 6 | `Giữ chuỗi. Dòng `vi_key`` |
| row 7 | `` Dòng `vi_key`. NULL, `[]` hoặc mảng chuỗi thì `to_json(from_json(.., array<string>))`; shape khác thì ghi nguyên chuỗi `destination_ids`. Không dừng. Dòng `LEGACY_INIT` đã có giữ `destination_id` cũ. Giá trị LEGACY_INIT nằm ngoài id portal; 1/24 giá trị trùng strapi_document_id (P-LEGDEST-1, 26/11). `` |
| row 29 | `Dòng `vi_key`. Chỉ `google`. Cast `decimal(3,1)` sang `decimal(4,2)`. Partner để NULL` |
| row 30 | Bảng cũ `poi_rating`, trường `total_reviews`: `Dòng `poi_rating` của `poi_id` cũ mà `vi_key` chọn. Chỉ `google`; partner NULL. Ngoài khoảng int thì dừng` |
| row 31 | Bảng cũ `poi_review`, trường `review_id`: `` Số dòng `poi_review` của các `poi_id` cũ cùng `poi_id` mới, trừ `poi_id` cũ thua `vi_key`. Chỉ `google`; partner NULL `` |
| line 66 (§2 intro), append | `` `poi_id` cũ `lang = vi` thua `vi_key` không ghi. Dòng giống hệt cùng (`poi_id`, `lang`) gộp làm một; còn lệch thì notebook dừng trước MERGE vì khoá trùng. `` |
| row 3 (§2) | `Dòng legacy cùng lang` |
| rows 10, 11 (§2) | `Khớp `poi_id` cũ và `lang`; không tạo dòng mới` |
| row 12 (§2) | `` Khớp `poi_id` cũ và `lang` trên khóa của `poi_enrichment_display` và map; không thêm khóa. Chuỗi rỗng coi như NULL `` |
| line 90 (§3 intro), append | `` Một dòng mỗi `review_id`: `rating_count` lớn hơn trước, bằng nhau thì `rating_overall` lớn hơn, null xếp sau. Review của `poi_id` cũ thua `vi_key` không ghi. `` |
| line 114 sentence `Một enum khớp nhiều dòng từ điển thì bỏ enum đó.` | `` Khoá là (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`); `amenity_group` khác nhau là khoá khác nhau và đều ghi. Một khoá khớp hai bộ `amenity`, `amenity_en`, `amenity_vi` thì không ghi khoá đó. `` |
| line 135 (§5 intro), append | `Một dòng mỗi (`media_id`, `poi_id`).` |
| row 9 (§5) | `` `cover.blob_url` hoặc `gallery[].blob_url`. Không lấy max; hai `blob_url` cho cùng khoá thì dừng trước MERGE `` |
| row 11 (§5) | `` `true` nếu media nằm ở `cover`, kể cả khi cũng nằm ở `gallery` `` |

## 22. Implementation plan

1. Record A-1 and A-2 in decision.md `## Giả định còn lại`.
2. Make the C9 change in `lgppure`, then copy it to `gilpure`.
3. Make C1 to C8 in `lgpmain`, then make the same text changes in `gilmain`. Leave cell-specific lines alone: write guards, lock, and error messages.
4. Update the tests (§23), then run pytest.
5. Make the §21 doc edits.
6. Main writes `runtime-runbook.md` (§19, §17 expectations).
7. Reviews, then the risk gate, then the operator runtime.

## 23. Verification

Command: `python -m pytest tests/test_legacy_gold_poi_init_contract.py tests/test_gld_init_legacy_poi_sandbox_contract.py tests/test_srv_poi_serving_contract.py -q`

Changes in `tests/test_legacy_gold_poi_init_contract.py`:

- **Modify `test_init_target_workspace_param`:** replace the `detail_conflict_n` assert with `'"vi_key_lost_n"' in main`.
- **Modify `test_init_destination_full_array_before_writes`:**
  - Drop both `USER_DECISION` asserts.
  - Assert `'.otherwise(F.col("_ids")))' in main`.
  - Assert `main.index('stage = "destination"') < main.index("write_insert_only(MAP_FQ")`.
  - Assert `main.index('.join(dest_one, "legacy_poi_id", "left")') < main.index("n_before = info_src.count()")`.
  - Keep the `to_json` and `master_cols` asserts.
- **Modify `test_init_ml_poi_name_per_lang`:**
  - Replace the `name_g`, `name_conflict_n`, and `pay` asserts with `"ml_src = picked.dropDuplicates()" in main`.
  - Assert `"name_conflict_n" not in main`.
- **Rename `test_init_enriched_gate_before_writes` to `test_init_enriched_metrics_no_stop`:**
  - The stage still comes before the map write.
  - Assert `"USER_DECISION" not in main`.
  - Assert `'"lang_mismatch_n"' in main`.
- **Modify `test_init_ml_story_tips_per_lang`:** replace the `pay` assert with `"enr_one = enr_ml.dropDuplicates()" in main`.
- **Modify `test_init_ml_review_summary`:**
  - Replace the `collect_set` asserts with `'.where("review_summary IS NOT NULL").dropDuplicates()' in rs`.
  - Assert `"review_summary_dup_n" in main`.
  - Keep the trim and `source_name` asserts.
  - In the name loop, replace `review_summary_conflict_n` with `review_summary_dup_n`.
- **Add `test_init_vi_key_block_verbatim`:**
  - A constant holds the C1 lines from `vi_rows = (` through `.select("poi_id", "_new", "source_name"))`, with `vi_collision_n =` in place of the old summary line.
  - Assert they appear contiguously.
  - Assert `main.count("F.row_number().over(vi_order)") == 1`.
  - Assert the block's index < `main.index('stage = "destination"')`.
- **Add `test_init_vi_key_losers_left_out`:**
  - Assert `'mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")'` is present, with an index < `stage = "destination"`.
  - Assert `main.count("map_rows.where(\"poi_id_status = 'OK'\")") == 1`.
  - Assert `'write_insert_only(MAP_FQ, map_src,'` is present.
- **Add `test_init_no_conflict_branches`:**
  - For `lgpmain` and `lgppure`: `"single_payload" not in`, and `"USER_DECISION" not in` the main cell.
  - None of these in main: `'F.size("_cmp") == 1'`, `'F.size("_vi") <= 1'`, `'F.size("_n") == 1'`, `'F.size("_e") == 1'`, `'F.size("_f") == 1'`, `'F.max("blob_url")'`.
- **Add `test_init_info_from_vi_key_row`:** assert `'.where(is_vi | (F.col("_has_vi") == 0))'`, `'"no_vi_n"'`, and `'"cross_lang_diff_n"'`.
- **Add `test_init_review_pick_d13`:**
  - The exact `rev_order` text from C5.
  - `"F.rank().over(rev_order)"` present and `"row_number().over(rev_order)"` absent.
  - `'"lost_present_n"'`.
- **Add `test_init_media_one_row_is_cover`:**
  - `'.groupBy("poi_id", "media_id", "blob_url", "source_name")'`.
  - `'"cover_and_gallery_n"'`.
- **Add `test_init_amenity_label_drop_full_key`:**
  - `'F.struct("amenity", "amenity_en", "amenity_vi")).over(am_w)'`.
  - `'"label_drop_n"'`.
  - `'single_payload(hit'` absent.
- **Add `test_init_dup_key_reported_every_target`:** `main.count('"dup_key_n"')` ≥ 5, or each slot's assignment is present.

Changes in `tests/test_gld_init_legacy_poi_sandbox_contract.py`:

- Keep `test_map_logic_cells_verbatim` and `test_map_rerun_skips_unchanged_serving_rows`. They enforce lockstep.
- Add `test_sandbox_vi_key_block_and_no_conflict_branches`, applying the same assertions to `gilmain`/`gilpure`. Share the constants by defining them locally; do not import across test files.

`tests/test_srv_poi_serving_contract.py` must still pass unchanged (map write line).

Runtime proof (operator): run the §19 steps and check the §17 values. Main records the pasted summaries under `evidence/results/`.
