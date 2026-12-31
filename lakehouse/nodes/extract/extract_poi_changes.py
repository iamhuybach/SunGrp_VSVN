# ADR-0010
FABRIC_NOTEBOOK_NAME = 'NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV'
FABRIC_NOTEBOOK_KIND = 'extract'
FABRIC_RUN_LIBRARY = 'NB_LIB_EXTRACT_RAWDATA'

# %% parameters id=poichg01
pl_name                 = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00"
run_id                  = ""
src_schema              = "lh_vv_bronze.dbo"
src_tbl                 = "brz_poi_changes_events_ver2"
allow_full_scan         = False
max_parallel            = 1
max_retries             = 1
table_filter            = ""
full_reload             = False
dry_run                 = False
stop_on_failure         = False
cast_null_policy        = "FAIL"
running_timeout_minutes = 60

# %% cell id=poichg02
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import math
import re
import time
import uuid

from pyspark import StorageLevel
from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

TARGET_SCHEMA = "lh_vv_silver.dbo"
TARGET_TABLE = "slv_poi_change_field_override"
TARGET_FQ = f"{TARGET_SCHEMA}.{TARGET_TABLE}"

REQUIRED_RAW_COLS = (
    "actor",
    "poiId",
    "entity",
    "source",
    "changes",
    "eventId",
    "eventType",
    "occurredAt",
    "schemaVersion",
)
OPTIONAL_RAW_COLS = ("version", "lang", "deleted", "correlationId")
IGNORED_PG_ONLY_FIELDS = frozenset({
    "cdn_url",
    "file_id",
    "width_px",
    "height_px",
    "blur_hash",
    "mime_type",
    "cover_cdn_url",
    "cover_file_id",
    "cover_blur_hash",
    "cover_width_px",
    "cover_height_px",
    "cover_mime_type",
})

ENTITY_PK_COLS = {
    "srv_poi_info": ("poi_id",),
    "srv_poi_multi_lang": ("poi_id", "lang"),
    "srv_poi_media_gallery": ("media_id", "poi_id"),
    "srv_poi_amenity": ("poi_id", "amenity_group", "amenity", "lang"),
    "srv_poi_review": ("review_id",),
}

ENTITY_FIELD_TYPES = {
    "srv_poi_info": {
        "poi_name": "string",
        "source_name": "string",
        "source_id": "string",
        "business_sector": "string",
        "business_category": "string",
        "subcategory_tags": "string",
        "destination_id": "string",
        "destination_portal_id": "string",
        "destination_name": "string",
        "full_address": "string",
        "old_address": "string",
        "street": "string",
        "ward": "string",
        "district": "string",
        "city": "string",
        "country_code": "string",
        "postal_code": "string",
        "lat": "double",
        "lng": "double",
        "phone": "string",
        "email": "string",
        "website_url": "string",
        "operating_status": "string",
        "is_verified": "boolean",
        "is_recommended": "boolean",
        "is_bookable": "boolean",
        "is_active": "boolean",
        "booking_status": "string",
        "booking_method": "string",
        "booking_url": "string",
        "partner_id": "string",
        "operating_hours": "string",
        "holiday_exceptions": "string",
        "rating_overall": "decimal(4,2)",
        "rating_count": "int",
        "review_count": "int",
        "price_level": "int",
        "price_min": "decimal(18,2)",
        "price_max": "decimal(18,2)",
        "cover_id": "string",
        "cover_blob_url": "string",
        "deleted_at": "timestamp",
    },
    "srv_poi_multi_lang": {
        "poi_name": "string",
        "source_name": "string",
        "time_to_spend": "string",
        "best_time": "string",
        "cost": "string",
        "description": "string",
        "experience": "string",
        "story": "string",
        "local_tips": "string",
        "review_summary": "string",
        "business_sector_label": "string",
        "business_category_label": "string",
        "deleted_at": "timestamp",
    },
    "srv_poi_media_gallery": {
        "source_name": "string",
        "photo_api_uri": "string",
        "display_order": "int",
        "photographer": "string",
        "blob_url": "string",
        "thumbnail_url": "string",
        "is_cover": "boolean",
        "is_active": "boolean",
        "deleted_at": "timestamp",
    },
    "srv_poi_amenity": {
        "business_sector": "string",
        "category_group": "string",
        "category_group_label": "string",
        "amenity_group_label": "string",
        "amenity_label": "string",
        "deleted_at": "timestamp",
    },
    "srv_poi_review": {
        "poi_id": "string",
        "rating_overall": "decimal(4,2)",
        "rating_count": "bigint",
        "title": "string",
        "review_text": "string",
        "rating": "decimal(4,2)",
        "review_date": "string",
        "author_name": "string",
        "source_name": "string",
        "deleted_at": "timestamp",
    },
}

SUPPORTED_ENTITIES = tuple(ENTITY_FIELD_TYPES.keys())
ISO_INSTANT_REGEX = (
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})"
    r"(?:\.([0-9]+))?(Z|[+-][0-9]{2}:[0-9]{2})$"
)
ISO_INSTANT_COMPILED = re.compile(ISO_INSTANT_REGEX)
INT_MIN, INT_MAX = -2147483648, 2147483647
BIGINT_MIN, BIGINT_MAX = -9223372036854775808, 9223372036854775807
DECIMAL_LIMITS = {
    "decimal(4,2)": (4, 2),
    "decimal(18,2)": (18, 2),
}
DOUBLE_TEXT_REGEX = r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$"
DOUBLE_TEXT_COMPILED = re.compile(DOUBLE_TEXT_REGEX)

OVERRIDE_COLS = (
    "entity",
    "record_key",
    "field_name",
    "poi_id",
    "lang",
    "media_id",
    "amenity_group",
    "amenity",
    "review_id",
    "field_value",
    "is_explicit_null",
    "event_type",
    "source",
    "schema_version",
    "event_id",
    "occurred_at_raw",
    "occurred_at_ts",
    "occurred_at_ns_rem",
    "ingest_timestamp",
    "actor_json",
    "correlation_id",
    "_src_version",
)

try:
    NB_NAME = notebookutils.runtime.context.get("currentNotebookName") or FABRIC_NOTEBOOK_NAME
except Exception:
    NB_NAME = FABRIC_NOTEBOOK_NAME

# %% cell id=poichg03
def parse_iso_instant_ns_rem(raw: str):
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    m = ISO_INSTANT_COMPILED.fullmatch(text)
    if not m:
        return None
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hour, minute, second = int(m.group(4)), int(m.group(5)), int(m.group(6))
    try:
        datetime(year, month, day, hour, minute, second)
    except ValueError:
        return None
    tz = m.group(8)
    if tz != "Z":
        tzh, tzm = int(tz[1:3]), int(tz[4:6])
        if not (0 <= tzh <= 18 and 0 <= tzm <= 59 and (tzh * 60 + tzm) <= 18 * 60):
            return None
    frac = m.group(7) or ""
    if len(frac) > 6:
        return int(frac.ljust(9, "0")[6:9])
    return 0

def validate_field_value_pure(raw_val, is_null: bool, spark_type: str):
    if is_null:
        return True, None, None
    if raw_val is None:
        return False, None, "non-null flag with None value"
    text = str(raw_val)
    trimmed = text.strip()
    if spark_type == "string":
        return True, text, None
    if spark_type == "boolean":
        low = trimmed.lower()
        if low in ("true", "false"):
            return True, low, None
        return False, None, f"expected boolean, got {trimmed[:60]!r}"
    if spark_type == "int":
        if re.fullmatch(r"[+-]?[0-9]+", trimmed):
            val = int(trimmed)
            if INT_MIN <= val <= INT_MAX:
                return True, str(val), None
        return False, None, f"expected int, got {trimmed[:60]!r}"
    if spark_type == "bigint":
        if re.fullmatch(r"[+-]?[0-9]+", trimmed):
            val = int(trimmed)
            if BIGINT_MIN <= val <= BIGINT_MAX:
                return True, str(val), None
        return False, None, f"expected bigint, got {trimmed[:60]!r}"
    if spark_type == "double":
        if not DOUBLE_TEXT_COMPILED.fullmatch(trimmed):
            return False, None, f"expected double, got {trimmed[:60]!r}"
        try:
            fval = float(trimmed)
        except ValueError:
            return False, None, f"expected double, got {trimmed[:60]!r}"
        if not math.isfinite(fval):
            return False, None, f"expected finite double, got {trimmed[:60]!r}"
        return True, trimmed, None
    if spark_type in DECIMAL_LIMITS:
        prec, scale = DECIMAL_LIMITS[spark_type]
        if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", trimmed):
            return False, None, f"expected {spark_type}, got {trimmed[:60]!r}"
        try:
            dval = Decimal(trimmed)
        except InvalidOperation:
            return False, None, f"expected {spark_type}, got {trimmed[:60]!r}"
        if not dval.is_finite():
            return False, None, f"expected finite {spark_type}, got {trimmed[:60]!r}"
        rounded = dval.quantize(Decimal(10) ** (-scale), rounding=ROUND_HALF_UP)
        int_digits = prec - scale
        if abs(rounded) >= Decimal(10) ** int_digits:
            return False, None, f"{spark_type} overflow: {trimmed[:60]!r}"
        return True, trimmed, None
    if spark_type == "timestamp":
        if parse_iso_instant_ns_rem(trimmed) is not None:
            return True, trimmed, None
        return False, None, f"expected ISO-8601 timestamp, got {trimmed[:60]!r}"
    return False, None, f"unsupported target type {spark_type}"

def build_override_ddl_sql(target_fq: str = TARGET_FQ) -> str:
    return f"""
CREATE TABLE IF NOT EXISTS {quote_name(target_fq)} (
    `entity` STRING,
    `record_key` STRING,
    `field_name` STRING,
    `poi_id` STRING,
    `lang` STRING,
    `media_id` STRING,
    `amenity_group` STRING,
    `amenity` STRING,
    `review_id` STRING,
    `field_value` STRING,
    `is_explicit_null` BOOLEAN,
    `event_type` STRING,
    `source` STRING,
    `schema_version` STRING,
    `event_id` STRING,
    `occurred_at_raw` STRING,
    `occurred_at_ts` TIMESTAMP,
    `occurred_at_ns_rem` INT,
    `ingest_timestamp` TIMESTAMP,
    `actor_json` STRING,
    `correlation_id` STRING,
    `_src_version` BIGINT,
    `created_at` TIMESTAMP,
    `updated_at` TIMESTAMP
)
USING DELTA
TBLPROPERTIES ('delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true')
"""

def build_override_merge_sql(target_fq: str, view: str) -> str:
    # ADR-0010
    strictly_newer = (
        "(s.`occurred_at_ts` > t.`occurred_at_ts`"
        " OR (s.`occurred_at_ts` = t.`occurred_at_ts` AND s.`occurred_at_ns_rem` > t.`occurred_at_ns_rem`)"
        " OR (s.`occurred_at_ts` = t.`occurred_at_ts` AND s.`occurred_at_ns_rem` = t.`occurred_at_ns_rem`"
        " AND s.`ingest_timestamp` > t.`ingest_timestamp`)"
        " OR (s.`occurred_at_ts` = t.`occurred_at_ts` AND s.`occurred_at_ns_rem` = t.`occurred_at_ns_rem`"
        " AND s.`ingest_timestamp` = t.`ingest_timestamp` AND s.`event_id` > t.`event_id`))"
    )
    redelivery_guard = (
        "(NOT (s.`event_id` <=> t.`event_id`)"
        " OR NOT (s.`field_value` <=> t.`field_value`)"
        " OR NOT (s.`is_explicit_null` <=> t.`is_explicit_null`))"
    )
    upd_cols = [c for c in OVERRIDE_COLS if c not in ("entity", "record_key", "field_name")]
    upd_set = ",\n    ".join(
        [f"t.`{c}` = s.`{c}`" for c in upd_cols] + ["t.`updated_at` = current_timestamp()"]
    )
    ins_cols = ", ".join([f"`{c}`" for c in OVERRIDE_COLS] + ["`created_at`", "`updated_at`"])
    ins_vals = ", ".join(
        [f"s.`{c}`" for c in OVERRIDE_COLS] + ["current_timestamp()", "current_timestamp()"]
    )
    return f"""
MERGE INTO {quote_name(target_fq)} AS t
USING {view} AS s
ON t.`entity` = s.`entity`
   AND t.`record_key` = s.`record_key`
   AND t.`field_name` = s.`field_name`
WHEN MATCHED AND {strictly_newer} AND {redelivery_guard} THEN UPDATE SET
    {upd_set}
WHEN NOT MATCHED THEN INSERT ({ins_cols})
VALUES ({ins_vals})
"""

# %% cell id=poichg04
def _nullif_trim(col: Column) -> Column:
    trimmed = F.trim(col.cast("string"))
    return F.when(trimmed != "", trimmed)

def raw_read_columns(raw_fq: str, wm_col: str) -> tuple:
    existing = set(spark.table(raw_fq).columns)
    missing = [c for c in REQUIRED_RAW_COLS if c not in existing]
    if wm_col not in existing:
        missing.append(wm_col)
    if missing:
        raise ConfigError(f"{raw_fq} thiếu cột bắt buộc: {missing}")
    opt_present = [c for c in OPTIONAL_RAW_COLS if c in existing]
    cols = [c for c in list(REQUIRED_RAW_COLS) + opt_present if c != wm_col]
    return cols, set(opt_present)

def read_raw(ctx: RunContext) -> DataFrame:
    cols, opt_present = raw_read_columns(ctx.raw_fq, ctx.watermark_column)
    df = read_incremental(ctx, cols, "_ingest_ts")
    if "lang" not in opt_present:
        df = df.withColumn("lang", F.lit(None).cast("string"))
    if "deleted" not in opt_present:
        df = df.withColumn("deleted", F.lit(None).cast("boolean"))
    else:
        df = df.withColumn("deleted", F.expr("try_cast(deleted AS BOOLEAN)"))
    if "correlationId" not in opt_present:
        df = df.withColumn("correlationId", F.lit(None).cast("string"))
    if "version" not in opt_present:
        df = df.withColumn("version", F.lit(None).cast("bigint"))
    return df

def classify_events(raw: DataFrame) -> DataFrame:
    # ADR-0010
    ent = _nullif_trim(F.col("entity"))
    evt_id = _nullif_trim(F.col("eventId"))
    evt_type = _nullif_trim(F.col("eventType"))
    occ_raw = _nullif_trim(F.col("occurredAt"))
    chg_trimmed = F.trim(F.col("changes"))
    is_obj_text = chg_trimmed.startswith("{") & chg_trimmed.endswith("}")
    parsed_map = F.when(is_obj_text, F.from_json(chg_trimmed, "map<string,string>"))
    occ_ts = F.when(occ_raw.rlike(ISO_INSTANT_REGEX), F.expr("try_cast(trim(occurredAt) AS TIMESTAMP)"))
    frac = F.regexp_extract(occ_raw, r"\.([0-9]+)(?:Z|[+-][0-9]{2}:[0-9]{2})$", 1)
    occ_ns_rem = F.when(F.length(frac) > 6, F.substring(F.rpad(frac, 9, "0"), 7, 3).cast("int")).otherwise(F.lit(0))

    def _map_val_ci(key_name: str) -> Column:
        ci_vals = F.map_values(F.map_filter(parsed_map, lambda k, v: F.lower(F.trim(k)) == F.lit(key_name)))
        ci_first = F.when(F.size(ci_vals) > 0, F.element_at(ci_vals, 1))
        return _nullif_trim(F.coalesce(F.element_at(parsed_map, F.lit(key_name)), ci_first))

    k_poi = F.coalesce(_nullif_trim(F.col("poiId")), _map_val_ci("poi_id"))
    k_lang = F.coalesce(_nullif_trim(F.col("lang")), _map_val_ci("lang"))
    k_media = _map_val_ci("media_id")
    k_ag = _map_val_ci("amenity_group")
    k_am = _map_val_ci("amenity")
    k_rev = _map_val_ci("review_id")

    key_missing = (
        ((ent == "srv_poi_info") & k_poi.isNull())
        | ((ent == "srv_poi_multi_lang") & (k_poi.isNull() | k_lang.isNull()))
        | ((ent == "srv_poi_media_gallery") & (k_media.isNull() | k_poi.isNull()))
        | ((ent == "srv_poi_amenity") & (k_poi.isNull() | k_ag.isNull() | k_am.isNull() | k_lang.isNull()))
        | ((ent == "srv_poi_review") & k_rev.isNull())
    )
    record_key = (
        F.when(ent == "srv_poi_info", F.to_json(F.array(k_poi)))
        .when(ent == "srv_poi_multi_lang", F.to_json(F.array(k_poi, k_lang)))
        .when(ent == "srv_poi_media_gallery", F.to_json(F.array(k_media, k_poi)))
        .when(ent == "srv_poi_amenity", F.to_json(F.array(k_poi, k_ag, k_am, k_lang)))
        .when(ent == "srv_poi_review", F.to_json(F.array(k_rev)))
    )

    rules = [
        (ent.isNull(), "MISSING_ENTITY", F.lit("thiếu entity")),
        (~ent.isin(list(SUPPORTED_ENTITIES)), "OUT_OF_SCOPE", F.concat(F.lit("entity ngoài phạm vi: "), ent)),
        (evt_id.isNull(), "MISSING_EVENT_ORDER", F.lit("thiếu eventId")),
        (occ_ts.isNull() | F.col("_ingest_ts").isNull(), "MISSING_EVENT_ORDER", F.lit("occurredAt hoặc ingest_timestamp không hợp lệ")),
        (parsed_map.isNull(), "INVALID_PAYLOAD", F.lit("changes không phải JSON object hợp lệ")),
        (key_missing, "MISSING_RECORD_KEY", F.concat(F.lit("thiếu khoá bản ghi cho entity "), ent)),
    ]
    reason = F.lit(None).cast("string")
    detail = F.lit(None).cast("string")
    for cond, r_code, d_expr in reversed(rules):
        reason = F.when(cond, F.lit(r_code)).otherwise(reason)
        detail = F.when(cond, d_expr).otherwise(detail)

    def _has_key_ci(name: str) -> Column:
        return F.coalesce(F.exists(F.map_keys(parsed_map), lambda k: F.lower(F.trim(k)) == F.lit(name)), F.lit(False))

    is_delete_evt = F.coalesce(F.col("deleted"), F.lit(False)) | F.coalesce(F.upper(evt_type).endswith("_DELETED"), F.lit(False))
    synth_entries = F.filter(
        F.array(
            F.when(
                is_delete_evt & (~_has_key_ci("deleted_at")),
                F.struct(F.lit("deleted_at").alias("key"), occ_raw.alias("value")),
            ),
            F.when(
                is_delete_evt & (ent == "srv_poi_media_gallery") & (~_has_key_ci("is_active")),
                F.struct(F.lit("is_active").alias("key"), F.lit("false").alias("value")),
            ),
            F.when(
                is_delete_evt & (ent == "srv_poi_media_gallery") & (~_has_key_ci("is_cover")),
                F.struct(F.lit("is_cover").alias("key"), F.lit("false").alias("value")),
            ),
        ),
        lambda x: x.isNotNull(),
    )
    effective_entries = F.when(reason.isNull(), F.concat(F.map_entries(parsed_map), synth_entries))

    return raw.select(
        ent.alias("_entity"),
        evt_id.alias("_event_id"),
        evt_type.alias("_event_type"),
        _nullif_trim(F.col("source")).alias("_source"),
        _nullif_trim(F.col("schemaVersion")).alias("_schema_version"),
        occ_raw.alias("_occurred_at_raw"),
        occ_ts.alias("_occurred_at_ts"),
        occ_ns_rem.alias("_occurred_at_ns_rem"),
        F.col("_ingest_ts").alias("_ingest_timestamp"),
        F.col("actor").cast("string").alias("_actor_json"),
        _nullif_trim(F.col("correlationId")).alias("_correlation_id"),
        F.col("changes").cast("string").alias("_raw_changes"),
        k_poi.alias("_k_poi_id"),
        k_lang.alias("_k_lang"),
        k_media.alias("_k_media_id"),
        k_ag.alias("_k_amenity_group"),
        k_am.alias("_k_amenity"),
        k_rev.alias("_k_review_id"),
        record_key.alias("_record_key"),
        is_delete_evt.alias("_is_delete_evt"),
        effective_entries.alias("_effective_entries"),
        reason.alias("_reason"),
        detail.alias("_reject_detail"),
        F.when(reason.isNull(), F.lit("VALID"))
        .when(reason == "OUT_OF_SCOPE", F.lit("IGNORED"))
        .otherwise(F.lit("REJECTED"))
        .alias("_status"),
    )

def _target_type_expr(entity_col: Column, field_col: Column) -> Column:
    expr = F.lit(None).cast("string")
    for ent, mapping in ENTITY_FIELD_TYPES.items():
        inner = F.lit(None).cast("string")
        for fname, ftype in mapping.items():
            inner = F.when(field_col == F.lit(fname), F.lit(ftype)).otherwise(inner)
        expr = F.when(entity_col == F.lit(ent), inner).otherwise(expr)
    return expr

def _type_valid_expr(val_col_name: str, is_null_col: Column, type_col: Column) -> Column:
    trimmed = F.trim(F.col(val_col_name))
    low = F.lower(trimmed)
    qcol = f"trim(`{val_col_name}`)"
    is_int_str = trimmed.rlike(r"^[+-]?[0-9]+$")
    as_int = F.expr(f"try_cast({qcol} AS INT)")
    as_bigint = F.expr(f"try_cast({qcol} AS BIGINT)")
    as_dbl = F.expr(f"try_cast({qcol} AS DOUBLE)")
    as_dec42 = F.expr(f"try_cast({qcol} AS DECIMAL(4,2))")
    as_dec182 = F.expr(f"try_cast({qcol} AS DECIMAL(18,2))")
    as_ts = F.expr(f"try_cast({qcol} AS TIMESTAMP)")
    is_dec_str = trimmed.rlike(r"^[+-]?([0-9]+(\.[0-9]+)?|\.[0-9]+)$")
    dbl_finite = (
        trimmed.rlike(DOUBLE_TEXT_REGEX)
        & as_dbl.isNotNull()
        & (~F.isnan(as_dbl))
        & (as_dbl != F.lit(float("inf")))
        & (as_dbl != F.lit(float("-inf")))
    )
    raw_ok = (
        F.when(is_null_col, F.lit(True))
        .when(type_col == "string", F.lit(True))
        .when(type_col == "boolean", low.isin("true", "false"))
        .when(type_col == "int", is_int_str & as_int.isNotNull())
        .when(type_col == "bigint", is_int_str & as_bigint.isNotNull())
        .when(type_col == "double", dbl_finite)
        .when(type_col == "decimal(4,2)", is_dec_str & as_dec42.isNotNull())
        .when(type_col == "decimal(18,2)", is_dec_str & as_dec182.isNotNull())
        .when(type_col == "timestamp", trimmed.rlike(ISO_INSTANT_REGEX) & as_ts.isNotNull())
        .otherwise(F.lit(False))
    )
    return F.coalesce(raw_ok, F.lit(False))

def _explode_and_evaluate_fields(valid_events: DataFrame) -> DataFrame:
    # ADR-0010
    exploded = valid_events.select(
        "*",
        F.explode(F.col("_effective_entries")).alias("_kv"),
    ).select(
        "*",
        F.col("_kv.key").alias("_raw_field_name"),
        F.col("_kv.value").alias("_raw_field_value"),
    ).drop("_kv").withColumn("_field_name", F.lower(F.trim(F.col("_raw_field_name"))))

    typed = (
        exploded.withColumn("_target_type", _target_type_expr(F.col("_entity"), F.col("_field_name")))
        .withColumn("_is_explicit_null", F.col("_raw_field_value").isNull())
        .withColumn(
            "_field_value",
            F.when(F.col("_is_explicit_null"), F.lit(None).cast("string"))
            .when(F.col("_target_type") == "boolean", F.lower(F.trim(F.col("_raw_field_value"))))
            .when(F.col("_target_type").isin("int", "bigint", "double", "decimal(4,2)", "decimal(18,2)", "timestamp"),
                  F.trim(F.col("_raw_field_value")))
            .otherwise(F.col("_raw_field_value")),
        )
    )
    return typed.withColumn(
        "_type_ok",
        F.when(
            F.col("_target_type").isNotNull(),
            _type_valid_expr("_field_value", F.col("_is_explicit_null"), F.col("_target_type")),
        ).otherwise(F.lit(False)),
    )

def _project_valid_fields(evaluated: DataFrame, ctx: RunContext) -> DataFrame:
    return evaluated.where(F.col("_target_type").isNotNull() & F.col("_type_ok")).select(
        F.col("_entity").alias("entity"),
        F.col("_record_key").alias("record_key"),
        F.col("_field_name").alias("field_name"),
        F.col("_k_poi_id").alias("poi_id"),
        F.col("_k_lang").alias("lang"),
        F.col("_k_media_id").alias("media_id"),
        F.col("_k_amenity_group").alias("amenity_group"),
        F.col("_k_amenity").alias("amenity"),
        F.col("_k_review_id").alias("review_id"),
        F.col("_field_value").alias("field_value"),
        F.col("_is_explicit_null").alias("is_explicit_null"),
        F.col("_event_type").alias("event_type"),
        F.col("_source").alias("source"),
        F.col("_schema_version").alias("schema_version"),
        F.col("_event_id").alias("event_id"),
        F.col("_occurred_at_raw").alias("occurred_at_raw"),
        F.col("_occurred_at_ts").alias("occurred_at_ts"),
        F.col("_occurred_at_ns_rem").alias("occurred_at_ns_rem"),
        F.col("_ingest_timestamp").alias("ingest_timestamp"),
        F.col("_actor_json").alias("actor_json"),
        F.col("_correlation_id").alias("correlation_id"),
        F.lit(ctx.src_version_to).cast("bigint").alias("_src_version"),
    )

def explode_and_validate_fields(valid_events: DataFrame, ctx: RunContext):
    # ADR-0010
    evaluated = _explode_and_evaluate_fields(valid_events)
    ignored_fields = evaluated.where(F.col("_target_type").isNull()).drop("_type_ok")
    valid_fields = _project_valid_fields(evaluated, ctx)
    bad_fields = evaluated.where(F.col("_target_type").isNotNull() & (~F.col("_type_ok")))
    return valid_fields, bad_fields, ignored_fields

def dedup_field_candidates(valid_fields: DataFrame) -> DataFrame:
    w = Window.partitionBy("entity", "record_key", "field_name").orderBy(
        F.col("occurred_at_ts").desc(),
        F.col("occurred_at_ns_rem").desc(),
        F.col("ingest_timestamp").desc(),
        F.col("event_id").desc(),
        F.col("is_explicit_null").asc(),
        F.col("field_value").asc_nulls_last(),
    )
    return valid_fields.withColumn("_rn", F.row_number().over(w)).where(F.col("_rn") == 1).drop("_rn")

def event_reject_rows(rejected_events: DataFrame, ctx: RunContext) -> DataFrame:
    now = F.current_timestamp()
    source_json = F.to_json(F.struct(
        F.col("_event_id").alias("eventId"),
        F.col("_entity").alias("entity"),
        F.col("_event_type").alias("eventType"),
        F.col("_source").alias("source"),
        F.col("_occurred_at_raw").alias("occurredAt"),
        F.col("_k_poi_id").alias("poiId"),
    ))
    return rejected_events.select(
        F.sha2(F.concat_ws(
            "\u0001",
            F.lit("poi_changes_evt"),
            F.coalesce(F.col("_event_id"), F.lit("")),
            F.coalesce(F.col("_entity"), F.lit("")),
            F.coalesce(F.col("_k_poi_id"), F.lit("")),
            F.coalesce(F.col("_occurred_at_raw"), F.lit("")),
            F.coalesce(F.col("_ingest_timestamp").cast("string"), F.lit("")),
            F.coalesce(F.col("_raw_changes"), F.lit("")),
            F.coalesce(F.col("_reason"), F.lit("")),
        ), 256).alias("event_hash"),
        F.lit(ctx.pl_name).alias("pl_name"),
        F.lit(ctx.src_schema).alias("src_schema"),
        F.lit(ctx.src_tbl).alias("src_tbl"),
        F.coalesce(F.col("_entity"), F.lit("unknown")).alias("src_object"),
        F.coalesce(F.col("_source"), F.lit("data-poi-management")).alias("src_db"),
        F.lit(TARGET_SCHEMA).alias("trg_schema"),
        F.lit(TARGET_TABLE).alias("trg_tbl"),
        F.col("_event_type").alias("cdc_op"),
        F.coalesce(F.col("_record_key"), F.col("_k_poi_id")).alias("entity_key"),
        F.lit(None).cast("bigint").alias("cdc_ts_ms"),
        F.lit(None).cast("bigint").alias("cdc_lsn"),
        F.col("_ingest_timestamp").alias("raw_ingested_at"),
        F.col("_reason").alias("reject_reason"),
        F.col("_reject_detail").alias("reject_detail"),
        F.lit(None).cast("string").alias("before_payload"),
        F.col("_raw_changes").alias("after_payload"),
        source_json.alias("source_payload"),
        F.lit(ctx.run_id).alias("first_run_id"),
        F.lit(ctx.run_id).alias("last_run_id"),
        F.lit(1).cast("int").alias("reject_count"),
        now.alias("first_rejected_at"),
        now.alias("last_rejected_at"),
        F.lit(False).alias("is_resolved"),
        F.lit(None).cast("timestamp").alias("resolved_at"),
    )

def field_reject_rows(bad_fields: DataFrame, ctx: RunContext) -> DataFrame:
    now = F.current_timestamp()
    source_json = F.to_json(F.struct(
        F.col("_event_id").alias("eventId"),
        F.col("_entity").alias("entity"),
        F.col("_field_name").alias("field_name"),
        F.col("_target_type").alias("expected_type"),
        F.col("_occurred_at_raw").alias("occurredAt"),
    ))
    return bad_fields.select(
        F.sha2(F.concat_ws(
            "\u0001",
            F.lit("poi_changes_fld"),
            F.coalesce(F.col("_event_id"), F.lit("")),
            F.coalesce(F.col("_entity"), F.lit("")),
            F.coalesce(F.col("_record_key"), F.lit("")),
            F.coalesce(F.col("_field_name"), F.lit("")),
            F.coalesce(F.col("_raw_field_value"), F.lit("")),
            F.lit("INVALID_FIELD_TYPE"),
        ), 256).alias("event_hash"),
        F.lit(ctx.pl_name).alias("pl_name"),
        F.lit(ctx.src_schema).alias("src_schema"),
        F.lit(ctx.src_tbl).alias("src_tbl"),
        F.col("_entity").alias("src_object"),
        F.coalesce(F.col("_source"), F.lit("data-poi-management")).alias("src_db"),
        F.lit(TARGET_SCHEMA).alias("trg_schema"),
        F.lit(TARGET_TABLE).alias("trg_tbl"),
        F.col("_event_type").alias("cdc_op"),
        F.col("_record_key").alias("entity_key"),
        F.lit(None).cast("bigint").alias("cdc_ts_ms"),
        F.lit(None).cast("bigint").alias("cdc_lsn"),
        F.col("_ingest_timestamp").alias("raw_ingested_at"),
        F.lit("INVALID_FIELD_TYPE").alias("reject_reason"),
        F.concat(
            F.lit("field="), F.col("_field_name"),
            F.lit(" expected="), F.col("_target_type"),
            F.lit(" value="), F.substring(F.coalesce(F.col("_raw_field_value"), F.lit("")), 1, 120),
        ).alias("reject_detail"),
        F.lit(None).cast("string").alias("before_payload"),
        F.col("_raw_changes").alias("after_payload"),
        source_json.alias("source_payload"),
        F.lit(ctx.run_id).alias("first_run_id"),
        F.lit(ctx.run_id).alias("last_run_id"),
        F.lit(1).cast("int").alias("reject_count"),
        now.alias("first_rejected_at"),
        now.alias("last_rejected_at"),
        F.lit(False).alias("is_resolved"),
        F.lit(None).cast("timestamp").alias("resolved_at"),
    )

def merge_overrides(candidates: DataFrame, ctx: RunContext, skip_null_check: bool = False) -> tuple:
    if not skip_null_check:
        null_grain = candidates.where(
            F.col("entity").isNull() | F.col("record_key").isNull() | F.col("field_name").isNull()
        ).limit(1).count()
        if null_grain:
            raise ConfigError(f"{TARGET_FQ}: phát hiện khoá grain NULL trong candidates")
    if not spark.catalog.tableExists(TARGET_FQ):
        spark.sql(build_override_ddl_sql(TARGET_FQ))
    with _CACHE_LOCK:
        proven = id(spark) in _MERGE_DIRECT_METRICS_OK
    ver_before = None if proven else current_version(TARGET_FQ)
    view = f"_v_poi_chg_ov_{ctx.exec_id.replace('-', '')[:12]}"
    candidates.createOrReplaceTempView(view)
    sql = build_override_merge_sql(TARGET_FQ, view)
    holder = {}

    def _exec_merge():
        holder["row"] = spark.sql(sql).first()

    try:
        with_retry(_exec_merge, TARGET_FQ)
    finally:
        spark.catalog.dropTempView(view)
    res_row = holder.get("row")
    direct = res_row.asDict() if res_row is not None else {}
    if direct.get("num_inserted_rows") is not None and direct.get("num_updated_rows") is not None:
        if not proven:
            with _CACHE_LOCK:
                _MERGE_DIRECT_METRICS_OK.add(id(spark))
        return int(direct["num_inserted_rows"] or 0), int(direct["num_updated_rows"] or 0)
    if proven:
        with _CACHE_LOCK:
            _MERGE_DIRECT_METRICS_OK.discard(id(spark))
        log(f"MERGE {TARGET_FQ} thiếu metrics trực tiếp sau khi đã xác nhận session -> đọc DESCRIBE HISTORY", "WARN")
    hist_rows = with_retry(
        lambda: spark.sql(f"DESCRIBE HISTORY {quote_name(TARGET_FQ)} LIMIT 10").collect(),
        TARGET_FQ,
    )
    if ver_before is None:
        merge_row = next(
            (r for r in hist_rows if str(r["operation"] or "").upper() == "MERGE"),
            None,
        )
    else:
        merge_row = next(
            (r for r in hist_rows if r["version"] > ver_before and str(r["operation"] or "").upper() == "MERGE"),
            None,
        )
    metrics = (merge_row["operationMetrics"] or {}) if merge_row is not None else {}
    return int(metrics.get("numTargetRowsInserted", 0) or 0), int(metrics.get("numTargetRowsUpdated", 0) or 0)

# %% cell id=poichg05
def build_context() -> RunContext:
    errors = []
    if not is_fq_name(f"{src_schema}.{src_tbl}"):
        errors.append(f"src_schema/src_tbl không hợp lệ: {src_schema}.{src_tbl}")
    policy = str(cast_null_policy or "").strip().upper()
    if policy not in CAST_NULL_POLICIES:
        errors.append(f"cast_null_policy không hợp lệ: {cast_null_policy!r}")
    if errors:
        raise ConfigError("Tham số sai:\n  - " + "\n  - ".join(errors))
    exec_id = str(uuid.uuid4())
    filters = split_csv(table_filter)
    params = {
        "pl_name": pl_name,
        "run_id": run_id,
        "src_schema": src_schema,
        "src_tbl": src_tbl,
        "max_parallel": int(max_parallel),
        "max_retries": int(max_retries),
        "table_filter": filters,
        "full_reload": to_bool(full_reload),
        "dry_run": to_bool(dry_run),
        "stop_on_failure": to_bool(stop_on_failure),
        "running_timeout_minutes": int(running_timeout_minutes),
        "allow_full_scan": to_bool(allow_full_scan),
        "cast_null_policy": policy,
    }
    return RunContext(
        exec_id=exec_id,
        run_id=str(run_id or "").strip() or exec_id,
        pl_name=pl_name,
        nb_name=NB_NAME,
        src_schema=src_schema,
        src_tbl=src_tbl,
        run_mode="DRY_RUN" if params["dry_run"] else "FULL_RELOAD" if params["full_reload"] else "INCREMENTAL",
        table_filter=filters,
        overlap_minutes=None,
        max_parallel=params["max_parallel"],
        max_retries=params["max_retries"],
        full_reload=params["full_reload"],
        dry_run=params["dry_run"],
        stop_on_failure=params["stop_on_failure"],
        running_timeout_minutes=params["running_timeout_minutes"],
        run_params=json.dumps(params, ensure_ascii=False),
        started_at=utc_now(),
        allow_full_scan=params["allow_full_scan"],
        cast_null_policy=policy,
    )

def _target_spec() -> TableSpec:
    return TableSpec(
        trg_schema=TARGET_SCHEMA,
        trg_tbl=TARGET_TABLE,
        src_object_schema=None,
        src_object="$",
        priority=1,
        columns=(),
        load_mode="DOC",
    )

def process_run(ctx: RunContext, out: RunOutcome) -> None:
    # ADR-0010
    t0 = time.time()
    spec = _target_spec()
    res = TableResult(spec=spec, wave=1, started_at=utc_now(), attempt_no=1)
    if ctx.table_filter and TARGET_TABLE not in ctx.table_filter:
        out.profile = Profile(read_rows=0, valid_rows=0, ignored_rows=0, rejected_rows=0, watermark_to=ctx.watermark_from)
        res.status = "NO_DATA"
        res.ended_at = utc_now()
        out.results.append(res)
        out.status = "NO_DATA"
        log(f"table_filter {ctx.table_filter} không chứa {TARGET_TABLE} -> NO_DATA")
        return
    raw = read_raw(ctx)
    log(f"đọc raw: {ctx.read_mode} | {ctx.read_note or ''}")
    if ctx.raw_empty:
        out.profile = Profile(read_rows=0, valid_rows=0, ignored_rows=0, rejected_rows=0, watermark_to=None)
        log(f"đọc 0 | hợp lệ 0 | bỏ qua 0 | lỗi 0 | wm None ({time.time() - t0:.1f}s)")
        res.status = "NO_DATA"
        res.ended_at = utc_now()
        out.results.append(res)
        if not ctx.dry_run:
            append_rows(T_LOG_TABLE_RUN, [table_log_row(res, ctx)])
        out.status = "NO_DATA"
        return

    classified = classify_events(raw).persist(StorageLevel.MEMORY_AND_DISK)
    out.cached.append(classified)

    stats = classified.agg(
        F.count(F.lit(1)).alias("read_rows"),
        F.sum(F.when(F.col("_status") == "VALID", 1).otherwise(0)).alias("valid_rows"),
        F.sum(F.when(F.col("_status") == "IGNORED", 1).otherwise(0)).alias("ignored_rows"),
        F.sum(F.when(F.col("_status") == "REJECTED", 1).otherwise(0)).alias("rejected_rows"),
        F.max("_ingest_timestamp").alias("wm_to"),
    ).first()
    read_n = int(stats["read_rows"] or 0)
    valid_n = int(stats["valid_rows"] or 0)
    ignored_n = int(stats["ignored_rows"] or 0)
    rej_evt_n = int(stats["rejected_rows"] or 0)
    out.profile = Profile(
        read_rows=read_n,
        valid_rows=valid_n,
        ignored_rows=ignored_n,
        rejected_rows=rej_evt_n,
        watermark_to=stats["wm_to"],
    )
    log(f"đọc {read_n} | hợp lệ {valid_n} | bỏ qua {ignored_n} | lỗi {rej_evt_n} | wm {stats['wm_to']} ({time.time() - t0:.1f}s)")

    reject_parts = []
    if rej_evt_n > 0:
        reject_parts.append(event_reject_rows(classified.where(F.col("_status") == "REJECTED"), ctx))

    if valid_n == 0:
        res.status = "NO_DATA"
        res.ended_at = utc_now()
        out.results.append(res)
        if not ctx.dry_run:
            if reject_parts:
                merge_rejects(reject_parts, f"event_rejected={rej_evt_n}", ctx.src_tbl, row_bound=rej_evt_n)
            append_rows(T_LOG_TABLE_RUN, [table_log_row(res, ctx)])
        out.status = "NO_DATA" if rej_evt_n == 0 else "SUCCESS"
        return

    valid_events = classified.where(F.col("_status") == "VALID")
    if valid_n <= 1000 and ctx.raw_bytes is not None and ctx.raw_bytes <= 8 * 1024 * 1024:
        valid_events = valid_events.coalesce(1)
    evaluated = _explode_and_evaluate_fields(valid_events).persist(StorageLevel.MEMORY_AND_DISK)
    out.cached.append(evaluated)
    fstats = evaluated.agg(
        F.sum(F.when(F.col("_target_type").isNotNull() & F.col("_type_ok"), 1).otherwise(0)).alias("valid_n"),
        F.sum(F.when(F.col("_target_type").isNotNull() & (~F.col("_type_ok")), 1).otherwise(0)).alias("bad_n"),
        F.sum(F.when(F.col("_target_type").isNull(), 1).otherwise(0)).alias("ignored_n"),
    ).first()
    in_fields_n = int(fstats["valid_n"] or 0)
    bad_fields_n = int(fstats["bad_n"] or 0)
    ignored_fields_n = int(fstats["ignored_n"] or 0)
    out.extra["ignored_non_gold_fields"] = ignored_fields_n

    if bad_fields_n > 0:
        bad_fields = evaluated.where(F.col("_target_type").isNotNull() & (~F.col("_type_ok")))
        reject_parts.append(field_reject_rows(bad_fields, ctx))

    candidates = None
    cand_n = 0
    null_grain = 0
    if in_fields_n > 0:
        valid_fields = _project_valid_fields(evaluated, ctx)
        candidates = dedup_field_candidates(valid_fields)
        if in_fields_n <= LATEST_COALESCE_MAX_ROWS:
            candidates = candidates.coalesce(1)
        candidates = candidates.persist(StorageLevel.MEMORY_AND_DISK)
        out.cached.append(candidates)
        cstats = candidates.agg(
            F.count(F.lit(1)).alias("cand_n"),
            F.sum(
                F.when(
                    F.col("entity").isNull() | F.col("record_key").isNull() | F.col("field_name").isNull(),
                    1,
                ).otherwise(0)
            ).alias("null_grain_n"),
        ).first()
        cand_n = int(cstats["cand_n"] or 0)
        null_grain = int(cstats["null_grain_n"] or 0)

    res.input_rows = in_fields_n
    res.applicable_rows = cand_n
    res.entity_rows = cand_n
    res.rejected_rows = bad_fields_n

    if cand_n > 0 and not ctx.dry_run:
        if null_grain > 0:
            raise ConfigError(f"{TARGET_FQ}: phát hiện khoá grain NULL trong candidates")
        ins_n, upd_n = merge_overrides(candidates, ctx, skip_null_check=True)
        res.inserted_rows = ins_n
        res.updated_rows = upd_n
    res.status = "SUCCESS" if (cand_n > 0 or bad_fields_n > 0) else "NO_DATA"
    res.ended_at = utc_now()
    out.results.append(res)

    if not ctx.dry_run:
        if reject_parts:
            merge_rejects(
                reject_parts,
                f"event_rejected={rej_evt_n}, field_rejected={bad_fields_n}",
                ctx.src_tbl,
                row_bound=rej_evt_n + bad_fields_n,
            )
        append_rows(T_LOG_TABLE_RUN, [table_log_row(res, ctx)])

    out.status = decide_status(out.results)
    if out.status == "NO_DATA" and (rej_evt_n > 0 or bad_fields_n > 0):
        out.status = "SUCCESS"

def run_extract() -> dict:
    ctx = build_context()
    load_watermark(ctx)
    raw_read_columns(ctx.raw_fq, ctx.watermark_column)
    log(f"{ctx.raw_fq} | mode={ctx.run_mode} | last_src_version={ctx.src_version_from} | exec_id={ctx.exec_id}")
    return run_controlled(ctx, lambda out: process_run(ctx, out))

RUN_SUMMARY = run_extract()

# %% cell id=poichg06
_summary_json = json.dumps(RUN_SUMMARY, ensure_ascii=False, default=str)
print(json.dumps(RUN_SUMMARY, ensure_ascii=False, indent=2, default=str))
if RUN_SUMMARY["status"] in ("FAILED", "PARTIAL_FAILED", "SKIPPED_CONCURRENT"):
    raise RuntimeError(f"{NB_NAME} {RUN_SUMMARY['status']}: {_summary_json}")
notebookutils.notebook.exit(_summary_json)
