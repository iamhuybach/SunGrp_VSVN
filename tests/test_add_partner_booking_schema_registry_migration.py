from __future__ import annotations

import ast
import importlib.util
from pathlib import Path
from typing import Any

import pytest

from tools.build_fabric import compile_migrate_runner_notebook

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_PATH = ROOT / "lakehouse" / "migrations" / "20261228_01_add_partner_booking_schema_registry.py"


def _load_mod() -> Any:
    spec = importlib.util.spec_from_file_location("mig_partner_booking_registry", MIGRATION_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_row(
    trg_column: str,
    column_order: int | None,
    *,
    src_schema: str = "lh_vv_bronze.dbo",
    src_tbl: str = "partner_raw_data",
    src_object_schema: str = "public",
    src_object: str = "business_services",
    json_path: str | None = None,
    data_type: str = "string",
    convert_arg: str | None = None,
    convert_rule: str = "NONE",
    is_key: bool = False,
    key_order: int | None = None,
    is_toast: bool = False,
    is_active: bool = True,
    description: str = "",
) -> dict[str, Any]:
    return {
        "src_schema": src_schema,
        "src_tbl": src_tbl,
        "src_object_schema": src_object_schema,
        "src_object": src_object,
        "trg_schema": "lh_vv_silver.dbo",
        "trg_tbl": "slv_pn_business_services",
        "trg_column": trg_column,
        "json_path": json_path or trg_column,
        "data_type": data_type,
        "convert_arg": convert_arg,
        "convert_rule": convert_rule,
        "is_key": is_key,
        "key_order": key_order,
        "is_toast": is_toast,
        "column_order": column_order,
        "is_active": is_active,
        "description": description,
    }


class _FakeResult:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def collect(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._rows]


class _FakeSpark:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = [dict(r) for r in rows]
        self.executed_sql: list[str] = []

    def sql(self, query: str) -> _FakeResult:
        self.executed_sql.append(query)
        upper = query.strip().upper()
        if upper.startswith("SELECT"):
            return _FakeResult(self.rows)
        if upper.startswith("MERGE INTO"):
            assert "WHEN MATCHED" not in upper
            assert "DELETE" not in upper
            assert "UPDATE" not in upper
            existing_keys = {(r["trg_schema"], r["trg_tbl"], r["trg_column"]) for r in self.rows}
            mod = _load_mod()
            start = query.index("FROM VALUES")
            end = query.index("AS v(")
            for line in query[start:end].splitlines():
                stripped = line.strip().rstrip(",")
                if not stripped.startswith("("):
                    continue
                for trg_col, json_path, data_type, convert_rule, is_toast, desc in mod.NEW_BOOKING_COLUMNS:
                    if f"'{trg_col}'" in stripped:
                        key = (mod.TRG_SCHEMA, mod.TRG_TBL, trg_col)
                        if key not in existing_keys:
                            parts = stripped.strip("()").split(",")
                            col_order = int(parts[-3].strip())
                            self.rows.append(
                                _make_row(
                                    trg_col,
                                    col_order,
                                    json_path=json_path,
                                    data_type=data_type,
                                    convert_rule=convert_rule,
                                    is_toast=is_toast,
                                    description=desc,
                                )
                            )
                            existing_keys.add(key)
                        break
            return _FakeResult([])
        raise AssertionError(f"Unexpected SQL: {query}")


def test_migration_imports_without_pyspark_and_is_registered() -> None:
    src = MIGRATION_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(MIGRATION_PATH))
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("pyspark")
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("pyspark")

    mod = _load_mod()
    assert mod.MIGRATION_ID == "20261228_01_add_partner_booking_schema_registry"
    assert mod.LOCK_ID == "wm_transform_partner_raw_data"
    assert [c[0] for c in mod.NEW_BOOKING_COLUMNS] == ["booking_status", "booking_method", "booking_url"]
    assert {c[0]: c[4] for c in mod.NEW_BOOKING_COLUMNS} == {
        "booking_status": False,
        "booking_method": False,
        "booking_url": True,
    }

    nb = compile_migrate_runner_notebook(ROOT)
    reg_cell = "".join(next(c["source"] for c in nb["cells"] if c["id"] == "mig_registry"))
    assert mod.MIGRATION_ID in reg_cell


def test_merge_sql_is_insert_only_and_rejects_unsafe_identifiers() -> None:
    mod = _load_mod()
    cols = [
        ("booking_status", "booking_status", "string", "NONE", False, "Partner booking status", 29),
        ("booking_method", "booking_method", "string", "NONE", False, "Partner booking method", 30),
        ("booking_url", "booking_url", "string", "NONE", True, "Partner booking URL", 31),
    ]
    sql = mod.build_schema_registry_merge_sql(
        "lh_vv_bronze.dbo",
        "partner_raw_data",
        "public",
        "business_services",
        cols,
    )
    assert "MERGE INTO lh_vv_ctrl.dbo.ctrl_cfg_schema_registry AS t" in sql
    assert "ON t.trg_schema = s.trg_schema" in sql
    assert "AND t.trg_tbl = s.trg_tbl" in sql
    assert "AND t.trg_column = s.trg_column" in sql
    assert "WHEN NOT MATCHED THEN INSERT" in sql
    assert "WHEN MATCHED" not in sql
    assert "UPDATE " not in sql
    assert "DELETE " not in sql
    assert "'booking_status', 'booking_status', 'string', CAST(NULL AS STRING), 'NONE', false, CAST(NULL AS INT), false, 29, true" in sql
    assert "'booking_method', 'booking_method', 'string', CAST(NULL AS STRING), 'NONE', false, CAST(NULL AS INT), false, 30, true" in sql
    assert "'booking_url', 'booking_url', 'string', CAST(NULL AS STRING), 'NONE', false, CAST(NULL AS INT), true, 31, true" in sql

    with pytest.raises(ValueError, match="Unsafe"):
        mod.build_schema_registry_merge_sql(
            "lh_vv_bronze.dbo; DROP TABLE x",
            "partner_raw_data",
            "public",
            "business_services",
            cols,
        )


def test_plan_apply_verify_idempotency_and_partial_rerun() -> None:
    mod = _load_mod()
    siblings = [_make_row("id", 1, is_key=True, key_order=1), _make_row("name", 2)]
    spark = _FakeSpark(siblings)
    spec = mod.build_migration(ROOT)

    plan = spec.plan_fn(spark)
    assert plan["blocking_errors"] == []
    assert plan["planned_inserts"] == ["booking_status", "booking_method", "booking_url"]
    assert plan["planned_column_orders"] == {"booking_status": 3, "booking_method": 4, "booking_url": 5}

    res1 = spec.apply_fn(spark)
    assert res1["status"] == "INSERTED"
    assert res1["inserted_columns"] == ["booking_status", "booking_method", "booking_url"]
    assert spec.verify_fn(spark) == []
    assert len(spark.rows) == 5

    res2 = spec.apply_fn(spark)
    assert res2["status"] == "NOOP"
    assert res2["inserted_columns"] == []
    assert spec.verify_fn(spark) == []
    assert len(spark.rows) == 5

    partial_spark = _FakeSpark(
        siblings + [_make_row("booking_status", 29, is_toast=False)]
    )
    partial_spec = mod.build_migration(ROOT)
    p_plan = partial_spec.plan_fn(partial_spark)
    assert p_plan["blocking_errors"] == []
    assert p_plan["existing_matching"] == ["booking_status"]
    assert p_plan["planned_inserts"] == ["booking_method", "booking_url"]
    assert p_plan["planned_column_orders"] == {"booking_method": 30, "booking_url": 31}
    partial_spec.apply_fn(partial_spark)
    assert partial_spec.verify_fn(partial_spark) == []


def test_plan_blocks_on_invalid_or_conflicting_registry_states() -> None:
    mod = _load_mod()
    spec = mod.build_migration(ROOT)

    empty_plan = spec.plan_fn(_FakeSpark([]))
    assert any("no active sibling rows" in err for err in empty_plan["blocking_errors"])
    with pytest.raises(RuntimeError, match="blocking errors"):
        spec.apply_fn(_FakeSpark([]))

    multi_src = [
        _make_row("id", 1, src_object="business_services"),
        _make_row("name", 2, src_object="business_services_v2"),
    ]
    assert any("multiple active source tuples" in err for err in spec.plan_fn(_FakeSpark(multi_src))["blocking_errors"])

    null_order = [_make_row("id", 1), _make_row("name", None)]
    assert any("invalid column_order" in err for err in spec.plan_fn(_FakeSpark(null_order))["blocking_errors"])

    dup_order = [_make_row("id", 1), _make_row("name", 1)]
    assert any("duplicate active column_order" in err for err in spec.plan_fn(_FakeSpark(dup_order))["blocking_errors"])

    conflict_toast = [
        _make_row("id", 1),
        _make_row("booking_url", 29, is_toast=False),
    ]
    assert any("conflicting existing row" in err for err in spec.plan_fn(_FakeSpark(conflict_toast))["blocking_errors"])

    conflict_type = [
        _make_row("id", 1),
        _make_row("booking_status", 29, data_type="int"),
    ]
    assert any("conflicting existing row" in err for err in spec.plan_fn(_FakeSpark(conflict_type))["blocking_errors"])

    non_positive_order = [_make_row("id", 0)]
    assert any("invalid column_order" in err for err in spec.plan_fn(_FakeSpark(non_positive_order))["blocking_errors"])

    case_variant = [
        _make_row("id", 1),
        _make_row("Booking_Status", 29, is_toast=False),
    ]
    assert any("conflicting existing row" in err for err in spec.plan_fn(_FakeSpark(case_variant))["blocking_errors"])

    mixed_none_coords = [
        _make_row("id", 1, src_object="business_services", key_order=1),
        _make_row("name", 2, src_object=None, key_order=None),  # type: ignore[arg-type]
    ]
    mixed_plan = spec.plan_fn(_FakeSpark(mixed_none_coords))
    assert any("multiple active source tuples" in err for err in mixed_plan["blocking_errors"])


def test_apply_recaptures_sibling_baseline_under_lock() -> None:
    mod = _load_mod()
    siblings = [_make_row("id", 1, is_key=True, key_order=1), _make_row("name", 2)]
    spark = _FakeSpark(siblings)
    spec = mod.build_migration(ROOT)

    assert spec.plan_fn(spark)["blocking_errors"] == []
    spark.rows.append(_make_row("concurrent_col", 3))
    res = spec.apply_fn(spark)
    assert res["status"] == "INSERTED"
    assert res["column_orders"] == {"booking_status": 4, "booking_method": 5, "booking_url": 6}
    assert spec.verify_fn(spark) == []


def test_compiled_migrate_runner_executes_dry_run_apply_and_skip_end_to_end() -> None:
    import json
    import re
    import types

    nb = compile_migrate_runner_notebook(ROOT)
    by_id = {c["id"]: "".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"}

    class _FakeCatalog:
        def __init__(self, tables: set[str]) -> None:
            self._tables = tables

        def tableExists(self, fq: str) -> bool:
            return fq in self._tables

    class _RunnerSpark(_FakeSpark):
        def __init__(self, reg_rows: list[dict[str, Any]]) -> None:
            super().__init__(reg_rows)
            self.catalog = _FakeCatalog({"lh_vv_ctrl.dbo.ctrl_mng_migration_history"})
            self.history: dict[str, dict[str, Any]] = {}
            self.watermark_locks: dict[str, str | None] = {"wm_transform_partner_raw_data": None}
            self.lock_events: list[str] = []

        def sql(self, query: str) -> _FakeResult:
            self.executed_sql.append(query)
            if "ctrl_mng_migration_history" in query:
                if query.strip().upper().startswith("SELECT"):
                    return _FakeResult(list(self.history.values()))
                if query.strip().upper().startswith("MERGE INTO"):
                    m_id = re.search(r"'([^']+)' AS migration_id", query)
                    m_chk = re.search(r"'([^']+)' AS checksum_sha256", query)
                    m_st = re.search(r"'([^']+)' AS status", query)
                    m_eid = re.search(r"'([^']+)' AS exec_id", query)
                    assert m_id and m_chk and m_st and m_eid
                    self.history[m_id.group(1)] = {
                        "migration_id": m_id.group(1),
                        "checksum_sha256": m_chk.group(1),
                        "status": m_st.group(1),
                        "exec_id": m_eid.group(1),
                        "applied_at": "2026-12-28T00:00:00Z",
                        "duration_ms": 1,
                        "summary_json": "{}",
                    }
                    return _FakeResult([])
            if "ctrl_mng_watermark" in query:
                m_wid = re.search(r"watermark_id = '([^']+)'", query)
                assert m_wid
                wid = m_wid.group(1)
                upper = query.strip().upper()
                if upper.startswith("SELECT WATERMARK_ID"):
                    return _FakeResult([{"watermark_id": wid}] if wid in self.watermark_locks else [])
                if upper.startswith("SELECT LOCK_EXEC_ID"):
                    return _FakeResult([{"lock_exec_id": self.watermark_locks[wid]}])
                if "SET LOCK_EXEC_ID = NULL" in upper:
                    m_eid = re.search(r"lock_exec_id = '([^']+)'", query)
                    assert m_eid
                    if self.watermark_locks.get(wid) == m_eid.group(1):
                        self.watermark_locks[wid] = None
                        self.lock_events.append("release")
                    return _FakeResult([])
                if "SET LOCK_EXEC_ID =" in upper:
                    m_eid = re.search(r"SET lock_exec_id = '([^']+)'", query)
                    assert m_eid
                    if self.watermark_locks.get(wid) is None:
                        self.watermark_locks[wid] = m_eid.group(1)
                        self.lock_events.append("acquire")
                    return _FakeResult([])
                if "SET LOCK_AT =" in upper:
                    m_eid = re.search(r"lock_exec_id = '([^']+)'", query)
                    assert m_eid and self.watermark_locks.get(wid) == m_eid.group(1)
                    self.lock_events.append("refresh")
                    return _FakeResult([])
            return super().sql(query)

    def _run_nb(spark_obj: _RunnerSpark, *, mig_id: str, apply_flag: str) -> dict[str, Any]:
        exited: list[str] = []
        nb_utils = types.SimpleNamespace(notebook=types.SimpleNamespace(exit=lambda s: exited.append(s)))
        ns: dict[str, Any] = {"spark": spark_obj, "notebookutils": nb_utils}
        exec(compile(by_id["mig_param"], "mig_param", "exec"), ns)
        ns["p_migration_id"] = mig_id
        ns["p_apply"] = apply_flag
        exec(compile(by_id["mig_kit"], "mig_kit", "exec"), ns)
        exec(compile(by_id["mig_registry"], "mig_registry", "exec"), ns)
        exec(compile(by_id["mig_exec"], "mig_exec", "exec"), ns)
        assert len(exited) == 1
        return json.loads(exited[0])

    spark = _RunnerSpark([_make_row("id", 1, is_key=True, key_order=1), _make_row("name", 2)])

    dry = _run_nb(spark, mig_id="20261228_01_add_partner_booking_schema_registry", apply_flag="false")
    assert dry["status"] == "DRY_RUN_PLAN"
    assert dry["plan"]["blocking_errors"] == []
    assert dry["plan"]["planned_inserts"] == ["booking_status", "booking_method", "booking_url"]
    assert len(spark.rows) == 2
    assert spark.lock_events == []

    applied = _run_nb(spark, mig_id="20261228_01_add_partner_booking_schema_registry", apply_flag="true")
    assert applied["status"] == "APPLIED"
    assert applied["apply"]["inserted_columns"] == ["booking_status", "booking_method", "booking_url"]
    assert len(spark.rows) == 5
    assert spark.lock_events == ["acquire", "refresh", "release"]
    assert spark.watermark_locks["wm_transform_partner_raw_data"] is None
    assert "20261228_01_add_partner_booking_schema_registry" in spark.history

    skipped = _run_nb(spark, mig_id="20261228_01_add_partner_booking_schema_registry", apply_flag="true")
    assert skipped["status"] == "SKIPPED_ALREADY_APPLIED"
    assert len(spark.rows) == 5
