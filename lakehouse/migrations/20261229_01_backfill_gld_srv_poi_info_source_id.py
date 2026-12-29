# ADR-0002, ADR-0005, ADR-0008, ADR-0009, ADR-0010
from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, Mapping, Sequence

from lakehouse.vsvn_core.migrations.kit import MigrationSpec, compute_checksum

MIGRATION_ID = "20261229_01_backfill_gld_srv_poi_info_source_id"
LOCK_ID = "wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M"

GLD_FQ = "lh_vv_gold.dbo.gld_srv_poi_info"
SLV_FQ = "lh_vv_silver.dbo.slv_poi_entity_non_enrich"
LEGACY_MAP_FQ = "lh_vv_gold.dbo.gld_poi_legacy_id_map"

NODE_HASH_COLS: tuple[str, ...] = (
    "poi_id",
    "poi_name",
    "source_name",
    "source_id",
    "business_sector",
    "business_category",
    "subcategory_tags",
    "destination_id",
    "destination_portal_id",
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
    "booking_status",
    "booking_method",
    "booking_url",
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

TECH_NAMES_LOWER: frozenset[str] = frozenset(
    {"row_hash", "created_at", "updated_at", "deleted_at", "load_origin"}
)
GLD_REQUIRED_COLS: tuple[str, ...] = NODE_HASH_COLS + (
    "row_hash",
    "updated_at",
    "deleted_at",
    "load_origin",
)
SLV_REQUIRED_COLS: tuple[str, ...] = ("poi_id", "source_name", "source_id")
LEGACY_MAP_REQUIRED_COLS: tuple[str, ...] = (
    "poi_id",
    "source_name",
    "source_id",
    "poi_id_status",
)
GLD_STRING_COLS: tuple[str, ...] = ("poi_id", "source_name", "source_id", "row_hash", "load_origin")
GLD_TIMESTAMP_COLS: tuple[str, ...] = ("updated_at", "deleted_at")
TIMESTAMP_TYPES: frozenset[str] = frozenset({"timestamp"})
MUTATED_COLS_LOWER: frozenset[str] = frozenset({"source_id", "row_hash", "updated_at"})

FILLABLE_CLASSES: frozenset[str] = frozenset({"FILLABLE_SILVER", "FILLABLE_LEGACY_MAP"})
BLOCKING_CLASSES: frozenset[str] = frozenset(
    {
        "SOURCE_MISMATCH",
        "POI_ID_MISMATCH",
        "SILVER_NULL_LIVE",
        "ORPHAN_LIVE_BLOCKING",
        "UNPROVEN_HASH",
    }
)
REPORTED_ONLY_CLASSES: frozenset[str] = frozenset(
    {
        "SILVER_NULL_DELETED",
        "ORPHAN_OWNER_KEPT",
        "ORPHAN_SOFT_DELETED",
    }
)

RETRYABLE_DELTA_TOKENS: tuple[str, ...] = (
    "ConcurrentAppendException",
    "ConcurrentDeleteReadException",
    "ConcurrentDeleteDeleteException",
    "ConcurrentTransactionException",
    "ConcurrentWriteException",
    "MetadataChangedException",
    "ProtocolChangedException",
)
ALLOWED_CONCURRENT_OPS: frozenset[str] = frozenset({"OPTIMIZE", "AUTO COMPACT"})
MAX_RETRIES = 3
HISTORY_LIMIT = 200


def _row_as_dict(row: Any) -> dict[str, Any]:
    if isinstance(row, dict):
        return dict(row)
    if hasattr(row, "asDict"):
        return dict(row.asDict(recursive=False))
    if hasattr(row, "__fields__"):
        return {name: row[idx] for idx, name in enumerate(row.__fields__)}
    return dict(row)


def _is_retryable_delta_error(exc: Exception) -> bool:
    msg = str(exc)
    return any(tok in msg for tok in RETRYABLE_DELTA_TOKENS)


def _parse_metric_int(metrics: Mapping[str, Any], key: str) -> int | None:
    raw = metrics.get(key)
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def physical_hash_cols(columns: Sequence[str]) -> tuple[str, ...]:
    return tuple(c for c in columns if c.lower() not in TECH_NAMES_LOWER)


def build_hash_sql(
    schema_types: Mapping[str, str],
    ordered_cols: Sequence[str],
    alias: str = "t",
    source_id_override: str | None = None,
) -> str:
    parts: list[str] = []
    for col in ordered_cols:
        if col not in schema_types:
            raise KeyError(f"Missing column {col!r} in schema_types")
        dtype = schema_types[col].strip().lower()
        base_expr = (
            source_id_override
            if col == "source_id" and source_id_override is not None
            else f"{alias}.`{col}`"
        )
        if dtype in TIMESTAMP_TYPES:
            val_expr = f"unix_micros({base_expr})"
        elif dtype == "date":
            val_expr = f"CAST({base_expr} AS STRING)"
        else:
            val_expr = base_expr
        parts.append(f"'{col}', {val_expr}")
    return f"sha2(to_json(named_struct({', '.join(parts)})), 256)"


def build_canonical_poi_id_sql(source_name_expr: str, source_id_expr: str) -> str:
    return (
        "CASE "
        f"WHEN {source_id_expr} IS NULL OR trim({source_id_expr}) = '' "
        f"OR {source_name_expr} IS NULL OR trim({source_name_expr}) = '' "
        "THEN CAST(NULL AS STRING) "
        f"WHEN lower(trim({source_name_expr})) = 'partner' "
        f"THEN regexp_replace(md5(concat({source_id_expr}, 'partner')), "
        "'^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5') "
        f"ELSE regexp_replace(md5(concat({source_name_expr}, {source_id_expr})), "
        "'^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5') "
        "END"
    )


def build_target_dup_sql(gld_fq: str, v_gld: int) -> str:
    return (
        f"SELECT COUNT(*) AS dup_cnt FROM ("
        f"SELECT `poi_id` FROM {gld_fq} VERSION AS OF {int(v_gld)} "
        f"GROUP BY `poi_id` HAVING COUNT(*) > 1)"
    )


def build_silver_dup_sql(slv_fq: str, v_slv: int) -> str:
    return (
        f"SELECT COUNT(*) AS dup_cnt FROM ("
        f"SELECT `poi_id` FROM {slv_fq} VERSION AS OF {int(v_slv)} "
        f"GROUP BY `poi_id` HAVING COUNT(*) > 1)"
    )


def build_legacy_map_conflict_sql(lmap_fq: str, v_lmap: int) -> str:
    return (
        "SELECT COUNT(*) AS conflict_cnt FROM ("
        "SELECT `poi_id` FROM ("
        f"SELECT `poi_id`, `source_name`, `source_id` "
        f"FROM {lmap_fq} VERSION AS OF {int(v_lmap)} "
        "WHERE `poi_id_status` = 'OK' AND `poi_id` IS NOT NULL "
        "AND `source_id` IS NOT NULL AND trim(`source_id`) <> '' "
        "GROUP BY `poi_id`, `source_name`, `source_id`"
        ") d GROUP BY `poi_id` HAVING COUNT(*) > 1)"
    )


def build_existing_mismatch_sql(gld_fq: str, v_gld: int) -> str:
    canon = build_canonical_poi_id_sql("`source_name`", "`source_id`")
    return (
        f"SELECT COUNT(*) AS mismatch_cnt "
        f"FROM {gld_fq} VERSION AS OF {int(v_gld)} "
        f"WHERE `source_id` IS NOT NULL AND trim(`source_id`) <> '' "
        f"AND (`poi_id` IS NULL OR NOT (`poi_id` <=> ({canon})))"
    )


def build_classified_candidates_sql(
    schema_types: Mapping[str, str],
    phys_cols: Sequence[str],
    v_gld: int,
    v_slv: int,
    v_lmap: int | None,
    *,
    gld_fq: str = GLD_FQ,
    slv_fq: str = SLV_FQ,
    lmap_fq: str = LEGACY_MAP_FQ,
) -> str:
    h_node = build_hash_sql(schema_types, NODE_HASH_COLS, alias="g")
    if tuple(phys_cols) == NODE_HASH_COLS:
        hash_proof = f"(g.`row_hash` IS NOT NULL AND g.`row_hash` = {h_node})"
    else:
        h_phys = build_hash_sql(schema_types, phys_cols, alias="g")
        hash_proof = (
            f"(g.`row_hash` IS NOT NULL AND (g.`row_hash` = {h_node} OR g.`row_hash` = {h_phys}))"
        )

    slv_canon = build_canonical_poi_id_sql("s.`source_name`", "s.`source_id`")
    slv_src_ok = (
        "coalesce("
        "(g.`source_name` <=> s.`source_name`) "
        "OR (g.`source_name` IS NULL AND (g.`load_origin` <=> 'LEGACY_INIT')), "
        "false)"
    )

    if v_lmap is not None:
        lmap_cte = (
            ",\n"
            "lmap_dedup AS (\n"
            "    SELECT `poi_id`, `_pair`.`sn` AS `source_name`, `_pair`.`sid` AS `source_id` FROM (\n"
            "        SELECT `poi_id`, MIN(named_struct("
            "'is_null', CASE WHEN `source_name` IS NULL THEN 1 ELSE 0 END, "
            "'sn', `source_name`, 'sid', `source_id`)) AS `_pair`\n"
            f"        FROM {lmap_fq} VERSION AS OF {int(v_lmap)}\n"
            "        WHERE `poi_id_status` = 'OK' AND `poi_id` IS NOT NULL\n"
            "          AND `source_id` IS NOT NULL AND trim(`source_id`) <> ''\n"
            "        GROUP BY `poi_id`\n"
            "    ) lp\n"
            ")"
        )
        lmap_join = "LEFT JOIN lmap_dedup l ON g.`poi_id` = l.`poi_id`\n"
        lmap_canon = build_canonical_poi_id_sql("l.`source_name`", "l.`source_id`")
        lmap_src_ok = (
            "coalesce("
            "(g.`source_name` <=> l.`source_name`) "
            "OR (g.`source_name` IS NULL AND (g.`load_origin` <=> 'LEGACY_INIT')), "
            "false)"
        )
        lmap_cls_branches = (
            f"        WHEN l.`poi_id` IS NOT NULL AND NOT {lmap_src_ok} THEN 'SOURCE_MISMATCH'\n"
            f"        WHEN l.`poi_id` IS NOT NULL AND NOT (g.`poi_id` <=> ({lmap_canon})) THEN 'POI_ID_MISMATCH'\n"
            f"        WHEN l.`poi_id` IS NOT NULL AND NOT {hash_proof} THEN 'UNPROVEN_HASH'\n"
            "        WHEN l.`poi_id` IS NOT NULL THEN 'FILLABLE_LEGACY_MAP'\n"
        )
        resolved_sid_expr = (
            "CASE "
            "WHEN s.`poi_id` IS NOT NULL AND s.`source_id` IS NOT NULL AND trim(s.`source_id`) <> '' THEN s.`source_id` "
            "WHEN s.`poi_id` IS NULL AND l.`poi_id` IS NOT NULL THEN l.`source_id` "
            "ELSE CAST(NULL AS STRING) END"
        )
    else:
        lmap_cte = ""
        lmap_join = ""
        lmap_cls_branches = ""
        resolved_sid_expr = (
            "CASE "
            "WHEN s.`poi_id` IS NOT NULL AND s.`source_id` IS NOT NULL AND trim(s.`source_id`) <> '' THEN s.`source_id` "
            "ELSE CAST(NULL AS STRING) END"
        )

    return (
        "WITH g_null AS (\n"
        f"    SELECT * FROM {gld_fq} VERSION AS OF {int(v_gld)}\n"
        "    WHERE `source_id` IS NULL OR trim(`source_id`) = ''\n"
        "),\n"
        "slv_pin AS (\n"
        f"    SELECT `poi_id`, `source_name`, `source_id` FROM {slv_fq} VERSION AS OF {int(v_slv)}\n"
        ")"
        f"{lmap_cte}\n"
        "SELECT\n"
        "    g.`poi_id` AS `poi_id`,\n"
        "    coalesce(g.`load_origin`, '__NULL__') AS `load_origin_cls`,\n"
        "    g.`deleted_at` IS NULL AS `is_live`,\n"
        "    g.`row_hash` AS `old_hash`,\n"
        f"    {resolved_sid_expr} AS `candidate_source_id`,\n"
        "    CASE\n"
        "        WHEN s.`poi_id` IS NOT NULL AND (s.`source_id` IS NULL OR trim(s.`source_id`) = '') "
        "AND g.`deleted_at` IS NULL THEN 'SILVER_NULL_LIVE'\n"
        "        WHEN s.`poi_id` IS NOT NULL AND (s.`source_id` IS NULL OR trim(s.`source_id`) = '') "
        "THEN 'SILVER_NULL_DELETED'\n"
        f"        WHEN s.`poi_id` IS NOT NULL AND NOT {slv_src_ok} THEN 'SOURCE_MISMATCH'\n"
        f"        WHEN s.`poi_id` IS NOT NULL AND NOT (g.`poi_id` <=> ({slv_canon})) THEN 'POI_ID_MISMATCH'\n"
        f"        WHEN s.`poi_id` IS NOT NULL AND NOT {hash_proof} THEN 'UNPROVEN_HASH'\n"
        "        WHEN s.`poi_id` IS NOT NULL THEN 'FILLABLE_SILVER'\n"
        f"{lmap_cls_branches}"
        "        WHEN g.`deleted_at` IS NULL AND (g.`load_origin` <=> 'LEGACY_INIT') THEN 'ORPHAN_OWNER_KEPT'\n"
        "        WHEN g.`deleted_at` IS NULL THEN 'ORPHAN_LIVE_BLOCKING'\n"
        "        ELSE 'ORPHAN_SOFT_DELETED'\n"
        "    END AS `cls`\n"
        "FROM g_null g\n"
        "LEFT JOIN slv_pin s ON g.`poi_id` = s.`poi_id`\n"
        f"{lmap_join}"
    )


def build_class_summary_sql(classified_sql: str) -> str:
    return (
        "SELECT `cls`, `load_origin_cls`, `is_live`, COUNT(*) AS `cnt`\n"
        f"FROM (\n{classified_sql}\n) c\n"
        "GROUP BY `cls`, `load_origin_cls`, `is_live`\n"
        "ORDER BY `cls`, `load_origin_cls`, `is_live`"
    )


def build_fillable_view_sql(classified_sql: str) -> str:
    return (
        "SELECT `poi_id`, `candidate_source_id` AS `source_id`, `old_hash`\n"
        f"FROM (\n{classified_sql}\n) c\n"
        "WHERE `cls` IN ('FILLABLE_SILVER', 'FILLABLE_LEGACY_MAP')"
    )


def build_backfill_merge_sql(
    view_name: str,
    schema_types: Mapping[str, str],
    target_fq: str = GLD_FQ,
) -> str:
    h_node_new = build_hash_sql(
        schema_types,
        NODE_HASH_COLS,
        alias="t",
        source_id_override="CAST(s.`source_id` AS STRING)",
    )
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING {view_name} AS s\n"
        f"ON t.`poi_id` = s.`poi_id`\n"
        f"   AND (t.`source_id` IS NULL OR trim(t.`source_id`) = '')\n"
        f"   AND t.`row_hash` <=> s.`old_hash`\n"
        f"WHEN MATCHED THEN UPDATE SET\n"
        f"    t.`source_id` = CAST(s.`source_id` AS STRING),\n"
        f"    t.`row_hash` = {h_node_new},\n"
        f"    t.`updated_at` = current_timestamp()"
    )


def build_verify_except_sql(
    gld_fq: str,
    v_gld: int,
    v_verify: int,
    physical_cols: Sequence[str],
) -> str:
    unchanged_cols = [c for c in physical_cols if c.lower() not in MUTATED_COLS_LOWER]
    if not unchanged_cols:
        raise ValueError("No unchanged columns available for EXCEPT ALL check")
    proj = ", ".join(f"`{c}`" for c in unchanged_cols)
    return (
        "SELECT COUNT(*) AS diff_cnt FROM (\n"
        f"    (SELECT {proj} FROM {gld_fq} VERSION AS OF {int(v_gld)} "
        f"EXCEPT ALL SELECT {proj} FROM {gld_fq} VERSION AS OF {int(v_verify)})\n"
        "    UNION ALL\n"
        f"    (SELECT {proj} FROM {gld_fq} VERSION AS OF {int(v_verify)} "
        f"EXCEPT ALL SELECT {proj} FROM {gld_fq} VERSION AS OF {int(v_gld)})\n"
        ") d"
    )


def build_verify_touched_parity_sql(
    schema_types: Mapping[str, str],
    phys_cols: Sequence[str],
    v_gld: int,
    v_verify: int,
    v_slv: int,
    v_lmap: int | None,
    *,
    gld_fq: str = GLD_FQ,
    slv_fq: str = SLV_FQ,
    lmap_fq: str = LEGACY_MAP_FQ,
) -> str:
    classified_sql = build_classified_candidates_sql(
        schema_types,
        phys_cols,
        v_gld,
        v_slv,
        v_lmap,
        gld_fq=gld_fq,
        slv_fq=slv_fq,
        lmap_fq=lmap_fq,
    )
    h_cur = build_hash_sql(schema_types, NODE_HASH_COLS, alias="t")
    return (
        "SELECT\n"
        "    COUNT(*) AS touched_cnt,\n"
        "    SUM(CASE WHEN NOT (t.`source_id` <=> f.`source_id`) THEN 1 ELSE 0 END) AS source_mismatch_cnt,\n"
        f"    SUM(CASE WHEN NOT (t.`row_hash` <=> {h_cur}) THEN 1 ELSE 0 END) AS hash_mismatch_cnt\n"
        f"FROM (\n{build_fillable_view_sql(classified_sql)}\n) f\n"
        f"LEFT JOIN {gld_fq} VERSION AS OF {int(v_verify)} t ON t.`poi_id` = f.`poi_id`"
    )


def build_verify_live_null_sql(gld_fq: str, v_verify: int) -> str:
    return (
        f"SELECT COUNT(*) AS live_null_cnt "
        f"FROM {gld_fq} VERSION AS OF {int(v_verify)} "
        "WHERE `deleted_at` IS NULL AND (`source_id` IS NULL OR trim(`source_id`) = '')"
    )


def build_verify_noop_coherence_sql(
    schema_types: Mapping[str, str],
    phys_cols: Sequence[str],
    gld_fq: str,
    v_verify: int,
) -> str:
    h_node = build_hash_sql(schema_types, NODE_HASH_COLS, alias="t")
    if tuple(phys_cols) == NODE_HASH_COLS:
        hash_ok = f"(t.`row_hash` IS NOT NULL AND t.`row_hash` = {h_node})"
    else:
        h_phys = build_hash_sql(schema_types, phys_cols, alias="t")
        hash_ok = f"(t.`row_hash` IS NOT NULL AND (t.`row_hash` = {h_node} OR t.`row_hash` = {h_phys}))"
    return (
        f"SELECT COUNT(*) AS bad_hash_cnt "
        f"FROM {gld_fq} VERSION AS OF {int(v_verify)} t "
        f"WHERE t.`source_id` IS NOT NULL AND trim(t.`source_id`) <> '' AND NOT {hash_ok}"
    )


def _recent_history_entries(spark: Any, fq: str, limit: int = HISTORY_LIMIT) -> list[dict[str, Any]]:
    rows = [_row_as_dict(r) for r in spark.sql(f"DESCRIBE HISTORY {fq} LIMIT {int(limit)}").collect()]
    entries: list[dict[str, Any]] = []
    for r in rows:
        ver = r.get("version")
        if ver is None:
            continue
        metrics = r.get("operationMetrics")
        entries.append(
            {
                "version": int(ver),
                "operation": str(r.get("operation") or "").strip().upper(),
                "metrics": dict(metrics) if isinstance(metrics, Mapping) else {},
            }
        )
    entries.sort(key=lambda item: item["version"])
    return entries


def _latest_version(spark: Any, fq: str) -> int:
    entries = _recent_history_entries(spark, fq, limit=1)
    if not entries:
        raise RuntimeError(f"DESCRIBE HISTORY returned no entries for {fq}")
    return entries[-1]["version"]


def _table_schema_types(spark: Any, fq: str, version: int | None = None) -> tuple[list[str], dict[str, str]]:
    if version is not None:
        df = spark.sql(f"SELECT * FROM {fq} VERSION AS OF {int(version)} LIMIT 0")
    else:
        df = spark.table(fq)
    cols = [name for name, _ in df.dtypes]
    dtypes = {name: dtype for name, dtype in df.dtypes}
    return cols, dtypes


def _scalar_int(spark: Any, sql: str, col: str) -> int:
    rows = spark.sql(sql).collect()
    if not rows:
        return 0
    val = _row_as_dict(rows[0]).get(col)
    return int(val or 0)


def _check_string_dtypes(
    fq: str,
    dtypes: Mapping[str, str],
    cols: Sequence[str],
) -> list[str]:
    bad = {
        c: dtypes.get(c)
        for c in cols
        if str(dtypes.get(c) or "").strip().lower() != "string"
    }
    if not bad:
        return []
    return [f"{fq}: expected string dtype for {bad}"]


def evaluate_state(
    spark: Any,
    *,
    gld_fq: str = GLD_FQ,
    slv_fq: str = SLV_FQ,
    lmap_fq: str = LEGACY_MAP_FQ,
    allow_missing_legacy_map: bool = False,
) -> dict[str, Any]:
    blocking_errors: list[str] = []

    if not spark.catalog.tableExists(gld_fq):
        blocking_errors.append(f"Missing target table {gld_fq}")
    if not spark.catalog.tableExists(slv_fq):
        blocking_errors.append(f"Missing source table {slv_fq}")
    has_lmap = bool(spark.catalog.tableExists(lmap_fq))
    if not has_lmap and not allow_missing_legacy_map:
        blocking_errors.append(f"Missing legacy map table {lmap_fq}")
    if blocking_errors:
        return {
            "blocking_errors": blocking_errors,
            "fillable_count": 0,
            "class_counts": {},
            "class_by_origin": [],
        }

    v_gld = _latest_version(spark, gld_fq)
    v_slv = _latest_version(spark, slv_fq)
    v_lmap = _latest_version(spark, lmap_fq) if has_lmap else None

    gld_cols, gld_dtypes = _table_schema_types(spark, gld_fq, version=v_gld)
    slv_cols, slv_dtypes = _table_schema_types(spark, slv_fq, version=v_slv)

    missing_gld = [c for c in GLD_REQUIRED_COLS if c not in gld_dtypes]
    if missing_gld:
        blocking_errors.append(f"{gld_fq}: missing required columns {missing_gld}")
    else:
        blocking_errors.extend(_check_string_dtypes(gld_fq, gld_dtypes, GLD_STRING_COLS))
        bad_ts = {
            c: gld_dtypes.get(c)
            for c in GLD_TIMESTAMP_COLS
            if str(gld_dtypes.get(c) or "").strip().lower() not in TIMESTAMP_TYPES
        }
        if bad_ts:
            blocking_errors.append(f"{gld_fq}: expected timestamp dtype for {bad_ts}")

    missing_slv = [c for c in SLV_REQUIRED_COLS if c not in slv_cols]
    if missing_slv:
        blocking_errors.append(f"{slv_fq}: missing required columns {missing_slv}")
    else:
        blocking_errors.extend(_check_string_dtypes(slv_fq, slv_dtypes, SLV_REQUIRED_COLS))

    if v_lmap is not None:
        lmap_cols, lmap_dtypes = _table_schema_types(spark, lmap_fq, version=v_lmap)
        missing_lmap = [c for c in LEGACY_MAP_REQUIRED_COLS if c not in lmap_cols]
        if missing_lmap:
            blocking_errors.append(f"{lmap_fq}: missing required columns {missing_lmap}")
        else:
            blocking_errors.extend(
                _check_string_dtypes(lmap_fq, lmap_dtypes, LEGACY_MAP_REQUIRED_COLS)
            )

    if blocking_errors:
        return {
            "blocking_errors": blocking_errors,
            "v_gld": v_gld,
            "v_slv": v_slv,
            "v_lmap": v_lmap,
            "fillable_count": 0,
            "class_counts": {},
            "class_by_origin": [],
        }

    gld_dups = _scalar_int(spark, build_target_dup_sql(gld_fq, v_gld), "dup_cnt")
    if gld_dups > 0:
        blocking_errors.append(f"{gld_fq}@{v_gld}: {gld_dups} duplicate poi_id values")

    slv_dups = _scalar_int(spark, build_silver_dup_sql(slv_fq, v_slv), "dup_cnt")
    if slv_dups > 0:
        blocking_errors.append(f"{slv_fq}@{v_slv}: {slv_dups} duplicate poi_id values")

    lmap_conflicts = 0
    if v_lmap is not None:
        lmap_conflicts = _scalar_int(
            spark, build_legacy_map_conflict_sql(lmap_fq, v_lmap), "conflict_cnt"
        )
        if lmap_conflicts > 0:
            blocking_errors.append(
                f"{lmap_fq}@{v_lmap}: {lmap_conflicts} poi_id values with conflicting (source_name, source_id)"
            )

    phys_cols = physical_hash_cols(gld_cols)
    classified_sql = build_classified_candidates_sql(
        gld_dtypes,
        phys_cols,
        v_gld,
        v_slv,
        v_lmap,
        gld_fq=gld_fq,
        slv_fq=slv_fq,
        lmap_fq=lmap_fq,
    )
    summary_rows = [
        _row_as_dict(r) for r in spark.sql(build_class_summary_sql(classified_sql)).collect()
    ]

    class_counts: dict[str, int] = {}
    class_by_origin: list[dict[str, Any]] = []
    for row in summary_rows:
        cls = str(row["cls"])
        cnt = int(row["cnt"] or 0)
        class_counts[cls] = class_counts.get(cls, 0) + cnt
        class_by_origin.append(
            {
                "cls": cls,
                "load_origin": str(row["load_origin_cls"]),
                "is_live": bool(row["is_live"]),
                "count": cnt,
            }
        )

    for bcls in sorted(BLOCKING_CLASSES):
        cnt = class_counts.get(bcls, 0)
        if cnt > 0:
            blocking_errors.append(f"{gld_fq}@{v_gld}: blocking class {bcls} has {cnt} row(s)")

    fillable_count = sum(class_counts.get(c, 0) for c in FILLABLE_CLASSES)
    allowlisted_live_orphans = class_counts.get("ORPHAN_OWNER_KEPT", 0)
    row_count_pre = _scalar_int(
        spark, f"SELECT COUNT(*) AS cnt FROM {gld_fq} VERSION AS OF {int(v_gld)}", "cnt"
    )
    existing_non_null_mismatch = _scalar_int(
        spark, build_existing_mismatch_sql(gld_fq, v_gld), "mismatch_cnt"
    )

    return {
        "gld_fq": gld_fq,
        "slv_fq": slv_fq,
        "lmap_fq": lmap_fq if v_lmap is not None else None,
        "v_gld": v_gld,
        "v_slv": v_slv,
        "v_lmap": v_lmap,
        "row_count_pre": row_count_pre,
        "physical_order_equals_node_cols": phys_cols == NODE_HASH_COLS,
        "target_dup_poi_id": gld_dups,
        "silver_dup_poi_id": slv_dups,
        "legacy_map_conflicts": lmap_conflicts,
        "existing_non_null_mismatch_count": existing_non_null_mismatch,
        "fillable_count": fillable_count,
        "allowlisted_live_orphans": allowlisted_live_orphans,
        "class_counts": class_counts,
        "class_by_origin": class_by_origin,
        "blocking_errors": blocking_errors,
        "_gld_cols": gld_cols,
        "_gld_dtypes": gld_dtypes,
        "_phys_cols": phys_cols,
        "_classified_sql": classified_sql,
    }


def _public_eval(state: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in state.items() if not k.startswith("_")}


def _verify_post_merge_history(
    spark: Any,
    gld_fq: str,
    v_pre: int,
    expected_updated: int,
) -> dict[str, Any]:
    entries = _recent_history_entries(spark, gld_fq, limit=HISTORY_LIMIT)
    new_entries = [e for e in entries if e["version"] > v_pre]
    if not new_entries:
        raise RuntimeError(
            f"mutated_uncertain: no Delta commit found after v_pre={v_pre} on {gld_fq}"
        )
    v_post = new_entries[-1]["version"]
    merge_entries = [e for e in new_entries if e["operation"] == "MERGE"]
    foreign_entries = [
        e
        for e in new_entries
        if e["operation"] != "MERGE" and e["operation"] not in ALLOWED_CONCURRENT_OPS
    ]
    if foreign_entries or len(merge_entries) != 1:
        raise RuntimeError(
            f"mutated_uncertain: unexpected commits between v_pre={v_pre} and v_post={v_post} "
            f"(merges={len(merge_entries)}, foreign={[e['operation'] for e in foreign_entries]})"
        )
    metrics = merge_entries[0]["metrics"]
    updated = _parse_metric_int(metrics, "numTargetRowsUpdated")
    inserted = _parse_metric_int(metrics, "numTargetRowsInserted")
    deleted = _parse_metric_int(metrics, "numTargetRowsDeleted")
    if updated != expected_updated or inserted != 0 or deleted != 0:
        raise RuntimeError(
            f"mutated_uncertain: MERGE metrics mismatch between v_pre={v_pre} and v_post={v_post} "
            f"(expected_updated={expected_updated}, got updated={updated}, inserted={inserted}, deleted={deleted})"
        )
    return {
        "v_pre": v_pre,
        "v_post": v_post,
        "merge_version": merge_entries[0]["version"],
        "updated_rows": updated,
        "inserted_rows": inserted,
        "deleted_rows": deleted,
    }


def build_migration(
    repo_root: Path | None = None,
    *,
    allow_missing_legacy_map: bool = False,
) -> MigrationSpec:
    _ = repo_root
    checksum = compute_checksum(Path(__file__).read_text(encoding="utf-8"))
    run_state: dict[str, Any] = {}

    def plan_fn(spark: Any) -> dict[str, Any]:
        ev = evaluate_state(spark, allow_missing_legacy_map=allow_missing_legacy_map)
        run_state["plan_eval"] = ev
        return _public_eval(ev)

    def apply_fn(spark: Any) -> dict[str, Any]:
        attempt = 0
        while True:
            attempt += 1
            ev = evaluate_state(spark, allow_missing_legacy_map=allow_missing_legacy_map)
            if ev["blocking_errors"]:
                raise RuntimeError(
                    "Pre-apply blocking errors: " + "; ".join(ev["blocking_errors"])
                )
            fillable = int(ev["fillable_count"])
            if fillable == 0:
                run_state["applied_eval"] = ev
                run_state["applied_status"] = "NOOP"
                run_state["verify_version"] = int(ev["v_gld"])
                return {
                    **_public_eval(ev),
                    "status": "NOOP",
                    "updated_rows": 0,
                    "attempts": attempt,
                }

            view_name = f"_v_bf_srcid_{uuid.uuid4().hex[:10]}"
            fillable_df = None
            view_registered = False
            try:
                fillable_df = spark.sql(build_fillable_view_sql(ev["_classified_sql"]))
                if hasattr(fillable_df, "persist"):
                    fillable_df = fillable_df.persist()
                if hasattr(fillable_df, "count"):
                    mat_cnt = int(fillable_df.count())
                    if mat_cnt != fillable:
                        raise RuntimeError(
                            f"Materialized fillable count mismatch: expected={fillable}, got={mat_cnt}"
                        )
                fillable_df.createOrReplaceTempView(view_name)
                view_registered = True
                merge_sql = build_backfill_merge_sql(view_name, ev["_gld_dtypes"], target_fq=GLD_FQ)
                spark.sql(merge_sql)
            except Exception as exc:
                if _is_retryable_delta_error(exc) and attempt < MAX_RETRIES:
                    time.sleep(min(2 * attempt, 5))
                    continue
                raise
            finally:
                if view_registered:
                    try:
                        spark.catalog.dropTempView(view_name)
                    except Exception:
                        pass
                if fillable_df is not None and hasattr(fillable_df, "unpersist"):
                    try:
                        fillable_df.unpersist()
                    except Exception:
                        pass

            commit_info = _verify_post_merge_history(spark, GLD_FQ, int(ev["v_gld"]), fillable)
            run_state["applied_eval"] = ev
            run_state["applied_status"] = "APPLIED"
            run_state["commit_info"] = commit_info
            run_state["verify_version"] = int(commit_info["merge_version"])
            return {
                **_public_eval(ev),
                **commit_info,
                "status": "APPLIED",
                "attempts": attempt,
            }

    def verify_fn(spark: Any) -> list[str]:
        ev = run_state.get("applied_eval")
        if ev is None:
            return ["verify_fn invoked without prior apply_fn state"]

        errors: list[str] = []
        v_gld = int(ev["v_gld"])
        v_verify = int(run_state["verify_version"])
        v_slv = int(ev["v_slv"])
        v_lmap = ev["v_lmap"]
        row_count_pre = int(ev["row_count_pre"])
        allowlisted_live_orphans = int(ev["allowlisted_live_orphans"])

        row_count_post = _scalar_int(
            spark, f"SELECT COUNT(*) AS cnt FROM {GLD_FQ} VERSION AS OF {v_verify}", "cnt"
        )
        if row_count_post != row_count_pre:
            errors.append(
                f"{GLD_FQ}@{v_verify}: row count changed (before={row_count_pre}, after={row_count_post})"
            )

        live_null_post = _scalar_int(
            spark, build_verify_live_null_sql(GLD_FQ, v_verify), "live_null_cnt"
        )
        if live_null_post > allowlisted_live_orphans:
            errors.append(
                f"{GLD_FQ}@{v_verify}: unexpected live null/blank source_id rows after apply "
                f"(got={live_null_post}, allowlisted_owner_kept={allowlisted_live_orphans})"
            )

        if run_state.get("applied_status") == "NOOP":
            bad_hash_cnt = _scalar_int(
                spark,
                build_verify_noop_coherence_sql(ev["_gld_dtypes"], ev["_phys_cols"], GLD_FQ, v_verify),
                "bad_hash_cnt",
            )
            if bad_hash_cnt > 0:
                errors.append(
                    f"{GLD_FQ}@{v_verify}: NOOP coherence check found {bad_hash_cnt} non-null source_id row(s) with bad row_hash"
                )
            return errors

        parity_sql = build_verify_touched_parity_sql(
            ev["_gld_dtypes"],
            ev["_phys_cols"],
            v_gld,
            v_verify,
            v_slv,
            v_lmap,
            gld_fq=GLD_FQ,
            slv_fq=SLV_FQ,
            lmap_fq=LEGACY_MAP_FQ,
        )
        parity_rows = [_row_as_dict(r) for r in spark.sql(parity_sql).collect()]
        if not parity_rows:
            errors.append(f"{GLD_FQ}@{v_verify}: touched parity query returned no rows")
        else:
            p = parity_rows[0]
            touched_cnt = int(p.get("touched_cnt") or 0)
            src_mism = int(p.get("source_mismatch_cnt") or 0)
            hash_mism = int(p.get("hash_mismatch_cnt") or 0)
            if touched_cnt != int(ev["fillable_count"]):
                errors.append(
                    f"{GLD_FQ}@{v_verify}: touched row count mismatch (expected={ev['fillable_count']}, got={touched_cnt})"
                )
            if src_mism > 0:
                errors.append(
                    f"{GLD_FQ}@{v_verify}: {src_mism} touched row(s) do not match resolved source_id"
                )
            if hash_mism > 0:
                errors.append(
                    f"{GLD_FQ}@{v_verify}: {hash_mism} touched row(s) fail NODE_HASH_COLS row_hash coherence"
                )

        except_sql = build_verify_except_sql(GLD_FQ, v_gld, v_verify, ev["_gld_cols"])
        diff_cnt = _scalar_int(spark, except_sql, "diff_cnt")
        if diff_cnt > 0:
            errors.append(
                f"{GLD_FQ}@{v_verify}: EXCEPT ALL over non-(source_id, row_hash, updated_at) columns found {diff_cnt} diff row(s)"
            )

        return errors

    return MigrationSpec(
        migration_id=MIGRATION_ID,
        description=(
            "Idempotently backfill NULL/blank source_id on lh_vv_gold.dbo.gld_srv_poi_info "
            "from pinned slv_poi_entity_non_enrich and gld_poi_legacy_id_map with ADR-0002 parity, "
            "dual row_hash proof, and ADR-0005 is_active=false preservation."
        ),
        source_checksum=checksum,
        lock_id=LOCK_ID,
        plan_fn=plan_fn,
        apply_fn=apply_fn,
        verify_fn=verify_fn,
    )
