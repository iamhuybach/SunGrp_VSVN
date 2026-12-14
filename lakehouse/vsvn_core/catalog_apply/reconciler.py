from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


class ReconcileSafetyError(RuntimeError):
    pass


IDENT_PART_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
SPARK_TYPE_ALIAS: dict[str, str] = {
    "integer": "int",
    "int4": "int",
    "long": "bigint",
    "int8": "bigint",
    "bool": "boolean",
    "varchar": "string",
    "text": "string",
}


@dataclass(frozen=True)
class TableReconcileAction:
    fq: str
    action: str
    statements: tuple[str, ...]
    added_columns: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


def quote_fq(fq: str) -> str:
    parts = fq.split(".")
    if len(parts) != 3 or not all(IDENT_PART_RE.fullmatch(p) for p in parts):
        raise ReconcileSafetyError(f"Unsafe three-part identifier: {fq!r}")
    return ".".join(f"`{p}`" for p in parts)


def quote_col(col: str) -> str:
    if not IDENT_PART_RE.fullmatch(col):
        raise ReconcileSafetyError(f"Unsafe column identifier: {col!r}")
    return f"`{col}`"


def normalize_spark_type(raw_type: str) -> str:
    cleaned = re.sub(r"\s+NOT\s+NULL\b", "", raw_type.strip(), flags=re.I)
    cleaned = re.sub(r"\s+", "", cleaned).lower()
    return SPARK_TYPE_ALIAS.get(cleaned, cleaned)


def render_create_table_sql(spec: dict[str, Any]) -> str:
    fq_sql = quote_fq(str(spec["fq"]))
    col_defs: list[str] = []
    for col in spec["columns"]:
        cname = quote_col(str(col["name"]))
        ctype = str(col["spark_type"]).strip()
        desc = col.get("description")
        line = f"  {cname} {ctype}"
        if desc:
            escaped = str(desc).replace("'", "\\'")
            line += f" COMMENT '{escaped}'"
        col_defs.append(line)
    lines = [f"CREATE TABLE IF NOT EXISTS {fq_sql} (", ",\n".join(col_defs), ")", "USING DELTA"]
    part = spec.get("partition_by") or []
    if part:
        part_cols = ", ".join(quote_col(str(c)) for c in part)
        lines.append(f"PARTITIONED BY ({part_cols})")
    comment = spec.get("comment")
    if comment:
        escaped_c = str(comment).replace("'", "\\'")
        lines.append(f"COMMENT '{escaped_c}'")
    props = spec.get("tblproperties")
    if props:
        lines.append(f"TBLPROPERTIES ({props})")
    return "\n".join(lines)


def plan_table_reconciliation(
    spec: dict[str, Any],
    existing_columns: dict[str, str] | None,
) -> TableReconcileAction:
    fq = str(spec["fq"])
    if existing_columns is None:
        return TableReconcileAction(
            fq=fq,
            action="CREATE_TABLE",
            statements=(render_create_table_sql(spec),),
        )

    existing_norm = {k.lower(): normalize_spark_type(v) for k, v in existing_columns.items()}
    desired_cols = spec["columns"]
    add_defs: list[str] = []
    added_names: list[str] = []
    warnings: list[str] = []

    for col in desired_cols:
        cname = str(col["name"])
        ctype = str(col["spark_type"]).strip()
        key = cname.lower()
        if key not in existing_norm:
            if not col.get("nullable", True) or "NOT NULL" in ctype.upper():
                raise ReconcileSafetyError(
                    f"{fq}.{cname}: additive column on existing table must be nullable; use an immutable migration."
                )
            col_sql = f"{quote_col(cname)} {ctype}"
            if col.get("description"):
                escaped = str(col["description"]).replace("'", "\\'")
                col_sql += f" COMMENT '{escaped}'"
            add_defs.append(col_sql)
            added_names.append(cname)
        else:
            want_norm = normalize_spark_type(ctype)
            have_norm = existing_norm[key]
            if want_norm != have_norm:
                raise ReconcileSafetyError(
                    f"{fq}.{cname}: type drift `{have_norm}` -> `{want_norm}` requires an explicit immutable migration."
                )

    desired_names = {str(c["name"]).lower() for c in desired_cols}
    for extra_col in sorted(existing_norm.keys() - desired_names):
        warnings.append(f"{fq}.{extra_col}: present in target but absent from catalog (never auto-dropped).")

    if add_defs:
        stmt = f"ALTER TABLE {quote_fq(fq)} ADD COLUMNS ({', '.join(add_defs)})"
        return TableReconcileAction(
            fq=fq,
            action="ADD_COLUMNS",
            statements=(stmt,),
            added_columns=tuple(added_names),
            warnings=tuple(warnings),
        )
    return TableReconcileAction(
        fq=fq,
        action="NOOP",
        statements=(),
        warnings=tuple(warnings),
    )


def plan_catalog_apply(
    manifest: dict[str, Any],
    existing_tables: dict[str, dict[str, str] | None],
) -> list[TableReconcileAction]:
    actions: list[TableReconcileAction] = []
    for spec in manifest.get("tables", []):
        fq = str(spec["fq"])
        actions.append(plan_table_reconciliation(spec, existing_tables.get(fq)))
    return actions
