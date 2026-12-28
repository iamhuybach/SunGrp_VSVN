FABRIC_NOTEBOOK_NAME = 'NB_ENR_POI_INFO'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=6afb4f0e
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=36415d3b
GOOGLE, PARTNER = "google", "partner"
REQUIRED_COLS = {
    "entity": ("poi_id", "source_name", "source_id", "language_code", "website_url", "ward", "city",
               "business_category_code", "opening_hours_text",
               "booking_status", "booking_method", "booking_url"),
    "price": ("poi_id", "price_level", "price_min", "price_max"),
    "i18n": ("business_service_id", "locale"),
    "multi_lang": ("poi_id",),
    "destination": ("poi_id",),
}

def _keys(frame, column):
    return frame.select(F.col(column).alias("poi_id")).where(F.col("poi_id").isNotNull()).distinct()

def _present(ctx, role, key, keys):
    return ctx.input(role).select(key).where(F.col(key).isNotNull()).distinct().join(keys, key, "left_semi")

def _cost(price_min, price_max):
    both = price_min.isNotNull() & price_max.isNotNull()
    return F.when(both, F.round((price_min + price_max) / F.lit(2), 0)).cast("bigint")

def _review_json(reviews):
    window = Window.partitionBy("poi_id").orderBy(F.col("time").desc(), F.col("review_id").asc())
    top = (reviews.withColumn("rn", F.row_number().over(window)).where(F.col("rn") <= 20)
           .select("poi_id", F.struct(
               F.col("rn"), F.col("review_id"), F.substring(F.col("text"), 1, 350).alias("review_text"),
               F.col("time"), F.col("published_at")).alias("elem")))
    packed = top.groupBy("poi_id").agg(F.collect_list("elem").alias("elems"))
    payload = F.to_json(F.transform(F.array_sort(F.col("elems")), lambda row: F.struct(
        row.review_id.alias("review_id"), row.review_text.alias("review_text"),
        row.time.alias("time"), row.published_at.alias("published_at"))))
    return packed.select("poi_id", payload.alias("review_json"))

def _require(ctx):
    for role, cols in REQUIRED_COLS.items():
        have = {c.lower() for c in ctx.input(role).columns}
        missing = [c for c in cols if c not in have]
        if missing:
            raise ConfigError(f"gld_enr_poi_info: {ctx.spec.inputs[role]} thiếu cột {missing}")
    ent_dtypes = {c.lower(): t for c, t in ctx.input("entity").dtypes}
    bad_booking = {
        c: ent_dtypes.get(c)
        for c in ("booking_status", "booking_method", "booking_url")
        if ent_dtypes.get(c) != "string"
    }
    if bad_booking:
        raise ConfigError(f"gld_enr_poi_info: slv_poi_entity_non_enrich kiểu {bad_booking}, cần string")

def build(ctx: NodeContext) -> DataFrame:
    _require(ctx)
    spine = ctx.input("entity")
    keys = _keys(spine, "poi_id").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(keys)
    dropped = _keys(ctx.input("review"), "poi_id").join(keys, "poi_id", "left_anti").count()
    ctx.warn("review_poi_not_in_entity", dropped)
    for role in ("multi_lang", "destination"):
        ctx.warn(f"{role}_key_not_in_entity", ctx.input(role).select("poi_id").distinct().join(keys, "poi_id", "left_anti").count())
    e = spine.alias("e")
    r = ctx.input("rating").alias("r")
    pr = ctx.input("price").alias("pr")
    rj = _review_json(ctx.input("review").join(keys, "poi_id", "left_semi")).alias("rj")
    base = (e.join(r, F.col("e.poi_id") == F.col("r.poi_id"), "left")
             .join(pr, F.col("e.poi_id") == F.col("pr.poi_id"), "left")
             .join(rj, F.col("e.poi_id") == F.col("rj.poi_id"), "left"))
    ml = _present(ctx, "multi_lang", "poi_id", keys).alias("ml")
    dest = _present(ctx, "destination", "poi_id", keys).alias("dest")
    base = (base.join(ml, F.col("e.poi_id") == F.col("ml.poi_id"), "left")
            .join(dest, F.col("e.poi_id") == F.col("dest.poi_id"), "left"))
    source = F.lower(F.trim(F.col("e.source_name")))
    google = source == F.lit(GOOGLE)
    cost = _cost(F.col("pr.price_min"), F.col("pr.price_max"))
    out = base.select(
        F.col("e.poi_id").alias("poi_id"),
        F.col("e.source_name").alias("source_name"),
        F.col("e.source_id").alias("source_id"),
        F.col("e.language_code").alias("language_code"),
        F.col("e.poi_name").alias("poi_name"),
        F.col("e.poi_name_normalized").alias("poi_name_normalized"),
        F.col("e.types_json").alias("types"),
        F.col("e.operating_status").alias("operating_status"),
        F.col("e.primary_type").alias("primary_type"),
        F.col("e.website_url").alias("website_url"),
        F.col("e.house_number").alias("house_number"),
        F.col("e.street").alias("street"),
        F.col("e.ward").alias("ward"),
        F.col("e.city").alias("city"),
        F.col("e.full_address").alias("full_address"),
        F.col("e.lat").alias("lat"),
        F.col("e.lng").alias("lng"),
        F.col("e.business_sector").alias("business_sector"),
        F.col("e.business_category").alias("business_category"),
        F.col("e.business_category_code").alias("business_category_code"),
        F.when(google, F.col("r.rating_overall")).alias("rating"),
        F.when(google, F.col("r.rating_count")).alias("user_rating_count"),
        F.when(google, F.col("pr.price_level")).alias("price_level"),
        F.col("e.opening_hours_text").alias("opening_hours_text"),
        F.when(google, F.coalesce(F.col("rj.review_json"), F.lit("[]"))).alias("review_json"),
        cost.alias("cost"),
        F.col("ml.poi_id").isNotNull().alias("is_enriched_multi_lang"),
        F.col("dest.poi_id").isNotNull().alias("is_enriched_destination"),
        F.col("e.booking_status").alias("booking_status"),
        F.col("e.booking_method").alias("booking_method"),
        F.col("e.booking_url").alias("booking_url"),
    )
    out = out.persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(out)
    mismatch = (out.select("poi_id", "opening_hours_text").alias("g")
                .join(spine.select("poi_id", "opening_hours_text").alias("s"), "poi_id", "left")
                .where(~F.col("g.opening_hours_text").eqNullSafe(F.col("s.opening_hours_text"))).count())
    ctx.metrics.update(opening_hours_text_mismatch=mismatch)
    if mismatch:
        raise QualityGateError(f"gld_enr_poi_info: opening_hours_text_mismatch {mismatch} dòng khác slv_poi_entity_non_enrich")
    return out

SPEC = NodeSpec(
    trg_tbl="gld_enr_poi_info",
    inputs={
        "entity": "slv_poi_entity_non_enrich",
        "rating": "slv_3p_poi_rating", "price": "slv_3p_poi_price",
        "review": "slv_3p_poi_review", "i18n": "slv_pn_business_service_i18ns",
        "multi_lang": "slv_enr_poi_info_multi_lang", "destination": "slv_enr_poi_destination",
    },
    pk=("poi_id",),
    build=build,
    required_inputs=("entity",),
    block_checks=(
        ("google_cols_not_google", "coalesce(lower(trim(source_name)), '') <> 'google' AND (rating IS NOT NULL "
                                   "OR user_rating_count IS NOT NULL OR price_level IS NOT NULL OR review_json IS NOT NULL)"),
        ("enrich_flag_null", "is_enriched_multi_lang IS NULL OR is_enriched_destination IS NULL"),
        ("booking_not_partner", "coalesce(lower(trim(source_name)), '') <> 'partner' "
                                "AND coalesce(booking_status, booking_method, booking_url) IS NOT NULL"),
    ),
    warn_checks=(
        ("cost_null", "cost IS NULL"),
    ),
    write_mode="MERGE",
)

# %% cell id=71915be4
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=33e2a64a
notebookutils.notebook.exit(finish_node(RES))
