# ADR-0010
from __future__ import annotations

from pathlib import Path
from typing import Any

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog
from lakehouse.vsvn_core.catalog_apply.reconciler import render_create_table_sql
from lakehouse.vsvn_core.migrations.kit import MigrationSpec, compute_checksum

MIGRATION_ID = "20261218_01_seed_poi_change_override_ctrl"
TARGET_FQ = "lh_vv_silver.dbo.slv_poi_change_field_override"
WATERMARK_FQ = "lh_vv_ctrl.dbo.ctrl_mng_watermark"
PIPELINE_CFG_FQ = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config"

WATERMARK_ID = "wm_transform_brz_poi_changes_events"
SRC_BRONZE_SCHEMA = "lh_vv_bronze.dbo"
SRC_BRONZE_TBL = "brz_poi_changes_events"
WATERMARK_COL = "ingest_timestamp"
EXTRACT_NB = "NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV"

PIPELINE_EDGES: tuple[tuple[str, str, str, str, str, int, int, str, str], ...] = (
    (
        "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00",
        "lh_vv_bronze.dbo",
        "brz_poi_changes_events",
        "lh_vv_silver.dbo",
        "slv_poi_change_field_override",
        1,
        1,
        "DOC",
        "NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV",
    ),
    (
        "PL_VV_TRANS_SLV_TO_GLD_30M",
        "lh_vv_silver.dbo",
        "slv_poi_change_field_override",
        "lh_vv_gold.dbo",
        "gld_srv_poi_info",
        1,
        1,
        "RECOMPUTE",
        "NB_GLD_SRV_POI_INFO",
    ),
    (
        "PL_VV_TRANS_SLV_TO_GLD_30M",
        "lh_vv_silver.dbo",
        "slv_poi_change_field_override",
        "lh_vv_gold.dbo",
        "gld_srv_poi_multi_lang",
        1,
        1,
        "RECOMPUTE",
        "NB_GLD_SRV_POI_MULTI_LANG",
    ),
    (
        "PL_VV_TRANS_SLV_TO_GLD_30M",
        "lh_vv_silver.dbo",
        "slv_poi_change_field_override",
        "lh_vv_gold.dbo",
        "gld_srv_poi_media_gallery",
        1,
        1,
        "RECOMPUTE",
        "NB_GLD_SRV_POI_MEDIA_GALLERY",
    ),
    (
        "PL_VV_TRANS_SLV_TO_GLD_30M",
        "lh_vv_silver.dbo",
        "slv_poi_change_field_override",
        "lh_vv_gold.dbo",
        "gld_srv_poi_review",
        1,
        1,
        "RECOMPUTE",
        "NB_GLD_SRV_POI_REVIEW",
    ),
    (
        "PL_VV_TRANS_SLV_TO_GLD_1H",
        "lh_vv_silver.dbo",
        "slv_poi_change_field_override",
        "lh_vv_gold.dbo",
        "gld_srv_poi_amenity",
        1,
        1,
        "RECOMPUTE",
        "NB_GLD_SRV_POI_AMENITY",
    ),
)


def _ddl_sql(repo_root: Path) -> str:
    manifest = load_catalog(repo_root)
    for spec in manifest.tables:
        if spec["fq"] == TARGET_FQ:
            return render_create_table_sql(spec)
    raise KeyError(f"Missing catalog table spec: {TARGET_FQ}")


def build_watermark_merge_sql(watermark_fq: str = WATERMARK_FQ) -> str:
    return (
        f"MERGE INTO {watermark_fq} AS t\n"
        f"USING (\n"
        f"    SELECT '{WATERMARK_ID}' AS watermark_id,\n"
        f"           '{SRC_BRONZE_SCHEMA}' AS src_schema,\n"
        f"           '{SRC_BRONZE_TBL}' AS src_tbl,\n"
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
    rows_sql = ",\n        ".join(
        f"('{pl}', '{ss}', '{st}', '{ts}', '{tt}', {act}, {pri}, '{lm}', '{nb}')"
        for pl, ss, st, ts, tt, act, pri, lm, nb in PIPELINE_EDGES
    )
    return (
        f"MERGE INTO {pipeline_cfg_fq} AS t\n"
        f"USING (\n"
        f"    SELECT pl_name, src_schema, src_tbl, trg_schema, trg_tbl,\n"
        f"           is_active, priority, load_mode, nb_name\n"
        f"    FROM VALUES\n"
        f"        {rows_sql}\n"
        f"    AS v(pl_name, src_schema, src_tbl, trg_schema, trg_tbl, is_active, priority, load_mode, nb_name)\n"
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


def build_migration(repo_root: Path) -> MigrationSpec:
    ddl = _ddl_sql(repo_root)
    wm_sql = build_watermark_merge_sql(WATERMARK_FQ)
    pl_sql = build_pipeline_config_merge_sql(PIPELINE_CFG_FQ)
    checksum = compute_checksum(Path(__file__).read_text(encoding="utf-8"))
    pre_row_count: dict[str, int] = {"count": 0}

    def plan_fn(spark: Any) -> dict[str, Any]:
        exists = bool(spark.catalog.tableExists(TARGET_FQ))
        existing_rows = int(spark.table(TARGET_FQ).count()) if exists else 0
        pre_row_count["count"] = existing_rows
        wm_cnt = int(
            spark.sql(
                f"SELECT COUNT(*) AS n FROM {WATERMARK_FQ} "
                f"WHERE src_schema = '{SRC_BRONZE_SCHEMA}' AND src_tbl = '{SRC_BRONZE_TBL}' AND trg_tbl IS NULL"
            ).first()["n"]
        )
        edge_rows = spark.sql(
            f"SELECT pl_name, src_tbl, trg_tbl, is_active FROM {PIPELINE_CFG_FQ} "
            f"WHERE src_tbl IN ('{SRC_BRONZE_TBL}', 'slv_poi_change_field_override')"
        ).collect()
        return {
            "target": TARGET_FQ,
            "target_exists": exists,
            "target_row_count": existing_rows,
            "watermark_exists": wm_cnt,
            "existing_edges": [(r["pl_name"], r["src_tbl"], r["trg_tbl"], r["is_active"]) for r in edge_rows],
            "expected_edge_count": len(PIPELINE_EDGES),
        }

    def apply_fn(spark: Any) -> dict[str, Any]:
        if spark.catalog.tableExists(TARGET_FQ):
            pre_row_count["count"] = int(spark.table(TARGET_FQ).count())
        spark.sql(ddl)
        spark.sql(wm_sql)
        spark.sql(pl_sql)
        return {
            "target": TARGET_FQ,
            "watermark_id": WATERMARK_ID,
            "edges_seeded": len(PIPELINE_EDGES),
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
        wm_rows = spark.sql(
            f"SELECT watermark_id, watermark_column FROM {WATERMARK_FQ} "
            f"WHERE src_schema = '{SRC_BRONZE_SCHEMA}' AND src_tbl = '{SRC_BRONZE_TBL}' AND trg_tbl IS NULL"
        ).collect()
        if len(wm_rows) != 1:
            errors.append(f"Expected 1 source watermark row for {SRC_BRONZE_TBL}, found {len(wm_rows)}")
        elif wm_rows[0]["watermark_column"] != WATERMARK_COL:
            errors.append(f"Unexpected watermark_column {wm_rows[0]['watermark_column']!r}")
        edge_rows = spark.sql(
            f"SELECT pl_name, src_schema, src_tbl, trg_schema, trg_tbl, is_active, load_mode, nb_name "
            f"FROM {PIPELINE_CFG_FQ} "
            f"WHERE src_tbl IN ('{SRC_BRONZE_TBL}', 'slv_poi_change_field_override') AND is_active = 1"
        ).collect()
        got = {
            (r["pl_name"], r["src_schema"], r["src_tbl"], r["trg_schema"], r["trg_tbl"], r["load_mode"], r["nb_name"])
            for r in edge_rows
        }
        want = {(pl, ss, st, ts, tt, lm, nb) for pl, ss, st, ts, tt, _a, _p, lm, nb in PIPELINE_EDGES}
        missing = sorted(want - got)
        if missing:
            errors.append(f"Missing active pipeline edges: {missing}")
        return errors

    return MigrationSpec(
        migration_id=MIGRATION_ID,
        description="Create slv_poi_change_field_override and idempotently seed watermark and pipeline edges.",
        source_checksum=checksum,
        lock_id="wm_flow__POI_CHANGE_OVERRIDE_CTRL",
        plan_fn=plan_fn,
        apply_fn=apply_fn,
        verify_fn=verify_fn,
    )
