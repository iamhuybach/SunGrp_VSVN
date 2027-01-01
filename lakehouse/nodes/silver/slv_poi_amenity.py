FABRIC_NOTEBOOK_NAME = 'NB_SLV_POI_AMENITY'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=d1amenparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=d1amenmatch
PARTNER = "partner"
PARTNER_GROUP = "specialty_tags"
PARTNER_TAGS = "struct<facilities:struct<specialty_tags:array<string>>>"
AMENITY_KEY = ("poi_id", "enum_group_code", "enum_code", "lang")
VALUE_COLS = ("business_sector", "amenity_group", "enum_label", "category_group_code", "category_group")

def aggregate_conflicts(rows):
    """Khoá amenity có > 1 bộ giá trị VALUE_COLS khác nhau.

    [SỬA 11/12] 20261211-d13-label-code-contract (GATE-002): cùng ngữ nghĩa countDistinct(struct(VALUE_COLS)) của Spark:
    NULL là một giá trị (null-safe), bộ có NULL vẫn được đếm; khác NULL / có giá trị trong cùng khoá -> xung đột.
    Input : rows — iterable dict có các cột AMENITY_KEY + VALUE_COLS
    Output: list khoá (tuple theo AMENITY_KEY) xung đột, đã sort
    Ví dụ : aggregate_conflicts([{..., "enum_label": "Wifi"}, {..., "enum_label": "WiFi"}]) -> [(poi, grp, code, lang)]
    """
    seen = {}
    for r in rows:
        key = tuple(r[c] for c in AMENITY_KEY)
        value = tuple(r[c] for c in VALUE_COLS)
        seen.setdefault(key, set()).add(value)
    return sorted(k for k, values in seen.items() if len(values) > 1)

# %% cell id=d1amenbuild
GOOGLE = "google"
KEY = AMENITY_KEY
OUT_COLS = ("poi_id", "business_sector", "enum_group_code", "enum_code", "lang", "amenity_group", "enum_label",
            "category_group_code", "category_group")
DICT_COLS = ("source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang", "is_category",
             "business_sector_code", "amenity_group", "enum_label", "category_group_code", "category_group")
GG_MAP_TYPES = ("gg_bool", "gg_type")
PN_I18N_COLS = ("business_service_id", "locale", "deleted", "amentities")
PN_SVC_COLS = ("id", "deleted", "amentities")

def _live(df: DataFrame) -> DataFrame:
    return df.where(~F.coalesce(F.col("deleted"), F.lit(False)))

def _values(d: DataFrame, source: str, map_types, group=None) -> DataFrame:
    v = d.where(~F.col("is_category") & (F.col("source_name") == source) & F.col("map_type").isin(*map_types))
    if group:
        v = v.where(F.col("enum_group_code") == group)
    return v.select("map_type", "enum_map_value", F.col("business_sector_code").alias("business_sector"),
                    "enum_group_code", "enum_code", "lang", "amenity_group", "enum_label",
                    "category_group_code", "category_group")

def _partner_facts(ctx: NodeContext, ent: DataFrame):
    for role, cols in (("i18n", PN_I18N_COLS), ("svc", PN_SVC_COLS)):
        missing = [c for c in cols if c not in ctx.input(role).columns]
        if missing:
            raise ConfigError(f"slv_poi_amenity: đầu vào {role} thiếu cột {missing}")
    vi = (_live(ctx.input("i18n")).where(F.col("locale") == "vi")
          .select(F.col("business_service_id").alias("id"), F.col("amentities").alias("_vi_am")))
    svc = _live(ctx.input("svc")).select("id", F.col("amentities").alias("_svc_am"))
    base = (vi.join(svc, "id", "left")
              .withColumn("_vi_js", F.from_json("_vi_am", PARTNER_TAGS))
              .withColumn("_svc_js", F.from_json("_svc_am", PARTNER_TAGS))
              .withColumn("_vi_tags", F.col("_vi_js.facilities.specialty_tags"))
              .withColumn("_svc_tags", F.col("_svc_js.facilities.specialty_tags"))
              .withColumn("_tags", F.coalesce("_vi_tags", "_svc_tags"))
              .withColumn("poi_id", uuid_md5(F.col("id"), F.lit(PARTNER)))
              .persist(StorageLevel.MEMORY_AND_DISK))
    ctx.cached.append(base)
    b_stats = base.agg(
        F.count(F.lit(1)).alias("src_rows"),
        F.sum(F.when(F.col("_vi_tags").isNotNull(), 1).otherwise(0)).alias("tags_vi"),
        F.sum(F.when(F.col("_vi_tags").isNull() & F.col("_svc_tags").isNotNull(), 1).otherwise(0)).alias("tags_svc"),
        F.sum(
            F.when(
                (F.col("_vi_am").isNotNull() & F.col("_vi_js").isNull())
                | (F.col("_svc_am").isNotNull() & F.col("_svc_js").isNull()),
                1,
            ).otherwise(0)
        ).alias("unparsed"),
    ).first()
    labels = (base.select("poi_id", F.explode("_tags").alias("_l"))
                  .select("poi_id", F.trim("_l").alias("enum_map_value"))
                  .where(F.col("enum_map_value").isNotNull() & (F.col("enum_map_value") != ""))
                  .dropDuplicates(["poi_id", "enum_map_value"]))
    pent = F.broadcast(
        ent.where(F.lower(F.trim("source_name")) == PARTNER)
        .select("poi_id", "business_sector")
        .withColumn("_has_ent", F.lit(1))
    )
    joined_lbl = labels.join(pent, "poi_id", "left").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(joined_lbl)
    l_stats = joined_lbl.agg(
        F.count(F.lit(1)).alias("n_labels"),
        F.sum(F.when(F.col("_has_ent").isNotNull(), 1).otherwise(0)).alias("n_kept"),
        F.sum(F.when(F.col("_has_ent").isNotNull() & F.col("business_sector").isNull(), 1).otherwise(0)).alias("sec_null"),
    ).first()
    facts = joined_lbl.where(F.col("_has_ent").isNotNull()).select(
        "poi_id", "business_sector", F.lit("enum").alias("map_type"), "enum_map_value"
    )
    n_labels = int(l_stats["n_labels"] or 0)
    n_kept = int(l_stats["n_kept"] or 0)
    m = dict(
        partner_src_rows=int(b_stats["src_rows"] or 0),
        partner_tags_vi=int(b_stats["tags_vi"] or 0),
        partner_tags_svc=int(b_stats["tags_svc"] or 0),
        partner_unparsed_json=int(b_stats["unparsed"] or 0),
        partner_labels=n_labels,
        partner_without_entity=n_labels - n_kept,
        partner_sector_null=int(l_stats["sec_null"] or 0),
    )
    for name in ("partner_sector_null", "partner_without_entity"):
        ctx.warn(name, m[name])
    return facts, m

def build(ctx: NodeContext) -> DataFrame:
    d = ctx.input("dict")
    missing = [c for c in DICT_COLS if c not in d.columns]
    if missing:
        raise ConfigError(f"slv_ref_dictionary_amenities thiếu cột {missing}")
    d = d.select(*DICT_COLS).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(d)
    src = (
        ctx.input("amenity")
        .select("poi_id", "source_flags_json")
        .withColumn("_parsed_flags", F.from_json("source_flags_json", "map<string,string>"))
        .persist(StorageLevel.MEMORY_AND_DISK)
    )
    ctx.cached.append(src)
    src_stats = src.agg(
        F.count(F.lit(1)).alias("src_rows"),
        F.sum(F.when(F.col("source_flags_json").isNotNull() & F.col("_parsed_flags").isNull(), 1).otherwise(0)).alias("unparsed"),
    ).first()
    top = src.select("poi_id", F.explode("_parsed_flags").alias("_top", "_obj"))
    flags = (top.select("poi_id", F.explode(F.from_json("_obj", "map<string,string>")).alias("_leaf", "_v"))
             .where(F.col("_v") == "true")
             .select("poi_id", F.lit("gg_bool").alias("map_type"), F.col("_leaf").alias("enum_map_value")))
    ent_all = ctx.input("entity").select("poi_id", "business_sector", "source_name", "types_json").persist(
        StorageLevel.MEMORY_AND_DISK
    )
    ctx.cached.append(ent_all)
    ent = ent_all.where(F.lower(F.trim("source_name")) == GOOGLE).select("poi_id", "business_sector", "types_json")
    types = ent.select("poi_id", F.lit("gg_type").alias("map_type"),
                       F.explode(F.from_json("types_json", "array<string>")).alias("enum_map_value"))
    gfacts = flags.unionByName(types).dropDuplicates().join(
        ent.select("poi_id", "business_sector"), "poi_id"
    ).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(gfacts)
    pfacts, pm = _partner_facts(ctx, ent_all)
    on = ["map_type", "enum_map_value", "business_sector"]
    hits = (
        gfacts.join(F.broadcast(_values(d, GOOGLE, GG_MAP_TYPES)), on)
        .unionByName(pfacts.join(F.broadcast(_values(d, PARTNER, ("enum",), PARTNER_GROUP)), on))
        .persist(StorageLevel.MEMORY_AND_DISK)
    )
    ctx.cached.append(hits)
    matched_on = F.broadcast(hits.select(*on).distinct())
    unmatched = (gfacts.withColumn("_src", F.lit(GOOGLE)).unionByName(pfacts.withColumn("_src", F.lit(PARTNER)))
                 .join(matched_on, on, "left_anti")
                 .groupBy("_src", "business_sector").count().orderBy(F.desc("count")).limit(50).collect())
    out = (hits.groupBy(*KEY).agg(F.min("business_sector").alias("business_sector"),
                                  F.min("amenity_group").alias("amenity_group"),
                                  F.min("enum_label").alias("enum_label"),
                                  F.min("category_group_code").alias("category_group_code"),
                                  F.min("category_group").alias("category_group"),
                                  F.countDistinct(F.struct(*VALUE_COLS)).alias("_n"))
           .persist(StorageLevel.MEMORY_AND_DISK))
    ctx.cached.append(out)
    conflict = out.where("_n > 1").count()
    if conflict:
        raise QualityGateError(f"slv_poi_amenity: value_cols_conflict {conflict} khóa")
    by_src = {r["s"]: r["n"] for r in hits.groupBy(F.when(F.col("map_type") == "enum", F.lit(PARTNER))
                                                    .otherwise(F.lit(GOOGLE)).alias("s"))
              .agg(F.countDistinct(F.struct(*KEY)).alias("n")).collect()}
    ctx.metrics.update(src_rows=int(src_stats["src_rows"] or 0),
                       unparsed_json=int(src_stats["unparsed"] or 0),
                       rows_google=by_src.get(GOOGLE, 0), rows_partner=by_src.get(PARTNER, 0),
                       unmatched_by_source_sector={f"{r['_src']}|{r['business_sector']}": r["count"] for r in unmatched},
                       **pm)
    ctx.warn("unmatched_values", sum(r["count"] for r in unmatched))
    return out.select(*OUT_COLS)

SPEC = NodeSpec(
    trg_tbl="slv_poi_amenity",
    inputs={"amenity": "slv_3p_poi_amenity", "entity": "slv_poi_entity_non_enrich", "dict": "slv_ref_dictionary_amenities", "svc": "slv_pn_business_services", "i18n": "slv_pn_business_service_i18ns"},
    pk=("poi_id", "enum_group_code", "enum_code", "lang"),
    build=build,
    required_inputs=("amenity", "entity", "dict", "svc", "i18n"),
    block_checks=(("null_value_cols", "business_sector IS NULL OR amenity_group IS NULL OR enum_label IS NULL"
                                      " OR category_group_code IS NULL OR category_group IS NULL"),),
    write_mode="MERGE",
)

# %% cell id=d1amenres
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=d1amenexit
notebookutils.notebook.exit(finish_node(RES))
