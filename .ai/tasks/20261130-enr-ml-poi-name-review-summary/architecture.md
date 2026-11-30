RESULT: PASS

## Main brief

### Decision
PASS. Ledger D-01 to D-07 and six probes close every round 1 blocker; the model's remaining questions follow from recorded definitions or source.
Extract `full_reload` cannot fill existing silver rows (strictly newer event required), so a new cell projects values from the exact event tuple.
Grain, keys, inputs, edges, libs, PostgreSQL and the API do not change.
The ledger overrides two `request.md` sentences: P1 partner `review_summary` reads silver (D-05), and an unknown source does not stop the node (D-06).

### Invariants Main must preserve
- Registry paths are `poi_name` and `review_summary`, string, no rule, right after `translated_at`. `""` stays `""` in silver and P1 gold.
- Extract MERGE keys and the strict `(_src_version, _event_processed_at, _event_id)` predicate do not change.
- Backfill matches key plus full tuple, only where both columns are null, and writes only those columns plus `updated_at`. No insert, no delete.
- Null-tuple rows are never backfilled; any such `poi_id` other than `00000000-0000-0000-0000-000000000001` stops before write.
- Google and partner are explicit. Other or null `source_name` keeps the row, sets both columns null, warns, and does not fail.
- Partner `poi_name`: unmodified i18n `name` when trim leaves a value, else silver. P2: `name` or null. P2 stays `left_anti`.
- `review_summary`: silver value for P1 google and partner. P2 is null on INSERT and UPDATE.
- `review_summary` is in `GOLD_ONLY` and absent from PostgreSQL, entities, DTOs and the API.
- Init inserts only absent keys and updates only `load_origin = 'LEGACY_INIT'`. The summary is grouped separately with no source filter; row set, `story` and `local_tips` do not change.
- Historical patch cells and `NB_LIB_*` are not edited.

### Edit list
| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | `NB_SETUP_INITIAL_DDL.ipynb` | `init_tables` silver multi-lang entry | Two STRING columns after `translated_at` | Position test passes |
| 2 | `NB_SETUP_INITIAL_DDL.ipynb` | `init_tables` gold multi-lang entry | `review_summary` STRING after `local_tips` | Equals node `OUT_COLS` plus technical columns |
| 3 | `NB_SETUP_INITIAL_DDL.ipynb` | `init_cfg_enr` | `"poi_name": _enr("poi_name"), "review_summary": _enr("review_summary"),` after `translated_at` | 11 multi-lang, 34 total |
| 4 | `NB_CREATE_DDL.ipynb` | `enrbrzcfgpy` `TABLE_CONFIGS_ENR` | Same two entries | Config equality test passes |
| 5 | `NB_CREATE_DDL.ipynb` | new `enrmlnamemd`, `enrmlnamepy` after `gldprdddlpy` | Silver columns and exact-tuple backfill; 780-minute lease; `held = True` before lock UPDATE. Code in document 7.3 | `test_ml_name_review_patch_cell` passes |
| 6 | `NB_CREATE_DDL.ipynb` | new `srvmlrevmd`, `srvmlrevpy` after row 5 | One additive gold column, no row or config write, 90-minute flow lock | `test_multi_lang_review_patch_cell` passes |
| 7 | `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.ipynb` | `enr04` | Add multi-lang to `PATCH_COLS`; add `PATCH_CELL` | Preflight test passes |
| 8 | `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.ipynb` | `enr08` `_run_table` | Message uses `PATCH_CELL[spec.trg_tbl]`, still before `ensure_target` | MERGE code unchanged |
| 9 | `NB_GLD_SRV_POI_MULTI_LANG.ipynb` | `srvmlbuild` constants | `ML_COLS` (both columns before `experience`), `OUT_COLS`, `GOOGLE`, `SOURCE_OTHER_WARN`, `_text` | Columns match DDL |
| 10 | `NB_GLD_SRV_POI_MULTI_LANG.ipynb` | `srvmlbuild` `build` | Require `name`; alias `_name` before `_loc`; P1 rules; other-source warning | `test_multi_lang_name_review_rule` passes |
| 11 | `NB_GLD_SRV_POI_MULTI_LANG.ipynb` | `srvmlbuild` `_i18n_only` | `_name` in select, `_text("_name")` as `poi_name`, null `review_summary` | P2 assertions pass |
| 12 | `NB_GLD_SRV_POI_MULTI_LANG.ipynb` | `srvmlmd` | Replace the null `poi_name` rule; add `review_summary` | Matches mapping |
| 13 | `NB_SETUP_LEGACY_GOLD_POI.ipynb` | `lgpmain` `AI_TYPES` and preflight | `ref_review_summary` string; gold column guard naming `srvmlrevpy` | Both before `EXEC` |
| 14 | `NB_SETUP_LEGACY_GOLD_POI.ipynb` | `lgpmain` stage `enriched` | Add `ref_review_summary` to `ai_pin.select` | Same pin read |
| 15 | `NB_SETUP_LEGACY_GOLD_POI.ipynb` | `lgpmain` stage `multi_lang` | Separate group and left join before the row-count guard; three counts | `test_init_ml_review_summary` passes |
| 16 | `NB_SETUP_LEGACY_GOLD_POI.ipynb` | `lgpmd` | Add `review_summary` to the AI column sentence | Text matches code |
| 17 | `test_enr_extract_contract.py` | `test_silver_rewrite_targets_match_initial_ddl`, `test_extract_preflight_patch_cols` | Exclude exactly `enrmlnamepy.NEW_COLS`; assert both gates | Passes; strict-tuple test untouched |
| 18 | `test_enr_poi_contract.py` | `test_dest_portal_patch_cell`, new patch test | New cell tail; patch guards | Passes |
| 19 | `test_initial_ddl_contract.py` | new registry test | Paths, order, 11 and 34, silver and gold positions | Passes |
| 20 | `test_gld_srv_poi_contract.py` | `test_build_columns_match_ddl`, `test_multi_lang_experience_rule`, `test_multi_lang_mapping_targets`, two new tests | Compare with `srvmlrevpy`; last four `OUT_COLS`; drop tokens `chỉ DDL`, `mlsrcpy`; new rules | Passes |
| 21 | `test_srv_poi_serving_contract.py` | `GOLD_ONLY`, exact set, `test_multi_lang_poi_name_across_layers` | Add the gold-only column; replace the null-write assertions | PG and API assertions unchanged |
| 22 | `test_legacy_gold_poi_init_contract.py` | new `test_init_ml_review_summary` | Type, preflight, separate group, blank rule, no source filter | Passes |
| 23 | `mapping_gld_srv_poi_multi_lang.md` | 1.1 and 1.2 | Rules, warning, `poi_name` row, new `review_summary` row; correct the silver `source_name` writer text | Mapping test passes |
| 24 | `mapping_legacy_gold_to_gld_srv.md` | section 2 and last section | 17 columns, row 12 `review_summary`, AI column allowlist | Matches init |
| 25 | `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.md` | sections 4 and 5 | Paths, `""` kept, gate, backfill reason | Matches code |
| 26 | `03_OPERATOR_GUIDE.md` | 2.3, 2.12.4, section 3 step 4 | Rules, paths, strict-order caveat, init rerun pointer | No full-reload advice for enrichment |
| 27 | `CTRL_TABLES_CONTEXT.md` | section 5 enrichment paragraph, section 10 | 34 = 11 + 23, paths; correct stale destination count and path; new changelog entry | Historical 31 kept |
| 28 | `01_DATA_MODEL.md` | section 11 proposed multi-lang row | One sentence pointing to the live mapping | Proposed model not presented as live |
| 29 | task `runtime-runbook.md` | whole file | Document section 15 rollout, init effects from 10, acceptance from 16 | Steps and stops present |

### Order and stop points
1. Implement rows 1-8, 9-12, 13-16, then tests 17-22, docs 23-28, runbook 29.
2. Run local verification. **Stop if any existing test needs a change not listed above.**
3. Reviews: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer`.
4. Fabric DEV, run by the user: stop manual extract and record versions; publish extract; snapshot partner registry; run `enrbrzcfgpy` with its prerequisites. **Stop if partner registry rows differ.**
5. User runs `enrmlnamepy` twice. **Stop on any guard: report the counts, do not weaken it.** Second run updates 0.
6. User runs `srvmlrevpy`, publishes the node, runs NB_00 with `p_force_nodes = gld_srv_poi_multi_lang`, then runs it again.
7. User publishes init and runs `PLAN`. **Stop: user confirms `p_pin_json` of the last accepted RUN and the counts.** Empty pins take the latest versions and can change other columns. Init writes all five tables and the map, and bumps `updated_at` on every matching `LEGACY_INIT` row. If the old AI pin lacks the column, the user chooses a version; 11726 is the probed one.
8. User runs init `RUN` with the same pins and confirms no pipeline row changed in that commit.
9. Never rerun `enrbrzpy`, `mlexppy`, `mlsrcpy` or `oldpricepy` after this change. Rollback restores notebooks and registry config together and keeps the columns. Prefer forward recovery.

### Tests and verification
- `python -m pytest tests/test_enr_extract_contract.py tests/test_enr_poi_contract.py tests/test_initial_ddl_contract.py tests/test_gld_srv_poi_contract.py tests/test_srv_poi_serving_contract.py tests/test_legacy_gold_poi_init_contract.py -q`
- `python -m pytest tests -q`
- `python scripts/vv.py verify 20261130-enr-ml-poi-name-review-summary`
- New tests: `test_ml_name_review_patch_cell`, `test_enr_multi_lang_name_review_registry`, `test_multi_lang_name_review_rule`, `test_multi_lang_review_patch_cell`, `test_init_ml_review_summary`.
- Must pass unchanged: `test_merge_guard_strict_tuple`, `test_legacy_upsert_updates_only_legacy_rows`, `test_enr_registry_configs_equal_create_ddl`, `test_gold_only_columns_stay_out_of_serving`, `test_multi_lang_i18n_only_branch`, `test_multi_lang_story_local_tips_rule`, `test_init_ml_story_tips_per_lang`.
- Runtime: backfill `old + new + no_tuple = rows` before and after; duplicate keys 0; zero-POI rows keep both columns null; P2 `review_summary` filled 0; P1 google and partner equal silver; source warnings null 3 and other 0 unless new rows arrived; init conflict count 0 at pin 11726; blank `review_summary` on `LEGACY_INIT` 0.

### Read only if needed
- `1. Gate result`: how the model's open questions were closed.
- `4. Key finding: the extract cannot fill existing rows`: rows 5, 25, 26.
- `7. Silver`: rows 1, 3-5, 7, 8, 17-19. Row 5 code is in `7.3 Cell enrmlnamepy`.
- `8. Gold node`: rows 9-12, 20, 21.
- `9. Gold schema cell srvmlrevpy`: rows 2, 6, 20.
- `10. Legacy init`: rows 13-16, 22, 24 and stop 7.
- `11. Ordering and concurrency`, `12. Failure, retry and recovery`, `15. Rollout, rollback and forward recovery`: row 29.
- `16. Verification`: rows 17-28.

# Architecture: 20261130-enr-ml-poi-name-review-summary

## 1. Gate result

The round 1 blockers are closed. `model-design.md` agrees with ledger D-01 to D-07 and satisfies every invariant below. The ledger overrides two sentences in `request.md`: partner `review_summary` is null (D-05), and an unknown source stops the node (D-06).

| Round 1 item | Closed by |
|---|---|
| U-1 init keys | D-07 |
| U-2 multi-value reduction | D-03, D-04 |
| U-3 partner | D-05. No source filter on the init summary |
| U-4 unknown source | D-06 |
| U-5 positions | D-02 |
| E-1 backfill population | P-3: ONE 66363, NO_TUPLE 3, NO_EVENT 0, DUP_PAYLOAD 0. `probe_gold_ml_no_entity` explains the 3 rows |

The remaining entries under `model-design.md` `### Open questions` do not block. Each follows from a recorded definition or from source:

| Question | Resolution | Basis |
|---|---|---|
| 6, blank in D-03 | Empty after `trim` | `decision.md` history and P-2 define nonempty and blank by `trim`. The stored value is not changed |
| 7, different values | Exact string comparison | P-2 `collect_set`, all conflict counters 0 |
| 8, i18n `name` | Stored unchanged | `request.md` uses `trim` only as a test. `bio` and `usps` are also passed through |
| 9, i18n `name` type | string | Registry in `NB_CREATE_DDL` cell `28e2be98`. The node also requires the physical column |
| 10, registry | Rows exist: `TABLE_CONFIGS_ENR` in `enrbrzcfgpy` and `init_cfg_enr`. Path is relative to `data`, rule absent. `flatten_table_configs` derives `column_order` from list order | Source |
| 11, absent path or JSON null | NULL | Existing extract parse. No added rule |

## 2. Scope and non-goals

Scope: enrichment registry, silver schema and existing-row backfill, gold schema and node, legacy init, tests, context docs, and the runbook.

Non-goals:

- LANG order predicate, MERGE keys, `state_key`, watermark semantics, `NB_LIB_*`, NodeSpec `pk`, inputs, edges and pipeline JSON do not change.
- PostgreSQL, entity, DTO and API do not change. `apps.srv_poi_multi_lang.poi_name` already exists and starts receiving values.
- Historical cells `enrbrzpy`, `enrgldpy`, `mlexppy`, `mlsrcpy`, `lgpnamepy`, `oldpricepy` and `destportalpy` are not edited. The runbook forbids rerunning them after this change. Most stop on an unknown column, and `enrbrzpy` is a table rewrite.
- No stage selector in `NB_SETUP_LEGACY_GOLD_POI`. Init `poi_name` is unchanged.

## 3. Grain, keys, columns and lineage

See `model-design.md` `## Entities and grain`, `## Keys`, `## Columns`, `### Legacy init value reduction (D-03)`, `### Legacy init key set (D-07)` and `## Lineage`. This document adds no column, key or source. Grain stays `(poi_id, lang)`.

## 4. Key finding: the extract cannot fill existing rows

`build_merge_sql` updates a matched row only when `(_src_version, _event_processed_at, _event_id)` is strictly greater. `full_reload` removes the state filter but not that predicate, so replaying the same event updates nothing. `ensure_target` would also append missing columns after the technical columns, which breaks D-02.

| Alternative | Result |
|---|---|
| Relax the guard to `>=` | Rejected. Breaks replay protection and `test_merge_guard_strict_tuple` |
| Reset silver, then full reload | Rejected. Loses the 3 rows with no event and resets `created_at` |
| Wait for new events | Rejected. Existing rows stay empty with no deadline |
| Exact-event-tuple projection cell | Selected. One scan of LANG events. Does not touch order columns, state or watermark. Precedent: D-DEST-BACKFILL in `destportalpy` |

## 5. Invariants

1. Registry paths are `poi_name` and `review_summary`, type string, no rule, nullable, right after `translated_at`. `""` stays `""` in silver and in P1 gold.
2. Extract MERGE keys and strict-tuple predicate do not change.
3. Backfill writes only `poi_name`, `review_summary` and `updated_at`, only where key and full tuple match and both columns are null. It inserts and deletes nothing.
4. A row with a null tuple is never written by the backfill. The only accepted such `poi_id` is `00000000-0000-0000-0000-000000000001`.
5. Google and partner are explicit conditions. Any other `source_name`, including null, keeps its row and gets null in both columns plus a warning. The node does not fail.
6. Partner P1 `poi_name`: i18n `name` when trim leaves a value, otherwise silver `poi_name`. P2: `name` or null.
7. P1 google and partner `review_summary` is the silver value. P2 is null on INSERT and UPDATE.
8. P2 stays `left_anti` on `(poi_id, lang)`.
9. `review_summary` is in `GOLD_ONLY` and absent from PostgreSQL and the service.
10. Init inserts only absent keys and updates only `load_origin = 'LEGACY_INIT'` in this table. The summary join changes neither its row set nor `story` or `local_tips`.

## 6. State ownership and commit boundaries

| State | Owner | Commit boundary | Lock |
|---|---|---|---|
| Registry rows | `enrbrzcfgpy` (`seed_registry`) | one `replaceWhere` overwrite for this source | none, as today |
| Silver rows from events | enrichment extract | one MERGE per table, then state, reject, log, watermark | `wm_transform_brz_enrichment_result` |
| Silver schema and fill | new `enrmlnamepy` | up to two `ALTER`, then one MERGE | same watermark row, 780 minutes |
| Gold schema | new `srvmlrevpy` | one `ALTER` | `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M`, 90 minutes |
| Gold pipeline rows | gold node through `run_node` | one MERGE | flow lock held by NB_00 |
| Gold `LEGACY_INIT` rows | legacy init | one MERGE per target table | flow lock |

There is no cross-table transaction. Every step can be rerun alone.

## 7. Silver

### 7.1 Registry and initial DDL

Add after `translated_at` in the multi-lang `columns` of both `TABLE_CONFIGS_ENR` copies:

```python
"poi_name": _enr("poi_name"), "review_summary": _enr("review_summary"),
```

Add two `STRING` entries after `translated_at` in the `init_tables` silver spec. Totals become 11 multi-lang and 23 destination, 34 in all. The documented 31 and 22 predate `destination_portal_id`.

Seed with `enrbrzcfgpy`. It owns this source and replaces it atomically. Its prerequisite cells also reseed the partner registry from repository values, so the runbook compares partner registry rows before and after. Any difference is a stop.

### 7.2 Extract gate

```python
# enr04
PATCH_COLS = {"slv_enr_poi_destination": ("destination_portal_id",),
              "slv_enr_poi_info_multi_lang": ("poi_name", "review_summary")}
PATCH_CELL = {"slv_enr_poi_destination": "destportalpy", "slv_enr_poi_info_multi_lang": "enrmlnamepy"}
# enr08, same place, before ensure_target
raise ConfigError(f"{spec.trg_tbl} thiếu {pending}: chạy {PATCH_CELL[spec.trg_tbl]}")
```

The gate depends on the registry, so publishing before seeding does not stop the extract. After seeding and before the patch, the multi-lang table fails before its MERGE and the next run replays. Publish before seeding: an older notebook with the new registry would let `ensure_target` append the columns at the end.

### 7.3 Cell `enrmlnamepy`

Follow the `destportalpy` structure, with these differences:

- `LEASE_MINUTES = 780`, the extract `running_timeout_minutes`. A 90-minute lease could take the lock from a running extract.
- Set `held = True` before the lock UPDATE. Release is owner-scoped, so this is safe, and an error between the UPDATE and the owner check does not leave a 780-minute lock.
- `NEW_COLS = [("poi_name", "string"), ("review_summary", "string")]`. `TABLE_COLS` is the silver spec by name and type, in the D-02 order.
- Compare schema by name and type, ignoring nullability and position. A missing base column, wrong type or unknown column stops before any write. A new column already present elsewhere is a printed WARN and is not moved.
- The active registry must hold both paths, with `column_order` equal to `translated_at` + 1 and + 2. Otherwise raise `chạy enrbrzcfgpy`.
- Add one column per `ALTER`, `poi_name AFTER translated_at`, then `review_summary AFTER poi_name`, with `_touch_lock()` before each and before the MERGE.

Projection core, used before and after the `ALTER`:

```python
V = ("poi_name", "review_summary")
TUPLE = ("_src_version", "_event_processed_at", "_event_id")
NO_TUPLE_POI = "00000000-0000-0000-0000-000000000001"
JSON_OPTIONS = {"allowUnquotedControlChars": "true", "allowSingleQuotes": "true"}

def _plan(have):
    s = spark.table(ML_FQ).select(
        "poi_id", "lang", *TUPLE,
        *[(F.col(c) if c in have else F.lit(None).cast("string")).alias(f"_t_{c}") for c in V])
    doc = F.from_json("data", "poi_name string, review_summary string", JSON_OPTIONS)
    ev = (spark.table(BRZ_FQ).where(F.trim("event_type") == "LANG")
          .select(F.col("poi_id").cast("string").alias("_e_poi"), F.col("lang").cast("string").alias("_e_lang"),
                  F.col("version").cast("bigint").alias("_e_v"),
                  F.col("EventProcessedUtcTime").cast("timestamp").alias("_e_ts"),
                  F.col("event_id").cast("string").alias("_e_id"), doc.alias("_d"))
          .select("_e_poi", "_e_lang", "_e_v", "_e_ts", "_e_id",
                  *[F.col("_d").getField(c).alias(f"_s_{c}") for c in V]))
    on = ((s["poi_id"] == ev["_e_poi"]) & s["lang"].eqNullSafe(ev["_e_lang"])
          & s["_src_version"].eqNullSafe(ev["_e_v"])
          & s["_event_processed_at"].eqNullSafe(ev["_e_ts"])
          & s["_event_id"].eqNullSafe(ev["_e_id"]))
    g = (s.join(ev, on, "left").groupBy("poi_id", "lang", *TUPLE, *[f"_t_{c}" for c in V])
         .agg(F.count("_e_id").alias("_ev_n"),
              F.collect_set(F.struct(*[f"_s_{c}" for c in V])).alias("_p")))
    p = F.col("_p").getItem(0)
    no_tuple = F.col("_src_version").isNull()
    one = ~no_tuple & (F.col("_ev_n") > 0) & (F.size("_p") == 1)
    same, empty = F.lit(True), F.lit(True)
    for c in V:
        same = same & F.col(f"_t_{c}").eqNullSafe(p[f"_s_{c}"])
        empty = empty & F.col(f"_t_{c}").isNull()
    return g.select("*", no_tuple.alias("_no_tuple"), one.alias("_one"), (one & same).alias("_new"),
                    (one & ~same & empty).alias("_old"), (one & ~same & ~empty).alias("_drift"),
                    *[p[f"_s_{c}"].alias(f"_s_{c}") for c in V])

def _counts(plan):
    def n(cond):
        return F.sum(F.when(cond, 1).otherwise(0))
    nt = F.col("_no_tuple")
    row = plan.agg(
        F.count("*").alias("silver_n"), F.countDistinct("poi_id", "lang").alias("key_n"),
        n(nt).alias("no_tuple_n"), n(nt & (F.col("poi_id") != NO_TUPLE_POI)).alias("no_tuple_other_n"),
        n(~nt & (F.col("_ev_n") == 0)).alias("no_event_n"),
        n(~nt & (F.col("_ev_n") > 0) & (F.size("_p") > 1)).alias("dup_payload_n"),
        n(F.col("_old")).alias("old_n"), n(F.col("_new")).alias("new_n"), n(F.col("_drift")).alias("drift_n"),
    ).first().asDict()
    return {k: int(v or 0) for k, v in row.items()}
```

Guards before any write (`Dừng trước khi ghi`): `key_n = silver_n`; `no_tuple_other_n`, `no_event_n`, `dup_payload_n` and `drift_n` are 0; `old_n + new_n + no_tuple_n = silver_n`. After the `ALTER`, recompute and require the same counts. `_old` rows only, through a temp view with `DISABLE`-free standard MERGE and tagged commit metadata `ENRMLNAME:{LOCK}`:

```sql
MERGE INTO {ML_FQ} t USING _v_enrmlname s
ON t.poi_id = s.poi_id AND t.lang <=> s.lang
   AND t._src_version <=> s._src_version
   AND t._event_processed_at <=> s._event_processed_at
   AND t._event_id <=> s._event_id
WHEN MATCHED AND t.poi_name IS NULL AND t.review_summary IS NULL THEN
  UPDATE SET poi_name = s._s_poi_name, review_summary = s._s_review_summary, updated_at = current_timestamp()
```

After write (`Sau khi ghi`): `old_n = 0`, `drift_n = 0`, `silver_n` and `no_tuple_n` unchanged, `new_n = silver_n - no_tuple_n`, and `numTargetRowsUpdated` of the single tagged commit equals the pre-write `old_n` (or no commit and 0). If a guard fires, stop and return for a decision. Do not weaken it. New events between the probe and the run change the totals but not the identity.

The commit makes silver edges dirty. `NB_ENR_POI_INFO` and `NB_GLD_SRV_POI_INFO` recompute but read only `poi_id`, so their content does not change.

## 8. Gold node

Alternatives for an unknown source were fail, keep with null and warn, or drop. D-06 selected keep: dropping soft-deletes rows, and failing on the 3 known entity-less rows would stop the whole table.

The shape below also keeps the literal lines that existing tests assert: the two i18n selects, both `_require` lines, the null warning, and `ML_COLS[-1]`.

```python
GOOGLE = "google"
ML_COLS = ("poi_id", "lang", "time_to_spend", "best_time", "cost", "description",
           "poi_name", "review_summary", "experience")
OUT_COLS = (..., "experience", "story", "local_tips", "review_summary")
SOURCE_OTHER_WARN = "multi_lang_source_name_other"

def _text(name):
    """Giá trị gốc khi sau trim còn nội dung, ngược lại NULL."""
    return F.when(F.trim(F.col(name)) != "", F.col(name))

# build
_require(i18n, ("name",), "slv_pn_business_service_i18ns")
# both i18n selects: add F.col("name").alias("_name") before F.col("locale").alias("_loc")
google = F.coalesce(F.lower(F.trim(F.col("source_name"))) == GOOGLE, F.lit(False))
ctx.warn(SOURCE_OTHER_WARN, rows.where(F.col("source_name").isNotNull() & ~partner & ~google).count())
poi_name = F.when(partner, F.coalesce(_text("_name"), F.col("poi_name"))).when(google, F.col("poi_name"))
review_summary = F.when(google | partner, F.col("review_summary"))
p1 = (rows.withColumn("description", description).withColumn("experience", experience)
      .withColumn("poi_name", poi_name).withColumn("review_summary", review_summary).select(*OUT_COLS))

# _i18n_only select: replace the null poi_name, and add review_summary before "description"
_text("_name").alias("poi_name"), ..., F.lit(None).alias("review_summary"), ...
```

`multi_lang_source_name_null` stays and counts missing-entity and null-source rows. The new warning counts non-null other values, including blank. P2 keeps its cast through the P1 schema.

Write path is unchanged. `row_hash` gains a column, so the first run updates every live pipeline row once and PostgreSQL sync carries that volume once. Later unchanged runs update none. Cost: no new join or input, and one extra count.

## 9. Gold schema cell `srvmlrevpy`

Copy `oldpricepy` without its edge and price parts. Keep:

- `TABLE_COLS = {ML_FQ: [...]}`, the `oldpricepy` multi-lang list with `("review_summary", "STRING")` after `local_tips`.
- `NEW_COLS = {ML_FQ: [("review_summary", "STRING")]}`, `OWNER_COL = "load_origin"`, 90-minute flow lock, comparison by name and type, `_refresh_lock()` before the `ALTER`, position WARN, post-check, and `try/except/finally` with `raise failed from cleanup_exc`.

One `ALTER`, no row write, no config write. A rerun is a no-op. Run before publishing the node. If the node runs first, `ensure_target` appends the column at the end; the cell then warns and does not move it. Values stay correct because writes use names.

## 10. Legacy init

- `AI_TYPES`: add `"ref_review_summary": "string"`. A missing or wrong type stops before `EXEC`, the lock and any write.
- Preflight after the `oldpricepy` check: `ml_types.get("review_summary") != "string"` raises `chạy srvmlrevpy của NB_CREATE_DDL trước`. Required because `to_target` silently drops source columns that the target lacks.
- Stage `enriched`: add `ref_review_summary` to `ai_pin.select`.
- Stage `multi_lang`: insert after the `enr_one` join and before the row-count guard:

```python
rs = (ai.join(mp, (ai["_ai_id"] == mp["legacy_poi_id"]) & (ai["_ai_lang"] == mp["lang"]))
      .select(mp["poi_id"], mp["lang"], F.col("ref_review_summary").alias("_rs")))
rs_g = rs.groupBy("poi_id", "lang").agg(
    F.collect_set(F.when(F.trim(F.col("_rs")) != "", F.col("_rs"))).alias("_f"))
rs_one = rs_g.select("poi_id", "lang",
                     F.when(F.size("_f") == 1, F.col("_f").getItem(0)).alias("review_summary"))
ml_src = ml_src.join(rs_one, ["poi_id", "lang"], "left")
```

`collect_set` ignores null, so null and blank never compete, several distinct values give NULL, and no value gives NULL (D-03). The left join adds no key and the parent filter follows (D-07). It is a separate group: adding the column to the `(story, local_tips)` struct would turn existing values NULL when only the summary differs.

Counts in `summary["multi_lang"]`: `review_summary_conflict_n` (`size(_f) > 1`, expected 0 at pin 11726), `review_summary_filled_n` (after parent filter), and `review_summary_unplaced_n` (`rs_one` nonnull with no row in `ml_src`).

Rerun effects the runbook must state:

- The notebook has no stage filter. It writes map, info, multi-lang, review, media and amenity.
- `legacy_upsert_sql` updates every matching `LEGACY_INIT` row unconditionally, so `updated_at` changes even without a value change.
- Empty `p_pin_json` takes the latest legacy versions and may change other columns. Use the pins of the last accepted RUN. If its AI pin lacks the column, preflight stops and the user chooses a pin (11726 is the probed version). An unreadable version fails before write.
- `PLAN` first with the exact pins. `RUN` only after the user accepts the counts.

## 11. Ordering and concurrency

1. Silver patch and extract exclude each other through the enrichment watermark lock.
2. Gold patch, node and init exclude each other through the 30M flow lock. The node reads pinned silver, so a gold run concurrent with the backfill sees one side and the next recompute converges.
3. Order between node and init does not matter: the pipeline claims matched keys and the init predicate skips claimed keys.
4. Use NB_00 with `p_force_nodes = gld_srv_poi_multi_lang` after publishing the node. Code publication alone does not make an edge dirty. NB_00 owns the lock and pins, so do not run the node directly.

## 12. Failure, retry and recovery

| Failure | State left | Recovery |
|---|---|---|
| Registry seeded, patch not run | Multi-lang extract fails before MERGE | Run `enrmlnamepy`, rerun extract |
| Cell guard stops before write | No change | Report counts, do not edit the guard |
| `ALTER` committed, MERGE failed | Columns null | Rerun, `_old` is recomputed |
| One of two `ALTER` committed | One column present | Rerun, only the absent column is added |
| MERGE committed, response lost | Rows filled | Rerun, `_new` covers them, 0 updates |
| Silver post-check fails | Tagged commit exists | Keep extract stopped, compare `v_pre` with that commit, fix forward |
| Gold node fails before MERGE | Previous rows | Rerun through NB_00 |
| Init fails between tables | Earlier tables committed | Rerun with the same pins |
| Session dies holding a lock | Lock row held | Confirm the Spark session ended, then wait for expiry or release that exact owner |
| Extract ran with the old registry | New rows with null columns | Rerun the patch, exact tuple fills them |

## 13. Idempotency

Registry: replacement of one source. Extract: strict tuple. Backfill: exact tuple plus null predicate. Gold: primary key plus `row_hash`. Init: key plus `load_origin`. DDL: add only absent columns. A second execution changes no business value.

## 14. Observability and security

- `enrmlnamepy` prints pre and post counts, `v_pre`, `v_post` and updated rows. The node emits the existing warnings plus `multi_lang_source_name_other`. Init emits three new counts.
- Runbook aggregates: null, blank and filled counts of both columns by source class, P1/P2 and `load_origin`; duplicate `(poi_id, lang)` count.
- No names, review text or JSON in logs or results. No new permission. Legacy stays read-only and the target workspace guard stays.

## 15. Rollout, rollback and forward recovery

Rollout, DEV only. The agent runs nothing in Fabric.

1. Stop manual extract. Record versions of silver, gold and registry.
2. Publish `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV`.
3. Snapshot partner registry, run the `enrbrzcfgpy` prerequisites and cell, compare partner registry.
4. Run `enrmlnamepy` twice. The second run updates 0.
5. Run `srvmlrevpy`.
6. Publish the node. Run NB_00 with `p_force_nodes`. Run it again: no row change.
7. Publish init. `PLAN`, user acceptance, `RUN` with the same pins. Confirm pipeline rows did not change in that commit.

Rollback: restore notebooks and registry config together, then reseed. Keep the nullable columns. The old node returns gold `poi_name` to null and leaves `review_summary` at its last value on updated rows, which PostgreSQL and the API do not see. The old init writes `review_summary` NULL on `LEGACY_INIT` rows through `to_target`. Prefer forward recovery. Delta `RESTORE` only with no later commit and with extract and flow stopped: restoring silver alone can leave `ctrl_cdc_state` ahead of data.

## 16. Verification

| File | Change |
|---|---|
| `test_enr_extract_contract.py` | `test_silver_rewrite_targets_match_initial_ddl`: exclude exactly `enrmlnamepy.NEW_COLS` from expected multi-lang. `test_extract_preflight_patch_cols`: both tables, `PATCH_CELL`, gate before `ensure_target` |
| `test_enr_poi_contract.py` | `test_dest_portal_patch_cell`: tail is now `gldprdddlpy` followed by the four new cells. New `test_ml_name_review_patch_cell`: columns equal the initial DDL, registry paths, lease 780, stop-before-write order, exact tuple, null predicate, `NO_TUPLE_POI`, forbidden destructive tokens, parse options equal the lib |
| `test_initial_ddl_contract.py` | New `test_enr_multi_lang_name_review_registry`: paths, string, no rule, order, totals 11 and 34, silver and gold positions |
| `test_gld_srv_poi_contract.py` | `test_build_columns_match_ddl`: compare with `srvmlrevpy.TABLE_COLS`, and assert `oldpricepy` plus the one column. `test_multi_lang_experience_rule`: last four `OUT_COLS`. `test_multi_lang_mapping_targets`: drop tokens `chỉ DDL` and `mlsrcpy`. New `test_multi_lang_name_review_rule` and `test_multi_lang_review_patch_cell` |
| `test_srv_poi_serving_contract.py` | `GOLD_ONLY` and its exact-set assertion. `test_multi_lang_poi_name_across_layers`: replace the three null-write assertions with the new rule. PG and API assertions stay |
| `test_legacy_gold_poi_init_contract.py` | New `test_init_ml_review_summary`: type, preflight before `EXEC`, separate group, blank test, join before the guard, counts, no source filter, `story` struct unchanged |

Docs:

- `mapping_gld_srv_poi_multi_lang.md` 1.1: replace the `poi_name` NULL bullet, add both rules and the new warning, state that the extract writes silver `source_name` and the node does not read it. 1.2: `poi_name` row, and a new `review_summary` row after `local_tips` with `P2: null`.
- `mapping_legacy_gold_to_gld_srv.md` section 2: 17 columns, `review_summary` as row 12 and renumber; AI column allowlist.
- `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.md` sections 4 and 5: two paths, `""` kept, gate, backfill reason.
- `03_OPERATOR_GUIDE.md` 2.3, 2.12.4: rules and paths. Section 3 step 4: `full_reload` does not fill a new column of `brz_enrichment_result`, because its MERGE needs a strictly newer event. Add the init rerun pointer.
- `CTRL_TABLES_CONTEXT.md` section 5: 34 = 11 + 23, both paths, and correct the stale destination count and path. Section 10: new entry. Keep the historical 31.
- `01_DATA_MODEL.md` section 11: one sentence that points to the live mapping. The row stays proposed.

Commands:

```text
python -m pytest tests/test_enr_extract_contract.py tests/test_enr_poi_contract.py tests/test_initial_ddl_contract.py tests/test_gld_srv_poi_contract.py tests/test_srv_poi_serving_contract.py tests/test_legacy_gold_poi_init_contract.py -q
python -m pytest tests -q
python scripts/vv.py verify 20261130-enr-ml-poi-name-review-summary
```

Runtime acceptance:

- Backfill identity holds before and after, second run updates 0, duplicate keys 0.
- The zero-POI rows keep both silver and gold columns null.
- P2 `review_summary` filled count is 0. P1 google and partner equal silver null-safely.
- `multi_lang_source_name_other` is 0 and `multi_lang_source_name_null` is 3, unless new rows arrived.
- `LEGACY_INIT` blank `review_summary` count is 0, and no pipeline row changed in the init commit.

## 17. Implementation plan

Registry and DDL, extract gate, the two patch cells, gold node, init, tests, docs, runbook. The Main brief holds the edit rows. Main writes the section 15 steps to `runtime-runbook.md`.
