from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog

DEFAULT_DIST_DIR = Path("dist/fabric/notebooks")

FABRIC_METADATA: dict[str, Any] = {
    "kernelspec": {"display_name": "synapse_pyspark", "name": "synapse_pyspark"},
    "language_info": {"name": "python"},
    "microsoft": {"language": "python", "language_group": "synapse_pyspark"},
    "nteract": {"version": "nteract-front-end@1.0.0"},
    "spark_compute": {
        "compute_id": "/trident/default",
        "session_options": {"conf": {"spark.synapse.nbs.session.timeout": "1200000"}},
    },
}

CELL_MARKER_RE = re.compile(r"^#\s*%%\s+(parameters|cell)\s+id=([A-Za-z0-9_-]+)\s*$")


def _to_source_lines(text: str) -> list[str]:
    if not text:
        return []
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    return lines


def _md_cell(cell_id: str, text: str) -> dict[str, Any]:
    return {"cell_type": "markdown", "id": cell_id, "metadata": {}, "source": _to_source_lines(text)}


def _code_cell(cell_id: str, text: str, *, parameters: bool = False) -> dict[str, Any]:
    meta: dict[str, Any] = {"microsoft": {"language": "python", "language_group": "synapse_pyspark"}}
    if parameters:
        meta["tags"] = ["parameters"]
    return {
        "cell_type": "code",
        "id": cell_id,
        "metadata": meta,
        "execution_count": None,
        "outputs": [],
        "source": _to_source_lines(text),
    }


def _notebook_doc(cells: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "cells": cells,
        "metadata": FABRIC_METADATA,
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def compile_apply_catalog_notebook(repo_root: Path) -> dict[str, Any]:
    manifest = load_catalog(repo_root).to_dict()
    reconciler_src = (
        repo_root / "lakehouse" / "vsvn_core" / "catalog_apply" / "reconciler.py"
    ).read_text(encoding="utf-8")
    manifest_json = json.dumps(manifest, ensure_ascii=False, indent=2)
    apply_driver = (
        "import json\n"
        "from pyspark.sql import functions as F\n\n"
        "APPLY_CHANGES = str(p_apply).strip().lower() == 'true'\n"
        "existing_tables = {}\n"
        "for spec in CATALOG_MANIFEST['tables']:\n"
        "    fq = spec['fq']\n"
        "    if spark.catalog.tableExists(fq):\n"
        "        existing_tables[fq] = {f.name: f.dataType.simpleString() for f in spark.table(fq).schema.fields}\n"
        "    else:\n"
        "        existing_tables[fq] = None\n\n"
        "actions = plan_catalog_apply(CATALOG_MANIFEST, existing_tables)\n"
        "applied = []\n"
        "if APPLY_CHANGES:\n"
        "    spark.sql('CREATE SCHEMA IF NOT EXISTS lh_vv_gold.enr')\n"
        "    for act in actions:\n"
        "        for stmt in act.statements:\n"
        "            spark.sql(stmt)\n"
        "        applied.append({'fq': act.fq, 'action': act.action, 'added': list(act.added_columns)})\n\n"
        "summary = {\n"
        "    'apply': APPLY_CHANGES,\n"
        "    'tables_total': len(actions),\n"
        "    'planned': [{'fq': a.fq, 'action': a.action, 'added': list(a.added_columns), 'warnings': list(a.warnings)} for a in actions],\n"
        "    'applied_count': len(applied),\n"
        "}\n"
        "print(json.dumps(summary, indent=2, ensure_ascii=False))\n"
        "notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))\n"
    )
    cells = [
        _md_cell(
            "apply_md",
            "# NB_APPLY_CATALOG (Generated)\n\n"
            "Idempotent declarative schema reconciler compiled from `catalog/`. Default `p_apply = 'false'` (dry-run).",
        ),
        _code_cell("apply_param", 'p_apply = "false"\n', parameters=True),
        _code_cell("apply_reconciler", reconciler_src),
        _code_cell("apply_manifest", f"import json\n\nCATALOG_MANIFEST = json.loads({manifest_json!r})\n"),
        _code_cell("apply_exec", apply_driver),
    ]
    return _notebook_doc(cells)


def compile_migrate_runner_notebook(repo_root: Path) -> dict[str, Any]:
    kit_src = (repo_root / "lakehouse" / "vsvn_core" / "migrations" / "kit.py").read_text(encoding="utf-8")
    mig_dir = repo_root / "lakehouse" / "migrations"
    migrations_index: list[dict[str, str]] = []
    if mig_dir.is_dir():
        for mfile in sorted(mig_dir.glob("*.py")):
            if mfile.name.startswith("_"):
                continue
            migrations_index.append({"id": mfile.stem, "path": mfile.relative_to(repo_root).as_posix()})
    runner_driver = (
        "import json\n\n"
        "APPLY_CHANGES = str(p_apply).strip().lower() == 'true'\n"
        "TARGET_MIGRATION = str(p_migration_id).strip()\n"
        "summary = {\n"
        "    'apply': APPLY_CHANGES,\n"
        "    'target_migration': TARGET_MIGRATION,\n"
        "    'registered_migrations': REGISTERED_MIGRATIONS,\n"
        "}\n"
        "print(json.dumps(summary, indent=2, ensure_ascii=False))\n"
        "notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False))\n"
    )
    cells = [
        _md_cell(
            "mig_md",
            "# NB_MIGRATE_RUNNER (Generated)\n\n"
            "Immutable versioned migration runner backed by `lakehouse/vsvn_core/migrations/kit.py`.",
        ),
        _code_cell("mig_param", 'p_migration_id = ""\np_apply = "false"\n', parameters=True),
        _code_cell("mig_kit", kit_src),
        _code_cell("mig_registry", f"REGISTERED_MIGRATIONS = {json.dumps(migrations_index, indent=2)}\n"),
        _code_cell("mig_exec", runner_driver),
    ]
    return _notebook_doc(cells)


def _extract_header_constants(src: str, filename: str) -> dict[str, str]:
    tree = ast.parse(src, filename=filename)
    found: dict[str, str] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            name = stmt.targets[0].id
            if name in {"FABRIC_NOTEBOOK_NAME", "FABRIC_NOTEBOOK_KIND", "FABRIC_RUN_LIBRARY"} and isinstance(
                stmt.value, ast.Constant
            ):
                found[name] = str(stmt.value.value)
    return found


def compile_percent_python_notebook(py_path: Path) -> tuple[str, dict[str, Any]]:
    raw = py_path.read_text(encoding="utf-8")
    meta = _extract_header_constants(raw, str(py_path))
    nb_name = meta.get("FABRIC_NOTEBOOK_NAME") or f"NB_{py_path.stem.upper()}"
    nb_kind = meta.get("FABRIC_NOTEBOOK_KIND") or "node"
    run_lib = meta.get("FABRIC_RUN_LIBRARY") or ""

    sections: list[tuple[str, str, list[str]]] = []
    cur_kind = ""
    cur_id = ""
    cur_buf: list[str] = []
    for line in raw.splitlines(keepends=True):
        m = CELL_MARKER_RE.match(line.strip())
        if m:
            if cur_id:
                sections.append((cur_kind, cur_id, cur_buf))
            cur_kind = m.group(1)
            cur_id = m.group(2)
            cur_buf = []
        elif cur_id:
            cur_buf.append(line)
    if cur_id:
        sections.append((cur_kind, cur_id, cur_buf))

    if not sections:
        raise ValueError(f"{py_path}: no `# %%` cell sections found")

    cells: list[dict[str, Any]] = [
        _md_cell(f"{py_path.stem}_md", f"# {nb_name}\n\nCompiled from `{py_path.name}` ({nb_kind}).")
    ]
    run_inserted = False
    for sec_kind, sec_id, buf in sections:
        body = "".join(buf).strip() + "\n"
        is_param = sec_kind == "parameters"
        cells.append(_code_cell(sec_id, body, parameters=is_param))
        if is_param and run_lib and not run_inserted:
            cells.append(_code_cell(f"{py_path.stem}_run", f"%run {run_lib}\n"))
            run_inserted = True
    if run_lib and not run_inserted:
        cells.insert(1, _code_cell(f"{py_path.stem}_run", f"%run {run_lib}\n"))

    return nb_name, _notebook_doc(cells)


def discover_percent_python_sources(repo_root: Path) -> list[Path]:
    sources: list[Path] = []
    for rel in (
        "lakehouse/vsvn_core/extract/rawdata_lib.py",
        "lakehouse/vsvn_core/transform/slv_gld_lib.py",
    ):
        p = repo_root / rel
        if p.is_file():
            sources.append(p)
    nodes_root = repo_root / "lakehouse" / "nodes"
    if nodes_root.is_dir():
        for p in sorted(nodes_root.rglob("*.py")):
            if not p.name.startswith("_"):
                sources.append(p)
    return sources


def build_all_fabric_notebooks(repo_root: Path, *, out_dir: Path | None = None) -> list[Path]:
    dest = (out_dir or (repo_root / DEFAULT_DIST_DIR)).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    apply_nb = compile_apply_catalog_notebook(repo_root)
    apply_path = dest / "NB_APPLY_CATALOG.ipynb"
    apply_path.write_text(json.dumps(apply_nb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(apply_path)

    mig_nb = compile_migrate_runner_notebook(repo_root)
    mig_path = dest / "NB_MIGRATE_RUNNER.ipynb"
    mig_path.write_text(json.dumps(mig_nb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(mig_path)

    for py_path in discover_percent_python_sources(repo_root):
        nb_name, doc = compile_percent_python_notebook(py_path)
        nb_path = dest / f"{nb_name}.ipynb"
        nb_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(nb_path)

    return written


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    paths = build_all_fabric_notebooks(repo_root)
    for p in paths:
        print(f"[BUILT] {p.relative_to(repo_root).as_posix()} ({p.stat().st_size} bytes)")
    print(f"Total Fabric notebooks compiled: {len(paths)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
