from __future__ import annotations

from pathlib import Path
from typing import Any

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog
from lakehouse.vsvn_core.catalog_apply.reconciler import render_create_table_sql
from lakehouse.vsvn_core.migrations.kit import MigrationSpec, compute_checksum

MIGRATION_ID = "20261214_01_init_migration_history"
TARGET_FQ = "lh_vv_ctrl.dbo.ctrl_mng_migration_history"


def _ddl_sql(repo_root: Path) -> str:
    manifest = load_catalog(repo_root)
    for spec in manifest.tables:
        if spec["fq"] == TARGET_FQ:
            return render_create_table_sql(spec)
    raise KeyError(f"Missing catalog table spec: {TARGET_FQ}")


def build_migration(repo_root: Path) -> MigrationSpec:
    ddl = _ddl_sql(repo_root)
    checksum = compute_checksum(Path(__file__).read_text(encoding="utf-8"))

    def plan_fn(spark: Any) -> dict[str, Any]:
        exists = bool(spark.catalog.tableExists(TARGET_FQ))
        return {"target": TARGET_FQ, "exists": exists, "ddl": ddl}

    def apply_fn(spark: Any) -> dict[str, Any]:
        spark.sql(ddl)
        return {"created_or_verified": TARGET_FQ}

    def verify_fn(spark: Any) -> list[str]:
        if not spark.catalog.tableExists(TARGET_FQ):
            return [f"{TARGET_FQ} missing after apply"]
        return []

    return MigrationSpec(
        migration_id=MIGRATION_ID,
        description="Bootstrap lh_vv_ctrl.dbo.ctrl_mng_migration_history immutable ledger table.",
        source_checksum=checksum,
        lock_id="wm_flow__MIGRATION_LEDGER",
        plan_fn=plan_fn,
        apply_fn=apply_fn,
        verify_fn=verify_fn,
    )
