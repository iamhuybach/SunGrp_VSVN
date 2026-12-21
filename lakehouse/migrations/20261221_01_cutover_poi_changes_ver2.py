# ADR-0010
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from lakehouse.vsvn_core.migrations.kit import MigrationSpec, compute_checksum

MIGRATION_ID = "20261221_01_cutover_poi_changes_ver2"
TARGET_FQ = "lh_vv_silver.dbo.slv_poi_change_field_override"
WATERMARK_FQ = "lh_vv_ctrl.dbo.ctrl_mng_watermark"
PIPELINE_CFG_FQ = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config"

SRC_BRONZE_SCHEMA = "lh_vv_bronze.dbo"
OLD_SRC_TBL = "brz_poi_changes_events"
NEW_SRC_TBL = "brz_poi_changes_events_ver2"
NEW_SRC_FQ = f"{SRC_BRONZE_SCHEMA}.{NEW_SRC_TBL}"

NEW_WATERMARK_ID = "wm_transform_brz_poi_changes_events_ver2"
WATERMARK_COL = "ingest_timestamp"
EXTRACT_NB = "NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV"
FL00_PL = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00"
REQUIRED_V2_COLS = (
    "actor",
    "poiId",
    "entity",
    "source",
    "changes",
    "eventId",
    "eventType",
    "occurredAt",
    "schemaVersion",
    "ingest_timestamp",
)

GOLD_EXPECTED_EDGES: tuple[tuple[str, str, str], ...] = (
    ("PL_VV_TRANS_SLV_TO_GLD_30M", "gld_srv_poi_info", "NB_GLD_SRV_POI_INFO"),
    ("PL_VV_TRANS_SLV_TO_GLD_30M", "gld_srv_poi_multi_lang", "NB_GLD_SRV_POI_MULTI_LANG"),
    ("PL_VV_TRANS_SLV_TO_GLD_30M", "gld_srv_poi_media_gallery", "NB_GLD_SRV_POI_MEDIA_GALLERY"),
    ("PL_VV_TRANS_SLV_TO_GLD_30M", "gld_srv_poi_review", "NB_GLD_SRV_POI_REVIEW"),
    ("PL_VV_TRANS_SLV_TO_GLD_1H", "gld_srv_poi_amenity", "NB_GLD_SRV_POI_AMENITY"),
)


def _with_delta_retry(fn: Callable[[], Any], max_attempts: int = 3) -> Any:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            msg = str(exc)
            retryable = any(
                tok in msg
                for tok in (
                    "ConcurrentAppendException",
                    "ConcurrentDeleteReadException",
                    "ConcurrentModificationException",
                    "MetadataChangedException",
                    "ProtocolChangedException",
                )
            )
            if not retryable or attempt + 1 >= max_attempts:
                raise
            last_exc = exc
            time.sleep(0.5 * (2**attempt))
    if last_exc is not None:
        raise last_exc
    return None


def build_delete_v1_watermark_sql(watermark_fq: str = WATERMARK_FQ) -> str:
    return (
        f"DELETE FROM {watermark_fq} "
        f"WHERE src_schema = '{SRC_BRONZE_SCHEMA}' "
        f"AND src_tbl = '{OLD_SRC_TBL}' "
        f"AND trg_tbl IS NULL"
    )


def build_delete_v1_edge_sql(pipeline_cfg_fq: str = PIPELINE_CFG_FQ) -> str:
    return (
        f"DELETE FROM {pipeline_cfg_fq} "
        f"WHERE pl_name = '{FL00_PL}' "
        f"AND src_schema = '{SRC_BRONZE_SCHEMA}' "
        f"AND src_tbl = '{OLD_SRC_TBL}' "
        f"AND trg_schema = 'lh_vv_silver.dbo' "
        f"AND trg_tbl = 'slv_poi_change_field_override'"
    )


def build_watermark_merge_sql(watermark_fq: str = WATERMARK_FQ) -> str:
    return (
        f"MERGE INTO {watermark_fq} AS t\n"
        f"USING (\n"
        f"    SELECT '{NEW_WATERMARK_ID}' AS watermark_id,\n"
        f"           '{SRC_BRONZE_SCHEMA}' AS src_schema,\n"
        f"           '{NEW_SRC_TBL}' AS src_tbl,\n"
        f"           CAST(NULL AS STRING) AS trg_schema,\n"
        f"           CAST(NULL AS STRING) AS trg_tbl,\n"
        f"           '{WATERMARK_COL}' AS watermark_column,\n"
        f"           'INITIALIZED' AS status,\n"
        f"           '{EXTRACT_NB}' AS flow_name,\n"
        f"           CAST(-1 AS BIGINT) AS last_src_version\n"
        f") AS s\n"
        f"ON t.src_schema = s.src_schema AND t.src_tbl = s.src_tbl AND t.trg_tbl IS NULL\n"
        f"WHEN NOT MATCHED THEN INSERT (\n"
        f"    watermark_id, src_schema, src_tbl, trg_schema, trg_tbl,\n"
        f"    watermark_column, status, flow_name, last_src_version, updated_at\n"
        f") VALUES (\n"
        f"    s.watermark_id, s.src_schema, s.src_tbl, s.trg_schema, s.trg_tbl,\n"
        f"    s.watermark_column, s.status, s.flow_name, s.last_src_version, current_timestamp()\n"
        f")"
    )


def build_pipeline_config_merge_sql(pipeline_cfg_fq: str = PIPELINE_CFG_FQ) -> str:
    return (
        f"MERGE INTO {pipeline_cfg_fq} AS t\n"
        f"USING (\n"
        f"    SELECT '{FL00_PL}' AS pl_name,\n"
        f"           '{SRC_BRONZE_SCHEMA}' AS src_schema,\n"
        f"           '{NEW_SRC_TBL}' AS src_tbl,\n"
        f"           'lh_vv_silver.dbo' AS trg_schema,\n"
        f"           'slv_poi_change_field_override' AS trg_tbl,\n"
        f"           1 AS is_active,\n"
        f"           1 AS priority,\n"
        f"           'DOC' AS load_mode,\n"
        f"           '{EXTRACT_NB}' AS nb_name\n"
        f") AS s\n"
        f"ON t.pl_name = s.pl_name\n"
        f"   AND t.src_schema = s.src_schema\n"
        f"   AND t.src_tbl = s.src_tbl\n"
        f"   AND t.trg_schema = s.trg_schema\n"
        f"   AND t.trg_tbl = s.trg_tbl\n"
        f"WHEN MATCHED AND (NOT (t.is_active <=> s.is_active) OR NOT (t.priority <=> s.priority) OR NOT (t.load_mode <=> s.load_mode) OR NOT (t.nb_name <=> s.nb_name)) THEN UPDATE SET\n"
        f"    t.is_active = s.is_active,\n"
        f"    t.priority = s.priority,\n"
        f"    t.load_mode = s.load_mode,\n"
        f"    t.nb_name = s.nb_name\n"
        f"WHEN NOT MATCHED THEN INSERT (\n"
        f"    pl_name, src_schema, src_tbl, trg_schema, trg_tbl,\n"
        f"    is_active, priority, load_mode, nb_name\n"
        f") VALUES (\n"
        f"    s.pl_name, s.src_schema, s.src_tbl, s.trg_schema, s.trg_tbl,\n"
        f"    s.is_active, s.priority, s.load_mode, s.nb_name\n"
        f")"
    )


def _v2_readiness_errors(spark: Any) -> list[str]:
    errs: list[str] = []
    if not spark.catalog.tableExists(NEW_SRC_FQ):
        return [f"{NEW_SRC_FQ} does not exist"]
    cols = set(spark.table(NEW_SRC_FQ).columns)
    missing = [c for c in REQUIRED_V2_COLS if c not in cols]
    if missing:
        errs.append(f"{NEW_SRC_FQ} missing required columns: {missing}")
    det_rows = spark.sql(f"DESCRIBE DETAIL {NEW_SRC_FQ}").collect()
    if not det_rows:
        errs.append(f"{NEW_SRC_FQ} returned empty DESCRIBE DETAIL")
    else:
        det = det_rows[0]
        if det["partitionColumns"]:
            errs.append(f"{NEW_SRC_FQ} is partitioned: {det['partitionColumns']}")
        if int(det["minReaderVersion"] or 1) > 1:
            errs.append(f"{NEW_SRC_FQ} minReaderVersion={det['minReaderVersion']} > 1")
    return errs


def build_migration(repo_root: Path) -> MigrationSpec:
    _ = repo_root
    del_wm_sql = build_delete_v1_watermark_sql(WATERMARK_FQ)
    del_edge_sql = build_delete_v1_edge_sql(PIPELINE_CFG_FQ)
    wm_sql = build_watermark_merge_sql(WATERMARK_FQ)
    edge_sql = build_pipeline_config_merge_sql(PIPELINE_CFG_FQ)
    checksum = compute_checksum(Path(__file__).read_text(encoding="utf-8"))
    pre_row_count: dict[str, int] = {"count": 0}

    def plan_fn(spark: Any) -> dict[str, Any]:
        target_exists = bool(spark.catalog.tableExists(TARGET_FQ))
        existing_rows = int(spark.table(TARGET_FQ).count()) if target_exists else 0
        pre_row_count["count"] = existing_rows
        v2_errors = _v2_readiness_errors(spark)
        wm_rows = spark.sql(
            f"SELECT watermark_id, src_tbl, last_src_version FROM {WATERMARK_FQ} "
            f"WHERE src_schema = '{SRC_BRONZE_SCHEMA}' AND src_tbl IN ('{OLD_SRC_TBL}', '{NEW_SRC_TBL}') AND trg_tbl IS NULL"
        ).collect()
        edge_rows = spark.sql(
            f"SELECT pl_name, src_tbl, trg_tbl, is_active FROM {PIPELINE_CFG_FQ} "
            f"WHERE pl_name = '{FL00_PL}' AND trg_tbl = 'slv_poi_change_field_override'"
        ).collect()
        return {
            "target": TARGET_FQ,
            "target_exists": target_exists,
            "target_row_count": existing_rows,
            "v2_readiness_errors": v2_errors,
            "existing_watermarks": [
                (r["watermark_id"], r["src_tbl"], r["last_src_version"]) for r in wm_rows
            ],
            "existing_fl00_edges": [
                (r["pl_name"], r["src_tbl"], r["trg_tbl"], r["is_active"]) for r in edge_rows
            ],
        }

    def apply_fn(spark: Any) -> dict[str, Any]:
        if not spark.catalog.tableExists(TARGET_FQ):
            raise RuntimeError(f"Precondition failed: {TARGET_FQ} does not exist")
        v2_errors = _v2_readiness_errors(spark)
        if v2_errors:
            raise RuntimeError("Precondition failed: " + "; ".join(v2_errors))
        pre_row_count["count"] = int(spark.table(TARGET_FQ).count())
        _with_delta_retry(lambda: spark.sql(wm_sql))
        _with_delta_retry(lambda: spark.sql(edge_sql))
        _with_delta_retry(lambda: spark.sql(del_edge_sql))
        _with_delta_retry(lambda: spark.sql(del_wm_sql))
        return {
            "target": TARGET_FQ,
            "new_watermark_id": NEW_WATERMARK_ID,
            "removed_src_tbl": OLD_SRC_TBL,
            "active_src_tbl": NEW_SRC_TBL,
        }

    def verify_fn(spark: Any) -> list[str]:
        errors: list[str] = []
        if not spark.catalog.tableExists(TARGET_FQ):
            errors.append(f"{TARGET_FQ} missing after apply")
        else:
            after_count = int(spark.table(TARGET_FQ).count())
            if after_count < pre_row_count["count"]:
                errors.append(
                    f"{TARGET_FQ} row count regressed from {pre_row_count['count']} to {after_count}"
                )
        wm_v1_rows = spark.sql(
            f"SELECT watermark_id FROM {WATERMARK_FQ} "
            f"WHERE src_schema = '{SRC_BRONZE_SCHEMA}' AND src_tbl = '{OLD_SRC_TBL}' AND trg_tbl IS NULL"
        ).collect()
        if wm_v1_rows:
            errors.append(f"Expected 0 v1 watermark rows for {OLD_SRC_TBL}, found {len(wm_v1_rows)}")
        wm_v2_rows = spark.sql(
            f"SELECT watermark_id, watermark_column, last_src_version FROM {WATERMARK_FQ} "
            f"WHERE src_schema = '{SRC_BRONZE_SCHEMA}' AND src_tbl = '{NEW_SRC_TBL}' AND trg_tbl IS NULL"
        ).collect()
        if len(wm_v2_rows) != 1:
            errors.append(f"Expected 1 source watermark row for {NEW_SRC_TBL}, found {len(wm_v2_rows)}")
        else:
            w = wm_v2_rows[0]
            if w["watermark_id"] != NEW_WATERMARK_ID:
                errors.append(f"Unexpected watermark_id {w['watermark_id']!r}, expected {NEW_WATERMARK_ID!r}")
            if w["watermark_column"] != WATERMARK_COL:
                errors.append(f"Unexpected watermark_column {w['watermark_column']!r}")
            if w["last_src_version"] is None:
                errors.append(f"Watermark {NEW_WATERMARK_ID} has NULL last_src_version")
        fl00_rows = spark.sql(
            f"SELECT pl_name, src_schema, src_tbl, trg_schema, trg_tbl, is_active, load_mode, nb_name "
            f"FROM {PIPELINE_CFG_FQ} "
            f"WHERE pl_name = '{FL00_PL}' AND trg_tbl = 'slv_poi_change_field_override'"
        ).collect()
        if len(fl00_rows) != 1:
            errors.append(f"Expected exactly 1 FL_00 edge for {NEW_SRC_TBL}, found {len(fl00_rows)}: {fl00_rows}")
        else:
            a = fl00_rows[0]
            if (
                a["src_schema"] != SRC_BRONZE_SCHEMA
                or a["src_tbl"] != NEW_SRC_TBL
                or a["trg_schema"] != "lh_vv_silver.dbo"
                or a["is_active"] is None
                or int(a["is_active"]) != 1
                or a["load_mode"] != "DOC"
                or a["nb_name"] != EXTRACT_NB
            ):
                errors.append(f"Unexpected FL_00 edge config: {a}")
        gold_rows = spark.sql(
            f"SELECT pl_name, trg_tbl, nb_name, is_active FROM {PIPELINE_CFG_FQ} "
            f"WHERE src_schema = 'lh_vv_silver.dbo' AND src_tbl = 'slv_poi_change_field_override' "
            f"AND trg_schema = 'lh_vv_gold.dbo' AND is_active = 1"
        ).collect()
        got_gold = {(r["pl_name"], r["trg_tbl"], r["nb_name"]) for r in gold_rows}
        missing_gold = sorted(set(GOLD_EXPECTED_EDGES) - got_gold)
        if missing_gold:
            errors.append(f"Missing active Gold override edges: {missing_gold}")
        return errors

    return MigrationSpec(
        migration_id=MIGRATION_ID,
        description="Replace FL_00 POI changes edge and watermark completely with brz_poi_changes_events_ver2.",
        source_checksum=checksum,
        lock_id="wm_flow__POI_CHANGE_OVERRIDE_CTRL",
        plan_fn=plan_fn,
        apply_fn=apply_fn,
        verify_fn=verify_fn,
    )
