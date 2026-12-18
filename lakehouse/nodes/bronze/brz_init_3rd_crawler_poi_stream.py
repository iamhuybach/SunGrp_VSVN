FABRIC_NOTEBOOK_NAME = "NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM"
FABRIC_NOTEBOOK_KIND = "bronze"

# %% parameters id=brzinitparam
p_mode = "DRY_RUN"
p_ensure_ref_exclude = "false"
p_src_ws = "sgr_visitvn_dev"
p_prod_ws = "sgr_visitvn_prd_batch"
p_trg_ws = "sgr_visitvn_dev"
p_bronze_lh = "lh_vv_bronze"
p_silver_lh = "lh_vv_silver"
p_schema = "dbo"
p_src_tbl = "brz_3rd_crawler_poi_stream"
p_prod_tbl = "poi_raw_event"
p_trg_tbl = "brz_init_3rd_crawler_poi_stream"
p_source_name = "sgm"
p_crawled_after = "2026-12-10 00:00:00"

# %% cell id=brzinitpure
from datetime import datetime, timezone
import hashlib
import json
import re
import uuid
from typing import Any

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
HEX40_SUFFIX_RE = re.compile(r"_([0-9a-fA-F]{40})(?:\.[A-Za-z0-9]+)?$")
COST_UNIT_RE = re.compile(r"(?:\b|(?<=\d))(?:million|triệu|trieu|tr|k|nghìn|nghin)\b|만|천", re.IGNORECASE)
FIRST_NUM_RE = re.compile(r"\d[\d.,]*")
EN_MONTH_MAP: dict[str, int] = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
EN_MONTH_RE = re.compile(
    r"\b(" + "|".join(sorted(EN_MONTH_MAP.keys(), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

ALLOWED_STAGING_TARGETS: frozenset[tuple[str, str, str, str]] = frozenset(
    {("sgr_visitvn_dev", "lh_vv_bronze", "dbo", "brz_init_3rd_crawler_poi_stream")}
)
ALLOWED_REF_TARGETS: frozenset[tuple[str, str, str, str]] = frozenset(
    {("sgr_visitvn_dev", "lh_vv_silver", "dbo", "ref_poi_exclude_type")}
)
FORBIDDEN_GENERIC_TYPES: frozenset[str] = frozenset({"establishment", "point_of_interest"})

EXCLUDE_TYPES: tuple[str, ...] = (
    "accounting",
    "barber_shop",
    "bicycle_store",
    "body_piercing_shop",
    "car_dealer",
    "car_repair",
    "cell_phone_store",
    "dentist",
    "doctor",
    "electronics_store",
    "fitness_center",
    "funeral_home",
    "furniture_store",
    "gym",
    "hair_removal_service",
    "hardware_store",
    "home_improvement_store",
    "insurance_agency",
    "karaoke",
    "lawyer",
    "moving_company",
    "pilates_studio",
    "real_estate_agency",
    "recreation_center",
    "sporting_goods_store",
    "sports_club",
    "storage",
    "tattoo_parlor",
    "veterinary_care",
    "yoga_studio",
)

TARGET_OUTER_COLUMNS: tuple[str, ...] = (
    "event_id",
    "source_name",
    "source_id",
    "crawled_at",
    "ingested_date",
    "normalized_payload",
    "raw_payload",
    "language_code",
)

REQUIRED_PAYLOAD_KEYS: tuple[str, ...] = (
    "poi_id",
    "source",
    "source_id",
    "language_code",
    "country_code",
    "poi_name",
    "poi_name_normalized",
    "operating_status",
    "business_sector",
    "business_category",
    "created_at",
    "types",
    "subcategory_tags",
    "price_level",
    "poi_price",
    "poi_address",
    "poi_contact",
    "poi_rating",
    "poi_opening_hours",
    "poi_content",
    "poi_media",
    "poi_review",
    "poi_amenity",
    "poi_amenity_schema",
    "facilities",
    "extra_info",
    "slug",
    "slug_history",
    "partner_id",
    "accommodation_type",
    "awards",
    "policies",
    "star_rating",
)

EXT_ATTRIBUTES_KEYS: tuple[str, ...] = (
    "accessibility_wheelchairAccessibleEntrance",
    "accessibility_wheelchairAccessibleParking",
    "accessibility_wheelchairAccessibleRestroom",
    "accessibility_wheelchairAccessibleSeating",
    "allowsDogs",
    "businessStatus",
    "curbsidePickup",
    "delivery",
    "dineIn",
    "editorial_summary",
    "gm_directions_uri",
    "gm_photos_uri",
    "gm_place_uri",
    "gm_reviews_uri",
    "gm_write_review_uri",
    "goodForChildren",
    "goodForGroups",
    "goodForWatchingSports",
    "googleMapsUri",
    "google_types",
    "google_types_count",
    "internationalPhoneNumber",
    "liveMusic",
    "menuForChildren",
    "nationalPhoneNumber",
    "open_now",
    "outdoorSeating",
    "parking_freeGarageParking",
    "parking_freeParkingLot",
    "parking_freeStreetParking",
    "parking_paidGarageParking",
    "parking_paidParkingLot",
    "parking_paidStreetParking",
    "parking_valetParking",
    "payment_acceptsCashOnly",
    "payment_acceptsCreditCards",
    "payment_acceptsDebitCards",
    "payment_acceptsNfc",
    "photos_count",
    "primaryType",
    "primary_type_display",
    "pureServiceAreaBusiness",
    "regular_open_now",
    "reservable",
    "restroom",
    "reviews_count",
    "routing_summaries_count",
    "servesBeer",
    "servesBreakfast",
    "servesBrunch",
    "servesCocktails",
    "servesCoffee",
    "servesDessert",
    "servesDinner",
    "servesLunch",
    "servesVegetarianFood",
    "servesWine",
    "short_formatted_address",
    "takeout",
    "utc_offset_minutes",
    "websiteUri",
    "weekday_descriptions",
)

PRICE_LEVEL_MAP: dict[str, int] = {
    "PRICE_LEVEL_FREE": 0,
    "PRICE_LEVEL_INEXPENSIVE": 1,
    "PRICE_LEVEL_MODERATE": 2,
    "PRICE_LEVEL_EXPENSIVE": 3,
    "PRICE_LEVEL_VERY_EXPENSIVE": 4,
}

OPERATING_STATUS_MAP: dict[str, str] = {
    "OPERATIONAL": "operational",
    "CLOSED_TEMPORARILY": "closed_temporarily",
}

TOP_LEVEL_BOOL_FLAGS: tuple[str, ...] = (
    "allowsDogs",
    "curbsidePickup",
    "delivery",
    "dineIn",
    "goodForChildren",
    "goodForGroups",
    "goodForWatchingSports",
    "liveMusic",
    "menuForChildren",
    "outdoorSeating",
    "pureServiceAreaBusiness",
    "reservable",
    "restroom",
    "servesBeer",
    "servesBreakfast",
    "servesBrunch",
    "servesCocktails",
    "servesCoffee",
    "servesDessert",
    "servesDinner",
    "servesLunch",
    "servesVegetarianFood",
    "servesWine",
    "takeout",
)

SERVES_MEALS_FLAGS: tuple[str, ...] = (
    "servesBreakfast",
    "servesBrunch",
    "servesLunch",
    "servesDinner",
)

OPTION_GROUP_KEYS: dict[str, tuple[str, ...]] = {
    "accessibilityOptions": (
        "wheelchairAccessibleEntrance",
        "wheelchairAccessibleParking",
        "wheelchairAccessibleRestroom",
        "wheelchairAccessibleSeating",
    ),
    "parkingOptions": (
        "freeGarageParking",
        "freeParkingLot",
        "freeStreetParking",
        "paidGarageParking",
        "paidParkingLot",
        "paidStreetParking",
        "valetParking",
    ),
    "paymentOptions": (
        "acceptsCashOnly",
        "acceptsCreditCards",
        "acceptsDebitCards",
        "acceptsNfc",
    ),
}

EXTRA_INFO_KEYS: tuple[str, ...] = (
    "bestTime",
    "cancellationPolicy",
    "confidence",
    "costConfidence",
    "costMethod",
    "costVnd",
    "description",
    "district",
    "enrichedAt",
    "enrichmentId",
    "experiences",
    "lang",
    "localTipsOrNeighborhood",
    "modelName",
    "needsManualReview",
    "poiName",
    "reasoningShort",
    "refBusinessSector",
    "refType",
    "reviewSummary",
    "reviews",
    "shortAddress",
    "sourceId",
    "story",
    "timeToSpend",
    "timeToSpendMinutes",
    "uspHighlights",
)

AMENITY_SCHEMA_ROOT_BY_SECTOR: dict[str, str] = {
    "shopping_n_retail": "store_profile",
    "spa_n_wellness": "center_profile",
}


def to_bool(val: Any) -> bool:
    return str(val or "").strip().lower() in {"true", "1", "yes", "y"}


def validate_identifier(name: str, label: str) -> str:
    val = str(name or "").strip()
    if not IDENT_RE.fullmatch(val):
        raise ValueError(f"Invalid identifier for {label}: {name!r}")
    return val


def quote_fq(*parts: str) -> str:
    return ".".join(f"`{validate_identifier(p, f'part_{i}')}`" for i, p in enumerate(parts))


def validate_crawled_after(crawled_after: str) -> str:
    val = str(crawled_after or "").strip()
    if not val:
        raise ValueError("p_crawled_after cannot be blank")
    iso_candidate = val.replace(" ", "T")
    if iso_candidate.endswith("Z"):
        iso_candidate = iso_candidate[:-1] + "+00:00"
    try:
        datetime.fromisoformat(iso_candidate)
    except ValueError as exc:
        raise ValueError(f"p_crawled_after is not a valid timestamp: {crawled_after!r}") from exc
    return val


def format_run_timestamps(dt: datetime | None = None) -> tuple[str, str]:
    now_utc = datetime.now(timezone.utc) if dt is None else (dt.astimezone(timezone.utc) if dt.tzinfo else dt)
    return now_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ"), now_utc.strftime("%Y-%m-%d")


def validate_init_params(
    mode: str,
    ensure_ref_exclude: str,
    src_ws: str,
    prod_ws: str,
    trg_ws: str,
    bronze_lh: str,
    silver_lh: str,
    schema: str,
    src_tbl: str,
    prod_tbl: str,
    trg_tbl: str,
) -> dict[str, Any]:
    norm_mode = str(mode or "").strip().upper()
    if norm_mode not in {"DRY_RUN", "RUN"}:
        raise ValueError(f"p_mode must be DRY_RUN or RUN, got {mode!r}")
    ensure_flag = to_bool(ensure_ref_exclude)
    s_ws = validate_identifier(src_ws, "p_src_ws")
    p_ws = validate_identifier(prod_ws, "p_prod_ws")
    t_ws = validate_identifier(trg_ws, "p_trg_ws")
    b_lh = validate_identifier(bronze_lh, "p_bronze_lh")
    sv_lh = validate_identifier(silver_lh, "p_silver_lh")
    sch = validate_identifier(schema, "p_schema")
    s_tbl = validate_identifier(src_tbl, "p_src_tbl")
    p_tbl = validate_identifier(prod_tbl, "p_prod_tbl")
    t_tbl = validate_identifier(trg_tbl, "p_trg_tbl")
    staging_key = (t_ws, b_lh, sch, t_tbl)
    if staging_key not in ALLOWED_STAGING_TARGETS:
        raise ValueError(f"Target {staging_key} is outside ALLOWED_STAGING_TARGETS")
    ref_key = (t_ws, sv_lh, sch, "ref_poi_exclude_type")
    if ref_key not in ALLOWED_REF_TARGETS:
        raise ValueError(f"Ref target {ref_key} is outside ALLOWED_REF_TARGETS")
    return {
        "mode": norm_mode,
        "ensure_ref_exclude": ensure_flag,
        "src_fq": quote_fq(s_ws, b_lh, sch, s_tbl),
        "prod_fq": quote_fq(p_ws, b_lh, sch, p_tbl),
        "trg_fq": quote_fq(*staging_key),
        "ref_exclude_fq": quote_fq(*ref_key),
        "entity_fq": quote_fq(s_ws, sv_lh, sch, "slv_poi_entity_non_enrich"),
        "dest_fq": quote_fq(s_ws, sv_lh, sch, "slv_enr_poi_destination"),
        "info_fq": quote_fq(s_ws, sv_lh, sch, "slv_enr_poi_info_multi_lang"),
        "dict_fq": quote_fq(s_ws, sv_lh, sch, "slv_ref_dictionary_amenities"),
    }


def java_uuid_v3(text: str) -> str:
    raw = bytearray(hashlib.md5(text.encode("utf-8")).digest())
    raw[6] = (raw[6] & 0x0F) | 0x30
    raw[8] = (raw[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(raw)))


def md5_uuid_format(text: str) -> str:
    return str(uuid.UUID(hashlib.md5(text.encode("utf-8")).hexdigest()))


def silver_poi_id_of(source_id: str) -> str:
    return md5_uuid_format(f"google{source_id}")


def extract_text(val: Any) -> str | None:
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        if s.startswith("{"):
            try:
                parsed = json.loads(s)
            except Exception:
                return s
            if isinstance(parsed, dict):
                inner = parsed.get("text")
                if isinstance(inner, str):
                    inner_s = inner.strip()
                    return inner_s if inner_s else None
                return None
        return s
    if isinstance(val, dict):
        inner = val.get("text")
        if isinstance(inner, str):
            s = inner.strip()
            return s if s else None
    return None


def _nonblank_str(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def classify_exclusion(
    primary_type: Any,
    types_list: Any,
    exclude_set: frozenset[str] | set[str],
) -> tuple[str, list[str]]:
    pt = str(primary_type).strip().lower() if isinstance(primary_type, str) and primary_type.strip() else None
    pt_hit = pt is not None and pt in exclude_set
    t_hits: list[str] = []
    if isinstance(types_list, list):
        for item in types_list:
            if isinstance(item, str):
                norm = item.strip().lower()
                if norm and norm in exclude_set and norm not in t_hits:
                    t_hits.append(norm)
    matched = sorted(set(([pt] if pt_hit and pt else []) + t_hits))
    if pt_hit and t_hits:
        return "both", matched
    if pt_hit:
        return "primary_only", matched
    if t_hits:
        return "types_only", matched
    return "none", []


def is_excluded_poi(
    primary_type: Any,
    types_list: Any,
    exclude_set: frozenset[str] | set[str],
) -> bool:
    kind, _ = classify_exclusion(primary_type, types_list, exclude_set)
    return kind != "none"


def map_operating_status(business_status: Any) -> str:
    key = str(business_status or "").strip().upper()
    if key not in OPERATING_STATUS_MAP:
        raise ValueError(f"Unsupported businessStatus: {business_status!r}")
    return OPERATING_STATUS_MAP[key]


def _address_component(components: Any, target_types: tuple[str, ...], field_name: str = "longText") -> str | None:
    if not isinstance(components, list):
        return None
    for comp in components:
        if not isinstance(comp, dict):
            continue
        ctypes = comp.get("types") or []
        if any(t in ctypes for t in target_types):
            val = _nonblank_str(comp.get(field_name))
            if val is not None:
                return val
    return None


def _join_nonblank(parts: list[str | None]) -> str | None:
    clean = [p for p in parts if p is not None and p != ""]
    return ", ".join(clean) if clean else None


def build_destination_extra_infos(dest_row: dict[str, Any] | None) -> list[dict[str, Any]] | None:
    if not dest_row:
        return None
    raw = dest_row.get("destination")
    if isinstance(raw, str):
        raw = raw.strip()
        if not raw:
            return None
        parsed = json.loads(raw)
    else:
        parsed = raw
    if not parsed or not isinstance(parsed, list):
        return None
    out: list[dict[str, Any]] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        strapi_val = item.get("strapi_document_id")
        out.append(
            {
                "destinationId": _nonblank_str(item.get("id")),
                "kind": _nonblank_str(item.get("kind")),
                "level": _nonblank_str(item.get("level")),
                "name": _nonblank_str(item.get("name")),
                "status": _nonblank_str(item.get("status")),
                "strapiDestinationIds": _nonblank_str(strapi_val),
            }
        )
    return out if out else None


def build_poi_address(src: dict[str, Any], dest_row: dict[str, Any] | None) -> dict[str, Any]:
    comps = src.get("addressComponents")
    scraper = src.get("x_scraper") if isinstance(src.get("x_scraper"), dict) else {}
    c_addr = scraper.get("complete_address") if isinstance(scraper.get("complete_address"), dict) else {}
    dest = dest_row or {}

    full_address = _nonblank_str(src.get("formattedAddress"))
    house_number = _address_component(comps, ("street_number",), "longText")
    street = _address_component(comps, ("route",), "longText")
    if street is None:
        raw_st = _nonblank_str(c_addr.get("street"))
        if raw_st is not None:
            street = _nonblank_str(raw_st.split(",", 1)[0])

    ward = (
        _nonblank_str(dest.get("ward"))
        or _address_component(comps, ("sublocality_level_1", "administrative_area_level_3"), "longText")
        or _nonblank_str(c_addr.get("borough"))
    )
    district = (
        _nonblank_str(dest.get("old_district_with_type"))
        or _nonblank_str(dest.get("old_district"))
        or _nonblank_str(dest.get("district_with_type"))
        or _nonblank_str(dest.get("district"))
        or _address_component(comps, ("administrative_area_level_2",), "longText")
    )
    city = (
        _nonblank_str(dest.get("city"))
        or _address_component(comps, ("administrative_area_level_1",), "longText")
        or _nonblank_str(c_addr.get("city"))
    )
    state_province = city
    country_code = (
        _nonblank_str(dest.get("country_code"))
        or _address_component(comps, ("country",), "shortText")
        or _nonblank_str(c_addr.get("country"))
        or "VN"
    )
    country = _address_component(comps, ("country",), "longText")
    if country is None and country_code == "VN":
        country = "Vietnam"
    postal_code = (
        _nonblank_str(dest.get("postal_code"))
        or _address_component(comps, ("postal_code",), "longText")
        or _nonblank_str(c_addr.get("postal_code"))
    )

    loc = src.get("location") if isinstance(src.get("location"), dict) else {}
    lat = loc.get("latitude") if loc.get("latitude") is not None else dest.get("lat")
    lng = loc.get("longitude") if loc.get("longitude") is not None else dest.get("lng")
    plus_obj = src.get("plusCode") if isinstance(src.get("plusCode"), dict) else {}
    plus_code = _nonblank_str(plus_obj.get("globalCode"))
    utc_offset = src.get("utcOffsetMinutes")
    timezone = "Asia/Ho_Chi_Minh" if utc_offset == 420 else None

    short_address = _join_nonblank([house_number, street]) or _nonblank_str(src.get("shortFormattedAddress"))
    old_admin_tail = _join_nonblank(
        [
            _nonblank_str(dest.get("old_ward_with_type")),
            _nonblank_str(dest.get("old_district_with_type")),
            _nonblank_str(dest.get("old_city_with_type")),
        ]
    ) or _nonblank_str(dest.get("old_formatted_address"))
    address_line1 = _join_nonblank([house_number, street, old_admin_tail]) or full_address
    address_line2 = _join_nonblank([house_number, street, ward, city]) or full_address
    address_viet_map = _nonblank_str(dest.get("formatted_address")) or _nonblank_str(
        dest.get("old_formatted_address")
    )
    dest_extra = build_destination_extra_infos(dest_row)

    out: dict[str, Any] = {
        "full_address": full_address,
        "house_number": house_number,
        "street": street,
        "ward": ward,
        "district": district,
        "city": city,
        "country": country,
        "country_code": country_code,
        "postal_code": postal_code,
        "lat": lat,
        "lng": lng,
        "plus_code": plus_code,
        "timezone": timezone,
        "address_line1": address_line1,
        "address_line2": address_line2,
        "state_province": state_province,
        "short_address": short_address,
        "address_google": full_address,
        "address_viet_map": address_viet_map,
        "vietmap_status": None,
        "vietmap_message": None,
    }
    if dest_extra is not None:
        out["destination_extra_infos"] = dest_extra
    return out


def build_poi_contact(src: dict[str, Any]) -> dict[str, Any]:
    return {
        "phone": _nonblank_str(src.get("nationalPhoneNumber")),
        "phone_raw": _nonblank_str(src.get("internationalPhoneNumber")),
        "website_url": _nonblank_str(src.get("websiteUri")),
        "google_maps_url": _nonblank_str(src.get("googleMapsUri")),
        "social_links": None,
        "delivery_links": None,
        "booking_links": None,
    }


def _to_int_or_none(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(val)
    s = str(val).strip()
    if not s:
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def build_poi_price(src: dict[str, Any]) -> tuple[int | None, dict[str, Any] | None]:
    raw_level = _nonblank_str(src.get("priceLevel"))
    price_level = PRICE_LEVEL_MAP.get(raw_level) if raw_level else None
    pr = src.get("priceRange") if isinstance(src.get("priceRange"), dict) else None
    if price_level is None and not pr:
        return None, None
    start = pr.get("startPrice") if pr and isinstance(pr.get("startPrice"), dict) else {}
    end = pr.get("endPrice") if pr and isinstance(pr.get("endPrice"), dict) else {}
    currency = _nonblank_str(start.get("currencyCode")) or _nonblank_str(end.get("currencyCode"))
    return price_level, {
        "currency": currency,
        "price_level": price_level,
        "price_min": _to_int_or_none(start.get("units")),
        "price_max": _to_int_or_none(end.get("units")),
    }


def build_poi_rating(src: dict[str, Any]) -> dict[str, Any]:
    return {
        "rating_overall": src.get("rating"),
        "rating_count": _to_int_or_none(src.get("userRatingCount")),
        "rating_breakdown": None,
        "sub_ratings": None,
    }


def build_poi_opening_hours(src: dict[str, Any]) -> dict[str, Any] | None:
    reg_sec = src.get("regularSecondaryOpeningHours")
    cur_sec = src.get("currentSecondaryOpeningHours")
    if (isinstance(reg_sec, list) and len(reg_sec) > 0) or (isinstance(cur_sec, list) and len(cur_sec) > 0):
        raise ValueError("Non-empty secondary opening hours encountered (I16)")
    reg = src.get("regularOpeningHours") if isinstance(src.get("regularOpeningHours"), dict) else None
    cur = src.get("currentOpeningHours") if isinstance(src.get("currentOpeningHours"), dict) else None
    if reg is None and cur is None:
        return None

    hours_src = reg or cur or {}
    periods_out: list[dict[str, Any]] = []
    for p in hours_src.get("periods") or []:
        if not isinstance(p, dict):
            continue
        op = p.get("open") if isinstance(p.get("open"), dict) else {}
        cl = p.get("close") if isinstance(p.get("close"), dict) else None
        periods_out.append(
            {
                "day_of_week": op.get("day"),
                "open_hour": op.get("hour"),
                "open_minute": op.get("minute"),
                "close_day": cl.get("day") if cl else None,
                "close_hour": cl.get("hour") if cl else None,
                "close_minute": cl.get("minute") if cl else None,
            }
        )

    is_24_7 = (
        len(periods_out) == 1
        and periods_out[0]["day_of_week"] == 0
        and periods_out[0]["open_hour"] == 0
        and periods_out[0]["open_minute"] == 0
        and periods_out[0]["close_day"] is None
    )
    open_now = None
    if cur is not None and cur.get("openNow") is not None:
        open_now = bool(cur.get("openNow"))
    elif reg is not None and reg.get("openNow") is not None:
        open_now = bool(reg.get("openNow"))

    weekdays = None
    if reg and isinstance(reg.get("weekdayDescriptions"), list):
        weekdays = list(reg["weekdayDescriptions"])
    elif cur and isinstance(cur.get("weekdayDescriptions"), list):
        weekdays = list(cur["weekdayDescriptions"])
    else:
        weekdays = []

    return {
        "open_now": open_now,
        "is_24_7": is_24_7,
        "is_temporarily_closed": str(src.get("businessStatus") or "").strip().upper() == "CLOSED_TEMPORARILY",
        "periods": periods_out,
        "weekday_text": weekdays,
    }


def build_poi_content(src: dict[str, Any], language_code: str) -> None:
    return None


def collect_loss_counters(
    src_payload_json: str,
    info_map: dict[str, dict[str, Any]] | None,
) -> dict[str, int]:
    src = json.loads(src_payload_json)
    unparsed_time = 0
    unparsed_cost = 0
    missing_vi = 1 if (not info_map or "vi" not in info_map) else 0
    missing_en = 1 if (not info_map or "en" not in info_map) else 0
    missing_ko = 1 if (not info_map or "ko" not in info_map) else 0
    if info_map:
        for lg in ("vi", "en", "ko"):
            row = info_map.get(lg)
            if not isinstance(row, dict):
                continue
            raw_time = row.get("time_to_spend")
            if extract_text(raw_time) is not None and parse_time_to_spend_minutes(raw_time) is None:
                unparsed_time += 1
            raw_cost = row.get("cost")
            if extract_text(raw_cost) is not None and parse_cost_vnd(raw_cost) is None:
                unparsed_cost += 1
    media_sha1_fallback = 0
    photos = src.get("photos")
    if isinstance(photos, list):
        for ph in photos:
            if not isinstance(ph, dict):
                continue
            burl = _nonblank_str(ph.get("blob_url"))
            if not (burl and HEX40_SUFFIX_RE.search(burl)):
                media_sha1_fallback += 1
    return {
        "unparsed_time_cnt": unparsed_time,
        "unparsed_cost_cnt": unparsed_cost,
        "missing_vi": missing_vi,
        "missing_en": missing_en,
        "missing_ko": missing_ko,
        "media_sha1_fallback_cnt": media_sha1_fallback,
    }


def extract_media_id(blob_url: str | None, photo_api_uri: str | None) -> str:
    if blob_url:
        m = HEX40_SUFFIX_RE.search(blob_url)
        if m:
            return m.group(1).lower()
    base = photo_api_uri or blob_url or ""
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def build_poi_media(src: dict[str, Any]) -> list[dict[str, Any]]:
    photos = src.get("photos")
    if not isinstance(photos, list):
        return []
    out: list[dict[str, Any]] = []
    for idx, ph in enumerate(photos):
        if not isinstance(ph, dict):
            continue
        photo_api_uri = _nonblank_str(ph.get("name"))
        blob_url = _nonblank_str(ph.get("blob_url"))
        attrs = ph.get("authorAttributions")
        photographer = ""
        if isinstance(attrs, list) and attrs and isinstance(attrs[0], dict):
            photographer = _nonblank_str(attrs[0].get("displayName")) or ""
        out.append(
            {
                "media_id": extract_media_id(blob_url, photo_api_uri),
                "photo_api_uri": photo_api_uri,
                "original_url": photo_api_uri,
                "thumbnail_url": None,
                "blob_url": blob_url,
                "media_type": "photo",
                "category": "exterior",
                "is_blessed": idx == 0,
                "display_order": idx + 1,
                "photographer": photographer,
                "width_px": _to_int_or_none(ph.get("widthPx")),
                "height_px": _to_int_or_none(ph.get("heightPx")),
                "file_size_bytes": None,
                "caption": None,
                "license": "google_maps",
                "processing_status": "active" if blob_url else "skipped",
            }
        )
    return out


def build_poi_review(src: dict[str, Any]) -> list[dict[str, Any]]:
    reviews = src.get("reviews")
    if not isinstance(reviews, list):
        return []
    out: list[dict[str, Any]] = []
    for rv in reviews:
        if not isinstance(rv, dict):
            continue
        author = rv.get("authorAttribution") if isinstance(rv.get("authorAttribution"), dict) else {}
        txt = extract_text(rv.get("text")) or extract_text(rv.get("originalText")) or ""
        out.append(
            {
                "author_name": _nonblank_str(author.get("displayName")) or "",
                "rating": _to_int_or_none(rv.get("rating")),
                "text": txt,
                "time": _nonblank_str(rv.get("publishTime")),
                "source": "google",
            }
        )
    return out


def _bool_str(val: Any) -> str | None:
    if isinstance(val, bool):
        return "true" if val else "false"
    return None


def build_ext_attributes(src: dict[str, Any]) -> dict[str, str]:
    raw: dict[str, str] = {}

    for flag in TOP_LEVEL_BOOL_FLAGS:
        b = _bool_str(src.get(flag))
        if b is not None:
            raw[flag] = b

    acc = src.get("accessibilityOptions") if isinstance(src.get("accessibilityOptions"), dict) else {}
    for k in OPTION_GROUP_KEYS["accessibilityOptions"]:
        b = _bool_str(acc.get(k))
        if b is not None:
            raw[f"accessibility_{k}"] = b

    park = src.get("parkingOptions") if isinstance(src.get("parkingOptions"), dict) else {}
    for k in OPTION_GROUP_KEYS["parkingOptions"]:
        b = _bool_str(park.get(k))
        if b is not None:
            raw[f"parking_{k}"] = b

    pay = src.get("paymentOptions") if isinstance(src.get("paymentOptions"), dict) else {}
    for k in OPTION_GROUP_KEYS["paymentOptions"]:
        b = _bool_str(pay.get(k))
        if b is not None:
            raw[f"payment_{k}"] = b

    links = src.get("googleMapsLinks") if isinstance(src.get("googleMapsLinks"), dict) else {}
    link_map = {
        "gm_directions_uri": links.get("directionsUri"),
        "gm_photos_uri": links.get("photosUri"),
        "gm_place_uri": links.get("placeUri"),
        "gm_reviews_uri": links.get("reviewsUri"),
        "gm_write_review_uri": links.get("writeAReviewUri"),
    }
    for k, v in link_map.items():
        s = _nonblank_str(v)
        if s is not None:
            raw[k] = s

    reg = src.get("regularOpeningHours") if isinstance(src.get("regularOpeningHours"), dict) else {}
    cur = src.get("currentOpeningHours") if isinstance(src.get("currentOpeningHours"), dict) else {}
    open_now_b = _bool_str(cur.get("openNow")) if cur.get("openNow") is not None else _bool_str(reg.get("openNow"))
    if open_now_b is not None:
        raw["open_now"] = open_now_b
    reg_open_b = _bool_str(reg.get("openNow"))
    if reg_open_b is not None:
        raw["regular_open_now"] = reg_open_b
    wds = reg.get("weekdayDescriptions") if isinstance(reg.get("weekdayDescriptions"), list) else cur.get("weekdayDescriptions")
    if isinstance(wds, list) and wds:
        raw["weekday_descriptions"] = "|".join(str(x) for x in wds)

    types_val = [str(t) for t in (src.get("types") or []) if t is not None]
    raw["google_types"] = ",".join(types_val)
    raw["google_types_count"] = str(len(types_val))
    raw["photos_count"] = str(len(src.get("photos") or []))
    raw["reviews_count"] = str(len(src.get("reviews") or []))
    raw["routing_summaries_count"] = str(len(src.get("routingSummaries") or []))

    scalar_map = {
        "businessStatus": _nonblank_str(src.get("businessStatus")),
        "editorial_summary": extract_text(src.get("editorialSummary")),
        "googleMapsUri": _nonblank_str(src.get("googleMapsUri")),
        "internationalPhoneNumber": _nonblank_str(src.get("internationalPhoneNumber")),
        "nationalPhoneNumber": _nonblank_str(src.get("nationalPhoneNumber")),
        "primaryType": _nonblank_str(src.get("primaryType")),
        "primary_type_display": extract_text(src.get("primaryTypeDisplayName")),
        "short_formatted_address": _nonblank_str(src.get("shortFormattedAddress")),
        "websiteUri": _nonblank_str(src.get("websiteUri")),
    }
    if src.get("utcOffsetMinutes") is not None:
        scalar_map["utc_offset_minutes"] = str(int(src["utcOffsetMinutes"]))
    for k, v in scalar_map.items():
        if v is not None:
            raw[k] = v

    return {k: raw[k] for k in EXT_ATTRIBUTES_KEYS if k in raw}


def _tag_array_field(required: str, enums: list[str]) -> dict[str, Any]:
    return {
        "type": "array",
        "required": required,
        "item_type": "tag",
        "multiple_lang": True,
        "enum": sorted(set(enums)),
    }


def _cat_string_field(category: str | None) -> dict[str, Any]:
    return {
        "type": "string",
        "required": "required",
        "multiple_lang": True,
        "enum": [category] if category else [],
    }


def build_facilities_and_amenity_schema(
    src: dict[str, Any],
    sector: str,
    category: str | None,
    dict_rules: dict[str, dict[str, dict[str, list[tuple[str, str]]]]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    norm_sec = (sector or "other").strip().lower() or "other"
    true_flags: set[str] = {k for k in TOP_LEVEL_BOOL_FLAGS if src.get(k) is True}
    if any(src.get(k) is True for k in SERVES_MEALS_FLAGS):
        true_flags.add("serves_meals")

    acc = src.get("accessibilityOptions") if isinstance(src.get("accessibilityOptions"), dict) else {}
    park = src.get("parkingOptions") if isinstance(src.get("parkingOptions"), dict) else {}
    pay = src.get("paymentOptions") if isinstance(src.get("paymentOptions"), dict) else {}
    for grp_dict in (acc, park, pay):
        for k, v in grp_dict.items():
            if v is True:
                true_flags.add(k)

    raw_types = [str(t).strip().lower() for t in (src.get("types") or []) if isinstance(t, str) and t.strip()]

    by_group: dict[str, set[str]] = {}
    sec_rules = dict_rules.get(norm_sec, {})
    gg_bool_rules = sec_rules.get("gg_bool", {})
    gg_type_rules = sec_rules.get("gg_type", {})

    for fl in true_flags:
        for grp, lbl in gg_bool_rules.get(fl, ()):
            by_group.setdefault(grp, set()).add(lbl)
    for tp in raw_types:
        for grp, lbl in gg_type_rules.get(tp, ()):
            by_group.setdefault(grp, set()).add(lbl)

    ev_present = (
        bool(src.get("evChargeOptions"))
        or park.get("freeElectricVehicleParking") is True
        or park.get("paidElectricVehicleParking") is True
        or "electric_vehicle_charging_station" in raw_types
    )
    fallback_all_six = {
        "Wheelchair Accessible": acc.get("wheelchairAccessibleEntrance") is True,
        "Parking": any(v is True for v in park.values()),
        "Credit Card": pay.get("acceptsCreditCards") is True,
        "Debit Card": pay.get("acceptsDebitCards") is True,
        "E-Wallet": pay.get("acceptsNfc") is True,
        "EV Charging Station": ev_present,
    }
    fallback_additional = {
        "Credit Card": pay.get("acceptsCreditCards") is True,
        "E-Wallet": pay.get("acceptsNfc") is True,
    }

    if norm_sec == "accommodation":
        facilities: dict[str, Any] = {
            "type": "object",
            "required": "required",
            "general_amenities": _tag_array_field("required", list(by_group.get("general_amenities", set()))),
            "safety_and_hygiene": _tag_array_field("optional", list(by_group.get("safety_and_hygiene", set()))),
            "accessibility": _tag_array_field("optional", list(by_group.get("accessibility", set()))),
            "additional_amenities": _tag_array_field(
                "optional",
                list(by_group.get("additional_amenities", set()))
                + [k for k, hit in fallback_additional.items() if hit],
            ),
        }
    elif norm_sec == "attraction":
        facilities = {
            "type": "object",
            "required": "required",
            "classification": {
                "type": "object",
                "required": "required",
                "main_category": _cat_string_field(category),
                "specialty_tags": _tag_array_field("required", list(by_group.get("specialty_tags", set()))),
            },
            "facilities_and_services": _tag_array_field("required", list(by_group.get("facilities_and_services", set()))),
            "additional_amenities": _tag_array_field(
                "optional",
                list(by_group.get("additional_amenities", set()))
                + [k for k, hit in fallback_additional.items() if hit],
            ),
        }
    elif norm_sec == "f_n_b":
        facilities = {
            "type": "object",
            "required": "required",
            "main_cuisine": _cat_string_field(category),
            "specialty_tags": _tag_array_field("optional", list(by_group.get("specialty_tags", set()))),
            "space_and_services": _tag_array_field("optional", list(by_group.get("space_and_services", set()))),
            "additional_amenities": _tag_array_field(
                "optional",
                list(by_group.get("additional_amenities", set()))
                + [k for k, hit in fallback_additional.items() if hit],
            ),
        }
    elif norm_sec == "shopping_n_retail":
        facilities = {
            "type": "object",
            "required": "required",
            "main_category": _cat_string_field(category),
            "specialty_tags": _tag_array_field("required", list(by_group.get("specialty_tags", set()))),
            "facilities_and_services": _tag_array_field(
                "optional", list(by_group.get("facilities_and_services", set()))
            ),
        }
    elif norm_sec == "vehicle_rental":
        facilities = {
            "type": "object",
            "required": "required",
            "business_type": _cat_string_field(category),
            "delivery_logistics": _tag_array_field("required", list(by_group.get("delivery_logistics", set()))),
            "safety_and_support": _tag_array_field("required", list(by_group.get("safety_and_support", set()))),
            "additional_amenities": _tag_array_field(
                "optional",
                list(by_group.get("additional_amenities", set()))
                + [k for k, hit in fallback_additional.items() if hit],
            ),
        }
    else:
        amen_vals = list(by_group.get("amenities", set())) + [k for k, hit in fallback_all_six.items() if hit]
        facilities = {
            "type": "object",
            "required": "required",
            "amenities": _tag_array_field("optional", amen_vals),
        }

    root_key = AMENITY_SCHEMA_ROOT_BY_SECTOR.get(norm_sec, "facilities")
    return facilities, {root_key: facilities}


def parse_time_to_spend_minutes(raw_val: Any) -> int | None:
    text = extract_text(raw_val)
    if text is None:
        return None
    low = text.lower()
    total_min = 0.0
    matched = False
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(days?|ngày|일)", low):
        total_min += float(m.group(1)) * 1440.0
        matched = True
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|h(?!\w)|giờ|tiếng|시간)", low):
        total_min += float(m.group(1)) * 60.0
        matched = True
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(minutes?|mins?|m(?!\w)|phút|분)", low):
        total_min += float(m.group(1))
        matched = True
    if matched:
        return int(round(total_min))
    return None


def parse_cost_vnd(raw_val: Any) -> int | None:
    text = extract_text(raw_val)
    if text is None:
        return None
    low = text.lower()
    if any(tok in low for tok in ("free", "miễn phí", "mien phi", "무료")):
        return 0
    if COST_UNIT_RE.search(low):
        return None
    m = FIRST_NUM_RE.search(low)
    if not m:
        return None
    digits = re.sub(r"[.,]", "", m.group(0))
    return int(digits) if digits.isdigit() else None


def parse_best_time(raw_val: Any) -> dict[str, Any]:
    text = extract_text(raw_val)
    if text is None:
        raise ValueError("best_time text is null/empty (I16)")
    low = text.lower()
    if any(tok in low for tok in ("year round", "year-round", "all year", "quanh năm", "연중")):
        return {"type": "all_year", "fromMonth": None, "toMonth": None, "value": "all"}
    nums = [int(x) for x in re.findall(r"\d+", text)]
    if len(nums) == 2 and all(1 <= n <= 12 for n in nums):
        return {"type": "month_range", "fromMonth": nums[0], "toMonth": nums[1], "value": f"{nums[0]}-{nums[1]}"}
    en_months = [EN_MONTH_MAP[m.lower()] for m in EN_MONTH_RE.findall(text)]
    if len(en_months) == 2:
        return {
            "type": "month_range",
            "fromMonth": en_months[0],
            "toMonth": en_months[1],
            "value": f"{en_months[0]}-{en_months[1]}",
        }
    raise ValueError(f"Unrecognized best_time text: {text!r} (I16)")


def _parse_experiences(raw_val: Any) -> list[dict[str, Any]]:
    if raw_val is None:
        return []
    if isinstance(raw_val, str):
        raw_val = raw_val.strip()
        if not raw_val:
            return []
        parsed = json.loads(raw_val)
    else:
        parsed = raw_val
    if not isinstance(parsed, list):
        return []
    out: list[dict[str, Any]] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "title": _nonblank_str(item.get("title")),
                "keyword": _nonblank_str(item.get("keyword")),
                "description": _nonblank_str(item.get("description")),
            }
        )
    return out


def _format_iso_utc(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        dt = val.astimezone(timezone.utc) if val.tzinfo is not None else val
        return dt.replace(tzinfo=None).isoformat() + "Z"
    if hasattr(val, "isoformat"):
        s = val.isoformat()
        if s.endswith("+00:00"):
            s = s[:-6] + "Z"
        elif not s.endswith("Z"):
            s = s + "Z"
        return s
    s = str(val).strip()
    if not s:
        return None
    iso_s = s.replace(" ", "T")
    if iso_s.endswith("Z"):
        iso_s = iso_s[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(iso_s)
        dt = parsed.astimezone(timezone.utc) if parsed.tzinfo is not None else parsed
        return dt.replace(tzinfo=None).isoformat() + "Z"
    except ValueError:
        s_t = s.replace(" ", "T")
        if s_t.endswith("+00:00"):
            return s_t[:-6] + "Z"
        return s_t if s_t.endswith("Z") else s_t + "Z"


def _build_lang_enrichment(
    row: dict[str, Any],
    source_id: str,
    silver_poi_id: str,
    sector: str,
    primary_type: str | None,
    short_address: str | None,
    district: str | None,
) -> dict[str, Any]:
    lang = str(row["lang"])
    minutes = parse_time_to_spend_minutes(row.get("time_to_spend"))
    best_time = parse_best_time(row.get("best_time"))
    cost_vnd = parse_cost_vnd(row.get("cost"))
    experiences = _parse_experiences(row.get("experience"))
    enriched_at = _format_iso_utc(row.get("translated_at"))

    doc = {
        "sourceId": source_id,
        "lang": lang,
        "modelName": None,
        "refBusinessSector": sector,
        "refType": primary_type,
        "description": _nonblank_str(row.get("description")),
        "timeToSpendMinutes": minutes,
        "timeToSpend": str(minutes) if minutes is not None else None,
        "bestTime": best_time,
        "costVnd": cost_vnd,
        "costMethod": None,
        "costConfidence": None,
        "reviewSummary": _nonblank_str(row.get("review_summary")),
        "reasoningShort": None,
        "confidence": None,
        "needsManualReview": False,
        "enrichedAt": enriched_at,
        "poiName": _nonblank_str(row.get("poi_name")),
        "shortAddress": short_address,
        "district": district,
        "experiences": experiences,
        "reviews": [],
        "story": None,
        "uspHighlights": None,
        "localTipsOrNeighborhood": None,
        "cancellationPolicy": None,
        "enrichmentId": md5_uuid_format(f"{silver_poi_id}:{lang}"),
    }
    return {k: doc[k] for k in EXTRA_INFO_KEYS}


def build_extra_info(
    src: dict[str, Any],
    source_id: str,
    silver_poi_id: str,
    sector: str,
    poi_address: dict[str, Any],
    enr_rows_by_lang: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    if not enr_rows_by_lang:
        return {}
    primary_type = _nonblank_str(src.get("primaryType"))
    short_addr = poi_address.get("address_viet_map") or poi_address.get("short_address")
    district = poi_address.get("district")

    main_lang = "vi" if "vi" in enr_rows_by_lang else sorted(enr_rows_by_lang.keys())[0]
    enrichment = _build_lang_enrichment(
        enr_rows_by_lang[main_lang],
        source_id,
        silver_poi_id,
        sector,
        primary_type,
        short_addr,
        district,
    )
    siblings: dict[str, Any] = {}
    for lang in sorted(enr_rows_by_lang.keys()):
        if lang == main_lang:
            continue
        siblings[lang] = _build_lang_enrichment(
            enr_rows_by_lang[lang],
            source_id,
            silver_poi_id,
            sector,
            primary_type,
            short_addr,
            district,
        )
    return {"enrichment": enrichment, "enrichmentSiblings": siblings}


def build_prod_normalized_payload(
    src_payload_json: str,
    source_id: str,
    crawled_at: str,
    language_code: str,
    entity_sector: str | None,
    entity_category: str | None,
    dest_row: dict[str, Any] | None,
    enr_rows_by_lang: dict[str, dict[str, Any]] | None,
    dict_rules: dict[str, dict[str, dict[str, list[tuple[str, str]]]]],
) -> str:
    src = json.loads(src_payload_json)
    sector = _nonblank_str(entity_sector) or "other"
    category = _nonblank_str(entity_category)
    poi_name = extract_text(src.get("displayName")) or ""
    poi_name_norm = poi_name.lower()
    raw_types = [str(t) for t in (src.get("types") or []) if t is not None]
    operating_status = map_operating_status(src.get("businessStatus"))
    price_level, poi_price = build_poi_price(src)
    poi_address = build_poi_address(src, dest_row)
    facilities, amenity_schema = build_facilities_and_amenity_schema(src, sector, category, dict_rules)
    ext_attributes = build_ext_attributes(src)
    silver_poi_id = silver_poi_id_of(source_id)

    doc = {
        "poi_id": java_uuid_v3(f"GOOGLE{source_id}"),
        "source": "GOOGLE",
        "source_id": source_id,
        "language_code": language_code,
        "country_code": poi_address.get("country_code") or "VN",
        "poi_name": poi_name,
        "poi_name_normalized": poi_name_norm,
        "operating_status": operating_status,
        "business_sector": sector,
        "business_category": category,
        "created_at": crawled_at,
        "types": raw_types,
        "subcategory_tags": list(raw_types),
        "price_level": price_level,
        "poi_price": poi_price,
        "poi_address": poi_address,
        "poi_contact": build_poi_contact(src),
        "poi_rating": build_poi_rating(src),
        "poi_opening_hours": build_poi_opening_hours(src),
        "poi_content": None,
        "poi_media": build_poi_media(src),
        "poi_review": build_poi_review(src),
        "poi_amenity": {
            "amenity_schema": amenity_schema,
            "ext_attributes": ext_attributes,
        },
        "poi_amenity_schema": None,
        "facilities": facilities,
        "extra_info": build_extra_info(src, source_id, silver_poi_id, sector, poi_address, enr_rows_by_lang),
        "slug": None,
        "slug_history": None,
        "partner_id": None,
        "accommodation_type": None,
        "awards": None,
        "policies": None,
        "star_rating": None,
    }
    ordered = {k: doc[k] for k in REQUIRED_PAYLOAD_KEYS}
    return json.dumps(ordered, ensure_ascii=False, allow_nan=False)


def build_ref_seed_merge_sql(target_fq: str) -> str:
    values_sql = ",\n        ".join(f"('google', '{t}', true, 'non_tourism_exclude')" for t in EXCLUDE_TYPES)
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING (\n"
        f"    SELECT source_name, exclude_type, is_active, description\n"
        f"    FROM VALUES\n"
        f"        {values_sql}\n"
        f"    AS v(source_name, exclude_type, is_active, description)\n"
        f") AS s\n"
        f"ON lower(trim(t.source_name)) = s.source_name AND lower(trim(t.exclude_type)) = s.exclude_type\n"
        f"WHEN NOT MATCHED THEN INSERT\n"
        f"    (source_name, exclude_type, is_active, description, created_at, updated_at)\n"
        f"    VALUES (s.source_name, s.exclude_type, s.is_active, s.description, "
        f"current_timestamp(), current_timestamp())"
    )


def build_staging_merge_sql(target_fq: str, source_view: str) -> str:
    non_keys = [c for c in TARGET_OUTER_COLUMNS if c != "source_id"]
    diff_pred = " OR ".join(f"NOT (t.`{c}` <=> s.`{c}`)" for c in non_keys)
    set_clause = ",\n        ".join(f"t.`{c}` = s.`{c}`" for c in non_keys)
    cols_csv = ", ".join(f"`{c}`" for c in TARGET_OUTER_COLUMNS)
    vals_csv = ", ".join(f"s.`{c}`" for c in TARGET_OUTER_COLUMNS)
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {source_view} AS s\n"
        f"ON t.`source_id` = s.`source_id`\n"
        f"WHEN MATCHED AND ({diff_pred}) THEN UPDATE SET\n"
        f"        {set_clause}\n"
        f"WHEN NOT MATCHED THEN INSERT ({cols_csv}) VALUES ({vals_csv})\n"
        f"WHEN NOT MATCHED BY SOURCE THEN DELETE"
    )


# %% cell id=brzinitmain
if "spark" in globals():
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql.types import IntegerType, StringType, StructField, StructType
    from pyspark.storagelevel import StorageLevel

    # INV-007
    def _latest_version(fq: str, required: bool = True) -> int | None:
        if not spark.catalog.tableExists(fq):
            if required:
                raise RuntimeError(f"Required Delta table does not exist: {fq}")
            return None
        row = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()
        if row is None:
            raise RuntimeError(f"Empty DESCRIBE HISTORY for {fq}")
        return int(row["version"])

    def _assert_outer_schema(df: Any, label: str) -> None:
        if tuple(df.columns) != TARGET_OUTER_COLUMNS:
            raise RuntimeError(f"{label} schema drift: {df.columns} != {list(TARGET_OUTER_COLUMNS)}")
        for field in df.schema.fields:
            if field.dataType.simpleString() != "string":
                raise RuntimeError(
                    f"{label} column {field.name} is {field.dataType.simpleString()}, expected string"
                )

    def _ref_ddl(fq: str) -> str:
        return (
            f"CREATE TABLE IF NOT EXISTS {fq} (\n"
            f"    source_name STRING NOT NULL,\n"
            f"    exclude_type STRING NOT NULL,\n"
            f"    is_active BOOLEAN NOT NULL,\n"
            f"    description STRING,\n"
            f"    created_at TIMESTAMP,\n"
            f"    updated_at TIMESTAMP\n"
            f") USING DELTA\n"
            f"TBLPROPERTIES ('delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true')"
        )

    def _staging_ddl(fq: str) -> str:
        cols_ddl = ",\n    ".join(f"{c} STRING" for c in TARGET_OUTER_COLUMNS)
        return (
            f"CREATE TABLE IF NOT EXISTS {fq} (\n"
            f"    {cols_ddl}\n"
            f") USING DELTA\n"
            f"TBLPROPERTIES ('delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true')"
        )

    def _verify_ref_rows(fq: str, version: int | None = None) -> frozenset[str]:
        ver_clause = f" VERSION AS OF {version}" if version is not None else ""
        rows = spark.sql(
            f"SELECT lower(trim(source_name)) AS s, lower(trim(exclude_type)) AS t, is_active FROM {fq}{ver_clause}"
        ).collect()
        seen: set[tuple[str, str]] = set()
        dups: list[tuple[str, str]] = []
        active: set[str] = set()
        generic: list[str] = []
        for r in rows:
            s, t = str(r["s"] or ""), str(r["t"] or "")
            if (s, t) in seen:
                dups.append((s, t))
            seen.add((s, t))
            if t in FORBIDDEN_GENERIC_TYPES:
                generic.append(t)
            if s == "google" and bool(r["is_active"]):
                active.add(t)
        if dups or generic or active != set(EXCLUDE_TYPES):
            raise RuntimeError(
                f"Invalid ref_poi_exclude_type state: dups={dups}, generic={generic}, "
                f"active_cnt={len(active)}, missing={sorted(set(EXCLUDE_TYPES) - active)}, "
                f"extra={sorted(active - set(EXCLUDE_TYPES))}"
            )
        return frozenset(active)

    spark.conf.set("spark.sql.session.timeZone", "UTC")
    cfg = validate_init_params(
        p_mode,
        p_ensure_ref_exclude,
        p_src_ws,
        p_prod_ws,
        p_trg_ws,
        p_bronze_lh,
        p_silver_lh,
        p_schema,
        p_src_tbl,
        p_prod_tbl,
        p_trg_tbl,
    )
    mode = cfg["mode"]
    src_fq = cfg["src_fq"]
    prod_fq = cfg["prod_fq"]
    trg_fq = cfg["trg_fq"]
    ref_fq = cfg["ref_exclude_fq"]
    entity_fq = cfg["entity_fq"]
    dest_fq = cfg["dest_fq"]
    info_fq = cfg["info_fq"]
    dict_fq = cfg["dict_fq"]

    after_ts = validate_crawled_after(p_crawled_after)
    source_filter = str(p_source_name or "").strip().lower()
    if not source_filter:
        raise ValueError("p_source_name cannot be blank")

    ref_table_exists = spark.catalog.tableExists(ref_fq)
    if mode == "RUN" and not cfg["ensure_ref_exclude"] and not ref_table_exists:
        raise RuntimeError(f"Missing {ref_fq} with p_ensure_ref_exclude=false")

    input_versions = {
        "src": _latest_version(src_fq, required=True),
        "prod": _latest_version(prod_fq, required=True),
        "entity": _latest_version(entity_fq, required=True),
        "destination": _latest_version(dest_fq, required=True),
        "info": _latest_version(info_fq, required=True),
        "dict": _latest_version(dict_fq, required=True),
        "ref_exclude": _latest_version(ref_fq, required=False),
        "staging_before": _latest_version(trg_fq, required=False),
    }

    src_df = spark.sql(f"SELECT * FROM {src_fq} VERSION AS OF {input_versions['src']}")
    _assert_outer_schema(src_df, "Source")
    prod_df = spark.sql(f"SELECT * FROM {prod_fq} VERSION AS OF {input_versions['prod']}")
    _assert_outer_schema(prod_df, "PROD target")
    if input_versions["staging_before"] is not None:
        stg_pre = spark.sql(f"SELECT * FROM {trg_fq} VERSION AS OF {input_versions['staging_before']}")
        _assert_outer_schema(stg_pre, "Existing staging")

    if mode == "RUN":
        if cfg["ensure_ref_exclude"]:
            spark.sql(_ref_ddl(ref_fq))
            spark.sql(build_ref_seed_merge_sql(ref_fq))
            ref_table_exists = True
            input_versions["ref_exclude"] = _latest_version(ref_fq, required=True)
        exclude_set = _verify_ref_rows(ref_fq, input_versions["ref_exclude"])
    else:
        if ref_table_exists:
            exclude_set = _verify_ref_rows(ref_fq, input_versions["ref_exclude"])
        else:
            exclude_set = frozenset(EXCLUDE_TYPES)

    persisted_dfs: list[Any] = []
    try:
        w_dedup = Window.partitionBy("source_id").orderBy(
            F.to_timestamp("crawled_at").desc(),
            F.col("event_id").desc(),
            F.col("crawled_at").desc(),
            F.col("ingested_date").desc(),
            F.sha2(F.coalesce(F.col("normalized_payload"), F.lit("")), 256).desc(),
            F.coalesce(F.col("language_code"), F.lit("")).desc(),
        )
        sliced = (
            src_df.where(
                (F.lower(F.trim(F.col("source_name"))) == F.lit(source_filter))
                & (F.to_timestamp(F.col("crawled_at")) > F.lit(after_ts).cast("timestamp"))
                & F.col("source_id").isNotNull()
                & (F.trim(F.col("source_id")) != "")
            )
            .withColumn("_rn", F.row_number().over(w_dedup))
            .where("_rn = 1")
            .drop("_rn")
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(sliced)
        deduped_cnt = sliced.count()
        if deduped_cnt == 0:
            raise RuntimeError(f"Empty source slice on {src_fq} for source={source_filter} after={after_ts}")

        prod_sids = prod_df.where(F.col("source_id").isNotNull()).select("source_id").distinct()
        net_new = (
            sliced.join(prod_sids, "source_id", "left_anti")
            .withColumn("_primary_type", F.get_json_object("normalized_payload", "$.primaryType"))
            .withColumn("_types_arr", F.from_json(F.get_json_object("normalized_payload", "$.types"), "array<string>"))
            .withColumn(
                "_silver_poi_id",
                F.regexp_replace(
                    F.md5(F.concat(F.lit("google"), F.col("source_id"))),
                    r"^(.{8})(.{4})(.{4})(.{4})(.{12})$",
                    "$1-$2-$3-$4-$5",
                ),
            )
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(net_new)
        net_new_cnt = net_new.count()

        entity_df = (
            spark.sql(f"SELECT * FROM {entity_fq} VERSION AS OF {input_versions['entity']}")
            .where(
                F.col("deleted_at").isNull()
                & F.col("source_id").isNotNull()
                & F.lower(F.trim(F.col("source_name"))).isin("google", "sgm")
            )
            .select("source_id", "business_sector", "business_category")
        )
        if entity_df.groupBy("source_id").count().where("count > 1").count() > 0:
            raise RuntimeError(f"Duplicate source_id in {entity_fq}")

        dest_df = spark.sql(f"SELECT * FROM {dest_fq} VERSION AS OF {input_versions['destination']}").where(
            F.col("poi_id").isNotNull()
        )
        if dest_df.groupBy("poi_id").count().where("count > 1").count() > 0:
            raise RuntimeError(f"Duplicate poi_id in {dest_fq}")
        dest_struct_cols = [
            F.col("ward"),
            F.col("district"),
            F.col("district_with_type"),
            F.col("city"),
            F.col("old_ward_with_type"),
            F.col("old_district"),
            F.col("old_district_with_type"),
            F.col("old_city_with_type"),
            F.col("old_formatted_address"),
            F.col("formatted_address"),
            F.col("lat").cast("double").alias("lat"),
            F.col("lng").cast("double").alias("lng"),
            F.col("destination"),
            F.col("country_code"),
            F.col("postal_code"),
        ]
        dest_sel = dest_df.select(F.col("poi_id").alias("_silver_poi_id"), F.struct(*dest_struct_cols).alias("_dest_struct"))

        info_raw = spark.sql(f"SELECT * FROM {info_fq} VERSION AS OF {input_versions['info']}").where(
            F.col("poi_id").isNotNull() & F.col("lang").isNotNull()
        )
        if info_raw.groupBy("poi_id", "lang").count().where("count > 1").count() > 0:
            raise RuntimeError(f"Duplicate (poi_id, lang) in {info_fq}")
        info_agg = info_raw.groupBy(F.col("poi_id").alias("_silver_poi_id")).agg(
            F.map_from_entries(
                F.collect_list(
                    F.struct(
                        F.col("lang"),
                        F.struct(
                            F.col("lang"),
                            F.col("time_to_spend"),
                            F.col("best_time"),
                            F.col("cost"),
                            F.col("description"),
                            F.col("experience"),
                            F.date_format(
                                F.to_timestamp("translated_at"), "yyyy-MM-dd'T'HH:mm:ss.SSSSSS'Z'"
                            ).alias("translated_at"),
                            F.col("poi_name"),
                            F.col("review_summary"),
                        ),
                    )
                )
            ).alias("_info_map")
        )

        dict_rows = (
            spark.sql(f"SELECT * FROM {dict_fq} VERSION AS OF {input_versions['dict']}")
            .where(
                F.col("deleted_at").isNull()
                & (F.col("lang") == "en")
                & (F.col("source_name") == "google")
                & (~F.col("is_category"))
                & F.col("map_type").isin("gg_bool", "gg_type")
            )
            .select("business_sector_code", "map_type", "enum_map_value", "enum_group_code", "enum_label")
            .distinct()
            .collect()
        )
        dict_rules: dict[str, dict[str, dict[str, list[tuple[str, str]]]]] = {}
        for dr in dict_rows:
            sec = str(dr["business_sector_code"] or "").strip().lower()
            mt = str(dr["map_type"] or "").strip()
            emv = str(dr["enum_map_value"] or "").strip()
            if mt == "gg_type":
                emv = emv.lower()
            eg = str(dr["enum_group_code"] or "").strip()
            lbl = str(dr["enum_label"] or "").strip()
            dict_rules.setdefault(sec, {}).setdefault(mt, {}).setdefault(emv, []).append((eg, lbl))

        sorted_excl = sorted(exclude_set)
        excl_arr = F.array(*[F.lit(x) for x in sorted_excl])
        pt_norm = F.lower(F.trim(F.col("_primary_type")))
        pt_hit = F.col("_primary_type").isNotNull() & (pt_norm != F.lit("")) & F.array_contains(excl_arr, pt_norm)
        t_hits = F.array_distinct(
            F.filter(
                F.transform(F.coalesce(F.col("_types_arr"), F.array().cast("array<string>")), lambda x: F.lower(F.trim(x))),
                lambda x: x.isNotNull() & (x != F.lit("")) & F.array_contains(excl_arr, x),
            )
        )
        has_t_hit = F.size(t_hits) > 0
        all_hits = F.array_sort(
            F.array_distinct(
                F.array_union(
                    F.when(pt_hit, F.array(pt_norm)).otherwise(F.array().cast("array<string>")),
                    t_hits,
                )
            )
        )
        with_excl = (
            net_new.join(entity_df, "source_id", "left")
            .withColumn(
                "_excl_kind",
                F.when(pt_hit & has_t_hit, F.lit("both"))
                .when(pt_hit, F.lit("primary_only"))
                .when(has_t_hit, F.lit("types_only"))
                .otherwise(F.lit("none")),
            )
            .withColumn("_excl_hits", F.concat_ws(",", all_hits))
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(with_excl)

        excl_rows = with_excl.where(F.col("_excl_kind") != "none")
        excl_by_kind = {
            r["_excl_kind"]: int(r["count"]) for r in excl_rows.groupBy("_excl_kind").count().collect()
        }
        excl_by_sector: dict[str, int] = {}
        for r in excl_rows.groupBy("business_sector").count().collect():
            sec_key = str(r["business_sector"] or "").strip() or "other"
            excl_by_sector[sec_key] = excl_by_sector.get(sec_key, 0) + int(r["count"])
        excl_by_type = {
            str(r["_excl_hits"]): int(r["count"])
            for r in excl_rows.groupBy("_excl_hits").count().orderBy(F.col("count").desc()).limit(50).collect()
        }

        eligible = (
            with_excl.where(F.col("_excl_kind") == "none")
            .drop("_excl_kind", "_excl_hits")
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(eligible)
        eligible_cnt = eligible.count()

        stale_staging_cnt = 0
        if input_versions["staging_before"] is not None:
            cur_stg = spark.sql(f"SELECT source_id FROM {trg_fq} VERSION AS OF {input_versions['staging_before']}")
            stale_staging_cnt = cur_stg.join(eligible.select("source_id"), "source_id", "left_anti").count()

        if eligible_cnt == 0:
            if mode == "RUN" and input_versions["staging_before"] is not None and stale_staging_cnt > 0:
                if _latest_version(trg_fq, required=False) != input_versions["staging_before"]:
                    raise RuntimeError(f"Concurrent write detected on staging {trg_fq} before DELETE")
                spark.sql(f"DELETE FROM {trg_fq}")
                stg_after_ver = _latest_version(trg_fq, required=True)
                status = "CLEARED_STALE_STAGING"
            else:
                stg_after_ver = input_versions["staging_before"]
                status = "NOOP_EMPTY_ELIGIBLE"
            summary = {
                "mode": mode,
                "status": status,
                "ref_table_missing": not ref_table_exists,
                "seed_history_recorded": False,
                "input_versions": input_versions,
                "staging_version_after": stg_after_ver,
                "deduped_cnt": deduped_cnt,
                "net_new_cnt": net_new_cnt,
                "excluded_by_kind": excl_by_kind,
                "excluded_by_sector": excl_by_sector,
                "excluded_by_type": excl_by_type,
                "eligible_cnt": 0,
                "unparsed_time_cnt": 0,
                "unparsed_cost_cnt": 0,
                "missing_lang_counts": {"vi": 0, "en": 0, "ko": 0},
                "media_sha1_fallback_cnt": 0,
                "stale_staging_cnt": stale_staging_cnt,
            }
            print(json.dumps(summary, indent=2, ensure_ascii=False))
            notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))

        joined = (
            eligible.join(dest_sel, "_silver_poi_id", "left")
            .join(info_agg, "_silver_poi_id", "left")
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(joined)
        if joined.count() != eligible_cnt:
            raise RuntimeError(f"Dimension join fan-out: {joined.count()} != {eligible_cnt}")

        bc_rules = spark.sparkContext.broadcast(dict_rules)

        def _transform_udf_fn(
            src_payload_json: str,
            source_id: str,
            crawled_at: str,
            language_code: str,
            sector: str | None,
            category: str | None,
            dest_row: Any,
            info_map: Any,
        ) -> str:
            d_dict = dest_row.asDict(recursive=True) if dest_row is not None else None
            i_dict = None
            if info_map is not None:
                i_dict = {k: v.asDict(recursive=True) for k, v in info_map.items()}
            return build_prod_normalized_payload(
                src_payload_json,
                source_id,
                crawled_at,
                language_code,
                sector,
                category,
                d_dict,
                i_dict,
                bc_rules.value,
            )

        transform_udf = F.udf(_transform_udf_fn, StringType())

        preflight_schema = StructType(
            [
                StructField("domain_err", StringType(), False),
                StructField("unparsed_time_cnt", IntegerType(), False),
                StructField("unparsed_cost_cnt", IntegerType(), False),
                StructField("missing_vi", IntegerType(), False),
                StructField("missing_en", IntegerType(), False),
                StructField("missing_ko", IntegerType(), False),
                StructField("media_sha1_fallback_cnt", IntegerType(), False),
            ]
        )

        def _preflight_check(src_json: str, info_map: Any) -> tuple[str, int, int, int, int, int, int]:
            errs: list[str] = []
            i_dict: dict[str, dict[str, Any]] | None = None
            if info_map is not None:
                i_dict = {k: v.asDict(recursive=True) for k, v in info_map.items()}
            try:
                src = json.loads(src_json)
            except Exception as exc:
                return (f"src_json:{exc}", 0, 0, 1, 1, 1, 0)
            bs = str(src.get("businessStatus") or "").strip().upper()
            if bs not in OPERATING_STATUS_MAP:
                errs.append(f"businessStatus:{src.get('businessStatus')!r}")
            reg_sec = src.get("regularSecondaryOpeningHours")
            cur_sec = src.get("currentSecondaryOpeningHours")
            if (isinstance(reg_sec, list) and reg_sec) or (isinstance(cur_sec, list) and cur_sec):
                errs.append("secondary_hours_non_empty")
            if i_dict is not None:
                for lg, row in i_dict.items():
                    try:
                        parse_best_time(row.get("best_time"))
                    except Exception as exc:
                        errs.append(f"best_time[{lg}]:{exc}")
            counts = collect_loss_counters(src_json, i_dict)
            return (
                "|".join(errs),
                counts["unparsed_time_cnt"],
                counts["unparsed_cost_cnt"],
                counts["missing_vi"],
                counts["missing_en"],
                counts["missing_ko"],
                counts["media_sha1_fallback_cnt"],
            )

        preflight_udf = F.udf(_preflight_check, preflight_schema)

        checked = (
            joined.withColumn("_preflight", preflight_udf("normalized_payload", "_info_map"))
            .withColumn("_domain_err", F.col("_preflight.domain_err"))
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(checked)
        agg_row = checked.agg(
            F.sum(F.col("_preflight.unparsed_time_cnt")).alias("unparsed_time_cnt"),
            F.sum(F.col("_preflight.unparsed_cost_cnt")).alias("unparsed_cost_cnt"),
            F.sum(F.col("_preflight.missing_vi")).alias("missing_vi"),
            F.sum(F.col("_preflight.missing_en")).alias("missing_en"),
            F.sum(F.col("_preflight.missing_ko")).alias("missing_ko"),
            F.sum(F.col("_preflight.media_sha1_fallback_cnt")).alias("media_sha1_fallback_cnt"),
        ).first()
        unparsed_time_cnt = int(agg_row["unparsed_time_cnt"] or 0) if agg_row is not None else 0
        unparsed_cost_cnt = int(agg_row["unparsed_cost_cnt"] or 0) if agg_row is not None else 0
        missing_lang_counts = {
            "vi": int(agg_row["missing_vi"] or 0) if agg_row is not None else 0,
            "en": int(agg_row["missing_en"] or 0) if agg_row is not None else 0,
            "ko": int(agg_row["missing_ko"] or 0) if agg_row is not None else 0,
        }
        media_sha1_fallback_cnt = int(agg_row["media_sha1_fallback_cnt"] or 0) if agg_row is not None else 0

        domain_err_rows = checked.where(F.col("_domain_err") != "")
        domain_err_cnt = domain_err_rows.count()
        domain_err_samples = [
            {"source_id": r["source_id"], "err": r["_domain_err"]}
            for r in domain_err_rows.select("source_id", "_domain_err").limit(5).collect()
        ]

        if domain_err_cnt > 0:
            if mode == "RUN":
                raise RuntimeError(f"I16 domain gate failed on {domain_err_cnt} rows: {domain_err_samples}")
            dry_fail = {
                "mode": mode,
                "status": "DRY_RUN_DOMAIN_ERRORS",
                "ref_table_missing": not ref_table_exists,
                "seed_history_recorded": False,
                "input_versions": input_versions,
                "deduped_cnt": deduped_cnt,
                "net_new_cnt": net_new_cnt,
                "excluded_by_kind": excl_by_kind,
                "excluded_by_sector": excl_by_sector,
                "excluded_by_type": excl_by_type,
                "eligible_cnt": eligible_cnt,
                "domain_err_cnt": domain_err_cnt,
                "domain_err_samples": domain_err_samples,
                "unparsed_time_cnt": unparsed_time_cnt,
                "unparsed_cost_cnt": unparsed_cost_cnt,
                "missing_lang_counts": missing_lang_counts,
                "media_sha1_fallback_cnt": media_sha1_fallback_cnt,
                "stale_staging_cnt": stale_staging_cnt,
            }
            print(json.dumps(dry_fail, indent=2, ensure_ascii=False))
            notebookutils.notebook.exit(json.dumps(dry_fail, ensure_ascii=False))

        out_df = (
            checked.select(
                F.col("event_id").cast("string").alias("event_id"),
                F.lit("google").cast("string").alias("source_name"),
                F.col("source_id").cast("string").alias("source_id"),
                F.col("crawled_at").cast("string").alias("crawled_at"),
                F.col("ingested_date").cast("string").alias("ingested_date"),
                transform_udf(
                    "normalized_payload",
                    "source_id",
                    "crawled_at",
                    "language_code",
                    "business_sector",
                    "business_category",
                    "_dest_struct",
                    "_info_map",
                ).alias("normalized_payload"),
                F.col("normalized_payload").cast("string").alias("raw_payload"),
                F.col("language_code").cast("string").alias("language_code"),
            )
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(out_df)

        if out_df.count() != eligible_cnt:
            raise RuntimeError(f"Output row count mismatch: {out_df.count()} != {eligible_cnt}")
        if out_df.groupBy("source_id").count().where("count > 1").count() > 0:
            raise RuntimeError("Duplicate source_id in transformed output")
        null_req = out_df.where(
            " OR ".join(f"{c} IS NULL OR trim({c}) = ''" for c in TARGET_OUTER_COLUMNS)
        ).count()
        if null_req > 0:
            raise RuntimeError(f"Null/blank required outer columns in {null_req} rows")

        def _validate_row_json(np_str: str, outer_sid: str) -> str:
            try:
                obj = json.loads(np_str, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
            except Exception as exc:
                return f"json_error:{exc}"
            if not isinstance(obj, dict):
                return "not_object"
            if set(obj.keys()) != set(REQUIRED_PAYLOAD_KEYS):
                return f"key_drift:{sorted(set(obj.keys()) ^ set(REQUIRED_PAYLOAD_KEYS))}"
            if obj.get("source_id") != outer_sid:
                return "source_id_mismatch"
            if obj.get("poi_id") != java_uuid_v3(f"GOOGLE{outer_sid}"):
                return "poi_id_mismatch"
            return ""

        val_udf = F.udf(_validate_row_json, StringType())
        bad_json = out_df.withColumn("_err", val_udf("normalized_payload", "source_id")).where(F.col("_err") != "")
        if bad_json.count() > 0:
            bad_sample = [r.asDict() for r in bad_json.select("source_id", "_err").limit(5).collect()]
            raise RuntimeError(f"Pre-write JSON gate failed: {bad_sample}")

        if mode == "DRY_RUN":
            summary = {
                "mode": mode,
                "status": "DRY_RUN_PLAN",
                "ref_table_missing": not ref_table_exists,
                "seed_history_recorded": False,
                "input_versions": input_versions,
                "deduped_cnt": deduped_cnt,
                "net_new_cnt": net_new_cnt,
                "excluded_by_kind": excl_by_kind,
                "excluded_by_sector": excl_by_sector,
                "excluded_by_type": excl_by_type,
                "eligible_cnt": eligible_cnt,
                "domain_err_cnt": 0,
                "domain_err_samples": [],
                "unparsed_time_cnt": unparsed_time_cnt,
                "unparsed_cost_cnt": unparsed_cost_cnt,
                "missing_lang_counts": missing_lang_counts,
                "media_sha1_fallback_cnt": media_sha1_fallback_cnt,
                "stale_staging_cnt": stale_staging_cnt,
            }
            print(json.dumps(summary, indent=2, ensure_ascii=False))
            notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))

        if mode != "RUN":
            raise PermissionError("Staging write refused outside RUN mode")

        if _latest_version(trg_fq, required=False) != input_versions["staging_before"]:
            raise RuntimeError(f"Concurrent write detected on staging {trg_fq} before MERGE")
        spark.sql(_staging_ddl(trg_fq))
        stg_existing = spark.table(trg_fq)
        _assert_outer_schema(stg_existing, "Staging")

        applied_crawled_at, applied_ingested_date = format_run_timestamps()
        out_stamped = out_df.withColumn("crawled_at", F.lit(applied_crawled_at)).withColumn(
            "ingested_date", F.lit(applied_ingested_date)
        )
        view_name = "_v_brz_init_3rd_crawler_poi_stream"
        out_stamped.createOrReplaceTempView(view_name)
        spark.sql(build_staging_merge_sql(trg_fq, view_name))

        stg_after_ver = _latest_version(trg_fq, required=True)
        min_ver = (input_versions["staging_before"] + 1) if input_versions["staging_before"] is not None else 0
        hist_rows = [r.asDict() for r in spark.sql(f"DESCRIBE HISTORY {trg_fq} LIMIT 20").collect()]
        merge_hist = next(
            (
                h
                for h in sorted(hist_rows, key=lambda r: int(r["version"]), reverse=True)
                if int(h["version"]) >= min_ver and str(h.get("operation") or "").upper() == "MERGE"
            ),
            {},
        )
        metrics = dict(merge_hist.get("operationMetrics") or {})
        summary = {
            "mode": mode,
            "status": "APPLIED",
            "ref_table_missing": False,
            "seed_history_recorded": False,
            "input_versions": input_versions,
            "staging_version_after": stg_after_ver,
            "applied_crawled_at": applied_crawled_at,
            "applied_ingested_date": applied_ingested_date,
            "deduped_cnt": deduped_cnt,
            "net_new_cnt": net_new_cnt,
            "excluded_by_kind": excl_by_kind,
            "excluded_by_sector": excl_by_sector,
            "excluded_by_type": excl_by_type,
            "eligible_cnt": eligible_cnt,
            "unparsed_time_cnt": unparsed_time_cnt,
            "unparsed_cost_cnt": unparsed_cost_cnt,
            "missing_lang_counts": missing_lang_counts,
            "media_sha1_fallback_cnt": media_sha1_fallback_cnt,
            "stale_staging_cnt": stale_staging_cnt,
            "merge_metrics": metrics,
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))
    finally:
        for pdf in reversed(persisted_dfs):
            try:
                pdf.unpersist()
            except Exception:
                pass
