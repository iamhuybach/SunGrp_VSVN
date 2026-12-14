from __future__ import annotations

import ast
import json
from pathlib import Path

from tools.build_fabric import build_all_fabric_notebooks
from tools.gen_docs import generate_or_check_docs

ROOT = Path(__file__).resolve().parents[1]


def test_build_fabric_emits_valid_synapse_notebooks_and_ast(tmp_path: Path) -> None:
    built = build_all_fabric_notebooks(ROOT, out_dir=tmp_path)
    names = {p.name for p in built}
    assert {
        "NB_APPLY_CATALOG.ipynb",
        "NB_MIGRATE_RUNNER.ipynb",
        "NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb",
        "NB_GLD_SRV_POI_REVIEW.ipynb",
    }.issubset(names)

    for nb_path in built:
        doc = json.loads(nb_path.read_text(encoding="utf-8"))
        assert doc["nbformat"] == 4
        assert doc["metadata"]["kernelspec"]["name"] == "synapse_pyspark"
        cells = doc["cells"]
        assert any("parameters" in (c.get("metadata", {}).get("tags") or []) for c in cells)
        for cell in cells:
            if cell["cell_type"] != "code":
                continue
            src = "".join(cell["source"])
            if src.lstrip().startswith("%run "):
                continue
            ast.parse(src, filename=f"{nb_path.name}:{cell.get('id')}")


def test_generated_docs_have_zero_drift() -> None:
    assert generate_or_check_docs(ROOT, check=True) == 0
    assert (ROOT / "knowledge" / "generated" / "DATA_MODEL.md").is_file()
    assert (ROOT / "knowledge" / "generated" / "CTRL_LINEAGE.md").is_file()
    assert (ROOT / "knowledge" / "generated" / "ADR_INDEX.md").is_file()
