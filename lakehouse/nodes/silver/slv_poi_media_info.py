FABRIC_NOTEBOOK_NAME = 'NB_SLV_POI_MEDIA_INFO'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=slvmediaparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=slvmediabuild
from pyspark.sql import Window
from pyspark.sql import types as T

GOOGLE, PARTNER = "google", "partner"
MEDIA_3P_COLS = ("media_dedup_key", "poi_id", "photo_api_uri", "display_order", "width_px", "height_px",
                 "photographer", "blob_url")
OUT_COLS = ("media_id", "poi_id", "source_name", "photo_api_uri", "display_order", "width_px", "height_px",
            "photographer", "blob_url", "thumbnail_url", "is_cover", "is_active")
MEDIA_SCHEMA = T.ArrayType(T.StructType([T.StructField("url", T.StringType()),
                                         T.StructField("order", T.IntegerType())]))

def _require(df, cols, name):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ConfigError(f"slv_poi_media_info: {name} thiếu {missing}")

def _live(df):
    return df.where(~F.coalesce(F.col("deleted"), F.lit(False)))

def media_state(raw):
    """(mảng, rỗng, không parse được). Rỗng: SQL null, trắng, JSON null, []. Chỉ parse chuỗi bắt đầu bằng '['."""
    blank = raw.isNull() | F.trim(raw).isin("", "null")
    parsed = F.when(F.trim(raw).startswith("["), F.from_json(raw, MEDIA_SCHEMA))
    empty = blank | (parsed.isNotNull() & (F.size(parsed) == 0))
    return parsed, empty, ~blank & parsed.isNull()

def google_media(media):
    return media.select(F.col("media_dedup_key").alias("media_id"), "poi_id", F.lit(GOOGLE).alias("source_name"),
                        "photo_api_uri", "display_order", "width_px", "height_px", "photographer", "blob_url",
                        F.lit(None).cast("int").alias("_pos"),
                        F.col("updated_at").cast("timestamp").alias("_src_ts"))

def partner_media(i18n, services, ctx=None):
    vi = (_live(i18n).where(F.col("locale") == "vi")
          .select(F.col("business_service_id").alias("_sid"),
                  uuid_md5(F.col("business_service_id"), F.lit(PARTNER)).alias("poi_id"), F.col("media").alias("_mi"),
                  F.col("updated_at").cast("timestamp").alias("_ui")))
    svc = _live(services).select(F.col("id").alias("_sid"), F.col("media").alias("_ms"),
                                 F.col("updated_at").cast("timestamp").alias("_us"))
    arr_i, empty_i, bad_i = media_state(F.col("_mi"))
    arr_s, _empty_s, bad_s = media_state(F.col("_ms"))
    docs = (vi.join(svc, "_sid", "left")
            .select("poi_id", F.when(empty_i, arr_s).otherwise(arr_i).alias("_arr"), empty_i.alias("_fallback"),
                    F.when(empty_i, bad_s).otherwise(bad_i).alias("_bad"),
                    F.when(empty_i, F.col("_us")).otherwise(F.col("_ui")).alias("_src_ts")))
    elems = docs.select("poi_id", "_src_ts", F.posexplode("_arr").alias("_pos", "_e"))
    url = F.col("_e.url")
    kept = elems.where(url.isNotNull() & (F.trim(url) != ""))
    if ctx is not None:
        cached = docs.persist()
        try:
            stats = cached.agg(
                F.sum(F.when(F.col("_bad"), 1).otherwise(0)).alias("unparsed"),
                F.sum(F.when(F.col("_fallback") & (F.size(F.col("_arr")) > 0), 1).otherwise(0)).alias("fallback"),
            ).first()
            ctx.warn("partner_media_unparsed", stats["unparsed"])
            ctx.metrics["partner_fallback_docs"] = int(stats["fallback"] or 0)
            exprs = [F.sum(F.when(url.isNotNull() & (F.trim(url) != ""), 0).otherwise(1)).alias("n")]
            if ctx.mode == "DRY_RUN":
                key = F.when(url.isNotNull() & (F.trim(url) != ""), F.concat_ws("|", F.col("poi_id"), F.trim(url)))
                exprs.append((F.count(key) - F.countDistinct(key)).alias("dup"))
            elem = cached.select("poi_id", F.posexplode("_arr").alias("_pos", "_e")).agg(*exprs).first()
            ctx.warn("partner_url_dropped", elem["n"])
            if ctx.mode == "DRY_RUN":
                ctx.metrics["partner_media_collapsed"] = int(elem["dup"] or 0)
        finally:
            cached.unpersist()
    return kept.select(
        F.sha2(F.concat_ws("|", F.lit(PARTNER), F.col("poi_id"), F.trim(url)), 256).alias("media_id"), "poi_id",
        F.lit(PARTNER).alias("source_name"), F.lit(None).cast("string").alias("photo_api_uri"),
        F.col("_e.order").alias("display_order"), F.lit(None).cast("int").alias("width_px"),
        F.lit(None).cast("int").alias("height_px"), F.lit(None).cast("string").alias("photographer"),
        url.alias("blob_url"), "_pos", "_src_ts")

def collapse(df):
    order = Window.partitionBy("media_id", "poi_id").orderBy(
        F.col("_src_ts").desc_nulls_last(), F.col("display_order").asc_nulls_last(), F.col("_pos").asc_nulls_last(),
        F.col("blob_url").asc_nulls_last(), F.col("photo_api_uri").asc_nulls_last(),
        F.col("width_px").asc_nulls_last(), F.col("height_px").asc_nulls_last(),
        F.col("photographer").asc_nulls_last(), F.col("source_name").asc_nulls_last())
    return df.withColumn("_rn", F.row_number().over(order)).where(F.col("_rn") == 1).drop("_rn", "_src_ts")

def with_cover(df):
    order = Window.partitionBy("poi_id").orderBy(F.col("display_order").asc_nulls_last(),
                                                 F.col("_pos").asc_nulls_last(), F.col("media_id").asc())
    return df.withColumn("is_cover", F.row_number().over(order) == 1)

def gate_parent(df, poi, ctx):
    """Giữ dòng có poi_id trong slv_3p_poi (left_semi). Đếm poi_id mồ côi bị bỏ vào qg_json."""
    keys = poi.select("poi_id").where(F.col("poi_id").isNotNull()).distinct()
    dropped = df.join(keys, "poi_id", "left_anti").agg(F.countDistinct("poi_id").alias("n")).first()["n"]
    ctx.warn("orphan_poi_dropped", dropped)
    return df.join(keys, "poi_id", "left_semi")

def build(ctx):
    media, i18n, services = ctx.input("media_3p"), ctx.input("i18n"), ctx.input("services")
    poi = ctx.input("poi")
    _require(media, MEDIA_3P_COLS + ("updated_at",), "slv_3p_poi_media")
    _require(i18n, ("business_service_id", "locale", "media", "deleted", "updated_at"), "slv_pn_business_service_i18ns")
    _require(services, ("id", "media", "deleted", "updated_at"), "slv_pn_business_services")
    _require(poi, ("poi_id",), "slv_3p_poi")
    media = gate_parent(media, poi, ctx)
    rows = collapse(google_media(media).unionByName(partner_media(i18n, services, ctx)))
    rows = with_cover(rows)
    rows = rows.withColumn("thumbnail_url", F.lit(None).cast("string")).withColumn("is_active", F.lit(True))
    ctx.warn("poi_without_cover", 0)
    return rows.select(*OUT_COLS)

SPEC = NodeSpec(
    trg_tbl="slv_poi_media_info",
    inputs={"media_3p": "slv_3p_poi_media", "i18n": "slv_pn_business_service_i18ns",
            "services": "slv_pn_business_services", "poi": "slv_3p_poi"},
    pk=("media_id", "poi_id"),
    build=build,
    required_inputs=("media_3p", "i18n", "poi"),
    unique_checks=(("one_cover_per_poi", ("poi_id",), "is_cover"),),
    block_checks=(("media_required_null",
                   "poi_id IS NULL OR source_name IS NULL OR is_cover IS NULL OR is_active IS NULL"),),
    soft_delete_set={"is_active": "false"},
    write_mode="MERGE",
)

# %% cell id=slvmediares
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=slvmediaexit
notebookutils.notebook.exit(finish_node(RES))
