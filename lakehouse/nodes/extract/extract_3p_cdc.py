FABRIC_NOTEBOOK_NAME = 'NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV'
FABRIC_NOTEBOOK_KIND = 'extract'
FABRIC_RUN_LIBRARY = 'NB_LIB_EXTRACT_RAWDATA'

# %% parameters id=e3eb64e4
pl_name                 = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00"
run_id                  = ""
src_schema              = "lh_vv_bronze.dbo"
src_tbl                 = "brz_3rd_crawler_poi_stream"
allow_full_scan         = True
max_parallel            = 12
max_retries             = 1
table_filter            = ""
full_reload             = False
dry_run                 = False
stop_on_failure         = False
cast_null_policy        = "FAIL"
running_timeout_minutes = 780
sources                 = "google,sgm"
doc_key_column          = "poi_id"
state_key               = "doc"

# %% cell id=1ccbf8fd
import uuid

from pyspark.sql.window import Window

RAW_PAYLOAD    = "normalized_payload"
RAW_EVENT_ID   = "event_id"
RAW_DOC_ID     = ("source_name", "source_id")
RAW_LANG       = "language_code"
IGNORE_REASONS = ("OUT_OF_SCOPE", "GOOGLE_PRIORITY")

from pyspark.sql.column import Column

IDENTITY_SOURCE = {"sgm": "google"}
PRIORITY_SOURCE = "google"
POI_TABLE = "slv_3p_poi"
IDENTITY_DOC_COL = "poi_source_name"
TAKEOVER_DOC_COL = "poi_takeover"
SYNTHETIC_DOC_COLS = (IDENTITY_DOC_COL, TAKEOVER_DOC_COL)
IDENTITY_KEY_COLUMNS = ("poi_id", "review_id", "media_dedup_key")
DOC_ARRAY_PRUNE_MAX_DOCS = 2000

def identity_source(col: Column) -> Column:
    """sgm -> google. Giá trị khác giữ nguyên từng ký tự."""
    name, out = F.lower(F.trim(col)), col.cast("string")
    for src_name, target in IDENTITY_SOURCE.items():
        out = F.when(name == F.lit(src_name), F.lit(target)).otherwise(out)
    return out

def identity_path(column, path: str) -> str:
    """Phần _doc.source_name của khoá danh tính đọc cột synthetic, không đọc bronze source_name."""
    if column.name in IDENTITY_KEY_COLUMNS and path == "_doc.source_name":
        return f"_doc.{IDENTITY_DOC_COL}"
    return path

ARRAY_MODES    = ("DOC_ARRAY",)
EXTRACT_MODES  = ("DOC", "DOC_ARRAY")
FORBIDDEN_PATH_HEADS = ("_lang", "_langs", "_align")

try:
    NB_NAME = notebookutils.runtime.context.get("currentNotebookName") or "NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV"
except Exception:
    NB_NAME = "NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV"

# %% cell id=803f3d1d
def path_value(parsed: Column, path: str) -> Column:
    """Giá trị chuỗi tại đường dẫn: trường đầu lấy từ struct đã parse (parse_json_strings), phần sau bằng get_json_object.
    Vd path_value(F.col("_e"), "ext_attributes.primaryType") -> get_json_object(_e.ext_attributes, '$.primaryType')"""
    head, _, rest = path.partition(".")
    value = parsed.getField(head)
    return F.get_json_object(value, f"$.{rest}") if rest else value

def block_col(field: str) -> str:
    """Tên cột chứa trường cấp 1 của payload sau classify_docs. Vd "poi_address" -> "_b__poi_address"."""
    return f"_b__{field}"

def doc_value(path: str) -> Column:
    """Giá trị chuỗi tại đường dẫn tính từ gốc payload, đọc từ cột _b__<trường đầu> (sau classify_docs).
    Vd doc_value("extra_info.enrichment") -> get_json_object(_b__extra_info, '$.enrichment')"""
    head, _, rest = path.partition(".")
    value = F.col(block_col(head))
    return F.get_json_object(value, f"$.{rest}") if rest else value

def spec_paths(spec: TableSpec) -> list:
    """Mọi đường dẫn của các cột 1 bảng (cột khoá suy ra tách thành nhiều phần)."""
    return [p for c in spec.columns for p in c.paths]

def is_scoped(path: str) -> bool:
    """Đường dẫn có tiền tố đặc biệt (_doc, _root, _align, _lang, _pos, _langs) hoặc là '$'."""
    return path == "$" or path.split(".", 1)[0] in PATH_SCOPES

def top_fields(specs: list) -> list:
    """Trường cấp 1 của payload cần parse (1 lần cho mọi bảng): khối nguồn, đường dẫn _root.*, align_path,
    trường của bảng DOC '$'.
    Vd -> ["business_category", ..., "poi_address", "poi_review", ...]"""
    fields = set()
    for s in specs:
        if s.load_mode in ("DOC", "DOC_ARRAY") and s.src_object != "$":
            fields.add(s.src_object.split(".")[0])
        if s.align_path:
            fields.add(s.align_path.split(".")[0])
        for p in spec_paths(s):
            if p.startswith("_root."):
                fields.add(p[len("_root."):].split(".")[0])
            elif s.load_mode == "DOC" and s.src_object == "$" and not is_scoped(p):
                fields.add(p.split(".")[0])
    return sorted(fields)

def doc_columns(specs: list) -> list:
    """Cột raw cần đọc: cột cố định của nguồn + mọi `_doc.<cột>` trong registry."""
    cols = [RAW_PAYLOAD, RAW_EVENT_ID, *RAW_DOC_ID, RAW_LANG]
    for s in specs:
        for p in spec_paths(s):
            if p.startswith("_doc."):
                cols.append(p[len("_doc."):])
    return list(dict.fromkeys(cols))

def read_raw(ctx: RunContext, doc_cols: list) -> DataFrame:
    """Cột raw cần thiết + cột thứ tự (watermark_column, ép TIMESTAMP, tên _crawled_at).
    Mặc định VERSION. full_reload đọc FULL. Cách đọc ghi vào ctx.read_mode / read_note."""
    return read_incremental(ctx, doc_cols, "_crawled_at")

def classify_docs(raw: DataFrame, fields: list) -> DataFrame:
    """1 dòng / event: _status VALID | IGNORED | REJECTED, _reason, _reject_detail; payload parse 1 lần, mỗi trường cấp 1
    cần dùng thành 1 cột _b__<trường> (chỉ giữ cho VALID), payload gốc chỉ giữ cho REJECTED (ghi ctrl_cdc_reject).
    Kèm cột event theo hợp đồng lib §13. [SỬA 09/10] Cờ watch chỉ đếm, không đổi trạng thái."""
    payload = F.col(RAW_PAYLOAD)
    df = raw.select(
        *[F.col(c).alias(f"_doc__{c}") for c in raw.columns if c not in ("_crawled_at", RAW_PAYLOAD)],
        F.col(RAW_EVENT_ID).cast("string").alias("_event_id"),
        F.col("_crawled_at"),
        payload.alias("_payload"),
        parse_json_strings(payload, fields).alias("_p"),
    )

    def blank(c: Column) -> Column:
        return c.isNull() | (F.trim(c.cast("string")) == "")

    scope = [s.lower() for s in split_csv(sources)]
    out_of_scope = (~F.lower(F.trim(F.col(f"_doc__{RAW_DOC_ID[0]}"))).isin(scope)) if scope else F.lit(False)
    rules = [
        *[(blank(F.col(f"_doc__{c}")), "MISSING_ENTITY_KEY", F.lit(f"thiếu {c}")) for c in RAW_DOC_ID],
        (out_of_scope, "OUT_OF_SCOPE", None),
        (blank(F.col("_payload")), "INVALID_PAYLOAD", F.lit(f"thiếu {RAW_PAYLOAD}")),
        (is_json_corrupt(F.col("_p"), F.col("_payload")), "INVALID_PAYLOAD",
         F.lit(f"{RAW_PAYLOAD} không phải JSON object hợp lệ")),
        (F.col("_crawled_at").isNull(), "MISSING_EVENT_ORDER", F.lit("thiếu cột thứ tự (watermark_column)")),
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
          .withColumn("_cdc_ts_ms", F.expr("unix_millis(_crawled_at)"))
          .withColumn("_cdc_lsn", F.lit(None).cast("bigint"))
          .withColumn("_raw_ingested_at", F.col("_crawled_at"))
          .withColumn("_is_delete", F.lit(0))
          .withColumn("_op", F.lit(None).cast("string"))
    )
    valid = F.col("_status") == "VALID"
    df = df.select(*[c for c in df.columns if c != "_p"],
                   *[F.when(valid, F.col("_p").getField(f)).alias(block_col(f)) for f in fields])
    df = df.withColumn("_top_keys", F.when(valid, F.expr("json_object_keys(_payload)")))
    df = df.withColumn("_payload", F.when(F.col("_status") == "REJECTED", F.col("_payload")))
    return df.withColumn(f"_doc__{IDENTITY_DOC_COL}", identity_source(F.col(f"_doc__{RAW_DOC_ID[0]}")))

def presence(spec: TableSpec) -> Column:
    """Tài liệu VALID có khối của bảng không. [SỬA 14/10] Bỏ nhánh soft-hide."""
    if spec.src_object == "$":
        return F.lit(True)
    block = doc_value(spec.src_object)
    if spec.load_mode == "DOC_ARRAY":
        return F.size(F.from_json(block, ArrayType(StringType()), JSON_OPTIONS)) > 0
    return block.isNotNull()

def bad_shape(spec: TableSpec) -> Column:
    """Khối DOC_ARRAY có giá trị nhưng không phải mảng JSON. Không reject. Đếm ở exit JSON bad_shape."""
    block = doc_value(spec.src_object)
    return block.isNotNull() & F.from_json(block, ArrayType(StringType()), JSON_OPTIONS).isNull()

def profile_docs(classified: DataFrame, specs: list) -> tuple:
    """Đếm sau khi đọc raw. Trả (Profile, docs_by_table, watch, bad_shape). watch chỉ là số đếm và tên khoá."""
    src_col = F.col(f"_doc__{RAW_DOC_ID[0]}")
    rows = (classified.groupBy("_status", "_reason", src_col.alias("_src"))
            .agg(F.count(F.lit(1)).alias("n"), F.max("_crawled_at").alias("max_ts")).collect())
    p = Profile()
    for r in rows:
        n = r["n"]
        p.read_rows += n
        if r["max_ts"] is not None and (p.watermark_to is None or r["max_ts"] > p.watermark_to):
            p.watermark_to = r["max_ts"]
        if r["_status"] == "VALID":
            p.valid_rows += n
        elif r["_status"] == "IGNORED":
            p.ignored_rows += n
            bucket = p.ignored_detail.setdefault(r["_reason"], {})
            bucket[r["_src"] or "(null)"] = bucket.get(r["_src"] or "(null)", 0) + n
        else:
            p.rejected_rows += n

    if p.valid_rows == 0:
        counts = {s.trg_tbl: 0 for s in specs}
        watch = {"unmapped_top_keys": {}, "mapped_heads_missing": {}}
        return p, counts, watch, {}

    heads = set()
    for spec in specs:
        if spec.load_mode == "DOC_ARRAY":
            heads.add(spec.src_object.split(".", 1)[0])
        root_doc = spec.load_mode == "DOC" and spec.src_object == "$"
        for col in spec.columns:
            for part in col.paths:
                if part.startswith("_root."):
                    heads.add(part[len("_root."):].split(".", 1)[0])
                elif root_doc and not part.startswith("_doc.") and part not in {"_pos", "$"}:
                    heads.add(part.split(".", 1)[0])
    sorted_heads = sorted(heads)

    valid = classified.where("_status = 'VALID'")
    aggs = [F.sum(F.when(presence(s), 1).otherwise(0)).alias(f"t{i}") for i, s in enumerate(specs)]
    aggs += [F.sum(F.when(bad_shape(s), 1).otherwise(0)).alias(f"b{i}")
             for i, s in enumerate(specs) if s.load_mode == "DOC_ARRAY"]
    aggs += [F.sum(F.when(~F.array_contains(F.col("_top_keys"), F.lit(h)), 1).otherwise(0)).alias(f"m{i}")
             for i, h in enumerate(sorted_heads)]
    agg = valid.agg(*aggs).first() if aggs else None
    counts = {s.trg_tbl: int((agg[f"t{i}"] if agg else 0) or 0) for i, s in enumerate(specs)}
    shapes = {s.trg_tbl: int(agg[f"b{i}"] or 0) for i, s in enumerate(specs)
              if s.load_mode == "DOC_ARRAY" and agg is not None and agg[f"b{i}"]}
    missing = {h: int(agg[f"m{i}"] or 0) for i, h in enumerate(sorted_heads) if agg is not None and agg[f"m{i}"]}
    key_rows = valid.select(F.explode_outer("_top_keys").alias("k")).where(F.col("k").isNotNull()).groupBy("k").count().collect()
    unmapped = {r["k"]: int(r["count"]) for r in key_rows if r["k"] not in heads}
    watch = {"unmapped_top_keys": unmapped, "mapped_heads_missing": missing}
    return p, counts, watch, shapes

def reject_frame(df: DataFrame, ctx: RunContext, event_hash: Column, src_object: Column, trg_schema: Column,
                 trg_tbl: Column, entity_key: Column, reason: Column, detail: Column, after: Column,
                 source_payload: Column) -> DataFrame:
    """Dòng ctrl_cdc_reject của nguồn 3rd-party (map cột: src_db = source_name, cdc_op NULL, cdc_ts_ms = crawled_at ms,
    raw_ingested_at = crawled_at, before NULL, after = payload / phần tử lỗi, source = JSON định danh event)."""
    now = F.current_timestamp()
    return df.select(
        event_hash.alias("event_hash"),
        F.lit(ctx.pl_name).alias("pl_name"),
        F.lit(ctx.src_schema).alias("src_schema"),
        F.lit(ctx.src_tbl).alias("src_tbl"),
        src_object.cast("string").alias("src_object"),
        F.col(f"_doc__{RAW_DOC_ID[0]}").cast("string").alias("src_db"),
        trg_schema.cast("string").alias("trg_schema"),
        trg_tbl.cast("string").alias("trg_tbl"),
        F.lit(None).cast("string").alias("cdc_op"),
        entity_key.cast("string").alias("entity_key"),
        F.col("_cdc_ts_ms").alias("cdc_ts_ms"),
        F.col("_cdc_lsn").alias("cdc_lsn"),
        F.col("_raw_ingested_at").alias("raw_ingested_at"),
        reason.alias("reject_reason"),
        detail.alias("reject_detail"),
        F.lit(None).cast("string").alias("before_payload"),
        after.cast("string").alias("after_payload"),
        source_payload.alias("source_payload"),
        F.lit(ctx.run_id).alias("first_run_id"),
        F.lit(ctx.run_id).alias("last_run_id"),
        F.lit(1).alias("reject_count"),
        now.alias("first_rejected_at"),
        now.alias("last_rejected_at"),
        F.lit(False).alias("is_resolved"),
        F.lit(None).cast("timestamp").alias("resolved_at"),
    )

def doc_source_payload(extra: Optional[dict] = None) -> Column:
    """JSON định danh event cho cột source_payload: event_id, các cột RAW_DOC_ID, RAW_LANG, crawled_at (+ extra)."""
    fields = [F.col("_event_id").alias(RAW_EVENT_ID),
              *[F.col(f"_doc__{c}").alias(c) for c in (*RAW_DOC_ID, RAW_LANG)],
              F.col("_crawled_at").alias("crawled_at")]
    fields += [v.alias(k) for k, v in (extra or {}).items()]
    return F.to_json(F.struct(*fields))

def doc_reject_rows(df: DataFrame, ctx: RunContext) -> DataFrame:
    """Tài liệu lỗi phân loại -> ctrl_cdc_reject. event_hash theo event (event_id, định danh, crawled_at, payload):
    cùng event đọc lại (FULL) -> reject_count + 1, không sinh dòng trùng."""
    ident = [F.coalesce(F.col(c).cast("string"), F.lit(""))
             for c in ("_event_id", *[f"_doc__{x}" for x in RAW_DOC_ID], "_crawled_at", "_payload")]
    doc_id = [F.col(f"_doc__{c}").cast("string") for c in RAW_DOC_ID]
    return reject_frame(
        df, ctx,
        event_hash=F.sha2(F.concat_ws("\u0001", *ident), 256),
        src_object=F.lit(None), trg_schema=F.lit(None), trg_tbl=F.lit(None),
        entity_key=F.when(F.coalesce(*doc_id).isNotNull(), F.concat_ws("|", *doc_id)),
        reason=F.col("_reason"), detail=F.col("_reject_detail"),
        after=F.col("_payload"), source_payload=doc_source_payload(),
    )

def poi_owner_snapshot(specs: list) -> tuple:
    """(DataFrame _k, _owner của slv_3p_poi VERSION AS OF version lúc bắt đầu chạy, version)."""
    fq = f"{specs[0].trg_schema}.{POI_TABLE}"
    try:
        version = current_version(fq)
    except AnalysisException:
        if not spark.catalog.tableExists(fq):
            return spark.createDataFrame([], "_k string, _owner string"), None
        raise
    frame = spark.sql(
        f"SELECT poi_id AS _k, lower(trim(source_name)) AS _owner FROM {fq} VERSION AS OF {version}")
    return frame, version

def apply_source_priority(classified: DataFrame, owners: DataFrame, takeover_enabled: bool) -> tuple:
    """D-3: sgm VALID trên poi đang google -> IGNORED GOOGLE_PRIORITY.
    D-5: google VALID trên poi đang sgm -> _doc__poi_takeover. Trả (docs, takeover_ids)."""
    valid = F.col("_status") == "VALID"
    src_name = F.lower(F.trim(F.col(f"_doc__{RAW_DOC_ID[0]}")))
    docs = (classified.withColumn("_gp_id", F.col(f"_doc__{RAW_DOC_ID[1]}").cast("string"))
                      .withColumn("_gp_poi", F.when(valid, F.expr(
                          derived_sql([f"_doc__{IDENTITY_DOC_COL}", "_gp_id"], "HASH_MD5_UUID")))))
    in_run = (docs.where(valid & (src_name == PRIORITY_SOURCE)).select(F.col("_gp_poi").alias("_run_k"))
                  .distinct().withColumn("_g_run", F.lit(True)))
    own = owners.select(F.col("_k").alias("_own_k"), F.col("_owner"))
    docs = (docs.join(own, F.col("_gp_poi") == F.col("_own_k"), "left").drop("_own_k")
                .join(in_run, F.col("_gp_poi") == F.col("_run_k"), "left").drop("_run_k"))
    owned = (F.coalesce(F.col("_owner") == F.lit(PRIORITY_SOURCE), F.lit(False))
             | F.coalesce(F.col("_g_run"), F.lit(False)))
    skip = F.coalesce(valid & src_name.isin(*IDENTITY_SOURCE) & owned, F.lit(False))
    take = valid & (src_name == PRIORITY_SOURCE) & F.col("_owner").isin(*IDENTITY_SOURCE) & F.lit(takeover_enabled)
    docs = (docs.withColumn("_status", F.when(skip, F.lit("IGNORED")).otherwise(F.col("_status")))
                .withColumn("_reason", F.when(skip, F.lit("GOOGLE_PRIORITY")).otherwise(F.col("_reason")))
                .withColumn(f"_doc__{TAKEOVER_DOC_COL}", F.coalesce(take, F.lit(False))))
    for block in [c for c in docs.columns if c.startswith("_b__")]:
        docs = docs.withColumn(block, F.when(~skip, F.col(block)))
    takeover_ids = docs.where(f"_doc__{TAKEOVER_DOC_COL}").select(F.col("_gp_poi").alias("_k")).distinct()
    return docs.drop("_gp_id", "_gp_poi", "_owner", "_g_run"), takeover_ids

# %% cell id=65ab1f40
def expand_rows(spec: TableSpec, docs: DataFrame) -> DataFrame:
    """Tài liệu VALID -> dòng của bảng theo load_mode. Giữ cột event + _doc__* + _langs + cột khối _b__* bảng cần
    (bảng DOC '$' và đường dẫn _root.*). Cột thêm: _elem (chuỗi JSON phần tử/khối; NULL với DOC '$'), _pos (vị trí, *_ARRAY),
    _lang (LANG*), _align (phần tử cùng vị trí trong align_path, chỉ khi 2 mảng cùng số phần tử).
    Mảng NULL / rỗng: posexplode không sinh dòng (không lọc trước để from_json không bị tính lại)."""
    paths = spec_paths(spec)
    root_doc = spec.load_mode == "DOC" and spec.src_object == "$"
    blocks = {p[len("_root."):].split(".")[0] for p in paths if p.startswith("_root.")}
    if root_doc:
        blocks |= {p.split(".")[0] for p in paths if not is_scoped(p)}
    meta = ["_event_id", "_crawled_at", "_cdc_ts_ms", "_cdc_lsn", "_raw_ingested_at", "_is_delete", "_op",
            *[c for c in docs.columns if c.startswith("_doc__") or c == "_top_keys"],
            *[block_col(b) for b in sorted(blocks)]]
    arr_t = ArrayType(StringType())

    if spec.load_mode == "DOC":
        if root_doc:
            return docs.select(*meta, F.lit(None).cast("string").alias("_elem"))
        block = doc_value(spec.src_object)
        return docs.where(block.isNotNull()).select(*meta, block.alias("_elem"))

    align = [F.from_json(doc_value(spec.align_path), arr_t, JSON_OPTIONS).alias("_al")] if spec.align_path else []
    keep_al = ["_al"] if spec.align_path else []
    if spec.load_mode != "DOC_ARRAY":
        raise ConfigError(f"{spec.fq_name}: load_mode {spec.load_mode} không thuộc {EXTRACT_MODES}")
    rows = docs.select(*meta, *align, F.from_json(doc_value(spec.src_object), arr_t, JSON_OPTIONS).alias("_arr"))

    rows = rows.select(*meta, *keep_al, F.size("_arr").alias("_n"), F.posexplode("_arr").alias("_pos", "_elem"))
    if spec.align_path:
        rows = rows.withColumn("_align", F.when(F.size("_al") == F.col("_n"), F.element_at("_al", F.col("_pos") + 1)))
    return rows.drop("_al", "_n")

def part_value(path: str) -> Column:
    """Chuỗi gốc của 1 đường dẫn (bảng json_path ở lib §1). Trường của phần tử lấy từ struct _e đã parse."""
    if path == "$":
        return F.col("_elem")
    if path == "_pos":
        return F.col("_pos").cast("string")
    head, _, rest = path.partition(".")
    if head == "_doc":
        return F.col(f"_doc__{rest}").cast("string")
    if head == "_root":
        return doc_value(rest)
    if head == "_align":
        return F.get_json_object(F.col("_align"), f"$.{rest}")
    return path_value(F.col("_e"), path)

def build_table_typed(spec: TableSpec, docs: DataFrame) -> DataFrame:
    """Dòng của 1 bảng sau khi tách phần tử, chuyển kiểu, gắn _key_null/_entity_key/_row_key và xoá _elem/_align thừa."""
    rows = expand_rows(spec, docs)
    root_doc = spec.load_mode == "DOC" and spec.src_object == "$"
    elem_fields = sorted({p.split(".")[0] for p in spec_paths(spec) if not is_scoped(p)})
    if root_doc:
        rows = (rows.withColumn("_e", F.struct(*[F.col(block_col(f)).alias(f) for f in elem_fields]))
                    .withColumn("_parse_failed", F.lit(False)))
    elif elem_fields:
        rows = (rows.withColumn("_e", parse_json_strings(F.col("_elem"), elem_fields))
                    .withColumn("_parse_failed", is_json_corrupt(F.col("_e"), F.col("_elem"))))
    else:
        rows = rows.withColumn("_parse_failed", F.lit(False))

    raw_cols = []
    for c in spec.columns:
        if not c.paths:
            continue
        if c.is_multi_part:
            raw_cols += [part_value(identity_path(c, p)).alias(n) for p, n in zip(c.paths, c.part_cols)]
        else:
            raw_cols.append(part_value(c.json_path).alias(c.raw_col))
    meta = [x for x in rows.columns if x != "_e" and not x.startswith("_b__")]
    rows = rows.select(*meta, *raw_cols)

    composed = []
    for c in spec.columns:
        if c.is_multi_part and not c.is_derived:
            composed.append(F.expr(compose_raw_sql(c)).alias(c.raw_col))
            if c.convert_rule == "JSON_PICK":
                composed.append(F.expr(pick_bad_sql(c)).alias(f"_bad__{c.name}"))
    if composed:
        rows = rows.select(*rows.columns, *composed)

    def typed(c: ColumnSpec) -> Column:
        if c.is_derived:
            sql = derived_sql(c.part_cols, c.convert_rule)
        else:
            sql = convert_sql(c.raw_col, c.data_type, c.convert_rule, c.convert_arg)
        return F.expr(sql).alias(c.name)

    bad_names = [f"_bad__{c.name}" for c in spec.columns if c.convert_rule == "JSON_PICK"]
    rows = rows.select(*meta, *[F.col(c.raw_col) for c in spec.columns if c.paths and not c.is_derived],
                       *[F.col(name) for name in bad_names],
                       *[typed(c) for c in spec.columns])
    rows = rows.select(*meta, *[c.name for c in spec.columns],
                       *[F.expr(cast_null_sql(c)).alias(f"_cn__{c.name}")
                         for c in spec.columns if c.can_cast_null],
                       *[F.expr(unset_raw_sql(c)).alias(f"_unset__{c.name}")
                         for c in spec.columns if c.is_time and c.convert_rule != "ISO_UTC_TS"])

    keys = spec.key_cols
    needed = list(dict.fromkeys(keys + [doc_key_column]))
    key_null = F.col("_parse_failed") | reduce(
        lambda a, b: a | b, [F.col(k).isNull() | (F.trim(F.col(k).cast("string")) == "") for k in needed])
    row_key = F.concat_ws("|", *[F.col(k).cast("string") for k in keys])
    entity = F.col(doc_key_column).cast("string") if state_key == "doc" else row_key
    rows = (rows.withColumn("_key_null", key_null)
                .withColumn("_entity_key", F.when(~F.col("_key_null"), entity))
                .withColumn("_row_key", F.when(~F.col("_key_null"), row_key)))
    for c in ("_elem", "_align"):
        if c in rows.columns:
            rows = rows.withColumn(c, F.when(F.col("_key_null"), F.col(c)))
    return rows

def attach_table_state(typed_rows: DataFrame, table_state_df: Optional[DataFrame]) -> DataFrame:
    """Gắn cờ _is_stale (bỏ qua dòng takeover) và _applicable từ tập state của bảng."""
    if table_state_df is None:
        rows = typed_rows
        is_stale = F.lit(False)
    else:
        st = table_state_df.select("_st_key", "_st_order")
        rows = typed_rows.join(st, F.col("_entity_key") == F.col("_st_key"), "left")
        is_stale = F.col("_st_key").isNotNull() & ~(event_order() > F.col("_st_order"))
    not_takeover = ~F.coalesce(F.col(f"_doc__{TAKEOVER_DOC_COL}"), F.lit(False))
    rows = (rows.withColumn("_is_stale", ~F.col("_key_null") & F.coalesce(is_stale, F.lit(False)) & not_takeover)
                .withColumn("_applicable", ~F.col("_key_null") & ~F.col("_is_stale")))
    return rows.drop("_st_key", "_st_order")

def build_table_rows(spec: TableSpec, docs: DataFrame, state_df: Optional[DataFrame]) -> DataFrame:
    """Dòng của 1 bảng với cột đã chuyển kiểu và các cờ:
    _parse_failed (bảng cần trường của phần tử nhưng phần tử không phải JSON object), _key_null (thiếu khoá bảng hoặc
    doc_key_column -> reject), _is_stale (tài liệu cũ hơn hoặc bằng state của _entity_key: poi_id khi state_key = "doc",
    khoá bảng khi "row"), _applicable, _cn__<cột> (giá trị có ở raw nhưng thành NULL do chuyển kiểu).
    _elem/_align chỉ giữ cho dòng reject."""
    typed = build_table_typed(spec, docs)
    st = None
    if state_df is not None:
        st = (state_df.where((F.col("trg_schema") == spec.trg_schema) & (F.col("trg_tbl") == spec.trg_tbl))
                      .select("_st_key", "_st_order"))
    return attach_table_state(typed, st)

def table_stats(spec: TableSpec, rows: DataFrame, use_collect_set: bool = False) -> dict:
    """1 job cho toàn bộ số đếm của bảng. Với nguồn 3rd-party: input_rows = số dòng sau khi tách (phần tử),
    entity_rows = số khoá bảng đưa vào MERGE, upsert_event_rows = applicable_rows, delete_event_rows = 0."""
    applicable = F.col("_applicable")

    def as_int(cond: Column) -> Column:
        return F.sum(F.when(cond, 1).otherwise(0))

    entity_expr = (
        F.size(F.collect_set(F.when(applicable, F.col("_row_key"))))
        if use_collect_set
        else F.countDistinct(F.when(applicable, F.col("_row_key")))
    )
    aggs = [
        F.count(F.lit(1)).alias("input_rows"),
        as_int(F.col("_key_null")).alias("rejected_rows"),
        as_int(F.col("_is_stale")).alias("stale_rows"),
        as_int(applicable).alias("applicable_rows"),
        entity_expr.alias("entity_rows"),
    ]
    aggs += [as_int(applicable & F.col(f"_cn__{c.name}")).alias(f"_cn__{c.name}")
             for c in spec.columns if c.can_cast_null]
    aggs += [as_int(applicable & F.col(f"_unset__{c.name}")).alias(f"_unset__{c.name}")
             for c in spec.columns if c.is_time and c.convert_rule != "ISO_UTC_TS"]
    row = rows.agg(*aggs).first().asDict()
    out = {k: int(v or 0) for k, v in row.items()}
    out["upsert_event_rows"], out["delete_event_rows"] = out["applicable_rows"], 0
    return out

def resolve_latest(spec: TableSpec, rows: DataFrame) -> DataFrame:
    """Dòng được áp dụng -> 1 dòng / khoá bảng. Thứ tự chọn: tài liệu mới nhất (crawled_at, event_id), rồi dedup_order
    của bảng (NULL xếp cuối), rồi vị trí trong mảng. _first_seen_at / _last_seen_at = min / max crawled_at của khoá trong lần chạy."""
    order = [F.col("_cdc_ts_ms").desc(), F.col("_raw_ingested_at").desc(), F.col("_event_id").desc()]
    order += [F.col(n).desc_nulls_last() if desc else F.col(n).asc_nulls_last() for n, desc in spec.dedup_order]
    if "_pos" in rows.columns:
        order.append(F.col("_pos").asc_nulls_last())
    by_key = Window.partitionBy(*spec.key_cols)
    return (rows.withColumn("_first_seen_at", F.min("_crawled_at").over(by_key))
                .withColumn("_last_seen_at", F.max("_crawled_at").over(by_key))
                .withColumn("_rn", F.row_number().over(by_key.orderBy(*order)))
                .where("_rn = 1").drop("_rn"))

def build_merge_sql(spec: TableSpec, target: str, view: str, merge_clock: str) -> str:
    """Câu MERGE. Guard (_crawled_at, _event_id) giữ nguyên. created_at chỉ khi INSERT. updated_at khi guard đúng.
    [SỬA 14/10] Không còn nhánh soft-hide. Không DELETE."""
    if not UTC_TS_RE.fullmatch(merge_clock):
        raise ConfigError(f"đồng hồ MERGE không đúng dạng: {merge_clock}")
    clock = f"to_utc_timestamp(CAST('{merge_clock}' AS TIMESTAMP), current_timezone())"
    on = " AND ".join(f"t.`{k}` = s.`{k}`" for k in spec.key_cols)
    updates = [f"t.`{c.name}` = s.`{c.name}`" for c in spec.columns if not c.is_key]
    updates += ["t.`_crawled_at` = s.`_crawled_at`", "t.`_event_id` = s.`_event_id`",
                "t.`_first_seen_at` = least(t.`_first_seen_at`, s.`_first_seen_at`)",
                "t.`_last_seen_at` = greatest(t.`_last_seen_at`, s.`_last_seen_at`)",
                f"t.`updated_at` = {clock}"]
    tech_expr = {
        "_crawled_at": "s.`_crawled_at`", "_event_id": "s.`_event_id`",
        "_first_seen_at": "s.`_first_seen_at`", "_last_seen_at": "s.`_last_seen_at`",
        "created_at": clock, "updated_at": clock,
    }
    tech_names = [n for n, _ in SNAPSHOT_TECH_COLUMNS]
    if set(tech_expr) != set(tech_names):
        raise ConfigError(f"cột kỹ thuật MERGE lệch SNAPSHOT_TECH_COLUMNS: {sorted(tech_expr)} / {tech_names}")
    insert_cols = [f"`{c.name}`" for c in spec.columns] + [f"`{n}`" for n in tech_names]
    insert_vals = [f"s.`{c.name}`" for c in spec.columns] + [tech_expr[n] for n in tech_names]
    sep = ",\n        "
    return (
        f"MERGE INTO {target} AS t\n"
        f"USING {view} AS s\n"
        f"ON {on}\n"
        f"WHEN MATCHED AND (s.`_doc__{TAKEOVER_DOC_COL}`\n"
        f"                  OR s.`_crawled_at` > coalesce(t.`_crawled_at`, TIMESTAMP'{MIN_TS:%Y-%m-%d %H:%M:%S}')\n"
        f"                  OR (s.`_crawled_at` = t.`_crawled_at` AND s.`_event_id` >= coalesce(t.`_event_id`, ''))) THEN UPDATE SET\n"
        f"        {sep.join(updates)}\n"
        f"WHEN NOT MATCHED THEN INSERT\n"
        f"        ({', '.join(insert_cols)})\n"
        f"        VALUES ({', '.join(insert_vals)})"
    )

def merge_into_target(spec: TableSpec, latest: DataFrame, ctx: RunContext) -> tuple:
    """MERGE dòng mới nhất mỗi khoá vào bảng đích -> (inserted, updated)."""
    merge_clock = utc_ts_text(utc_now())
    cols = [c.name for c in spec.columns] + ["_crawled_at", "_event_id", "_first_seen_at", "_last_seen_at", f"_doc__{TAKEOVER_DOC_COL}"]
    source = latest.select(*cols)
    return run_merge(source, spec.fq_name, lambda target, view: build_merge_sql(spec, target, view, merge_clock),
                     f"_v_{ctx.exec_id[:8]}_{spec.trg_tbl}")

def doc_state_latest(rows: DataFrame) -> DataFrame:
    """Dòng được áp dụng -> 1 dòng / _entity_key (poi_id) theo tài liệu mới nhất, đủ cột cho state_rows (lib §13)."""
    w = Window.partitionBy("_entity_key").orderBy(F.col("_cdc_ts_ms").desc(), F.col("_raw_ingested_at").desc(),
                                                  F.col("_event_id").desc())
    return (rows.select("_entity_key", "_op", "_cdc_ts_ms", "_cdc_lsn", "_raw_ingested_at", "_event_id")
                .withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn"))

def element_reject_rows(spec: TableSpec, rows: DataFrame, ctx: RunContext) -> DataFrame:
    """Phần tử lỗi của 1 bảng -> ctrl_cdc_reject. event_hash = sha256(bảng, định danh địa điểm, lang, phần tử, phần tử align):
    cùng phần tử lỗi ở các lần crawl sau -> reject_count + 1 thay vì thêm dòng."""
    needed = list(dict.fromkeys(spec.key_cols + [doc_key_column]))
    missing = F.concat_ws(",", *[F.when(F.col(k).isNull() | (F.trim(F.col(k).cast("string")) == ""), F.lit(k))
                                 for k in needed])
    note = f" (align_path {spec.align_path} khác số phần tử?)" if spec.align_path else ""
    opt = lambda c: F.coalesce(F.col(c).cast("string"), F.lit("")) if c in rows.columns else F.lit("")
    ident = [F.lit(spec.fq_name), *[opt(f"_doc__{c}") for c in RAW_DOC_ID], opt("_lang"), opt("_elem"), opt("_align")]
    extra = {k[1:]: F.col(k) for k in ("_lang", "_pos") if k in rows.columns}
    return reject_frame(
        rows, ctx,
        event_hash=F.sha2(F.concat_ws("\u0001", *ident), 256),
        src_object=F.lit(spec.src_object), trg_schema=F.lit(spec.trg_schema), trg_tbl=F.lit(spec.trg_tbl),
        entity_key=F.col(doc_key_column),
        reason=F.when(F.col("_parse_failed"), F.lit("INVALID_PAYLOAD")).otherwise(F.lit("MISSING_ENTITY_KEY")),
        detail=F.when(F.col("_parse_failed"), F.lit(f"phần tử của {spec.src_object} không phải JSON object"))
                .otherwise(F.concat(F.lit("khoá NULL/rỗng: "), missing, F.lit(note))),
        after=F.col("_elem") if "_elem" in rows.columns else F.lit(None),
        source_payload=doc_source_payload(extra),
    )

def _run_table(res: TableResult, docs: DataFrame, state_df: Optional[DataFrame], ctx: RunContext,
               row_bound: Optional[int] = None, target_info: Optional[dict] = None) -> None:
    """Các bước của 1 bảng; ghi kết quả vào res. Lỗi -> raise cho process_with_retry xử lý."""
    spec = res.spec
    if not ctx.full_reload:
        info = target_info.get((spec.trg_schema, spec.trg_tbl)) if target_info is not None else None
        if info is None:
            held = spark.table(T_CDC_STATE).where(
                (F.col("trg_schema") == spec.trg_schema) & (F.col("trg_tbl") == spec.trg_tbl)
            ).limit(1).count()
            exists = spark.catalog.tableExists(spec.fq_name)
            empty = exists and spark.table(spec.fq_name).limit(1).count() == 0
        else:
            exists, empty, held = info
        if held and (not exists or empty):
            raise ConfigError(
                f"{spec.trg_tbl}: target missing or empty but ctrl_cdc_state has state; run full_reload")
    note = ensure_target(spec, ctx.dry_run)
    if note:
        log(note, wave=res.wave, table=spec.trg_tbl)

    typed = build_table_typed(spec, docs).persist(StorageLevel.MEMORY_AND_DISK)
    res.cached.append(typed)
    prune_bound = (
        row_bound
        if (
            spec.load_mode in ("CDC", "DOC")
            or state_key == "doc"
            or (row_bound is not None and row_bound <= DOC_ARRAY_PRUNE_MAX_DOCS)
        )
        else None
    )
    collect_bound = row_bound if spec.load_mode in ("CDC", "DOC") else None
    table_st = prune_table_state(spec, typed, state_df, res.cached, prune_bound)
    rows = attach_table_state(typed, table_st).persist(StorageLevel.MEMORY_AND_DISK)
    res.cached.append(rows)
    use_collect_set = (
        spec.load_mode in ("CDC", "DOC")
        and collect_bound is not None
        and collect_bound <= MICRO_BATCH_MAX_ROWS
    )
    stats = table_stats(spec, rows, use_collect_set=use_collect_set)
    release_cached_frames(res.cached, keep=(rows,))
    for k in ("input_rows", "rejected_rows", "stale_rows", "applicable_rows",
              "entity_rows", "upsert_event_rows", "delete_event_rows"):
        setattr(res, k, stats[k])
    res.cast_null_detail = {k[len("_cn__"):]: v for k, v in stats.items() if k.startswith("_cn__") and v}
    res.cast_null_rows = sum(res.cast_null_detail.values())
    if res.cast_null_detail:
        if ctx.cast_null_policy == "FAIL" and not ctx.dry_run:
            raise CastNullError(
                f"{res.cast_null_rows} giá trị thành NULL khi chuyển kiểu {res.cast_null_detail}. Sửa data_type/"
                f"convert_rule trong ctrl_cfg_schema_registry rồi chạy lại bình thường; hoặc chấp nhận NULL: chạy "
                f"cast_null_policy = WARN")
        log(f"giá trị thành NULL khi chuyển kiểu: {res.cast_null_detail}", "WARN", res.wave, spec.trg_tbl)
    unset_detail = {k[len("_unset__"):]: v for k, v in stats.items() if k.startswith("_unset__") and v}
    if unset_detail:
        log(f"epoch 0 -> NULL: {unset_detail}", "INFO", res.wave, spec.trg_tbl)

    if res.rejected_rows:
        res.reject_df = element_reject_rows(spec, rows.where("_key_null"), ctx)

    if ctx.dry_run or res.applicable_rows == 0:
        release_cached_frames(res.cached, keep=(rows,) if res.rejected_rows else ())
        return

    eff_latest = res.entity_rows if res.entity_rows > 0 else res.applicable_rows
    applicable = rows.where("_applicable")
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
    release_cached_frames(res.cached, keep=(rows,))
    st_latest = doc_state_latest(applicable)
    if eff_latest <= LATEST_COALESCE_MAX_ROWS:
        st_latest = st_latest.coalesce(1)
    elif eff_latest <= MICRO_BATCH_MAX_ROWS:
        st_latest = st_latest.coalesce(2)
    if eff_latest <= MICRO_BATCH_MAX_ROWS:
        st_latest = st_latest.persist(StorageLevel.MEMORY_AND_DISK)
        res.cached.append(st_latest)
        st_latest.count()
        release_cached_frames(res.cached, keep=(rows, st_latest) if res.rejected_rows else (st_latest,))
    res.state_df = state_rows(spec, st_latest, ctx)

def process_table(spec: TableSpec, docs: DataFrame, state_df: Optional[DataFrame],
                  ctx: RunContext, wave: int, row_bound: Optional[int] = None,
                  target_info: Optional[dict] = None) -> TableResult:
    """Chạy trong luồng của wave; retry lỗi tạm thời, không bao giờ raise (process_with_retry của lib §14)."""
    return process_with_retry(spec, wave, ctx,
                              lambda res: _run_table(res, docs, state_df, ctx, row_bound, target_info))

def reset_takeover_state(takeover_ids: DataFrame, specs: list, ctx: RunContext,
                         n_take: Optional[int] = None) -> int:
    """[THÊM 19/11] D-5: xoá ctrl_cdc_state của poi takeover trước load_state. Chỉ đúng src_tbl."""
    targets = spark.createDataFrame([(s.trg_schema, s.trg_tbl) for s in specs], "trg_schema string, trg_tbl string")
    keys = takeover_ids.crossJoin(targets).select(
        "trg_schema", "trg_tbl", F.col("_k").alias("entity_key"))
    cond = ("t.trg_schema = s.trg_schema AND t.trg_tbl = s.trg_tbl AND t.entity_key = s.entity_key"
            + src_partition_cond(ctx.src_tbl))
    with_retry(lambda: DeltaTable.forName(spark, T_CDC_STATE).alias("t").merge(keys.alias("s"), cond)
               .whenMatchedDelete().execute(), "ctrl_cdc_state takeover")
    return int(n_take) * len(specs) if n_take is not None else keys.count()

# %% cell id=029cb77f
def commit(classified: DataFrame, profile: Profile, results: list, ctx: RunContext) -> None:
    """Thứ tự: state -> reject -> table log. Chết giữa chừng: lần sau đọc lại, state lọc tài liệu đã áp dụng."""
    commit_state(results, ctx.src_tbl)
    parts = [r.reject_df for r in results if r.status == "SUCCESS" and r.reject_df is not None]
    elem_rej = sum(r.rejected_rows for r in results if r.status == "SUCCESS")
    if profile.rejected_rows:
        parts.append(doc_reject_rows(classified.where("_status = 'REJECTED'"), ctx))
    merge_rejects(parts, f"tài liệu lỗi={profile.rejected_rows}, phần tử lỗi={elem_rej}",
                  ctx.src_tbl, row_bound=profile.rejected_rows + elem_rej)
    append_rows(T_LOG_TABLE_RUN, [table_log_row(r, ctx) for r in results])

# %% cell id=84cc99f5
def build_context() -> RunContext:
    """Tham số notebook -> RunContext (kiểm tra tham số riêng của nguồn). run_mode: DRY_RUN > FULL_RELOAD > INCREMENTAL."""
    errors = []
    if not is_fq_name(f"{src_schema}.{src_tbl}"):
        errors.append(f"src_schema/src_tbl không hợp lệ: {src_schema}.{src_tbl}")
    policy = str(cast_null_policy or "").strip().upper()
    if policy not in CAST_NULL_POLICIES:
        errors.append(f"cast_null_policy phải là {' | '.join(CAST_NULL_POLICIES)}, đang là {cast_null_policy!r}")
    for name, value in (("doc_key_column", doc_key_column),):
        if not is_identifier(str(value or "")):
            errors.append(f"{name} không hợp lệ: {value!r}")
    if state_key not in ("doc", "row"):
        errors.append(f"state_key phải là doc | row, đang là {state_key!r}")
    if errors:
        raise ConfigError("Tham số sai:\n  - " + "\n  - ".join(errors))
    exec_id = str(uuid.uuid4())
    filters = split_csv(table_filter)
    params = {
        "pl_name": pl_name, "run_id": run_id, "src_schema": src_schema, "src_tbl": src_tbl,
        "max_parallel": int(max_parallel), "max_retries": int(max_retries), "table_filter": filters,
        "full_reload": to_bool(full_reload), "dry_run": to_bool(dry_run), "stop_on_failure": to_bool(stop_on_failure),
        "running_timeout_minutes": int(running_timeout_minutes), "allow_full_scan": to_bool(allow_full_scan),
        "cast_null_policy": policy, "sources": split_csv(sources),
        "doc_key_column": doc_key_column, "state_key": state_key,
    }
    return RunContext(
        exec_id=exec_id, run_id=str(run_id or "").strip() or exec_id, pl_name=pl_name, nb_name=NB_NAME,
        src_schema=src_schema, src_tbl=src_tbl,
        run_mode="DRY_RUN" if params["dry_run"] else "FULL_RELOAD" if params["full_reload"] else "INCREMENTAL",
        table_filter=filters, overlap_minutes=None, max_parallel=params["max_parallel"],
        max_retries=params["max_retries"], full_reload=params["full_reload"], dry_run=params["dry_run"],
        stop_on_failure=params["stop_on_failure"], running_timeout_minutes=params["running_timeout_minutes"],
        run_params=json.dumps(params, ensure_ascii=False), started_at=utc_now(),
        allow_full_scan=params["allow_full_scan"], cast_null_policy=policy,
    )

def check_config(ctx: RunContext, specs: list) -> None:
    """Kiểm tra phần cấu hình riêng của nguồn (sau load_table_specs, trước khi nhận khoá):
    mọi bảng có cột doc_key_column (entity_key của state); mọi cột raw cần đọc có trong bảng raw.
    Sai -> ConfigError, chưa ghi gì."""
    errors = [f"{s.fq_name}: không có cột {doc_key_column} (doc_key_column, dùng làm entity_key của ctrl_cdc_state)"
              for s in specs if doc_key_column not in [c.name for c in s.columns]]
    raw_cols = set(spark.table(ctx.raw_fq).columns)
    missing = [c for c in doc_columns(specs) if c not in raw_cols]
    if missing:
        errors.append(f"{ctx.raw_fq} thiếu cột {missing} (RAW_* của notebook hoặc _doc.<cột> trong registry)")
    schemas = {s.trg_schema for s in specs}
    if len(schemas) != 1:
        errors.append(f"trg_schema không thống nhất: {sorted(schemas)}")
    if doc_key_column != "poi_id":
        errors.append(f"doc_key_column phải là poi_id, đang là {doc_key_column!r}")
    clash = set(SYNTHETIC_DOC_COLS) & raw_cols
    if clash:
        errors.append(f"{ctx.raw_fq} có cột synthetic {sorted(clash)}")
    for spec in specs:
        poi = next((c for c in spec.columns if c.name == "poi_id"), None)
        if poi is None or poi.convert_rule != "HASH_MD5_UUID" or list(poi.paths) != ["_doc.source_name", "_doc.source_id"]:
            errors.append(f"{spec.fq_name}: poi_id phải là HASH_MD5_UUID của _doc.source_name,_doc.source_id")
        for name in IDENTITY_KEY_COLUMNS:
            col = next((c for c in spec.columns if c.name == name), None)
            if col is not None and (not col.paths or col.paths[0] != "_doc.source_name"):
                errors.append(f"{spec.fq_name}.{name}: phần đầu json_path phải là _doc.source_name")
    if any(s.trg_tbl == POI_TABLE for s in specs):
        poi_spec = next(s for s in specs if s.trg_tbl == POI_TABLE)
        src_col = next((c for c in poi_spec.columns if c.name == "source_name"), None)
        if src_col is None or list(src_col.paths) != ["_doc.source_name"]:
            errors.append(f"{POI_TABLE}.source_name phải có đúng path _doc.source_name")
    for s in specs:
        if s.load_mode not in EXTRACT_MODES:
            errors.append(f"{s.fq_name}: load_mode {s.load_mode} không thuộc {EXTRACT_MODES}")
        for col in s.columns:
            for p in col.paths:
                if p.split(".", 1)[0] in FORBIDDEN_PATH_HEADS:
                    errors.append(f"{s.fq_name}.{col.name}: đường dẫn {p} bị cấm ở L1")
    if errors:
        raise ConfigError("Cấu hình sai:\n  - " + "\n  - ".join(errors))

def process_run(ctx: RunContext, specs: list, out: RunOutcome) -> None:
    """Phần riêng của nguồn trong 1 lần chạy (bên trong run_controlled, sau khi nhận khoá + chốt version):
    đọc raw -> phân loại + parse -> profile -> state -> 1 wave các bảng -> trạng thái -> commit."""
    t0 = time.time()
    owners, poi_v = poi_owner_snapshot(specs)
    takeover_enabled = not ctx.table_filter and any(s.trg_tbl == POI_TABLE for s in specs)
    raw = read_raw(ctx, doc_columns(specs))
    log(f"đọc raw: {ctx.read_mode} | {ctx.read_note or ''}")
    if ctx.raw_empty:
        out.extra["sgm_valid"] = 0
        out.extra["google_owned_stored"] = owners.where(F.col("_owner") == PRIORITY_SOURCE).count()
        out.extra["google_owned_in_run"] = 0
        out.extra["google_priority_skipped"] = 0
        out.extra["takeover_enabled"] = takeover_enabled
        out.extra["takeover_poi"] = 0
        out.extra["poi_owner_version"] = poi_v
        out.extra["takeover_deferred"] = 0
        out.extra["watch"] = {"unmapped_top_keys": {}, "mapped_heads_missing": {}}
        out.extra["docs_by_table"] = {s.trg_tbl: 0 for s in specs}
        out.extra["bad_shape"] = {}
        out.profile = Profile()
        log(f"đọc 0 | hợp lệ 0 | bỏ qua 0 | lỗi 0 | watermark_to None ({time.time() - t0:.0f}s)")
        poi_first = [s for s in specs if s.trg_tbl == POI_TABLE]
        children = [s for s in specs if s.trg_tbl != POI_TABLE]
        ordered = (poi_first + children) if poi_first else list(specs)
        now = utc_now()
        out.results.extend(TableResult(spec=s, status="NO_DATA", started_at=now, ended_at=now) for s in ordered)
        out.status = "NO_DATA"
        if not ctx.dry_run:
            t0 = time.time()
            append_rows(T_LOG_TABLE_RUN, [table_log_row(r, ctx) for r in out.results])
            log(f"commit xong ({time.time() - t0:.0f}s)")
        return

    raw_docs = classify_docs(raw, top_fields(specs)).persist(StorageLevel.MEMORY_AND_DISK)
    out.cached.append(raw_docs)
    src_name = F.lower(F.trim(F.col(f"_doc__{RAW_DOC_ID[0]}")))
    valid_cond = F.col("_status") == "VALID"
    valid_google = valid_cond & (src_name == F.lit(PRIORITY_SOURCE))
    pre = raw_docs.withColumn("_gid", F.col(f"_doc__{RAW_DOC_ID[1]}").cast("string"))
    pre = pre.withColumn("_gpoi", F.when(valid_cond, F.expr(
        derived_sql([f"_doc__{IDENTITY_DOC_COL}", "_gid"], "HASH_MD5_UUID"))))
    pre_stats = pre.agg(
        F.count(F.lit(1)).alias("raw_total"),
        F.sum(F.when(valid_cond, 1).otherwise(0)).alias("valid_total"),
        F.sum(F.when(valid_cond & src_name.isin(sorted(IDENTITY_SOURCE.keys())), 1).otherwise(0)).alias("sgm_valid"),
        F.sum(F.when(valid_google, 1).otherwise(0)).alias("google_valid"),
    ).first()
    valid_total = int(pre_stats["valid_total"] or 0)
    sgm_valid = int(pre_stats["sgm_valid"] or 0)
    google_valid = int(pre_stats["google_valid"] or 0)
    out.extra["sgm_valid"] = sgm_valid
    out.extra["google_owned_stored"] = owners.where(F.col("_owner") == PRIORITY_SOURCE).count()
    if google_valid == 0:
        out.extra["google_owned_in_run"] = 0
    elif google_valid <= MICRO_BATCH_MAX_ROWS:
        g_row = pre.where(valid_google).agg(F.size(F.collect_set("_gpoi")).alias("n")).first()
        out.extra["google_owned_in_run"] = int((g_row["n"] if g_row is not None else 0) or 0)
    else:
        g_row = pre.where(valid_google).agg(F.countDistinct("_gpoi").alias("n")).first()
        out.extra["google_owned_in_run"] = int((g_row["n"] if g_row is not None else 0) or 0)

    joined_owners = False
    if sgm_valid == 0 and (google_valid == 0 or not takeover_enabled):
        classified = raw_docs.withColumn(f"_doc__{TAKEOVER_DOC_COL}", F.lit(False))
        takeover_ids = spark.createDataFrame([], "_k string")
        n_take = 0
    else:
        joined_owners = True
        owners_for_join = owners
        if valid_total <= MICRO_BATCH_MAX_ROWS:
            batch_pois = (
                pre.where(valid_cond & F.col("_gpoi").isNotNull())
                .select(F.col("_gpoi").alias("_k"))
                .distinct()
                .coalesce(1)
                .persist(StorageLevel.MEMORY_AND_DISK)
            )
            out.cached.append(batch_pois)
            if batch_pois.count() > 0:
                owners_for_join = (
                    owners.join(batch_pois, "_k", "left_semi")
                    .persist(StorageLevel.MEMORY_AND_DISK)
                )
                out.cached.append(owners_for_join)
                owners_for_join.count()
            else:
                owners_for_join = spark.createDataFrame([], "_k string, _owner string")
        classified, takeover_ids = apply_source_priority(raw_docs, owners_for_join, takeover_enabled)
        classified = classified.persist(StorageLevel.MEMORY_AND_DISK)
        takeover_ids = takeover_ids.persist(StorageLevel.MEMORY_AND_DISK)
        out.cached += [classified, takeover_ids]
        n_take = takeover_ids.count()

    out.extra["takeover_enabled"] = takeover_enabled
    out.extra["takeover_poi"] = n_take
    out.extra["poi_owner_version"] = poi_v
    out.extra["takeover_deferred"] = 0
    out.profile, counts, watch, shapes = profile_docs(classified, specs)
    if joined_owners:
        release_cached_frames(out.cached, keep=(classified, takeover_ids))
    out.extra["google_priority_skipped"] = int(
        sum((out.profile.ignored_detail.get("GOOGLE_PRIORITY") or {}).values())
    )
    log(f"đọc {out.profile.read_rows} | hợp lệ {out.profile.valid_rows} | bỏ qua {out.profile.ignored_rows} "
        f"| lỗi {out.profile.rejected_rows} | watermark_to {out.profile.watermark_to} ({time.time() - t0:.0f}s)")
    if watch.get("unmapped_top_keys"):
        log(f"unmapped_top_keys: {watch['unmapped_top_keys']}", "INFO")
    if watch.get("mapped_heads_missing"):
        log(f"mapped_heads_missing: {watch['mapped_heads_missing']}", "WARN")
    if shapes:
        log(f"khối không phải mảng JSON (bảng không nhận dòng từ tài liệu đó): {shapes}", "WARN")
    out.extra["watch"] = watch
    out.extra["docs_by_table"] = counts
    out.extra["bad_shape"] = shapes

    if n_take and not ctx.dry_run:
        out.extra["takeover_state_keys"] = reset_takeover_state(takeover_ids, specs, ctx, n_take=n_take)
    active_specs = [s for s in specs if counts[s.trg_tbl] > 0]
    target_info = {}
    if not ctx.full_reload and active_specs:
        target_info = check_nonempty_targets(active_specs, ctx.src_tbl, ctx=ctx)
    state_df = None
    if not ctx.full_reload and active_specs:
        state_df = load_state(active_specs, ctx.src_tbl, ctx=ctx)
        needs_shared_state = (
            any(
                (counts[s.trg_tbl] > MICRO_BATCH_MAX_ROWS)
                or (s.load_mode != "DOC" and state_key != "doc" and counts[s.trg_tbl] > DOC_ARRAY_PRUNE_MAX_DOCS)
                for s in active_specs
            )
            or (ctx._prune_by_src is False and len(active_specs) > 1)
        )
        if needs_shared_state:
            state_df = state_df.persist(StorageLevel.MEMORY_AND_DISK)
            out.cached.append(state_df)
            state_df.count()
    docs = classified.where("_status = 'VALID'")
    worker = lambda frame: (
        lambda spec, wave: process_table(
            spec, frame, state_df, ctx, wave, counts[spec.trg_tbl], target_info
        )
    )
    if not n_take:
        poi_first = [s for s in specs if s.trg_tbl == POI_TABLE]
        children = [s for s in specs if s.trg_tbl != POI_TABLE]
        if poi_first:
            run_tables(poi_first, lambda s: counts[s.trg_tbl], worker(docs), ctx, out.results)
            poi_ok = all(r.status in ("SUCCESS", "NO_DATA") for r in out.results)
            if poi_ok:
                run_tables(children, lambda s: counts[s.trg_tbl], worker(docs), ctx, out.results)
            else:
                now = utc_now()
                out.results += [TableResult(spec=s, status="SKIPPED", started_at=now, ended_at=now,
                                            error_message="poi gate: slv_3p_poi failed") for s in children]
        else:
            run_tables(specs, lambda s: counts[s.trg_tbl], worker(docs), ctx, out.results)
    else:
        rest = [s for s in specs if s.trg_tbl != POI_TABLE]
        poi = [s for s in specs if s.trg_tbl == POI_TABLE]
        run_tables(rest, lambda s: counts[s.trg_tbl], worker(docs), ctx, out.results)
        gate_ok = all(r.status in ("SUCCESS", "NO_DATA") for r in out.results)
        out.extra["takeover_deferred"] = 0 if gate_ok else n_take
        if not gate_ok and ctx.stop_on_failure:
            now = utc_now()
            out.results += [TableResult(spec=s, status="SKIPPED", started_at=now, ended_at=now,
                                        error_message="takeover gate: earlier tables failed") for s in poi]
        else:
            poi_docs = docs if gate_ok else docs.where(f"NOT _doc__{TAKEOVER_DOC_COL}")
            run_tables(poi, lambda s: counts[s.trg_tbl], worker(poi_docs), ctx, out.results)
    out.status = decide_status(out.results)
    if not ctx.dry_run:
        t0 = time.time()
        commit(classified, out.profile, out.results, ctx)
        log(f"commit xong ({time.time() - t0:.0f}s)")

def run_extract() -> dict:
    """Luồng chính. Cấu hình sai -> raise trước khi ghi gì. Không nhận được khoá -> SKIPPED_CONCURRENT.
    Lỗi khác -> FAILED, vẫn đóng watermark, run log và nhả khoá (run_controlled)."""
    ctx = build_context()
    assert_utc_format()
    assert_rule_sql()
    specs, _ = load_table_specs(ctx, EXTRACT_MODES)
    check_config(ctx, specs)
    load_watermark(ctx)
    log(f"{ctx.raw_fq} | mode={ctx.run_mode} | {len(specs)} bảng | last_src_version={ctx.src_version_from} "
        f"| watermark={ctx.watermark_from} | exec_id={ctx.exec_id}")
    return run_controlled(ctx, lambda out: process_run(ctx, specs, out))

RUN_SUMMARY = run_extract()

# %% cell id=f33f88d2
_summary_json = json.dumps(RUN_SUMMARY, ensure_ascii=False, default=str)
print(json.dumps(RUN_SUMMARY, ensure_ascii=False, indent=2, default=str))
if RUN_SUMMARY["status"] in ("FAILED", "PARTIAL_FAILED", "SKIPPED_CONCURRENT"):
    raise RuntimeError(f"{NB_NAME} {RUN_SUMMARY['status']}: {_summary_json}")
notebookutils.notebook.exit(_summary_json)
