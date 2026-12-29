# ADR-0008, ADR-0010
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
ALWAYS_REQUIRED = ("is_category", "business_sector_code", "business_sector", "enum_label", "enum_map_id", "amenity_id")
AMENITY_ONLY_REQUIRED = ("category_group_code", "category_group", "amenity_group")
NULL_BUSINESS_CHECK = (
    " OR ".join(f"{c} IS NULL" for c in ALWAYS_REQUIRED)
    + " OR (NOT is_category AND (" + " OR ".join(f"{c} IS NULL" for c in AMENITY_ONLY_REQUIRED) + "))"
    + " OR (is_category AND (" + " OR ".join(f"{c} IS NOT NULL" for c in AMENITY_ONLY_REQUIRED) + "))"
)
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

def full_gate(live, am, mp, cat):
    """V6: khoá live không còn trong phiên bản L1 mới nhất -> (thiếu enum_map_id, thiếu amenity (id, lang), thiếu category id)."""
    if live is None:
        return 0, 0, 0
    live = live.where("deleted_at IS NULL")
    b = live.select("enum_map_id").distinct().join(mp.select("enum_map_id"), "enum_map_id", "left_anti").count()
    a = (live.where("NOT is_category").select("amenity_id", "lang").distinct()
         .join(am.select("amenity_id", "lang"), ["amenity_id", "lang"], "left_anti").count())
    c = (live.where("is_category").select("amenity_id").distinct()
         .join(cat.select(F.col("id").alias("amenity_id")), "amenity_id", "left_anti").count())
    return b, a, c

def quarantine(j):
    q = {}
    multi = j.groupBy("enum_map_id", "lang").count().where("count > 1").select("enum_map_id", "lang")
    q["map_multi_value"] = j.join(multi, ["enum_map_id", "lang"], "left_semi").count()
    j = j.join(multi, ["enum_map_id", "lang"], "left_anti")
    cat = F.col("is_category")
    gg = (j.where(cat & (F.col("source_name") == "google") & (F.col("map_type") == "gg_type"))
           .select("enum_map_value", "enum_group_code", "enum_code").distinct()
           .groupBy("enum_map_value").count().where("count > 1").select("enum_map_value"))
    gg_rows = j.where(cat & (F.col("source_name") == "google") & (F.col("map_type") == "gg_type")).join(
        gg, "enum_map_value", "left_semi")
    q["gg_type_multi_category"] = gg_rows.count()
    j = j.join(gg_rows.select(*KEY), list(KEY), "left_anti")
    pn = (j.where(cat & (F.col("source_name") == "partner") & (F.col("map_type") == "enum"))
           .select("business_sector_code", "enum_group_code", "enum_map_value", "enum_code").distinct()
           .groupBy("business_sector_code", "enum_group_code", "enum_map_value")
           .count().where("count > 1").drop("count"))
    pn_rows = (j.where(cat & (F.col("source_name") == "partner") & (F.col("map_type") == "enum"))
                .join(pn, ["business_sector_code", "enum_group_code", "enum_map_value"], "left_semi"))
    q["partner_value_multi_code"] = pn_rows.count()
    return j.join(pn_rows.select(*KEY), list(KEY), "left_anti"), q

def _explode_labels(df, label_col, keep_cols):
    parsed = df.withColumn("_lbl_map", F.from_json("labels", "map<string,string>"))
    return (parsed.select(*keep_cols, F.explode("_lbl_map").alias("lang", label_col))
                  .where(F.col(label_col).isNotNull() & (F.trim(F.col(label_col)) != "")))

def build(ctx):
    m = {k: {} for k in ("l1_rows", "l1_duplicate_versions", "version_conflict", "inactive_rows", "l1_max_updated_at")}
    am_raw, mp_raw = ctx.input("amenity"), ctx.input("map")
    sec_raw, cat_raw = ctx.input("sector"), ctx.input("category")

    def _token(df):
        value = df.agg(F.max("_loaded_at")).first()[0]
        return "" if value is None else str(value)

    m["l1_max_loaded_at"] = {
        "amenity": _token(am_raw),
        "map": _token(mp_raw),
        "sector": _token(sec_raw),
        "category": _token(cat_raw),
    }
    am = latest(am_raw, ("amenity_id", "lang"), "amenity", m).persist()
    mp = latest(mp_raw, ("enum_map_id",), "amenity_map_source", m).persist()
    sec = latest(sec_raw, ("id",), "business_sector", m).persist()
    cat = latest(cat_raw, ("id",), "business_category", m).persist()
    ctx.cached = getattr(ctx, "cached", []) + [am, mp, sec, cat]
    miss_map, miss_am, miss_cat = full_gate(ctx.current_target(), am, mp, cat)
    if miss_map or miss_am or miss_cat:
        raise QualityGateError(
            f"full_gate: thiếu enum_map_id={miss_map}, amenity(id,lang)={miss_am}, "
            f"business_category(id)={miss_cat}; giữ từ điển cũ")
    m["inactive_rows"] = {
        "amenity": am.where("NOT is_active").count(),
        "amenity_map_source": mp.where("NOT is_active").count(),
        "business_sector": sec.where("NOT is_active").count(),
        "business_category": cat.where("NOT is_active").count(),
    }
    am_active_all = am.where("is_active")
    legacy_cat_cond = F.col("enum_group_code").isNotNull() & F.col("enum_group_code").isin(*CATEGORY_GROUPS)
    m["legacy_category_rows_dropped"] = am_active_all.where(legacy_cat_cond).count()
    a = am_active_all.where(~legacy_cat_cond)
    p = mp.where("is_active")
    langs = a.select("lang").distinct().persist()
    ctx.cached.append(langs)

    cat_active = cat.where("is_active")
    valid_cat_grp = F.col("group_code").isNotNull() & F.col("group_code").isin(*CATEGORY_GROUPS)
    invalid_cat_grp_n = cat_active.where(~valid_cat_grp).count()
    m["category_invalid_group_code"] = invalid_cat_grp_n
    ctx.warn("category_invalid_group_code", invalid_cat_grp_n)
    cat_valid = cat_active.where(valid_cat_grp)

    sec_active = sec.where("is_active")
    sec_langs = (_explode_labels(sec_active, "business_sector", ["code"])
                 .select(F.col("code").alias("business_sector_code"), "lang", "business_sector")
                 .join(langs, "lang"))
    dup_sec = sec_langs.groupBy("business_sector_code", "lang").count().where("count > 1").count()
    if dup_sec:
        raise QualityGateError(f"business_sector: {dup_sec} trùng (code, lang)")
    cat_langs = (_explode_labels(cat_valid, "enum_label", ["id", "business_sector_code", "group_code", "code"])
                 .select(F.col("id").alias("amenity_id"), "business_sector_code",
                         F.col("group_code").alias("enum_group_code"),
                         F.col("code").alias("enum_code"), "lang", "enum_label")
                 .join(langs, "lang"))

    dup_cat = cat_langs.groupBy("enum_group_code", "enum_code", "lang").count().where("count > 1").count()
    if dup_cat:
        raise QualityGateError(f"business_category: {dup_cat} trùng (group_code, code, lang)")
    expected_cat_langs = cat_valid.select(F.col("id").alias("amenity_id"), "business_sector_code").crossJoin(langs)
    missing_cat_lbl = (expected_cat_langs.join(cat_langs.select("amenity_id", "lang"), ["amenity_id", "lang"], "left_anti")
                       .count())
    m["category_missing_labels"] = missing_cat_lbl
    if missing_cat_lbl:
        ctx.warn("category_missing_labels", missing_cat_lbl)
    c_joined_sec = cat_langs.join(sec_langs, ["business_sector_code", "lang"], "left")
    missing_sec = c_joined_sec.where(F.col("business_sector").isNull()).count()
    m["category_missing_sector"] = missing_sec
    if missing_sec:
        raise QualityGateError(f"business_category: {missing_sec} dòng thiếu nhãn business_sector active")

    c = c_joined_sec.select(
        "enum_group_code", "enum_code", "lang",
        "business_sector_code", "business_sector",
        F.lit(None).cast("string").alias("category_group_code"),
        F.lit(None).cast("string").alias("category_group"),
        F.lit(None).cast("string").alias("amenity_group"),
        "enum_label", "amenity_id",
        F.lit(True).alias("is_category"),
    )
    a_branch = a.select(
        "enum_group_code", "enum_code", "lang",
        "business_sector_code", "business_sector",
        "category_group_code", "category_group", "amenity_group",
        "enum_label", "amenity_id",
        F.lit(False).alias("is_category"),
    )
    collision = (a_branch.select("enum_group_code", "enum_code", "lang").distinct()
                 .join(c.select("enum_group_code", "enum_code", "lang").distinct(),
                       ["enum_group_code", "enum_code", "lang"], "inner").count())
    if collision:
        raise QualityGateError(f"amenity_category_collision: {collision} khóa trùng giữa amenity và business_category")

    master = a_branch.unionByName(c)
    m["orphan_map_rows"] = (
        p.crossJoin(langs)
        .join(master.select("enum_group_code", "enum_code", "lang"),
              ["enum_group_code", "enum_code", "lang"], "left_anti")
        .count()
    )
    j = (
        p.alias("p").join(master.alias("m"), ["enum_group_code", "enum_code"])
        .select(
            F.col("p.source").alias("source_name"), "p.map_type", "p.enum_map_value",
            "enum_group_code", "enum_code", "m.lang", "m.is_category",
            *[f"m.{col}" for col in VALUE_COLS], "p.enum_map_id", "m.amenity_id",
        )
    ).persist()
    ctx.cached.append(j)
    out, m["quarantined_rows"] = quarantine(j)
    out = out.select(*OUT_COLS)
    m["category_rows"] = out.where("is_category").count()
    m["amenity_rows"] = out.where("NOT is_category").count()
    if m["category_rows"] + m["amenity_rows"] == 0:
        raise QualityGateError("dau_ra_rong: từ điển ra 0 dòng")
    m["sector_label_conflicts"] = (
        out.select("business_sector_code", "lang", "business_sector").distinct()
        .groupBy("business_sector_code", "lang").count().where("count > 1").count()
    )
    ctx.metrics.update(m)
    return out

SPEC = NodeSpec(
    trg_tbl="slv_ref_dictionary_amenities",
    inputs={
        "amenity": "slv_pm_amenity",
        "map": "slv_pm_amenity_map_source",
        "sector": "slv_pm_business_sector",
        "category": "slv_pm_business_category",
    },
    pk=KEY,
    build=build,
    required_inputs=("amenity", "map", "sector", "category"),
    block_checks=(("null_business_column", NULL_BUSINESS_CHECK),),
    warn_checks=(("category_gg_bool", "is_category AND map_type = 'gg_bool'"),),
    hash_exclude=(),
    soft_delete_set={},
)

# %% cell id=dictselftest
if str(p_selftest).strip().lower() == "true":
    live = spark.createDataFrame(
        [("m1", "a1", "vi", False, None), ("m2", "legacy_cat_id", "vi", True, None)],
        "enum_map_id string, amenity_id string, lang string, is_category boolean, deleted_at timestamp",
    )
    am = spark.createDataFrame([("a1", "vi")], "amenity_id string, lang string")
    mp = spark.createDataFrame([("m1",)], "enum_map_id string")
    cat = spark.createDataFrame([("c1",)], "id string")
    got = full_gate(live, am, mp, cat)
    if got != (1, 0, 1):
        raise AssertionError(f"full_gate {got} != (1, 0, 1)")
    raised = False
    try:
        miss_map, miss_am, miss_cat = full_gate(live, am, mp, cat)
        if miss_map or miss_am or miss_cat:
            raise QualityGateError(
                f"full_gate: thiếu enum_map_id={miss_map}, amenity(id,lang)={miss_am}, "
                f"business_category(id)={miss_cat}; giữ từ điển cũ")
    except QualityGateError:
        raised = True
    if not raised:
        raise AssertionError("cổng full_gate không raise QualityGateError")
    notebookutils.notebook.exit('{"status":"V6_PASS","full_gate":[1,0,1]}')

# %% cell id=dictnode
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=dictexit
notebookutils.notebook.exit(finish_node(RES))
