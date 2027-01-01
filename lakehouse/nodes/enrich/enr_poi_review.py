FABRIC_NOTEBOOK_NAME = 'NB_ENR_POI_REVIEW'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=c8309a9e
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=04339a06
def build(ctx: NodeContext) -> DataFrame:
    rv_all = ctx.input("review").where(F.col("review_id").isNotNull()).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(rv_all)
    live_ids = rv_all.select("review_id").distinct()
    ml_ids = ctx.input("multi_lang").select("review_id").where(F.col("review_id").isNotNull()).distinct().persist(
        StorageLevel.MEMORY_AND_DISK
    )
    ctx.cached.append(ml_ids)
    ctx.warn("multi_lang_key_not_in_review", ml_ids.join(live_ids, "review_id", "left_anti").count())
    rv = rv_all.join(ml_ids.withColumn("ml_hit", F.lit(True)), "review_id", "left")
    cast_rating = F.col("rating").cast("decimal(3,1)")
    review_date = iso_utc_ts(F.col("time"))
    prepared = rv.select(
        F.col("review_id"),
        F.col("poi_id"),
        F.col("rating").alias("_raw_rating"),
        cast_rating.alias("rating"),
        F.col("text").alias("review_text"),
        review_date.alias("review_date"),
        F.col("published_at").alias("_pub_at"),
        F.col("ml_hit").isNotNull().alias("is_enriched_multi_lang"),
    ).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(prepared)
    stats = prepared.agg(
        F.sum(F.when(F.col("rating").isNull() & F.col("_raw_rating").isNotNull(), 1).otherwise(0)).alias("overflow"),
        F.sum(F.when(~(F.col("review_date").eqNullSafe(F.col("_pub_at"))), 1).otherwise(0)).alias("mismatch"),
    ).first()
    overflow = int(stats["overflow"] or 0)
    if overflow:
        raise QualityGateError(f"rating_cast_overflow: {overflow}")
    ctx.warn("review_date_ne_published_at", int(stats["mismatch"] or 0))
    return prepared.select(
        F.col("review_id"),
        F.col("poi_id"),
        F.col("rating"),
        F.col("review_text"),
        F.col("review_date"),
        F.col("review_date").alias("review_updated_at"),
        F.col("is_enriched_multi_lang"),
    )

SPEC = NodeSpec(
    trg_tbl="gld_enr_poi_review",
    inputs={"review": "slv_3p_poi_review", "multi_lang": "slv_enr_poi_review_multi_lang"},
    pk=("review_id",),
    build=build,
    required_inputs=("review",),
    block_checks=(("enrich_flag_null", "is_enriched_multi_lang IS NULL"),),
    write_mode="MERGE",
)

# %% cell id=abfc4e4d
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=97ef39ae
notebookutils.notebook.exit(finish_node(RES))
