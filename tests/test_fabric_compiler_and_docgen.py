from __future__ import annotations

import ast
import json
import os
from pathlib import Path

import pytest

from tools.build_fabric import build_all_fabric_notebooks
from tools.gen_docs import generate_or_check_docs

ROOT = Path(__file__).resolve().parents[1]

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
