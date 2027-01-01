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

def _destination_windowed(des, keys):
    w = Window.partitionBy("poi_id")
    return (des.join(keys, "poi_id", "left_semi")
            .withColumn("_n", F.count(F.lit(1)).over(w))
            .withColumn("_nulls", F.count(F.when(F.col("updated_at").isNull(), 1)).over(w))
            .withColumn("_max", F.max("updated_at").over(w))
            .withColumn("_top", F.count(F.when(F.col("updated_at") == F.col("_max"), 1)).over(w)))

def _destination(des, keys, ctx):
    d = _destination_windowed(des, keys).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(d)
    dup_stats = d.where("_n > 1").agg(
        F.countDistinct(F.when((F.col("_nulls") > 0) | (F.col("_top") > 1), F.col("poi_id"))).alias("bad"),
        F.countDistinct("poi_id").alias("ctx_dup"),
    ).first()
    bad = int(dup_stats["bad"] or 0)
    if bad:
        raise QualityGateError(f"gld_srv_poi_info: slv_enr_poi_destination {bad} poi_id trùng, updated_at NULL hoặc bằng nhau")
    ctx_dup = int(dup_stats["ctx_dup"] or 0)
    return d.where("_n = 1 OR updated_at = _max").drop("_n", "_nulls", "_max", "_top", "updated_at"), ctx_dup

def _rating(rating):
    return (rating.select(*RATING_COLS).where(F.col("poi_id").isNotNull())
            .groupBy("poi_id").agg(
                F.count(F.lit(1)).alias("_rt_n"),
                F.first("rating_overall").alias("rating_overall"),
                F.first("rating_count").alias("rating_count"))
            .withColumn("_rated", F.lit(True)))

def _reviews(review):
    return (review.select("poi_id").where(F.col("poi_id").isNotNull())
            .groupBy("poi_id").agg(F.count(F.lit(1)).alias("review_count")))

def _cover(media):
    return (media.select(*COVER_COLS).where(F.col("is_cover") & F.col("poi_id").isNotNull())
            .groupBy("poi_id").agg(
                F.count(F.lit(1)).alias("_cov_n"),
                F.first("media_id").alias("cover_id"),
                F.first("blob_url").alias("cover_blob_url")))

def _price(price):
    return (price.select(*PRICE_COLS).where(F.col("poi_id").isNotNull())
            .groupBy("poi_id").agg(
                F.count(F.lit(1)).alias("_pr_n"),
                F.first("price_level").alias("price_level"),
                F.first("price_min").alias("price_min"),
                F.first("price_max").alias("price_max"))
            .withColumn("_priced", F.lit(True)))

def _was_inactive(cur):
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
    cur_target = ctx.current_target()
    if cur_target is not None and OLD_SCHEMA_COL in cur_target.columns:
        raise ConfigError(f"{ctx.trg_fq} còn cột {OLD_SCHEMA_COL} (schema cũ): chạy d13py của NB_CREATE_DDL")
    ent = ctx.input("entity", live_only=False)
    des = ctx.input("destination", live_only=False)
    ml = ctx.input("multi_lang", live_only=False)
    rt = ctx.input("rating")
    rv = ctx.input("review")
    md = ctx.input("media")
    pr = ctx.input("price")
    overrides_df = ctx.input("overrides").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(overrides_df)
    _require(ent, ENT_COLS + FROM_ENTITY, "slv_poi_entity_non_enrich")
    _require(des, DEST_COLS + ("old_ward", "old_district", "old_city") + OLD_ADDR, "slv_enr_poi_destination", ": chạy NB_APPLY_CATALOG / destportalpy")
    _require(ml, ("poi_id",), "slv_enr_poi_info_multi_lang")
    _require(rt, RATING_COLS, "slv_3p_poi_rating")
    _require(rv, ("poi_id",), "slv_3p_poi_review")
    _require(md, COVER_COLS, "slv_poi_media_info")
    _require(pr, PRICE_COLS, "slv_3p_poi_price")
    _require(overrides_df, ("entity", "field_name"), "slv_poi_change_field_override")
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
    ent_keys = ent.select("poi_id").where(F.col("poi_id").isNotNull()).distinct()
    d_keys_win = _destination_windowed(des.select("poi_id", "updated_at"), ent_keys)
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
    pre_q = (
        d_keys_win.where("_n > 1").agg(
            F.lit("dest").alias("k"),
            F.countDistinct(F.when((F.col("_nulls") > 0) | (F.col("_top") > 1), F.col("poi_id"))).cast("bigint").alias("a"),
            F.countDistinct("poi_id").cast("bigint").alias("b"),
        )
        .unionByName(
            overrides_df.agg(
                F.lit("ov_ignored").alias("k"),
                F.coalesce(F.sum(F.when(ov_source_id_mask, 1).otherwise(0)), F.lit(0)).cast("bigint").alias("a"),
                F.coalesce(F.sum(F.when(ov_partner_id_mask, 1).otherwise(0)), F.lit(0)).cast("bigint").alias("b"),
            )
        )
    )
    if cur_target is not None:
        pre_q = pre_q.unionByName(
            cur_target.select(F.lit(1).alias("_one")).limit(1).agg(
                F.lit("cur_has_row").alias("k"),
                F.count(F.lit(1)).cast("bigint").alias("a"),
                F.lit(0).cast("bigint").alias("b"),
            )
        )
    pre_res = {r["k"]: (int(r["a"] or 0), int(r["b"] or 0)) for r in pre_q.collect()}
    bad_dest, dup = pre_res.get("dest", (0, 0))
    if bad_dest:
        raise QualityGateError(f"gld_srv_poi_info: slv_enr_poi_destination {bad_dest} poi_id trùng, updated_at NULL hoặc bằng nhau")
    ignored_source_id_overrides, ignored_partner_id_overrides = pre_res.get("ov_ignored", (0, 0))
    no_prior_state = cur_target is None or pre_res.get("cur_has_row", (0, 0))[0] == 0

    des_dedup_w = Window.partitionBy("poi_id").orderBy(F.col("updated_at").desc_nulls_last())
    des = (
        des.select(*DEST_COLS, "old_ward", "old_district", "old_city", *OLD_ADDR)
        .join(ent_keys, "poi_id", "left_semi")
        .withColumn("_drn", F.row_number().over(des_dedup_w))
        .where(F.col("_drn") == 1)
        .drop("_drn", "updated_at")
        .withColumn("_has_dest", F.lit(True))
    )
    both = (ent.select("poi_id").join(des.select("poi_id"), "poi_id", "left_semi")
            .join(ml.select("poi_id").distinct(), "poi_id", "left_semi").withColumn("_both", F.lit(True)))
    is_google = F.coalesce(SRC == "google", F.lit(False))
    is_partner = F.coalesce(SRC == "partner", F.lit(False))
    rows = ent.join(both, "poi_id", "left").where(~is_google | F.col("_both").isNotNull()).join(des, "poi_id", "left")
    cover = _cover(md)
    price = _price(pr)
    rating = _rating(rt)
    distinct_hours = (
        rows.select("source_name", "opening_hours_text")
        .distinct()
        .withColumn("_h", _hours(F.col("source_name"), F.col("opening_hours_text")))
        .select(
            F.col("source_name").alias("_dh_src"),
            F.col("opening_hours_text").alias("_dh_txt"),
            "_h",
        )
    )
    rows = (
        rows.join(rating, "poi_id", "left")
        .join(_reviews(rv), "poi_id", "left")
        .join(cover, "poi_id", "left")
        .join(price, "poi_id", "left")
        .join(
            distinct_hours,
            F.col("source_name").eqNullSafe(F.col("_dh_src"))
            & F.col("opening_hours_text").eqNullSafe(F.col("_dh_txt")),
            "left",
        )
        .drop("_dh_src", "_dh_txt")
    )
    kept = _was_inactive(cur_target)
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
        F.when(is_google, F.col("rating_count")).alias("_raw_rating_count"),
        F.when(is_google, F.col("review_count")).alias("_raw_review_count"),
        F.when(is_google, F.col("rating_count")).cast("int").alias("rating_count"),
        F.when(is_google, F.col("review_count")).cast("int").alias("review_count"),
        "price_level", "price_min", "price_max",
        "cover_id", "cover_blob_url",
        F.col("_cov_n"), F.col("_pr_n"), F.when(is_google, F.col("_rt_n")).alias("_rt_n"),
        F.when(is_google, F.col("_rated")).alias("_rated"), F.col("_priced").alias("_priced"), F.col("_h.error").alias("_err")).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(out)
    fused = out.agg(
        F.countDistinct(F.when(F.col("_cov_n") > 1, F.col("poi_id"))).alias("_dup_cover"),
        F.countDistinct(F.when(F.col("_pr_n") > 1, F.col("poi_id"))).alias("_dup_price"),
        F.countDistinct(F.when(F.col("_rt_n") > 1, F.col("poi_id"))).alias("_dup_rating"),
        F.sum(F.when(~F.col("_raw_rating_count").between(INT_MIN, INT_MAX), 1).otherwise(0)).alias("_bad_rating_count"),
        F.sum(F.when(~F.col("_raw_review_count").between(INT_MIN, INT_MAX), 1).otherwise(0)).alias("_bad_review_count"),
        F.sum(F.when(F.col("_err").isNotNull(), 1).otherwise(0)).alias("_err_any"),
        F.sum(F.when(F.col("_addr_group") == F.lit("G1"), 1).otherwise(0)).alias("full_address_g1"),
        F.sum(F.when(F.col("_addr_group") == F.lit("G2"), 1).otherwise(0)).alias("full_address_g2"),
        F.sum(F.when(F.col("_addr_group") == F.lit("G3"), 1).otherwise(0)).alias("full_address_g3"),
        F.sum(F.when(F.col("_addr_group") == F.lit("ENTITY"), 1).otherwise(0)).alias("full_address_entity"),
        F.sum(F.when(F.col("full_address").isNull(), 1).otherwise(0)).alias("full_address_null"),
        F.sum(F.when(F.col("street").isNull(), 1).otherwise(0)).alias("street_null"),
        F.sum(F.when(SRC == F.lit("partner"), 1).otherwise(0)).alias("partner_rows"),
        F.sum(F.when(SRC == F.lit("google"), 1).otherwise(0)).alias("google_rows_kept"),
        F.sum(F.when(F.col("operating_hours").isNull(), 1).otherwise(0)).alias("operating_hours_null"),
        F.sum(F.when(F.col("_rated").isNotNull(), 1).otherwise(0)).alias("rating_matched"),
        F.sum(F.when(F.col("review_count").isNotNull(), 1).otherwise(0)).alias("review_matched"),
        F.sum(F.when(F.col("cover_id").isNotNull(), 1).otherwise(0)).alias("cover_matched"),
        F.sum(F.when(F.col("destination_portal_id").isNotNull(), 1).otherwise(0)).alias("destination_portal_id_filled"),
        F.sum(F.when(F.col("destination_name").isNotNull(), 1).otherwise(0)).alias("destination_name_filled"),
        *[F.sum(F.when(F.col("_old_group") == g, 1).otherwise(0)).alias(f"old_address_{g.lower()}")
          for g in ("G1", "G2", "G3")],
        F.sum(F.when(F.col("old_address").isNull(), 1).otherwise(0)).alias("old_address_null"),
        F.sum(F.when(F.col("_priced").isNotNull(), 1).otherwise(0)).alias("price_matched"),
        F.sum(F.when(~F.col("is_active"), 1).otherwise(0)).alias("is_active_false_kept"),
        F.sum(F.when(F.col("booking_status").isNotNull(), 1).otherwise(0)).alias("booking_status_filled"),
        F.sum(F.when(F.col("booking_method").isNotNull(), 1).otherwise(0)).alias("booking_method_filled"),
        F.sum(F.when(F.col("booking_url").isNotNull(), 1).otherwise(0)).alias("booking_url_filled"),
        F.sum(F.when(F.col("partner_id").isNotNull() & (F.trim(F.col("partner_id")) != ""), 1).otherwise(0)).alias("partner_id_filled"),
        F.sum(F.when(F.col("source_id").isNotNull() & (F.trim(F.col("source_id")) != ""), 1).otherwise(0)).alias("source_id_filled"),
        F.sum(F.when(F.col("source_id").isNull() | (F.trim(F.col("source_id")) == ""), 1).otherwise(0)).alias("source_id_null"),
    ).first().asDict()
    if int(fused["_dup_cover"] or 0):
        raise QualityGateError(f"gld_srv_poi_info: slv_poi_media_info {int(fused['_dup_cover'])} poi_id có hơn một cover")
    if int(fused["_dup_price"] or 0):
        raise QualityGateError(f"gld_srv_poi_info: slv_3p_poi_price {int(fused['_dup_price'])} poi_id có hơn một dòng")
    if int(fused["_dup_rating"] or 0):
        raise QualityGateError(f"gld_srv_poi_info: slv_3p_poi_rating {int(fused['_dup_rating'])} poi_id có hơn một dòng")
    over = {
        c: int(fused[f"_bad_{c}"])
        for c in ("rating_count", "review_count")
        if fused[f"_bad_{c}"]
    }
    if over:
        raise QualityGateError("gld_srv_poi_info: ngoài miền INT " + json_dumps(over))
    if no_prior_state:
        ctx.warn("is_active_no_prior_state", 1)
    if fused["_err_any"]:
        errors = {r["_err"]: r["n"] for r in out.where("_err IS NOT NULL").groupBy("_err").count()
                  .withColumnRenamed("count", "n").collect()}
        if errors:
            raise QualityGateError("gld_srv_poi_info: operating_hours " + json_dumps(errors))
    metric_keys = (
        "full_address_g1", "full_address_g2", "full_address_g3", "full_address_entity",
        "full_address_null", "street_null", "partner_rows", "google_rows_kept",
        "operating_hours_null", "rating_matched", "review_matched", "cover_matched",
        "destination_portal_id_filled", "destination_name_filled",
        "old_address_g1", "old_address_g2", "old_address_g3", "old_address_null",
        "price_matched", "is_active_false_kept",
        "booking_status_filled", "booking_method_filled", "booking_url_filled",
        "partner_id_filled", "source_id_filled", "source_id_null",
    )
    ctx.metrics.update(destination_dup_poi=dup, **{k: int(fused[k] or 0) for k in metric_keys})
    if ctx.metrics["source_id_null"] > 0:
        raise QualityGateError(f"gld_srv_poi_info: source_id NULL/rỗng {ctx.metrics['source_id_null']}")
    out = out.drop("_err", "_addr_group", "_old_group", "_priced", "_raw_rating_count", "_raw_review_count", "_cov_n", "_pr_n", "_rt_n").select(*OUT_COLS)
    ctx.warn("override_source_id_ignored", ignored_source_id_overrides)
    ctx.warn("override_partner_id_ignored", ignored_partner_id_overrides)
    ov_filtered = overrides_df.where(~(ov_source_id_mask | ov_partner_id_mask))
    res_df = apply_field_overrides(
        out,
        ov_filtered,
        "srv_poi_info",
        ("poi_id",),
        OUT_COLS,
        ctx,
        allow_insert=False,
        deleted_at_col=OVERRIDE_DELETED_AT_COL,
        keep_owner_col=OVERRIDE_KEEP_OWNER_COL,
    )
    ov_ent_keys = int(ctx.metrics.get("override_entity_keys", 0) or 0)
    if ov_ent_keys > 0:
        last_ov_wide = getattr(ctx, "_last_ov_wide", None)
        if ov_ent_keys <= OVERRIDE_BROADCAST_MAX_KEYS and last_ov_wide is not None:
            ov_pks = F.broadcast(last_ov_wide.select("poi_id"))
            res_sub = res_df.select("poi_id", "source_id", "partner_id").join(ov_pks, "poi_id", "inner")
            out_sub = (
                out.select(
                    "poi_id",
                    F.col("source_id").alias("_pre_source_id"),
                    F.col("partner_id").alias("_pre_partner_id"),
                 )
                .join(ov_pks, "poi_id", "inner")
            )
            mutated_cmp = res_sub.join(F.broadcast(out_sub), "poi_id", "inner")
        else:
            res_df = res_df.persist(StorageLevel.MEMORY_AND_DISK)
            ctx.cached.append(res_df)
            mutated_cmp = res_df.select("poi_id", "source_id", "partner_id").join(
                out.select(
                    "poi_id",
                    F.col("source_id").alias("_pre_source_id"),
                    F.col("partner_id").alias("_pre_partner_id"),
                ),
                "poi_id",
                "inner",
            )
        mutated = (
            mutated_cmp.agg(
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
