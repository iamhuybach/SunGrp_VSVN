from __future__ import annotations

import ast
import json
import os
import sys
import types
from pathlib import Path

import pytest

from tools.build_fabric import (
    DEFAULT_FABRIC_WORKSPACE_ID,
    DEFAULT_LH_BRONZE_ID,
    DEFAULT_LH_CTRL_ID,
    DEFAULT_LH_GOLD_ID,
    DEFAULT_LH_SILVER_ID,
    FABRIC_METADATA,
    build_all_fabric_notebooks,
    compute_node_source_sha256,
    discover_transform_node_sources,
)
from tools.gen_docs import generate_or_check_docs

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_18_TRANSFORM_LAKEHOUSE_NOTEBOOKS: frozenset[str] = frozenset({
    "NB_LIB_TRANSFORM_SLV_GLD.ipynb",
    "NB_00_ORCHES_SLV_TO_ENR.ipynb",
    "NB_00_ORCHES_SLV_TO_GLD.ipynb",
    "NB_SLV_REF_DICTIONARY_AMENITIES.ipynb",
    "NB_SLV_POI_ENTITY_NON_ENRICH.ipynb",
    "NB_SLV_POI_AMENITY.ipynb",
    "NB_SLV_POI_MEDIA_INFO.ipynb",
    "NB_SLV_PN_PRODUCT_SALE.ipynb",
    "NB_SLV_PN_HOTEL_ROOM_OFFER.ipynb",
    "NB_SLV_PN_HOTEL_RATE_OFFER.ipynb",
    "NB_ENR_POI_INFO.ipynb",
    "NB_ENR_POI_REVIEW.ipynb",
    "NB_GLD_SRV_POI_INFO.ipynb",
    "NB_GLD_SRV_POI_MULTI_LANG.ipynb",
    "NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb",
    "NB_GLD_SRV_POI_REVIEW.ipynb",
    "NB_GLD_SRV_POI_AMENITY.ipynb",
    "NB_GLD_SRV_PRODUCT_OFFER.ipynb",
})

EXPECTED_23_PRODUCTION_NOTEBOOKS: tuple[str, ...] = (
    "NB_00_ORCHES_SLV_TO_ENR.ipynb",
    "NB_00_ORCHES_SLV_TO_GLD.ipynb",
    "NB_ENR_POI_INFO.ipynb",
    "NB_ENR_POI_REVIEW.ipynb",
    "NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.ipynb",
    "NB_EXTRACT_CMS_CDC_BRZ_TO_SLV.ipynb",
    "NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.ipynb",
    "NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV.ipynb",
    "NB_GLD_SRV_POI_AMENITY.ipynb",
    "NB_GLD_SRV_POI_INFO.ipynb",
    "NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb",
    "NB_GLD_SRV_POI_MULTI_LANG.ipynb",
    "NB_GLD_SRV_POI_REVIEW.ipynb",
    "NB_GLD_SRV_PRODUCT_OFFER.ipynb",
    "NB_LIB_EXTRACT_RAWDATA.ipynb",
    "NB_LIB_TRANSFORM_SLV_GLD.ipynb",
    "NB_SLV_PN_HOTEL_RATE_OFFER.ipynb",
    "NB_SLV_PN_HOTEL_ROOM_OFFER.ipynb",
    "NB_SLV_PN_PRODUCT_SALE.ipynb",
    "NB_SLV_POI_AMENITY.ipynb",
    "NB_SLV_POI_ENTITY_NON_ENRICH.ipynb",
    "NB_SLV_POI_MEDIA_INFO.ipynb",
    "NB_SLV_REF_DICTIONARY_AMENITIES.ipynb",
)


def _code_cell_asts(nb_path: Path) -> tuple[list[str], list[str]]:
    doc = json.loads(nb_path.read_text(encoding="utf-8"))
    runs: list[str] = []
    asts: list[str] = []
    for cell in doc["cells"]:
        if cell["cell_type"] != "code":
            continue
        src = "".join(cell.get("source", []))
        stripped = src.strip()
        if not stripped:
            continue
        if stripped.startswith("%run "):
            runs.append(stripped)
            continue
        asts.append(ast.dump(ast.parse(src, filename=f"{nb_path.name}:{cell.get('id')}")))
    return runs, asts


def test_build_fabric_emits_all_25_valid_synapse_notebooks(tmp_path: Path) -> None:
    # ADR-0009
    built = build_all_fabric_notebooks(ROOT, out_dir=tmp_path)
    by_name = {p.name: p for p in built}
    assert len(built) >= 25
    assert {"NB_APPLY_CATALOG.ipynb", "NB_MIGRATE_RUNNER.ipynb", *EXPECTED_23_PRODUCTION_NOTEBOOKS}.issubset(by_name)

    for nb_path in built:
        doc = json.loads(nb_path.read_text(encoding="utf-8"))
        assert doc["nbformat"] == 4
        assert doc["metadata"]["kernelspec"]["name"] == "synapse_pyspark"
        cells = doc["cells"]
        if not nb_path.name.startswith("NB_LIB_"):
            assert any("parameters" in (c.get("metadata", {}).get("tags") or []) for c in cells), nb_path.name
        for cell in cells:
            if cell["cell_type"] != "code":
                continue
            src = "".join(cell["source"])
            if src.lstrip().startswith("%run "):
                continue
            ast.parse(src, filename=f"{nb_path.name}:{cell.get('id')}")


@pytest.mark.skipif(
    os.environ.get("VSVN_CHECK_LEGACY_PARITY") != "1",
    reason="Opt-in legacy snapshot parity check (ADR-0009: lakehouse/ is SSoT)",
)
def test_optional_legacy_notebooks_ast_parity(tmp_path: Path) -> None:
    built = build_all_fabric_notebooks(ROOT, out_dir=tmp_path)
    by_name = {p.name: p for p in built}
    for prod_name in EXPECTED_23_PRODUCTION_NOTEBOOKS:
        orig_runs, orig_asts = _code_cell_asts(ROOT / "notebooks" / prod_name)
        built_runs, built_asts = _code_cell_asts(by_name[prod_name])
        assert built_runs == orig_runs, f"%run drift in {prod_name}"
        assert built_asts == orig_asts, f"AST parity drift in {prod_name}"


def test_generated_docs_have_zero_drift() -> None:
    assert generate_or_check_docs(ROOT, check=True) == 0
    assert (ROOT / "knowledge" / "generated" / "DATA_MODEL.md").is_file()
    assert (ROOT / "knowledge" / "generated" / "CTRL_LINEAGE.md").is_file()
    assert (ROOT / "knowledge" / "generated" / "ADR_INDEX.md").is_file()


def test_scoped_onelake_lakehouse_metadata_and_env_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # INV-20
    for env_key in (
        "VSVN_FABRIC_WORKSPACE_ID",
        "VSVN_LH_CTRL_ID",
        "VSVN_LH_BRONZE_ID",
        "VSVN_LH_GOLD_ID",
        "VSVN_LH_SILVER_ID",
    ):
        monkeypatch.delenv(env_key, raising=False)

    built = build_all_fabric_notebooks(ROOT, out_dir=tmp_path)
    assert len(built) == 28
    assert "dependencies" not in FABRIC_METADATA

    with_lh: set[str] = set()
    for nb_path in built:
        doc = json.loads(nb_path.read_text(encoding="utf-8"))
        meta = doc["metadata"]
        if "dependencies" in meta:
            with_lh.add(nb_path.name)
            lh = meta["dependencies"]["lakehouse"]
            assert lh == {
                "default_lakehouse": DEFAULT_LH_CTRL_ID,
                "default_lakehouse_name": "lh_vv_ctrl",
                "default_lakehouse_workspace_id": DEFAULT_FABRIC_WORKSPACE_ID,
                "known_lakehouses": [
                    {"id": DEFAULT_LH_CTRL_ID},
                    {"id": DEFAULT_LH_BRONZE_ID},
                    {"id": DEFAULT_LH_GOLD_ID},
                    {"id": DEFAULT_LH_SILVER_ID},
                ],
            }
        else:
            assert meta == FABRIC_METADATA, f"Unscoped notebook metadata mutated: {nb_path.name}"

    assert with_lh == EXPECTED_18_TRANSFORM_LAKEHOUSE_NOTEBOOKS

    custom_ws = "11111111-2222-3333-4444-555555555555"
    custom_ctrl = "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE"
    monkeypatch.setenv("VSVN_FABRIC_WORKSPACE_ID", custom_ws)
    monkeypatch.setenv("VSVN_LH_CTRL_ID", custom_ctrl)
    out_override = tmp_path / "override"
    build_all_fabric_notebooks(ROOT, out_dir=out_override)
    orches_doc = json.loads((out_override / "NB_00_ORCHES_SLV_TO_GLD.ipynb").read_text(encoding="utf-8"))
    lh_ov = orches_doc["metadata"]["dependencies"]["lakehouse"]
    assert lh_ov["default_lakehouse_workspace_id"] == custom_ws
    assert lh_ov["default_lakehouse"] == custom_ctrl.lower()
    assert lh_ov["known_lakehouses"][0] == {"id": custom_ctrl.lower()}

    monkeypatch.setenv("VSVN_LH_GOLD_ID", "not-a-valid-guid")
    with pytest.raises(ValueError, match="Invalid GUID for VSVN_LH_GOLD_ID"):
        build_all_fabric_notebooks(ROOT, out_dir=tmp_path / "bad")


def test_orchestrator_registry_cell_embeds_15_isolated_factories_and_hashes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # INV-11, INV-12, INV-19
    built = {p.name: p for p in build_all_fabric_notebooks(ROOT, out_dir=tmp_path)}
    node_sources = discover_transform_node_sources(ROOT)
    assert len(node_sources) == 15
    expected_shas: dict[str, str] = {}
    for py_path in node_sources:
        raw = py_path.read_text(encoding="utf-8")
        tree = ast.parse(raw, filename=str(py_path))
        nb_name = next(
            str(stmt.value.value)
            for stmt in tree.body
            if isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
            and stmt.targets[0].id == "FABRIC_NOTEBOOK_NAME"
            and isinstance(stmt.value, ast.Constant)
        )
        expected_shas[nb_name] = compute_node_source_sha256(py_path)

    for orches_nb in ("NB_00_ORCHES_SLV_TO_ENR.ipynb", "NB_00_ORCHES_SLV_TO_GLD.ipynb"):
        doc = json.loads(built[orches_nb].read_text(encoding="utf-8"))
        reg_cells = [c for c in doc["cells"] if str(c.get("id", "")).endswith("_reg")]
        assert len(reg_cells) == 1
        reg_src = "".join(reg_cells[0]["source"])
        assert "spark.conf.set" not in reg_src
        assert "dictselftest" not in reg_src
        assert "notebookutils.notebook.exit" not in reg_src
        assert "run_node(" not in reg_src

        registered: dict[str, dict[str, object]] = {}

        def _fake_register(
            nb_name: str,
            factory: object,
            *,
            session_conf: dict | None = None,
            sha: str = "",
            _reg: dict[str, dict[str, object]] = registered,
        ) -> None:
            _reg[nb_name] = {"factory": factory, "session_conf": dict(session_conf or {}), "sha": sha}

        class _ColStub:
            def __getattr__(self, _name: str) -> _ColStub:
                return self

            def __call__(self, *_a: object, **_kw: object) -> _ColStub:
                return self

            def __invert__(self) -> _ColStub:
                return self

            def __and__(self, _other: object) -> _ColStub:
                return self

            def __or__(self, _other: object) -> _ColStub:
                return self

            def __eq__(self, _other: object) -> _ColStub:  # type: ignore[override]
                return self

            def __ne__(self, _other: object) -> _ColStub:  # type: ignore[override]
                return self

        class _FStub:
            def udf(self, fn: object, returnType: object = None) -> object:
                _ = returnType
                return fn

            def __getattr__(self, _name: str) -> object:
                return lambda *_a, **_kw: _ColStub()

        class _TStub:
            def __getattr__(self, _name: str) -> object:
                return lambda *_a, **_kw: None

        class _NodeSpecStub:
            def __init__(self, **kwargs: object) -> None:
                self.__dict__.update(kwargs)

        ns: dict[str, object] = {
            "register_node_spec": _fake_register,
            "NodeSpec": _NodeSpecStub,
            "NodeContext": object,
            "DataFrame": object,
            "Column": _ColStub,
            "Window": _ColStub(),
            "StorageLevel": type("SL", (), {"MEMORY_AND_DISK": "MEM_DISK"})(),
            "F": _FStub(),
            "T": _TStub(),
            "ConfigError": RuntimeError,
            "QualityGateError": RuntimeError,
            "OWNER_COL": "load_origin",
            "OVERRIDE_DELETED_AT_COL": "_ov_deleted_at",
            "OVERRIDE_KEEP_OWNER_COL": "_ov_keep_owner",
            "uuid_md5": lambda *_a: _ColStub(),
            "clean_str": lambda *_a: _ColStub(),
            "norm_text": lambda *_a: _ColStub(),
            "unaccent": lambda *_a: _ColStub(),
            "slugify": lambda *_a: _ColStub(),
            "epoch_to_ts": lambda *_a: _ColStub(),
            "json_scalar": lambda *_a: _ColStub(),
            "json_array_at": lambda *_a: _ColStub(),
            "json_sorted_array": lambda *_a: _ColStub(),
            "iso_utc_ts": lambda *_a: _ColStub(),
            "json_dumps": json.dumps,
            "table_exists": lambda *_a: False,
            "table_columns": lambda *_a: {},
            "apply_field_overrides": lambda df, *_a, **_kw: df,
        }
        fake_pyspark = types.ModuleType("pyspark")
        fake_pyspark.StorageLevel = ns["StorageLevel"]  # type: ignore[attr-defined]
        fake_pyspark_sql = types.ModuleType("pyspark.sql")
        fake_pyspark_sql.Window = _ColStub()  # type: ignore[attr-defined]
        fake_pyspark_sql.functions = _FStub()  # type: ignore[attr-defined]
        fake_pyspark_sql.types = _TStub()  # type: ignore[attr-defined]
        fake_pyspark.sql = fake_pyspark_sql  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "pyspark", fake_pyspark)
        monkeypatch.setitem(sys.modules, "pyspark.sql", fake_pyspark_sql)
        monkeypatch.setitem(sys.modules, "pyspark.sql.functions", fake_pyspark_sql.functions)
        monkeypatch.setitem(sys.modules, "pyspark.sql.types", fake_pyspark_sql.types)

        initial_keys = set(ns.keys()) | {"__builtins__"}
        exec(compile(reg_src, f"{orches_nb}:reg", "exec"), ns)  # noqa: S102
        leaked = set(ns.keys()) - initial_keys
        assert leaked == set(), f"Node symbols leaked to globals: {leaked}"
        assert set(registered.keys()) == set(expected_shas.keys())

        for nb_name, entry in registered.items():
            assert entry["sha"] == expected_shas[nb_name], nb_name
            if nb_name == "NB_GLD_SRV_PRODUCT_OFFER":
                assert entry["session_conf"] == {"spark.sql.legacy.timeParserPolicy": "LEGACY"}
            else:
                assert entry["session_conf"] == {}, nb_name
            spec_obj = entry["factory"]()  # type: ignore[operator]
            assert isinstance(spec_obj, _NodeSpecStub)
            assert callable(getattr(spec_obj, "build", None))
