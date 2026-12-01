RESULT: PASS

## Main brief

### Decision
PASS. New rule `EPOCH_AUTO_TS` on 18 registry rows (nine tables x `src_created_at`, `src_updated_at`); boundaries per D-3.
Repair: one `INSERT OVERWRITE` per affected table. Source is a direct Parquet read of the pinned version (p2 D4), not `localCheckpoint` or `persist`, because those ask for the suspected statistics.
p2 proves the bad data, but not which parser throws (D1 passed; p1 shapes threw). The cell runs the p1 shapes before and after each rewrite and stops after the first table if they still throw.
Six of nine silver tables are unmeasured; the read-only plan run (`p_apply="false"`) is their gate.
No edit to `NB_SLV_PN_PRODUCT_SALE` or `NB_LIB_TRANSFORM_SLV_GLD`. Model design is not required.

### Invariants Main must preserve
- Nonzero tokens of at most 10 digits convert exactly as `EPOCH_S_TS`; exactly 13 digits are milliseconds.
- 11, 12 and 14+ digits become NULL and count as cast-null; `0` becomes NULL and does not.
- `EPOCH_S_TS`, `EPOCH_FN` and every registry row outside the 18 are unchanged.
- The rewrite changes only the two approved columns, only where `unix_seconds(v) > 9999999999`.
- Row count, keys, other columns, audit columns, table id, schema and properties stay identical.
- `ctrl_cdc_state`, extract position and edge watermarks are not written; only lock fields and `updated_at` of `wm_transform_partner_raw_data` change.
- No code sets `timeParserPolicy`.
- All nine plans pass before the first write; `p_apply="false"` writes nothing, not even the lock.
- Order: lib, registry, tables (posts first).
- A second apply run writes nothing except the lock row.

### Edit list
| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | `notebooks/NB_LIB_EXTRACT_RAWDATA.ipynb` | cell `2b674d7f`: `CONVERT_RULES`, `TIME_RULES` | Add `EPOCH_AUTO_TS`; not in `EPOCH_FN` | Heading `Rule` items 1-2 |
| 2 | same | cell `2b674d7f`: `UTC_SELF_CHECK` | Append seven cases | `Rule` item 3 |
| 3 | same | cell `2b674d7f`: `time_rule_sql` | Add the branch before `fn = EPOCH_FN[rule]` | `Rule` item 4, verbatim |
| 4 | same | cell `2b674d7f`: `unset_raw_sql` | Include the rule | `Rule` item 5 |
| 5 | same | markdown cell `6c534aea` | Add the rule to the list | Listed |
| 6 | `notebooks/NB_CREATE_DDL.ipynb` | cell `28e2be98` | 18 `rule` values to `EPOCH_AUTO_TS`. Not `product_attribute_value_translations`, `product_post_translations` or `validity_*` | Exactly 18 differ |
| 7 | same | cell `0f228dc1`: `KNOWN_RULES` | Add the rule | Validator accepts it |
| 8 | same | cell `0f228dc1`: `time_rules` | Add the rule | Validator enforces `timestamp` |
| 9 | same | new tail cells `pnepochmd`, `pnepochpy` | Save text under heading `Repair cell` verbatim, with stable ids | Last two cells; code parses |
| 10 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` | `init_cfg_partner` | Mirror row 6 byte for byte | `test_registry_configs_equal_create_ddl` passes |
| 11 | same | `init_registry_pure`: `KNOWN_RULES`, `time_rules` | Mirror rows 7-8 | Validator accepts it |
| 12 | `tests/test_l1_ts_contract.py` | `test_partner_epoch_rules_and_rename` | Add literal `AUTO_TABLES`; expect the new rule only there | Passes |
| 13 | same | seven new tests | Per heading `Local` | Pass |
| 14 | `tests/test_enr_poi_contract.py` | `test_dest_portal_patch_cell` | `ids[-10:]` with the two new ids appended | Passes |
| 15 | `docs/context/02_NAMING_CONVENTION.md` | `convert_rule` row (L147) | Add the rule | Present |
| 16 | `docs/context/03_OPERATOR_GUIDE.md` | rule table (L103-117) | Add one row with the three buckets | Present |
| 17 | `docs/context/NB_LIB_EXTRACT_RAWDATA.md` | §6 `CONVERT_RULES` | Add the rule | Present |
| 18 | `docs/context/mapping_slv_pn_product.md` | 18 field rows; intro L7; question 4 | New rule; measured result (10 and 13 digits) | Tables 6, 11 and hotel unchanged |
| 19 | `docs/context/mapping_slv_pn_product_l2.md` | question 4 | Keep open for `valid_from`/`valid_to`; cite 133 twelve-digit tokens | Not marked concluded |
| 20 | `docs/context/CTRL_TABLES_CONTEXT.md` | L310 | Scope extension: correct the `EPOCH_S_TS` sentence | Added to `scope.files` first |
| 21 | `docs/context/NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV.md` | L144 | Scope extension: same correction | Added to `scope.files` first |
| 22 | `.ai/tasks/20261201-product-sale-datetime-parse/decision.md` | D-2 | Correct "bảy bảng": six added plus three original, nine total | Matches `request.md` |
| 23 | `.ai/tasks/20261201-product-sale-datetime-parse/runtime-runbook.md` | whole file | Write heading `Runtime` steps in Vietnamese, plus rollback and escalation | Seven steps present |
| 24 | `.ai/tasks/20261201-product-sale-datetime-parse/resume.md` | whole file | Remove the stale "wait for scope choice"; say nine tables | Next action is current |

### Order and stop points
1. Do row 22, add the two files of rows 20-21 to `scope.files`, then rows 1-21.
2. Run local tests. Then `spark-runtime-reviewer` and `sql-data-reviewer`. Do rows 23-24.
3. User pauses FL_00 and GLD_30M, deploys the lib, and runs `assert_utc_format()` in DEV. **STOP, evidence** if it does not PASS: redeploy the previous lib; do not touch the registry.
4. User runs `pnepochpy` with `p_apply="false"` in a new session. **STOP, user decision:** review nine JSON lines and approve apply. Any issue stops here; do not shrink the table list silently.
5. User sets `p_apply="true"` and runs the cell (registry, posts, products, variants, then six tables).
6. **STOP** on any error:
   - Data post-check failed: keep both schedules paused. `RESTORE` needs user approval, only while no extract commit follows; it brings the failing files back.
   - Data correct, canary or statistics still bad: do not overwrite again. Follow `Statistics escalation` and return to architecture.
7. **STOP, evidence:** new-session checks, FL_00 once, the same checks again, GLD_30M once, second apply run. Save results under `evidence/results/`.
8. User resumes both schedules. No VACUUM on the nine tables before acceptance. Production needs separate approval.

### Tests and verification
Local:
- `python -m pytest tests/test_l1_ts_contract.py tests/test_initial_ddl_contract.py tests/test_enr_poi_contract.py -q`
- `python -m pytest tests -q`
- New in `tests/test_l1_ts_contract.py`: `test_epoch_auto_rule_sql`, `test_epoch_auto_self_check_cases`, `test_epoch_auto_zero_is_unset`, `test_epoch_auto_only_on_approved_columns`, `test_pn_epoch_repair_order`, `test_pn_epoch_repair_forbidden_tokens`, `test_pn_epoch_no_policy_change`.

Runtime (fresh DEV session, policy `EXCEPTION`):
- Apply prints `XONG`; each rewritten table has `canary_after` = `OK`.
- p1 section A statements return OK on the three tables; p2 C and D1 show zero bad.
- Plan run on all nine: only `SKIP` or `EMPTY`, canary `OK`, before and after one FL_00 run with `cast_null_rows` 0.
- GLD_30M: `slv_pn_product_sale` SUCCESS, then `gld_srv_product_offer` runs.
- Second apply adds no table or registry version.
- A passing gold node is not L1 proof: `NB_GLD_SRV_PRODUCT_OFFER.ipynb:62` sets `LEGACY`.

### Read only if needed
- `Rule`: rows 1-5 (required for the exact code).
- `Registry sources`: rows 6-8, 10-11.
- `Repair cell`: row 9 (required; verbatim code).
- `Local`: rows 12-14. `Docs`: rows 15-21. `Runtime`: row 23.
- `Findings that drive the design`: F2 and F3 for the canary and the direct read; F9 for row 22.
- `Partial failure`, `Statistics escalation`, `Rollback and forward recovery`: steps 3-8 and row 23.
- `Alternatives`: only if a reviewer questions the approach.

# Architecture: 20261201-product-sale-datetime-parse (round 2)

This document replaces round 1. Inputs are p1, p2 and decisions D-1, D-2, D-3.

Design in short: a new magnitude-aware rule `EPOCH_AUTO_TS` on 18 registry rows (nine tables, `src_created_at` and `src_updated_at`), and one value-only overwrite per table that needs it. The repair cell plans every table before any write and stops after the first table if the rewrite does not clear the failure.

`model-design.md` is not required. No table, column, type, grain or key changes, so `python scripts/vv.py run-author 20261201-product-sale-datetime-parse --kind model` is not a blocking step.

## Findings that drive the design

F1. **Projection does not avoid the failure.** In p1, business-only queries threw. `NodeContext.is_empty` runs `limit(1).count()` (`notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb:1014`), which is the p1 failing shape. `NB_SLV_PN_PRODUCT_SALE` and `NB_LIB_TRANSFORM_SLV_GLD` need no edit, although both are in `scope.files`.

F2. **The exact parser source is still not proven.**
- p2 D1 read every row under `EXCEPTION` without an error. The p1 shapes threw under the same policy.
- The Delta log text is `+58774-09-09T16:50:00.000Z`. The exception text is `58774-09-09 16:50:00.000000`. They are different serializations.
- p2 B shows Fabric extended statistics collect and inject set to true. A statistics store with its own text format fits all these facts. This is an inference.
- Consequence: clean rows and a clean Delta log do not prove that the failure is gone. The repair runs the p1 shapes as a canary before and after each rewrite. It stops after the first table if the canary still throws.

F3. **Materializing through Spark is avoidable and risky.** `localCheckpoint` and `persist` ask the optimized plan for statistics, which is the suspected failure point. p2 D4 (direct Parquet read of the pinned files) matched D1 on the three tables. Delta data files are immutable, so a D4 frame can feed the overwrite directly, with no materialization.

F4. **A MERGE reload is rejected.** In `build_merge_sql`, a delete event updates only `deleted` and `updated_at`. `deleted_n` is 0 on the three measured tables; the six added tables were not measured.

F5. **The wrong value is invertible.** `timestamp_seconds(n)` of a 13-digit `n` stores exactly `n` whole seconds. `timestamp_millis(unix_seconds(v))` recovers the instant. p2 shows `odd_*` = 0 on the three tables.

F6. **Six of nine silver tables have no p2 measurement**: features, stored range and key uniqueness are unknown. The `p_apply = "false"` run measures all nine and is a read-only stop point. Bronze token lengths are already proven for all nine (p2 E: only 10 and 13 digits).

F7. `NB_GLD_SRV_PRODUCT_OFFER.ipynb:62` sets policy `LEGACY`. A passing gold node is not proof about L1.

F8. No SLV, ENR or GLD notebook references `src_created_at` or `src_updated_at`, so no downstream table stores the wrong value. The sale and offer nodes are RECOMPUTE. The path that reads an older input version (`ctx.changed`) is used only by APPEND, so old unreadable versions are not read again.

F9. D-2 says seven added tables, but lists six added and three original tables. The correct total is nine, as in `request.md` and p2 E.

## Scope

- Rule `EPOCH_AUTO_TS` in `NB_LIB_EXTRACT_RAWDATA`.
- 18 registry rows, in both seed sources and in the live registry.
- A value-only rewrite of the affected tables among the nine.

## Non-goals

- `timeParserPolicy` in any notebook, including removal of the existing `LEGACY` line.
- Hotel tables, `valid_from`, `valid_to`, `validity_from`, `validity_to`.
- Old Delta versions. Time travel before the rewrite stays affected.
- CDC state, watermark position, table properties, and the Fabric statistics API.

## Invariants

1. A nonzero integer of magnitude at most 9999999999 converts exactly as `EPOCH_S_TS` does. Token `0` becomes NULL and is not cast-null.
2. Magnitude 1000000000000 to 9999999999999 (13 digits) converts as milliseconds.
3. 11, 12 and 14 or more digits become NULL and count as cast-null. `cast_null_policy = FAIL` stops the table before MERGE.
4. `EPOCH_S_TS`, `EPOCH_FN` and every registry row outside the 18 stay unchanged.
5. The rewrite changes only the two approved columns, and only where `unix_seconds(v) > 9999999999`.
6. Row count, key set, all other columns, audit columns, table id, schema and properties stay identical.
7. `ctrl_cdc_state`, the extract position and edge watermarks are not written. Only lock fields and `updated_at` of `wm_transform_partner_raw_data` change.
8. No code sets `timeParserPolicy`.
9. All nine plans pass before the first write. With `p_apply = "false"` the cell writes nothing, including the lock.
10. A second apply run writes nothing except the lock row.

## State ownership

| State | Owner | This task |
|---|---|---|
| Nine `slv_pn_product*` tables | `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV` | one overwrite per affected table, under the owner's lock |
| `ctrl_cfg_schema_registry` | seed cells | UPDATE of `convert_rule` on 18 rows; no reseed |
| CDC state, extract position | extract | not written |
| Edge watermarks | `NB_00_ORCHES_SLV_TO_GLD` | not written; the overwrite makes edges dirty |

`seed_registry` is not used: it replaces all partner rows and would erase live drift.

## Grain and keys

Unchanged. L1 grain is one source row and the key is `id`: `docs/context/mapping_slv_pn_product.md`, table headings 1 to 10. Each plan checks key uniqueness.

## Alternatives

| Question | Selected | Rejected |
|---|---|---|
| Where the conversion lives | New rule on 18 rows. Scoped, rolls back by registry row | Change `EPOCH_S_TS` (reaches hotel and other tables); `EPOCH_MS_TS` (sends 10-digit tokens to 1970); infer from envelope `ts_ms` (no benefit) |
| Boundary | Exactly 13 digits (D-3) | 11 to 13 digits: 12-digit tokens exist and have no measured unit |
| Repair write | `INSERT OVERWRITE` with the F5 inversion. All active files are replaced | `full_reload` MERGE (F4); drop and reload (loses deleted rows and TOAST values); `UPDATE ... WHERE` (may leave untouched files and their statistics); `saveAsTable` (can act as table replace) |
| Repair read | Direct Parquet of the pinned version | Plain Delta with `localCheckpoint` or `persist` (F3) |
| Statistics refresh | Overwrite, then canary. Escalate if it fails | Calling a Fabric statistics API or changing inject properties now: no evidence yet that it is needed or that the call works |

## Ordering

1. Pause FL_00 and GLD_30M.
2. Deploy `NB_LIB_EXTRACT_RAWDATA` and run `assert_utc_format()` in DEV.
3. Plan run.
4. Apply run: registry rows, then tables. `slv_pn_product_posts` is first because it is small and was proven to fail.
5. New-session check, FL_00 once, check again, GLD_30M once, resume.

Step 2 precedes step 4 because an old lib rejects an unknown rule with `ConfigError`. The registry precedes tables because an extract with the old rule writes the bad value again. An unfinished repair is still safe in this order.

## Transaction and commit boundaries

- One Delta commit for the registry UPDATE and one for each rewritten table. There is no cross-table transaction.
- A rewrite is valid only if its marked commit is version `v0 + 1`. Later commits may only be `OPTIMIZE` (autoCompact).
- A failed overwrite leaves the old snapshot.

## Idempotency

Rows already `EPOCH_AUTO_TS` count as done. A table is rewritten only if it has bad values or a five-digit year in its active Delta statistics. A repaired table satisfies neither. A table with clean data and a failing canary is not rewritten again: the cell raises and the statistics escalation applies.

## Concurrency

- Apply takes the extract lock with a 780-minute lease and refreshes it before every write. A lost lock stops the run.
- The head is compared with `v0` just before the overwrite. The lock and the pause cover the remaining gap, and `v1 == v0 + 1` detects an intrusion.
- Readers are safe through Delta snapshots.

## Retry and recovery

No automatic retry. Rerun the cell; finished tables skip. The lock is released in `finally` only when still owned. After a killed session, use the documented release UPDATE in `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV`.

## Partial failure

| Failure point | State | Action |
|---|---|---|
| Lib self-check fails | No registry or data change | Redeploy the previous lib |
| Plan issue on any table | No write | Stop and report. Do not shrink the table list without a user decision |
| After registry, before or between rewrites | New events correct, some old rows bad | Safe. Rerun |
| Data post-check fails | Wrong commit at head | Stop, keep schedules paused, use `Rollback and forward recovery` |
| Data correct, canary still throws | Rows and Delta log are correct, remaining tables untouched | Not data damage. Follow `Statistics escalation` |
| FL_00 raises `CastNullError` | No MERGE, position held | A token outside the proven range. Do not use `WARN`; collect its length |

### Statistics escalation

Keep GLD_30M paused. FL_00 may resume, because the new rule is correct. Do not repeat the overwrite. Collect from a new session: the full Java stack of `SELECT COUNT(*) FROM (SELECT * FROM lh_vv_silver.dbo.slv_pn_product_posts LIMIT 1)`, the table properties that start with `delta.`, and the `_delta_log` subdirectory names. Return to architecture. The stack names the parser, which is the missing part of F2.

## Observability

One JSON line per table: `v0`, rows, bad counts, bad in deleted rows, Delta statistics counts, canary before and after, status and new version. Statuses: `PLANNED`, `REWRITTEN`, `SKIP`, `EMPTY`. Commit marker: `PN_EPOCH_AUTO:<lock id>:<table>`. No business value is printed. The extract logs `cast_null_rows` in `ctrl_log_table_run`.

## Security

Counts, versions and numeric ranges only. No new permission and no credential.

## Rollout

DEV only. The apply run needs user approval after the plan output is reviewed. Production is a separate approval and needs its own plan run.

## Rollback and forward recovery

- Rule: set the 18 rows back to `EPOCH_S_TS`. Keep the lib. Reverting the lib first breaks the registry.
- Data: `RESTORE TABLE ... TO VERSION AS OF v0` by hand, with user approval, and only while no extract commit follows the repair commit. It brings the failing files back, so it protects data but does not restore service.
- Preferred: correct the cell and rewrite from `v0`.
- No VACUUM on the nine tables before runtime acceptance.

## Implementation plan

### Rule

`NB_LIB_EXTRACT_RAWDATA`, cell `2b674d7f` (constants and functions are all in this cell):

1. `CONVERT_RULES`: add `"EPOCH_AUTO_TS": None` with a short comment.
2. `TIME_RULES`: append `"EPOCH_AUTO_TS"`. Do not add it to `EPOCH_FN`.
3. `UTC_SELF_CHECK`: append these rows.

```python
    ("1791562801", "EPOCH_AUTO_TS", 1791562801000),
    ("1791562801123", "EPOCH_AUTO_TS", 1791562801123),
    ("9999999999", "EPOCH_AUTO_TS", 9999999999000),
    ("0", "EPOCH_AUTO_TS", None),
    ("17915628011", "EPOCH_AUTO_TS", None),
    ("179156280112", "EPOCH_AUTO_TS", None),
    ("17915628011234", "EPOCH_AUTO_TS", None),
```

4. `time_rule_sql`, immediately before `fn = EPOCH_FN[rule]`:

```python
    if rule == "EPOCH_AUTO_TS":
        n = f"{CAST_FN}({col} AS BIGINT)"
        return (f"CASE WHEN {n} = 0 THEN NULL "
                f"WHEN {n} BETWEEN -9999999999 AND 9999999999 THEN timestamp_seconds({n}) "
                f"WHEN {n} BETWEEN 1000000000000 AND 9999999999999 "
                f"OR {n} BETWEEN -9999999999999 AND -1000000000000 THEN timestamp_millis({n}) END")
```

5. `unset_raw_sql`: `if c.convert_rule in EPOCH_FN or c.convert_rule == "EPOCH_AUTO_TS":`. Without it, token `0` fails the table.

`is_time` and `can_cast_null` follow from `TIME_RULES` and the existing defaults. The rule is magnitude based, so leading zeros do not count as digits; p2 shows no such length.

Update the markdown cell `6c534aea` rule list.

### Registry sources

Cells `28e2be98` (`NB_CREATE_DDL`) and `init_cfg_partner` (`NB_SETUP_INITIAL_DDL`), byte-identical text: change `src_created_at` and `src_updated_at` of the nine tables only. The unchanged neighbors are easy to hit by mistake: `product_attribute_value_translations`, `product_post_translations`, and `validity_*` of `product_posts`.

`KNOWN_RULES` and `time_rules` gain `EPOCH_AUTO_TS` in cells `0f228dc1` and `init_registry_pure`.

### Repair cell

Append two cells at the end of `NB_CREATE_DDL`. Markdown `pnepochmd`:

```
# [THÊM 01/12] 20261201-product-sale-datetime-parse

Cell `pnepochpy` đổi 18 dòng registry sang `EPOCH_AUTO_TS` và sửa giá trị năm 58774 của chín bảng partner product. `p_apply = "false"` chỉ đọc. Deploy `NB_LIB_EXTRACT_RAWDATA` trước. Tạm dừng FL_00 và GLD_30M. Chạy trong session mới. Chạy lại không ghi thêm dữ liệu.
```

Code `pnepochpy`:

```python
# [THÊM 01/12] 20261201-product-sale-datetime-parse (D-1, D-2, D-3)
# Sửa giá trị src_created_at, src_updated_at bị đọc mili-giây thành giây. Không đổi cột khác, không đổi schema.
# Đọc thẳng file Parquet của version đã chốt: file Delta không đổi, và không hỏi thống kê của bảng.
import json
import uuid

p_apply = "false"
TABLES = (
    "slv_pn_product_posts", "slv_pn_products", "slv_pn_product_variants",
    "slv_pn_product_business_service_relation", "slv_pn_product_attributes",
    "slv_pn_product_attribute_values", "slv_pn_product_translations",
    "slv_pn_product_attribute_translations", "slv_pn_product_variant_translations",
)
COLS = {"src_created_at": "created_at", "src_updated_at": "updated_at"}
OLD_RULE = "EPOCH_S_TS"
NEW_RULE = "EPOCH_AUTO_TS"
LIMIT = 9999999999
SLV = "lh_vv_silver.dbo"
REG = "lh_vv_ctrl.dbo.ctrl_cfg_schema_registry"
WM = "lh_vv_ctrl.dbo.ctrl_mng_watermark"
WID = "wm_transform_partner_raw_data"
LEASE_MINUTES = 780
META_KEY = "spark.databricks.delta.commitInfo.userMetadata"
LOG_SCHEMA = "add struct<path:string,stats:string>, remove struct<path:string>"
LOCK = "pnepoch-" + uuid.uuid4().hex
held = False
REG_WHERE = (
    "src_schema = 'lh_vv_bronze.dbo' AND src_tbl = 'partner_raw_data' "
    f"AND trg_schema = '{SLV}' "
    "AND trg_tbl IN (" + ", ".join(f"'{t}'" for t in TABLES) + ") "
    "AND trg_column IN (" + ", ".join(f"'{c}'" for c in COLS) + ")"
)


def _detail(fq):
    return spark.sql(f"DESCRIBE DETAIL {fq}").first().asDict()


def _head(fq):
    return int(spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()["version"])


def _shape(fq):
    return [(f.name, f.dataType.simpleString(), f.nullable) for f in spark.table(fq).schema.fields]


def _direct(fq, version):
    base = spark.read.option("versionAsOf", version).table(fq)
    files = base.inputFiles()
    return (spark.read.schema(base.schema).parquet(*files) if files else None), len(files)


def _digest(names):
    parts = ", ".join(f"`{c}`, `{c}` IS NULL" for c in names)
    return f"CAST(coalesce(sum(CAST(xxhash64({parts}) AS DECIMAL(38,0))), 0) AS STRING)"


def _facts(df, shape):
    names = [name for name, _typ, _null in shape]
    times = [name for name, typ, _null in shape if typ == "timestamp"]
    bad_any = " OR ".join(f"coalesce(unix_seconds(`{c}`) > {LIMIT}, false)" for c in COLS)
    aggs = ["count(*) AS n", "count(DISTINCT id) AS keys",
            f"coalesce(sum(CASE WHEN deleted AND ({bad_any}) THEN 1 ELSE 0 END), 0) AS bad_deleted",
            _digest([c for c in names if c not in COLS]) + " AS other"]
    for c in times:
        u = f"unix_seconds(`{c}`)"
        aggs.append(f"coalesce(sum(CASE WHEN {u} > {LIMIT} THEN 1 ELSE 0 END), 0) AS bad_{c}")
        aggs.append(
            f"coalesce(sum(CASE WHEN {u} < 0 OR ({u} > {LIMIT} AND ("
            f"{u} NOT BETWEEN 1000000000000 AND 9999999999999 "
            f"OR unix_micros(`{c}`) <> {u} * 1000000)) THEN 1 ELSE 0 END), 0) AS odd_{c}")
    return df.selectExpr(*aggs).first().asDict()


def _convert(df, shape):
    return df.selectExpr(*[
        f"CASE WHEN unix_seconds(`{c}`) > {LIMIT} THEN timestamp_millis(unix_seconds(`{c}`)) ELSE `{c}` END AS `{c}`"
        if c in COLS else f"`{c}`" for c, _typ, _null in shape])


def _stats(location):
    """Thống kê Delta của file đang sống, đọc dạng chữ. Trả (số file, số file có năm 5 chữ số)."""
    log = spark.read.schema(LOG_SCHEMA).json(location.rstrip("/") + "/_delta_log/*.json")
    gone = log.where("remove IS NOT NULL").selectExpr("remove.path AS path")
    live = (log.where("add IS NOT NULL").selectExpr("add.path AS path", "add.stats AS stats")
            .join(gone, "path", "left_anti").dropDuplicates(["path"]))
    cond = " OR ".join(
        f"coalesce(get_json_object(stats, '$.maxValues.{c}') RLIKE '^[+]?[0-9]{{5}}-', false)" for c in COLS)
    row = live.selectExpr("count(*) AS n", f"coalesce(sum(CASE WHEN {cond} THEN 1 ELSE 0 END), 0) AS bad").first()
    return int(row["n"]), int(row["bad"])


def _canary(fq):
    """Hai dạng truy vấn đã ném lỗi ở p1. Lỗi khác lỗi parse thì ném tiếp."""
    spark.catalog.refreshTable(fq)
    for sql in (f"SELECT COUNT(*) AS n FROM (SELECT * FROM {fq} LIMIT 1)",
                f"SELECT COUNT(*) AS n, MIN(CAST(src_created_at AS STRING)) AS lo, "
                f"MAX(CAST(src_updated_at AS STRING)) AS hi FROM {fq}"):
        try:
            spark.sql(sql).collect()
        except Exception as exc:
            text = str(exc)
            if "PARSE_DATETIME_BY_NEW_PARSER" not in text and "Fail to parse" not in text:
                raise
            return text[:160]
    return "OK"


def _plan(name):
    fq = f"{SLV}.{name}"
    v0, detail, shape = _head(fq), _detail(fq), _shape(fq)
    p = {"table": name, "v0": v0, "issues": [], "status": "PLANNED"}
    df, n_files = _direct(fq, v0)
    p["stats_files"], p["stats_bad"] = _stats(detail["location"])
    p["canary"] = _canary(fq)
    if detail["partitionColumns"] or int(detail["minReaderVersion"]) != 1:
        p["issues"].append("partition_or_reader")
    if int(detail["numFiles"]) != n_files:
        p["issues"].append("num_files")
    types = {col: typ for col, typ, _null in shape}
    if any(types.get(c) != "timestamp" for c in COLS) or "id" not in types or types.get("deleted") != "boolean":
        p["issues"].append("columns")
    if any(typ.startswith(("map<", "array<", "struct<")) for typ in types.values()):
        p["issues"].append("complex_type")
    p["_detail"], p["_shape"] = detail, shape
    if df is None:
        p["status"] = "EMPTY"
        return p
    if p["issues"]:
        return p
    facts = _facts(df, shape)
    p["facts"] = facts
    if int(facts["keys"]) != int(facts["n"]):
        p["issues"].append("key")
    for key, value in facts.items():
        if key.startswith("odd_") and value:
            p["issues"].append(key)
        if key.startswith("bad_") and key != "bad_deleted" and key[4:] not in COLS and value:
            p["issues"].append(key)
    p["_frame"] = _convert(df, shape)
    p["_full"] = p["_frame"].selectExpr(_digest([c for c, _t, _n in shape]) + " AS d").first()["d"]
    if not p["stats_bad"] and not any(facts[f"bad_{c}"] for c in COLS):
        p["status"] = "SKIP"
    return p


def _plan_registry():
    rows = spark.sql(
        f"SELECT trg_tbl, trg_column, json_path, data_type, convert_rule, is_active FROM {REG} WHERE {REG_WHERE}"
    ).collect()
    keys = {(row["trg_tbl"], row["trg_column"]) for row in rows}
    if len(rows) != len(TABLES) * len(COLS) or len(keys) != len(rows):
        raise RuntimeError(f"registry có {len(rows)} dòng, cần {len(TABLES) * len(COLS)}")
    for row in rows:
        if (row["json_path"] != COLS[row["trg_column"]] or row["data_type"] != "timestamp"
                or not row["is_active"] or row["convert_rule"] not in (OLD_RULE, NEW_RULE)):
            raise RuntimeError(f"registry lệch: {row.asDict()}")
    other = spark.sql(
        f"SELECT count(*) AS n FROM {REG} WHERE convert_rule = '{NEW_RULE}' AND NOT ({REG_WHERE})").first()["n"]
    if other:
        raise RuntimeError(f"{NEW_RULE} có ở {other} dòng ngoài 18 dòng")
    return sum(1 for row in rows if row["convert_rule"] == OLD_RULE)


def _show(p):
    print(json.dumps({k: v for k, v in p.items() if not k.startswith("_")}, default=str, ensure_ascii=False))


def _touch_lock():
    spark.sql(f"""
    UPDATE {WM}
    SET lock_at = current_timestamp(), updated_at = current_timestamp()
    WHERE watermark_id = '{WID}' AND lock_exec_id = '{LOCK}'
    """)
    owner = spark.sql(f"SELECT lock_exec_id FROM {WM} WHERE watermark_id = '{WID}'").first()
    if not owner or owner["lock_exec_id"] != LOCK:
        raise RuntimeError(f"mất khoá {WID} trước khi ghi")


def _rewrite(p):
    fq = f"{SLV}.{p['table']}"
    shape = p["_shape"]
    meta = f"PN_EPOCH_AUTO:{LOCK}:{p['table']}"
    p["_frame"].createOrReplaceTempView("_v_pnepoch")
    cols = ", ".join(f"`{c}`" for c, _t, _n in shape)
    old_meta = spark.conf.get(META_KEY, None)
    _touch_lock()
    if _head(fq) != p["v0"]:
        raise RuntimeError(f"{fq} đã đổi version sau khi lập kế hoạch")
    spark.conf.set(META_KEY, meta)
    try:
        spark.sql(f"INSERT OVERWRITE TABLE {fq} SELECT {cols} FROM _v_pnepoch")
    finally:
        if old_meta is None:
            spark.conf.unset(META_KEY)
        else:
            spark.conf.set(META_KEY, old_meta)
    # Sau khi ghi
    newer = [row for row in spark.sql(f"DESCRIBE HISTORY {fq}").collect() if int(row["version"]) > p["v0"]]
    marked = [int(row["version"]) for row in newer if (row["userMetadata"] or "") == meta
              and row["operation"] != "OPTIMIZE"]
    if marked != [p["v0"] + 1]:
        raise RuntimeError(f"{fq}: commit đánh dấu {marked}, cần {p['v0'] + 1}")
    if any(int(row["version"]) != marked[0] and row["operation"] != "OPTIMIZE" for row in newer):
        raise RuntimeError(f"{fq}: có commit lạ sau kế hoạch")
    p["v1"] = marked[0]
    after, _files = _direct(fq, p["v1"])
    got = _facts(after, shape)
    full = after.selectExpr(_digest([c for c, _t, _n in shape]) + " AS d").first()["d"]
    detail = _detail(fq)
    problems = [key for key in ("n", "keys", "other") if got[key] != p["facts"][key]]
    problems += [key for key, value in got.items() if key.startswith(("bad_", "odd_")) and value]
    problems += ["full"] if full != p["_full"] else []
    problems += ["schema"] if _shape(fq) != shape else []
    problems += [key for key in ("id", "properties", "minReaderVersion", "minWriterVersion")
                 if detail[key] != p["_detail"][key]]
    if problems:
        raise RuntimeError(f"Sau khi ghi {fq}: {problems}")
    p["stats_files_after"], p["stats_bad_after"] = _stats(detail["location"])
    p["canary_after"] = _canary(fq)
    p["status"] = "REWRITTEN"
    _show(p)
    if p["stats_bad_after"] or p["canary_after"] != "OK":
        raise RuntimeError(f"{fq}: dữ liệu đúng nhưng thống kê còn lỗi; dừng, không ghi bảng tiếp theo")


if p_apply not in ("true", "false"):
    raise ValueError("p_apply phải là true hoặc false")
if spark.conf.get("spark.sql.legacy.timeParserPolicy").upper() != "EXCEPTION":
    raise RuntimeError("session không ở policy EXCEPTION: mở session mới")
try:
    if p_apply == "true":
        n_lock = spark.sql(f"SELECT count(*) AS n FROM {WM} WHERE watermark_id = '{WID}'").first()["n"]
        if n_lock != 1:
            raise RuntimeError(f"{WID} có {n_lock} dòng")
        held = True
        spark.sql(f"""
        UPDATE {WM}
        SET lock_exec_id = '{LOCK}', lock_at = current_timestamp(), updated_at = current_timestamp()
        WHERE watermark_id = '{WID}' AND (
            lock_exec_id IS NULL
            OR coalesce(lock_at < current_timestamp() - INTERVAL {LEASE_MINUTES} MINUTES, true))
        """)
        owner = spark.sql(f"SELECT lock_exec_id FROM {WM} WHERE watermark_id = '{WID}'").first()
        if not owner or owner["lock_exec_id"] != LOCK:
            raise RuntimeError(f"{WID} đang bị giữ")
    old_rules = _plan_registry()
    plans = [_plan(name) for name in TABLES]
    print(f"p_apply={p_apply} registry_old={old_rules}")
    for p in plans:
        _show(p)
    blocked = {p["table"]: p["issues"] for p in plans if p["issues"]}
    # Dừng trước khi ghi
    if blocked:
        raise RuntimeError(f"kế hoạch bị chặn: {blocked}")
    if p_apply == "true":
        if old_rules:
            _touch_lock()
            spark.sql(f"UPDATE {REG} SET convert_rule = '{NEW_RULE}' WHERE {REG_WHERE} AND convert_rule = '{OLD_RULE}'")
            if _plan_registry() != 0:
                raise RuntimeError("registry chưa đủ 18 dòng EPOCH_AUTO_TS")
        for p in plans:
            if p["status"] == "PLANNED":
                _rewrite(p)
        stuck = [p["table"] for p in plans if p["status"] in ("SKIP", "EMPTY") and p["canary"] != "OK"]
        if stuck:
            raise RuntimeError(f"dữ liệu sạch nhưng truy vấn p1 còn lỗi: {stuck}")
        print("XONG: " + json.dumps({p["table"]: p["status"] for p in plans}))
finally:
    if held:
        spark.sql(f"""
        UPDATE {WM}
        SET lock_exec_id = NULL, lock_at = NULL, updated_at = current_timestamp()
        WHERE watermark_id = '{WID}' AND lock_exec_id = '{LOCK}'
        """)
```

Notes for review:
- Delta statistics cover only commits with JSON log files. If `stats_files` differs from `numFiles`, the statistics count is incomplete; data checks and the canary still apply.
- A table whose last `id` is NULL fails the key check, because `count(DISTINCT id)` ignores NULL.
- The frame reads `v0` files while Delta writes new ones. Old files stay until VACUUM, so the source cannot change under the write.

### Docs

- `docs/context/03_OPERATOR_GUIDE.md` rule table and `docs/context/02_NAMING_CONVENTION.md` row: add `EPOCH_AUTO_TS` with the three buckets.
- `docs/context/NB_LIB_EXTRACT_RAWDATA.md` §6: add the rule.
- `docs/context/mapping_slv_pn_product.md`: the 18 field rows of the nine tables; question 4 becomes the measured result (10 and 13 digits on nine tables). Tables 6 and 11 and the hotel tables stay `EPOCH_S_TS`.
- `docs/context/mapping_slv_pn_product_l2.md` question 4 stays open: `hotel_rate_plans.valid_to` has 133 twelve-digit tokens with no measured unit.
- `docs/context/CTRL_TABLES_CONTEXT.md:310` and `docs/context/NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV.md:144` say every remaining numeric instant uses `EPOCH_S_TS`. Add both files to `scope.files` and correct one sentence in each.

## Verification

### Local

Replace the two rule branches of `test_partner_epoch_rules_and_rename` so that `src_created_at` and `src_updated_at` of `AUTO_TABLES` expect `EPOCH_AUTO_TS`, every other branch keeps its present expectation, and `EPOCH_AUTO_TS` joins the set in the last `elif` so that misuse elsewhere fails. `AUTO_TABLES` is a literal set of the nine names in the test file, not imported from the cell.

New tests in `tests/test_l1_ts_contract.py`:

| Test | Asserts |
|---|---|
| `test_epoch_auto_rule_sql` | Executes `time_rule_sql` from the cell AST with `CAST_FN = "CAST"`; the SQL has both boundaries, `timestamp_seconds` before `timestamp_millis`, and no `ELSE`; output of `EPOCH_S_TS` equals the present string literally |
| `test_epoch_auto_self_check_cases` | `UTC_SELF_CHECK` has the seven rows; `EPOCH_FN` keys are the three old rules; the rule is in `TIME_RULES` and `CONVERT_RULES` |
| `test_epoch_auto_zero_is_unset` | `unset_raw_sql` is not `"false"` for the rule and is `"false"` for `ISO_UTC_TS` |
| `test_epoch_auto_only_on_approved_columns` | Flattened partner rows with the rule are exactly nine tables times two columns; both registry validators contain the name in `KNOWN_RULES` and `time_rules` |
| `test_pn_epoch_repair_order` | Cell parses; `TABLES` set equals `AUTO_TABLES`; `COLS`; lease 780; `p_apply = "false"`; in the main block: policy check, lock, `_plan_registry()`, plans, `Dừng trước khi ghi`, registry UPDATE, `_rewrite(p)`, `finally:`. In `_rewrite`: `_touch_lock()`, `_head(fq) !=`, `INSERT OVERWRITE`, `Sau khi ghi` |
| `test_pn_epoch_repair_forbidden_tokens` | Non-comment code has none of `DROP`, `TRUNCATE`, `RESTORE`, `VACUUM`, `saveAsTable`, `MERGE INTO`, `full_reload`, `ctrl_cdc_state`, `overwriteSchema`, `localCheckpoint`, `persist(`, `conf.set("spark.sql.legacy` |
| `test_pn_epoch_no_policy_change` | No `conf.set` of `timeParserPolicy` in the extract lib, the partner extract, `NB_SLV_PN_PRODUCT_SALE` or `NB_CREATE_DDL` |

`tests/test_enr_poi_contract.py::test_dest_portal_patch_cell`: the pinned tail becomes `ids[-10:]`, with `pnepochmd` and `pnepochpy` appended. Add both cells with stable `id` fields.

### Runtime

Record these steps in `runtime-runbook.md`.

1. Deployed lib: `assert_utc_format()` prints PASS.
2. Plan run: nine JSON lines, no issue, `registry_old=18`. Posts, products and variants show bad counts consistent with p2 or explained by later extracts.
3. Apply run: `XONG`. Every `PLANNED` table becomes `REWRITTEN` with `canary_after` `OK`.
4. New session, policy `EXCEPTION`: run p1 section A statements for the three tables. Each returns OK. Run p2 sections C and D1: zero bad. Run the cell with `p_apply = "false"`: every table `SKIP` or `EMPTY`, canary `OK`.
5. FL_00 once: SUCCESS and `cast_null_rows` 0 on the nine tables. Repeat step 4. This proves that the extract does not write the defect again. If no new event arrived for a table, record that; step 1 then carries the rule proof.
6. GLD_30M once: `slv_pn_product_sale` SUCCESS, and `gld_srv_product_offer` starts and ends SUCCESS. The L1 proof is step 4, not the gold result (F7).
7. Idempotency: a second apply run adds no table version and no registry version.
