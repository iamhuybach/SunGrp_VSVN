from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import re
import sys
import textwrap
from pathlib import Path
from typing import Any

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog

DEFAULT_DIST_DIR = Path("dist/fabric/notebooks")
TRANSFORM_LIBRARY_NAME = "NB_LIB_TRANSFORM_SLV_GLD"

DEFAULT_FABRIC_WORKSPACE_ID = "68c81db2-fa14-4fee-91f3-a9f31b1ca2c8"
DEFAULT_LH_CTRL_ID = "87ec1ebb-2923-45f9-be4d-c6a03e92ef7f"
DEFAULT_LH_BRONZE_ID = "8edc9fa9-b71c-47eb-a511-c16cc4649d43"
DEFAULT_LH_GOLD_ID = "6d156edb-a910-4b47-9386-36d5568c1839"
DEFAULT_LH_SILVER_ID = "6eb207c4-03fc-466b-9b2f-e0a331454053"
GUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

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


def _require_guid(value: str, label: str) -> str:
    cleaned = str(value or "").strip()
    if not GUID_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid GUID for {label}: {value!r}")
    return cleaned.lower()


def build_transform_fabric_metadata() -> dict[str, Any]:
    # ADR-0009
    ws_id = _require_guid(
        os.environ.get("VSVN_FABRIC_WORKSPACE_ID", DEFAULT_FABRIC_WORKSPACE_ID),
        "VSVN_FABRIC_WORKSPACE_ID",
    )
    ctrl_id = _require_guid(os.environ.get("VSVN_LH_CTRL_ID", DEFAULT_LH_CTRL_ID), "VSVN_LH_CTRL_ID")
    bronze_id = _require_guid(os.environ.get("VSVN_LH_BRONZE_ID", DEFAULT_LH_BRONZE_ID), "VSVN_LH_BRONZE_ID")
    gold_id = _require_guid(os.environ.get("VSVN_LH_GOLD_ID", DEFAULT_LH_GOLD_ID), "VSVN_LH_GOLD_ID")
    silver_id = _require_guid(os.environ.get("VSVN_LH_SILVER_ID", DEFAULT_LH_SILVER_ID), "VSVN_LH_SILVER_ID")
    meta = copy.deepcopy(FABRIC_METADATA)
    meta["dependencies"] = {
        "lakehouse": {
            "default_lakehouse": ctrl_id,
            "default_lakehouse_name": "lh_vv_ctrl",
            "default_lakehouse_workspace_id": ws_id,
            "known_lakehouses": [
                {"id": ctrl_id},
                {"id": bronze_id},
                {"id": gold_id},
                {"id": silver_id},
            ],
        }
    }
    return meta


def compute_node_source_sha256(py_path: Path) -> str:
    normalized = py_path.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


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


def _notebook_doc(cells: list[dict[str, Any]], *, attach_transform_lakehouses: bool = False) -> dict[str, Any]:
    metadata = build_transform_fabric_metadata() if attach_transform_lakehouses else copy.deepcopy(FABRIC_METADATA)
    return {
        "cells": cells,
        "metadata": metadata,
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
    migration_sources: dict[str, str] = {}
    if mig_dir.is_dir():
        for mfile in sorted(mig_dir.glob("*.py")):
            if mfile.name.startswith("_"):
                continue
            migrations_index.append({"id": mfile.stem, "path": mfile.relative_to(repo_root).as_posix()})
            migration_sources[mfile.stem] = mfile.read_text(encoding="utf-8")
    sources_json = json.dumps(migration_sources, ensure_ascii=False)
    runner_driver = (
        "import importlib.util\n"
        "import inspect\n"
        "import json\n"
        "import re\n"
        "import sys\n"
        "import tempfile\n"
        "import types\n"
        "from pathlib import Path\n\n"
        "HISTORY_FQ = 'lh_vv_ctrl.dbo.ctrl_mng_migration_history'\n"
        "WATERMARK_FQ = 'lh_vv_ctrl.dbo.ctrl_mng_watermark'\n"
        "LOCK_LEASE_MINUTES = 90\n"
        "SAFE_TOKEN_RE = re.compile(r'^[A-Za-z0-9_.-]+$')\n\n"
        "def _q(val: str) -> str:\n"
        "    return \"'\" + str(val).replace(\"'\", \"''\") + \"'\"\n\n"
        "def _check_token(val: str, label: str) -> str:\n"
        "    if not isinstance(val, str) or not SAFE_TOKEN_RE.fullmatch(val):\n"
        "        raise MigrationError(f'Unsafe {label}: {val!r}')\n"
        "    return val\n\n"
        "def _as_dict(row):\n"
        "    if isinstance(row, dict):\n"
        "        return dict(row)\n"
        "    if hasattr(row, 'asDict'):\n"
        "        return dict(row.asDict(recursive=False))\n"
        "    if hasattr(row, '__fields__'):\n"
        "        return {k: row[i] for i, k in enumerate(row.__fields__)}\n"
        "    return dict(row)\n\n"
        "def _load_history() -> dict:\n"
        "    if not spark.catalog.tableExists(HISTORY_FQ):\n"
        "        raise MigrationError(f'Missing {HISTORY_FQ}; run NB_APPLY_CATALOG first.')\n"
        "    rows = spark.sql(\n"
        "        f'SELECT migration_id, checksum_sha256, status, exec_id, applied_at, duration_ms, summary_json '\n"
        "        f'FROM {HISTORY_FQ} ORDER BY applied_at ASC'\n"
        "    ).collect()\n"
        "    out = {}\n"
        "    for r in rows:\n"
        "        d = _as_dict(r)\n"
        "        out[str(d['migration_id'])] = d\n"
        "    return out\n\n"
        "def _record_history(rec: dict) -> None:\n"
        "    mid = _check_token(rec['migration_id'], 'migration_id')\n"
        "    chk = _check_token(rec['checksum_sha256'], 'checksum_sha256')\n"
        "    st = _check_token(rec['status'], 'status')\n"
        "    eid = _check_token(rec['exec_id'], 'exec_id')\n"
        "    dur = int(rec.get('duration_ms') or 0)\n"
        "    summary_sql = _q(rec.get('summary_json') or '{}')\n"
        "    spark.sql(\n"
        "        f'MERGE INTO {HISTORY_FQ} AS t '\n"
        "        f'USING (SELECT {_q(mid)} AS migration_id, {_q(chk)} AS checksum_sha256, '\n"
        "        f'{_q(st)} AS status, {_q(eid)} AS exec_id, current_timestamp() AS applied_at, '\n"
        "        f'CAST({dur} AS BIGINT) AS duration_ms, {summary_sql} AS summary_json) AS s '\n"
        "        f'ON t.migration_id = s.migration_id '\n"
        "        f'WHEN MATCHED THEN UPDATE SET '\n"
        "        f't.checksum_sha256 = s.checksum_sha256, t.status = s.status, t.exec_id = s.exec_id, '\n"
        "        f't.applied_at = s.applied_at, t.duration_ms = s.duration_ms, t.summary_json = s.summary_json '\n"
        "        f'WHEN NOT MATCHED THEN INSERT (migration_id, checksum_sha256, status, exec_id, applied_at, duration_ms, summary_json) '\n"
        "        f'VALUES (s.migration_id, s.checksum_sha256, s.status, s.exec_id, s.applied_at, s.duration_ms, s.summary_json)'\n"
        "    )\n\n"
        "def _verify_lock_owner(lock_id: str, exec_id: str) -> None:\n"
        "    rows = spark.sql(\n"
        "        f'SELECT lock_exec_id FROM {WATERMARK_FQ} WHERE watermark_id = {_q(lock_id)}'\n"
        "    ).collect()\n"
        "    if len(rows) != 1 or _as_dict(rows[0]).get('lock_exec_id') != exec_id:\n"
        "        raise MigrationError(f'Lock ownership lost or unavailable for {lock_id!r} (exec_id={exec_id!r})')\n\n"
        "def _make_lock(lock_id: str, exec_id: str) -> LockGuard:\n"
        "    lid = _check_token(lock_id, 'lock_id')\n"
        "    eid = _check_token(exec_id, 'exec_id')\n"
        "    def _acquire(_l: str, _e: str) -> None:\n"
        "        exists = spark.sql(f'SELECT watermark_id FROM {WATERMARK_FQ} WHERE watermark_id = {_q(lid)}').collect()\n"
        "        if len(exists) != 1:\n"
        "            raise MigrationError(f'Expected 1 watermark lock row for {lid!r}, found {len(exists)}')\n"
        "        spark.sql(\n"
        "            f'UPDATE {WATERMARK_FQ} '\n"
        "            f'SET lock_exec_id = {_q(eid)}, lock_at = current_timestamp(), updated_at = current_timestamp() '\n"
        "            f'WHERE watermark_id = {_q(lid)} '\n"
        "            f'AND (lock_exec_id IS NULL OR lock_at IS NULL OR lock_at < current_timestamp() - INTERVAL {LOCK_LEASE_MINUTES} MINUTES)'\n"
        "        )\n"
        "        _verify_lock_owner(lid, eid)\n"
        "    def _refresh(_l: str, _e: str) -> None:\n"
        "        spark.sql(\n"
        "            f'UPDATE {WATERMARK_FQ} SET lock_at = current_timestamp(), updated_at = current_timestamp() '\n"
        "            f'WHERE watermark_id = {_q(lid)} AND lock_exec_id = {_q(eid)}'\n"
        "        )\n"
        "        _verify_lock_owner(lid, eid)\n"
        "    def _release(_l: str, _e: str) -> None:\n"
        "        spark.sql(\n"
        "            f'UPDATE {WATERMARK_FQ} SET lock_exec_id = NULL, lock_at = NULL, updated_at = current_timestamp() '\n"
        "            f'WHERE watermark_id = {_q(lid)} AND lock_exec_id = {_q(eid)}'\n"
        "        )\n"
        "    return LockGuard(_acquire, _refresh, _release, lid, eid)\n\n"
        "def _install_kit_shim() -> None:\n"
        "    if 'lakehouse.vsvn_core.migrations.kit' in sys.modules:\n"
        "        return\n"
        "    for pkg_name in ('lakehouse', 'lakehouse.vsvn_core', 'lakehouse.vsvn_core.migrations'):\n"
        "        if pkg_name not in sys.modules:\n"
        "            pkg = types.ModuleType(pkg_name)\n"
        "            pkg.__path__ = []\n"
        "            sys.modules[pkg_name] = pkg\n"
        "    kit_mod = types.ModuleType('lakehouse.vsvn_core.migrations.kit')\n"
        "    for sym in ('MigrationError', 'MigrationSpec', 'LockGuard', 'MigrationRunner', 'compute_checksum', 'compute_schema_hash'):\n"
        "        setattr(kit_mod, sym, globals()[sym])\n"
        "    sys.modules['lakehouse.vsvn_core.migrations.kit'] = kit_mod\n\n"
        "def _load_spec(mig_id: str, work_dir: Path) -> MigrationSpec:\n"
        "    _install_kit_shim()\n"
        "    src_text = MIGRATION_SOURCES[mig_id]\n"
        "    mig_file = work_dir / f'{mig_id}.py'\n"
        "    mig_file.write_text(src_text, encoding='utf-8')\n"
        "    mod_spec = importlib.util.spec_from_file_location(f'_vsvn_mig_{mig_id}', mig_file)\n"
        "    mod = importlib.util.module_from_spec(mod_spec)\n"
        "    mod_spec.loader.exec_module(mod)\n"
        "    builder = getattr(mod, 'build_migration', None)\n"
        "    if builder is None:\n"
        "        raise MigrationError(f'Migration {mig_id!r} missing build_migration()')\n"
        "    params = list(inspect.signature(builder).parameters.values())\n"
        "    return builder(work_dir) if params else builder()\n\n"
        "APPLY_CHANGES = str(p_apply).strip().lower() == 'true'\n"
        "TARGET_MIGRATION = str(p_migration_id).strip()\n"
        "if not TARGET_MIGRATION:\n"
        "    summary = {\n"
        "        'apply': APPLY_CHANGES,\n"
        "        'target_migration': TARGET_MIGRATION,\n"
        "        'registered_migrations': REGISTERED_MIGRATIONS,\n"
        "    }\n"
        "else:\n"
        "    if TARGET_MIGRATION not in MIGRATION_SOURCES:\n"
        "        raise MigrationError(f'Unknown migration_id: {TARGET_MIGRATION!r}')\n"
        "    with tempfile.TemporaryDirectory(prefix='vsvn_mig_') as _tmp:\n"
        "        spec = _load_spec(TARGET_MIGRATION, Path(_tmp))\n"
        "        runner = MigrationRunner(\n"
        "            load_history_fn=_load_history,\n"
        "            record_history_fn=_record_history,\n"
        "            lock_factory=_make_lock,\n"
        "        )\n"
        "        summary = runner.run(spark, spec, apply=APPLY_CHANGES)\n"
        "print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))\n"
        "notebookutils.notebook.exit(json.dumps(summary, ensure_ascii=False, default=str))\n"
    )
    cells = [
        _md_cell(
            "mig_md",
            "# NB_MIGRATE_RUNNER (Generated)\n\n"
            "Immutable versioned migration runner backed by `lakehouse/vsvn_core/migrations/kit.py`.",
        ),
        _code_cell("mig_param", 'p_migration_id = ""\np_apply = "false"\n', parameters=True),
        _code_cell("mig_kit", kit_src),
        _code_cell(
            "mig_registry",
            f"import json\n\n"
            f"REGISTERED_MIGRATIONS = {json.dumps(migrations_index, indent=2)}\n"
            f"MIGRATION_SOURCES = json.loads({sources_json!r})\n",
        ),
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


def _parse_percent_sections(raw: str, py_path: Path) -> list[tuple[str, str, list[str]]]:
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
    return sections


def _is_spark_conf_set_call(expr: ast.AST) -> bool:
    if not isinstance(expr, ast.Call) or not isinstance(expr.func, ast.Attribute):
        return False
    if expr.func.attr != "set":
        return False
    conf_attr = expr.func.value
    return (
        isinstance(conf_attr, ast.Attribute)
        and conf_attr.attr == "conf"
        and isinstance(conf_attr.value, ast.Name)
        and conf_attr.value.id == "spark"
    )


def _assigns_top_level_spec(tree: ast.Module) -> bool:
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name) and target.id == "SPEC":
                    return True
    return False


def _sanitize_factory_cell_body(body: str, filename: str, session_conf: dict[str, str]) -> str:
    tree = ast.parse(body, filename=filename)
    lines = body.splitlines(keepends=True)
    remove_spans: list[tuple[int, int]] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            remove_spans.append((stmt.lineno, stmt.end_lineno or stmt.lineno))
            continue
        if isinstance(stmt, ast.Expr) and _is_spark_conf_set_call(stmt.value):
            call = stmt.value
            if (
                not isinstance(call, ast.Call)
                or len(call.args) != 2
                or call.keywords
                or not all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in call.args)
            ):
                raise ValueError(f"{filename}:{stmt.lineno}: non-literal top-level spark.conf.set in node cell")
            key_arg, val_arg = call.args
            assert isinstance(key_arg, ast.Constant) and isinstance(val_arg, ast.Constant)
            session_conf[str(key_arg.value)] = str(val_arg.value)
            remove_spans.append((stmt.lineno, stmt.end_lineno or stmt.lineno))
    for start_ln, end_ln in reversed(remove_spans):
        lines[start_ln - 1 : end_ln] = ["pass\n"]
    sanitized = "".join(lines)
    sanitized_tree = ast.parse(sanitized, filename=filename)
    for node in ast.walk(sanitized_tree):
        if _is_spark_conf_set_call(node):
            lineno = getattr(node, "lineno", 0)
            raise ValueError(f"{filename}:{lineno}: nested spark.conf.set prohibited inside node factory")
    return sanitized


def discover_transform_node_sources(repo_root: Path) -> list[Path]:
    nodes_root = repo_root / "lakehouse" / "nodes"
    found: list[Path] = []
    if not nodes_root.is_dir():
        return found
    for p in sorted(nodes_root.rglob("*.py")):
        if p.name.startswith("_"):
            continue
        raw = p.read_text(encoding="utf-8")
        meta = _extract_header_constants(raw, str(p))
        nb_kind = meta.get("FABRIC_NOTEBOOK_KIND") or "node"
        run_lib = meta.get("FABRIC_RUN_LIBRARY") or ""
        if nb_kind == "node" and run_lib == TRANSFORM_LIBRARY_NAME:
            found.append(p)
    return found


def _build_orchestrator_registry_cell(repo_root: Path) -> str:
    # ADR-0009
    chunks: list[str] = ["def _register_transform_node_specs():\n"]
    node_paths = discover_transform_node_sources(repo_root)
    for idx, node_path in enumerate(node_paths):
        raw = node_path.read_text(encoding="utf-8")
        meta = _extract_header_constants(raw, str(node_path))
        node_nb_name = meta.get("FABRIC_NOTEBOOK_NAME") or f"NB_{node_path.stem.upper()}"
        sha = compute_node_source_sha256(node_path)
        sections = _parse_percent_sections(raw, node_path)
        session_conf: dict[str, str] = {}
        body_parts: list[str] = []
        found_spec = False
        for sec_kind, sec_id, buf in sections:
            if sec_kind == "parameters":
                continue
            cell_src = "".join(buf).strip() + "\n"
            cell_tree = ast.parse(cell_src, filename=f"{node_path}:{sec_id}")
            sanitized = _sanitize_factory_cell_body(cell_src, f"{node_path}:{sec_id}", session_conf)
            body_parts.append(sanitized)
            if _assigns_top_level_spec(cell_tree):
                found_spec = True
                break
        if not found_spec:
            raise ValueError(f"{node_path}: no cell assigning top-level SPEC found")
        fn_name = f"_factory_{idx}_{node_path.stem}"
        combined = "\n".join(body_parts)
        chunks.append(f"    def {fn_name}():\n")
        chunks.append(textwrap.indent(combined, "        "))
        if not chunks[-1].endswith("\n"):
            chunks.append("\n")
        chunks.append("        return SPEC\n\n")
        chunks.append(
            f"    register_node_spec({node_nb_name!r}, {fn_name}, session_conf={session_conf!r}, sha={sha!r})\n\n"
        )
    if not node_paths:
        chunks.append("    return None\n")
    chunks.append("_register_transform_node_specs()\ndel _register_transform_node_specs\n")
    cell_code = "".join(chunks)
    ast.parse(cell_code, filename="<orchestrator_registry_cell>")
    return cell_code


def _infer_repo_root_from_source(py_path: Path) -> Path | None:
    resolved = py_path.resolve()
    for parent in resolved.parents:
        if (parent / "lakehouse").is_dir() and (parent / "tools").is_dir():
            return parent
    return None


def compile_percent_python_notebook(
    py_path: Path,
    *,
    repo_root: Path | None = None,
) -> tuple[str, dict[str, Any]]:
    raw = py_path.read_text(encoding="utf-8")
    meta = _extract_header_constants(raw, str(py_path))
    nb_name = meta.get("FABRIC_NOTEBOOK_NAME") or f"NB_{py_path.stem.upper()}"
    nb_kind = meta.get("FABRIC_NOTEBOOK_KIND") or "node"
    run_lib = meta.get("FABRIC_RUN_LIBRARY") or ""
    sections = _parse_percent_sections(raw, py_path)

    inferred_root = repo_root or _infer_repo_root_from_source(py_path)
    reg_cell_src = ""
    if nb_kind == "orchestrator" and run_lib == TRANSFORM_LIBRARY_NAME and inferred_root is not None:
        reg_cell_src = _build_orchestrator_registry_cell(inferred_root)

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
            if reg_cell_src:
                cells.append(_code_cell(f"{py_path.stem}_reg", reg_cell_src))
            run_inserted = True
    if run_lib and not run_inserted:
        cells.insert(1, _code_cell(f"{py_path.stem}_run", f"%run {run_lib}\n"))
        if reg_cell_src:
            cells.insert(2, _code_cell(f"{py_path.stem}_reg", reg_cell_src))

    attach_lh = nb_name == TRANSFORM_LIBRARY_NAME or run_lib == TRANSFORM_LIBRARY_NAME
    return nb_name, _notebook_doc(cells, attach_transform_lakehouses=attach_lh)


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
        nb_name, doc = compile_percent_python_notebook(py_path, repo_root=repo_root)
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
