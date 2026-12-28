FABRIC_NOTEBOOK_NAME = "NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM"
FABRIC_NOTEBOOK_KIND = "bronze"

# %% parameters id=brzinitparam
p_mode = "DRY_RUN"
p_target_env = "dev"
p_ensure_ref_exclude = "false"
p_src_ws = "sgr_visitvn_dev"
p_prod_ws = ""
p_trg_ws = "sgr_visitvn_dev"
p_bronze_lh = "lh_vv_bronze"
p_silver_lh = "lh_vv_silver"
p_schema = "dbo"
p_src_tbl = "brz_3rd_crawler_poi_stream"
p_prod_tbl = "poi_raw_event"
p_trg_tbl = ""
p_dest_map_source = ""
p_expected_dest_map_sha256 = ""
p_source_name = "sgm"
p_crawled_after = "2026-12-10 00:00:00"

# %% cell id=brzinitpure
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any
from urllib.parse import urlsplit, urlunsplit
import uuid

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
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

DEV_BLOB_HOST = "devvisitvnstsg01.blob.core.windows.net"
ENV_CONFIG: dict[str, dict[str, str]] = {
    "dev": {
        "target_ws": "sgr_visitvn_dev",
        "staging_tbl": "brz_init_3rd_crawler_poi_stream",
        "blob_base_url": "https://devvisitvnstsg01.blob.core.windows.net",
        "blob_host": "devvisitvnstsg01.blob.core.windows.net",
        "dest_id_col": "dev_destination_id",
        "strapi_id_col": "dev_strapi_id",
    },
    "stg": {
        "target_ws": "sgr_visitvn_stg",
        "staging_tbl": "brz_init_stg_3rd_crawler_poi_stream",
        "blob_base_url": "https://stgvisitvnstsg01.blob.core.windows.net",
        "blob_host": "stgvisitvnstsg01.blob.core.windows.net",
        "dest_id_col": "stg_destination_id",
        "strapi_id_col": "stg_strapi_id",
    },
    "prd": {
        "target_ws": "sgr_visitvn_prd_batch",
        "staging_tbl": "brz_init_prd_3rd_crawler_poi_stream",
        "blob_base_url": "https://prdvisitvnstsg01.blob.core.windows.net",
        "blob_host": "prdvisitvnstsg01.blob.core.windows.net",
        "dest_id_col": "prd_destination_id",
        "strapi_id_col": "prd_strapi_id",
    },
}
KNOWN_ENV_BLOB_HOSTS: frozenset[str] = frozenset(v["blob_host"] for v in ENV_CONFIG.values())
REQUIRED_DEST_MAP_COLUMNS: tuple[str, ...] = (
    "dev_destination_id",
    "dev_strapi_id",
    "stg_destination_id",
    "stg_strapi_id",
    "prd_destination_id",
    "prd_strapi_id",
)
DEFAULT_DEST_MAP_REL_PATH = "Files/mapping/destination_env_mapping.csv"
MAX_DEST_MAP_ROWS = 500_000
NULL_SENTINELS: frozenset[str] = frozenset({"null", "none", "n/a", "#n/a", "nan", "undefined"})

ALLOWED_STAGING_TARGETS: frozenset[tuple[str, str, str, str]] = frozenset(
    {
        ("sgr_visitvn_dev", "lh_vv_bronze", "dbo", "brz_init_3rd_crawler_poi_stream"),
        ("sgr_visitvn_dev", "lh_vv_bronze", "dbo", "brz_init_stg_3rd_crawler_poi_stream"),
        ("sgr_visitvn_dev", "lh_vv_bronze", "dbo", "brz_init_prd_3rd_crawler_poi_stream"),
    }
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


def validate_target_env(target_env: str) -> str:
    norm = str(target_env or "").strip().lower()
    if norm not in ENV_CONFIG:
        raise ValueError(f"p_target_env must be one of {sorted(ENV_CONFIG)}, got {target_env!r}")
    return norm


def resolve_dest_map_source(
    dest_map_source: str,
    target_env: str,
    src_ws: str,
    bronze_lh: str,
    silver_lh: str,
) -> tuple[str | None, str | None]:
    env = validate_target_env(target_env)
    if env == "dev":
        return None, None
    raw = str(dest_map_source or "").strip()
    if not raw:
        raw = DEFAULT_DEST_MAP_REL_PATH
    lower_raw = raw.lower()
    if ".." in raw or "\\" in raw or "%2e" in lower_raw or "%5c" in lower_raw or "%2f" in lower_raw:
        raise ValueError(f"Unsafe path in p_dest_map_source: {dest_map_source!r}")
    if raw.startswith("Files/"):
        rel = raw[len("Files/") :].strip("/")
        if not rel or raw.endswith("/") or not lower_raw.endswith(".csv"):
            raise ValueError(f"Invalid relative CSV file path in p_dest_map_source: {dest_map_source!r}")
        uri = f"abfss://{src_ws}@onelake.dfs.fabric.microsoft.com/{bronze_lh}.Lakehouse/{raw}"
        return "csv", uri
    if lower_raw.startswith("abfss://"):
        allowed_prefixes = (
            f"abfss://{src_ws}@onelake.dfs.fabric.microsoft.com/{bronze_lh}.Lakehouse/Files/",
            f"abfss://{src_ws}@onelake.dfs.fabric.microsoft.com/{silver_lh}.Lakehouse/Files/",
        )
        matched_prefix = next((p for p in allowed_prefixes if raw.startswith(p)), None)
        if (
            matched_prefix is None
            or not raw[len(matched_prefix) :].strip("/")
            or raw.endswith("/")
            or not lower_raw.endswith(".csv")
        ):
            raise ValueError(f"p_dest_map_source URI is outside allowed OneLake Files CSV scope: {dest_map_source!r}")
        return "csv", raw
    parts = [p.strip().strip("`") for p in raw.split(".")]
    if len(parts) != 4:
        raise ValueError(
            f"p_dest_map_source must be a Files/...csv path, allowed abfss://...csv URI, or 4-part Delta table name, got {dest_map_source!r}"
        )
    ws, lh, sch, tbl = (validate_identifier(p, f"p_dest_map_source[{i}]") for i, p in enumerate(parts))
    if ws != src_ws or lh not in {bronze_lh, silver_lh}:
        raise ValueError(f"p_dest_map_source table {(ws, lh, sch, tbl)} is outside allowed source lakehouse scope")
    return "table", quote_fq(ws, lh, sch, tbl)


def _redact_url_for_log(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme and parts.netloc:
        return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    return url.split("?", 1)[0].split("#", 1)[0]


def _clean_mapping_value(val: Any, label: str, row_num: int) -> str | None:
    clean = _nonblank_str(val)
    if clean is None:
        return None
    if clean.lower() in NULL_SENTINELS:
        raise ValueError(f"Null-sentinel literal {clean!r} in {label} at row {row_num}")
    return clean


def parse_dest_env_mapping_rows(
    rows: list[dict[str, Any]],
    target_env: str,
) -> tuple[dict[str, tuple[str | None, str | None]], dict[str, Any]]:
    env = validate_target_env(target_env)
    if env == "dev":
        return {}, {
            "total_rows": 0,
            "ready_rows": 0,
            "strapi_ready_rows": 0,
            "empty_dest_rows": 0,
            "sha256": None,
        }
    if not rows:
        raise ValueError("Destination environment mapping source is empty")
    env_cfg = ENV_CONFIG[env]
    dest_col = env_cfg["dest_id_col"]
    strapi_col = env_cfg["strapi_id_col"]
    required_set = set(REQUIRED_DEST_MAP_COLUMNS)
    mapping: dict[str, tuple[str | None, str | None]] = {}
    seen_target_dest_ids: set[str] = set()
    ready_rows = 0
    strapi_ready_rows = 0
    empty_dest_rows = 0
    for idx, raw_row in enumerate(rows):
        row_num = idx + 1
        norm_row: dict[str, Any] = {}
        for k, v in raw_row.items():
            nk = str(k).lstrip("\ufeff").strip()
            if nk in norm_row:
                raise ValueError(f"Duplicate column header in destination mapping: {nk!r}")
            norm_row[nk] = v
        if idx == 0:
            missing_cols = [c for c in REQUIRED_DEST_MAP_COLUMNS if c not in norm_row]
            if missing_cols:
                raise ValueError(f"Destination mapping missing required columns: {missing_cols}")
            extra_cols = sorted(set(norm_row.keys()) - required_set)
            if extra_cols:
                raise ValueError(f"Destination mapping contains unexpected extra columns: {extra_cols}")
        dev_id = _clean_mapping_value(norm_row.get("dev_destination_id"), "dev_destination_id", row_num)
        if dev_id is None:
            raise ValueError(f"Blank dev_destination_id in mapping at row {row_num}")
        key = dev_id.lower()
        if key in mapping:
            raise ValueError(f"Duplicate dev_destination_id in destination mapping: {dev_id!r}")
        trg_dest = _clean_mapping_value(norm_row.get(dest_col), dest_col, row_num)
        trg_strapi = _clean_mapping_value(norm_row.get(strapi_col), strapi_col, row_num)
        if trg_dest is None and trg_strapi is not None:
            raise ValueError(
                f"Malformed destination mapping at row {row_num}: {strapi_col} set while {dest_col} is empty"
            )
        if trg_dest is not None:
            trg_key = trg_dest.lower()
            if trg_key == key:
                raise ValueError(f"Cross-env collision: {dest_col} equals dev_destination_id at row {row_num}: {trg_dest!r}")
            if env == "prd":
                stg_dest = _nonblank_str(norm_row.get("stg_destination_id"))
                if stg_dest is not None and trg_key == stg_dest.lower():
                    raise ValueError(
                        f"Cross-env collision: prd_destination_id equals stg_destination_id at row {row_num}: {trg_dest!r}"
                    )
            if trg_key in seen_target_dest_ids:
                raise ValueError(f"Duplicate {dest_col} in destination mapping: {trg_dest!r}")
            seen_target_dest_ids.add(trg_key)
        else:
            empty_dest_rows += 1
        mapping[key] = (trg_dest, trg_strapi)
        if trg_dest is not None and trg_strapi is not None:
            strapi_ready_rows += 1
        if (env == "stg" and trg_dest is not None and trg_strapi is not None) or (
            env == "prd" and trg_dest is not None
        ):
            ready_rows += 1
    digest_payload = "\n".join(
        f"{k}\t{mapping[k][0] or ''}\t{mapping[k][1] or ''}" for k in sorted(mapping.keys())
    ).encode("utf-8")
    digest_sha256 = hashlib.sha256(digest_payload).hexdigest()
    return mapping, {
        "total_rows": len(mapping),
        "ready_rows": ready_rows,
        "strapi_ready_rows": strapi_ready_rows,
        "empty_dest_rows": empty_dest_rows,
        "sha256": digest_sha256,
    }


def rewrite_blob_url(blob_url: str | None, target_env: str = "dev") -> str | None:
    env = validate_target_env(target_env)
    clean = _nonblank_str(blob_url)
    if clean is None:
        return None
    if env == "dev":
        return clean
    parts = urlsplit(clean)
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    expected_host = ENV_CONFIG[env]["blob_host"]
    if scheme not in {"http", "https"} or netloc not in {DEV_BLOB_HOST, expected_host}:
        raise ValueError(f"Unexpected blob_url host for target_env={env}: {_redact_url_for_log(clean)!r}")
    return urlunsplit(("https", expected_host, parts.path, parts.query, parts.fragment))


def validate_blob_url_for_env(blob_url: str | None, target_env: str = "dev") -> str:
    env = validate_target_env(target_env)
    clean = _nonblank_str(blob_url)
    if clean is None:
        return ""
    parts = urlsplit(clean)
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    expected_host = ENV_CONFIG[env]["blob_host"]
    if env in {"stg", "prd"}:
        if scheme != "https" or netloc != expected_host:
            return f"blob_url_host_mismatch:{netloc or _redact_url_for_log(clean)!r}"
    elif netloc in KNOWN_ENV_BLOB_HOSTS and netloc != expected_host:
        return f"blob_url_cross_env_leak:{netloc!r}"
    return ""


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
    target_env: str = "dev",
    dest_map_source: str = "",
    expected_dest_map_sha256: str = "",
) -> dict[str, Any]:
    norm_mode = str(mode or "").strip().upper()
    if norm_mode not in {"DRY_RUN", "RUN"}:
        raise ValueError(f"p_mode must be DRY_RUN or RUN, got {mode!r}")
    env = validate_target_env(target_env)
    env_cfg = ENV_CONFIG[env]
    ensure_flag = to_bool(ensure_ref_exclude)
    exp_map_sha = str(expected_dest_map_sha256 or "").strip().lower()
    if exp_map_sha and not SHA256_RE.fullmatch(exp_map_sha):
        raise ValueError(f"p_expected_dest_map_sha256 must be 64 hex chars, got {expected_dest_map_sha256!r}")
    s_ws = validate_identifier(src_ws, "p_src_ws")
    raw_prod_ws = str(prod_ws or "").strip() or env_cfg["target_ws"]
    p_ws = validate_identifier(raw_prod_ws, "p_prod_ws")
    t_ws = validate_identifier(trg_ws, "p_trg_ws")
    b_lh = validate_identifier(bronze_lh, "p_bronze_lh")
    sv_lh = validate_identifier(silver_lh, "p_silver_lh")
    sch = validate_identifier(schema, "p_schema")
    s_tbl = validate_identifier(src_tbl, "p_src_tbl")
    p_tbl = validate_identifier(prod_tbl, "p_prod_tbl")
    raw_trg_tbl = str(trg_tbl or "").strip() or env_cfg["staging_tbl"]
    t_tbl = validate_identifier(raw_trg_tbl, "p_trg_tbl")
    staging_key = (t_ws, b_lh, sch, t_tbl)
    if staging_key not in ALLOWED_STAGING_TARGETS:
        raise ValueError(f"Target {staging_key} is outside ALLOWED_STAGING_TARGETS")
    ref_key = (t_ws, sv_lh, sch, "ref_poi_exclude_type")
    if ref_key not in ALLOWED_REF_TARGETS:
        raise ValueError(f"Ref target {ref_key} is outside ALLOWED_REF_TARGETS")
    if s_ws != "sgr_visitvn_dev":
        raise ValueError(f"Source workspace {s_ws!r} must be 'sgr_visitvn_dev'")
    if s_tbl != "brz_3rd_crawler_poi_stream":
        raise ValueError(f"Source table {s_tbl!r} must be 'brz_3rd_crawler_poi_stream'")
    if p_tbl != "poi_raw_event":
        raise ValueError(f"Anti-join target table {p_tbl!r} must be 'poi_raw_event'")
    if t_tbl != env_cfg["staging_tbl"]:
        raise ValueError(
            f"Staging table {t_tbl!r} does not match p_target_env={env!r} expected {env_cfg['staging_tbl']!r}"
        )
    if p_ws != env_cfg["target_ws"]:
        raise ValueError(
            f"Target workspace {p_ws!r} does not match p_target_env={env!r} expected {env_cfg['target_ws']!r}"
        )
    dest_map_kind, dest_map_resolved = resolve_dest_map_source(dest_map_source, env, s_ws, b_lh, sv_lh)
    return {
        "mode": norm_mode,
        "target_env": env,
        "trg_tbl": t_tbl,
        "blob_base_url": env_cfg["blob_base_url"],
        "blob_host": env_cfg["blob_host"],
        "dest_map_kind": dest_map_kind,
        "dest_map_source": dest_map_resolved,
        "expected_dest_map_sha256": exp_map_sha,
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


def _parse_dest_items(dest_row: dict[str, Any] | None) -> list[Any] | None:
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
    return parsed


def inspect_destination_mapping_issues(
    dest_row: dict[str, Any] | None,
    target_env: str = "dev",
    dest_env_map: dict[str, tuple[str | None, str | None]] | None = None,
) -> list[tuple[str, str]]:
    env = validate_target_env(target_env)
    if env == "dev" or not dest_row:
        return []
    raw = dest_row.get("destination")
    if isinstance(raw, str):
        raw = raw.strip()
        if not raw:
            return []
        try:
            parsed = json.loads(raw)
        except Exception:
            return [("<invalid_json>", "invalid_destination_json")]
    else:
        parsed = raw
    if not parsed or not isinstance(parsed, list):
        return []
    issues: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    lookup = dest_env_map or {}
    has_any_prd_dest = env == "prd" and any(_nonblank_str(d) is not None for d, _ in lookup.values())
    for item in parsed:
        if not isinstance(item, dict):
            continue
        dev_id = _nonblank_str(item.get("id"))
        if dev_id is None:
            pair = ("<blank>", "blank_dev_dest_id")
        else:
            entry = lookup.get(dev_id.lower())
            if entry is None:
                pair = (dev_id, "not_in_map")
            else:
                mapped_dest, mapped_strapi = entry
                if env == "stg":
                    if _nonblank_str(mapped_dest) is None or _nonblank_str(mapped_strapi) is None:
                        pair = (dev_id, "empty_target_cols")
                    else:
                        continue
                else:
                    if not has_any_prd_dest:
                        pair = (dev_id, "empty_target_cols")
                    elif _nonblank_str(mapped_dest) is None and _nonblank_str(mapped_strapi) is not None:
                        pair = (dev_id, "empty_target_cols")
                    else:
                        continue
        if pair not in seen:
            seen.add(pair)
            issues.append(pair)
    return issues


def has_prd_missing_destination(
    dest_row: dict[str, Any] | None,
    target_env: str = "dev",
    dest_env_map: dict[str, tuple[str | None, str | None]] | None = None,
) -> bool:
    env = validate_target_env(target_env)
    if env != "prd":
        return False
    try:
        parsed = _parse_dest_items(dest_row)
    except Exception:
        return False
    if not parsed:
        return False
    lookup = dest_env_map or {}
    if not any(_nonblank_str(d) is not None for d, _ in lookup.values()):
        return False
    for item in parsed:
        if not isinstance(item, dict):
            continue
        dev_dest_id = _nonblank_str(item.get("id"))
        if dev_dest_id is None:
            continue
        entry = lookup.get(dev_dest_id.lower())
        if entry is not None and _nonblank_str(entry[0]) is None:
            return True
    return False


def build_destination_extra_infos(
    dest_row: dict[str, Any] | None,
    target_env: str = "dev",
    dest_env_map: dict[str, tuple[str | None, str | None]] | None = None,
) -> list[dict[str, Any]] | None:
    env = validate_target_env(target_env)
    parsed = _parse_dest_items(dest_row)
    if not parsed:
        return None
    out: list[dict[str, Any]] = []
    lookup = dest_env_map or {}
    has_any_prd_dest = env == "prd" and any(_nonblank_str(d) is not None for d, _ in lookup.values())
    for item in parsed:
        if not isinstance(item, dict):
            continue
        dev_dest_id = _nonblank_str(item.get("id"))
        if env == "dev":
            dest_id = dev_dest_id
            strapi_id = _nonblank_str(item.get("strapi_document_id"))
        elif env == "stg":
            if dev_dest_id is None:
                raise ValueError(f"Missing dev destinationId for target_env={env}")
            entry = lookup.get(dev_dest_id.lower())
            if entry is None:
                raise ValueError(f"Unmapped dev destinationId for target_env={env}: {dev_dest_id!r}")
            dest_id = _nonblank_str(entry[0])
            strapi_id = _nonblank_str(entry[1])
            if dest_id is None or strapi_id is None:
                raise ValueError(f"Incomplete destination mapping for target_env={env}: {dev_dest_id!r}")
        else:
            if not has_any_prd_dest:
                raise ValueError("Incomplete destination mapping for target_env=prd: no prd_destination_id populated")
            if dev_dest_id is None:
                raise ValueError("Missing dev destinationId for target_env=prd")
            entry = lookup.get(dev_dest_id.lower())
            if entry is None:
                raise ValueError(f"Unmapped dev destinationId for target_env=prd: {dev_dest_id!r}")
            dest_id = _nonblank_str(entry[0])
            strapi_id = _nonblank_str(entry[1])
            if dest_id is None:
                if strapi_id is not None:
                    raise ValueError(f"Incomplete destination mapping for target_env=prd: {dev_dest_id!r}")
                return None
        out.append(
            {
                "destinationId": dest_id,
                "kind": _nonblank_str(item.get("kind")),
                "level": _nonblank_str(item.get("level")),
                "name": _nonblank_str(item.get("name")),
                "status": _nonblank_str(item.get("status")),
                "strapiDestinationIds": strapi_id,
            }
        )
    return out if out else None


def build_poi_address(
    src: dict[str, Any],
    dest_row: dict[str, Any] | None,
    target_env: str = "dev",
    dest_env_map: dict[str, tuple[str | None, str | None]] | None = None,
) -> dict[str, Any]:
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
    dest_extra = build_destination_extra_infos(dest_row, target_env=target_env, dest_env_map=dest_env_map)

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
    elif has_prd_missing_destination(dest_row, target_env=target_env, dest_env_map=dest_env_map):
        out["destination_extra_infos"] = None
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


def build_poi_media(src: dict[str, Any], target_env: str = "dev") -> list[dict[str, Any]]:
    photos = src.get("photos")
    if not isinstance(photos, list):
        return []
    out: list[dict[str, Any]] = []
    for idx, ph in enumerate(photos):
        if not isinstance(ph, dict):
            continue
        photo_api_uri = _nonblank_str(ph.get("name"))
        raw_blob_url = _nonblank_str(ph.get("blob_url"))
        blob_url = rewrite_blob_url(raw_blob_url, target_env)
        attrs = ph.get("authorAttributions")
        photographer = ""
        if isinstance(attrs, list) and attrs and isinstance(attrs[0], dict):
            photographer = _nonblank_str(attrs[0].get("displayName")) or ""
        out.append(
            {
                "media_id": extract_media_id(raw_blob_url, photo_api_uri),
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
    target_env: str = "dev",
    dest_env_map: dict[str, tuple[str | None, str | None]] | None = None,
) -> str:
    src = json.loads(src_payload_json)
    sector = _nonblank_str(entity_sector) or "other"
    category = _nonblank_str(entity_category)
    poi_name = extract_text(src.get("displayName")) or ""
    poi_name_norm = poi_name.lower()
    raw_types = [str(t) for t in (src.get("types") or []) if t is not None]
    operating_status = map_operating_status(src.get("businessStatus"))
    price_level, poi_price = build_poi_price(src)
    poi_address = build_poi_address(src, dest_row, target_env=target_env, dest_env_map=dest_env_map)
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
        "poi_media": build_poi_media(src, target_env=target_env),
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
    diff_cols = [c for c in non_keys if c not in {"crawled_at", "ingested_date"}]
    diff_pred = " OR ".join(f"NOT (t.`{c}` <=> s.`{c}`)" for c in diff_cols)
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


def validate_staging_post_merge_history(
    hist_rows: list[dict[str, Any]],
    staging_before: int | None,
    stg_after_ver: int,
) -> tuple[int, dict[str, Any]]:
    if staging_before is not None and stg_after_ver == staging_before:
        after = [h for h in hist_rows if int(h["version"]) > staging_before]
        if after:
            raise RuntimeError(f"Unexpected staging commit after staging_before={staging_before}: {after}")
        return staging_before, {"noop": True}
    min_ver = (staging_before + 1) if staging_before is not None else 0
    after = sorted(
        (h for h in hist_rows if int(h["version"]) >= min_ver),
        key=lambda h: int(h["version"]),
    )
    if not after:
        raise RuntimeError(f"No Delta commit found on staging at or after version={min_ver}")
    if staging_before is not None:
        first = after[0]
        if int(first["version"]) != staging_before + 1 or str(first.get("operation") or "").upper() != "MERGE":
            raise RuntimeError(f"Expected staging MERGE at version={staging_before + 1}, got {first}")
        for extra in after[1:]:
            if str(extra.get("operation") or "").upper() != "OPTIMIZE":
                raise RuntimeError(f"Unexpected concurrent staging commit after MERGE: {extra}")
        return int(first["version"]), dict(first.get("operationMetrics") or {})
    merge_entries = [h for h in after if str(h.get("operation") or "").upper() == "MERGE"]
    if len(merge_entries) != 1:
        raise RuntimeError(f"Expected exactly 1 initial staging MERGE commit, got {merge_entries}")
    for h in after:
        op = str(h.get("operation") or "").upper()
        if op not in {"CREATE TABLE", "CREATE TABLE AS SELECT", "MERGE", "OPTIMIZE"}:
            raise RuntimeError(f"Unexpected concurrent commit during initial staging creation: {h}")
    return int(merge_entries[0]["version"]), dict(merge_entries[0].get("operationMetrics") or {})


def validate_staging_post_delete_history(
    hist_rows: list[dict[str, Any]],
    staging_before: int,
    stg_after_ver: int,
) -> tuple[int, dict[str, Any]]:
    after = sorted(
        (h for h in hist_rows if int(h["version"]) > staging_before),
        key=lambda h: int(h["version"]),
    )
    if not after:
        raise RuntimeError(f"No Delta DELETE commit found on staging after staging_before={staging_before}")
    first = after[0]
    first_ver = int(first["version"])
    if first_ver != staging_before + 1 or str(first.get("operation") or "").upper() != "DELETE":
        raise RuntimeError(f"Expected staging DELETE at version={staging_before + 1}, got {first}")
    for extra in after[1:]:
        if str(extra.get("operation") or "").upper() != "OPTIMIZE":
            raise RuntimeError(f"Unexpected concurrent staging commit after DELETE: {extra}")
    if stg_after_ver < first_ver:
        raise RuntimeError(f"stg_after_ver={stg_after_ver} < delete_ver={first_ver}")
    return first_ver, dict(first.get("operationMetrics") or {})


# %% cell id=brzinitmain
if "spark" in globals():
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql.types import ArrayType, IntegerType, StringType, StructField, StructType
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
        p_target_env,
        p_dest_map_source,
        p_expected_dest_map_sha256,
    )
    mode = cfg["mode"]
    target_env = cfg["target_env"]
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

    input_versions: dict[str, int | None] = {
        "src": _latest_version(src_fq, required=True),
        "prod": _latest_version(prod_fq, required=True),
        "entity": _latest_version(entity_fq, required=True),
        "destination": _latest_version(dest_fq, required=True),
        "info": _latest_version(info_fq, required=True),
        "dict": _latest_version(dict_fq, required=True),
        "ref_exclude": _latest_version(ref_fq, required=False),
        "staging_before": _latest_version(trg_fq, required=False),
        "dest_map": None,
    }

    dest_env_map: dict[str, tuple[str | None, str | None]] = {}
    dest_map_stats: dict[str, Any] = {
        "total_rows": 0,
        "ready_rows": 0,
        "strapi_ready_rows": 0,
        "empty_dest_rows": 0,
        "sha256": None,
    }
    if target_env in {"stg", "prd"}:
        map_kind = cfg["dest_map_kind"]
        map_src = cfg["dest_map_source"]
        if map_kind == "csv":
            map_df = spark.read.option("header", "true").option("mode", "FAILFAST").csv(map_src)
        else:
            map_ver = _latest_version(map_src, required=True)
            input_versions["dest_map"] = map_ver
            map_df = spark.sql(f"SELECT * FROM {map_src} VERSION AS OF {map_ver}")
        raw_cols = [c.lstrip("\ufeff").strip() for c in map_df.columns]
        if len(raw_cols) != len(set(raw_cols)):
            raise RuntimeError(f"Duplicate columns in destination mapping source {map_src}: {raw_cols}")
        if set(raw_cols) != set(REQUIRED_DEST_MAP_COLUMNS):
            raise RuntimeError(
                f"Destination mapping header mismatch in {map_src}: got {raw_cols}, expected {list(REQUIRED_DEST_MAP_COLUMNS)}"
            )
        collected_map_rows = map_df.limit(MAX_DEST_MAP_ROWS + 1).collect()
        if len(collected_map_rows) > MAX_DEST_MAP_ROWS:
            raise RuntimeError(
                f"Destination mapping row count exceeds MAX_DEST_MAP_ROWS={MAX_DEST_MAP_ROWS}"
            )
        map_rows = [r.asDict(recursive=True) for r in collected_map_rows]
        dest_env_map, dest_map_stats = parse_dest_env_mapping_rows(map_rows, target_env)
        if cfg["expected_dest_map_sha256"] and dest_map_stats["sha256"] != cfg["expected_dest_map_sha256"]:
            raise RuntimeError(
                f"dest_map_sha256 mismatch: {dest_map_stats['sha256']} != expected {cfg['expected_dest_map_sha256']}"
            )
    valid_target_dest_pairs: frozenset[tuple[str, str | None]] = frozenset(
        (trg_dest, trg_strapi)
        for trg_dest, trg_strapi in dest_env_map.values()
        if trg_dest is not None and (target_env == "prd" or trg_strapi is not None)
    )

    src_df = spark.sql(f"SELECT * FROM {src_fq} VERSION AS OF {input_versions['src']}")
    _assert_outer_schema(src_df, "Source")
    prod_df = spark.sql(f"SELECT * FROM {prod_fq} VERSION AS OF {input_versions['prod']}")
    _assert_outer_schema(prod_df, "PROD target")
    if input_versions["staging_before"] is not None:
        stg_pre = spark.sql(f"SELECT * FROM {trg_fq} VERSION AS OF {input_versions['staging_before']}")
        _assert_outer_schema(stg_pre, "Existing staging")

    ref_needs_seed = False
    if not ref_table_exists:
        ref_needs_seed = True
        exclude_set = frozenset(EXCLUDE_TYPES)
    else:
        ref_is_empty = (
            spark.sql(f"SELECT 1 FROM {ref_fq} VERSION AS OF {input_versions['ref_exclude']} LIMIT 1").count() == 0
        )
        if ref_is_empty and cfg["ensure_ref_exclude"]:
            ref_needs_seed = True
            exclude_set = frozenset(EXCLUDE_TYPES)
        else:
            exclude_set = _verify_ref_rows(ref_fq, input_versions["ref_exclude"])

    persisted_dfs: list[Any] = []
    broadcasts: list[Any] = []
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
            delete_metrics: dict[str, Any] = {}
            if mode == "RUN" and input_versions["staging_before"] is not None and stale_staging_cnt > 0:
                if _latest_version(trg_fq, required=False) != input_versions["staging_before"]:
                    raise RuntimeError(f"Concurrent write detected on staging {trg_fq} before DELETE")
                spark.sql(f"DELETE FROM {trg_fq}")
                stg_after_ver = _latest_version(trg_fq, required=True)
                del_hist = [r.asDict() for r in spark.sql(f"DESCRIBE HISTORY {trg_fq} LIMIT 100").collect()]
                _, delete_metrics = validate_staging_post_delete_history(
                    del_hist,
                    input_versions["staging_before"],
                    stg_after_ver,
                )
                remaining_cnt = spark.sql(f"SELECT * FROM {trg_fq} VERSION AS OF {stg_after_ver}").count()
                if remaining_cnt != 0:
                    raise RuntimeError(f"Staging {trg_fq}@{stg_after_ver} still has {remaining_cnt} rows after DELETE")
                status = "CLEARED_STALE_STAGING"
            else:
                stg_after_ver = input_versions["staging_before"]
                status = "NOOP_EMPTY_ELIGIBLE"
            summary = {
                "mode": mode,
                "target_env": target_env,
                "trg_fq": trg_fq,
                "prod_fq": prod_fq,
                "dest_map_source": cfg["dest_map_source"],
                "dest_map_sha256": dest_map_stats["sha256"],
                "dest_map_total_rows": dest_map_stats["total_rows"],
                "dest_map_ready_rows": dest_map_stats["ready_rows"],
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
                "domain_err_cnt": 0,
                "domain_err_samples": [],
                "missing_dest_poi_cnt": 0,
                "missing_dest_id_cnt": 0,
                "missing_dest_id_samples": [],
                "unparsed_time_cnt": 0,
                "unparsed_cost_cnt": 0,
                "missing_lang_counts": {"vi": 0, "en": 0, "ko": 0},
                "media_sha1_fallback_cnt": 0,
                "stale_staging_cnt": stale_staging_cnt,
                "delete_metrics": delete_metrics,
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
        bc_dest_map = spark.sparkContext.broadcast(dest_env_map)
        bc_valid_trg_dest_pairs = spark.sparkContext.broadcast(valid_target_dest_pairs)
        broadcasts.extend([bc_rules, bc_dest_map, bc_valid_trg_dest_pairs])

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
                target_env=target_env,
                dest_env_map=bc_dest_map.value,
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
                StructField("missing_dest_entries", ArrayType(StringType()), False),
                StructField("prd_nulled_dest", IntegerType(), False),
            ]
        )

        def _preflight_check(
            src_json: str,
            dest_row: Any,
            info_map: Any,
        ) -> tuple[str, int, int, int, int, int, int, list[str], int]:
            errs: list[str] = []
            d_dict = dest_row.asDict(recursive=True) if dest_row is not None else None
            i_dict: dict[str, dict[str, Any]] | None = None
            if info_map is not None:
                i_dict = {k: v.asDict(recursive=True) for k, v in info_map.items()}
            try:
                src = json.loads(src_json)
            except Exception as exc:
                return (f"src_json:{exc}", 0, 0, 1, 1, 1, 0, [], 0)
            bs = str(src.get("businessStatus") or "").strip().upper()
            if bs not in OPERATING_STATUS_MAP:
                errs.append(f"businessStatus:{src.get('businessStatus')!r}")
            reg_sec = src.get("regularSecondaryOpeningHours")
            cur_sec = src.get("currentSecondaryOpeningHours")
            if (isinstance(reg_sec, list) and reg_sec) or (isinstance(cur_sec, list) and cur_sec):
                errs.append("secondary_hours_non_empty")
            if target_env in {"stg", "prd"}:
                photos = src.get("photos")
                if isinstance(photos, list):
                    for ph in photos:
                        if not isinstance(ph, dict):
                            continue
                        burl = _nonblank_str(ph.get("blob_url"))
                        if burl is not None:
                            try:
                                rewrite_blob_url(burl, target_env)
                            except Exception as exc:
                                errs.append(f"blob_url:{exc}")
                                break
            dest_issues = inspect_destination_mapping_issues(d_dict, target_env, bc_dest_map.value)
            missing_dest_entries = sorted({f"{reason}:{dev_id.lower()}" for dev_id, reason in dest_issues})
            if missing_dest_entries:
                errs.append(f"dest_map:{','.join(missing_dest_entries[:5])}")
            prd_nulled_dest = 1 if has_prd_missing_destination(d_dict, target_env, bc_dest_map.value) else 0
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
                missing_dest_entries,
                prd_nulled_dest,
            )

        preflight_udf = F.udf(_preflight_check, preflight_schema)

        checked = (
            joined.withColumn("_preflight", preflight_udf("normalized_payload", "_dest_struct", "_info_map"))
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
            F.sum(F.col("_preflight.prd_nulled_dest")).alias("prd_nulled_dest_poi_cnt"),
        ).first()
        unparsed_time_cnt = int(agg_row["unparsed_time_cnt"] or 0) if agg_row is not None else 0
        unparsed_cost_cnt = int(agg_row["unparsed_cost_cnt"] or 0) if agg_row is not None else 0
        missing_lang_counts = {
            "vi": int(agg_row["missing_vi"] or 0) if agg_row is not None else 0,
            "en": int(agg_row["missing_en"] or 0) if agg_row is not None else 0,
            "ko": int(agg_row["missing_ko"] or 0) if agg_row is not None else 0,
        }
        media_sha1_fallback_cnt = int(agg_row["media_sha1_fallback_cnt"] or 0) if agg_row is not None else 0
        prd_nulled_dest_poi_cnt = int(agg_row["prd_nulled_dest_poi_cnt"] or 0) if agg_row is not None else 0

        missing_dest_rows = checked.where(F.size(F.col("_preflight.missing_dest_entries")) > 0)
        missing_dest_poi_cnt = missing_dest_rows.count()
        missing_dest_id_cnt = 0
        missing_dest_id_samples: list[dict[str, Any]] = []
        if missing_dest_poi_cnt > 0:
            missing_grouped = (
                missing_dest_rows.select(F.explode(F.col("_preflight.missing_dest_entries")).alias("_entry"))
                .groupBy("_entry")
                .count()
            )
            missing_dest_id_cnt = missing_grouped.count()
            for r in missing_grouped.orderBy(F.col("count").desc(), F.col("_entry").asc()).limit(50).collect():
                raw_entry = str(r["_entry"])
                reason, _, dev_id = raw_entry.partition(":")
                missing_dest_id_samples.append(
                    {
                        "dev_destination_id": dev_id,
                        "reason": reason,
                        "poi_count": int(r["count"]),
                    }
                )

        domain_err_rows = checked.where(F.col("_domain_err") != "")
        domain_err_cnt = domain_err_rows.count()
        domain_err_samples = [
            {"source_id": r["source_id"], "err": r["_domain_err"]}
            for r in domain_err_rows.select("source_id", "_domain_err").limit(5).collect()
        ]

        if domain_err_cnt > 0:
            if mode == "RUN":
                raise RuntimeError(
                    f"I16 domain/mapping gate failed on {domain_err_cnt} rows "
                    f"(target_env={target_env}, missing_dest_poi_cnt={missing_dest_poi_cnt}, "
                    f"missing_dest_id_cnt={missing_dest_id_cnt}, missing_dest_samples={missing_dest_id_samples[:10]}): "
                    f"{domain_err_samples}"
                )
            dry_fail = {
                "mode": mode,
                "target_env": target_env,
                "trg_fq": trg_fq,
                "prod_fq": prod_fq,
                "dest_map_source": cfg["dest_map_source"],
                "dest_map_sha256": dest_map_stats["sha256"],
                "dest_map_total_rows": dest_map_stats["total_rows"],
                "dest_map_ready_rows": dest_map_stats["ready_rows"],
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
                "missing_dest_poi_cnt": missing_dest_poi_cnt,
                "missing_dest_id_cnt": missing_dest_id_cnt,
                "missing_dest_id_samples": missing_dest_id_samples,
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
            if obj.get("source") != "GOOGLE":
                return f"source_mismatch:{obj.get('source')!r}"
            media_list = obj.get("poi_media")
            if not isinstance(media_list, list):
                return "invalid_poi_media"
            for m in media_list:
                if not isinstance(m, dict):
                    return "invalid_poi_media_item"
                b_err = validate_blob_url_for_env(m.get("blob_url"), target_env)
                if b_err:
                    return b_err
            addr = obj.get("poi_address")
            if not isinstance(addr, dict):
                return "invalid_poi_address"
            if target_env in {"stg", "prd"}:
                dest_infos = addr.get("destination_extra_infos")
                if dest_infos is not None:
                    if not isinstance(dest_infos, list):
                        return "invalid_dest_extra_infos"
                    valid_pairs = bc_valid_trg_dest_pairs.value
                    for d_item in dest_infos:
                        if not isinstance(d_item, dict):
                            return "invalid_dest_extra_item"
                        raw_d = d_item.get("destinationId")
                        raw_s = d_item.get("strapiDestinationIds")
                        d_id = raw_d.strip() if isinstance(raw_d, str) else ""
                        if target_env == "stg":
                            s_id: str | None = raw_s.strip() if isinstance(raw_s, str) else ""
                            if not d_id or not s_id or (d_id, s_id) not in valid_pairs:
                                return f"dest_extra_env_mismatch:{d_id!r}"
                        else:
                            if raw_s is None:
                                s_id = None
                            elif isinstance(raw_s, str) and raw_s.strip():
                                s_id = raw_s.strip()
                            else:
                                return f"dest_extra_env_mismatch:{d_id!r}"
                            if not d_id or (d_id, s_id) not in valid_pairs:
                                return f"dest_extra_env_mismatch:{d_id!r}"
            return ""

        val_udf = F.udf(_validate_row_json, StringType())
        bad_json = out_df.withColumn("_err", val_udf("normalized_payload", "source_id")).where(F.col("_err") != "")
        bad_sample = [r.asDict() for r in bad_json.select("source_id", "_err").limit(5).collect()]
        if bad_sample:
            raise RuntimeError(f"Pre-write JSON gate failed: {bad_sample}")

        if mode == "DRY_RUN":
            summary = {
                "mode": mode,
                "target_env": target_env,
                "trg_fq": trg_fq,
                "prod_fq": prod_fq,
                "dest_map_source": cfg["dest_map_source"],
                "dest_map_sha256": dest_map_stats["sha256"],
                "dest_map_total_rows": dest_map_stats["total_rows"],
                "dest_map_ready_rows": dest_map_stats["ready_rows"],
                "dest_map_strapi_ready_rows": dest_map_stats["strapi_ready_rows"],
                "dest_map_empty_dest_rows": dest_map_stats["empty_dest_rows"],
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
                "missing_dest_poi_cnt": 0,
                "missing_dest_id_cnt": 0,
                "missing_dest_id_samples": [],
                "prd_nulled_dest_poi_cnt": prd_nulled_dest_poi_cnt,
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

        if cfg["ensure_ref_exclude"] and ref_needs_seed:
            spark.sql(_ref_ddl(ref_fq))
            spark.sql(build_ref_seed_merge_sql(ref_fq))
            ref_table_exists = True
            input_versions["ref_exclude"] = _latest_version(ref_fq, required=True)
            _verify_ref_rows(ref_fq, input_versions["ref_exclude"])

        if _latest_version(trg_fq, required=False) != input_versions["staging_before"]:
            raise RuntimeError(f"Concurrent write detected on staging {trg_fq} before MERGE")
        spark.sql(_staging_ddl(trg_fq))
        stg_existing = spark.table(trg_fq)
        _assert_outer_schema(stg_existing, "Staging")

        applied_crawled_at, applied_ingested_date = format_run_timestamps()
        out_stamped = out_df.withColumn("crawled_at", F.lit(applied_crawled_at)).withColumn(
            "ingested_date", F.lit(applied_ingested_date)
        )
        view_name = f"_v_{cfg['trg_tbl']}"
        out_stamped.createOrReplaceTempView(view_name)
        spark.sql(build_staging_merge_sql(trg_fq, view_name))

        stg_after_ver = _latest_version(trg_fq, required=True)
        hist_rows = [r.asDict() for r in spark.sql(f"DESCRIBE HISTORY {trg_fq} LIMIT 100").collect()]
        merge_ver, metrics = validate_staging_post_merge_history(
            hist_rows,
            input_versions["staging_before"],
            stg_after_ver,
        )
        summary = {
            "mode": mode,
            "target_env": target_env,
            "trg_fq": trg_fq,
            "prod_fq": prod_fq,
            "dest_map_source": cfg["dest_map_source"],
            "dest_map_sha256": dest_map_stats["sha256"],
            "dest_map_total_rows": dest_map_stats["total_rows"],
            "dest_map_ready_rows": dest_map_stats["ready_rows"],
            "dest_map_strapi_ready_rows": dest_map_stats["strapi_ready_rows"],
            "dest_map_empty_dest_rows": dest_map_stats["empty_dest_rows"],
            "status": "APPLIED",
            "ref_table_missing": False,
            "seed_history_recorded": False,
            "input_versions": input_versions,
            "staging_version_merge": merge_ver,
            "staging_version_after": stg_after_ver,
            "applied_crawled_at": applied_crawled_at,
            "applied_ingested_date": applied_ingested_date,
            "deduped_cnt": deduped_cnt,
            "net_new_cnt": net_new_cnt,
            "excluded_by_kind": excl_by_kind,
            "excluded_by_sector": excl_by_sector,
            "excluded_by_type": excl_by_type,
            "eligible_cnt": eligible_cnt,
            "domain_err_cnt": 0,
            "domain_err_samples": [],
            "missing_dest_poi_cnt": 0,
            "missing_dest_id_cnt": 0,
            "missing_dest_id_samples": [],
            "prd_nulled_dest_poi_cnt": prd_nulled_dest_poi_cnt,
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
        for bc in reversed(broadcasts):
            try:
                bc.unpersist()
            except Exception:
                pass
        for pdf in reversed(persisted_dfs):
            try:
                pdf.unpersist()
            except Exception:
                pass
