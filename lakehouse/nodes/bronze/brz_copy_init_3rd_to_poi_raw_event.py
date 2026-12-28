FABRIC_NOTEBOOK_NAME = "NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT"
FABRIC_NOTEBOOK_KIND = "bronze"

# %% parameters id=brzcopyparam
p_mode = "DRY_RUN"
p_target_env = "dev"
p_allow_prod_write = "false"
p_src_ws = "sgr_visitvn_dev"
p_trg_ws = ""
p_ref_ws = "sgr_visitvn_dev"
p_bronze_lh = "lh_vv_bronze"
p_silver_lh = "lh_vv_silver"
p_schema = "dbo"
p_src_tbl = ""
p_trg_tbl = "poi_raw_event"
p_pin_src_version = ""
p_expected_pairs_sha256 = ""

# %% cell id=brzcopypure
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any
from urllib.parse import urlsplit
import uuid

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_MANIFEST_ROWS = 100_000
NULL_SENTINELS: frozenset[str] = frozenset({"null", "none", "n/a", "#n/a", "nan", "undefined"})
FORBIDDEN_GENERIC_TYPES: frozenset[str] = frozenset({"establishment", "point_of_interest"})
ENV_CONFIG: dict[str, dict[str, str]] = {
    "dev": {
        "target_ws": "sgr_visitvn_dev",
        "staging_tbl": "brz_init_3rd_crawler_poi_stream",
        "blob_host": "devvisitvnstsg01.blob.core.windows.net",
    },
    "stg": {
        "target_ws": "sgr_visitvn_stg",
        "staging_tbl": "brz_init_stg_3rd_crawler_poi_stream",
        "blob_host": "stgvisitvnstsg01.blob.core.windows.net",
    },
    "prd": {
        "target_ws": "sgr_visitvn_prd_batch",
        "staging_tbl": "brz_init_prd_3rd_crawler_poi_stream",
        "blob_host": "prdvisitvnstsg01.blob.core.windows.net",
    },
}
KNOWN_ENV_BLOB_HOSTS: frozenset[str] = frozenset(v["blob_host"] for v in ENV_CONFIG.values())
ALLOWED_PROD_TARGETS: frozenset[tuple[str, str, str, str]] = frozenset(
    {
        ("sgr_visitvn_dev", "lh_vv_bronze", "dbo", "poi_raw_event"),
        ("sgr_visitvn_stg", "lh_vv_bronze", "dbo", "poi_raw_event"),
        ("sgr_visitvn_prd_batch", "lh_vv_bronze", "dbo", "poi_raw_event"),
    }
)
ALLOWED_MANIFEST_SOURCES: frozenset[tuple[str, str]] = frozenset({("sgr_visitvn_dev", "lh_vv_bronze")})
EXPECTED_EXCLUDE_TYPES: tuple[str, ...] = (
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


def to_bool(val: Any) -> bool:
    return str(val or "").strip().lower() in {"true", "1", "yes", "y"}


def format_run_timestamps(dt: datetime | None = None) -> tuple[str, str]:
    now_utc = datetime.now(timezone.utc) if dt is None else (dt.astimezone(timezone.utc) if dt.tzinfo else dt)
    return now_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ"), now_utc.strftime("%Y-%m-%d")


def validate_identifier(name: str, label: str) -> str:
    val = str(name or "").strip()
    if not IDENT_RE.fullmatch(val):
        raise ValueError(f"Invalid identifier for {label}: {name!r}")
    return val


def quote_fq(*parts: str) -> str:
    return ".".join(f"`{validate_identifier(p, f'part_{i}')}`" for i, p in enumerate(parts))


def java_uuid_v3(text: str) -> str:
    raw = bytearray(hashlib.md5(text.encode("utf-8")).digest())
    raw[6] = (raw[6] & 0x0F) | 0x30
    raw[8] = (raw[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(raw)))


def validate_target_env(target_env: str) -> str:
    norm = str(target_env or "").strip().lower()
    if norm not in ENV_CONFIG:
        raise ValueError(f"p_target_env must be one of {sorted(ENV_CONFIG)}, got {target_env!r}")
    return norm


def _redact_url_for_log(url: str) -> str:
    return url.split("?", 1)[0].split("#", 1)[0]


def validate_blob_url_for_env(blob_url: Any, target_env: str = "dev") -> str:
    env = validate_target_env(target_env)
    if blob_url is None:
        return ""
    if not isinstance(blob_url, str):
        return f"blob_url_non_string:{type(blob_url).__name__}"
    clean = blob_url.strip()
    if not clean:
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


def validate_staging_payload_for_env(
    np_str: str,
    outer_sid: str,
    outer_src_name: str,
    target_env: str = "dev",
) -> str:
    env = validate_target_env(target_env)
    if outer_src_name != "google":
        return f"unexpected_source_name:{outer_src_name!r}"
    try:
        obj = json.loads(np_str, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    except Exception as exc:
        return f"json_error:{exc}"
    if not isinstance(obj, dict):
        return "not_object"
    if set(obj.keys()) != set(REQUIRED_PAYLOAD_KEYS):
        return f"key_drift:{sorted(set(obj.keys()) ^ set(REQUIRED_PAYLOAD_KEYS))}"
    if obj.get("source") != "GOOGLE":
        return f"source_mismatch:{obj.get('source')!r}"
    if obj.get("source_id") != outer_sid:
        return "source_id_mismatch"
    if obj.get("poi_id") != java_uuid_v3(f"GOOGLE{outer_sid}"):
        return "poi_id_mismatch"
    media_list = obj.get("poi_media")
    if not isinstance(media_list, list):
        return "invalid_poi_media"
    for m in media_list:
        if not isinstance(m, dict):
            return "invalid_poi_media_item"
        b_err = validate_blob_url_for_env(m.get("blob_url"), env)
        if b_err:
            return b_err
    addr = obj.get("poi_address")
    if not isinstance(addr, dict):
        return "invalid_poi_address"
    if env in {"stg", "prd"}:
        dest_infos = addr.get("destination_extra_infos")
        if dest_infos is not None:
            if not isinstance(dest_infos, list):
                return "invalid_destination_extra_infos"
            for item in dest_infos:
                if not isinstance(item, dict):
                    return "invalid_destination_extra_item"
                raw_d = item.get("destinationId")
                raw_s = item.get("strapiDestinationIds")
                if not isinstance(raw_d, str):
                    return "non_string_destination_extra_item"
                d_id = raw_d.strip()
                if not d_id or d_id.lower() in NULL_SENTINELS:
                    return f"incomplete_destination_extra_item:{d_id!r}"
                if env == "stg":
                    if not isinstance(raw_s, str):
                        return "non_string_destination_extra_item"
                    s_id = raw_s.strip()
                    if not s_id or s_id.lower() in NULL_SENTINELS:
                        return f"incomplete_destination_extra_item:{d_id!r}"
                elif raw_s is not None:
                    if not isinstance(raw_s, str):
                        return "non_string_destination_extra_item"
                    s_id = raw_s.strip()
                    if not s_id or s_id.lower() in NULL_SENTINELS:
                        return f"incomplete_destination_extra_item:{d_id!r}"
    return ""


def validate_copy_params(
    mode: str,
    allow_prod_write: str,
    pin_src_version: str,
    src_ws: str,
    trg_ws: str,
    ref_ws: str,
    bronze_lh: str,
    silver_lh: str,
    schema: str,
    src_tbl: str,
    trg_tbl: str,
    expected_pairs_sha256: str = "",
    target_env: str = "dev",
) -> dict[str, Any]:
    norm_mode = str(mode or "").strip().upper()
    if norm_mode not in {"DRY_RUN", "RUN"}:
        raise ValueError(f"p_mode must be DRY_RUN or RUN, got {mode!r}")
    env = validate_target_env(target_env)
    env_cfg = ENV_CONFIG[env]
    allow_flag = to_bool(allow_prod_write)
    pin_str = ("" if pin_src_version is None else str(pin_src_version)).strip()
    pin_ver: int | None = None
    if pin_str:
        if not pin_str.isascii() or not pin_str.isdigit():
            raise ValueError(f"p_pin_src_version must be an ASCII non-negative integer, got {pin_src_version!r}")
        pin_ver = int(pin_str)

    exp_sha = str(expected_pairs_sha256 or "").strip().lower()
    if exp_sha and not SHA256_RE.fullmatch(exp_sha):
        raise ValueError(f"p_expected_pairs_sha256 must be 64 hex chars, got {expected_pairs_sha256!r}")

    if norm_mode == "RUN":
        if not allow_flag:
            raise PermissionError("PROD write blocked: p_allow_prod_write must be 'true' when p_mode='RUN'")
        if pin_ver is None:
            raise ValueError("p_pin_src_version is required when p_mode='RUN'")
        if not exp_sha:
            raise ValueError("p_expected_pairs_sha256 is required when p_mode='RUN'")

    s_ws = validate_identifier(src_ws, "p_src_ws")
    raw_trg_ws = str(trg_ws or "").strip() or env_cfg["target_ws"]
    t_ws = validate_identifier(raw_trg_ws, "p_trg_ws")
    r_ws = validate_identifier(ref_ws, "p_ref_ws")
    b_lh = validate_identifier(bronze_lh, "p_bronze_lh")
    sv_lh = validate_identifier(silver_lh, "p_silver_lh")
    sch = validate_identifier(schema, "p_schema")
    raw_src_tbl = str(src_tbl or "").strip() or env_cfg["staging_tbl"]
    s_tbl = validate_identifier(raw_src_tbl, "p_src_tbl")
    t_tbl = validate_identifier(trg_tbl, "p_trg_tbl")
    prod_key = (t_ws, b_lh, sch, t_tbl)
    if prod_key not in ALLOWED_PROD_TARGETS:
        raise ValueError(f"Target {prod_key} is outside ALLOWED_PROD_TARGETS")
    if (s_ws, b_lh) not in ALLOWED_MANIFEST_SOURCES:
        raise ValueError(f"Manifest source {(s_ws, b_lh)} is outside ALLOWED_MANIFEST_SOURCES")
    if r_ws != "sgr_visitvn_dev" or sv_lh != "lh_vv_silver":
        raise ValueError(f"Reference source {(r_ws, sv_lh)} must be ('sgr_visitvn_dev', 'lh_vv_silver')")
    if t_ws != env_cfg["target_ws"]:
        raise ValueError(
            f"Target workspace {t_ws!r} does not match p_target_env={env!r} expected {env_cfg['target_ws']!r}"
        )
    if s_tbl != env_cfg["staging_tbl"]:
        raise ValueError(
            f"Source staging table {s_tbl!r} does not match p_target_env={env!r} expected {env_cfg['staging_tbl']!r}"
        )
    return {
        "mode": norm_mode,
        "target_env": env,
        "blob_host": env_cfg["blob_host"],
        "src_tbl": s_tbl,
        "allow_prod_write": allow_flag,
        "pin_src_version": pin_ver,
        "expected_pairs_sha256": exp_sha,
        "src_ws": s_ws,
        "bronze_lh": b_lh,
        "src_fq": quote_fq(s_ws, b_lh, sch, s_tbl),
        "trg_fq": quote_fq(*prod_key),
        "ref_exclude_fq": quote_fq(r_ws, sv_lh, sch, "ref_poi_exclude_type"),
    }


def compute_pairs_sha256(pairs: list[tuple[str, str]]) -> str:
    ordered = sorted((str(sid), str(eid)) for sid, eid in pairs)
    payload = "\n".join(f"{sid}\t{eid}" for sid, eid in ordered).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_insert_only_merge_sql(target_fq: str, source_view: str) -> str:
    cols_csv = ", ".join(f"`{c}`" for c in TARGET_OUTER_COLUMNS)
    vals_csv = ", ".join(f"s.`{c}`" for c in TARGET_OUTER_COLUMNS)
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {source_view} AS s\n"
        f"ON t.`source_id` = s.`source_id`\n"
        f"WHEN NOT MATCHED THEN INSERT ({cols_csv}) VALUES ({vals_csv})"
    )


def validate_post_merge_history(
    hist_rows: list[dict[str, Any]],
    trg_version_before: int,
    expected_inserted_cnt: int,
) -> tuple[int, dict[str, Any]]:
    after = sorted(
        (h for h in hist_rows if int(h["version"]) > trg_version_before),
        key=lambda h: int(h["version"]),
    )
    if not after:
        raise RuntimeError(f"No Delta commit found after trg_version_before={trg_version_before}")
    first = after[0]
    first_ver = int(first["version"])
    if first_ver != trg_version_before + 1 or str(first.get("operation") or "").upper() != "MERGE":
        raise RuntimeError(f"Expected MERGE at version={trg_version_before + 1}, got {first}")
    for extra in after[1:]:
        if str(extra.get("operation") or "").upper() != "OPTIMIZE":
            raise RuntimeError(f"Unexpected post-MERGE concurrent commit: {extra}")
    metrics = dict(first.get("operationMetrics") or {})
    if "numTargetRowsInserted" not in metrics:
        raise RuntimeError(f"Missing numTargetRowsInserted in MERGE metrics: {metrics}")
    inserted_cnt = int(metrics["numTargetRowsInserted"])
    if inserted_cnt != expected_inserted_cnt:
        raise RuntimeError(f"inserted_cnt={inserted_cnt} != expected_inserted_cnt={expected_inserted_cnt}")
    return first_ver, metrics


# %% cell id=brzcopymain
if "spark" in globals():
    from pyspark.sql import functions as F
    from pyspark.sql.types import StringType
    from pyspark.storagelevel import StorageLevel

    # INV-007
    def _latest_version(fq: str) -> int:
        if not spark.catalog.tableExists(fq):
            raise RuntimeError(f"Required Delta table does not exist: {fq}")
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

    def _validate_staging_row(np_str: str, outer_sid: str, outer_src_name: str) -> str:
        return validate_staging_payload_for_env(np_str, outer_sid, outer_src_name, target_env)

    spark.conf.set("spark.sql.session.timeZone", "UTC")
    cfg = validate_copy_params(
        p_mode,
        p_allow_prod_write,
        p_pin_src_version,
        p_src_ws,
        p_trg_ws,
        p_ref_ws,
        p_bronze_lh,
        p_silver_lh,
        p_schema,
        p_src_tbl,
        p_trg_tbl,
        p_expected_pairs_sha256,
        p_target_env,
    )
    mode = cfg["mode"]
    target_env = cfg["target_env"]
    src_fq = cfg["src_fq"]
    trg_fq = cfg["trg_fq"]
    ref_fq = cfg["ref_exclude_fq"]
    pin_ver = cfg["pin_src_version"] if cfg["pin_src_version"] is not None else _latest_version(src_fq)
    trg_version_before = _latest_version(trg_fq)
    ref_ver = _latest_version(ref_fq)

    persisted_dfs: list[Any] = []
    try:
        src_df = spark.sql(f"SELECT * FROM {src_fq} VERSION AS OF {pin_ver}").persist(StorageLevel.MEMORY_AND_DISK)
        persisted_dfs.append(src_df)
        trg_pinned = spark.sql(f"SELECT * FROM {trg_fq} VERSION AS OF {trg_version_before}")
        _assert_outer_schema(src_df, "Staging")
        _assert_outer_schema(trg_pinned, "Target")

        src_cnt = src_df.count()
        if src_df.groupBy("source_id").count().where("count > 1").count() > 0:
            raise RuntimeError(f"Duplicate source_id in staging {src_fq}@{pin_ver}")
        null_req = src_df.where(" OR ".join(f"{c} IS NULL OR trim({c}) = ''" for c in TARGET_OUTER_COLUMNS)).count()
        if null_req > 0:
            raise RuntimeError(f"Null/blank required outer columns in {null_req} staging rows")

        val_udf = F.udf(_validate_staging_row, StringType())
        bad_rows = src_df.withColumn("_err", val_udf("normalized_payload", "source_id", "source_name")).where(
            F.col("_err") != ""
        )
        bad_sample = [r.asDict() for r in bad_rows.select("source_id", "_err").limit(5).collect()]
        if bad_sample:
            raise RuntimeError(f"Staging JSON/identity revalidation failed: {bad_sample}")

        ref_rows = spark.sql(
            f"SELECT lower(trim(source_name)) AS s, lower(trim(exclude_type)) AS t, is_active "
            f"FROM {ref_fq} VERSION AS OF {ref_ver}"
        ).collect()
        seen_ref: set[tuple[str, str]] = set()
        dup_ref: list[tuple[str, str]] = []
        active_set: set[str] = set()
        generic_ref: list[str] = []
        for r in ref_rows:
            s_val = str(r["s"] or "").strip()
            t_val = str(r["t"] or "").strip()
            if (s_val, t_val) in seen_ref:
                dup_ref.append((s_val, t_val))
            seen_ref.add((s_val, t_val))
            if t_val in FORBIDDEN_GENERIC_TYPES:
                generic_ref.append(t_val)
            if s_val == "google" and bool(r["is_active"]) and t_val:
                active_set.add(t_val)
        if dup_ref or generic_ref or active_set != set(EXPECTED_EXCLUDE_TYPES):
            raise RuntimeError(
                f"Invalid exclude set in {ref_fq}@{ref_ver}: dups={dup_ref}, generic={generic_ref}, "
                f"missing={sorted(set(EXPECTED_EXCLUDE_TYPES) - active_set)}, "
                f"extra={sorted(active_set - set(EXPECTED_EXCLUDE_TYPES))}"
            )
        excl_set = frozenset(active_set)

        excl_arr = F.array(*[F.lit(x) for x in sorted(excl_set)])
        pt_norm = F.lower(F.trim(F.get_json_object("raw_payload", "$.primaryType")))
        types_arr = F.from_json(F.get_json_object("raw_payload", "$.types"), "array<string>")
        t_hits = F.filter(
            F.transform(F.coalesce(types_arr, F.array().cast("array<string>")), lambda x: F.lower(F.trim(x))),
            lambda x: x.isNotNull() & (x != F.lit("")) & F.array_contains(excl_arr, x),
        )
        is_excl_col = F.coalesce(
            (pt_norm.isNotNull() & (pt_norm != F.lit("")) & F.array_contains(excl_arr, pt_norm))
            | (F.size(t_hits) > 0),
            F.lit(False),
        )
        checked_src = src_df.withColumn("_excl", is_excl_col).persist(StorageLevel.MEMORY_AND_DISK)
        persisted_dfs.append(checked_src)
        excluded_recheck_cnt = checked_src.where(F.col("_excl")).count()
        eligible_src = checked_src.where(~F.col("_excl")).drop("_excl")

        prod_sids = (
            trg_pinned.where(F.col("source_id").isNotNull())
            .select("source_id")
            .distinct()
            .persist(StorageLevel.MEMORY_AND_DISK)
        )
        persisted_dfs.append(prod_sids)
        already_present_cnt = eligible_src.join(prod_sids, "source_id", "left_semi").count()
        to_insert = eligible_src.join(prod_sids, "source_id", "left_anti").persist(StorageLevel.MEMORY_AND_DISK)
        persisted_dfs.append(to_insert)
        would_insert_cnt = to_insert.count()
        if would_insert_cnt > MAX_MANIFEST_ROWS:
            raise RuntimeError(f"would_insert_cnt={would_insert_cnt} exceeds MAX_MANIFEST_ROWS={MAX_MANIFEST_ROWS}")

        attempt_id = str(uuid.uuid4())
        if would_insert_cnt == 0:
            pairs: list[tuple[str, str]] = []
            pairs_sha256 = compute_pairs_sha256(pairs)
            if cfg["expected_pairs_sha256"] and pairs_sha256 != cfg["expected_pairs_sha256"]:
                raise RuntimeError(
                    f"pairs_sha256 mismatch on 0-insert plan (already_present_cnt={already_present_cnt}): "
                    f"{pairs_sha256} != expected {cfg['expected_pairs_sha256']}"
                )
            noop_status = "NOOP_ALREADY_SYNCED" if already_present_cnt > 0 else "NOOP_EMPTY_ELIGIBLE"
            summary = {
                "mode": mode,
                "target_env": target_env,
                "src_fq": src_fq,
                "trg_fq": trg_fq,
                "status": "DRY_RUN_PLAN" if mode == "DRY_RUN" else noop_status,
                "attempt_id": attempt_id,
                "pin_src_version": pin_ver,
                "trg_version_before": trg_version_before,
                "trg_version_after": trg_version_before,
                "src_cnt": src_cnt,
                "excluded_recheck_cnt": excluded_recheck_cnt,
                "already_present_cnt": already_present_cnt,
                "would_insert_cnt": 0,
                "inserted_cnt": 0,
                "pairs_sha256": pairs_sha256,
                "expected_pairs_sha256": cfg["expected_pairs_sha256"],
            }
            print(json.dumps(summary, indent=2, ensure_ascii=False))
            notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))

        pairs = sorted((str(r["source_id"]), str(r["event_id"])) for r in to_insert.select("source_id", "event_id").collect())
        pairs_sha256 = compute_pairs_sha256(pairs)
        if cfg["expected_pairs_sha256"] and pairs_sha256 != cfg["expected_pairs_sha256"]:
            raise RuntimeError(
                f"pairs_sha256 mismatch: {pairs_sha256} != expected {cfg['expected_pairs_sha256']}"
            )

        manifest_uri = (
            f"abfss://{cfg['src_ws']}@onelake.dfs.fabric.microsoft.com/"
            f"{cfg['bronze_lh']}.Lakehouse/Files/_manifests/brz_copy_init_3rd/{target_env}/{attempt_id}.json"
        )
        if mode == "DRY_RUN":
            summary = {
                "mode": mode,
                "target_env": target_env,
                "src_fq": src_fq,
                "trg_fq": trg_fq,
                "status": "DRY_RUN_PLAN",
                "attempt_id": attempt_id,
                "pin_src_version": pin_ver,
                "trg_version_before": trg_version_before,
                "src_cnt": src_cnt,
                "excluded_recheck_cnt": excluded_recheck_cnt,
                "already_present_cnt": already_present_cnt,
                "would_insert_cnt": would_insert_cnt,
                "pairs_sha256": pairs_sha256,
                "manifest_sample": pairs[:5],
            }
            print(json.dumps(summary, indent=2, ensure_ascii=False))
            notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))

        if mode != "RUN" or not cfg["allow_prod_write"]:
            raise PermissionError("PROD write refused outside RUN + p_allow_prod_write=true")

        pre_manifest_ver = _latest_version(trg_fq)
        if pre_manifest_ver != trg_version_before:
            raise RuntimeError(
                f"Concurrent PROD write detected before manifest write: {pre_manifest_ver} != {trg_version_before}"
            )

        applied_crawled_at, applied_ingested_date = format_run_timestamps()
        manifest_payload = json.dumps(
            {
                "attempt_id": attempt_id,
                "target_env": target_env,
                "src_fq": src_fq,
                "pin_src_version": pin_ver,
                "trg_fq": trg_fq,
                "trg_version_before": trg_version_before,
                "applied_crawled_at": applied_crawled_at,
                "applied_ingested_date": applied_ingested_date,
                "would_insert_cnt": would_insert_cnt,
                "pairs_sha256": pairs_sha256,
                "pairs": pairs,
            },
            ensure_ascii=False,
        )
        receipt_uri = f"{manifest_uri[:-5]}.receipt.json"
        notebookutils.fs.put(manifest_uri, manifest_payload, False)
        print(
            json.dumps(
                {
                    "stage": "PRE_MERGE_MANIFEST_WRITTEN",
                    "target_env": target_env,
                    "attempt_id": attempt_id,
                    "manifest_uri": manifest_uri,
                    "receipt_uri": receipt_uri,
                    "trg_version_before": trg_version_before,
                    "applied_crawled_at": applied_crawled_at,
                    "applied_ingested_date": applied_ingested_date,
                    "would_insert_cnt": would_insert_cnt,
                    "pairs_sha256": pairs_sha256,
                },
                ensure_ascii=False,
            )
        )

        trg_version_after: int | None = None
        merge_ver: int | None = None
        stage_before_merge = True
        try:
            pre_merge_ver = _latest_version(trg_fq)
            if pre_merge_ver != trg_version_before:
                raise RuntimeError(
                    f"Concurrent PROD write detected before MERGE: {pre_merge_ver} != {trg_version_before}"
                )

            to_insert_stamped = to_insert.withColumn("crawled_at", F.lit(applied_crawled_at)).withColumn(
                "ingested_date", F.lit(applied_ingested_date)
            )
            view_name = f"_v_brz_copy_{target_env}_to_poi_raw_event"
            to_insert_stamped.createOrReplaceTempView(view_name)

            stage_before_merge = False
            spark.sql(build_insert_only_merge_sql(trg_fq, view_name))
            trg_version_after = _latest_version(trg_fq)
            hist_rows = [r.asDict() for r in spark.sql(f"DESCRIBE HISTORY {trg_fq} LIMIT 100").collect()]
            merge_ver, metrics = validate_post_merge_history(hist_rows, trg_version_before, would_insert_cnt)
            inserted_cnt = int(metrics["numTargetRowsInserted"])

            post_prod = spark.sql(f"SELECT * FROM {trg_fq} VERSION AS OF {merge_ver}")
            copied_prod = (
                post_prod.join(to_insert_stamped.select("source_id"), "source_id", "left_semi")
                .persist(StorageLevel.MEMORY_AND_DISK)
            )
            persisted_dfs.append(copied_prod)
            dup_after = copied_prod.groupBy("source_id").count().where("count > 1").count()
            if dup_after > 0:
                raise RuntimeError(f"attempt_id={attempt_id}: {dup_after} copied source_id gained >1 row in {trg_fq}")
            left_after = to_insert_stamped.join(copied_prod.select("source_id").distinct(), "source_id", "left_anti").count()
            if left_after > 0:
                raise RuntimeError(f"attempt_id={attempt_id}: {left_after} rows missing from {trg_fq} after insert")
            col_mismatch = (
                to_insert_stamped.alias("s")
                .join(copied_prod.alias("t"), "source_id", "inner")
                .where(" OR ".join(f"NOT (s.`{c}` <=> t.`{c}`)" for c in TARGET_OUTER_COLUMNS if c != "source_id"))
                .count()
            )
            if col_mismatch > 0:
                raise RuntimeError(f"attempt_id={attempt_id}: {col_mismatch} inserted rows differ from staging")
        except Exception as exc:
            fail_status = "ABORTED_PRE_MERGE" if stage_before_merge else "FAILED"
            forensics = {
                "stage": "PRE_MERGE_ABORT_FORENSICS" if stage_before_merge else "POST_MERGE_FAILURE_FORENSICS",
                "status": fail_status,
                "target_env": target_env,
                "src_fq": src_fq,
                "trg_fq": trg_fq,
                "attempt_id": attempt_id,
                "manifest_uri": manifest_uri,
                "receipt_uri": receipt_uri,
                "trg_version_before": trg_version_before,
                "trg_version_merge": merge_ver,
                "trg_version_after": trg_version_after,
                "applied_crawled_at": applied_crawled_at,
                "applied_ingested_date": applied_ingested_date,
                "pairs_sha256": pairs_sha256,
                "error": str(exc),
            }
            try:
                notebookutils.fs.put(receipt_uri, json.dumps(forensics, ensure_ascii=False), True)
            except Exception as rec_err:
                forensics["receipt_write_error"] = str(rec_err)
            print(json.dumps(forensics, indent=2, ensure_ascii=False))
            raise

        summary = {
            "mode": mode,
            "target_env": target_env,
            "src_fq": src_fq,
            "trg_fq": trg_fq,
            "status": "APPLIED",
            "attempt_id": attempt_id,
            "pin_src_version": pin_ver,
            "trg_version_before": trg_version_before,
            "trg_version_merge": merge_ver,
            "trg_version_after": trg_version_after,
            "applied_crawled_at": applied_crawled_at,
            "applied_ingested_date": applied_ingested_date,
            "src_cnt": src_cnt,
            "excluded_recheck_cnt": excluded_recheck_cnt,
            "already_present_cnt": already_present_cnt,
            "would_insert_cnt": would_insert_cnt,
            "inserted_cnt": inserted_cnt,
            "pairs_sha256": pairs_sha256,
            "expected_pairs_sha256": cfg["expected_pairs_sha256"],
            "manifest_uri": manifest_uri,
            "receipt_uri": receipt_uri,
            "merge_metrics": metrics,
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        try:
            notebookutils.fs.put(receipt_uri, json.dumps(summary, ensure_ascii=False), True)
        except Exception as rec_exc:
            print(
                json.dumps(
                    {
                        "stage": "POST_COMMIT_RECEIPT_WRITE_FAILED",
                        "target_env": target_env,
                        "attempt_id": attempt_id,
                        "manifest_uri": manifest_uri,
                        "receipt_uri": receipt_uri,
                        "trg_version_merge": merge_ver,
                        "trg_version_after": trg_version_after,
                        "applied_crawled_at": applied_crawled_at,
                        "pairs_sha256": pairs_sha256,
                        "error": str(rec_exc),
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
            raise
        notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))
    finally:
        for pdf in reversed(persisted_dfs):
            try:
                pdf.unpersist()
            except Exception:
                pass
