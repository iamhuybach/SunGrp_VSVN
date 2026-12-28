# ADR-0008, ADR-0009
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Sequence

from lakehouse.vsvn_core.migrations.kit import MigrationSpec, compute_checksum

MIGRATION_ID = "20261228_01_add_partner_booking_schema_registry"
LOCK_ID = "wm_transform_partner_raw_data"
REGISTRY_FQ = "lh_vv_ctrl.dbo.ctrl_cfg_schema_registry"
TRG_SCHEMA = "lh_vv_silver.dbo"
TRG_TBL = "slv_pn_business_services"

NEW_BOOKING_COLUMNS: tuple[tuple[str, str, str, str, bool, str], ...] = (
    ("booking_status", "booking_status", "string", "NONE", False, "Partner booking status"),
    ("booking_method", "booking_method", "string", "NONE", False, "Partner booking method"),
    ("booking_url", "booking_url", "string", "NONE", True, "Partner booking URL"),
)
NEW_BOOKING_NAMES: frozenset[str] = frozenset(col[0] for col in NEW_BOOKING_COLUMNS)

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
FQ_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")


def _sql_str(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _validate_ident(value: Any, label: str, *, allow_dotted: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid {label}: {value!r}")
    pattern = FQ_SCHEMA_RE if allow_dotted else IDENT_RE
    if not pattern.fullmatch(value):
        raise ValueError(f"Unsafe {label}: {value!r}")
    return value


def _row_as_dict(row: Any) -> dict[str, Any]:
    if isinstance(row, dict):
        return dict(row)
    if hasattr(row, "asDict"):
        return dict(row.asDict(recursive=False))
    if hasattr(row, "__fields__"):
        return {name: row[idx] for idx, name in enumerate(row.__fields__)}
    return dict(row)


def _none_safe_tuple_key(values: tuple[Any, ...]) -> tuple[tuple[int, str], ...]:
    return tuple((0, "") if v is None else (1, f"{type(v).__name__}:{v}") for v in values)


def _sibling_signature(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        row.get("src_schema"),
        row.get("src_tbl"),
        row.get("src_object_schema"),
        row.get("src_object"),
        row.get("trg_schema"),
        row.get("trg_tbl"),
        row.get("trg_column"),
        row.get("json_path"),
        str(row.get("data_type") or "").strip().lower(),
        row.get("convert_arg"),
        str(row.get("convert_rule") or "").strip().upper(),
        bool(row.get("is_key")),
        row.get("key_order"),
        bool(row.get("is_toast")),
        row.get("column_order"),
        bool(row.get("is_active")),
        row.get("description"),
    )


def build_schema_registry_merge_sql(
    src_schema: str,
    src_tbl: str,
    src_object_schema: str,
    src_object: str,
    columns_with_order: Sequence[tuple[str, str, str, str, bool, str, int]],
    registry_fq: str = REGISTRY_FQ,
) -> str:
    if not columns_with_order:
        raise ValueError("columns_with_order must not be empty")
    reg_fq = _validate_ident(registry_fq, "registry_fq", allow_dotted=True)
    s_schema = _validate_ident(src_schema, "src_schema", allow_dotted=True)
    s_tbl = _validate_ident(src_tbl, "src_tbl")
    s_obj_schema = _validate_ident(src_object_schema, "src_object_schema")
    s_obj = _validate_ident(src_object, "src_object")
    t_schema = _validate_ident(TRG_SCHEMA, "trg_schema", allow_dotted=True)
    t_tbl = _validate_ident(TRG_TBL, "trg_tbl")

    value_rows: list[str] = []
    for trg_col, json_path, data_type, convert_rule, is_toast, desc, col_order in columns_with_order:
        _validate_ident(trg_col, "trg_column")
        _validate_ident(json_path, "json_path")
        _validate_ident(data_type, "data_type")
        _validate_ident(convert_rule, "convert_rule")
        if not isinstance(col_order, int) or isinstance(col_order, bool) or col_order <= 0:
            raise ValueError(f"Invalid column_order for {trg_col}: {col_order!r}")
        toast_sql = "true" if is_toast else "false"
        value_rows.append(
            f"({_sql_str(s_schema)}, {_sql_str(s_tbl)}, {_sql_str(s_obj_schema)}, {_sql_str(s_obj)}, "
            f"{_sql_str(t_schema)}, {_sql_str(t_tbl)}, {_sql_str(trg_col)}, {_sql_str(json_path)}, "
            f"{_sql_str(data_type)}, CAST(NULL AS STRING), {_sql_str(convert_rule)}, "
            f"false, CAST(NULL AS INT), {toast_sql}, {col_order}, true, {_sql_str(desc)})"
        )

    rows_sql = ",\n        ".join(value_rows)
    return (
        f"MERGE INTO {reg_fq} AS t\n"
        f"USING (\n"
        f"    SELECT src_schema, src_tbl, src_object_schema, src_object,\n"
        f"           trg_schema, trg_tbl, trg_column, json_path,\n"
        f"           data_type, convert_arg, convert_rule,\n"
        f"           is_key, key_order, is_toast, column_order, is_active, description\n"
        f"    FROM VALUES\n"
        f"        {rows_sql}\n"
        f"    AS v(\n"
        f"        src_schema, src_tbl, src_object_schema, src_object,\n"
        f"        trg_schema, trg_tbl, trg_column, json_path,\n"
        f"        data_type, convert_arg, convert_rule,\n"
        f"        is_key, key_order, is_toast, column_order, is_active, description\n"
        f"    )\n"
        f") AS s\n"
        f"ON t.trg_schema = s.trg_schema\n"
        f"   AND t.trg_tbl = s.trg_tbl\n"
        f"   AND t.trg_column = s.trg_column\n"
        f"WHEN NOT MATCHED THEN INSERT (\n"
        f"    src_schema, src_tbl, src_object_schema, src_object,\n"
        f"    trg_schema, trg_tbl, trg_column, json_path,\n"
        f"    data_type, convert_arg, convert_rule,\n"
        f"    is_key, key_order, is_toast, column_order, is_active, description\n"
        f") VALUES (\n"
        f"    s.src_schema, s.src_tbl, s.src_object_schema, s.src_object,\n"
        f"    s.trg_schema, s.trg_tbl, s.trg_column, s.json_path,\n"
        f"    s.data_type, s.convert_arg, s.convert_rule,\n"
        f"    s.is_key, s.key_order, s.is_toast, s.column_order, s.is_active, s.description\n"
        f")"
    )


def _fetch_target_rows(spark: Any, registry_fq: str = REGISTRY_FQ) -> list[dict[str, Any]]:
    sql = (
        f"SELECT src_schema, src_tbl, src_object_schema, src_object, "
        f"trg_schema, trg_tbl, trg_column, json_path, data_type, convert_arg, "
        f"convert_rule, is_key, key_order, is_toast, column_order, is_active, description "
        f"FROM {registry_fq} "
        f"WHERE trg_schema = {_sql_str(TRG_SCHEMA)} AND trg_tbl = {_sql_str(TRG_TBL)}"
    )
    return [_row_as_dict(r) for r in spark.sql(sql).collect()]


def analyze_registry_state(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    blocking_errors: list[str] = []
    active_rows = [r for r in rows if bool(r.get("is_active"))]
    sibling_rows = [r for r in rows if str(r.get("trg_column") or "").lower() not in NEW_BOOKING_NAMES]
    active_siblings = [r for r in active_rows if str(r.get("trg_column") or "").lower() not in NEW_BOOKING_NAMES]

    if not active_siblings:
        blocking_errors.append(
            f"{REGISTRY_FQ}: no active sibling rows found for {TRG_SCHEMA}.{TRG_TBL}"
        )

    source_coords_set = {
        (
            r.get("src_schema"),
            r.get("src_tbl"),
            r.get("src_object_schema"),
            r.get("src_object"),
        )
        for r in active_rows
    }
    source_coords: tuple[str, str, str, str] | None = None
    if len(source_coords_set) > 1:
        ordered_coords = sorted(source_coords_set, key=_none_safe_tuple_key)
        blocking_errors.append(
            f"{REGISTRY_FQ}: multiple active source tuples for {TRG_SCHEMA}.{TRG_TBL}: {ordered_coords!r}"
        )
    elif len(source_coords_set) == 1:
        raw_coords = next(iter(source_coords_set))
        try:
            source_coords = (
                _validate_ident(raw_coords[0], "src_schema", allow_dotted=True),
                _validate_ident(raw_coords[1], "src_tbl"),
                _validate_ident(raw_coords[2], "src_object_schema"),
                _validate_ident(raw_coords[3], "src_object"),
            )
        except ValueError as exc:
            blocking_errors.append(str(exc))

    orders: list[int] = []
    for r in active_rows:
        order_val = r.get("column_order")
        if order_val is None or not isinstance(order_val, int) or isinstance(order_val, bool) or order_val <= 0:
            blocking_errors.append(
                f"{REGISTRY_FQ}: active column {r.get('trg_column')!r} has invalid column_order={order_val!r}"
            )
        else:
            orders.append(order_val)
    if len(orders) != len(set(orders)):
        blocking_errors.append(
            f"{REGISTRY_FQ}: duplicate active column_order values found for {TRG_SCHEMA}.{TRG_TBL}"
        )

    all_orders = [
        int(r["column_order"])
        for r in rows
        if isinstance(r.get("column_order"), int)
        and not isinstance(r.get("column_order"), bool)
        and int(r["column_order"]) > 0
    ]
    max_order = max(all_orders) if all_orders else 0

    existing_by_col: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        col_name = str(r.get("trg_column") or "").lower()
        existing_by_col.setdefault(col_name, []).append(r)

    planned_inserts: list[tuple[str, str, str, str, bool, str, int]] = []
    existing_matching: list[str] = []
    next_order = max_order + 1

    for trg_col, json_path, data_type, convert_rule, is_toast, desc in NEW_BOOKING_COLUMNS:
        found = existing_by_col.get(trg_col.lower(), [])
        if not found:
            planned_inserts.append((trg_col, json_path, data_type, convert_rule, is_toast, desc, next_order))
            next_order += 1
            continue
        if len(found) > 1:
            blocking_errors.append(
                f"{REGISTRY_FQ}: duplicate existing rows for {TRG_TBL}.{trg_col} ({len(found)} rows)"
            )
            continue
        row = found[0]
        row_coords = (
            row.get("src_schema"),
            row.get("src_tbl"),
            row.get("src_object_schema"),
            row.get("src_object"),
        )
        mismatches: list[str] = []
        if row.get("trg_column") != trg_col:
            mismatches.append(f"trg_column={row.get('trg_column')!r}!={trg_col!r}")
        if row.get("json_path") != json_path:
            mismatches.append(f"json_path={row.get('json_path')!r}!={json_path!r}")
        if str(row.get("data_type") or "").strip().lower() != data_type.lower():
            mismatches.append(f"data_type={row.get('data_type')!r}!={data_type!r}")
        if str(row.get("convert_rule") or "").strip().upper() != convert_rule.upper():
            mismatches.append(f"convert_rule={row.get('convert_rule')!r}!={convert_rule!r}")
        if row.get("convert_arg") not in (None, ""):
            mismatches.append(f"convert_arg={row.get('convert_arg')!r}!=None")
        if bool(row.get("is_key")):
            mismatches.append("is_key=True!=False")
        if row.get("key_order") is not None:
            mismatches.append(f"key_order={row.get('key_order')!r}!=None")
        if bool(row.get("is_toast")) != is_toast:
            mismatches.append(f"is_toast={bool(row.get('is_toast'))!r}!={is_toast!r}")
        if not bool(row.get("is_active")):
            mismatches.append("is_active=False!=True")
        if source_coords is not None and row_coords != source_coords:
            mismatches.append(f"source_coords={row_coords!r}!={source_coords!r}")
        if mismatches:
            blocking_errors.append(
                f"{REGISTRY_FQ}: conflicting existing row for {TRG_TBL}.{trg_col}: {', '.join(mismatches)}"
            )
        else:
            existing_matching.append(trg_col)

    return {
        "blocking_errors": blocking_errors,
        "source_coords": source_coords,
        "max_column_order": max_order,
        "sibling_count": len(sibling_rows),
        "active_sibling_count": len(active_siblings),
        "sibling_signatures": sorted(
            (_sibling_signature(r) for r in sibling_rows),
            key=_none_safe_tuple_key,
        ),
        "planned_inserts": planned_inserts,
        "existing_matching": existing_matching,
    }


def build_migration(repo_root: Path | None = None) -> MigrationSpec:
    _ = repo_root
    checksum = compute_checksum(Path(__file__).read_text(encoding="utf-8"))
    state: dict[str, Any] = {"baseline_siblings": None}

    def plan_fn(spark: Any) -> dict[str, Any]:
        rows = _fetch_target_rows(spark, REGISTRY_FQ)
        analysis = analyze_registry_state(rows)
        state["baseline_siblings"] = list(analysis["sibling_signatures"])
        return {
            "registry_fq": REGISTRY_FQ,
            "target": f"{TRG_SCHEMA}.{TRG_TBL}",
            "source_coords": analysis["source_coords"],
            "active_sibling_count": analysis["active_sibling_count"],
            "max_column_order": analysis["max_column_order"],
            "planned_inserts": [c[0] for c in analysis["planned_inserts"]],
            "planned_column_orders": {c[0]: c[6] for c in analysis["planned_inserts"]},
            "existing_matching": analysis["existing_matching"],
            "blocking_errors": analysis["blocking_errors"],
        }

    def apply_fn(spark: Any) -> dict[str, Any]:
        rows = _fetch_target_rows(spark, REGISTRY_FQ)
        analysis = analyze_registry_state(rows)
        state["baseline_siblings"] = list(analysis["sibling_signatures"])
        if analysis["blocking_errors"]:
            raise RuntimeError(
                "Pre-apply blocking errors: " + "; ".join(analysis["blocking_errors"])
            )
        planned = analysis["planned_inserts"]
        if not planned:
            return {
                "registry_fq": REGISTRY_FQ,
                "target": f"{TRG_SCHEMA}.{TRG_TBL}",
                "inserted_columns": [],
                "status": "NOOP",
            }
        src_schema, src_tbl, src_object_schema, src_object = analysis["source_coords"]
        sql = build_schema_registry_merge_sql(
            src_schema,
            src_tbl,
            src_object_schema,
            src_object,
            planned,
            registry_fq=REGISTRY_FQ,
        )
        spark.sql(sql)
        return {
            "registry_fq": REGISTRY_FQ,
            "target": f"{TRG_SCHEMA}.{TRG_TBL}",
            "inserted_columns": [c[0] for c in planned],
            "column_orders": {c[0]: c[6] for c in planned},
            "status": "INSERTED",
        }

    def verify_fn(spark: Any) -> list[str]:
        rows = _fetch_target_rows(spark, REGISTRY_FQ)
        analysis = analyze_registry_state(rows)
        errors = list(analysis["blocking_errors"])
        if analysis["planned_inserts"]:
            missing = [c[0] for c in analysis["planned_inserts"]]
            errors.append(f"{REGISTRY_FQ}: missing expected booking rows after apply: {missing}")
        if sorted(analysis["existing_matching"]) != sorted(NEW_BOOKING_NAMES):
            errors.append(
                f"{REGISTRY_FQ}: expected 3 matching active booking rows, got {analysis['existing_matching']}"
            )
        baseline = state.get("baseline_siblings")
        if baseline is not None and analysis["sibling_signatures"] != baseline:
            errors.append(
                f"{REGISTRY_FQ}: pre-existing sibling rows changed during apply "
                f"(before={len(baseline)}, after={len(analysis['sibling_signatures'])})"
            )
        return errors

    return MigrationSpec(
        migration_id=MIGRATION_ID,
        description=(
            "Idempotently insert booking_status, booking_method, and booking_url into "
            "ctrl_cfg_schema_registry for lh_vv_silver.dbo.slv_pn_business_services."
        ),
        source_checksum=checksum,
        lock_id=LOCK_ID,
        plan_fn=plan_fn,
        apply_fn=apply_fn,
        verify_fn=verify_fn,
    )
