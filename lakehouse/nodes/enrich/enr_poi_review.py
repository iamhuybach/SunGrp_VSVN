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
    rv_all = ctx.input("review").where(F.col("review_id").isNotNull())
    live_ids = rv_all.select("review_id").distinct()
    ml_ids = ctx.input("multi_lang").select("review_id").where(F.col("review_id").isNotNull()).distinct()
    ctx.warn("multi_lang_key_not_in_review", ml_ids.join(live_ids, "review_id", "left_anti").count())
    rv = rv_all.join(ml_ids.withColumn("ml_hit", F.lit(True)), "review_id", "left")
    cast_rating = F.col("rating").cast("decimal(3,1)")
    overflow = rv.where(cast_rating.isNull() & F.col("rating").isNotNull()).count()
    if overflow:
        raise QualityGateError(f"rating_cast_overflow: {overflow}")
    review_date = iso_utc_ts(F.col("time"))
    mismatch = rv.where(~(review_date.eqNullSafe(F.col("published_at")))).count()
    ctx.warn("review_date_ne_published_at", mismatch)
    return rv.select(
        F.col("review_id"),
        F.col("poi_id"),
        cast_rating.alias("rating"),
        F.col("text").alias("review_text"),
        review_date.alias("review_date"),
        iso_utc_ts(F.col("time")).alias("review_updated_at"),
        F.col("ml_hit").isNotNull().alias("is_enriched_multi_lang"),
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
