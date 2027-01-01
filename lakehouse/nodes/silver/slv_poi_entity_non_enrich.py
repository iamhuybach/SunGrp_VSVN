FABRIC_NOTEBOOK_NAME = 'NB_SLV_POI_ENTITY_NON_ENRICH'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=b1entityparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=b1entityjson
import json

JSON_OK, JSON_NO_VALUE, JSON_NULL, JSON_INVALID = "OK", "NO_VALUE", "NULL_JSON", "INVALID_JSON"
MAX_JSON_DEPTH = 64

def _first_text(value):
    """Chuỗi đầu tiên khác rỗng (đã trim). Mảng -> phần tử chuỗi đầu tiên khác rỗng; kiểu khác -> None."""
    for item in value if isinstance(value, list) else [value]:
        if isinstance(item, str) and item.strip():
            return item.strip()
    return None

def first_child_value(text, key):
    """Giá trị đầu tiên của khoá con `key` ở mọi độ sâu, theo thứ tự trong tài liệu (duyệt sâu trước).

    Duyệt bằng stack. Sâu hơn MAX_JSON_DEPTH, hoặc json.loads ném RecursionError, trả JSON_INVALID.
    Input : text — chuỗi JSON hoặc None ; key — tên khoá con
    Output: (giá trị | None, OK | NO_VALUE | NULL_JSON | INVALID_JSON)
    Ví dụ : first_child_value('{"facilities": {"classification": {"main_category": ["Hotel"]}}}', "main_category")
            -> ("Hotel", "OK")
    """
    if text is None:
        return None, JSON_NULL
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None, JSON_INVALID
    if doc is None:
        return None, JSON_NULL

    stack = [("visit", doc, 1)]
    while stack:
        item = stack.pop()
        if item[0] == "visit":
            _, node, depth = item
            if depth > MAX_JSON_DEPTH:
                return None, JSON_INVALID
            if isinstance(node, dict):
                for name, value in reversed(list(node.items())):
                    stack.append(("pair", name, value, depth))
            elif isinstance(node, list):
                for child in reversed(node):
                    stack.append(("visit", child, depth + 1))
            continue
        _, name, value, depth = item
        if name == key:
            found = _first_text(value)
            if found is not None:
                return found, JSON_OK
        stack.append(("visit", value, depth + 1))
    return None, JSON_NO_VALUE

JSON_NOT_STRING = "NOT_STRING"

def top_level_text(text, key):
    """Giá trị chuỗi của khoá `key` ở tầng gốc object JSON. Không tìm ở độ sâu khác, không trim.

    Input : text — chuỗi JSON hoặc None ; key — tên khoá
    Output: (chuỗi | None, OK | NO_VALUE | NULL_JSON | INVALID_JSON | NOT_STRING)
    Ví dụ : top_level_text('{"website_url": "https://a.example/"}', "website_url") -> ("https://a.example/", "OK")
            top_level_text('{"website_url": 1}', "website_url") -> (None, "NOT_STRING")
    """
    if text is None:
        return None, JSON_NULL
    if isinstance(text, str) and text.startswith("[") and text.count("[") > 1000:
        return None, JSON_INVALID
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None, JSON_INVALID
    if doc is None:
        return None, JSON_NULL
    if not isinstance(doc, dict) or doc.get(key) is None:
        return None, JSON_NO_VALUE
    value = doc[key]
    return (value, JSON_OK) if isinstance(value, str) else (None, JSON_NOT_STRING)

CLASSIFICATION = "classification"
POLICY_SECTIONS = frozenset({"policies", "destination_regulations", "terms_and_conditions"})

def _scan_doc_group(doc, enum_group_code):
    if not isinstance(doc, dict) or not enum_group_code:
        return None, JSON_NO_VALUE, 0, False
    hits = []
    for section_key in sorted(doc.keys()):
        if section_key in POLICY_SECTIONS:
            continue
        group = doc.get(section_key)
        if not isinstance(group, dict):
            continue
        value = group.get(enum_group_code)
        nested = group.get(CLASSIFICATION)
        if value is None and isinstance(nested, dict):
            value = nested.get(enum_group_code)
        if value is not None:
            hits.append(value)
    if not hits:
        return None, JSON_NO_VALUE, 0, False
    multi = len(hits) > 1
    first_raw = hits[0]
    if isinstance(first_raw, list):
        first = first_raw[0] if first_raw else None
        if isinstance(first, str):
            return first, JSON_OK, len(first_raw), multi
        return None, JSON_NOT_STRING, len(first_raw), multi
    if isinstance(first_raw, str):
        return first_raw, JSON_OK, 1, multi
    return None, JSON_NOT_STRING, 0, multi

def _place_type_scan(text, enum_group_code):
    if text is None:
        return None, JSON_NULL, 0, False
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None, JSON_INVALID, 0, False
    return _scan_doc_group(doc, enum_group_code)

def _place_type_scan_batch(text, group_codes):
    if text is None:
        return {eg: (None, JSON_NULL, 0, False) for eg in group_codes}, JSON_NULL, []
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return {eg: (None, JSON_INVALID, 0, False) for eg in group_codes}, JSON_INVALID, []
    if not isinstance(doc, dict):
        return {eg: (None, JSON_NO_VALUE, 0, False) for eg in group_codes}, JSON_NO_VALUE, []
    by_group = {}
    hit_groups = []
    for eg in group_codes:
        res = _scan_doc_group(doc, eg)
        by_group[eg] = res
        if res[0] is not None:
            hit_groups.append(eg)
    return by_group, JSON_NO_VALUE, hit_groups

def place_type_value(text, enum_group_code):
    """Giá trị place type partner: tìm <section>.<eg> hoặc <section>.classification.<eg> qua các section không thuộc policy.

    Chuỗi giữ đúng chữ (D-84). Mảng lấy phần tử đầu (D-85). Section duyệt theo thứ tự key tăng dần; giá trị khác None đầu tiên thắng.
    Input : text — chuỗi JSON amentities hoặc None ; enum_group_code — nhóm place type của ngành
    Output: (giá trị | None, OK | NO_VALUE | NULL_JSON | INVALID_JSON | NOT_STRING, độ dài mảng | 1 | 0)
    Ví dụ : place_type_value('{"facilities": {"classification": {"main_category": ["Hotel"]}}}',
                             "main_category") -> ("Hotel", "OK", 1)
    """
    value, status, n, _multi = _place_type_scan(text, enum_group_code)
    return value, status, n

# %% cell id=b1entitybuild
GOOGLE = "google"
PARTNER = "partner"
OTHER = "other"
POI_COLS = ("poi_id", "source_name", "source_id", "language_code", "poi_name", "poi_name_normalized", "types_json",
            "operating_status", "primary_type")
CONTACT_COLS = ("website_url",)
ADDRESS_COLS = ("house_number", "street", "ward", "city", "full_address", "lat", "lng")
CATEGORY_COLS = ("business_sector", "business_category", "business_category_code")
ESTIMATE_COLS = ()
HOURS_COLS = ("opening_hours_text",)
DETAIL_COLS = ("phone", "email", "holiday_exceptions")
BOOKING_COLS = ("booking_status", "booking_method", "booking_url")
PARTNER_REF_COLS = ("partner_id",)
OUT_COLS = (POI_COLS + CONTACT_COLS + ADDRESS_COLS + CATEGORY_COLS + ESTIMATE_COLS + HOURS_COLS
            + DETAIL_COLS + BOOKING_COLS + PARTNER_REF_COLS)
DICT_COLS = ("source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang", "is_category",
             "business_sector_code", "business_sector", "enum_label")
PARTNER_ADDRESS = {"house_number": "address_line1", "street": "street", "ward": "ward", "city": "city",
                   "full_address": "full_address"}
website_url_of = F.udf(lambda text: top_level_text(text, "website_url"), "struct<value:string,status:string>")

def _live(df: DataFrame) -> DataFrame:
    return df.where(~F.coalesce(F.col("deleted"), F.lit(False)))

def _dictionary(ctx: NodeContext):
    d = ctx.input("dict")
    missing = [c for c in DICT_COLS if c not in d.columns]
    if missing:
        raise ConfigError(f"slv_ref_dictionary_amenities thiếu cột {missing}")
    d = d.select(*DICT_COLS)
    cat_en = d.where(F.col("is_category") & (F.col("lang") == "en")).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(cat_en)
    sector_en = (
        d.where(F.col("lang") == "en")
        .groupBy(F.col("business_sector_code").alias("business_sector"))
        .agg(F.min("business_sector").alias("_sector_label"))
        .persist(StorageLevel.MEMORY_AND_DISK)
    )
    ctx.cached.append(sector_en)
    return cat_en, F.broadcast(sector_en)

def _google(ctx: NodeContext, poi: DataFrame, cat_en: DataFrame, sector_en: DataFrame,
            pre_stats: dict | None = None) -> DataFrame:
    g_df = (cat_en.where((F.col("source_name") == GOOGLE) & (F.col("map_type") == "gg_type"))
            .select(F.lower(F.trim("enum_map_value")).alias("_k"),
                    F.struct(F.col("business_sector_code").alias("business_sector"),
                             F.col("enum_code").alias("business_category_code"),
                             F.col("enum_label").alias("business_category")).alias("_cat"))
            .distinct())
    if pre_stats is not None:
        dict_google_rows, dup = pre_stats["g_stats"]
    else:
        g_stats = g_df.groupBy("_k").count().agg(
            F.sum("count").alias("total_rows"),
            F.sum(F.when(F.col("count") > 1, 1).otherwise(0)).alias("dup_keys"),
        ).first()
        dup = int(g_stats["dup_keys"] or 0)
        dict_google_rows = int(g_stats["total_rows"] or 0)
    if dup:
        raise QualityGateError(f"slv_ref_dictionary_amenities: {dup} gg_type place type khớp > 1 giá trị")
    g = F.broadcast(g_df)
    by_primary = (poi.select("poi_id", F.lower(F.trim("primary_type")).alias("_k"))
                  .join(g, "_k").select("poi_id", F.col("_cat").alias("_p")))
    by_types = (poi.select("poi_id", F.posexplode(F.from_json("types_json", "array<string>")).alias("_pos", "_t"))
                .withColumn("_k", F.lower(F.trim("_t"))).join(g, "_k")
                .groupBy("poi_id").agg(F.min_by("_cat", "_pos").alias("_m")))
    addr = ctx.input("address").select("poi_id", *ADDRESS_COLS, F.lit(1).alias("_a"))
    contact = ctx.input("contact").where(F.col("poi_id").isNotNull()).select("poi_id", *CONTACT_COLS, "phone")
    if pre_stats is not None:
        dup_contact = pre_stats["dup_contact"][0]
    else:
        dup_contact = contact.groupBy("poi_id").count().where("count > 1").count()
    if dup_contact:
        msg = "slv_3p_poi_contact: "
        raise QualityGateError(f"{msg}{dup_contact} poi_id trùng, cần USER_DECISION; không ghi entity")
    hours = ctx.input("hours").select("poi_id", F.col("periods_json").alias("opening_hours_text"))
    out = (poi.join(by_primary, "poi_id", "left").join(by_types, "poi_id", "left").join(addr, "poi_id", "left")
           .join(contact, "poi_id", "left").join(hours, "poi_id", "left")
           .persist(StorageLevel.MEMORY_AND_DISK))
    ctx.cached.append(out)
    agg = out.agg(F.count(F.lit(1)).alias("rows"), F.count("_p").alias("by_primary"),
                  F.count(F.when(F.col("_p").isNull(), F.col("_m"))).alias("by_types"),
                  F.count("_a").alias("with_address"), F.count("website_url").alias("with_website"),
                  F.count("opening_hours_text").alias("with_hours"),
                  F.count("phone").alias("with_phone"),
                  F.sum(F.when(F.col("source_id").isNull() | (F.trim(F.col("source_id")) == ""), 1).otherwise(0)).alias("source_id_null")).first()
    unmatched = agg["rows"] - agg["by_primary"] - agg["by_types"]
    ctx.metrics.update(google_rows=agg["rows"], by_primary=agg["by_primary"], by_types=agg["by_types"],
                       unmatched=unmatched, google_fallback=unmatched,
                       google_with_address=agg["with_address"], google_with_website=agg["with_website"],
                       google_with_hours=agg["with_hours"], google_with_phone=agg["with_phone"],
                       google_source_id_null=int(agg["source_id_null"] or 0),
                       dict_google_rows=dict_google_rows)

    def pick(c):
        return F.when(F.col("_p").isNotNull(), F.col(f"_p.{c}")).when(F.col("_m").isNotNull(), F.col(f"_m.{c}"))

    out = out.withColumn("business_sector", F.coalesce(pick("business_sector"), F.lit(OTHER))).join(
        sector_en, "business_sector", "left")
    return out.select(*POI_COLS, *CONTACT_COLS, *ADDRESS_COLS, "business_sector",
                      F.coalesce(pick("business_category"), F.col("_sector_label"), F.lit(OTHER)).alias("business_category"),
                      F.coalesce(pick("business_category_code"), F.col("business_sector")).alias("business_category_code"),
                      *HOURS_COLS, "phone", F.lit(None).cast("string").alias("email"),
                      F.lit(None).cast("string").alias("holiday_exceptions"),
                      *[F.lit(None).cast("string").alias(c) for c in BOOKING_COLS],
                      *[F.lit(None).cast("string").alias(c) for c in PARTNER_REF_COLS])

def _partner_place(ctx: NodeContext, base: DataFrame, cat_en: DataFrame, sector_en: DataFrame,
                   pre_stats: dict | None = None) -> DataFrame:
    pn = cat_en.where((F.col("source_name") == PARTNER) & (F.col("map_type") == "enum"))
    paths_df = pn.select(F.col("business_sector_code").alias("business_sector"), "enum_group_code").distinct()
    path_rows = paths_df.collect()
    sector_counts: dict = {}
    for r in path_rows:
        sector_counts[r["business_sector"]] = sector_counts.get(r["business_sector"], 0) + 1
    multi = sum(1 for cnt in sector_counts.values() if cnt > 1)
    if multi:
        raise QualityGateError(f"slv_ref_dictionary_amenities: {multi} ngành có > 1 đường dẫn place type partner")
    pmap = (pn.select(F.col("business_sector_code").alias("business_sector"),
                      F.col("enum_map_value").alias("primary_type"),
                      F.struct(F.col("enum_code").alias("business_category_code"),
                               F.col("enum_label").alias("business_category")).alias("_pc"))
            .distinct())
    pmap_dup = pre_stats["pmap_dup"][0] if pre_stats is not None else pmap.groupBy("business_sector", "primary_type").count().where("count > 1").count()
    if pmap_dup:
        raise QualityGateError("slv_ref_dictionary_amenities: giá trị place type partner khớp > 1 mã")
    paths = F.broadcast(paths_df)
    group_codes = tuple(sorted({r["enum_group_code"] for r in path_rows if r["enum_group_code"]}))
    scan_batch_udf = F.udf(
        lambda text: _place_type_scan_batch(text, group_codes),
        "struct<by_group:map<string,struct<value:string,status:string,n:int,multi:boolean>>,null_status:string,hit_groups:array<string>>",
    )
    with_path = base.join(paths, "business_sector", "left")
    pt_lookup = (
        with_path.select("_am")
        .distinct()
        .withColumn("_scan", scan_batch_udf(F.col("_am")))
        .select(F.col("_am").alias("_p_am"), "_scan")
    )
    null_pt_struct = F.struct(
        F.lit(None).cast("string").alias("value"),
        F.col("_scan.null_status").alias("status"),
        F.lit(0).cast("int").alias("n"),
        F.lit(False).alias("multi"),
    )
    own_pt_expr = (
        F.when(
            F.col("enum_group_code").isNotNull() & F.col("enum_group_code").isin(*group_codes),
            F.coalesce(F.element_at(F.col("_scan.by_group"), F.col("enum_group_code")), null_pt_struct),
        ).otherwise(null_pt_struct)
        if group_codes
        else null_pt_struct
    )
    has_outside = F.when(
        F.col("enum_group_code").isNull(),
        F.size(F.col("_scan.hit_groups")) > 0,
    ).otherwise(
        F.size(F.array_except(F.col("_scan.hit_groups"), F.array(F.col("enum_group_code")))) > 0
    )
    with_pt = (
        with_path.join(pt_lookup, F.col("_am").eqNullSafe(F.col("_p_am")), "left")
        .withColumn("_pt", own_pt_expr)
        .withColumn("_outside_id", F.when(has_outside, F.col("id")))
    )
    ctx.metrics.update(dict_partner_paths=len(path_rows))
    return (
        with_pt.drop("_p_am", "_scan", "_am")
        .withColumn("primary_type", F.col("_pt.value"))
        .join(F.broadcast(pmap), ["business_sector", "primary_type"], "left")
        .join(sector_en, "business_sector", "left")
    )

def _partner(ctx: NodeContext, cat_en: DataFrame, sector_en: DataFrame, schema,
             pre_stats: dict | None = None) -> DataFrame:
    vi = (_live(ctx.input("i18n")).where(F.col("locale") == "vi")
          .select(F.col("business_service_id").alias("id"), F.col("name").alias("_vi_name"),
                  F.col("amentities").alias("_vi_am")))
    svc = (_live(ctx.input("svc"))
           .select("id", F.col("name").alias("_svc_name"), F.col("amentities").alias("_svc_am"), "phone", "email",
                   "business_sector", "operation_status", "address", "website_urls", *BOOKING_COLS,
                   *PARTNER_REF_COLS, F.lit(True).alias("_svc")))
    base_raw = (vi.join(svc, "id", "left")
                .withColumn("name", F.coalesce("_vi_name", "_svc_name"))
                .withColumn("_am", F.coalesce("_vi_am", "_svc_am"))
                .withColumn("_hours", F.get_json_object(F.col("_am"), "$.policies.operating_hours"))
                .withColumn("_holiday", F.get_json_object(F.col("_am"), "$.policies.holiday_exceptions"))
                .drop("_vi_name", "_svc_name", "_vi_am", "_svc_am"))
    distinct_web = (
        base_raw.select("website_urls")
        .distinct()
        .withColumn("_web", website_url_of(F.col("website_urls")))
        .withColumnRenamed("website_urls", "_w_key")
    )
    base = (
        base_raw.join(
            distinct_web,
            F.col("website_urls").eqNullSafe(F.col("_w_key")),
            "left",
        )
        .drop("_w_key")
    )
    out = _partner_place(ctx, base, cat_en, sector_en, pre_stats=pre_stats).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(out)
    if pre_stats is not None:
        vi_live = pre_stats["vi_live"][0]
        svc_live, without_vi = pre_stats["svc_stats"]
    else:
        vi_grouped = vi.groupBy("id").agg(F.count(F.lit(1)).alias("_vi_cnt"))
        vi_live = int(vi_grouped.agg(F.sum("_vi_cnt").alias("n")).first()["n"] or 0)
        vi_ids = F.broadcast(vi_grouped.where(F.col("id").isNotNull()).select("id", F.lit(1).alias("_has_vi")))
        svc_stats = svc.join(vi_ids, "id", "left").agg(
            F.count(F.lit(1)).alias("svc_live"),
            F.sum(F.when(F.col("_has_vi").isNull(), 1).otherwise(0)).alias("without_vi"),
        ).first()
        svc_live = int(svc_stats["svc_live"] or 0)
        without_vi = int(svc_stats["without_vi"] or 0)
    status_codes = (JSON_OK, JSON_NO_VALUE, JSON_NULL, JSON_INVALID, JSON_NOT_STRING)
    agg = out.agg(
        F.count(F.lit(1)).alias("rows"), F.count("primary_type").alias("primary"),
        F.count("_pc").alias("place_matched"),
        F.count(F.when(F.col("_pc").isNull() & F.col("business_sector").isNotNull(), 1)).alias("place_fallback"),
        F.count(F.when(F.col("business_sector").isNull(), 1)).alias("sector_null"),
        F.count(F.when(F.col("_pt.n") > 1, 1)).alias("vehicle_multi"),
        F.count(F.when(F.col("_pt.multi"), 1)).alias("place_multi_section"),
        F.count("_hours").alias("with_hours"),
        F.count("phone").alias("with_phone"), F.count("email").alias("with_email"),
        F.count("_holiday").alias("with_holiday"),
        F.count("booking_status").alias("with_booking_status"),
        F.count("booking_method").alias("with_booking_method"),
        F.count("booking_url").alias("with_booking_url"),
        F.sum(F.when(F.col("partner_id").isNotNull() & (F.trim(F.col("partner_id")) != ""), 1).otherwise(0)).alias("with_partner_id"),
        F.sum(F.when(F.col("id").isNull() | (F.trim(F.col("id")) == ""), 1).otherwise(0)).alias("source_id_null"),
        F.count("_svc").alias("with_service"),
        F.countDistinct("_outside_id").alias("outside_sector"),
        *[F.sum(F.when(F.col("_pt.status") == F.lit(s), 1).otherwise(0)).alias(f"_pts_{s}") for s in status_codes],
        F.sum(F.when(F.col("_pt.status").isNull(), 1).otherwise(0)).alias("_pts__null"),
        *[F.sum(F.when(F.col("_web.status") == F.lit(s), 1).otherwise(0)).alias(f"_webs_{s}") for s in status_codes],
        F.sum(F.when(F.col("_web.status").isNull(), 1).otherwise(0)).alias("_webs__null"),
    ).first()
    status = {s: int(agg[f"_pts_{s}"]) for s in status_codes if agg[f"_pts_{s}"]}
    if agg["_pts__null"]:
        status[None] = int(agg["_pts__null"])
    web = {s: int(agg[f"_webs_{s}"]) for s in status_codes if agg[f"_webs_{s}"]}
    if agg["_webs__null"]:
        web[None] = int(agg["_webs__null"])
    without_service = agg["rows"] - agg["with_service"]
    ctx.metrics.update(partner_live=svc_live, partner_vi_live=vi_live, partner_rows=agg["rows"],
                       partner_without_vi=without_vi,
                       partner_without_service=without_service,
                       partner_key_outside_sector=int(agg["outside_sector"] or 0),
                       partner_primary=agg["primary"], partner_place_matched=agg["place_matched"],
                       partner_place_fallback=agg["place_fallback"], partner_sector_null=agg["sector_null"],
                       partner_vehicle_types_multi=agg["vehicle_multi"],
                       partner_place_multi_section=agg["place_multi_section"],
                       partner_with_hours=agg["with_hours"],
                       partner_with_phone=agg["with_phone"], partner_with_email=agg["with_email"],
                       partner_with_holiday=agg["with_holiday"],
                       partner_with_booking_status=agg["with_booking_status"],
                       partner_with_booking_method=agg["with_booking_method"],
                       partner_with_booking_url=agg["with_booking_url"],
                       partner_with_partner_id=int(agg["with_partner_id"] or 0),
                       partner_source_id_null=int(agg["source_id_null"] or 0),
                       partner_place_status=status,
                       partner_website=web)
    ctx.warn("partner_without_service", without_service)
    ctx.warn("partner_place_multi_section", agg["place_multi_section"])
    cols = {
        "poi_id": uuid_md5(F.col("id"), F.lit(PARTNER)),
        "source_name": F.lit(PARTNER),
        "source_id": F.col("id"),
        "language_code": F.lit("vi"),
        "poi_name": F.col("name"),
        "poi_name_normalized": F.lower(F.col("name")),
        "operating_status": F.col("operation_status"),
        "primary_type": F.col("primary_type"),
        "website_url": F.col("_web.value"),
        "opening_hours_text": F.col("_hours"),
        "phone": F.col("phone"),
        "email": F.col("email"),
        "holiday_exceptions": F.col("_holiday"),
        "booking_status": F.col("booking_status"),
        "booking_method": F.col("booking_method"),
        "booking_url": F.col("booking_url"),
        "partner_id": F.col("partner_id"),
        "business_sector": F.col("business_sector"),
        "business_category_code": F.coalesce(F.col("_pc.business_category_code"), F.col("business_sector")),
        "business_category": F.coalesce(F.col("_pc.business_category"), F.col("_sector_label"), F.col("business_sector")),
        **{c: F.get_json_object("address", f"$.{k}") for c, k in PARTNER_ADDRESS.items()},
    }
    return out.drop("_outside_id").select(*[cols.get(c, F.lit(None)).cast(schema[c].dataType).alias(c) for c in OUT_COLS])

def build(ctx: NodeContext) -> DataFrame:
    ignore_null_fields = str(spark.conf.get("spark.sql.jsonGenerator.ignoreNullFields", "true")).strip().lower()
    ctx.metrics.update(json_ignore_null_fields=ignore_null_fields)
    if ignore_null_fields != "true":
        raise ConfigError(
            f"slv_poi_entity_non_enrich: spark.sql.jsonGenerator.ignoreNullFields={ignore_null_fields!r}, cần 'true'"
        )
    src = ctx.input("poi")
    missing = [c for c in POI_COLS if c not in src.columns]
    if missing:
        raise ConfigError(f"slv_poi_entity_non_enrich: slv_3p_poi thiếu cột {missing}")
    if dict(src.dtypes).get("source_id") != "string":
        raise ConfigError(f"slv_poi_entity_non_enrich: slv_3p_poi.source_id kiểu {dict(src.dtypes).get('source_id')}, cần string")
    if "website_url" not in ctx.input("contact").columns:
        raise ConfigError("slv_poi_entity_non_enrich: slv_3p_poi_contact thiếu cột website_url")
    if "phone" not in ctx.input("contact").columns:
        raise ConfigError("slv_poi_entity_non_enrich: slv_3p_poi_contact thiếu cột phone")
    missing_svc = [c for c in ("phone", "email") + BOOKING_COLS + PARTNER_REF_COLS if c not in ctx.input("svc").columns]
    if missing_svc:
        raise ConfigError(f"slv_poi_entity_non_enrich: slv_pn_business_services thiếu cột {missing_svc}")
    svc_dtypes = dict(ctx.input("svc").dtypes)
    if svc_dtypes.get("id") != "string":
        raise ConfigError(f"slv_poi_entity_non_enrich: slv_pn_business_services.id kiểu {svc_dtypes.get('id')}, cần string")
    if svc_dtypes.get("partner_id") != "string":
        raise ConfigError(
            f"slv_poi_entity_non_enrich: slv_pn_business_services.partner_id kiểu {svc_dtypes.get('partner_id')}, cần string"
        )
    i18n_dtypes = dict(ctx.input("i18n").dtypes)
    if i18n_dtypes.get("business_service_id") != "string":
        raise ConfigError(
            f"slv_poi_entity_non_enrich: slv_pn_business_service_i18ns.business_service_id kiểu "
            f"{i18n_dtypes.get('business_service_id')}, cần string"
        )
    bad_booking_types = {c: svc_dtypes[c] for c in BOOKING_COLS if svc_dtypes.get(c) != "string"}
    if bad_booking_types:
        raise ConfigError(f"slv_poi_entity_non_enrich: slv_pn_business_services kiểu {bad_booking_types}, cần string")
    if "website_urls" not in ctx.input("svc").columns:
        raise ConfigError("slv_poi_entity_non_enrich: slv_pn_business_services thiếu cột website_urls")
    if "periods_json" not in ctx.input("hours").columns:
        raise ConfigError("slv_poi_entity_non_enrich: slv_3p_poi_opening_hours thiếu cột periods_json")
    if "amentities" not in ctx.input("i18n").columns:
        raise ConfigError("slv_poi_entity_non_enrich: slv_pn_business_service_i18ns thiếu cột amentities")
    cat_en, sector_en = _dictionary(ctx)
    SOURCE_AS_GOOGLE = ("sgm",)
    as_google = F.lower(F.trim("source_name")).isin(*SOURCE_AS_GOOGLE)
    g_pre = (cat_en.where((F.col("source_name") == GOOGLE) & (F.col("map_type") == "gg_type"))
             .select(F.lower(F.trim("enum_map_value")).alias("_k"),
                     F.struct(F.col("business_sector_code").alias("business_sector"),
                              F.col("enum_code").alias("business_category_code"),
                              F.col("enum_label").alias("business_category")).alias("_cat"))
             .distinct())
    pn_pre = cat_en.where((F.col("source_name") == PARTNER) & (F.col("map_type") == "enum"))
    pmap_pre = (pn_pre.select(F.col("business_sector_code").alias("business_sector"),
                              F.col("enum_map_value").alias("primary_type"),
                              F.struct(F.col("enum_code").alias("business_category_code"),
                                       F.col("enum_label").alias("business_category")).alias("_pc"))
                .distinct())
    contact_pre = ctx.input("contact").where(F.col("poi_id").isNotNull()).select("poi_id")
    vi_pre = _live(ctx.input("i18n")).where(F.col("locale") == "vi").select(F.col("business_service_id").alias("id"))
    svc_pre = _live(ctx.input("svc")).select("id")
    vi_ids_pre = F.broadcast(vi_pre.where(F.col("id").isNotNull()).distinct().withColumn("_has_vi", F.lit(1)))
    pre_union = (
        cat_en.agg(F.lit("cat_en").alias("k"), F.count(F.lit(1)).cast("bigint").alias("a"), F.lit(0).cast("bigint").alias("b"))
        .unionByName(
            g_pre.groupBy("_k").count().agg(
                F.lit("g_stats").alias("k"),
                F.coalesce(F.sum("count"), F.lit(0)).cast("bigint").alias("a"),
                F.coalesce(F.sum(F.when(F.col("count") > 1, 1).otherwise(0)), F.lit(0)).cast("bigint").alias("b"),
            )
        )
        .unionByName(
            src.agg(
                F.lit("src_stats").alias("k"),
                F.count(F.lit(1)).cast("bigint").alias("a"),
                F.coalesce(F.sum(F.when(as_google, 1).otherwise(0)), F.lit(0)).cast("bigint").alias("b"),
            )
        )
        .unionByName(
            contact_pre.groupBy("poi_id").count().where("count > 1").agg(
                F.lit("dup_contact").alias("k"),
                F.count(F.lit(1)).cast("bigint").alias("a"),
                F.lit(0).cast("bigint").alias("b"),
            )
        )
        .unionByName(
            pmap_pre.groupBy("business_sector", "primary_type").count().where("count > 1").agg(
                F.lit("pmap_dup").alias("k"),
                F.count(F.lit(1)).cast("bigint").alias("a"),
                F.lit(0).cast("bigint").alias("b"),
            )
        )
        .unionByName(
            vi_pre.agg(
                F.lit("vi_live").alias("k"),
                F.count(F.lit(1)).cast("bigint").alias("a"),
                F.lit(0).cast("bigint").alias("b"),
            )
        )
        .unionByName(
            svc_pre.join(vi_ids_pre, "id", "left").agg(
                F.lit("svc_stats").alias("k"),
                F.count(F.lit(1)).cast("bigint").alias("a"),
                F.coalesce(F.sum(F.when(F.col("_has_vi").isNull(), 1).otherwise(0)), F.lit(0)).cast("bigint").alias("b"),
            )
        )
    )
    pre_stats = {r["k"]: (int(r["a"] or 0), int(r["b"] or 0)) for r in pre_union.collect()}
    ctx.metrics.update(dict_category_en_rows=pre_stats["cat_en"][0])
    total, sgm_rows = pre_stats["src_stats"]
    ctx.metrics.update(sgm_as_google_rows=sgm_rows)
    src = src.withColumn("source_name", F.when(as_google, F.lit(GOOGLE)).otherwise(F.col("source_name")))
    google = _google(ctx, src.where(F.lower(F.trim("source_name")) == GOOGLE).select(*POI_COLS), cat_en, sector_en, pre_stats=pre_stats)
    ctx.metrics.update(non_google_rows=total - ctx.metrics["google_rows"])
    if total and not ctx.metrics["google_rows"]:
        raise QualityGateError("slv_poi_entity_non_enrich: slv_3p_poi không có dòng google")
    return google.unionByName(_partner(ctx, cat_en, sector_en, google.schema, pre_stats=pre_stats))

SPEC = NodeSpec(
    trg_tbl="slv_poi_entity_non_enrich",
    inputs={"poi": "slv_3p_poi", "address": "slv_3p_poi_address", "contact": "slv_3p_poi_contact",
            "dict": "slv_ref_dictionary_amenities", "svc": "slv_pn_business_services",
            "i18n": "slv_pn_business_service_i18ns", "hours": "slv_3p_poi_opening_hours"},
    pk=("poi_id",),
    build=build,
    required_inputs=("poi", "address", "contact", "dict", "svc", "i18n"),
    block_checks=(("opening_hours_other_source", "coalesce(lower(trim(source_name)), '') NOT IN ('google', 'partner') "
                  "AND opening_hours_text IS NOT NULL"),
                  ("phone_email_holiday_other_source", "coalesce(lower(trim(source_name)), '') NOT IN ('google', 'partner') "
                   "AND coalesce(phone, email, holiday_exceptions) IS NOT NULL"),
                  ("category_code_without_label", "business_category_code IS NOT NULL AND business_category IS NULL"),
                  ("booking_other_source", "coalesce(lower(trim(source_name)), '') <> 'partner' "
                   "AND coalesce(booking_status, booking_method, booking_url) IS NOT NULL"),
                  ("booking_toast_sentinel", "booking_status = '__debezium_unavailable_value' "
                   "OR booking_method = '__debezium_unavailable_value' "
                   "OR booking_url = '__debezium_unavailable_value'"),
                  ("source_id_null", "coalesce(lower(trim(source_name)), '') IN ('google', 'partner') "
                   "AND (source_id IS NULL OR trim(source_id) = '')"),
                  ("partner_id_other_source", "coalesce(lower(trim(source_name)), '') <> 'partner' "
                   "AND partner_id IS NOT NULL"),
                  ("partner_id_toast_sentinel", "partner_id = '__debezium_unavailable_value'"),),
    unique_checks=(("partner_source_id_unique", ("source_id",), "source_name = 'partner'"),),
    warn_checks=(("types_json_unparsed",
                  "types_json IS NOT NULL AND from_json(types_json, 'array<string>') IS NULL"),
                 ("place_type_fallback", "business_category_code <=> business_sector"),
                 ("partner_opening_hours_null", "lower(trim(source_name)) = 'partner' AND opening_hours_text IS NULL"),
                 ("partner_partner_id_null",
                  "lower(trim(source_name)) = 'partner' AND (partner_id IS NULL OR trim(partner_id) = '')")),
    write_mode="MERGE",
)

# %% cell id=b1entityres
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=b1entityexit
notebookutils.notebook.exit(finish_node(RES))
