# ADR-0005, ADR-0008, ADR-0010
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from lakehouse.vsvn_core.migrations.kit import MigrationSpec, compute_checksum

MIGRATION_ID = "20261223_01_update_destination_strapi_id"
LOCK_ID = "wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M"

ID_MAP: dict[str, str] = {
    "u7yat2bqh1nt6fsr0n1oetxi": "qvmhgxzoo374tri8vgv32ovs",
    "bp8qiwiqxt7ewmytbcj7xpux": "z5ijlxf358vecs043y36w6s2",
    "a1c4sgog7dla67o3g5sax1su": "nwzsg28kmk8h4xkai5udjwy7",
    "w19enljopssk76xuywtxg835": "fh2ik0okgqebb0cfcds25e46",
}
OLD_IDS: tuple[str, ...] = tuple(ID_MAP.keys())
NEW_IDS: tuple[str, ...] = tuple(ID_MAP.values())
OLD_ID_SET: frozenset[str] = frozenset(OLD_IDS)
NEW_ID_SET: frozenset[str] = frozenset(NEW_IDS)
ID_PATTERN = re.compile(r"^[a-z0-9]{24}$")

SLV_DEST_FQ = "lh_vv_silver.dbo.slv_enr_poi_destination"
SLV_OVERRIDE_FQ = "lh_vv_silver.dbo.slv_poi_change_field_override"
GLD_POI_INFO_FQ = "lh_vv_gold.dbo.gld_srv_poi_info"
GLD_PRODUCT_OFFER_FQ = "lh_vv_gold.dbo.gld_srv_product_offer"
BRZ_INIT_3P_STAGING_FQ = "lh_vv_bronze.dbo.brz_init_3rd_crawler_poi_stream"

POI_INFO_HASH_COLS: tuple[str, ...] = (
    "poi_id",
    "poi_name",
    "source_name",
    "business_sector",
    "business_category",
    "subcategory_tags",
    "destination_id",
    "destination_name",
    "full_address",
    "old_address",
    "street",
    "ward",
    "district",
    "city",
    "country_code",
    "postal_code",
    "lat",
    "lng",
    "phone",
    "email",
    "website_url",
    "operating_status",
    "is_verified",
    "is_recommended",
    "is_bookable",
    "is_active",
    "operating_hours",
    "holiday_exceptions",
    "rating_overall",
    "rating_count",
    "review_count",
    "price_level",
    "price_min",
    "price_max",
    "cover_id",
    "cover_blob_url",
)

PRODUCT_OFFER_HASH_COLS: tuple[str, ...] = (
    "product_id",
    "name",
    "lang",
    "product_type",
    "is_bookable",
    "product_line",
    "price_level",
    "original_price",
    "marketing_price",
    "markup_percent",
    "variant_count",
    "active_variant_count",
    "variants_json",
    "variant_tickets",
    "variant_dates",
    "variant_hotels",
    "variant_age_groups",
    "variant_room_types",
    "variant_departures",
    "variant_statuses",
    "product_attributes",
    "business_service_id",
    "source_id",
    "product_post_id",
    "poi_id",
    "destination_id",
)

TECH_NAMES: tuple[str, ...] = (
    "row_hash",
    "created_at",
    "updated_at",
    "deleted_at",
    "load_origin",
)
TECH_NAMES_LOWER: frozenset[str] = frozenset(c.lower() for c in TECH_NAMES)

SLV_DEST_REQUIRED_COLS: tuple[str, ...] = (
    "poi_id",
    "destination",
    "destination_id",
    "destination_portal_id",
    "destination_name",
)
SLV_OVERRIDE_REQUIRED_COLS: tuple[str, ...] = (
    "entity",
    "field_name",
    "field_value",
    "is_explicit_null",
)
GLD_POI_INFO_REQUIRED_COLS: tuple[str, ...] = POI_INFO_HASH_COLS + (
    "row_hash",
    "updated_at",
    "deleted_at",
    "load_origin",
)
GLD_PRODUCT_OFFER_REQUIRED_COLS: tuple[str, ...] = PRODUCT_OFFER_HASH_COLS + (
    "is_active",
    "row_hash",
    "updated_at",
    "deleted_at",
)

MAX_DISTINCT_VALUES = 20_000
BRONZE_MAX_ROWS = 5_000

RETRYABLE_DELTA_TOKENS: tuple[str, ...] = (
    "ConcurrentAppendException",
    "ConcurrentDeleteReadException",
    "ConcurrentDeleteDeleteException",
    "ConcurrentTransactionException",
    "ConcurrentWriteException",
    "MetadataChangedException",
    "ProtocolChangedException",
)

STATUS_UNCHANGED = "UNCHANGED"
STATUS_REMAPPED = "REMAPPED"
STATUS_NON_CANONICAL = "NON_CANONICAL"
STATUS_SHAPE_BLOCKED = "SHAPE_BLOCKED"
STATUS_INVALID_JSON = "INVALID_JSON"
BLOCKING_STATUSES: frozenset[str] = frozenset(
    {STATUS_NON_CANONICAL, STATUS_SHAPE_BLOCKED, STATUS_INVALID_JSON}
)


def _dumps_compact(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _row_as_dict(row: Any) -> dict[str, Any]:
    if isinstance(row, dict):
        return row
    if hasattr(row, "asDict"):
        return dict(row.asDict(recursive=False))
    if hasattr(row, "__fields__"):
        return {name: row[idx] for idx, name in enumerate(row.__fields__)}
    return dict(row)


def remap_id_array_json(text: str | None) -> tuple[str | None, str]:
    if text is None:
        return None, STATUS_UNCHANGED
    try:
        parsed = json.loads(text)
    except Exception:
        return None, STATUS_INVALID_JSON
    if not isinstance(parsed, list):
        return None, STATUS_SHAPE_BLOCKED
    has_old = False
    for elem in parsed:
        if elem is None:
            continue
        if not isinstance(elem, str):
            return None, STATUS_SHAPE_BLOCKED
        if elem in ID_MAP:
            has_old = True
    if not has_old:
        return None, STATUS_UNCHANGED
    if _dumps_compact(parsed) != text:
        return None, STATUS_NON_CANONICAL
    remapped = [ID_MAP[elem] if isinstance(elem, str) and elem in ID_MAP else elem for elem in parsed]
    return _dumps_compact(remapped), STATUS_REMAPPED


def remap_destination_objects_json(text: str | None) -> tuple[str | None, str]:
    if text is None:
        return None, STATUS_UNCHANGED
    try:
        parsed = json.loads(text)
    except Exception:
        return None, STATUS_INVALID_JSON
    if not isinstance(parsed, list):
        return None, STATUS_SHAPE_BLOCKED
    has_old = False
    for item in parsed:
        if not isinstance(item, dict):
            return None, STATUS_SHAPE_BLOCKED
        if "strapi_document_id" in item:
            val = item["strapi_document_id"]
            if val is not None and not isinstance(val, str):
                return None, STATUS_SHAPE_BLOCKED
            if isinstance(val, str) and val in ID_MAP:
                has_old = True
    if not has_old:
        return None, STATUS_UNCHANGED
    if _dumps_compact(parsed) != text:
        return None, STATUS_NON_CANONICAL
    remapped = [
        {
            k: (ID_MAP[v] if k == "strapi_document_id" and isinstance(v, str) and v in ID_MAP else v)
            for k, v in item.items()
        }
        for item in parsed
    ]
    return _dumps_compact(remapped), STATUS_REMAPPED


def remap_bronze_payload_json(text: str | None) -> tuple[str | None, str]:
    if text is None:
        return None, STATUS_UNCHANGED
    try:
        parsed = json.loads(text)
    except Exception:
        return None, STATUS_INVALID_JSON
    if not isinstance(parsed, dict):
        return None, STATUS_SHAPE_BLOCKED
    poi_addr = parsed.get("poi_address")
    if poi_addr is None:
        return None, STATUS_UNCHANGED
    if not isinstance(poi_addr, dict):
        return None, STATUS_SHAPE_BLOCKED
    extras = poi_addr.get("destination_extra_infos")
    if extras is None:
        return None, STATUS_UNCHANGED
    if not isinstance(extras, list):
        return None, STATUS_SHAPE_BLOCKED
    has_old = False
    for item in extras:
        if not isinstance(item, dict):
            return None, STATUS_SHAPE_BLOCKED
        if "strapiDestinationIds" in item:
            val = item["strapiDestinationIds"]
            if val is not None and not isinstance(val, str):
                return None, STATUS_SHAPE_BLOCKED
            if isinstance(val, str) and val in ID_MAP:
                has_old = True
    if not has_old:
        return None, STATUS_UNCHANGED
    if _dumps_compact(parsed) != text:
        return None, STATUS_NON_CANONICAL
    remapped_extras = [
        {
            k: (ID_MAP[v] if k == "strapiDestinationIds" and isinstance(v, str) and v in ID_MAP else v)
            for k, v in item.items()
        }
        for item in extras
    ]
    remapped_addr = {
        k: (remapped_extras if k == "destination_extra_infos" else v) for k, v in poi_addr.items()
    }
    remapped_doc = {k: (remapped_addr if k == "poi_address" else v) for k, v in parsed.items()}
    return _dumps_compact(remapped_doc), STATUS_REMAPPED


def check_silver_destination_alignment(dest_json: str | None, dest_id_json: str | None) -> bool:
    if dest_json is None and dest_id_json is None:
        return True
    if dest_json is None or dest_id_json is None:
        return False
    try:
        objs = json.loads(dest_json)
        ids = json.loads(dest_id_json)
    except Exception:
        return False
    if not isinstance(objs, list) or not isinstance(ids, list) or len(objs) != len(ids):
        return False
    for obj, did in zip(objs, ids, strict=True):
        if not isinstance(obj, dict):
            return False
        if obj.get("strapi_document_id") != did:
            return False
    return True


def count_id_occurrences_in_array(
    text: str | None,
    target_ids: Sequence[str],
) -> tuple[dict[str, int], bool]:
    counts = {tid: 0 for tid in target_ids}
    if text is None:
        return counts, False
    try:
        parsed = json.loads(text)
    except Exception:
        return counts, False
    if not isinstance(parsed, list):
        return counts, False
    target_set = set(target_ids)
    present_old = set()
    present_new = set()
    for elem in parsed:
        if isinstance(elem, str):
            if elem in target_set:
                counts[elem] += 1
            if elem in OLD_ID_SET:
                present_old.add(elem)
            if elem in NEW_ID_SET:
                present_new.add(elem)
    co_occurs = any(ID_MAP[oid] in present_new for oid in present_old)
    return counts, co_occurs


def count_id_occurrences_in_dest_objects(
    text: str | None,
    target_ids: Sequence[str],
) -> tuple[dict[str, int], bool]:
    counts = {tid: 0 for tid in target_ids}
    if text is None:
        return counts, False
    try:
        parsed = json.loads(text)
    except Exception:
        return counts, False
    if not isinstance(parsed, list):
        return counts, False
    target_set = set(target_ids)
    present_old = set()
    present_new = set()
    for item in parsed:
        if not isinstance(item, dict):
            continue
        val = item.get("strapi_document_id")
        if isinstance(val, str):
            if val in target_set:
                counts[val] += 1
            if val in OLD_ID_SET:
                present_old.add(val)
            if val in NEW_ID_SET:
                present_new.add(val)
    co_occurs = any(ID_MAP[oid] in present_new for oid in present_old)
    return counts, co_occurs


def _with_delta_retry(fn: Callable[[], Any], max_attempts: int = 3) -> Any:
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            msg = str(exc)
            retryable = any(tok in msg for tok in RETRYABLE_DELTA_TOKENS)
            if not retryable or attempt + 1 >= max_attempts:
                raise
            time.sleep(0.5 * (2**attempt))
    return None


def physical_hash_cols(columns: Sequence[str]) -> tuple[str, ...]:
    return tuple(c for c in columns if c.lower() not in TECH_NAMES_LOWER)


def build_hash_sql(
    schema_types: Mapping[str, str],
    ordered_cols: Sequence[str],
    alias: str = "t",
    destination_id_override: str | None = None,
) -> str:
    parts: list[str] = []
    for col in ordered_cols:
        if col not in schema_types:
            raise KeyError(f"Missing column {col!r} in schema_types")
        dtype = schema_types[col].strip().lower()
        base_expr = (
            destination_id_override
            if col == "destination_id" and destination_id_override is not None
            else f"{alias}.`{col}`"
        )
        if dtype in {"timestamp", "timestamp_ntz"}:
            val_expr = f"unix_micros({base_expr})"
        elif dtype == "date":
            val_expr = f"CAST({base_expr} AS STRING)"
        else:
            val_expr = base_expr
        parts.append(f"'{col}', {val_expr}")
    return f"sha2(to_json(named_struct({', '.join(parts)})), 256)"


def build_old_id_like_predicate(col_expr: str) -> str:
    return "(" + " OR ".join(f"{col_expr} LIKE '%{oid}%'" for oid in OLD_IDS) + ")"


def build_new_id_like_predicate(col_expr: str) -> str:
    return "(" + " OR ".join(f"{col_expr} LIKE '%{nid}%'" for nid in NEW_IDS) + ")"


def build_slv_dest_distinct_candidates_sql(
    target_fq: str = SLV_DEST_FQ,
    version: int | None = None,
    limit: int = MAX_DISTINCT_VALUES + 1,
) -> str:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    pred = f"{build_old_id_like_predicate('`destination`')} OR {build_old_id_like_predicate('`destination_id`')}"
    return (
        f"SELECT `destination`, `destination_id`, COUNT(*) AS cnt "
        f"FROM {target_fq}{ver_clause} "
        f"WHERE {pred} "
        f"GROUP BY `destination`, `destination_id` "
        f"LIMIT {limit}"
    )


def build_slv_dest_new_id_agg_sql(
    target_fq: str = SLV_DEST_FQ,
    version: int | None = None,
) -> str:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    pred = f"{build_new_id_like_predicate('`destination`')} OR {build_new_id_like_predicate('`destination_id`')}"
    dest_schema = "array<struct<strapi_document_id:string>>"
    dest_occ_exprs = ", ".join(
        f"COALESCE(SUM(CASE WHEN from_json(`destination`, '{dest_schema}') IS NULL THEN 0 "
        f"ELSE size(filter(from_json(`destination`, '{dest_schema}'), x -> x.strapi_document_id = '{nid}')) END), 0) AS dest_occ_{i}"
        for i, nid in enumerate(NEW_IDS)
    )
    did_occ_exprs = ", ".join(
        f"COALESCE(SUM(CASE WHEN from_json(`destination_id`, 'array<string>') IS NULL THEN 0 "
        f"ELSE size(filter(from_json(`destination_id`, 'array<string>'), x -> x = '{nid}')) END), 0) AS did_occ_{i}"
        for i, nid in enumerate(NEW_IDS)
    )
    return (
        f"SELECT COUNT(*) AS new_rows, {dest_occ_exprs}, {did_occ_exprs} "
        f"FROM {target_fq}{ver_clause} "
        f"WHERE {pred}"
    )


def build_slv_override_distinct_candidates_sql(
    target_fq: str = SLV_OVERRIDE_FQ,
    version: int | None = None,
    limit: int = MAX_DISTINCT_VALUES + 1,
) -> str:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    pred = build_old_id_like_predicate("`field_value`")
    return (
        f"SELECT `field_value`, COUNT(*) AS cnt "
        f"FROM {target_fq}{ver_clause} "
        f"WHERE `entity` = 'srv_poi_info' "
        f"AND `field_name` = 'destination_id' "
        f"AND `field_value` IS NOT NULL "
        f"AND {pred} "
        f"GROUP BY `field_value` "
        f"LIMIT {limit}"
    )


def build_array_new_id_agg_sql(
    target_fq: str,
    value_col: str,
    *,
    version: int | None = None,
    extra_where: str = "",
) -> str:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    pred = build_new_id_like_predicate(f"`{value_col}`")
    occ_exprs = ", ".join(
        f"COALESCE(SUM(CASE WHEN from_json(`{value_col}`, 'array<string>') IS NULL THEN 0 "
        f"ELSE size(filter(from_json(`{value_col}`, 'array<string>'), x -> x = '{nid}')) END), 0) AS occ_{i}"
        for i, nid in enumerate(NEW_IDS)
    )
    extra = f"{extra_where} AND " if extra_where else ""
    return (
        f"SELECT COUNT(*) AS new_rows, {occ_exprs} "
        f"FROM {target_fq}{ver_clause} "
        f"WHERE {extra}`{value_col}` IS NOT NULL AND {pred}"
    )


def build_gld_distinct_candidates_sql(
    target_fq: str,
    version: int | None = None,
    limit: int = MAX_DISTINCT_VALUES + 1,
) -> str:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    pred = build_old_id_like_predicate("`destination_id`")
    return (
        f"SELECT `destination_id`, COUNT(*) AS cnt "
        f"FROM {target_fq}{ver_clause} "
        f"WHERE `destination_id` IS NOT NULL AND {pred} "
        f"GROUP BY `destination_id` "
        f"LIMIT {limit}"
    )


def build_gld_poi_info_proof_sql(
    schema_types: Mapping[str, str],
    phys_cols: Sequence[str],
    scope_view: str,
    target_fq: str = GLD_POI_INFO_FQ,
    version: int | None = None,
    exclude_pre_version: int | None = None,
) -> str:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    h_node = build_hash_sql(schema_types, POI_INFO_HASH_COLS, alias="t")
    h_phys = build_hash_sql(schema_types, phys_cols, alias="t")
    anti_clause = ""
    if exclude_pre_version is not None:
        anti_clause = (
            f" LEFT ANTI JOIN ("
            f"SELECT p.`poi_id`, p.`destination_id`, p.`row_hash`, p.`updated_at` "
            f"FROM {target_fq} VERSION AS OF {exclude_pre_version} AS p "
            f"INNER JOIN {scope_view} AS pm ON p.`destination_id` = pm.`target_text`"
            f") AS pre_same ON t.`poi_id` <=> pre_same.`poi_id` "
            f"AND t.`destination_id` <=> pre_same.`destination_id` "
            f"AND t.`row_hash` <=> pre_same.`row_hash` "
            f"AND t.`updated_at` <=> pre_same.`updated_at`"
        )
    return (
        f"SELECT COALESCE(t.`load_origin`, '__NULL__') AS load_origin_class, "
        f"COUNT(*) AS total_rows, "
        f"SUM(CASE WHEN t.`row_hash` = {h_node} THEN 1 ELSE 0 END) AS matched_node, "
        f"SUM(CASE WHEN t.`row_hash` = {h_phys} THEN 1 ELSE 0 END) AS matched_phys, "
        f"SUM(CASE WHEN t.`row_hash` = {h_node} OR t.`row_hash` = {h_phys} THEN 0 ELSE 1 END) AS unproven "
        f"FROM {target_fq}{ver_clause} AS t "
        f"INNER JOIN {scope_view} AS m ON t.`destination_id` = m.`target_text`"
        f"{anti_clause} "
        f"GROUP BY COALESCE(t.`load_origin`, '__NULL__')"
    )


def build_gld_product_offer_proof_sql(
    schema_types: Mapping[str, str],
    scope_view: str,
    target_fq: str = GLD_PRODUCT_OFFER_FQ,
    version: int | None = None,
    exclude_pre_version: int | None = None,
) -> str:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    h_node = build_hash_sql(schema_types, PRODUCT_OFFER_HASH_COLS, alias="t")
    anti_clause = ""
    if exclude_pre_version is not None:
        anti_clause = (
            f" LEFT ANTI JOIN ("
            f"SELECT p.`product_id`, p.`destination_id`, p.`row_hash`, p.`updated_at` "
            f"FROM {target_fq} VERSION AS OF {exclude_pre_version} AS p "
            f"INNER JOIN {scope_view} AS pm ON p.`destination_id` = pm.`target_text`"
            f") AS pre_same ON t.`product_id` <=> pre_same.`product_id` "
            f"AND t.`destination_id` <=> pre_same.`destination_id` "
            f"AND t.`row_hash` <=> pre_same.`row_hash` "
            f"AND t.`updated_at` <=> pre_same.`updated_at`"
        )
    return (
        f"SELECT 'ALL' AS load_origin_class, "
        f"COUNT(*) AS total_rows, "
        f"SUM(CASE WHEN t.`row_hash` = {h_node} THEN 1 ELSE 0 END) AS matched_node, "
        f"CAST(0 AS BIGINT) AS matched_phys, "
        f"SUM(CASE WHEN t.`row_hash` = {h_node} THEN 0 ELSE 1 END) AS unproven "
        f"FROM {target_fq}{ver_clause} AS t "
        f"INNER JOIN {scope_view} AS m ON t.`destination_id` = m.`target_text`"
        f"{anti_clause}"
    )


def build_slv_dest_merge_sql(view_name: str, target_fq: str = SLV_DEST_FQ) -> str:
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {view_name} AS s\n"
        f"ON t.`destination` <=> s.`old_destination`\n"
        f"   AND t.`destination_id` <=> s.`old_destination_id`\n"
        f"WHEN MATCHED THEN UPDATE SET\n"
        f"    t.`destination` = s.`new_destination`,\n"
        f"    t.`destination_id` = s.`new_destination_id`"
    )


def build_slv_override_merge_sql(view_name: str, target_fq: str = SLV_OVERRIDE_FQ) -> str:
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {view_name} AS s\n"
        f"ON t.`entity` = 'srv_poi_info'\n"
        f"   AND t.`field_name` = 'destination_id'\n"
        f"   AND t.`field_value` IS NOT NULL\n"
        f"   AND t.`field_value` = s.`old_text`\n"
        f"WHEN MATCHED THEN UPDATE SET\n"
        f"    t.`field_value` = s.`new_text`"
    )


def build_gld_poi_info_merge_sql(
    view_name: str,
    schema_types: Mapping[str, str],
    phys_cols: Sequence[str],
    target_fq: str = GLD_POI_INFO_FQ,
) -> str:
    h_node_old = build_hash_sql(schema_types, POI_INFO_HASH_COLS, alias="t")
    h_node_new = build_hash_sql(
        schema_types, POI_INFO_HASH_COLS, alias="t", destination_id_override="s.`new_text`"
    )
    clause_node = (
        f"WHEN MATCHED AND t.`row_hash` = {h_node_old} THEN UPDATE SET\n"
        f"    t.`destination_id` = s.`new_text`,\n"
        f"    t.`row_hash` = {h_node_new},\n"
        f"    t.`updated_at` = current_timestamp()"
    )
    if tuple(phys_cols) == POI_INFO_HASH_COLS:
        clauses = clause_node
    else:
        h_phys_old = build_hash_sql(schema_types, phys_cols, alias="t")
        h_phys_new = build_hash_sql(
            schema_types, phys_cols, alias="t", destination_id_override="s.`new_text`"
        )
        clause_phys = (
            f"WHEN MATCHED AND t.`row_hash` = {h_phys_old} THEN UPDATE SET\n"
            f"    t.`destination_id` = s.`new_text`,\n"
            f"    t.`row_hash` = {h_phys_new},\n"
            f"    t.`updated_at` = current_timestamp()"
        )
        clauses = f"{clause_node}\n{clause_phys}"
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {view_name} AS s\n"
        f"ON t.`destination_id` = s.`old_text`\n"
        f"{clauses}"
    )


def build_gld_product_offer_merge_sql(
    view_name: str,
    schema_types: Mapping[str, str],
    target_fq: str = GLD_PRODUCT_OFFER_FQ,
) -> str:
    h_old = build_hash_sql(schema_types, PRODUCT_OFFER_HASH_COLS, alias="t")
    h_new = build_hash_sql(
        schema_types, PRODUCT_OFFER_HASH_COLS, alias="t", destination_id_override="s.`new_text`"
    )
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {view_name} AS s\n"
        f"ON t.`destination_id` = s.`old_text`\n"
        f"WHEN MATCHED AND t.`row_hash` = {h_old} THEN UPDATE SET\n"
        f"    t.`destination_id` = s.`new_text`,\n"
        f"    t.`row_hash` = {h_new},\n"
        f"    t.`updated_at` = current_timestamp()"
    )


def build_bronze_staging_merge_sql(view_name: str, target_fq: str = BRZ_INIT_3P_STAGING_FQ) -> str:
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {view_name} AS s\n"
        f"ON t.`source_id` = s.`source_id`\n"
        f"   AND t.`normalized_payload` = s.`old_text`\n"
        f"WHEN MATCHED THEN UPDATE SET\n"
        f"    t.`normalized_payload` = s.`new_text`"
    )


def _recent_history_entries(spark: Any, fq: str, limit: int = 10) -> list[dict[str, Any]]:
    # INV-007
    rows = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT {limit}").collect()
    if not rows:
        raise RuntimeError(f"Empty DESCRIBE HISTORY for {fq}")
    entries: list[dict[str, Any]] = []
    for r in rows:
        row_dict = _row_as_dict(r)
        metrics = row_dict.get("operationMetrics")
        entries.append(
            {
                "version": int(row_dict["version"]),
                "operation": str(row_dict.get("operation") or ""),
                "operationMetrics": dict(metrics) if isinstance(metrics, Mapping) else {},
            }
        )
    return entries


def _latest_history_entry(spark: Any, fq: str) -> dict[str, Any]:
    return _recent_history_entries(spark, fq, limit=1)[0]


def _table_schema_types(spark: Any, fq: str) -> tuple[list[str], dict[str, str]]:
    df = spark.table(fq)
    cols: list[str] = []
    types: dict[str, str] = {}
    for name, dtype in df.dtypes:
        cols.append(name)
        types[name] = dtype
    return cols, types


def _table_row_count(spark: Any, fq: str, version: int | None = None) -> int:
    ver_clause = f" VERSION AS OF {version}" if version is not None else ""
    row = _row_as_dict(spark.sql(f"SELECT COUNT(*) AS cnt FROM {fq}{ver_clause}").first())
    return int(row["cnt"])


def _init_status_counts() -> dict[str, int]:
    return {
        STATUS_REMAPPED: 0,
        STATUS_UNCHANGED: 0,
        STATUS_NON_CANONICAL: 0,
        STATUS_SHAPE_BLOCKED: 0,
        STATUS_INVALID_JSON: 0,
    }


def _merge_occ(acc: dict[str, int], delta: Mapping[str, int], mult: int) -> None:
    for k, v in delta.items():
        acc[k] = acc.get(k, 0) + v * mult


def _build_string_struct_schema(cols: Sequence[str]) -> Any:
    try:
        from pyspark.sql.types import StringType, StructField, StructType

        return StructType([StructField(c, StringType(), True) for c in cols])
    except Exception:
        return list(cols)


def _create_temp_view(
    spark: Any,
    rows: list[tuple[Any, ...]],
    cols: Sequence[str],
    *,
    force_string_schema: bool = True,
) -> str:
    view_name = f"_v_mig_dest_{uuid.uuid4().hex[:12]}"
    schema: Any = _build_string_struct_schema(cols) if force_string_schema else list(cols)
    df = spark.createDataFrame(rows, schema=schema)
    df.createOrReplaceTempView(view_name)
    return view_name


def _drop_temp_view_safe(spark: Any, view_name: str) -> None:
    try:
        spark.catalog.dropTempView(view_name)
    except Exception:
        pass


def _run_scoped_proof_query(
    spark: Any,
    target_texts: Sequence[str],
    proof_sql_fn: Callable[[str], str],
) -> list[dict[str, Any]]:
    unique_texts = sorted(set(target_texts))
    if not unique_texts:
        return []
    view_name = _create_temp_view(spark, [(t,) for t in unique_texts], ("target_text",))
    try:
        return [_row_as_dict(r) for r in spark.sql(proof_sql_fn(view_name)).collect()]
    finally:
        _drop_temp_view_safe(spark, view_name)


def _evaluate_slv_dest(spark: Any, target_fq: str = SLV_DEST_FQ) -> dict[str, Any]:
    blocking: list[str] = []
    if not spark.catalog.tableExists(target_fq):
        blocking.append(f"{target_fq}: table does not exist")
        return {"table": target_fq, "exists": False, "blocking": blocking, "_value_map": []}
    cols, _ = _table_schema_types(spark, target_fq)
    missing = [c for c in SLV_DEST_REQUIRED_COLS if c not in cols]
    if missing:
        blocking.append(f"{target_fq}: missing required columns {missing}")
        return {"table": target_fq, "exists": True, "blocking": blocking, "_value_map": []}

    v_pre = _latest_history_entry(spark, target_fq)["version"]
    row_count = _table_row_count(spark, target_fq, v_pre)

    cand_rows = [
        _row_as_dict(r)
        for r in spark.sql(
            build_slv_dest_distinct_candidates_sql(
                target_fq, version=v_pre, limit=MAX_DISTINCT_VALUES + 1
            )
        ).collect()
    ]
    if len(cand_rows) > MAX_DISTINCT_VALUES:
        blocking.append(
            f"{target_fq}: distinct candidate pairs exceed cap {MAX_DISTINCT_VALUES}"
        )

    dest_status_counts = _init_status_counts()
    dest_id_status_counts = _init_status_counts()
    old_occ_dest = {oid: 0 for oid in OLD_IDS}
    old_occ_dest_id = {oid: 0 for oid in OLD_IDS}
    co_occ_rows = 0
    candidate_rows = 0
    planned_rows = 0
    value_map: list[tuple[str | None, str | None, str | None, str | None]] = []

    for r in cand_rows[:MAX_DISTINCT_VALUES]:
        d_raw = r["destination"]
        did_raw = r["destination_id"]
        cnt = int(r["cnt"])
        candidate_rows += cnt

        new_d, st_d = remap_destination_objects_json(d_raw)
        new_did, st_did = remap_id_array_json(did_raw)
        dest_status_counts[st_d] += cnt
        dest_id_status_counts[st_did] += cnt

        occ_d, co_d = count_id_occurrences_in_dest_objects(d_raw, OLD_IDS)
        occ_did, co_did = count_id_occurrences_in_array(did_raw, OLD_IDS)
        _merge_occ(old_occ_dest, occ_d, cnt)
        _merge_occ(old_occ_dest_id, occ_did, cnt)
        if co_d or co_did:
            co_occ_rows += cnt

        if st_d in BLOCKING_STATUSES:
            blocking.append(f"{target_fq}.destination: {st_d} ({cnt} rows)")
        if st_did in BLOCKING_STATUSES:
            blocking.append(f"{target_fq}.destination_id: {st_did} ({cnt} rows)")

        if st_d not in BLOCKING_STATUSES and st_did not in BLOCKING_STATUSES:
            if st_d == STATUS_REMAPPED or st_did == STATUS_REMAPPED:
                final_d = new_d if st_d == STATUS_REMAPPED else d_raw
                final_did = new_did if st_did == STATUS_REMAPPED else did_raw
                aligned_before = check_silver_destination_alignment(d_raw, did_raw)
                aligned_after = check_silver_destination_alignment(final_d, final_did)
                if aligned_before and not aligned_after:
                    blocking.append(
                        f"{target_fq}: destination/destination_id alignment broken ({cnt} rows)"
                    )
                else:
                    planned_rows += cnt
                    value_map.append((d_raw, did_raw, final_d, final_did))

    agg_row = _row_as_dict(
        spark.sql(build_slv_dest_new_id_agg_sql(target_fq, version=v_pre)).first()
    )
    pre_new_rows = int(agg_row.get("new_rows") or 0)
    new_occ_dest = {nid: int(agg_row.get(f"dest_occ_{i}") or 0) for i, nid in enumerate(NEW_IDS)}
    new_occ_dest_id = {nid: int(agg_row.get(f"did_occ_{i}") or 0) for i, nid in enumerate(NEW_IDS)}

    return {
        "table": target_fq,
        "exists": True,
        "v_pre": v_pre,
        "row_count": row_count,
        "candidate_rows": candidate_rows,
        "distinct_candidate_values": min(len(cand_rows), MAX_DISTINCT_VALUES),
        "planned_rows": planned_rows,
        "status_counts": {
            "destination": dest_status_counts,
            "destination_id": dest_id_status_counts,
        },
        "old_id_occurrences": {
            "destination": old_occ_dest,
            "destination_id": old_occ_dest_id,
        },
        "new_id_occurrences": {
            "destination": new_occ_dest,
            "destination_id": new_occ_dest_id,
        },
        "co_occurrence_rows": co_occ_rows,
        "pre_existing_new_id_rows": pre_new_rows,
        "blocking": blocking,
        "_value_map": value_map,
    }


def _evaluate_array_table(
    spark: Any,
    target_fq: str,
    *,
    required_cols: Sequence[str],
    value_col: str,
    candidate_sql_fn: Callable[[str, int | None, int], str],
    extra_where: str = "",
    is_gold_poi_info: bool = False,
    is_gold_product_offer: bool = False,
) -> dict[str, Any]:
    blocking: list[str] = []
    if not spark.catalog.tableExists(target_fq):
        blocking.append(f"{target_fq}: table does not exist")
        return {"table": target_fq, "exists": False, "blocking": blocking, "_value_map": []}
    cols, schema_types = _table_schema_types(spark, target_fq)
    missing = [c for c in required_cols if c not in cols]
    if missing:
        blocking.append(f"{target_fq}: missing required columns {missing}")
        return {"table": target_fq, "exists": True, "blocking": blocking, "_value_map": []}

    v_pre = _latest_history_entry(spark, target_fq)["version"]
    row_count = _table_row_count(spark, target_fq, v_pre)

    cand_rows = [
        _row_as_dict(r)
        for r in spark.sql(
            candidate_sql_fn(target_fq, v_pre, MAX_DISTINCT_VALUES + 1)
        ).collect()
    ]
    if len(cand_rows) > MAX_DISTINCT_VALUES:
        blocking.append(f"{target_fq}: distinct candidate values exceed cap {MAX_DISTINCT_VALUES}")

    status_counts = _init_status_counts()
    old_occ = {oid: 0 for oid in OLD_IDS}
    co_occ_rows = 0
    candidate_rows = 0
    planned_rows = 0
    value_map: list[tuple[str, str]] = []

    for r in cand_rows[:MAX_DISTINCT_VALUES]:
        raw_val = r[value_col]
        cnt = int(r["cnt"])
        candidate_rows += cnt
        new_val, st = remap_id_array_json(raw_val)
        status_counts[st] += cnt
        occ, co_occ = count_id_occurrences_in_array(raw_val, OLD_IDS)
        _merge_occ(old_occ, occ, cnt)
        if co_occ:
            co_occ_rows += cnt
        if st in BLOCKING_STATUSES:
            blocking.append(f"{target_fq}.{value_col}: {st} ({cnt} rows)")
        elif st == STATUS_REMAPPED and new_val is not None:
            planned_rows += cnt
            value_map.append((raw_val, new_val))

    agg_row = _row_as_dict(
        spark.sql(
            build_array_new_id_agg_sql(
                target_fq, value_col, version=v_pre, extra_where=extra_where
            )
        ).first()
    )
    pre_new_rows = int(agg_row.get("new_rows") or 0)
    new_occ = {nid: int(agg_row.get(f"occ_{i}") or 0) for i, nid in enumerate(NEW_IDS)}

    result: dict[str, Any] = {
        "table": target_fq,
        "exists": True,
        "v_pre": v_pre,
        "row_count": row_count,
        "candidate_rows": candidate_rows,
        "distinct_candidate_values": min(len(cand_rows), MAX_DISTINCT_VALUES),
        "planned_rows": planned_rows,
        "status_counts": status_counts,
        "old_id_occurrences": old_occ,
        "new_id_occurrences": new_occ,
        "co_occurrence_rows": co_occ_rows,
        "pre_existing_new_id_rows": pre_new_rows,
        "blocking": blocking,
        "_value_map": value_map,
        "_schema_types": schema_types,
    }

    remapped_old_texts = [old_t for old_t, _ in value_map]

    if is_gold_poi_info:
        phys_cols = physical_hash_cols(cols)
        result["physical_order_equals_out_cols"] = phys_cols == POI_INFO_HASH_COLS
        result["_phys_cols"] = phys_cols
        proof_by_class: dict[str, dict[str, int]] = {}
        if remapped_old_texts:
            proof_rows = _run_scoped_proof_query(
                spark,
                remapped_old_texts,
                lambda v: build_gld_poi_info_proof_sql(
                    schema_types, phys_cols, v, target_fq, version=v_pre
                ),
            )
            proof_total = 0
            for pr in proof_rows:
                cls_name = str(pr["load_origin_class"])
                unproven = int(pr["unproven"] or 0)
                cls_total = int(pr["total_rows"] or 0)
                proof_total += cls_total
                proof_by_class[cls_name] = {
                    "total_rows": cls_total,
                    "matched_node": int(pr["matched_node"] or 0),
                    "matched_phys": int(pr["matched_phys"] or 0),
                    "unproven": unproven,
                }
                if unproven > 0:
                    blocking.append(
                        f"{target_fq}: hash proof failed for load_origin={cls_name} ({unproven} unproven rows)"
                    )
            if proof_total != planned_rows:
                blocking.append(
                    f"{target_fq}: hash proof row count mismatch (proof_total={proof_total}, planned_rows={planned_rows})"
                )
        result["proof_by_class"] = proof_by_class

    if is_gold_product_offer:
        proof_by_class = {}
        if remapped_old_texts:
            proof_rows = _run_scoped_proof_query(
                spark,
                remapped_old_texts,
                lambda v: build_gld_product_offer_proof_sql(
                    schema_types, v, target_fq, version=v_pre
                ),
            )
            proof_total = 0
            for pr in proof_rows:
                cls_name = str(pr["load_origin_class"])
                unproven = int(pr["unproven"] or 0)
                cls_total = int(pr["total_rows"] or 0)
                proof_total += cls_total
                proof_by_class[cls_name] = {
                    "total_rows": cls_total,
                    "matched_node": int(pr["matched_node"] or 0),
                    "matched_phys": int(pr["matched_phys"] or 0),
                    "unproven": unproven,
                }
                if unproven > 0:
                    blocking.append(
                        f"{target_fq}: hash proof failed ({unproven} unproven rows)"
                    )
            if proof_total != planned_rows:
                blocking.append(
                    f"{target_fq}: hash proof row count mismatch (proof_total={proof_total}, planned_rows={planned_rows})"
                )
        result["proof_by_class"] = proof_by_class

    return result


def _evaluate_bronze_staging(
    spark: Any,
    target_fq: str = BRZ_INIT_3P_STAGING_FQ,
) -> dict[str, Any]:
    if not spark.catalog.tableExists(target_fq):
        return {
            "table": target_fq,
            "exists": False,
            "skipped_reason": "TABLE_ABSENT",
            "planned_rows": 0,
            "_value_map": [],
        }
    v_pre = _latest_history_entry(spark, target_fq)["version"]
    pred = build_old_id_like_predicate("`normalized_payload`")
    rows = [
        _row_as_dict(r)
        for r in spark.sql(
            f"SELECT `source_id`, `normalized_payload`, COUNT(*) AS cnt "
            f"FROM {target_fq} VERSION AS OF {v_pre} "
            f"WHERE `source_id` IS NOT NULL AND `normalized_payload` IS NOT NULL AND {pred} "
            f"GROUP BY `source_id`, `normalized_payload` "
            f"LIMIT {BRONZE_MAX_ROWS + 1}"
        ).collect()
    ]
    if len(rows) > BRONZE_MAX_ROWS:
        return {
            "table": target_fq,
            "exists": True,
            "v_pre": v_pre,
            "skipped_reason": f"OVER_CAP_{BRONZE_MAX_ROWS}",
            "candidate_rows": sum(int(r["cnt"]) for r in rows),
            "planned_rows": 0,
            "_value_map": [],
        }
    status_counts = _init_status_counts()
    value_map: list[tuple[Any, str, str]] = []
    seen_keys: set[tuple[Any, str]] = set()
    planned_rows = 0
    candidate_rows = 0
    for r in rows:
        sid = r["source_id"]
        raw = r["normalized_payload"]
        cnt = int(r["cnt"])
        candidate_rows += cnt
        new_val, st = remap_bronze_payload_json(raw)
        status_counts[st] += cnt
        if st == STATUS_REMAPPED and new_val is not None and sid is not None:
            key = (sid, raw)
            if key not in seen_keys:
                seen_keys.add(key)
                value_map.append((sid, raw, new_val))
            planned_rows += cnt
    return {
        "table": target_fq,
        "exists": True,
        "v_pre": v_pre,
        "skipped_reason": None,
        "candidate_rows": candidate_rows,
        "distinct_candidate_values": len(rows),
        "planned_rows": planned_rows,
        "status_counts": status_counts,
        "_value_map": value_map,
    }


def evaluate_table(spark: Any, table_key: str) -> dict[str, Any]:
    if table_key == "slv_enr_poi_destination":
        return _evaluate_slv_dest(spark, SLV_DEST_FQ)
    if table_key == "slv_poi_change_field_override":
        return _evaluate_array_table(
            spark,
            SLV_OVERRIDE_FQ,
            required_cols=SLV_OVERRIDE_REQUIRED_COLS,
            value_col="field_value",
            candidate_sql_fn=build_slv_override_distinct_candidates_sql,
            extra_where="`entity` = 'srv_poi_info' AND `field_name` = 'destination_id'",
        )
    if table_key == "gld_srv_poi_info":
        return _evaluate_array_table(
            spark,
            GLD_POI_INFO_FQ,
            required_cols=GLD_POI_INFO_REQUIRED_COLS,
            value_col="destination_id",
            candidate_sql_fn=build_gld_distinct_candidates_sql,
            is_gold_poi_info=True,
        )
    if table_key == "gld_srv_product_offer":
        return _evaluate_array_table(
            spark,
            GLD_PRODUCT_OFFER_FQ,
            required_cols=GLD_PRODUCT_OFFER_REQUIRED_COLS,
            value_col="destination_id",
            candidate_sql_fn=build_gld_distinct_candidates_sql,
            is_gold_product_offer=True,
        )
    if table_key == "brz_init_3rd_crawler_poi_stream":
        return _evaluate_bronze_staging(spark, BRZ_INIT_3P_STAGING_FQ)
    raise ValueError(f"Unknown table_key: {table_key!r}")


def _public_eval_summary(ev: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in ev.items() if not k.startswith("_")}


def evaluate_all_tables(spark: Any, *, include_bronze: bool = True) -> dict[str, Any]:
    core_keys = (
        "slv_enr_poi_destination",
        "slv_poi_change_field_override",
        "gld_srv_poi_info",
        "gld_srv_product_offer",
    )
    tables: dict[str, dict[str, Any]] = {}
    blocking: list[str] = []
    for key in core_keys:
        ev = evaluate_table(spark, key)
        tables[key] = ev
        blocking.extend(ev.get("blocking", []))
    if include_bronze:
        try:
            tables["brz_init_3rd_crawler_poi_stream"] = evaluate_table(
                spark, "brz_init_3rd_crawler_poi_stream"
            )
        except Exception as exc:
            tables["brz_init_3rd_crawler_poi_stream"] = {
                "table": BRZ_INIT_3P_STAGING_FQ,
                "exists": False,
                "skipped_reason": f"EVAL_ERROR: {exc}",
                "planned_rows": 0,
                "_value_map": [],
            }
    return {"tables": tables, "blocking": blocking}


def _execute_merge_with_view(
    spark: Any,
    fq: str,
    rows: list[tuple[Any, ...]],
    cols: Sequence[str],
    merge_sql_fn: Callable[[str], str],
    expected_rows: int,
    v_pre: int,
    *,
    force_string_schema: bool = True,
) -> dict[str, Any]:
    if not rows or expected_rows == 0:
        return {"v_pre": v_pre, "v_post": v_pre, "rows_updated": 0}
    view_name = _create_temp_view(spark, rows, cols, force_string_schema=force_string_schema)
    try:
        spark.sql(merge_sql_fn(view_name))
    finally:
        _drop_temp_view_safe(spark, view_name)
    recent = _with_delta_retry(lambda: _recent_history_entries(spark, fq, limit=10))
    since_pre = [e for e in recent if e["version"] > v_pre]
    if not since_pre:
        latest = recent[0]
        raise RuntimeError(
            f"{fq}: no new Delta commit found after v_pre={v_pre} (latest v={latest['version']}, op={latest['operation']!r})"
        )
    merge_entries = [e for e in since_pre if e["operation"].upper() == "MERGE"]
    non_compact_other = [
        e for e in since_pre if e["operation"].upper() not in {"MERGE", "OPTIMIZE", "AUTO COMPACT"}
    ]
    if non_compact_other:
        raise RuntimeError(
            f"{fq}: unexpected concurrent commit(s) after v_pre={v_pre}: "
            + ", ".join(f"v={e['version']}:{e['operation']!r}" for e in non_compact_other)
        )
    if len(merge_entries) != 1:
        raise RuntimeError(
            f"{fq}: expected exactly 1 MERGE commit after v_pre={v_pre}, found {len(merge_entries)}: "
            + ", ".join(f"v={e['version']}:{e['operation']!r}" for e in since_pre)
        )
    merge_entry = merge_entries[0]
    v_post = merge_entry["version"]
    op = merge_entry.get("operation", "")
    metrics = merge_entry["operationMetrics"]
    if op.upper() != "MERGE":
        raise RuntimeError(
            f"{fq}: unexpected Delta operation {op!r} at v_post={v_post} (expected MERGE)"
        )
    if "numTargetRowsUpdated" not in metrics:
        raise RuntimeError(
            f"{fq}: missing numTargetRowsUpdated in operationMetrics at v_post={v_post}"
        )
    rows_updated = int(metrics["numTargetRowsUpdated"])
    if rows_updated != expected_rows:
        raise RuntimeError(
            f"{fq}: rows_updated={rows_updated} != planned_rows={expected_rows} (v_pre={v_pre}, v_post={v_post})"
        )
    return {"v_pre": v_pre, "v_post": v_post, "rows_updated": rows_updated}


def _apply_slv_dest_step(spark: Any) -> dict[str, Any]:
    def _attempt() -> dict[str, Any]:
        ev = evaluate_table(spark, "slv_enr_poi_destination")
        if ev["blocking"]:
            raise RuntimeError(f"Gate failed during apply: {ev['blocking']}")
        res = _execute_merge_with_view(
            spark,
            SLV_DEST_FQ,
            ev["_value_map"],
            ("old_destination", "old_destination_id", "new_destination", "new_destination_id"),
            lambda v: build_slv_dest_merge_sql(v, SLV_DEST_FQ),
            ev["planned_rows"],
            ev["v_pre"],
        )
        return {
            **res,
            "planned_rows": ev["planned_rows"],
            "status_counts": ev["status_counts"],
        }

    return _with_delta_retry(_attempt)


def _apply_slv_override_step(spark: Any) -> dict[str, Any]:
    def _attempt() -> dict[str, Any]:
        ev = evaluate_table(spark, "slv_poi_change_field_override")
        if ev["blocking"]:
            raise RuntimeError(f"Gate failed during apply: {ev['blocking']}")
        res = _execute_merge_with_view(
            spark,
            SLV_OVERRIDE_FQ,
            ev["_value_map"],
            ("old_text", "new_text"),
            lambda v: build_slv_override_merge_sql(v, SLV_OVERRIDE_FQ),
            ev["planned_rows"],
            ev["v_pre"],
        )
        return {
            **res,
            "planned_rows": ev["planned_rows"],
            "status_counts": ev["status_counts"],
        }

    return _with_delta_retry(_attempt)


def _apply_gld_poi_info_step(spark: Any) -> dict[str, Any]:
    def _attempt() -> dict[str, Any]:
        ev = evaluate_table(spark, "gld_srv_poi_info")
        if ev["blocking"]:
            raise RuntimeError(f"Gate failed during apply: {ev['blocking']}")
        res = _execute_merge_with_view(
            spark,
            GLD_POI_INFO_FQ,
            ev["_value_map"],
            ("old_text", "new_text"),
            lambda v: build_gld_poi_info_merge_sql(
                v, ev["_schema_types"], ev["_phys_cols"], GLD_POI_INFO_FQ
            ),
            ev["planned_rows"],
            ev["v_pre"],
        )
        return {
            **res,
            "planned_rows": ev["planned_rows"],
            "status_counts": ev["status_counts"],
            "_written_new_values": sorted({new_t for _, new_t in ev["_value_map"]}),
        }

    return _with_delta_retry(_attempt)


def _apply_gld_product_offer_step(spark: Any) -> dict[str, Any]:
    def _attempt() -> dict[str, Any]:
        ev = evaluate_table(spark, "gld_srv_product_offer")
        if ev["blocking"]:
            raise RuntimeError(f"Gate failed during apply: {ev['blocking']}")
        res = _execute_merge_with_view(
            spark,
            GLD_PRODUCT_OFFER_FQ,
            ev["_value_map"],
            ("old_text", "new_text"),
            lambda v: build_gld_product_offer_merge_sql(
                v, ev["_schema_types"], GLD_PRODUCT_OFFER_FQ
            ),
            ev["planned_rows"],
            ev["v_pre"],
        )
        return {
            **res,
            "planned_rows": ev["planned_rows"],
            "status_counts": ev["status_counts"],
            "_written_new_values": sorted({new_t for _, new_t in ev["_value_map"]}),
        }

    return _with_delta_retry(_attempt)


def _apply_bronze_staging_step(spark: Any) -> dict[str, Any]:
    brz_v_pre: int | None = None

    def _attempt() -> dict[str, Any]:
        nonlocal brz_v_pre
        ev = evaluate_table(spark, "brz_init_3rd_crawler_poi_stream")
        if "v_pre" in ev:
            brz_v_pre = ev["v_pre"]
        if not ev.get("exists") or ev.get("skipped_reason"):
            return {
                "table": BRZ_INIT_3P_STAGING_FQ,
                "status": "SKIPPED",
                "reason": ev.get("skipped_reason") or "TABLE_ABSENT",
                "v_pre": brz_v_pre,
                "rows_updated": 0,
            }
        if not ev["_value_map"]:
            return {
                "table": BRZ_INIT_3P_STAGING_FQ,
                "status": "NOOP",
                "v_pre": ev["v_pre"],
                "v_post": ev["v_pre"],
                "rows_updated": 0,
                "status_counts": ev.get("status_counts", {}),
            }
        res = _execute_merge_with_view(
            spark,
            BRZ_INIT_3P_STAGING_FQ,
            ev["_value_map"],
            ("source_id", "old_text", "new_text"),
            lambda v: build_bronze_staging_merge_sql(v, BRZ_INIT_3P_STAGING_FQ),
            ev["planned_rows"],
            ev["v_pre"],
            force_string_schema=False,
        )
        return {
            "table": BRZ_INIT_3P_STAGING_FQ,
            "status": "UPDATED",
            **res,
            "status_counts": ev.get("status_counts", {}),
        }

    try:
        return _with_delta_retry(_attempt)
    except Exception as exc:
        observed_ver: int | None = None
        try:
            if spark.catalog.tableExists(BRZ_INIT_3P_STAGING_FQ):
                observed_ver = _latest_history_entry(spark, BRZ_INIT_3P_STAGING_FQ)["version"]
        except Exception:
            observed_ver = None
        return {
            "table": BRZ_INIT_3P_STAGING_FQ,
            "status": "RESIDUAL_ERROR",
            "v_pre": brz_v_pre,
            "observed_version": observed_ver,
            "error": str(exc),
            "rows_updated": 0,
        }


def build_migration(repo_root: Path) -> MigrationSpec:
    _ = repo_root
    checksum = compute_checksum(Path(__file__).read_text(encoding="utf-8"))
    run_state: dict[str, Any] = {}

    def plan_fn(spark: Any) -> dict[str, Any]:
        ev_all = evaluate_all_tables(spark, include_bronze=True)
        return {
            "migration_id": MIGRATION_ID,
            "mapping_count": len(ID_MAP),
            "blocking": list(ev_all["blocking"]),
            "tables": {k: _public_eval_summary(v) for k, v in ev_all["tables"].items()},
        }

    def apply_fn(spark: Any) -> dict[str, Any]:
        pre_all = evaluate_all_tables(spark, include_bronze=False)
        if pre_all["blocking"]:
            raise RuntimeError(
                "Pre-apply gate failed before any write: " + "; ".join(pre_all["blocking"])
            )
        prior_applied: dict[str, dict[str, Any]] = dict(run_state.get("applied", {}))
        has_prior_commits = any(
            int(v.get("rows_updated", 0)) > 0 or bool(v.get("mutated_uncertain"))
            for v in prior_applied.values()
        )
        if run_state.get("completed", True) or "pre" not in run_state or not has_prior_commits:
            run_state["pre"] = {
                k: _public_eval_summary(v) for k, v in pre_all["tables"].items()
            }
            run_state["expected_new_values"] = {
                k: sorted({new_t for _, new_t in pre_all["tables"][k].get("_value_map", [])})
                for k in ("gld_srv_poi_info", "gld_srv_product_offer")
            }
            run_state["completed"] = False
            run_state["applied"] = {}
            prior_applied = {}
        pre_versions = {k: v["v_pre"] for k, v in run_state["pre"].items() if "v_pre" in v}
        print(
            json.dumps(
                {
                    "event": "pre_apply_manifest",
                    "migration_id": MIGRATION_ID,
                    "pre_versions": pre_versions,
                },
                ensure_ascii=False,
            )
        )

        steps: tuple[tuple[str, str, Callable[[Any], dict[str, Any]]], ...] = (
            ("slv_enr_poi_destination", SLV_DEST_FQ, _apply_slv_dest_step),
            ("slv_poi_change_field_override", SLV_OVERRIDE_FQ, _apply_slv_override_step),
            ("gld_srv_poi_info", GLD_POI_INFO_FQ, _apply_gld_poi_info_step),
            ("gld_srv_product_offer", GLD_PRODUCT_OFFER_FQ, _apply_gld_product_offer_step),
        )
        applied_tables: dict[str, dict[str, Any]] = dict(prior_applied)
        for step_key, step_fq, step_fn in steps:
            try:
                step_res = step_fn(spark)
            except Exception as exc:
                observed_ver: int | None = None
                try:
                    observed_ver = _latest_history_entry(spark, step_fq)["version"]
                except Exception:
                    observed_ver = None
                step_pre_ver = pre_versions.get(step_key)
                if observed_ver is None or (step_pre_ver is not None and observed_ver > step_pre_ver):
                    prev_entry = applied_tables.get(step_key)
                    applied_tables[step_key] = {
                        "v_pre": prev_entry["v_pre"] if prev_entry else step_pre_ver,
                        "v_post": observed_ver if observed_ver is not None else (prev_entry["v_post"] if prev_entry else step_pre_ver),
                        "rows_updated": int(prev_entry["rows_updated"]) if prev_entry else 0,
                        "planned_rows": int(prev_entry["planned_rows"]) if prev_entry else int(
                            run_state["pre"][step_key].get("planned_rows", 0)
                        ),
                        "mutated_uncertain": True,
                        "_written_new_values": sorted(
                            set(prev_entry.get("_written_new_values", []) if prev_entry else [])
                            | set(run_state.get("expected_new_values", {}).get(step_key, []))
                        ),
                    }
                    run_state["applied"] = applied_tables
                committed = {
                    k: {
                        "v_pre": v["v_pre"],
                        "v_post": v["v_post"],
                        "rows_updated": v["rows_updated"],
                        "mutated_uncertain": bool(v.get("mutated_uncertain", False)),
                    }
                    for k, v in applied_tables.items()
                }
                raise RuntimeError(
                    f"Apply failed at {step_key} (observed_version={observed_ver}): {exc} "
                    f"| pre_versions={pre_versions} | committed={committed}"
                ) from exc

            prev = applied_tables.get(step_key)
            if prev is not None:
                merged_new_vals = sorted(
                    set(prev.get("_written_new_values", []))
                    | set(step_res.get("_written_new_values", []))
                )
                prev_uncertain = bool(prev.get("mutated_uncertain", False))
                if prev_uncertain:
                    merged_planned = max(int(prev["planned_rows"]), int(step_res["planned_rows"]))
                    merged_updated = int(prev["rows_updated"]) + int(step_res["rows_updated"])
                    still_uncertain = True
                else:
                    merged_planned = int(prev["planned_rows"]) + int(step_res["planned_rows"])
                    merged_updated = int(prev["rows_updated"]) + int(step_res["rows_updated"])
                    still_uncertain = False
                applied_tables[step_key] = {
                    **step_res,
                    "v_pre": prev["v_pre"],
                    "v_post": max(int(prev["v_post"]), int(step_res["v_post"])),
                    "rows_updated": merged_updated,
                    "planned_rows": merged_planned,
                    "mutated_uncertain": still_uncertain,
                    "_written_new_values": merged_new_vals,
                }
            else:
                applied_tables[step_key] = step_res
            run_state["applied"] = applied_tables

        brz_res = _apply_bronze_staging_step(spark)
        public_applied = {
            k: {fk: fv for fk, fv in v.items() if not fk.startswith("_")}
            for k, v in applied_tables.items()
        }
        return {
            "migration_id": MIGRATION_ID,
            "pre_versions": pre_versions,
            "tables": public_applied,
            "bronze_staging": brz_res,
        }

    def verify_fn(spark: Any) -> list[str]:
        errors: list[str] = []
        pre_tables: dict[str, dict[str, Any]] | None = run_state.get("pre")
        applied_tables: dict[str, dict[str, Any]] | None = run_state.get("applied")
        expected_new_map: dict[str, list[str]] = run_state.get("expected_new_values", {})
        if pre_tables is None or applied_tables is None:
            errors.append(
                f"{MIGRATION_ID}: missing apply_fn run_state baseline for row_count and conservation checks"
            )

        post_all = evaluate_all_tables(spark, include_bronze=False)
        if post_all["blocking"]:
            errors.extend(f"post-verify blocking: {b}" for b in post_all["blocking"])

        core_keys = (
            "slv_enr_poi_destination",
            "slv_poi_change_field_override",
            "gld_srv_poi_info",
            "gld_srv_product_offer",
        )
        for key in core_keys:
            post = post_all["tables"][key]
            pre = pre_tables.get(key) if pre_tables is not None else None
            applied = applied_tables.get(key) if applied_tables is not None else None
            fq = post["table"]

            if not post.get("exists"):
                errors.append(f"{fq}: missing after apply")
                continue

            if pre is not None and post["row_count"] != pre["row_count"]:
                errors.append(
                    f"{fq}: row_count changed from {pre['row_count']} to {post['row_count']}"
                )

            if applied is not None:
                if applied["rows_updated"] != applied["planned_rows"] and not applied.get("mutated_uncertain"):
                    errors.append(
                        f"{fq}: rows_updated={applied['rows_updated']} != planned_rows={applied['planned_rows']}"
                    )
                if pre is not None and int(pre.get("planned_rows", 0)) > 0:
                    if int(applied["rows_updated"]) == 0 and int(post["v_pre"]) <= int(pre["v_pre"]):
                        errors.append(
                            f"{fq}: pre planned_rows={pre['planned_rows']} > 0 but applied rows_updated=0 and version did not advance"
                        )

            if key == "slv_enr_poi_destination":
                for col_key in ("destination", "destination_id"):
                    rem_old = sum(post["old_id_occurrences"][col_key].values())
                    if rem_old > 0:
                        errors.append(f"{fq}.{col_key}: {rem_old} residual old id occurrences")
                    if pre is not None:
                        before_old = sum(pre["old_id_occurrences"][col_key].values())
                        before_new = sum(pre["new_id_occurrences"][col_key].values())
                        after_new = sum(post["new_id_occurrences"][col_key].values())
                        if after_new != before_new + before_old:
                            errors.append(
                                f"{fq}.{col_key}: new-id conservation failed "
                                f"(after={after_new}, expected={before_new + before_old})"
                            )
            else:
                rem_old = sum(post["old_id_occurrences"].values())
                if rem_old > 0:
                    errors.append(f"{fq}: {rem_old} residual old id occurrences")
                if pre is not None:
                    before_old = sum(pre["old_id_occurrences"].values())
                    before_new = sum(pre["new_id_occurrences"].values())
                    after_new = sum(post["new_id_occurrences"].values())
                    if after_new != before_new + before_old:
                        errors.append(
                            f"{fq}: new-id conservation failed "
                            f"(after={after_new}, expected={before_new + before_old})"
                        )

            version_advanced = pre is not None and int(post["v_pre"]) > int(pre["v_pre"])
            should_prove_gold = bool(
                applied and (int(applied["rows_updated"]) > 0 or applied.get("mutated_uncertain"))
            ) or version_advanced

            if key == "gld_srv_poi_info" and should_prove_gold:
                written_new = sorted(
                    set(applied.get("_written_new_values", []) if applied else [])
                    | set(expected_new_map.get(key, []))
                )
                if written_new:
                    post_schema = post["_schema_types"]
                    post_phys = post["_phys_cols"]
                    post_ver = post["v_pre"]
                    pre_ver = int(pre["v_pre"]) if pre is not None else int(applied["v_pre"])
                    proof_rows = _run_scoped_proof_query(
                        spark,
                        written_new,
                        lambda v, _s=post_schema, _p=post_phys, _pv=post_ver, _av=pre_ver: build_gld_poi_info_proof_sql(
                            _s,
                            _p,
                            v,
                            GLD_POI_INFO_FQ,
                            version=_pv,
                            exclude_pre_version=_av,
                        ),
                    )
                    proof_total = 0
                    for pr in proof_rows:
                        unproven = int(pr["unproven"] or 0)
                        proof_total += int(pr["total_rows"] or 0)
                        if unproven > 0:
                            errors.append(
                                f"{GLD_POI_INFO_FQ}: post-apply hash proof failed for "
                                f"load_origin={pr['load_origin_class']} ({unproven} unproven rows)"
                            )
                    expected_proved = int(pre["planned_rows"]) if pre is not None else int(applied["rows_updated"])
                    if proof_total != expected_proved:
                        errors.append(
                            f"{GLD_POI_INFO_FQ}: post-apply hash proof row count mismatch "
                            f"(proof_total={proof_total}, expected={expected_proved})"
                        )

            if key == "gld_srv_product_offer" and should_prove_gold:
                written_new = sorted(
                    set(applied.get("_written_new_values", []) if applied else [])
                    | set(expected_new_map.get(key, []))
                )
                if written_new:
                    post_schema = post["_schema_types"]
                    post_ver = post["v_pre"]
                    pre_ver = int(pre["v_pre"]) if pre is not None else int(applied["v_pre"])
                    proof_rows = _run_scoped_proof_query(
                        spark,
                        written_new,
                        lambda v, _s=post_schema, _pv=post_ver, _av=pre_ver: build_gld_product_offer_proof_sql(
                            _s,
                            v,
                            GLD_PRODUCT_OFFER_FQ,
                            version=_pv,
                            exclude_pre_version=_av,
                        ),
                    )
                    proof_total = 0
                    for pr in proof_rows:
                        unproven = int(pr["unproven"] or 0)
                        proof_total += int(pr["total_rows"] or 0)
                        if unproven > 0:
                            errors.append(
                                f"{GLD_PRODUCT_OFFER_FQ}: post-apply hash proof failed ({unproven} unproven rows)"
                            )
                    expected_proved = int(pre["planned_rows"]) if pre is not None else int(applied["rows_updated"])
                    if proof_total != expected_proved:
                        errors.append(
                            f"{GLD_PRODUCT_OFFER_FQ}: post-apply hash proof row count mismatch "
                            f"(proof_total={proof_total}, expected={expected_proved})"
                        )

        if not errors:
            run_state["completed"] = True
        return errors

    return MigrationSpec(
        migration_id=MIGRATION_ID,
        description=(
            "Remap 4 destination strapi_document_id values across slv_enr_poi_destination, "
            "slv_poi_change_field_override, gld_srv_poi_info, gld_srv_product_offer, and optional bronze staging."
        ),
        source_checksum=checksum,
        lock_id=LOCK_ID,
        plan_fn=plan_fn,
        apply_fn=apply_fn,
        verify_fn=verify_fn,
    )
