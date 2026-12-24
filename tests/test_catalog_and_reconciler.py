from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

from lakehouse.migrations import __name__ as _mig_pkg
from lakehouse.vsvn_core.catalog_apply.loader import CatalogValidationError, load_catalog, validate_table_spec
from lakehouse.vsvn_core.catalog_apply.reconciler import (
    ReconcileSafetyError,
    plan_catalog_apply,
    plan_table_reconciliation,
    render_create_table_sql,
)
from lakehouse.vsvn_core.migrations.kit import LockGuard, MigrationError, MigrationRunner, MigrationSpec
from tools.check_invariants import check_inv_003_serving_pg_poi_id_indexes
from tools.gen_postgres_ddl import generate_or_check_postgres_ddl, render_serving_postgres_ddl

ROOT = Path(__file__).resolve().parents[1]


def _load_init_notebook_tables() -> dict[str, list[tuple[str, str]]]:
    nb = json.loads((ROOT / "notebooks" / "NB_SETUP_INITIAL_DDL.ipynb").read_text(encoding="utf-8"))
    cells = {c["id"]: "".join(c["source"]) for c in nb["cells"]}
    ns: dict[str, Any] = {}
    exec(compile(cells["init_tables"], "init_tables", "exec"), ns)
    return {
        spec["fq"]: [(c[0], c[1]) for c in spec["cols"]]
        for spec in ns["TABLE_SPECS"]
    }


def test_catalog_ssot_integrity_and_serving_coverage() -> None:
    # ADR-0009
    manifest = load_catalog(ROOT)
    cat_by_fq = {t["fq"]: [(c["name"], c["spark_type"]) for c in t["columns"]] for t in manifest.tables}
    required_fqs = {
        "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config",
        "lh_vv_ctrl.dbo.ctrl_mng_watermark",
        "lh_vv_ctrl.dbo.ctrl_cfg_schema_registry",
        "lh_vv_ctrl.dbo.ctrl_mng_migration_history",
        "lh_vv_gold.dbo.gld_srv_poi_info",
        "lh_vv_gold.dbo.gld_srv_poi_multi_lang",
        "lh_vv_gold.dbo.gld_srv_poi_amenity",
        "lh_vv_gold.dbo.gld_srv_poi_media_gallery",
        "lh_vv_gold.dbo.gld_srv_poi_review",
        "lh_vv_gold.dbo.gld_poi_legacy_id_map",
    }
    assert required_fqs.issubset(cat_by_fq)
    assert len(manifest.tables) >= 30
    assert {"partner", "third_party", "cms", "enrichment"}.issubset(manifest.registries)
    assert sum(len(v) for v in manifest.registries.values()) >= 38
    assert len(manifest.pipelines) >= 4
    assert len(manifest.watermarks) >= 4


@pytest.mark.skipif(
    os.environ.get("VSVN_CHECK_LEGACY_PARITY") != "1",
    reason="Opt-in legacy snapshot parity check (ADR-0009: catalog/ is SSoT)",
)
def test_optional_legacy_initial_ddl_parity() -> None:
    manifest = load_catalog(ROOT)
    nb_tables = _load_init_notebook_tables()
    cat_by_fq = {t["fq"]: [(c["name"], c["spark_type"]) for c in t["columns"]] for t in manifest.tables}
    for fq, nb_cols in nb_tables.items():
        assert fq in cat_by_fq, f"Missing table in catalog: {fq}"
        assert cat_by_fq[fq] == nb_cols, f"Column drift for {fq}"


def test_reconciler_handles_empty_additive_noop_and_blocks_unsafe_changes() -> None:
    manifest = load_catalog(ROOT)
    spec = next(t for t in manifest.tables if t["table"] == "gld_srv_poi_info")

    act_new = plan_table_reconciliation(spec, None)
    assert act_new.action == "CREATE_TABLE"
    assert "CREATE TABLE IF NOT EXISTS" in act_new.statements[0]

    existing_same = {c["name"]: c["spark_type"] for c in spec["columns"]}
    assert plan_table_reconciliation(spec, existing_same).action == "NOOP"

    existing_missing = {k: v for k, v in existing_same.items() if k != "cover_blob_url"}
    act_add = plan_table_reconciliation(spec, existing_missing)
    assert act_add.action == "ADD_COLUMNS"
    assert act_add.added_columns == ("cover_blob_url",)
    assert "ALTER TABLE" in act_add.statements[0]

    existing_drift = dict(existing_same)
    existing_drift["rating_count"] = "STRING"
    with pytest.raises(ReconcileSafetyError, match="type drift"):
        plan_table_reconciliation(spec, existing_drift)

    existing_extra = dict(existing_same)
    existing_extra["legacy_extra_col"] = "STRING"
    act_extra = plan_table_reconciliation(spec, existing_extra)
    assert act_extra.action == "NOOP"
    assert len(act_extra.warnings) == 1

    all_new = plan_catalog_apply(manifest.to_dict(), {})
    assert len(all_new) == len(manifest.tables)
    assert all(a.action == "CREATE_TABLE" for a in all_new)
    assert "USING DELTA" in render_create_table_sql(spec)


def test_migration_kit_idempotency_checksum_tamper_and_exception_preservation() -> None:
    history: dict[str, dict[str, Any]] = {}
    events: list[str] = []

    def lock_factory(lock_id: str, exec_id: str) -> LockGuard:
        return LockGuard(
            lambda lid, eid: events.append(f"acquire:{lid}"),
            lambda lid, eid: events.append(f"refresh:{lid}"),
            lambda lid, eid: events.append(f"release:{lid}"),
            lock_id,
            exec_id,
        )

    runner = MigrationRunner(
        load_history_fn=lambda: dict(history),
        record_history_fn=lambda rec: history.__setitem__(rec["migration_id"], rec),
        lock_factory=lock_factory,
    )
    spec = MigrationSpec(
        migration_id="20261214_99_demo",
        description="demo",
        source_checksum="abc123",
        lock_id="wm_demo",
        plan_fn=lambda ctx: {"rows": 1},
        apply_fn=lambda ctx: {"done": True},
        verify_fn=lambda ctx: [],
    )
    dry = runner.run(None, spec, apply=False)
    assert dry["status"] == "DRY_RUN_PLAN"
    assert events == []

    applied = runner.run(None, spec, apply=True)
    assert applied["status"] == "APPLIED"
    assert events == ["acquire:wm_demo", "refresh:wm_demo", "release:wm_demo"]

    skipped = runner.run(None, spec, apply=True)
    assert skipped["status"] == "SKIPPED_ALREADY_APPLIED"

    tampered = MigrationSpec(**{**spec.__dict__, "source_checksum": "tampered"})
    with pytest.raises(MigrationError, match="checksum mismatch"):
        runner.run(None, tampered, apply=True)

    def failing_release(lid: str, eid: str) -> None:
        raise OSError("release error must not mask original")

    bad_runner = MigrationRunner(
        load_history_fn=lambda: {},
        record_history_fn=lambda rec: None,
        lock_factory=lambda lid, eid: LockGuard(lambda *_: None, lambda *_: None, failing_release, lid, eid),
    )
    bad_spec = MigrationSpec(
        migration_id="20261214_98_fail",
        description="fail",
        source_checksum="x",
        lock_id="wm_fail",
        plan_fn=lambda ctx: {},
        apply_fn=lambda ctx: (_ for _ in ()).throw(ValueError("original apply failure")),
        verify_fn=lambda ctx: [],
    )
    with pytest.raises(ValueError, match="original apply failure"):
        bad_runner.run(None, bad_spec, apply=True)
    assert _mig_pkg == "lakehouse.migrations"


def test_generated_postgres_ddl_satisfies_inv_003_and_blocks_missing_index(tmp_path: Path) -> None:
    ddl = render_serving_postgres_ddl(ROOT)
    assert "CREATE TABLE apps.srv_poi_media_gallery" in ddl
    assert "CREATE INDEX idx_srv_poi_media_gallery_poi_cover ON apps.srv_poi_media_gallery (poi_id," in ddl
    assert "CREATE INDEX idx_srv_poi_review_poi_id ON apps.srv_poi_review (poi_id," in ddl
    assert "CREATE INDEX idx_srv_poi_legacy_id_map_poi_id ON apps.srv_poi_legacy_id_map (poi_id)" in ddl

    assert generate_or_check_postgres_ddl(ROOT, check=True) == 0
    gen_findings = [
        f for f in check_inv_003_serving_pg_poi_id_indexes(ROOT)
        if f.severity == "FAIL"
    ]
    assert gen_findings == []

    bad_spec = {
        "fq": "lh_vv_gold.dbo.gld_srv_demo",
        "columns": [{"name": "id", "spark_type": "STRING"}, {"name": "poi_id", "spark_type": "STRING"}],
        "postgres_serving": {
            "enabled": True,
            "table": "srv_poi_demo",
            "primary_key": ["id"],
            "columns": [{"name": "id", "pg_type": "text"}, {"name": "poi_id", "pg_type": "text"}],
            "indexes": [],
        },
    }
    with pytest.raises(CatalogValidationError, match="lacks a `poi_id`-led index"):
        validate_table_spec(bad_spec, tmp_path / "bad.yaml")


def test_compiled_apply_catalog_cells_execute_without_missing_imports() -> None:
    from tools.build_fabric import compile_apply_catalog_notebook

    nb = compile_apply_catalog_notebook(ROOT)
    by_id = {c["id"]: "".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"}
    ns: dict[str, Any] = {}
    for cid in ("apply_param", "apply_reconciler", "apply_manifest"):
        exec(compile(by_id[cid], cid, "exec"), ns)
    assert ns["p_apply"] == "false"
    assert len(ns["CATALOG_MANIFEST"]["tables"]) >= 30
    assert callable(ns["plan_catalog_apply"])
