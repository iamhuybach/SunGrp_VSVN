# ADR-0003, ADR-0010
FABRIC_NOTEBOOK_NAME = 'NB_GLD_SRV_POI_MULTI_LANG'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=srvmlparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=srvmlbuild
OTHER_CODE = "other"
FALLBACK_LANG = "en"
SECTOR_LABEL_ORDER = ("_sec_lang", "_sec_en", "_sec_other")
CATEGORY_LABEL_ORDER = ("_cat_lang", "_catsec_lang", "_cat_legacy", "_cat_en", "_catsec_en", "_cat_other")
LABEL_DICT_COLS = ("business_sector_code", "business_sector", "enum_code", "enum_label", "lang", "is_category")

def label_relations(d, ctx=None):
    """d: dòng live của từ điển. Trả (sec, cat); mỗi khoá đúng một dòng (gộp trước join, D-97)."""
    sec = (d.groupBy(F.col("business_sector_code").alias("_k_code"), F.col("lang").alias("_k_lang"))
            .agg(F.min("business_sector").alias("_label"))
            .persist(StorageLevel.MEMORY_AND_DISK))
    cat = (d.where(F.col("is_category"))
            .groupBy(F.col("business_sector_code").alias("_k_sector"), F.col("enum_code").alias("_k_code"),
                     F.col("lang").alias("_k_lang"))
            .agg(F.min("enum_label").alias("_label"))
            .persist(StorageLevel.MEMORY_AND_DISK))
    if ctx is not None:
        ctx.cached.extend([sec, cat])
    return sec, cat

def _rel_join(left, rel, out, keys):
    r = F.broadcast(rel.select(*[F.col(k).alias(out + k) for k, _v in keys], F.col("_label").alias(out)))
    cond = None
    for k, v in keys:
        term = F.col(out + k) == v
        cond = term if cond is None else cond & term
    return left.join(r, cond, "left").drop(*[out + k for k, _v in keys])

def with_labels(df, sec, cat, sector_col, category_col, legacy_col=None):
    """Thêm business_sector_label, business_category_label theo cột lang của dòng. Không đổi số dòng."""
    s, c, lang, en = F.col(sector_col), F.col(category_col), F.col("lang"), F.lit(FALLBACK_LANG)
    out = _rel_join(df, sec, "_sec_lang", [("_k_code", s), ("_k_lang", lang)])
    out = _rel_join(out, sec, "_sec_en", [("_k_code", s), ("_k_lang", en)])
    out = _rel_join(out, cat, "_cat_lang", [("_k_sector", s), ("_k_code", c), ("_k_lang", lang)])
    out = _rel_join(out, cat, "_cat_en", [("_k_sector", s), ("_k_code", c), ("_k_lang", en)])
    out = _rel_join(out, sec, "_catsec_lang", [("_k_code", c), ("_k_lang", lang)])
    out = _rel_join(out, sec, "_catsec_en", [("_k_code", c), ("_k_lang", en)])
    legacy = (F.when(c.isNotNull() & (F.trim(F.col(legacy_col)) != ""), F.col(legacy_col))
              if legacy_col else F.lit(None).cast("string"))
    out = (out.withColumn("_sec_other", F.when(s == OTHER_CODE, F.lit(OTHER_CODE)))
              .withColumn("_cat_other", F.when(c == OTHER_CODE, F.lit(OTHER_CODE)))
              .withColumn("_cat_legacy", legacy))
    return (out.withColumn("business_sector_label", F.coalesce(*[F.col(x) for x in SECTOR_LABEL_ORDER]))
               .withColumn("business_category_label", F.coalesce(*[F.col(x) for x in CATEGORY_LABEL_ORDER]))
               .drop(*SECTOR_LABEL_ORDER, *CATEGORY_LABEL_ORDER))

PARTNER = "partner"
GOOGLE = "google"
ML_COLS = ("poi_id", "lang", "time_to_spend", "best_time", "cost", "description",
           "poi_name", "review_summary", "experience")
I18N_TEXT_COLS = ("story", "local_tips")
BASE_COLS = ("poi_id", "lang", "poi_name", "source_name", "time_to_spend", "best_time", "cost", "description", "experience",
             "story", "local_tips", "review_summary")
LABEL_COLS = ("business_sector_label", "business_category_label")
OUT_COLS = ("poi_id", "lang", "poi_name", "source_name", "time_to_spend", "best_time", "cost", "description", "experience",
            "story", "local_tips", "review_summary", "business_sector_label", "business_category_label")
assert OUT_COLS == BASE_COLS + LABEL_COLS
MEASURE_COLS = ("time_to_spend", "best_time", "cost")
I18N_ONLY_WARN = "multi_lang_i18n_only_rows"
I18N_KEY_BLANK_WARN = "multi_lang_i18n_key_blank"
SOURCE_OTHER_WARN = "multi_lang_source_name_other"
SECTOR_LABEL_MISSING_WARN = "multi_lang_sector_label_missing"
CATEGORY_LABEL_MISSING_WARN = "multi_lang_category_label_missing"
LABEL_EN_FALLBACK_WARN = "multi_lang_label_en_fallback"

def _require(df, cols, name):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ConfigError(f"gld_srv_poi_multi_lang: {name} thiếu {missing}")

def _filled(name):
    """Cột khoá khác null và khác rỗng sau trim."""
    return F.coalesce(F.trim(F.col(name).cast("string")), F.lit("")) != ""

def _text(name):
    """Giá trị gốc khi sau trim còn nội dung, ngược lại NULL."""
    return F.when(F.trim(F.col(name)) != "", F.col(name))

def _i18n_only(ctx, ml, i18n, schema):
    """P2: dòng i18n có khoá hợp lệ và không có dòng multi_lang cùng (poi_id, lang). Ép kiểu theo P1."""
    key_ok = _filled("business_service_id") & _filled("locale")
    ctx.warn(I18N_KEY_BLANK_WARN, i18n.where(~key_ok).count())
    keyed = (i18n.where(key_ok).select(uuid_md5(F.col("business_service_id"), F.lit(PARTNER)).alias("_pid"),
                                       F.col("name").alias("_name"), F.col("locale").alias("_loc"), "bio", "usps", *I18N_TEXT_COLS)
             .persist(StorageLevel.MEMORY_AND_DISK))
    ctx.cached.append(keyed)
    pid_filter = F.broadcast(keyed.select("_pid").distinct())
    ml_keys = ml.select(F.col("poi_id").alias("_pid"), F.col("lang").alias("_loc")).join(pid_filter, "_pid", "inner")
    only = keyed.join(ml_keys, ["_pid", "_loc"], "left_anti")
    types = {f.name: f.dataType for f in schema.fields}
    p2 = (only.select(F.col("_pid").alias("poi_id"), F.col("_loc").alias("lang"), _text("_name").alias("poi_name"),
                      F.lit(PARTNER).alias("source_name"), *[F.lit(None).alias(c) for c in MEASURE_COLS],
                      F.lit(None).alias("review_summary"),
                      F.col("bio").alias("description"), F.col("usps").alias("experience"), *I18N_TEXT_COLS)
          .select(*[F.col(c).cast(types[c]).alias(c) for c in BASE_COLS])
          .persist(StorageLevel.MEMORY_AND_DISK))
    ctx.cached.append(p2)
    ctx.warn(I18N_ONLY_WARN, p2.count())
    return p2

def _label_warns(ctx, df, sec, cat):
    """[THÊM 11/12] 20261211-d13-label-code-contract: đếm nhãn thiếu và nhãn lấy từ en (§9 metrics). Không đổi df."""
    s, c, lang = F.col("_sc"), F.col("_cc"), F.col("lang")
    chk = _rel_join(df, sec, "_chk_sec", [("_k_code", s), ("_k_lang", lang)])
    chk = _rel_join(chk, cat, "_chk_cat", [("_k_sector", s), ("_k_code", c), ("_k_lang", lang)])
    chk = _rel_join(chk, sec, "_chk_catsec", [("_k_code", c), ("_k_lang", lang)])
    sec_en = (F.col("business_sector_label").isNotNull() & F.col("_chk_sec").isNull()
              & ~F.coalesce(s == OTHER_CODE, F.lit(False)))
    cat_en = (F.col("business_category_label").isNotNull() & F.col("_chk_cat").isNull()
              & F.col("_chk_catsec").isNull() & ~F.coalesce(c == OTHER_CODE, F.lit(False)))
    n = chk.agg(
        F.sum(F.when(s.isNotNull() & F.col("business_sector_label").isNull(), 1).otherwise(0)).alias("sec_missing"),
        F.sum(F.when(c.isNotNull() & F.col("business_category_label").isNull(), 1).otherwise(0)).alias("cat_missing"),
        F.sum(F.when(sec_en | cat_en, 1).otherwise(0)).alias("en_fallback")).first()
    ctx.warn(SECTOR_LABEL_MISSING_WARN, n["sec_missing"])
    ctx.warn(CATEGORY_LABEL_MISSING_WARN, n["cat_missing"])
    ctx.warn(LABEL_EN_FALLBACK_WARN, n["en_fallback"])

def build(ctx):
    GOLD_FQ = "lh_vv_gold.dbo.gld_srv_poi_multi_lang"
    if spark.catalog.tableExists(GOLD_FQ) and "cost_vnd" in {c.lower() for c in spark.table(GOLD_FQ).columns}:
        raise ConfigError("gld_srv_poi_multi_lang còn cost_vnd: chạy enrgldpy của NB_CREATE_DDL (runbook B5.1)")
    if table_exists(ctx.trg_fq) and LABEL_COLS[1] not in table_columns(ctx.trg_fq):
        raise ConfigError(f"{ctx.trg_fq} thiếu cột {LABEL_COLS[1]} (schema cũ): chạy d13py của NB_CREATE_DDL")
    ml = ctx.input("multi_lang", live_only=False)
    ent = ctx.input("entity", live_only=False)
    i18n = ctx.input("i18n", live_only=False)
    d = ctx.input("dict")
    _require(ml, ML_COLS, "slv_enr_poi_info_multi_lang")
    _require(ent, ("poi_id", "source_name", "business_sector", "business_category_code"), "slv_poi_entity_non_enrich")
    _require(d, LABEL_DICT_COLS, "slv_ref_dictionary_amenities")
    _require(i18n, ("business_service_id", "locale", "bio", "usps"), "slv_pn_business_service_i18ns")
    _require(i18n, ("name",), "slv_pn_business_service_i18ns")
    _require(i18n, I18N_TEXT_COLS, "slv_pn_business_service_i18ns")
    i18n = i18n.persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(i18n)
    ent_narrow = (
        ent.select("poi_id", "source_name", "business_sector", "business_category_code")
        .persist(StorageLevel.MEMORY_AND_DISK)
    )
    ctx.cached.append(ent_narrow)
    bio = i18n.select(
        uuid_md5(F.col("business_service_id"), F.lit(PARTNER)).alias("_pid"),
        F.col("name").alias("_name"),
        F.col("locale").alias("_loc"),
        "bio",
        "usps",
        *I18N_TEXT_COLS,
    )
    partner = F.coalesce(F.lower(F.trim(F.col("source_name"))) == PARTNER, F.lit(False))
    google = F.coalesce(F.lower(F.trim(F.col("source_name"))) == GOOGLE, F.lit(False))
    rows = (
        ml.select(*ML_COLS)
        .join(ent_narrow.select("poi_id", "source_name"), "poi_id", "left")
        .join(bio, partner & (F.col("poi_id") == F.col("_pid")) & (F.col("lang") == F.col("_loc")), "left")
        .persist(StorageLevel.MEMORY_AND_DISK)
    )
    ctx.cached.append(rows)
    src_warns = rows.agg(
        F.sum(F.when(F.col("source_name").isNull(), 1).otherwise(0)).alias("src_null"),
        F.sum(F.when(F.col("source_name").isNotNull() & ~partner & ~google, 1).otherwise(0)).alias("src_other"),
    ).first()
    ctx.warn("multi_lang_source_name_null", src_warns["src_null"])
    ctx.warn(SOURCE_OTHER_WARN, src_warns["src_other"])
    description = F.when(partner, F.coalesce(F.col("bio"), F.col("description"))).otherwise(F.col("description"))
    experience = F.when(partner, F.coalesce(F.col("usps"), F.col("experience"))).otherwise(F.col("experience"))
    poi_name = F.when(partner, F.coalesce(_text("_name"), F.col("poi_name"))).when(google, F.col("poi_name"))
    review_summary = F.when(google | partner, F.col("review_summary"))
    p1 = (rows.withColumn("description", description).withColumn("experience", experience)
          .withColumn("poi_name", poi_name).withColumn("review_summary", review_summary).select(*BASE_COLS))
    rows = p1.unionByName(_i18n_only(ctx, ml, i18n, p1.schema))
    sec, cat = label_relations(d.select(*LABEL_DICT_COLS), ctx)
    codes = ent_narrow.select(
        "poi_id", F.col("business_sector").alias("_sc"), F.col("business_category_code").alias("_cc"),
    )
    out = with_labels(rows.join(codes, "poi_id", "left"), sec, cat, "_sc", "_cc").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(out)
    _label_warns(ctx, out, sec, cat)
    return apply_field_overrides(
        out.select(*OUT_COLS),
        ctx.input("overrides"),
        "srv_poi_multi_lang",
        ("poi_id", "lang"),
        OUT_COLS,
        ctx,
        allow_insert=False,
        deleted_at_col=OVERRIDE_DELETED_AT_COL,
        keep_owner_col=OVERRIDE_KEEP_OWNER_COL,
    )

SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_multi_lang",
    inputs={"multi_lang": "slv_enr_poi_info_multi_lang", "entity": "slv_poi_entity_non_enrich",
            "i18n": "slv_pn_business_service_i18ns",
            "dict": "slv_ref_dictionary_amenities",
            "overrides": "slv_poi_change_field_override"},
    pk=("poi_id", "lang"),
    build=build,
    required_inputs=("multi_lang", "entity", "dict"),
    write_mode="MERGE",
    reads_self=True,
    deleted_at_col="_ov_deleted_at",
    keep_owner_col="_ov_keep_owner",
)

# %% cell id=srvmlres
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=srvmlexit
notebookutils.notebook.exit(finish_node(RES))
