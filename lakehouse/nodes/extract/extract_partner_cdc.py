FABRIC_NOTEBOOK_NAME = 'NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV'
FABRIC_NOTEBOOK_KIND = 'extract'
FABRIC_RUN_LIBRARY = 'NB_LIB_EXTRACT_RAWDATA'

# %% parameters id=f6c1e91a
pl_name                 = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00"
run_id                  = ""
src_schema              = "lh_vv_bronze.dbo"
src_tbl                 = "partner_raw_data"
overlap_minutes         = 10
allow_full_scan         = True
max_parallel            = 12
max_retries             = 1
table_filter            = ""
full_reload             = False
dry_run                 = False
stop_on_failure         = False
cast_null_policy        = "FAIL"
running_timeout_minutes = 780

# %% cell id=309d4772
import uuid
from functools import reduce

from pyspark import StorageLevel
from pyspark.sql.window import Window

VALID_OPS      = ("c", "r", "u", "d")
UPSERT_OPS     = ("c", "r", "u")
TOAST_SENTINEL = "__debezium_unavailable_value"
IGNORE_REASONS = ("TOMBSTONE", "OP_TRUNCATE", "OP_MESSAGE", "UNCONFIGURED", "OUT_OF_SCOPE")
SOURCE_FIELDS  = ("schema", "table", "db", "ts_ms", "lsn")

ORDER_ASC = [F.col("_cdc_ts_ms").asc(), F.col("_cdc_lsn").asc_nulls_first(),
             F.col("_raw_ingested_at").asc(), F.col("_is_delete").asc()]
ORDER_DESC = [F.col("_cdc_ts_ms").desc(), F.col("_cdc_lsn").desc_nulls_last(),
              F.col("_raw_ingested_at").desc(), F.col("_is_delete").desc()]

try:
    NB_NAME = notebookutils.runtime.context.get("currentNotebookName") or "NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV"
except Exception:
    NB_NAME = "NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV"

# %% cell id=f68e3e2a
def objects_cond(objects) -> Column:
    """Event thuộc 1 trong các (schema, bảng); schema None = khớp mọi schema.
    Vd objects_cond({("public", "products")}) -> concat_ws('.', _src_object_schema, _src_object) IN ('public.products')"""
    with_schema = sorted(f"{s}.{o}" for s, o in objects if s is not None)
    no_schema = sorted(o for s, o in objects if s is None)
    cond = F.lit(False)
    if with_schema:
        cond = cond | F.concat_ws(".", "_src_object_schema", "_src_object").isin(with_schema)
    if no_schema:
        cond = cond | F.col("_src_object").isin(no_schema)
    return cond

def read_raw(ctx: RunContext) -> DataFrame:
    """4 cột Debezium + thời điểm ingest (_raw_ingested_at) của phần raw cần xử lý.
    Mặc định VERSION: chỉ đọc file được thêm trong các commit (last_src_version, version đã chốt] — không quét cả bảng.
    Cách đọc thực tế + lý do ghi vào ctx.read_mode / ctx.read_note."""
    return read_incremental(ctx, ["before", "after", "source", "op"], "_raw_ingested_at")

def classify_events(raw: DataFrame, scope_objects, configured_objects) -> DataFrame:
    """Gắn _status: VALID | IGNORED (chỉ đếm) | REJECTED (ghi ctrl_cdc_reject), _reason, _reject_detail.
    Luật áp theo thứ tự, luật khớp đầu tiên quyết định. Đổi tên cột payload sang tiền tố "_" để không trùng cột nghiệp vụ."""
    df = raw.withColumn("_s", parse_json_strings(F.col("source"), SOURCE_FIELDS)).select(
        F.col("before").alias("_before"), F.col("after").alias("_after"),
        F.col("source").alias("_source"), F.col("op").alias("_op"), "_raw_ingested_at",
        F.col("_s.schema").alias("_src_object_schema"),
        F.col("_s.table").alias("_src_object"),
        F.col("_s.db").alias("_src_db"),
        F.expr("TRY_CAST(_s.ts_ms AS BIGINT)").alias("_cdc_ts_ms"),
        F.expr("TRY_CAST(_s.lsn AS BIGINT)").alias("_cdc_lsn"),
    )
    op, before, after = F.col("_op"), F.col("_before"), F.col("_after")

    def blank(c: Column) -> Column:
        return F.trim(c) == ""

    rules = [
        (op.isNull() & before.isNull() & after.isNull(), "TOMBSTONE", None),
        (op == "t", "OP_TRUNCATE", None),
        (op == "m", "OP_MESSAGE", None),
        (op.isNull() | ~op.isin(*VALID_OPS), "INVALID_PAYLOAD",
         F.concat(F.lit("op không hợp lệ: "), F.coalesce(op, F.lit("NULL")))),
        (F.col("_src_object").isNull(), "INVALID_PAYLOAD", F.lit("thiếu source.table")),
        (~objects_cond(configured_objects), "UNCONFIGURED", None),
        (~objects_cond(scope_objects), "OUT_OF_SCOPE", None),
        (op.isin(*UPSERT_OPS) & after.isNull(), "INVALID_PAYLOAD", F.lit("thiếu after")),
        (op.isin(*UPSERT_OPS) & blank(after), "INVALID_PAYLOAD", F.lit("after rỗng")),
        ((op == "d") & before.isNull(), "INVALID_PAYLOAD", F.lit("thiếu before")),
        ((op == "d") & blank(before), "INVALID_PAYLOAD", F.lit("before rỗng")),
        (F.col("_cdc_ts_ms").isNull(), "MISSING_EVENT_ORDER", F.lit("thiếu source.ts_ms")),
        (F.col("_raw_ingested_at").isNull(), "MISSING_RAW_CURSOR", F.lit("thiếu thời điểm ingest")),
    ]
    reason, detail = F.lit(None).cast("string"), F.lit(None).cast("string")
    for cond, r, d in reversed(rules):
        reason = F.when(cond, F.lit(r)).otherwise(reason)
        detail = F.when(cond, d if d is not None else F.lit(None).cast("string")).otherwise(detail)

    df = (
        df.withColumn("_reason", reason)
          .withColumn("_reject_detail", detail)
          .withColumn("_status", F.when(F.col("_reason").isNull(), "VALID")
                                  .when(F.col("_reason").isin(*IGNORE_REASONS), "IGNORED")
                                  .otherwise("REJECTED"))
    )
    for c in ("_before", "_after", "_source"):
        df = df.withColumn(c, F.when(F.col("_status") != "IGNORED", F.col(c)))
    return df

def profile_events(classified: DataFrame) -> Profile:
    """1 job: đếm theo trạng thái/lý do/bảng nguồn + max thời điểm ingest của mọi dòng đã đọc (kể cả IGNORED)."""
    rows = (
        classified.groupBy("_status", "_reason", "_src_object_schema", "_src_object")
        .agg(F.count(F.lit(1)).alias("n"), F.max("_raw_ingested_at").alias("max_ts"))
        .collect()
    )
    p = Profile()
    for r in rows:
        n = r["n"]
        p.read_rows += n
        if r["max_ts"] is not None and (p.watermark_to is None or r["max_ts"] > p.watermark_to):
            p.watermark_to = r["max_ts"]
        if r["_status"] == "VALID":
            p.valid_rows += n
            key = (r["_src_object_schema"], r["_src_object"])
            p.valid_by_src[key] = p.valid_by_src.get(key, 0) + n
        elif r["_status"] == "IGNORED":
            p.ignored_rows += n
            label = ".".join(x for x in (r["_src_object_schema"], r["_src_object"]) if x) or "(null)"
            bucket = p.ignored_detail.setdefault(r["_reason"], {})
            bucket[label] = bucket.get(label, 0) + n
        else:
            p.rejected_rows += n
    return p

def reject_rows(df: DataFrame, ctx: RunContext, reason: Column, detail: Column,
                trg_schema=None, trg_tbl=None) -> DataFrame:
    """Chuẩn hoá event lỗi theo schema ctrl_cdc_reject. event_hash = sha2(concat_ws U+0001, coalesce(_source,_op,_before,_after), 256)
    giúp không ghi trùng khi cùng event được đọc lại (overlap).
    trg_schema/trg_tbl: chuỗi (reject theo bảng) hoặc Column (reject phân loại, tra theo bảng nguồn — xem target_of)."""
    def as_col(v) -> Column:
        return v if isinstance(v, Column) else F.lit(v).cast("string")

    now = F.current_timestamp()
    payload = [F.coalesce(F.col(c), F.lit("")) for c in ("_source", "_op", "_before", "_after")]
    return df.select(
        F.sha2(F.concat_ws("\u0001", *payload), 256).alias("event_hash"),
        F.lit(ctx.pl_name).alias("pl_name"),
        F.lit(ctx.src_schema).alias("src_schema"),
        F.lit(ctx.src_tbl).alias("src_tbl"),
        F.col("_src_object").alias("src_object"),
        F.col("_src_db").alias("src_db"),
        as_col(trg_schema).alias("trg_schema"),
        as_col(trg_tbl).alias("trg_tbl"),
        F.col("_op").alias("cdc_op"),
        F.lit(None).cast("string").alias("entity_key"),
        F.col("_cdc_ts_ms").alias("cdc_ts_ms"),
        F.col("_cdc_lsn").alias("cdc_lsn"),
        F.col("_raw_ingested_at").alias("raw_ingested_at"),
        reason.alias("reject_reason"),
        detail.alias("reject_detail"),
        F.col("_before").alias("before_payload"),
        F.col("_after").alias("after_payload"),
        F.col("_source").alias("source_payload"),
        F.lit(ctx.run_id).alias("first_run_id"),
        F.lit(ctx.run_id).alias("last_run_id"),
        F.lit(1).alias("reject_count"),
        now.alias("first_rejected_at"),
        now.alias("last_rejected_at"),
        F.lit(False).alias("is_resolved"),
        F.lit(None).cast("timestamp").alias("resolved_at"),
    )

# %% cell id=c237e0de
def build_table_typed(spec: TableSpec, valid_df: DataFrame) -> DataFrame:
    """Event của 1 bảng sau bước parse JSON, chuyển kiểu, gắn _key_null/_entity_key/_is_delete và xoá payload thừa."""
    payload = F.when(F.col("_op") == "d", F.col("_before")).otherwise(F.col("_after"))
    top_paths = [c.json_path for c in spec.columns if "." not in c.json_path]

    def raw_value(c: ColumnSpec) -> Column:
        if "." in c.json_path:
            return F.get_json_object(payload, f"$.{c.json_path}")
        return F.col("_p").getField(c.json_path)

    def typed_value(c: ColumnSpec) -> Column:
        value = F.expr(convert_sql(c.raw_col, c.data_type, c.convert_rule))
        if c.is_toast and not c.is_key:
            value = F.when(F.col(c.raw_col) == F.lit(TOAST_SENTINEL), F.lit(None).cast(c.data_type)).otherwise(value)
        return value.alias(c.name)

    def cast_null_flag(c: ColumnSpec) -> Column:
        return (F.col(c.raw_col).isNotNull() & (F.col(c.raw_col) != F.lit(TOAST_SENTINEL))
                & ~F.expr(unset_raw_sql(c))
                & F.col(c.name).isNull()).alias(f"_cn__{c.name}")

    def unavailable_flag(c: ColumnSpec) -> Column:
        return F.coalesce(F.col(c.raw_col) == F.lit(TOAST_SENTINEL), F.lit(False)).alias(f"_unavailable__{c.name}")

    toast = set(spec.toast_cols)

    meta = ["_op", "_before", "_after", "_source", "_src_object", "_src_db",
            "_cdc_ts_ms", "_cdc_lsn", "_raw_ingested_at"]
    raw_cols = [c.raw_col for c in spec.columns]
    df = (
        valid_df.where((F.col("_src_object") == spec.src_object)
                       & (F.lit(spec.src_object_schema is None)
                          | (F.col("_src_object_schema") == F.lit(spec.src_object_schema))))
        .select(*meta, parse_json_strings(payload, top_paths).alias("_p"))
        .select(*meta, is_json_corrupt(F.col("_p"), payload).alias("_parse_failed"),
                *[raw_value(c).alias(c.raw_col) for c in spec.columns])
        .select(*meta, "_parse_failed", *raw_cols, *[typed_value(c) for c in spec.columns])
        .select(*meta, "_parse_failed", *[c.name for c in spec.columns],
                *[cast_null_flag(c) for c in spec.columns if c.can_cast_null],
                *[F.expr(unset_raw_sql(c)).alias(f"_unset__{c.name}")
                  for c in spec.columns if c.is_time and c.convert_rule != "ISO_UTC_TS"],
                *[unavailable_flag(c) for c in spec.columns if c.name in toast])
    )

    keys = spec.key_cols
    key_null = F.col("_parse_failed") | reduce(
        lambda a, b: a | b, [F.col(k).isNull() | (F.trim(F.col(k).cast("string")) == "") for k in keys])
    entity_key = (F.col(keys[0]).cast("string") if len(keys) == 1
                  else F.concat_ws("|", *[F.col(k).cast("string") for k in keys]))
    df = (
        df.withColumn("_key_null", key_null)
          .withColumn("_entity_key", F.when(~F.col("_key_null"), entity_key))
          .withColumn("_is_delete", F.when(F.col("_op") == "d", 1).otherwise(0))
    )
    for c in ("_before", "_after", "_source"):
        df = df.withColumn(c, F.when(F.col("_key_null"), F.col(c)))
    return df

def attach_table_state(typed_df: DataFrame, table_state_df: Optional[DataFrame]) -> DataFrame:
    """Gắn cờ _is_stale và _applicable từ tập state đã lọc theo bảng."""
    if table_state_df is None:
        df = typed_df
        is_stale = F.lit(False)
    else:
        st = table_state_df.select("_st_key", "_st_order")
        df = typed_df.join(st, F.col("_entity_key") == F.col("_st_key"), "left")
        is_stale = F.col("_st_key").isNotNull() & ~(event_order() > F.col("_st_order"))
    df = (
        df.withColumn("_is_stale", ~F.col("_key_null") & F.coalesce(is_stale, F.lit(False)))
          .withColumn("_applicable", ~F.col("_key_null") & ~F.col("_is_stale"))
    )
    return df.drop("_st_key", "_st_order")

def build_table_events(spec: TableSpec, valid_df: DataFrame, state_df: Optional[DataFrame]) -> DataFrame:
    """Event của 1 bảng -> 1 dòng/event với cột đã chuyển kiểu và các cờ:
    _parse_failed (payload không phải JSON hợp lệ), _key_null (reject), _is_stale (cũ hơn hoặc bằng state),
    _applicable (được áp dụng), _cn__<cột> (giá trị có ở raw nhưng thành NULL do chuyển kiểu),
    _unavailable__<cột TOAST> (raw là giá trị thay thế __debezium_unavailable_value; luôn true/false, không NULL)."""
    typed = build_table_typed(spec, valid_df)
    st = None
    if state_df is not None:
        st = (state_df.where((F.col("trg_schema") == spec.trg_schema) & (F.col("trg_tbl") == spec.trg_tbl))
                      .select("_st_key", "_st_order"))
    return attach_table_state(typed, st)

def table_stats(spec: TableSpec, events: DataFrame, use_collect_set: bool = False) -> dict:
    """1 job cho toàn bộ số đếm của bảng (input, reject, cũ, áp dụng, upsert, xoá, entity, NULL do chuyển kiểu/cột)."""
    applicable = F.col("_applicable")

    def as_int(cond: Column) -> Column:
        return F.sum(F.when(cond, 1).otherwise(0))

    entity_expr = (
        F.size(F.collect_set(F.when(applicable, F.col("_entity_key"))))
        if use_collect_set
        else F.countDistinct(F.when(applicable, F.col("_entity_key")))
    )
    aggs = [
        F.count(F.lit(1)).alias("input_rows"),
        as_int(F.col("_key_null")).alias("rejected_rows"),
        as_int(F.col("_is_stale")).alias("stale_rows"),
        as_int(applicable).alias("applicable_rows"),
        as_int(applicable & (F.col("_op") != "d")).alias("upsert_event_rows"),
        as_int(applicable & (F.col("_op") == "d")).alias("delete_event_rows"),
        entity_expr.alias("entity_rows"),
    ]
    aggs += [as_int(applicable & F.col(f"_cn__{c.name}")).alias(f"_cn__{c.name}")
             for c in spec.columns if c.can_cast_null]
    aggs += [as_int(applicable & F.col(f"_unset__{c.name}")).alias(f"_unset__{c.name}")
             for c in spec.columns if c.is_time and c.convert_rule != "ISO_UTC_TS"]
    row = events.agg(*aggs).first().asDict()
    return {k: int(v or 0) for k, v in row.items()}

def resolve_latest(spec: TableSpec, events: DataFrame) -> DataFrame:
    """Event được áp dụng -> 1 dòng/entity.
    Cột TOAST: giá trị của event gần nhất CÓ cung cấp giá trị (không phải giá trị thay thế, không phải event xoá),
    kể cả NULL thật -> bọc struct để last(ignorenulls) không bỏ qua NULL thật. _has_value__<cột> = false khi mọi
    event trong batch chỉ có giá trị thay thế (MERGE giữ giá trị đích). Cột khác: theo event mới nhất.
    Event xoá bị loại khỏi bước điền: before của event xoá (REPLICA IDENTITY DEFAULT) có thể chỉ có cột khoá."""
    if spec.toast_cols:
        w_fill = (Window.partitionBy("_entity_key").orderBy(*ORDER_ASC)
                  .rowsBetween(Window.unboundedPreceding, Window.currentRow))
        known = {c: F.last(F.when(~F.col(f"_unavailable__{c}") & (F.col("_op") != "d"),
                                  F.struct(F.col(c).alias("value"))),
                           ignorenulls=True).over(w_fill)
                 for c in spec.toast_cols}
        events = events.select(*[F.col(x) for x in events.columns if x not in known],
                               *[k.alias(f"_known__{c}") for c, k in known.items()])
        events = events.select(*[F.col(x) for x in events.columns if not x.startswith("_known__")],
                               *[F.col(f"_known__{c}").getField("value").alias(c) for c in known],
                               *[F.col(f"_known__{c}").isNotNull().alias(f"_has_value__{c}") for c in known])
    w_last = Window.partitionBy("_entity_key").orderBy(*ORDER_DESC)
    return events.withColumn("_rn", F.row_number().over(w_last)).where("_rn = 1").drop("_rn")

def build_merge_sql(spec: TableSpec, target: str, view: str, merge_clock: str) -> str:
    """Câu MERGE. created_at chỉ ghi khi INSERT. updated_at ghi mọi nhánh UPDATE và INSERT bằng đồng hồ của câu lệnh.
    Cột TOAST: s._has_value__<cột> = true -> lấy nguồn (kể cả NULL thật); false -> giữ đích."""
    if not UTC_TS_RE.fullmatch(merge_clock):
        raise ConfigError(f"đồng hồ MERGE không đúng dạng: {merge_clock}")
    clock = f"to_utc_timestamp(CAST('{merge_clock}' AS TIMESTAMP), current_timezone())"
    toast = set(spec.toast_cols)
    on = " AND ".join(f"t.`{k}` = s.`{k}`" for k in spec.key_cols)
    updates = [
        (f"t.`{c.name}` = CASE WHEN s.`_has_value__{c.name}` THEN s.`{c.name}` ELSE t.`{c.name}` END"
         if c.name in toast else f"t.`{c.name}` = s.`{c.name}`")
        for c in spec.columns if not c.is_key
    ]
    updates += ["t.`deleted` = false", "t.`_source_db` = s.`_src_db`", f"t.`updated_at` = {clock}"]
    tech_expr = {"deleted": "false", "_source_db": "s.`_src_db`", "created_at": clock, "updated_at": clock}
    tech_names = [n for n, _ in TECH_COLUMNS]
    if set(tech_expr) != set(tech_names):
        raise ConfigError(f"cột kỹ thuật MERGE lệch TECH_COLUMNS: {sorted(tech_expr)} / {tech_names}")
    insert_cols = [f"`{c.name}`" for c in spec.columns] + [f"`{n}`" for n in tech_names]
    insert_vals = [f"s.`{c.name}`" for c in spec.columns] + [tech_expr[n] for n in tech_names]
    sep = ",\n        "
    return (
        f"MERGE INTO {target} AS t\n"
        f"USING {view} AS s\n"
        f"ON {on}\n"
        f"WHEN MATCHED AND s.`_cdc_op` = 'd' THEN UPDATE SET\n"
        f"        t.`deleted` = true,\n        t.`updated_at` = {clock}\n"
        f"WHEN MATCHED THEN UPDATE SET\n        {sep.join(updates)}\n"
        f"WHEN NOT MATCHED AND s.`_cdc_op` <> 'd' THEN INSERT\n"
        f"        ({', '.join(insert_cols)})\n"
        f"        VALUES ({', '.join(insert_vals)})"
    )

def merge_into_target(spec: TableSpec, latest: DataFrame, ctx: RunContext) -> tuple:
    """MERGE dòng mới nhất mỗi entity vào bảng đích -> (inserted, updated)."""
    merge_clock = utc_ts_text(utc_now())
    source = latest.select(*[c.name for c in spec.columns], *[f"_has_value__{c}" for c in spec.toast_cols],
                           F.col("_op").alias("_cdc_op"), "_src_db")
    return run_merge(source, spec.fq_name, lambda target, view: build_merge_sql(spec, target, view, merge_clock),
                     f"_v_{ctx.exec_id[:8]}_{spec.trg_tbl}")

def _run_table(res: TableResult, valid_df: DataFrame, state_df: Optional[DataFrame], ctx: RunContext,
               row_bound: Optional[int] = None) -> None:
    """Các bước của 1 bảng; ghi kết quả vào res. Lỗi -> raise cho process_table xử lý."""
    spec = res.spec
    note = ensure_target(spec, ctx.dry_run)
    if note:
        log(note, wave=res.wave, table=spec.trg_tbl)

    typed = build_table_typed(spec, valid_df).persist(StorageLevel.MEMORY_AND_DISK)
    res.cached.append(typed)
    table_st = prune_table_state(spec, typed, state_df, res.cached, row_bound)
    events = attach_table_state(typed, table_st).persist(StorageLevel.MEMORY_AND_DISK)
    res.cached.append(events)
    use_collect_set = (
        spec.load_mode in ("CDC", "DOC")
        and row_bound is not None
        and row_bound <= MICRO_BATCH_MAX_ROWS
    )
    stats = table_stats(spec, events, use_collect_set=use_collect_set)
    release_cached_frames(res.cached, keep=(events,))
    for k in ("input_rows", "rejected_rows", "stale_rows", "applicable_rows",
              "entity_rows", "upsert_event_rows", "delete_event_rows"):
        setattr(res, k, stats[k])
    res.cast_null_detail = {k[len("_cn__"):]: v for k, v in stats.items() if k.startswith("_cn__") and v}
    res.cast_null_rows = sum(res.cast_null_detail.values())
    if res.cast_null_detail:
        if ctx.cast_null_policy == "FAIL":
            raise CastNullError(
                f"{res.cast_null_rows} giá trị thành NULL khi chuyển kiểu {res.cast_null_detail}. Sửa data_type/"
                f"convert_rule trong ctrl_cfg_schema_registry rồi chạy lại bình thường; hoặc chấp nhận NULL: chạy "
                f"cast_null_policy = WARN")
        log(f"giá trị thành NULL khi chuyển kiểu: {res.cast_null_detail}", "WARN", res.wave, spec.trg_tbl)
    unset_detail = {k[len("_unset__"):]: v for k, v in stats.items() if k.startswith("_unset__") and v}
    if unset_detail:
        log(f"epoch 0 -> NULL: {unset_detail}", "INFO", res.wave, spec.trg_tbl)

    if res.rejected_rows:
        missing_keys = F.concat_ws(",", *[F.when(F.col(k).isNull() | (F.trim(F.col(k).cast("string")) == ""), F.lit(k))
                                          for k in spec.key_cols])
        parse_failed = F.col("_parse_failed")
        res.reject_df = reject_rows(
            events.where("_key_null"), ctx,
            F.when(parse_failed, F.lit("INVALID_PAYLOAD")).otherwise(F.lit("MISSING_ENTITY_KEY")),
            F.when(parse_failed, F.lit("before/after không phải JSON hợp lệ"))
             .otherwise(F.concat(F.lit("khoá NULL/rỗng hoặc không chuyển được kiểu: "), missing_keys)),
            spec.trg_schema, spec.trg_tbl,
        )
    if res.applicable_rows == 0 or ctx.dry_run:
        release_cached_frames(res.cached, keep=(events,) if res.rejected_rows else ())
        return

    eff_latest = res.entity_rows if res.entity_rows > 0 else res.applicable_rows
    applicable = events.where("_applicable")
    latest = resolve_latest(spec, applicable)
    if eff_latest <= LATEST_COALESCE_MAX_ROWS:
        latest = latest.coalesce(1)
    elif eff_latest <= MICRO_BATCH_MAX_ROWS:
        latest = latest.coalesce(4)
    latest = latest.persist(StorageLevel.MEMORY_AND_DISK)
    res.cached.append(latest)
    if eff_latest <= MICRO_BATCH_MAX_ROWS:
        latest.count()
    res.inserted_rows, res.updated_rows = merge_into_target(spec, latest, ctx)
    if res.rejected_rows == 0:
        release_cached_frames(res.cached, keep=(latest,))
    res.state_df = state_rows(spec, latest, ctx)

def process_table(spec: TableSpec, valid_df: DataFrame, state_df: Optional[DataFrame],
                  ctx: RunContext, wave: int, row_bound: Optional[int] = None) -> TableResult:
    """Chạy trong luồng của wave. Lỗi tạm thời -> thử lại (max_retries); lỗi khác -> FAILED.
    Không bao giờ raise: bảng lỗi không làm dừng bảng khác.
    [03/10 → LIB] thân hàm (retry, log, setJobDescription) chuyển sang process_with_retry của lib §14, logic không đổi."""
    return process_with_retry(spec, wave, ctx, lambda res: _run_table(res, valid_df, state_df, ctx, row_bound))

# %% cell id=3ad7e33c
def run_waves(specs: list, profile: Profile, valid_df: DataFrame, state_df: Optional[DataFrame],
              ctx: RunContext, results: list) -> None:
    """Bảng không có event -> NO_DATA (không tốn job). Bảng còn lại chạy theo wave priority.
    [03/10 → LIB] thân hàm chuyển sang run_tables của lib §14 (NO_DATA, wave, stop_on_failure), logic không đổi.
    [03/10 → LIB] state_order_sql, STATE_NOT_OLDER, commit_state chuyển sang lib §13."""
    run_tables(specs, profile.events_for,
               lambda spec, wave: process_table(spec, valid_df, state_df, ctx, wave, profile.events_for(spec)),
               ctx, results)

def target_of(specs: list, field: str) -> Column:
    """Bảng đích của event theo bảng nguồn (_src_object_schema, _src_object). Không khớp spec nào -> NULL.
    Input : specs — list[TableSpec] ; field — "trg_schema" | "trg_tbl"
    Output: Column chuỗi. Vd event products/public -> "slv_products" ; event thiếu source.table -> NULL"""
    expr = F.lit(None).cast("string")
    for s in reversed(specs):
        cond = F.col("_src_object") == F.lit(s.src_object)
        if s.src_object_schema is not None:
            cond = cond & (F.col("_src_object_schema") == F.lit(s.src_object_schema))
        expr = F.when(cond, F.lit(getattr(s, field))).otherwise(expr)
    return expr

def commit_rejects(classified: DataFrame, profile: Profile, results: list, ctx: RunContext) -> None:
    """Event lỗi phân loại + thiếu khoá của bảng SUCCESS -> MERGE theo event_hash.
    Event đã có (đọc lại do overlap) -> reject_count + 1, không sinh dòng trùng."""
    parts = [r.reject_df for r in results if r.status == "SUCCESS" and r.reject_df is not None]
    tbl_rejects = sum(r.rejected_rows for r in results if r.status == "SUCCESS")
    if profile.rejected_rows:
        specs = [r.spec for r in results]
        parts.append(reject_rows(classified.where("_status = 'REJECTED'"), ctx,
                                 F.col("_reason"), F.col("_reject_detail"),
                                 target_of(specs, "trg_schema"), target_of(specs, "trg_tbl")))
    merge_rejects(parts, f"event lỗi phân loại={profile.rejected_rows}, lỗi theo bảng={tbl_rejects}",
                  ctx.src_tbl, row_bound=profile.rejected_rows + tbl_rejects)

def commit(classified: DataFrame, profile: Profile, results: list, ctx: RunContext) -> None:
    """Thứ tự: state -> reject -> table log. Chết giữa chừng: lần sau đọc lại, state lọc event đã áp dụng."""
    commit_state(results, ctx.src_tbl)
    commit_rejects(classified, profile, results, ctx)
    append_rows(T_LOG_TABLE_RUN, [table_log_row(r, ctx) for r in results])

# %% cell id=2a32b2a0
def build_context() -> RunContext:
    """Tham số notebook -> RunContext. run_mode: DRY_RUN > FULL_RELOAD > INCREMENTAL (nhãn ghi log)."""
    if not is_fq_name(f"{src_schema}.{src_tbl}"):
        raise ConfigError(f"src_schema/src_tbl không hợp lệ: {src_schema}.{src_tbl}")
    policy = str(cast_null_policy or "").strip().upper()
    if policy not in CAST_NULL_POLICIES:
        raise ConfigError(f"cast_null_policy phải là {' | '.join(CAST_NULL_POLICIES)}, đang là {cast_null_policy!r}")
    exec_id = str(uuid.uuid4())
    filters = split_csv(table_filter)
    params = {
        "pl_name": pl_name, "run_id": run_id, "src_schema": src_schema, "src_tbl": src_tbl,
        "overlap_minutes": int(overlap_minutes), "max_parallel": int(max_parallel), "max_retries": int(max_retries),
        "table_filter": filters, "full_reload": to_bool(full_reload), "dry_run": to_bool(dry_run),
        "stop_on_failure": to_bool(stop_on_failure), "running_timeout_minutes": int(running_timeout_minutes),
        "allow_full_scan": to_bool(allow_full_scan), "cast_null_policy": policy,
    }
    return RunContext(
        exec_id=exec_id, run_id=str(run_id or "").strip() or exec_id, pl_name=pl_name, nb_name=NB_NAME,
        src_schema=src_schema, src_tbl=src_tbl,
        run_mode="DRY_RUN" if params["dry_run"] else "FULL_RELOAD" if params["full_reload"] else "INCREMENTAL",
        table_filter=filters, overlap_minutes=params["overlap_minutes"], max_parallel=params["max_parallel"],
        max_retries=params["max_retries"], full_reload=params["full_reload"], dry_run=params["dry_run"],
        stop_on_failure=params["stop_on_failure"], running_timeout_minutes=params["running_timeout_minutes"],
        run_params=json.dumps(params, ensure_ascii=False), started_at=utc_now(),
        allow_full_scan=params["allow_full_scan"], cast_null_policy=policy,
    )

def process_run(ctx: RunContext, specs: list, configured: set, out: RunOutcome) -> None:
    """Phần riêng của partner trong 1 lần chạy (chạy bên trong run_controlled, sau khi đã nhận khoá + chốt version):
    đọc raw -> phân loại -> profile -> state -> wave -> trạng thái -> commit. Điền out để run_controlled ghi log/watermark.
    [03/10 → LIB] tách từ run_extract cũ; các bước và thứ tự giữ nguyên."""
    t0 = time.time()
    raw = read_raw(ctx)
    log(f"đọc raw: {ctx.read_mode} | {ctx.read_note or ''}")
    if ctx.raw_empty:
        out.profile = Profile()
        log(f"đọc 0 | hợp lệ 0 | bỏ qua 0 | lỗi 0 | watermark_to None ({time.time() - t0:.0f}s)")
        now = utc_now()
        out.results.extend(TableResult(spec=s, status="NO_DATA", started_at=now, ended_at=now) for s in specs)
        out.status = "NO_DATA"
        if not ctx.dry_run:
            t0 = time.time()
            append_rows(T_LOG_TABLE_RUN, [table_log_row(r, ctx) for r in out.results])
            log(f"commit xong ({time.time() - t0:.0f}s)")
        return

    classified = classify_events(raw, [s.src_ref for s in specs], configured) \
        .persist(StorageLevel.MEMORY_AND_DISK)
    out.cached.append(classified)
    out.profile = profile_events(classified)
    log(f"đọc {out.profile.read_rows} | hợp lệ {out.profile.valid_rows} | bỏ qua {out.profile.ignored_rows} "
        f"| lỗi {out.profile.rejected_rows} | watermark_to {out.profile.watermark_to} ({time.time() - t0:.0f}s)")

    state_df = None
    active_specs = [s for s in specs if out.profile.events_for(s) > 0]
    if not ctx.full_reload and out.profile.valid_rows > 0 and active_specs:
        state_df = load_state(active_specs, ctx.src_tbl, ctx=ctx)
        if (
            any(out.profile.events_for(s) > MICRO_BATCH_MAX_ROWS for s in active_specs)
            or (ctx._prune_by_src is False and len(active_specs) > 1)
        ):
            state_df = state_df.persist(StorageLevel.MEMORY_AND_DISK)
            out.cached.append(state_df)
            state_df.count()
    run_waves(specs, out.profile, classified.where("_status = 'VALID'"), state_df, ctx, out.results)
    out.status = decide_status(out.results)
    if not ctx.dry_run:
        t0 = time.time()
        commit(classified, out.profile, out.results, ctx)
        log(f"commit xong ({time.time() - t0:.0f}s)")

def run_extract() -> dict:
    """Luồng chính. Cấu hình sai -> raise trước khi ghi gì. Không nhận được khoá -> SKIPPED_CONCURRENT.
    Lỗi khác -> FAILED, vẫn đóng watermark, run log và nhả khoá.
    [03/10 → LIB] khoá / run log RUNNING / chốt version / watermark / đóng run log / nhả khoá / giải phóng cache
    chuyển sang run_controlled của lib §14 (thứ tự và xử lý lỗi giữ nguyên); phần riêng ở process_run."""
    ctx = build_context()
    assert_utc_format()
    specs, configured = load_table_specs(ctx)
    load_watermark(ctx)
    log(f"{ctx.raw_fq} | mode={ctx.run_mode} | {len(specs)} bảng | last_src_version={ctx.src_version_from} "
        f"| watermark={ctx.watermark_from} | exec_id={ctx.exec_id}")
    return run_controlled(ctx, lambda out: process_run(ctx, specs, configured, out))

RUN_SUMMARY = run_extract()

# %% cell id=b01a9ea0
_summary_json = json.dumps(RUN_SUMMARY, ensure_ascii=False, default=str)
print(json.dumps(RUN_SUMMARY, ensure_ascii=False, indent=2, default=str))
if RUN_SUMMARY["status"] in ("FAILED", "PARTIAL_FAILED", "SKIPPED_CONCURRENT"):
    raise RuntimeError(f"{NB_NAME} {RUN_SUMMARY['status']}: {_summary_json}")
notebookutils.notebook.exit(_summary_json)
