from __future__ import annotations

import ast
import json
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

NODE_PARAM_CELL = (
    'p_exec_id = ""\n'
    'p_run_id = ""\n'
    'p_pl_name = ""\n'
    'p_trg_fq = ""\n'
    'p_pinned_json = ""\n'
    'p_mode = "RUN"\n'
    'p_force = "false"\n'
    'p_history_limit = "1000"\n'
)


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
        _code_cell("apply_manifest", f"CATALOG_MANIFEST = json.loads({manifest_json!r})\n"),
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


def _extract_module_constants(node_path: Path) -> dict[str, str]:
    tree = ast.parse(node_path.read_text(encoding="utf-8"), filename=str(node_path))
    found: dict[str, str] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            name = stmt.targets[0].id
            if name in {"NODE_NOTEBOOK_NAME", "NODE_LIBRARY", "NODE_TITLE"} and isinstance(stmt.value, ast.Constant):
                found[name] = str(stmt.value.value)
    return found


def compile_python_node_notebook(node_path: Path) -> tuple[str, dict[str, Any]]:
    meta = _extract_module_constants(node_path)
    nb_name = meta.get("NODE_NOTEBOOK_NAME") or f"NB_{node_path.stem.upper()}"
    lib_name = meta.get("NODE_LIBRARY") or "NB_LIB_TRANSFORM_SLV_GLD"
    title = meta.get("NODE_TITLE") or f"Generated node notebook `{nb_name}`."
    src = node_path.read_text(encoding="utf-8")
    spec_wire = (
        "import inspect\n"
        "_sig = inspect.signature(build_spec)\n"
        "_kwargs = {'f_mod': F, 'config_error_cls': ConfigError}\n"
        "if 'qg_error_cls' in _sig.parameters:\n"
        "    _kwargs['qg_error_cls'] = QualityGateError\n"
        "SPEC = build_spec(NodeSpec, **_kwargs)\n"
    )
    cells = [
        _md_cell(f"{node_path.stem}_md", f"# {nb_name}\n\n{title}"),
        _code_cell(f"{node_path.stem}_param", NODE_PARAM_CELL, parameters=True),
        _code_cell(f"{node_path.stem}_run", f"%run {lib_name}\n"),
        _code_cell(f"{node_path.stem}_body", src),
        _code_cell(f"{node_path.stem}_spec", spec_wire),
        _code_cell(
            f"{node_path.stem}_exec",
            "RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)\n",
        ),
        _code_cell(f"{node_path.stem}_exit", "notebookutils.notebook.exit(finish_node(RES))\n"),
    ]
    return nb_name, _notebook_doc(cells)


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

    nodes_root = repo_root / "lakehouse" / "nodes"
    if nodes_root.is_dir():
        for py_path in sorted(nodes_root.rglob("*.py")):
            if py_path.name.startswith("_"):
                continue
            nb_name, doc = compile_python_node_notebook(py_path)
            nb_path = dest / f"{nb_name}.ipynb"
            nb_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            written.append(nb_path)

    return written


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    paths = build_all_fabric_notebooks(repo_root)
    for p in paths:
        print(f"[BUILT] {p.relative_to(repo_root).as_posix()} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
