# ADR-0005, ADR-0010
FABRIC_NOTEBOOK_NAME = 'NB_GLD_SRV_POI_INFO'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=srvinfoparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=srvinfohours
import json

DAY_LABELS = {1: "Thứ Hai", 2: "Thứ Ba", 3: "Thứ Tư", 4: "Thứ Năm", 5: "Thứ Sáu", 6: "Thứ Bảy", 7: "Chủ Nhật"}
PARTNER_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
CLOSED_VALUE = "Đóng cửa"
ALL_DAY = {"open_hour": 0, "open_minute": 0, "day_of_week": 0}
TIME_KEYS = ("open_hour", "open_minute", "close_hour", "close_minute")

def _int(value):
    return isinstance(value, int) and not isinstance(value, bool)

def _open(day, open_time, close_time):
    return {"day_of_week": day, "label": DAY_LABELS[day], "value": f"{open_time} - {close_time}",
            "open_time": open_time, "close_time": close_time, "is_open_all_day": False, "is_closed": False}

def _closed(day):
    return {"day_of_week": day, "label": DAY_LABELS[day], "value": CLOSED_VALUE,
            "is_open_all_day": False, "is_closed": True}

def _all_day(day):
    return {"day_of_week": day, "label": DAY_LABELS[day], "is_open_all_day": True, "is_closed": False}

def _dump(days):
    return json.dumps(days, ensure_ascii=False, separators=(",", ":"))

def google_hours(text):
    if text is None:
        return None, None
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None, "GOOGLE_INVALID_JSON"
    if not isinstance(doc, list):
        return None, "GOOGLE_NOT_ARRAY"
    if len(doc) == 1 and isinstance(doc[0], dict) and doc[0] == ALL_DAY and all(_int(v) for v in doc[0].values()):
        return _dump([_all_day(day) for day in range(1, 8)]), None
    by_day = {day: [] for day in range(1, 8)}
    for item in doc:
        if not isinstance(item, dict):
            return None, "GOOGLE_BAD_ELEMENT"
        src = item.get("day_of_week")
        if not _int(src) or not 0 <= src <= 6:
            return None, "GOOGLE_BAD_DAY"
        if not all(_int(item.get(key)) for key in TIME_KEYS):
            return None, "GOOGLE_BAD_TIME"
        day = 7 if src == 0 else src
        by_day[day].append(_open(day, f"{item['open_hour']:02d}:{item['open_minute']:02d}",
                                 f"{item['close_hour']:02d}:{item['close_minute']:02d}"))
    return _dump([obj for day in range(1, 8) for obj in (by_day[day] or [_closed(day)])]), None

def partner_hours(text):
    if text is None:
        return None, None
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None, "PARTNER_INVALID_JSON"
    if not isinstance(doc, dict):
        return None, "PARTNER_NOT_OBJECT"
    days = []
    for day, key in enumerate(PARTNER_DAYS, start=1):
        if key not in doc:
            days.append(_closed(day))
            continue
        entry = doc[key]
        if not isinstance(entry, dict):
            return None, "PARTNER_BAD_DAY"
        if "hours" not in entry or entry["hours"] == []:
            days.append(_closed(day))
            continue
        hours = entry["hours"]
        if not isinstance(hours, list):
            return None, "PARTNER_BAD_HOURS"
        if len(hours) > 2:
            return None, "PARTNER_MULTI_HOURS"
        for item in hours:
            if not isinstance(item, dict) or not isinstance(item.get("open_time"), str) \
                    or not isinstance(item.get("close_time"), str):
                return None, "PARTNER_BAD_HOURS"
            days.append(_open(day, item["open_time"], item["close_time"]))
    return _dump(days), None

def operating_hours(source_name, text):
    source = (source_name or "").strip().lower()
    if source == "google":
        return google_hours(text)
    if source == "partner":
        return partner_hours(text)
    return None, "SOURCE_NOT_GOOGLE_PARTNER"

# %% cell id=srvinfobuild
ENT_COLS = ("poi_id", "poi_name", "source_name", "business_sector", "business_category_code", "types_json", "phone",
            "email", "website_url", "operating_status", "opening_hours_text", "holiday_exceptions",
            "house_number", "street", "partner_id", "source_id", "booking_status", "booking_method", "booking_url")
DEST_COLS = ("poi_id", "updated_at", "destination_id", "destination_portal_id", "destination_name", "full_address", "ward", "district", "city",
             "country_code", "postal_code", "lat", "lng", "formatted_address", "ward_with_type", "city_with_type")
ADDR_ONLY = ("formatted_address", "ward_with_type", "city_with_type")
ENTITY_OUT_COLS = ("poi_id", "source_name", "source_id", "language_code", "poi_name", "poi_name_normalized",
                   "types_json", "operating_status", "primary_type", "website_url", "house_number", "street",
                   "ward", "city", "full_address", "lat", "lng", "business_sector", "business_category",
                   "business_category_code", "opening_hours_text", "phone", "email", "holiday_exceptions",
                   "booking_status", "booking_method", "booking_url", "partner_id")
FROM_ENTITY = tuple(name for name in DEST_COLS[2:] if name in ENTITY_OUT_COLS)
RATING_COLS = ("poi_id", "rating_overall", "rating_count")
COVER_COLS = ("poi_id", "media_id", "blob_url", "is_cover")
OLD_ADDR = ("old_formatted_address", "old_ward_with_type", "old_city_with_type")
PRICE_COLS = ("poi_id", "price_level", "price_min", "price_max")
PRICE_TYPES = {"price_level": "int", "price_min": "decimal(18,2)", "price_max": "decimal(18,2)"}
INT_MIN, INT_MAX = -2147483648, 2147483647
OUT_COLS = ("poi_id", "poi_name", "source_name", "source_id", "business_sector", "business_category", "subcategory_tags",
            "destination_id", "destination_portal_id", "destination_name", "full_address", "old_address", "street", "ward", "district", "city",
            "country_code", "postal_code", "lat", "lng", "phone", "email", "website_url", "operating_status",
            "is_verified", "is_recommended", "is_bookable", "is_active",
            "booking_status", "booking_method", "booking_url", "partner_id",
            "operating_hours", "holiday_exceptions",
            "rating_overall", "rating_count", "review_count", "price_level", "price_min", "price_max",
            "cover_id", "cover_blob_url")
OLD_SCHEMA_COL = "business_category_code"
HOURS_TYPE = T.StructType([T.StructField("value", T.StringType()), T.StructField("error", T.StringType())])
_hours = F.udf(lambda source, text: operating_hours(source, text), HOURS_TYPE)
SRC = F.lower(F.trim(F.col("source_name")))

def _require(df, cols, name, hint=""):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ConfigError(f"gld_srv_poi_info: {name} thiếu {missing}{hint}")

def _destination(des, keys):
    w = Window.partitionBy("poi_id")
    d = (des.join(keys, "poi_id", "left_semi")
         .withColumn("_n", F.count(F.lit(1)).over(w))
         .withColumn("_nulls", F.count(F.when(F.col("updated_at").isNull(), 1)).over(w))
         .withColumn("_max", F.max("updated_at").over(w))
         .withColumn("_top", F.count(F.when(F.col("updated_at") == F.col("_max"), 1)).over(w)))
    bad = d.where("_n > 1 AND (_nulls > 0 OR _top > 1)").select("poi_id").distinct().count()
    if bad:
        raise QualityGateError(f"gld_srv_poi_info: slv_enr_poi_destination {bad} poi_id trùng, updated_at NULL hoặc bằng nhau")
    ctx_dup = d.where("_n > 1").select("poi_id").distinct().count()
    return d.where("_n = 1 OR updated_at = _max").drop("_n", "_nulls", "_max", "_top", "updated_at"), ctx_dup

def _rating(rating, keys):
    r = rating.select(*RATING_COLS).join(keys, "poi_id", "left_semi")
    dup = r.groupBy("poi_id").count().where("count > 1").count()
    if dup:
        raise QualityGateError(f"gld_srv_poi_info: slv_3p_poi_rating {dup} poi_id có hơn một dòng")
    return r.withColumn("_rated", F.lit(True))

def _reviews(review, keys):
    return (review.select("poi_id").join(keys, "poi_id", "left_semi")
            .groupBy("poi_id").agg(F.count(F.lit(1)).alias("review_count")))

def _cover(media, keys):
    c = (media.select(*COVER_COLS).where(F.col("is_cover")).join(keys, "poi_id", "left_semi")
         .select("poi_id", F.col("media_id").alias("cover_id"), F.col("blob_url").alias("cover_blob_url")))
    dup = c.groupBy("poi_id").count().where("count > 1").count()
    if dup:
        raise QualityGateError(f"gld_srv_poi_info: slv_poi_media_info {dup} poi_id có hơn một cover")
    return c

def _price(price, keys):
    p = price.select(*PRICE_COLS).join(keys, "poi_id", "left_semi")
    dup = p.groupBy("poi_id").count().where("count > 1").count()
    if dup:
        raise QualityGateError(f"gld_srv_poi_info: slv_3p_poi_price {dup} poi_id có hơn một dòng")
    return p.withColumn("_priced", F.lit(True))

def _was_inactive(ctx):
    cur = ctx.current_target()
    if cur is None or cur.limit(1).count() == 0:
        ctx.warn("is_active_no_prior_state", 1)
    if cur is None:
        return None
    _require(cur, ("poi_id", "is_active"), "bảng đích")
    return (cur.where(F.col("is_active") == F.lit(False)).select("poi_id").distinct()
            .withColumn("_was_inactive", F.lit(True)))

def build(ctx):
    ignore_null_fields = str(spark.conf.get("spark.sql.jsonGenerator.ignoreNullFields", "true")).strip().lower()
    ctx.metrics.update(json_ignore_null_fields=ignore_null_fields)
    if ignore_null_fields != "true":
        raise ConfigError(
            f"gld_srv_poi_info: spark.sql.jsonGenerator.ignoreNullFields={ignore_null_fields!r}, cần 'true'"
        )
    if table_exists(ctx.trg_fq) and OLD_SCHEMA_COL in table_columns(ctx.trg_fq):
        raise ConfigError(f"{ctx.trg_fq} còn cột {OLD_SCHEMA_COL} (schema cũ): chạy d13py của NB_CREATE_DDL")
    ent = ctx.input("entity", live_only=False)
    des = ctx.input("destination", live_only=False)
    ml = ctx.input("multi_lang", live_only=False)
    rt = ctx.input("rating")
    rv = ctx.input("review")
    md = ctx.input("media")
    pr = ctx.input("price")
    _require(ent, ENT_COLS + FROM_ENTITY, "slv_poi_entity_non_enrich")
    _require(des, DEST_COLS + ("old_ward", "old_district", "old_city") + OLD_ADDR, "slv_enr_poi_destination", ": chạy NB_APPLY_CATALOG / destportalpy")
    _require(ml, ("poi_id",), "slv_enr_poi_info_multi_lang")
    _require(rt, RATING_COLS, "slv_3p_poi_rating")
    _require(rv, ("poi_id",), "slv_3p_poi_review")
    _require(md, COVER_COLS, "slv_poi_media_info")
    _require(pr, PRICE_COLS, "slv_3p_poi_price")
    price_type = {name: dtype for name, dtype in pr.dtypes if name in PRICE_TYPES}
    if price_type != PRICE_TYPES:
        raise ConfigError(f"gld_srv_poi_info: slv_3p_poi_price kiểu {price_type}, cần {PRICE_TYPES}")
    rating_type = dict(rt.dtypes)["rating_overall"]
    if rating_type != "decimal(4,2)":
        raise ConfigError(f"gld_srv_poi_info: slv_3p_poi_rating.rating_overall là {rating_type}, cần decimal(4,2)")
    portal_id_type = dict(des.dtypes)["destination_portal_id"]
    if portal_id_type != "string":
        raise ConfigError(f"gld_srv_poi_info: slv_enr_poi_destination.destination_portal_id là {portal_id_type}, cần string")
    ent_dtypes = dict(ent.dtypes)
    bad_ent_str = {
        c: ent_dtypes.get(c)
        for c in ("source_id", "booking_status", "booking_method", "booking_url", "partner_id")
        if ent_dtypes.get(c) != "string"
    }
    if bad_ent_str:
        raise ConfigError(f"gld_srv_poi_info: slv_poi_entity_non_enrich kiểu {bad_ent_str}, cần string")
    ent = ent.select(*ENT_COLS, *[F.col(name).alias(f"_e_{name}") for name in FROM_ENTITY])
    des, dup = _destination(des.select(*DEST_COLS, "old_ward", "old_district", "old_city", *OLD_ADDR), ent.select("poi_id"))
    des = des.withColumn("_has_dest", F.lit(True))
    both = (ent.select("poi_id").join(des.select("poi_id"), "poi_id", "left_semi")
            .join(ml.select("poi_id").distinct(), "poi_id", "left_semi").withColumn("_both", F.lit(True)))
    is_google = F.coalesce(SRC == "google", F.lit(False))
    is_partner = F.coalesce(SRC == "partner", F.lit(False))
    rows = ent.join(both, "poi_id", "left").where(~is_google | F.col("_both").isNotNull()).join(des, "poi_id", "left")
    google = rows.where(is_google).select("poi_id")
    cover = _cover(md, rows.select("poi_id"))
    price = _price(pr, rows.select("poi_id"))
    rows = (rows.join(_rating(rt, google), "poi_id", "left").join(_reviews(rv, google), "poi_id", "left")
            .join(cover, "poi_id", "left").join(price, "poi_id", "left")
            .withColumn("_h", _hours(F.col("source_name"), F.col("opening_hours_text"))))
    bad = rows.agg(*[F.sum(F.when(~F.col(c).between(INT_MIN, INT_MAX), 1).otherwise(0)).alias(c)
                     for c in ("rating_count", "review_count")]).first().asDict()
    over = {c: n for c, n in bad.items() if n}
    if over:
        raise QualityGateError("gld_srv_poi_info: ngoài miền INT " + json_dumps(over))
    kept = _was_inactive(ctx)
    rows = (rows.withColumn("_was_inactive", F.lit(None).cast("boolean")) if kept is None
            else rows.join(F.broadcast(kept), "poi_id", "left"))
    partner_without_dest = is_partner & F.col("_has_dest").isNull()
    dest_type = dict(des.dtypes)
    has_dest = F.col("_has_dest").isNotNull()

    def _text_or_null(name):
        return F.when(F.trim(F.col(name)) != "", F.col(name))

    hn, st = _text_or_null("house_number"), _text_or_null("street")
    sep = F.lit(", ")
    g1 = F.concat(hn, sep, st, sep, F.col("formatted_address"))
    g2 = F.concat(hn, sep, st, sep, F.col("ward_with_type"), sep, F.col("city_with_type"))
    g3 = F.col("full_address")
    full_address = (F.when(has_dest, F.coalesce(g1, g2, g3))
                    .when(partner_without_dest, F.col("_e_full_address")))
    addr_group = (F.when(~has_dest, F.when(partner_without_dest, F.lit("ENTITY")))
                  .when(g1.isNotNull(), F.lit("G1")).when(g2.isNotNull(), F.lit("G2")).when(g3.isNotNull(), F.lit("G3")))
    og1 = F.concat(hn, sep, st, sep, F.col("old_formatted_address"))
    og2 = F.concat(hn, sep, st, sep, F.col("old_ward_with_type"), sep, F.col("old_city_with_type"))
    old_address = F.when(has_dest, F.coalesce(og1, og2, g3))
    old_group = F.when(has_dest, F.when(og1.isNotNull(), F.lit("G1")).when(og2.isNotNull(), F.lit("G2"))
                       .when(g3.isNotNull(), F.lit("G3")))
    from_dest = []
    for name in DEST_COLS[2:]:
        if name in ADDR_ONLY or name == "full_address":
            continue
        filled = F.col(f"_e_{name}") if name in FROM_ENTITY else F.lit(None)
        value = F.col(name)
        if name in ("ward", "district", "city"):
            value = F.coalesce(_text_or_null(name), _text_or_null(f"old_{name}"))
        from_dest.append(F.when(partner_without_dest, filled.cast(dest_type[name])).otherwise(value).alias(name))
    out = rows.select(
        *ENT_COLS[:4], "source_id", F.col("business_category_code").alias("business_category"),
        F.col("types_json").alias("subcategory_tags"), *from_dest,
        full_address.alias("full_address"), old_address.alias("old_address"), F.col("street").alias("street"),
        addr_group.alias("_addr_group"), old_group.alias("_old_group"),
        "phone", "email",
        "website_url", "operating_status", F.lit(None).cast("boolean").alias("is_verified"),
        is_partner.alias("is_recommended"),
        F.lit(None).cast("boolean").alias("is_bookable"),
        F.when(F.col("_was_inactive").isNotNull(), F.lit(False)).otherwise(F.lit(True)).alias("is_active"),
        "booking_status", "booking_method", "booking_url", "partner_id",
        F.col("_h.value").alias("operating_hours"),
        "holiday_exceptions", F.when(is_google, F.col("rating_overall")).alias("rating_overall"),
        F.when(is_google, F.col("rating_count")).cast("int").alias("rating_count"),
        F.when(is_google, F.col("review_count")).cast("int").alias("review_count"),
        "price_level", "price_min", "price_max",
        "cover_id", "cover_blob_url",
        F.when(is_google, F.col("_rated")).alias("_rated"), F.col("_priced").alias("_priced"), F.col("_h.error").alias("_err")).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(out)
    errors = {r["_err"]: r["n"] for r in out.where("_err IS NOT NULL").groupBy("_err").count()
              .withColumnRenamed("count", "n").collect()}
    if errors:
        raise QualityGateError("gld_srv_poi_info: operating_hours " + json_dumps(errors))
    ctx.metrics.update(full_address_g1=out.where("_addr_group = 'G1'").count(),
                       full_address_g2=out.where("_addr_group = 'G2'").count(),
                       full_address_g3=out.where("_addr_group = 'G3'").count(),
                       full_address_entity=out.where("_addr_group = 'ENTITY'").count(),
                       full_address_null=out.where("full_address IS NULL").count(),
                       street_null=out.where("street IS NULL").count(),
                       destination_dup_poi=dup, partner_rows=out.where(SRC == "partner").count(),
                       google_rows_kept=out.where(SRC == "google").count(),
                       operating_hours_null=out.where("operating_hours IS NULL").count(),
                       rating_matched=out.where("_rated IS NOT NULL").count(),
                       review_matched=out.where("review_count IS NOT NULL").count(),
                       cover_matched=out.where("cover_id IS NOT NULL").count(),
                       destination_portal_id_filled=out.where("destination_portal_id IS NOT NULL").count(),
                       destination_name_filled=out.where("destination_name IS NOT NULL").count())
    extra = out.agg(*[F.sum(F.when(F.col("_old_group") == g, 1).otherwise(0)).alias(f"old_address_{g.lower()}")
                      for g in ("G1", "G2", "G3")],
                    F.sum(F.when(F.col("old_address").isNull(), 1).otherwise(0)).alias("old_address_null"),
                    F.sum(F.when(F.col("_priced").isNotNull(), 1).otherwise(0)).alias("price_matched"),
                    F.sum(F.when(~F.col("is_active"), 1).otherwise(0)).alias("is_active_false_kept"),
                    F.sum(F.when(F.col("booking_status").isNotNull(), 1).otherwise(0)).alias("booking_status_filled"),
                    F.sum(F.when(F.col("booking_method").isNotNull(), 1).otherwise(0)).alias("booking_method_filled"),
                    F.sum(F.when(F.col("booking_url").isNotNull(), 1).otherwise(0)).alias("booking_url_filled"),
                    F.sum(F.when(F.col("partner_id").isNotNull() & (F.trim(F.col("partner_id")) != ""), 1).otherwise(0)).alias("partner_id_filled"),
                    F.sum(F.when(F.col("source_id").isNotNull() & (F.trim(F.col("source_id")) != ""), 1).otherwise(0)).alias("source_id_filled"),
                    F.sum(F.when(F.col("source_id").isNull() | (F.trim(F.col("source_id")) == ""), 1).otherwise(0)).alias("source_id_null")).first().asDict()
    ctx.metrics.update({name: int(value or 0) for name, value in extra.items()})
    if ctx.metrics["source_id_null"] > 0:
        raise QualityGateError(f"gld_srv_poi_info: source_id NULL/rỗng {ctx.metrics['source_id_null']}")
    out = out.drop("_err", "_addr_group", "_old_group", "_priced").select(*OUT_COLS)
    overrides_df = ctx.input("overrides").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(overrides_df)
    _require(overrides_df, ("entity", "field_name"), "slv_poi_change_field_override")
    ov_source_id_mask = F.coalesce(
        (F.lower(F.trim(F.col("entity"))) == F.lit("srv_poi_info"))
        & (F.lower(F.trim(F.col("field_name"))) == F.lit("source_id")),
        F.lit(False),
    )
    ov_partner_id_mask = F.coalesce(
        (F.lower(F.trim(F.col("entity"))) == F.lit("srv_poi_info"))
        & (F.lower(F.trim(F.col("field_name"))) == F.lit("partner_id")),
        F.lit(False),
    )
    ov_ignored = overrides_df.agg(
        F.sum(F.when(ov_source_id_mask, 1).otherwise(0)).alias("source_id"),
        F.sum(F.when(ov_partner_id_mask, 1).otherwise(0)).alias("partner_id"),
    ).first().asDict()
    ignored_source_id_overrides = int(ov_ignored["source_id"] or 0)
    ctx.warn("override_source_id_ignored", ignored_source_id_overrides)
    ignored_partner_id_overrides = int(ov_ignored["partner_id"] or 0)
    ctx.warn("override_partner_id_ignored", ignored_partner_id_overrides)
    res_df = apply_field_overrides(
        out,
        overrides_df.where(~(ov_source_id_mask | ov_partner_id_mask)),
        "srv_poi_info",
        ("poi_id",),
        OUT_COLS,
        ctx,
        allow_insert=False,
        deleted_at_col=OVERRIDE_DELETED_AT_COL,
        keep_owner_col=OVERRIDE_KEEP_OWNER_COL,
    ).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(res_df)
    mutated = (
        res_df.select("poi_id", "source_id", "partner_id")
        .join(
            out.select(
                "poi_id",
                F.col("source_id").alias("_pre_source_id"),
                F.col("partner_id").alias("_pre_partner_id"),
            ),
            "poi_id",
            "inner",
        )
        .agg(
            F.sum(F.when(~F.col("source_id").eqNullSafe(F.col("_pre_source_id")), 1).otherwise(0)).alias("source_id"),
            F.sum(F.when(~F.col("partner_id").eqNullSafe(F.col("_pre_partner_id")), 1).otherwise(0)).alias("partner_id"),
        )
        .first()
        .asDict()
    )
    mutated_source_id = int(mutated["source_id"] or 0)
    if mutated_source_id > 0:
        raise QualityGateError(f"gld_srv_poi_info: source_id bị đổi sau override ({mutated_source_id})")
    mutated_partner_id = int(mutated["partner_id"] or 0)
    if mutated_partner_id > 0:
        raise QualityGateError(f"gld_srv_poi_info: partner_id bị đổi sau override ({mutated_partner_id})")
    return res_df

SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_info",
    inputs={"entity": "slv_poi_entity_non_enrich", "destination": "slv_enr_poi_destination",
            "multi_lang": "slv_enr_poi_info_multi_lang", "rating": "slv_3p_poi_rating",
            "review": "slv_3p_poi_review",
            "media": "slv_poi_media_info",
            "price": "slv_3p_poi_price",
            "overrides": "slv_poi_change_field_override"},
    pk=("poi_id",),
    build=build,
    required_inputs=("entity",),
    block_checks=(
        ("source_id_null", "source_id IS NULL OR trim(source_id) = ''"),
        ("partner_id_other_source", "coalesce(lower(trim(source_name)), '') <> 'partner' AND partner_id IS NOT NULL"),
        ("partner_id_toast_sentinel", "partner_id = '__debezium_unavailable_value'"),
    ),
    write_mode="MERGE",
    reads_self=True,
    deleted_at_col="_ov_deleted_at",
    keep_owner_col="_ov_keep_owner",
)

# %% cell id=srvinfores
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=srvinfoexit
notebookutils.notebook.exit(finish_node(RES))
