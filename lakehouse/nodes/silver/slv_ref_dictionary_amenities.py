FABRIC_NOTEBOOK_NAME = 'NB_SLV_REF_DICTIONARY_AMENITIES'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=dictparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"
p_selftest = "false"

# %% cell id=dictbuild
CATEGORY_GROUPS = ("main_category", "core_competency", "main_cuisine", "business_category",
                   "business_model", "vehicle_types", "business_type")
KEY = ("source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang")
VALUE_COLS = ("business_sector_code", "business_sector", "category_group_code", "category_group",
              "amenity_group", "enum_label")
OUT_COLS = KEY + ("is_category",) + VALUE_COLS + ("enum_map_id", "amenity_id")
NON_KEY_REQUIRED = ("is_category",) + VALUE_COLS + ("enum_map_id", "amenity_id")
TECH_L1 = ("_loaded_at", "_pipeline_run_id", "_watermark_from")
ORDER = (F.col("updated_at").desc(), F.col("_loaded_at").desc(), F.col("_pipeline_run_id").desc())

def latest(df, pk, name, m):
    bad = df.where(" OR ".join(f"{c} IS NULL" for c in pk + ("updated_at",))).count()
    if bad:
        raise QualityGateError(f"{name}: {bad} dòng L1 thiếu khoá portal hoặc updated_at")
    content = [c for c in df.columns if c not in TECH_L1]
    h = df.withColumn("_h", F.sha2(F.to_json(F.struct(*content)), 256))
    grp = h.groupBy(*pk, "updated_at", "_h").count()
    m["l1_rows"][name] = df.count()
    m["l1_duplicate_versions"][name] = grp.agg(F.sum(F.col("count") - 1)).first()[0] or 0
    m["version_conflict"][name] = (grp.groupBy(*pk, "updated_at").count()
                                   .where("count > 1").count())
    m["l1_max_updated_at"][name] = str(df.agg(F.max("updated_at")).first()[0])
    w = Window.partitionBy(*pk).orderBy(*ORDER, F.col("_h").desc())
    return h.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn", "_h")

def full_gate(live, am, mp):
    """V6: khoá live không còn trong phiên bản L1 mới nhất -> (thiếu enum_map_id, thiếu (amenity_id, lang))."""
    if live is None:
        return 0, 0
    live = live.where("deleted_at IS NULL")
    a = live.select("amenity_id", "lang").distinct().join(
        am.select("amenity_id", "lang"), ["amenity_id", "lang"], "left_anti").count()
    b = live.select("enum_map_id").distinct().join(mp.select("enum_map_id"), "enum_map_id", "left_anti").count()
    return b, a

def quarantine(j):
    q = {}
    multi = j.groupBy("enum_map_id", "lang").count().where("count > 1").select("enum_map_id", "lang")
    q["map_multi_value"] = j.join(multi, ["enum_map_id", "lang"], "left_semi").count()
    j = j.join(multi, ["enum_map_id", "lang"], "left_anti")
    cat = F.col("is_category")
    gg = (j.where(cat & (F.col("source_name") == "google") & (F.col("map_type") == "gg_type"))
           .groupBy("enum_map_value").agg(F.countDistinct("enum_group_code", "enum_code").alias("n"))
           .where("n > 1").select("enum_map_value"))
    gg_rows = j.where(cat & (F.col("source_name") == "google") & (F.col("map_type") == "gg_type")).join(
        gg, "enum_map_value", "left_semi")
    q["gg_type_multi_category"] = gg_rows.count()
    j = j.join(gg_rows.select(*KEY), list(KEY), "left_anti")
    pn = (j.where(cat & (F.col("source_name") == "partner") & (F.col("map_type") == "enum"))
           .groupBy("business_sector_code", "enum_group_code", "enum_map_value")
           .agg(F.countDistinct("enum_code").alias("n")).where("n > 1").drop("n"))
    pn_rows = (j.where(cat & (F.col("source_name") == "partner") & (F.col("map_type") == "enum"))
                .join(pn, ["business_sector_code", "enum_group_code", "enum_map_value"], "left_semi"))
    q["partner_value_multi_code"] = pn_rows.count()
    return j.join(pn_rows.select(*KEY), list(KEY), "left_anti"), q

def build(ctx):
    m = {k: {} for k in ("l1_rows", "l1_duplicate_versions", "version_conflict", "inactive_rows", "l1_max_updated_at")}
    am_raw, mp_raw = ctx.input("amenity"), ctx.input("map")

    def _token(df):
        value = df.agg(F.max("_loaded_at")).first()[0]
        return "" if value is None else str(value)

    m["l1_max_loaded_at"] = {"amenity": _token(am_raw), "map": _token(mp_raw)}
    am = latest(am_raw, ("amenity_id", "lang"), "amenity", m).persist()
    mp = latest(mp_raw, ("enum_map_id",), "amenity_map_source", m).persist()
    ctx.cached = getattr(ctx, "cached", []) + [am, mp]
    miss_map, miss_am = full_gate(ctx.current_target(), am, mp)
    if miss_map or miss_am:
        raise QualityGateError(
            f"full_gate: thiếu enum_map_id={miss_map}, (amenity_id, lang)={miss_am}; giữ từ điển cũ")
    m["inactive_rows"] = {
        "amenity": am.where("NOT is_active").count(),
        "amenity_map_source": mp.where("NOT is_active").count(),
    }
    a, p = am.where("is_active"), mp.where("is_active")
    langs = a.select("lang").distinct()
    m["orphan_map_rows"] = (
        p.crossJoin(langs)
        .join(a.select("enum_group_code", "enum_code", "lang"),
              ["enum_group_code", "enum_code", "lang"], "left_anti")
        .count()
    )
    j = (
        p.alias("p").join(a.alias("a"), ["enum_group_code", "enum_code"])
        .select(
            F.col("p.source").alias("source_name"), "p.map_type", "p.enum_map_value",
            "enum_group_code", "enum_code", "a.lang",
            F.col("enum_group_code").isin(*CATEGORY_GROUPS).alias("is_category"),
            *[f"a.{c}" for c in VALUE_COLS], "p.enum_map_id", "a.amenity_id",
        )
    )
    out, m["quarantined_rows"] = quarantine(j)
    out = out.select(*OUT_COLS)
    m["category_rows"] = out.where("is_category").count()
    m["amenity_rows"] = out.where("NOT is_category").count()
    if m["category_rows"] + m["amenity_rows"] == 0:
        raise QualityGateError("dau_ra_rong: từ điển ra 0 dòng")
    m["sector_label_conflicts"] = (
        out.groupBy("business_sector_code", "lang")
        .agg(F.countDistinct("business_sector").alias("n")).where("n > 1").count()
    )
    ctx.metrics.update(m)
    return out

SPEC = NodeSpec(
    trg_tbl="slv_ref_dictionary_amenities",
    inputs={"amenity": "slv_pm_amenity", "map": "slv_pm_amenity_map_source"},
    pk=KEY,
    build=build,
    required_inputs=("amenity", "map"),
    block_checks=(("null_business_column", " OR ".join(f"{c} IS NULL" for c in NON_KEY_REQUIRED)),),
    warn_checks=(("category_gg_bool", "is_category AND map_type = 'gg_bool'"),),
    hash_exclude=(),
    soft_delete_set={},
)

# %% cell id=dictselftest
if str(p_selftest).strip().lower() == "true":
    live = spark.createDataFrame(
        [("m1", "a1", "vi", None), ("m2", "a1", "vi", None)],
        "enum_map_id string, amenity_id string, lang string, deleted_at timestamp",
    )
    am = spark.createDataFrame([("a1", "vi")], "amenity_id string, lang string")
    mp = spark.createDataFrame([("m1",)], "enum_map_id string")
    got = full_gate(live, am, mp)
    if got != (1, 0):
        raise AssertionError(f"full_gate {got} != (1, 0)")
    raised = False
    try:
        miss_map, miss_am = full_gate(live, am, mp)
        if miss_map or miss_am:
            raise QualityGateError(
                f"full_gate: thiếu enum_map_id={miss_map}, (amenity_id, lang)={miss_am}; giữ từ điển cũ")
    except QualityGateError:
        raised = True
    if not raised:
        raise AssertionError("cổng full_gate không raise QualityGateError")
    notebookutils.notebook.exit('{"status":"V6_PASS","full_gate":[1,0]}')

# %% cell id=dictnode
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=dictexit
notebookutils.notebook.exit(finish_node(RES))
