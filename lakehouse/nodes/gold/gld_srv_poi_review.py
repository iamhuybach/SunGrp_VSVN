# ADR-0010
FABRIC_NOTEBOOK_NAME = 'NB_GLD_SRV_POI_REVIEW'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=srvrvparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=srvrvbuild
REVIEW_COLS = ("review_id", "poi_id", "rating", "text", "time", "author_name")
RATING_COLS = ("poi_id", "rating_overall", "rating_count")
SOURCE_TYPES = {
    "slv_3p_poi_review": {"rating": "decimal(4,2)"},
    "slv_3p_poi_rating": {"rating_overall": "decimal(4,2)", "rating_count": "bigint"},
}
SOURCE_NAME = "google"
OUT_COLS = ("review_id", "poi_id", "rating_overall", "rating_count", "title", "review_text",
            "rating", "review_date", "author_name", "source_name")

def _require(df, cols, name, hint=""):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ConfigError(f"gld_srv_poi_review: {name} thiếu {missing}{hint}")

def _types(df, name):
    got = dict(df.dtypes)
    bad = {c: got[c] for c, t in SOURCE_TYPES[name].items() if got[c] != t}
    if bad:
        raise ConfigError(f"gld_srv_poi_review: {name} sai kiểu {bad}, cần {SOURCE_TYPES[name]}")

def gate_parent(df, poi, ctx):
    """Giữ dòng có poi_id trong slv_3p_poi (left_semi). Đếm poi_id mồ côi bị bỏ vào qg_json."""
    keys = poi.select("poi_id").where(F.col("poi_id").isNotNull()).distinct().withColumn("_in_poi", F.lit(1))
    tagged = df.join(keys, "poi_id", "left").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(tagged)
    dropped = tagged.where(F.col("_in_poi").isNull()).agg(F.countDistinct("poi_id").alias("n")).first()["n"]
    ctx.warn("orphan_poi_dropped", dropped)
    return tagged.where(F.col("_in_poi").isNotNull()).drop("_in_poi")

def build(ctx):
    rv = ctx.input("review")
    rt = ctx.input("rating")
    poi = ctx.input("poi")
    _require(rv, REVIEW_COLS, "slv_3p_poi_review")
    _require(rt, RATING_COLS, "slv_3p_poi_rating")
    _require(poi, ("poi_id",), "slv_3p_poi")
    _types(rv, "slv_3p_poi_review")
    _types(rt, "slv_3p_poi_rating")
    rv = gate_parent(rv, poi, ctx)
    rt = rt.select(*RATING_COLS).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(rt)
    dup = rt.where(F.col("poi_id").isNotNull()).groupBy("poi_id").count().where("count > 1").count()
    if dup:
        raise QualityGateError(f"gld_srv_poi_review: slv_3p_poi_rating {dup} poi_id có hơn một dòng")
    review = rv.select("review_id", "poi_id", "rating", F.col("text").alias("review_text"),
                       F.col("time").alias("review_date"), "author_name",
                       F.lit(SOURCE_NAME).alias("source_name"),
                       F.lit(None).cast("string").alias("title"))
    rows = review.join(rt.withColumn("_rated", F.lit(True)), "poi_id", "left").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(rows)
    ctx.metrics.update(rating_matched=rows.where("_rated IS NOT NULL").count())
    return apply_field_overrides(
        rows.select(*OUT_COLS),
        ctx.input("overrides"),
        "srv_poi_review",
        ("review_id",),
        OUT_COLS,
        ctx,
        allow_insert=False,
        deleted_at_col=OVERRIDE_DELETED_AT_COL,
        keep_owner_col=OVERRIDE_KEEP_OWNER_COL,
    )

SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_review",
    inputs={"review": "slv_3p_poi_review", "rating": "slv_3p_poi_rating", "poi": "slv_3p_poi",
            "overrides": "slv_poi_change_field_override"},
    pk=("review_id",),
    build=build,
    required_inputs=("review", "poi"),
    write_mode="MERGE",
    reads_self=True,
    deleted_at_col="_ov_deleted_at",
    keep_owner_col="_ov_keep_owner",
)

# %% cell id=srvrvres
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=srvrvexit
notebookutils.notebook.exit(finish_node(RES))
