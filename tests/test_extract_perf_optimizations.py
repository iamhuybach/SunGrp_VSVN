from __future__ import annotations

import ast
import json
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tools.build_fabric import build_all_fabric_notebooks
from tools.check_invariants import check_inv_006_zero_prose_comments

ROOT = Path(__file__).resolve().parents[1]

EXTRACT_MODULES: tuple[str, ...] = (
    "lakehouse/vsvn_core/extract/rawdata_lib.py",
    "lakehouse/nodes/extract/extract_partner_cdc.py",
    "lakehouse/nodes/extract/extract_3p_cdc.py",
    "lakehouse/nodes/extract/extract_cms_cdc.py",
    "lakehouse/nodes/extract/extract_enrichment_cdc.py",
    "lakehouse/nodes/extract/extract_poi_changes.py",
)


def _git_head_text(rel_path: str) -> str:
    return subprocess.check_output(
        ["git", "show", f"HEAD:{rel_path}"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    )


def _fn_source(text: str, fn_name: str) -> str:
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == fn_name:
            seg = ast.get_source_segment(text, node)
            assert seg is not None
            return seg
    raise AssertionError(f"Function {fn_name} not found")


def _assign_source(text: str, target_name: str) -> str:
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if target_name in names:
                seg = ast.get_source_segment(text, node)
                assert seg is not None
                return seg
    raise AssertionError(f"Assignment {target_name} not found")


def _param_cell_source(text: str) -> str:
    lines = text.splitlines()
    in_param = False
    buf: list[str] = []
    for line in lines:
        if line.strip().startswith("# %% parameters "):
            in_param = True
            continue
        if in_param and line.strip().startswith("# %% "):
            break
        if in_param:
            buf.append(line)
    assert buf, "No parameters cell found"
    return "\n".join(buf)


def _eval_operand(other: object) -> Callable[[dict[str, Any]], Any] | None:
    if isinstance(other, _FakeExpr):
        return other.eval_fn
    if isinstance(other, (str, int, float, bool)) or other is None:
        return lambda _r: other
    return None


class _FakeExpr:
    def __init__(self, repr_text: str, eval_fn: Callable[[dict[str, Any]], Any] | None = None) -> None:
        self.repr_text = repr_text
        self.eval_fn = eval_fn

    def __repr__(self) -> str:
        return self.repr_text

    def alias(self, name: str) -> _FakeExpr:
        return _FakeExpr(f"{self.repr_text} AS {name}", self.eval_fn)

    def cast(self, dtype: str) -> _FakeExpr:
        return _FakeExpr(f"CAST({self.repr_text} AS {dtype})", self.eval_fn)

    def isNull(self) -> _FakeExpr:
        fn = (lambda r, f=self.eval_fn: f(r) is None) if self.eval_fn is not None else None
        return _FakeExpr(f"({self.repr_text} IS NULL)", fn)

    def isNotNull(self) -> _FakeExpr:
        fn = (lambda r, f=self.eval_fn: f(r) is not None) if self.eval_fn is not None else None
        return _FakeExpr(f"({self.repr_text} IS NOT NULL)", fn)

    def isin(self, *vals: Any) -> _FakeExpr:
        items = vals[0] if len(vals) == 1 and isinstance(vals[0], (list, tuple, set)) else vals
        allowed = set(items)
        fn = (lambda r, f=self.eval_fn, s=allowed: f(r) in s) if self.eval_fn is not None else None
        return _FakeExpr(f"({self.repr_text} IN {tuple(items)!r})", fn)

    def getField(self, name: str) -> _FakeExpr:
        return _FakeExpr(f"{self.repr_text}.{name}")

    def asc(self) -> _FakeExpr:
        return _FakeExpr(f"{self.repr_text} ASC")

    def desc(self) -> _FakeExpr:
        return _FakeExpr(f"{self.repr_text} DESC")

    def asc_nulls_first(self) -> _FakeExpr:
        return _FakeExpr(f"{self.repr_text} ASC NULLS FIRST")

    def asc_nulls_last(self) -> _FakeExpr:
        return _FakeExpr(f"{self.repr_text} ASC NULLS LAST")

    def desc_nulls_last(self) -> _FakeExpr:
        return _FakeExpr(f"{self.repr_text} DESC NULLS LAST")

    def otherwise(self, val: Any) -> _FakeExpr:
        return _FakeExpr(f"({self.repr_text} ELSE {val!r})")

    def when(self, cond: Any, val: Any) -> _FakeExpr:
        return _FakeExpr(f"({self.repr_text} WHEN {cond!r} THEN {val!r})")

    def __eq__(self, other: object) -> _FakeExpr:  # type: ignore[override]
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: (a(r) is not None and b(r) is not None and a(r) == b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} == {other!r})", fn)

    def __ne__(self, other: object) -> _FakeExpr:  # type: ignore[override]
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: (a(r) is not None and b(r) is not None and a(r) != b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} != {other!r})", fn)

    def __gt__(self, other: object) -> _FakeExpr:
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: (a(r) is not None and b(r) is not None and a(r) > b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} > {other!r})", fn)

    def __ge__(self, other: object) -> _FakeExpr:
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: (a(r) is not None and b(r) is not None and a(r) >= b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} >= {other!r})", fn)

    def __lt__(self, other: object) -> _FakeExpr:
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: (a(r) is not None and b(r) is not None and a(r) < b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} < {other!r})", fn)

    def __le__(self, other: object) -> _FakeExpr:
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: (a(r) is not None and b(r) is not None and a(r) <= b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} <= {other!r})", fn)

    def __and__(self, other: object) -> _FakeExpr:
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: bool(a(r)) and bool(b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} & {other!r})", fn)

    def __or__(self, other: object) -> _FakeExpr:
        rhs = _eval_operand(other)
        fn = (
            (lambda r, a=self.eval_fn, b=rhs: bool(a(r)) or bool(b(r)))
            if (self.eval_fn is not None and rhs is not None)
            else None
        )
        return _FakeExpr(f"({self.repr_text} | {other!r})", fn)

    def __invert__(self) -> _FakeExpr:
        fn = (lambda r, a=self.eval_fn: not bool(a(r))) if self.eval_fn is not None else None
        return _FakeExpr(f"(~{self.repr_text})", fn)


class _FakeFunctions:
    def col(self, name: str) -> _FakeExpr:
        return _FakeExpr(f"col({name})", lambda r, k=name: r.get(k))

    def lit(self, val: Any) -> _FakeExpr:
        return _FakeExpr(f"lit({val!r})", lambda _r, v=val: v)

    def expr(self, sql: str) -> _FakeExpr:
        return _FakeExpr(f"expr({sql})")

    def coalesce(self, *cols: Any) -> _FakeExpr:
        return _FakeExpr(f"coalesce({cols!r})")

    def struct(self, *cols: Any) -> _FakeExpr:
        return _FakeExpr(f"struct({cols!r})")

    def concat(self, *cols: Any) -> _FakeExpr:
        return _FakeExpr(f"concat({cols!r})")

    def concat_ws(self, sep: str, *cols: Any) -> _FakeExpr:
        return _FakeExpr(f"concat_ws({sep!r}, {cols!r})")

    def trim(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"trim({c!r})")

    def lower(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"lower({c!r})")

    def upper(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"upper({c!r})")

    def when(self, cond: Any, val: Any) -> _FakeExpr:
        return _FakeExpr(f"WHEN({cond!r}, {val!r})")

    def count(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"count({c!r})")

    def sum(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"sum({c!r})")

    def max(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"max({c!r})")

    def min(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"min({c!r})")

    def countDistinct(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"countDistinct({c!r})")

    def collect_set(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"collect_set({c!r})")

    def size(self, c: Any) -> _FakeExpr:
        return _FakeExpr(f"size({c!r})")

    def current_timestamp(self) -> _FakeExpr:
        return _FakeExpr("current_timestamp()")

    def input_file_name(self) -> _FakeExpr:
        return _FakeExpr("input_file_name()")

    def array_contains(self, col: Any, val: Any) -> _FakeExpr:
        return _FakeExpr(f"array_contains({col!r}, {val!r})")

    def explode_outer(self, col: Any) -> _FakeExpr:
        return _FakeExpr(f"explode_outer({col!r})")

    def from_json(self, col: Any, schema: Any, opts: Any = None) -> _FakeExpr:
        return _FakeExpr(f"from_json({col!r}, {schema!r})")

    def to_json(self, col: Any, opts: Any = None) -> _FakeExpr:
        return _FakeExpr(f"to_json({col!r})")

    def get_json_object(self, col: Any, path: str) -> _FakeExpr:
        return _FakeExpr(f"get_json_object({col!r}, {path!r})")

    def sha2(self, col: Any, bits: int) -> _FakeExpr:
        return _FakeExpr(f"sha2({col!r}, {bits})")


class _FakeAnalysisException(Exception):
    pass


class _FakeRow(dict):
    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)

    def asDict(self, recursive: bool = False) -> dict[str, Any]:
        _ = recursive
        return dict(self)


class _FakeField:
    def __init__(self, name: str, dtype: str = "string") -> None:
        self.name = name
        self.dataType = SimpleNamespace(simpleString=lambda: dtype)


class _FakeSchema:
    def __init__(self, cols: list[tuple[str, str]]) -> None:
        self.fields = [_FakeField(n, t) for n, t in cols]


class _FakeDF:
    def __init__(
        self,
        rows: list[dict[str, Any]] | None = None,
        columns: list[str] | None = None,
        schema: _FakeSchema | None = None,
    ) -> None:
        self.rows = [_FakeRow(r) for r in (rows or [])]
        if schema is not None:
            self.schema = schema
            self.columns = [f.name for f in schema.fields]
        else:
            cols = columns if columns is not None else (list(self.rows[0].keys()) if self.rows else [])
            self.columns = list(cols)
            self.schema = _FakeSchema([(c, "string") for c in self.columns])
        self.ops: list[tuple[str, Any]] = []
        self.persisted = False
        self.unpersisted = False
        self.count_calls = 0
        self.write_error: Exception | None = None
        self.saved_to: list[str] = []

    def _clone(self, op: tuple[str, Any], *, columns: list[str] | None = None, rows: list[dict[str, Any]] | None = None) -> _FakeDF:
        nxt = _FakeDF(
            rows=self.rows if rows is None else rows,
            columns=self.columns if columns is None else columns,
        )
        nxt.ops = [*self.ops, op]
        nxt.write_error = self.write_error
        nxt.saved_to = self.saved_to
        return nxt

    def where(self, cond: Any) -> _FakeDF:
        filtered: list[dict[str, Any]] | None = None
        if isinstance(cond, _FakeExpr) and cond.eval_fn is not None:
            filtered = [dict(r) for r in self.rows if bool(cond.eval_fn(r))]
        return self._clone(("where", repr(cond)), rows=filtered)

    def select(self, *cols: Any) -> _FakeDF:
        names: list[str] = []
        getters: list[Callable[[dict[str, Any]], Any]] = []
        for idx, c in enumerate(cols):
            if isinstance(c, str):
                names.append(c)
                getters.append(lambda r, k=c: r.get(k))
            elif isinstance(c, _FakeExpr) and " AS " in c.repr_text:
                alias = c.repr_text.rsplit(" AS ", 1)[1]
                names.append(alias)
                if c.eval_fn is not None:
                    getters.append(c.eval_fn)
                else:
                    getters.append(lambda r, k=alias: r.get(k))
            elif isinstance(c, _FakeExpr) and c.repr_text.startswith("col(") and c.repr_text.endswith(")"):
                col_name = c.repr_text[4:-1]
                names.append(col_name)
                getters.append(lambda r, k=col_name: r.get(k))
            else:
                col_name = f"col_{idx}"
                names.append(col_name)
                getters.append(c.eval_fn if isinstance(c, _FakeExpr) and c.eval_fn is not None else (lambda r, k=col_name: r.get(k)))
        projected = [{name: fn(r) for name, fn in zip(names, getters, strict=False)} for r in self.rows]
        return self._clone(("select", tuple(repr(c) for c in cols)), columns=names, rows=projected)

    def withColumn(self, name: str, expr: Any) -> _FakeDF:
        cols = list(self.columns) if name in self.columns else [*self.columns, name]
        updated: list[dict[str, Any]] | None = None
        if isinstance(expr, _FakeExpr) and expr.eval_fn is not None:
            updated = [{**dict(r), name: expr.eval_fn(r)} for r in self.rows]
        return self._clone(("withColumn", (name, repr(expr))), columns=cols, rows=updated)

    def drop(self, *cols: str) -> _FakeDF:
        dropped = [{k: v for k, v in r.items() if k not in cols} for r in self.rows]
        return self._clone(("drop", cols), columns=[c for c in self.columns if c not in cols], rows=dropped)

    def coalesce(self, n: int) -> _FakeDF:
        self.ops.append(("coalesce", n))
        return self._clone(("coalesce", n))

    def distinct(self) -> _FakeDF:
        seen: list[dict[str, Any]] = []
        seen_keys: set[tuple[tuple[str, Any], ...]] = set()
        for r in self.rows:
            key = tuple(sorted(r.items()))
            if key not in seen_keys:
                seen_keys.add(key)
                seen.append(dict(r))
        return self._clone(("distinct", None), rows=seen)

    def dropDuplicates(self, subset: list[str] | None = None) -> _FakeDF:
        cols = list(subset) if subset else list(self.columns)
        seen: list[dict[str, Any]] = []
        seen_keys: set[tuple[Any, ...]] = set()
        for r in self.rows:
            key = tuple(r.get(c) for c in cols)
            if key not in seen_keys:
                seen_keys.add(key)
                seen.append(dict(r))
        return self._clone(("dropDuplicates", tuple(subset or ())), rows=seen)

    def limit(self, n: int) -> _FakeDF:
        return self._clone(("limit", n), rows=self.rows[:n])

    def orderBy(self, *cols: Any) -> _FakeDF:
        return self._clone(("orderBy", tuple(repr(c) for c in cols)))

    def join(self, other: _FakeDF, on: Any, how: str = "inner") -> _FakeDF:
        cols = list(self.columns) if how == "left_semi" else list(dict.fromkeys([*self.columns, *other.columns]))
        joined_rows: list[dict[str, Any]] | None = None
        if how == "left_semi" and isinstance(on, (str, list, tuple)):
            jcols = [on] if isinstance(on, str) else list(on)
            rhs_tuples = {
                tuple(r.get(c) for c in jcols)
                for r in other.rows
                if all(r.get(c) is not None for c in jcols)
            }
            joined_rows = [
                dict(r)
                for r in self.rows
                if all(r.get(c) is not None for c in jcols) and tuple(r.get(c) for c in jcols) in rhs_tuples
            ]
        return self._clone(("join", (how, on, other)), columns=cols, rows=joined_rows)

    def crossJoin(self, other: _FakeDF) -> _FakeDF:
        cols = list(dict.fromkeys([*self.columns, *other.columns]))
        rows = [{**dict(a), **dict(b)} for a in self.rows for b in other.rows]
        return self._clone(("crossJoin", other), columns=cols, rows=rows)

    def unionByName(self, other: _FakeDF) -> _FakeDF:
        merged = _FakeDF(rows=[*self.rows, *other.rows], columns=self.columns)
        merged.ops = [*self.ops, ("unionByName", other)]
        return merged

    def persist(self, level: Any = None) -> _FakeDF:
        _ = level
        self.persisted = True
        self.ops.append(("persist", str(level)))
        return self

    def unpersist(self) -> _FakeDF:
        self.unpersisted = True
        self.ops.append(("unpersist", None))
        return self

    def count(self) -> int:
        self.count_calls += 1
        return len(self.rows)

    def collect(self) -> list[_FakeRow]:
        return list(self.rows)

    def first(self) -> _FakeRow | None:
        return self.rows[0] if self.rows else None

    def agg(self, *exprs: Any) -> _FakeDF:
        return self._clone(("agg", tuple(repr(e) for e in exprs)))

    def alias(self, name: str) -> _FakeDF:
        _ = name
        return self

    def createOrReplaceTempView(self, name: str) -> None:
        self.ops.append(("tempView", name))

    @property
    def write(self) -> Any:
        parent = self

        class _Writer:
            def format(self, _fmt: str) -> _Writer:
                return self

            def mode(self, _m: str) -> _Writer:
                return self

            def saveAsTable(self, tbl: str) -> None:
                if parent.write_error is not None:
                    err = parent.write_error
                    parent.write_error = None
                    raise err
                parent.saved_to.append(tbl)

        return _Writer()


def _is_pyspark_import_stmt(node: ast.stmt) -> bool:
    if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(("pyspark", "delta")):
        return True
    if isinstance(node, ast.Try):
        return any(
            isinstance(sub, ast.ImportFrom) and (sub.module or "").startswith(("pyspark", "delta"))
            for sub in [*node.body, *(s for h in node.handlers for s in h.body)]
        )
    return False


def _load_rawdata_lib_ns(fake_spark: Any, fake_delta_cls: Any = None) -> dict[str, Any]:
    raw = (ROOT / "lakehouse" / "vsvn_core" / "extract" / "rawdata_lib.py").read_text(encoding="utf-8")
    tree = ast.parse(raw)
    body = [node for node in tree.body if not _is_pyspark_import_stmt(node)]
    mod = ast.Module(body=body, type_ignores=[])

    class _DefaultDeltaTable:
        @staticmethod
        def forName(_sp: Any, _tbl: str) -> Any:
            raise AssertionError("Unexpected DeltaTable.forName")

    class _FakeStructType:
        def __new__(cls, fields: Any) -> Any:
            return fields

        @staticmethod
        def fromJson(payload: dict[str, Any]) -> _FakeSchema:
            return _FakeSchema(
                [(str(f["name"]), str(f.get("type", "string"))) for f in (payload.get("fields") or [])]
            )

    ns: dict[str, Any] = {
        "spark": fake_spark,
        "F": _FakeFunctions(),
        "Column": _FakeExpr,
        "DataFrame": _FakeDF,
        "DeltaTable": fake_delta_cls or _DefaultDeltaTable,
        "StorageLevel": SimpleNamespace(MEMORY_AND_DISK="MEMORY_AND_DISK"),
        "inheritable_thread_target": lambda fn: fn,
        "AnalysisException": _FakeAnalysisException,
        "ArrayType": lambda t: f"array<{t}>",
        "BooleanType": lambda: "boolean",
        "IntegerType": lambda: "int",
        "LongType": lambda: "bigint",
        "MapType": lambda k, v: f"map<{k},{v}>",
        "StringType": lambda: "string",
        "StructField": lambda n, t: (n, t),
        "StructType": _FakeStructType,
    }
    exec(compile(mod, "rawdata_lib.py", "exec"), ns)  # noqa: S102
    return ns


def _make_fake_spark() -> Any:
    tables: dict[str, _FakeDF] = {}
    exists: set[str] = set()
    sql_calls: list[tuple[str, Any]] = []
    table_calls: list[str] = []
    exists_calls: list[str] = []
    created_dfs: list[_FakeDF] = []
    dropped_views: list[str] = []
    sql_handler: dict[str, Any] = {"fn": lambda q, args=None: _FakeDF([])}
    table_error: dict[str, Exception] = {}

    class _Catalog:
        def tableExists(self, fq: str) -> bool:
            exists_calls.append(fq)
            return fq in exists

        def dropTempView(self, view: str) -> None:
            dropped_views.append(view)

    class _Conf:
        def __init__(self) -> None:
            self.data = {"spark.sql.ansi.enabled": "false", "spark.sql.session.timeZone": "UTC"}

        def get(self, k: str, default: Any = None) -> Any:
            return self.data.get(k, default)

    read_calls: list[dict[str, Any]] = []

    class _Reader:
        def __init__(self, schema_arg: Any) -> None:
            self.schema_arg = schema_arg
            self.opts: dict[str, Any] = {}

        def option(self, k: str, v: Any) -> "_Reader":
            self.opts[k] = v
            return self

        def json(self, paths: Any) -> _FakeDF:
            read_calls.append({"fmt": "json", "schema": self.schema_arg, "opts": dict(self.opts), "paths": paths})
            return read_handler["json"](paths, self.schema_arg, dict(self.opts))

        def parquet(self, *paths: Any) -> _FakeDF:
            read_calls.append({"fmt": "parquet", "schema": self.schema_arg, "opts": dict(self.opts), "paths": paths})
            return read_handler["parquet"](paths, self.schema_arg, dict(self.opts))

    read_handler: dict[str, Any] = {
        "json": lambda _paths, _schema, _opts: _FakeDF([]),
        "parquet": lambda _paths, _schema, _opts: _FakeDF([{"a": 1}]),
    }

    class _Spark:
        def __init__(self) -> None:
            self.conf = _Conf()
            self.catalog = _Catalog()
            self.sparkContext = SimpleNamespace(setJobDescription=lambda _d: None)
            self.read = SimpleNamespace(schema=lambda s: _Reader(s))

        def table(self, fq: str) -> _FakeDF:
            table_calls.append(fq)
            if fq in table_error:
                raise table_error[fq]
            if fq not in tables:
                raise _FakeAnalysisException(f"Table not found: {fq}")
            return tables[fq]

        def sql(self, query: str, args: Any = None) -> _FakeDF:
            sql_calls.append((query, args))
            return sql_handler["fn"](query, args)

        def createDataFrame(self, data: list[Any], schema: Any) -> _FakeDF:
            if isinstance(schema, _FakeSchema):
                cols = [f.name for f in schema.fields]
                rows = [dict(zip(cols, tup, strict=False)) for tup in data]
                df = _FakeDF(rows=rows, schema=schema)
            else:
                cols = [part.strip().split()[0] for part in str(schema).split(",") if part.strip()]
                df = _FakeDF(rows=[], columns=cols)
            created_dfs.append(df)
            return df

    sp = _Spark()
    sp._tables = tables  # type: ignore[attr-defined]
    sp._exists = exists  # type: ignore[attr-defined]
    sp._sql_calls = sql_calls  # type: ignore[attr-defined]
    sp._table_calls = table_calls  # type: ignore[attr-defined]
    sp._exists_calls = exists_calls  # type: ignore[attr-defined]
    sp._created_dfs = created_dfs  # type: ignore[attr-defined]
    sp._dropped_views = dropped_views  # type: ignore[attr-defined]
    sp._sql_handler = sql_handler  # type: ignore[attr-defined]
    sp._table_error = table_error  # type: ignore[attr-defined]
    sp._read_calls = read_calls  # type: ignore[attr-defined]
    sp._read_handler = read_handler  # type: ignore[attr-defined]
    return sp


def _make_ctx(ns: dict[str, Any], **overrides: Any) -> Any:
    base = {
        "exec_id": "12345678-1234-1234-1234-123456789abc",
        "run_id": "run-01",
        "pl_name": "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00",
        "nb_name": "NB_TEST",
        "src_schema": "lh_vv_bronze.dbo",
        "src_tbl": "partner_raw_data",
        "run_mode": "INCREMENTAL",
        "table_filter": [],
        "overlap_minutes": 10,
        "max_parallel": 4,
        "max_retries": 1,
        "full_reload": False,
        "dry_run": False,
        "stop_on_failure": False,
        "running_timeout_minutes": 60,
        "run_params": "{}",
        "started_at": datetime(2026, 12, 29, 8, 0, 0),
        "watermark_id": "wm_test",
        "watermark_column": "EventProcessedUtcTime",
        "src_version_from": 10,
        "src_version_to": 12,
    }
    base.update(overrides)
    return ns["RunContext"](**base)


def test_i1_merge_builders_and_core_contracts_byte_identical_to_git_head() -> None:
    for rel in (
        "lakehouse/nodes/extract/extract_partner_cdc.py",
        "lakehouse/nodes/extract/extract_3p_cdc.py",
        "lakehouse/nodes/extract/extract_cms_cdc.py",
        "lakehouse/nodes/extract/extract_enrichment_cdc.py",
    ):
        cur = (ROOT / rel).read_text(encoding="utf-8")
        head = _git_head_text(rel)
        assert _fn_source(cur, "build_merge_sql") == _fn_source(head, "build_merge_sql"), rel
        assert _param_cell_source(cur) == _param_cell_source(head), rel

    partner_cur = (ROOT / "lakehouse/nodes/extract/extract_partner_cdc.py").read_text(encoding="utf-8")
    partner_head = _git_head_text("lakehouse/nodes/extract/extract_partner_cdc.py")
    assert _assign_source(partner_cur, "ORDER_ASC") == _assign_source(partner_head, "ORDER_ASC")
    assert _assign_source(partner_cur, "ORDER_DESC") == _assign_source(partner_head, "ORDER_DESC")
    assert _fn_source(partner_cur, "reject_rows") == _fn_source(partner_head, "reject_rows")

    poi_cur = (ROOT / "lakehouse/nodes/extract/extract_poi_changes.py").read_text(encoding="utf-8")
    poi_head = _git_head_text("lakehouse/nodes/extract/extract_poi_changes.py")
    assert _fn_source(poi_cur, "build_override_merge_sql") == _fn_source(poi_head, "build_override_merge_sql")
    assert _fn_source(poi_cur, "event_reject_rows") == _fn_source(poi_head, "event_reject_rows")
    assert _fn_source(poi_cur, "field_reject_rows") == _fn_source(poi_head, "field_reject_rows")
    assert _param_cell_source(poi_cur) == _param_cell_source(poi_head)

    lib_cur = (ROOT / "lakehouse/vsvn_core/extract/rawdata_lib.py").read_text(encoding="utf-8")
    lib_head = _git_head_text("lakehouse/vsvn_core/extract/rawdata_lib.py")
    for fn_name in ("current_version", "event_order", "state_order_sql"):
        assert _fn_source(lib_cur, fn_name) == _fn_source(lib_head, fn_name), fn_name
    assert _assign_source(lib_cur, "STATE_NOT_OLDER") == _assign_source(lib_head, "STATE_NOT_OLDER")


def test_i11_and_inv006_forbidden_calls_and_zero_prose_comments() -> None:
    forbidden_attrs = {"broadcast", "toPandas", "localCheckpoint", "repartition"}
    for rel in EXTRACT_MODULES:
        path = ROOT / rel
        raw = path.read_text(encoding="utf-8")
        tree = ast.parse(raw, filename=rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in forbidden_attrs, f"Forbidden .{node.func.attr}() in {rel}"
                if (
                    node.func.attr == "set"
                    and isinstance(node.func.value, ast.Attribute)
                    and node.func.value.attr == "conf"
                ):
                    raise AssertionError(f"Forbidden spark.conf.set() in {rel}")
        assert "FROM (DESCRIBE HISTORY" not in raw.upper(), rel

    findings = check_inv_006_zero_prose_comments(
        ROOT,
        python_roots=[ROOT / "lakehouse" / "vsvn_core" / "extract", ROOT / "lakehouse" / "nodes" / "extract"],
    )
    assert findings == []


def test_i11_optimal_input_partitions_boundaries() -> None:
    sp = _make_fake_spark()
    ns = _load_rawdata_lib_ns(sp)
    fn = ns["optimal_input_partitions"]
    assert fn(None) is None
    assert fn(0) == 1
    assert fn(8 * 1024 * 1024) == 1
    assert fn(8 * 1024 * 1024 + 1) == 4
    assert fn(64 * 1024 * 1024) == 4
    assert fn(64 * 1024 * 1024 + 1) == 4
    assert fn(128 * 1024 * 1024) == 4
    assert fn(128 * 1024 * 1024 + 1) == 5


def test_i7_and_f10_read_incremental_raw_empty_only_on_version_zero_files() -> None:
    sp = _make_fake_spark()
    ns = _load_rawdata_lib_ns(sp)
    raw_fq = "lh_vv_bronze.dbo.partner_raw_data"
    sp._tables[raw_fq] = _FakeDF(
        schema=_FakeSchema([("before", "string"), ("after", "string"), ("EventProcessedUtcTime", "timestamp")])
    )

    ctx_empty = _make_ctx(ns, src_detail={"location": "abfss://b@h/t", "partitionColumns": [], "minReaderVersion": 1})
    ns["delta_added_files"] = lambda _d, _f, _t: []
    df_empty = ns["read_incremental"](ctx_empty, ["before", "after"], "_raw_ingested_at")
    assert ctx_empty.raw_empty is True
    assert ctx_empty.raw_bytes == 0
    assert df_empty.columns == ["before", "after", "_raw_ingested_at"]

    ctx_small = _make_ctx(ns, src_detail={"location": "abfss://b@h/t", "partitionColumns": [], "minReaderVersion": 1})
    ns["delta_added_files"] = lambda _d, _f, _t: [("part-000.parquet", 512_000)]
    ns["read_delta_files"] = lambda _t, _loc, _p: _FakeDF(
        rows=[{"before": None, "after": "{}", "EventProcessedUtcTime": None}],
        columns=["before", "after", "EventProcessedUtcTime"],
    )
    df_small = ns["read_incremental"](ctx_small, ["before", "after"], "_raw_ingested_at")
    assert ctx_small.raw_empty is False
    assert ctx_small.raw_bytes == 512_000
    assert ("coalesce", 1) in df_small.ops

    ctx_full = _make_ctx(ns, full_reload=True)
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF(columns=["before", "after", "EventProcessedUtcTime"])
    ns["read_incremental"](ctx_full, ["before", "after"], "_raw_ingested_at")
    assert ctx_full.raw_empty is False
    assert ctx_full.raw_bytes is None

    ctx_fallback = _make_ctx(
        ns,
        allow_full_scan=True,
        src_detail={"location": "abfss://b@h/t", "partitionColumns": [], "minReaderVersion": 1},
    )

    def _raise_unsupported(_d: Any, _f: int, _t: int) -> list[Any]:
        raise ns["DeltaReadUnsupported"]("cleaned log")

    ns["delta_added_files"] = _raise_unsupported
    ns["read_incremental"](ctx_fallback, ["before", "after"], "_raw_ingested_at")
    assert ctx_fallback.read_mode == "FULL"
    assert ctx_fallback.raw_empty is False
    assert ctx_fallback.raw_bytes is None


def test_i13_and_f9_self_checks_single_row_select_and_pass_only_memoization() -> None:
    sp = _make_fake_spark()
    ns = _load_rawdata_lib_ns(sp)

    expected_utc = {f"c_{i}": exp for i, (_r, _rl, exp) in enumerate(ns["UTC_SELF_CHECK"])}
    bad_utc = dict(expected_utc, c_3=999)

    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([bad_utc])
    with pytest.raises(ns["ConfigError"], match="UTC format self-check FAIL"):
        ns["assert_utc_format"]()
    assert len(sp._sql_calls) == 1
    assert "UNION ALL" not in sp._sql_calls[0][0].upper()

    with pytest.raises(ns["ConfigError"], match="UTC format self-check FAIL"):
        ns["assert_utc_format"]()
    assert len(sp._sql_calls) == 2

    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([expected_utc])
    ns["assert_utc_format"]()
    assert len(sp._sql_calls) == 3
    ns["assert_utc_format"]()
    assert len(sp._sql_calls) == 3

    expected_rules = {
        "c_0": "12",
        "c_1": None,
        "c_2": "true",
        "c_3": "a",
        "c_4": None,
        "c_5": "true",
        "c_6": "0",
        "c_7": "true",
        "c_8": "1",
        "c_9": '[{"open_hour":9}]',
        "c_10": "true",
        "c_11": "true",
        "c_12": '{"takeout":true}',
        "c_13": "true",
    }
    sp._sql_calls.clear()
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([dict(expected_rules, c_6="99")])
    with pytest.raises(ns["ConfigError"], match="rule self-check FAIL"):
        ns["assert_rule_sql"]()
    assert len(sp._sql_calls) == 1
    assert "UNION ALL" not in sp._sql_calls[0][0].upper()

    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([expected_rules])
    ns["assert_rule_sql"]()
    assert len(sp._sql_calls) == 2
    ns["assert_rule_sql"]()
    assert len(sp._sql_calls) == 2


def test_i14_and_f5_ctrl_schema_cache_refresh_and_stale_write_rebuild() -> None:
    sp = _make_fake_spark()
    ns = _load_rawdata_lib_ns(sp)

    wm_fq = ns["T_WATERMARK"]
    log_tbl_fq = ns["T_LOG_TABLE_RUN"]
    slv_fq = "lh_vv_silver.dbo.slv_pn_products"
    sp._tables[wm_fq] = _FakeDF(schema=_FakeSchema([("watermark_id", "string"), ("last_src_table_id", "string")]))
    sp._tables[slv_fq] = _FakeDF(schema=_FakeSchema([("ID", "string")]))

    assert ns["watermark_has"]("last_src_table_id") is True
    assert ns["watermark_has"]("LAST_SRC_TABLE_ID") is False
    assert sp._table_calls.count(wm_fq) == 2

    sp._tables[wm_fq] = _FakeDF(
        schema=_FakeSchema([("watermark_id", "string"), ("last_src_table_id", "string"), ("lock_exec_id", "string")])
    )
    assert ns["watermark_has"]("lock_exec_id") is True
    assert sp._table_calls.count(wm_fq) == 3
    assert ns["watermark_has"]("lock_exec_id") is True
    assert sp._table_calls.count(wm_fq) == 3

    assert ns["table_has"](wm_fq, "LOCK_EXEC_ID") is True
    assert sp._table_calls.count(wm_fq) == 3

    assert ns["table_has"](slv_fq, "id") is True
    assert ns["table_has"](slv_fq, "id") is True
    assert sp._table_calls.count(slv_fq) == 2

    sp._tables[log_tbl_fq] = _FakeDF(schema=_FakeSchema([("exec_id", "string")]))
    ns["_ctrl_table_schema"](log_tbl_fq)
    sp._tables[log_tbl_fq] = _FakeDF(schema=_FakeSchema([("exec_id", "string"), ("trg_tbl", "string")]))

    orig_create = sp.createDataFrame
    attempt = {"n": 0}

    def _inject_first_write_failure(data: list[Any], schema: Any) -> _FakeDF:
        df = orig_create(data, schema)
        attempt["n"] += 1
        if attempt["n"] == 1:
            df.write_error = _FakeAnalysisException("schema mismatch")
        return df

    sp.createDataFrame = _inject_first_write_failure
    ns["append_rows"](log_tbl_fq, [{"exec_id": "e1", "trg_tbl": "slv_pn_products"}])
    assert attempt["n"] == 2
    assert ("coalesce", 1) in sp._created_dfs[-1].ops
    assert sp._created_dfs[-1].saved_to == [log_tbl_fq]


def test_i5_and_f1_ensure_target_and_run_merge_self_probe_and_fallbacks() -> None:
    sp = _make_fake_spark()
    history_calls: list[str] = []
    history_rows: dict[str, list[dict[str, Any]]] = {}

    class _FakeDelta:
        @staticmethod
        def forName(_sp: Any, tbl: str) -> Any:
            def _history(n: int) -> _FakeDF:
                history_calls.append(f"{tbl}:{n}")
                return _FakeDF(rows=history_rows.get(tbl, [{"version": 5}]))

            return SimpleNamespace(history=_history)

    ns = _load_rawdata_lib_ns(sp, fake_delta_cls=_FakeDelta)
    col_spec = ns["ColumnSpec"](
        name="id",
        json_path="id",
        data_type="string",
        convert_rule="NONE",
        is_key=True,
        key_order=1,
        is_toast=False,
        column_order=1,
    )
    spec = ns["TableSpec"](
        trg_schema="lh_vv_silver.dbo",
        trg_tbl="slv_pn_products",
        src_object_schema="public",
        src_object="products",
        priority=1,
        columns=(col_spec,),
    )
    sp._tables[spec.fq_name] = _FakeDF(
        schema=_FakeSchema(
            [("id", "string"), ("deleted", "boolean"), ("_source_db", "string"), ("created_at", "timestamp"), ("updated_at", "timestamp")]
        )
    )
    sp._exists.add(spec.fq_name)
    assert ns["ensure_target"](spec, dry_run=False) is None
    assert sp._exists_calls == []

    missing_spec = ns["TableSpec"](
        trg_schema="lh_vv_silver.dbo",
        trg_tbl="slv_new",
        src_object_schema="public",
        src_object="new_tbl",
        priority=1,
        columns=(col_spec,),
    )
    assert ns["ensure_target"](missing_spec, dry_run=True) == "tạo bảng mới"
    assert sp._exists_calls == [missing_spec.fq_name]

    src_df = _FakeDF(rows=[{"id": "1"}], columns=["id"])
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([{"num_inserted_rows": 3, "num_updated_rows": 7}])
    ins1, upd1 = ns["run_merge"](src_df, spec.fq_name, lambda t, v: f"MERGE INTO {t} USING {v}", "_v_12345678_a")
    assert (ins1, upd1) == (3, 7)
    assert history_calls == [f"{spec.fq_name}:1"]

    ins2, upd2 = ns["run_merge"](src_df, spec.fq_name, lambda t, v: f"MERGE INTO {t} USING {v}", "_v_12345678_b")
    assert (ins2, upd2) == (3, 7)
    assert history_calls == [f"{spec.fq_name}:1"]

    history_rows[spec.fq_name] = [
        {"version": 7, "operation": "MERGE", "operationMetrics": {"numTargetRowsInserted": "2", "numTargetRowsUpdated": "4"}}
    ]
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([{}])
    ins3, upd3 = ns["run_merge"](src_df, spec.fq_name, lambda t, v: f"MERGE INTO {t} USING {v}", "_v_12345678_c")
    assert (ins3, upd3) == (2, 4)
    assert id(sp) not in ns["_MERGE_DIRECT_METRICS_OK"]
    assert history_calls[-1] == f"{spec.fq_name}:10"


def test_i9_and_f6_prefetched_lock_advisory_and_single_consumption() -> None:
    sp = _make_fake_spark()
    ns = _load_rawdata_lib_ns(sp)
    wm_fq = ns["T_WATERMARK"]
    sp._tables[wm_fq] = _FakeDF(
        schema=_FakeSchema(
            [
                ("watermark_id", "string"),
                ("watermark_column", "string"),
                ("watermark_value", "timestamp"),
                ("last_src_version", "bigint"),
                ("last_src_table_id", "string"),
                ("lock_exec_id", "string"),
                ("lock_at", "timestamp"),
            ]
        )
    )

    ctx_held = _make_ctx(ns)
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF(
        [
            {
                "watermark_id": "wm_1",
                "watermark_column": "EventProcessedUtcTime",
                "watermark_value": None,
                "last_src_version": 10,
                "last_src_table_id": "tid-1",
                "lock_exec_id": "other-exec",
                "lock_at": datetime(2026, 12, 29, 8, 0, 0),
                "_lock_expired": False,
            }
        ]
    )
    ns["load_watermark"](ctx_held)
    sp._sql_calls.clear()
    acquired, holder = ns["acquire_lock"](ctx_held)
    assert acquired is False
    assert "other-exec" in str(holder)
    assert sp._sql_calls == []
    assert ctx_held._prefetched_lock is None

    updates: list[Any] = []

    class _LockDelta:
        @staticmethod
        def forName(_sp: Any, _tbl: str) -> Any:
            return SimpleNamespace(update=lambda cond, vals: updates.append((cond, vals)))

    ns2 = _load_rawdata_lib_ns(sp, fake_delta_cls=_LockDelta)
    sp._tables[wm_fq] = sp._tables[wm_fq]
    ctx_free = _make_ctx(ns2)
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF(
        [
            {
                "watermark_id": "wm_1",
                "watermark_column": "EventProcessedUtcTime",
                "watermark_value": None,
                "last_src_version": 10,
                "last_src_table_id": "tid-1",
                "lock_exec_id": None,
                "lock_at": None,
                "_lock_expired": True,
            }
        ]
    )
    ns2["load_watermark"](ctx_free)
    sp._sql_calls.clear()

    def _post_update_sql(q: str, _a: Any = None) -> _FakeDF:
        if "FROM lh_vv_ctrl.dbo.ctrl_mng_watermark" in q:
            return _FakeDF([{"lock_exec_id": ctx_free.exec_id, "lock_at": datetime(2026, 12, 29, 8, 1, 0), "expired": False}])
        return _FakeDF([])

    sp._sql_handler["fn"] = _post_update_sql
    ok, err = ns2["acquire_lock"](ctx_free)
    assert (ok, err) == (True, None)
    assert len(updates) == 1
    assert sum(1 for q, _ in sp._sql_calls if "ctrl_mng_watermark" in q) == 1


def test_i2_i3_i8_i12_state_pruning_target_batch_check_and_control_merge_unpersist() -> None:
    sp = _make_fake_spark()
    merged_targets: list[str] = []
    fail_merge = {"raise": False}

    class _StateDelta:
        @staticmethod
        def forName(_sp: Any, tbl: str) -> Any:
            class _Builder:
                def alias(self, _a: str) -> _Builder:
                    return self

                def merge(self, _src: Any, _cond: str) -> _Builder:
                    return self

                def whenMatchedUpdateAll(self, condition: Any = None) -> _Builder:
                    _ = condition
                    return self

                def whenMatchedUpdate(self, set: Any = None) -> _Builder:
                    _ = set
                    return self

                def whenNotMatchedInsertAll(self) -> _Builder:
                    return self

                def execute(self) -> None:
                    if fail_merge["raise"]:
                        raise RuntimeError("boom")
                    merged_targets.append(tbl)

            return _Builder()

    ns = _load_rawdata_lib_ns(sp, fake_delta_cls=_StateDelta)
    col_spec = ns["ColumnSpec"]("id", "id", "string", "NONE", True, 1, False, 1)
    s1 = ns["TableSpec"]("lh_vv_silver.dbo", "slv_a", None, "$", 1, (col_spec,), load_mode="DOC")
    s2 = ns["TableSpec"]("lh_vv_silver.dbo", "slv_b", None, "$", 1, (col_spec,), load_mode="DOC")

    sp._tables[ns["T_CDC_STATE"]] = _FakeDF(rows=[], columns=["trg_schema", "trg_tbl", "entity_key", "src_tbl"])
    ctx_clean = _make_ctx(ns, src_tbl="cms_raw_data")
    st_clean = ns["load_state"]([s1], src_tbl="cms_raw_data", ctx=ctx_clean)
    assert ctx_clean._prune_by_src is True
    assert any("src_tbl" in val for op, val in st_clean.ops if op == "where")
    assert not any("concat_ws" in val for op, val in st_clean.ops if op == "where")

    sp._tables[ns["T_CDC_STATE"]] = _FakeDF(
        rows=[{"trg_schema": "lh_vv_silver.dbo", "trg_tbl": "slv_a", "entity_key": "k1", "src_tbl": "other_src"}],
        columns=["trg_schema", "trg_tbl", "entity_key", "src_tbl"],
    )
    ctx_cross = _make_ctx(ns, src_tbl="cms_raw_data")
    st_cross = ns["load_state"]([s1], src_tbl="cms_raw_data", ctx=ctx_cross)
    assert ctx_cross._prune_by_src is False
    assert not any("col(src_tbl) == lit('cms_raw_data')" in val for op, val in st_cross.ops if op == "where")

    typed_df = _FakeDF(rows=[{"_entity_key": "k1"}], columns=["_entity_key"])
    cached: list[_FakeDF] = []
    pruned = ns["prune_table_state"](s1, typed_df, st_clean, cached, row_bound=10)
    assert pruned is not None
    assert len(cached) == 2
    assert all(df.persisted for df in cached)
    assert any(op == "join" and val[0] == "left_semi" for op, val in pruned.ops)

    sp._exists.update({s1.fq_name})

    def _union_with_missing_tbl(q: str, _a: Any = None) -> _FakeDF:
        if "`slv_b`" in q:
            raise _FakeAnalysisException("TABLE_OR_VIEW_NOT_FOUND: slv_b")
        return _FakeDF([{"trg_schema": "lh_vv_silver.dbo", "trg_tbl": "slv_a"}])

    sp._sql_handler["fn"] = _union_with_missing_tbl
    sp._tables[ns["T_CDC_STATE"]] = _FakeDF(
        rows=[{"trg_schema": "lh_vv_silver.dbo", "trg_tbl": "slv_b", "src_tbl": "cms_raw_data"}],
        columns=["trg_tbl", "src_tbl", "trg_schema"],
    )
    info = ns["check_nonempty_targets"]([s1, s2], src_tbl="cms_raw_data", ctx=_make_ctx(ns, src_tbl="cms_raw_data"))
    assert info[("lh_vv_silver.dbo", "slv_a")] == (True, False, False)
    assert info[("lh_vv_silver.dbo", "slv_b")] == (False, False, True)

    def _boom_sql(_q: str, _a: Any = None) -> _FakeDF:
        raise RuntimeError("broken view")

    sp._sql_handler["fn"] = _boom_sql
    deferred = ns["check_nonempty_targets"]([s1, s2], src_tbl="cms_raw_data", ctx=_make_ctx(ns, src_tbl="cms_raw_data"))
    assert deferred == {("lh_vv_silver.dbo", "slv_a"): None, ("lh_vv_silver.dbo", "slv_b"): None}

    st_part = _FakeDF(rows=[{c: "x" for c in ns["STATE_COLUMNS"]}], columns=ns["STATE_COLUMNS"])
    r_ok = ns["TableResult"](spec=s1, status="SUCCESS", applicable_rows=5, entity_rows=5, state_df=st_part)
    ns["commit_state"]([r_ok], src_tbl="cms_raw_data")
    assert ns["T_CDC_STATE"] in merged_targets

    rej_part = _FakeDF(rows=[{"event_hash": "h1"}, {"event_hash": "h1"}], columns=["event_hash"])
    fail_merge["raise"] = True
    created_sources: list[_FakeDF] = []
    orig_persist = _FakeDF.persist

    def _track_persist(self: _FakeDF, level: Any = None) -> _FakeDF:
        created_sources.append(self)
        return orig_persist(self, level)

    _FakeDF.persist = _track_persist  # type: ignore[method-assign]
    try:
        with pytest.raises(RuntimeError, match="boom"):
            ns["merge_rejects"]([rej_part], note="t", src_tbl="cms_raw_data", row_bound=2)
    finally:
        _FakeDF.persist = orig_persist  # type: ignore[method-assign]
    assert created_sources and created_sources[-1].unpersisted is True
    op_names = [op for op, _ in created_sources[-1].ops]
    assert op_names.index("dropDuplicates") < op_names.index("coalesce") < op_names.index("persist")
    assert len(created_sources[-1].rows) == 1


def _load_extract_node_ns(rel_path: str, lib_ns: dict[str, Any]) -> dict[str, Any]:
    raw = (ROOT / rel_path).read_text(encoding="utf-8")
    tree = ast.parse(raw)
    body: list[ast.stmt] = []
    for node in tree.body:
        if _is_pyspark_import_stmt(node):
            continue
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "RUN_SUMMARY" in targets or "_summary_json" in targets:
                break
        body.append(node)
    mod = ast.Module(body=body, type_ignores=[])
    ns = dict(lib_ns)

    class _FakeWindowSpec:
        def orderBy(self, *_c: Any) -> _FakeWindowSpec:
            return self

        def rowsBetween(self, *_b: Any) -> _FakeWindowSpec:
            return self

    ns["Window"] = SimpleNamespace(
        partitionBy=lambda *_c: _FakeWindowSpec(),
        unboundedPreceding=-1,
        currentRow=0,
    )
    exec(compile(mod, rel_path, "exec"), ns)  # noqa: S102
    return ns


def test_i7_raw_empty_fast_path_across_all_five_extract_notebooks() -> None:
    sp = _make_fake_spark()
    lib_ns = _load_rawdata_lib_ns(sp)
    appended_logs: list[tuple[str, list[dict[str, Any]]]] = []
    lib_ns["append_rows"] = lambda tbl, rows: appended_logs.append((tbl, rows))

    c_id = lib_ns["ColumnSpec"]("id", "id", "string", "NONE", True, 1, False, 1)
    s_pn = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_pn_products", "public", "products", 1, (c_id,))

    pn_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_partner_cdc.py", lib_ns)
    ctx_pn = _make_ctx(lib_ns, raw_empty=True, raw_bytes=0, read_mode="VERSION")
    pn_ns["read_raw"] = lambda _ctx: _FakeDF([])
    out_pn = lib_ns["RunOutcome"]()
    pn_ns["process_run"](ctx_pn, [s_pn], {("public", "products")}, out_pn)
    assert out_pn.status == "NO_DATA"
    assert out_pn.profile == lib_ns["Profile"]()
    assert [r.status for r in out_pn.results] == ["NO_DATA"]
    assert len(appended_logs) == 1 and len(appended_logs[0][1]) == 1

    appended_logs.clear()
    tp_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_3p_cdc.py", lib_ns)
    c_poi = lib_ns["ColumnSpec"]("poi_id", "_doc.source_name,_doc.source_id", "string", "HASH_MD5_UUID", True, 1, False, 1)
    s_3p_child = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_3p_poi_review", None, "reviews", 1, (c_poi,), load_mode="DOC_ARRAY")
    s_3p_poi = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_3p_poi", None, "$", 1, (c_poi,), load_mode="DOC")
    tp_ns["poi_owner_snapshot"] = lambda _s: (
        _FakeDF([{"_k": "p1", "_owner": "google"}, {"_k": "p2", "_owner": "google"}], ["_k", "_owner"]),
        42,
    )
    tp_ns["read_raw"] = lambda _c, _cols: _FakeDF([])
    ctx_3p = _make_ctx(lib_ns, src_tbl="brz_3rd_crawler_poi_stream", raw_empty=True, raw_bytes=0, read_mode="VERSION")
    out_3p = lib_ns["RunOutcome"]()
    tp_ns["process_run"](ctx_3p, [s_3p_child, s_3p_poi], out_3p)
    assert out_3p.status == "NO_DATA"
    assert [r.spec.trg_tbl for r in out_3p.results] == ["slv_3p_poi", "slv_3p_poi_review"]
    assert out_3p.extra == {
        "sgm_valid": 0,
        "google_owned_stored": 2,
        "google_owned_in_run": 0,
        "google_priority_skipped": 0,
        "takeover_enabled": True,
        "takeover_poi": 0,
        "poi_owner_version": 42,
        "takeover_deferred": 0,
        "watch": {"unmapped_top_keys": {}, "mapped_heads_missing": {}},
        "docs_by_table": {"slv_3p_poi_review": 0, "slv_3p_poi": 0},
        "bad_shape": {},
    }

    appended_logs.clear()
    cms_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_cms_cdc.py", lib_ns)
    c_doc = lib_ns["ColumnSpec"]("document_id", "documentId", "string", "NONE", True, 1, False, 1)
    c_loc = lib_ns["ColumnSpec"]("locale", "locale", "string", "NONE", True, 2, False, 2)
    s_cms = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_cms_blog", None, "$", 1, (c_doc, c_loc), load_mode="DOC")
    cms_ns["read_raw"] = lambda _c, _cols: _FakeDF(columns=["raw_payload", "event_id", "source_name", "_crawled_at"])
    cms_ns["classify_docs"] = lambda _r, fields: _FakeDF(columns=[f"_b__{f}" for f in fields])
    ctx_cms = _make_ctx(lib_ns, src_tbl="cms_raw_data", raw_empty=True, raw_bytes=0, read_mode="VERSION")
    out_cms = lib_ns["RunOutcome"]()
    cms_ns["process_run"](ctx_cms, [s_cms], out_cms)
    assert out_cms.status == "NO_DATA"
    assert "null_locale_rows" in out_cms.extra
    assert all(v == 0 for v in out_cms.extra["null_locale_rows"].values())

    s_cms_no_loc = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_cms_blog", None, "$", 1, (c_doc,), load_mode="DOC")
    out_cms_no_loc = lib_ns["RunOutcome"]()
    cms_ns["process_run"](ctx_cms, [s_cms_no_loc], out_cms_no_loc)
    assert "null_locale_rows" not in out_cms_no_loc.extra

    appended_logs.clear()
    enr_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_enrichment_cdc.py", lib_ns)
    s_enr = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_enr_poi_destination", None, "$", 1, (c_id,), load_mode="DOC")
    enr_ns["read_raw"] = lambda _c, _cols: _FakeDF([])
    ctx_enr = _make_ctx(lib_ns, src_tbl="brz_enrichment_result", raw_empty=True, raw_bytes=0, read_mode="VERSION")
    out_enr = lib_ns["RunOutcome"]()
    enr_ns["process_run"](ctx_enr, [s_enr], out_enr)
    assert out_enr.status == "NO_DATA"
    assert out_enr.extra == {
        "watch": {"unmapped_top_keys": {}, "mapped_heads_missing": {}},
        "docs_by_table": {"slv_enr_poi_destination": 0},
        "bad_shape": {},
    }

    appended_logs.clear()
    poi_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_poi_changes.py", lib_ns)
    poi_ns["read_raw"] = lambda _c: _FakeDF([])
    ctx_poi = _make_ctx(lib_ns, src_tbl="brz_poi_changes_events_ver2", raw_empty=True, raw_bytes=0, read_mode="VERSION")
    out_poi = lib_ns["RunOutcome"]()
    poi_ns["process_run"](ctx_poi, out_poi)
    assert out_poi.status == "NO_DATA"
    assert out_poi.profile.watermark_to is None
    assert "ignored_non_gold_fields" not in out_poi.extra
    assert len(appended_logs) == 1


def test_i10_and_i6_doc_array_keeps_count_distinct_and_enrichment_delete_gate() -> None:
    sp = _make_fake_spark()
    lib_ns = _load_rawdata_lib_ns(sp)
    tp_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_3p_cdc.py", lib_ns)

    c_poi = lib_ns["ColumnSpec"]("poi_id", "_doc.source_name,_doc.source_id", "string", "HASH_MD5_UUID", True, 1, False, 1)
    s_doc = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_3p_poi", None, "$", 1, (c_poi,), load_mode="DOC")
    s_arr = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_3p_poi_review", None, "reviews", 1, (c_poi,), load_mode="DOC_ARRAY")

    captured_aggs: list[tuple[str, ...]] = []

    class _AggDF(_FakeDF):
        def agg(self, *exprs: Any) -> _FakeDF:
            captured_aggs.append(tuple(repr(e) for e in exprs))
            return _FakeDF(
                [
                    {
                        "input_rows": 1,
                        "rejected_rows": 0,
                        "stale_rows": 0,
                        "applicable_rows": 0,
                        "entity_rows": 0,
                    }
                ]
            )

    prune_bounds_seen: list[int | None] = []
    tp_ns["ensure_target"] = lambda _s, _d: None
    tp_ns["build_table_typed"] = lambda _s, _d: _AggDF(rows=[{"_entity_key": "p1"}], columns=["_entity_key"])
    tp_ns["prune_table_state"] = lambda _s, _t, _st, _c, b: (prune_bounds_seen.append(b) and None)
    tp_ns["attach_table_state"] = lambda typed, _st: typed

    ctx = _make_ctx(lib_ns, src_tbl="brz_3rd_crawler_poi_stream", dry_run=True)
    res_doc = lib_ns["TableResult"](spec=s_doc, wave=1)
    tp_ns["_run_table"](res_doc, _FakeDF([]), None, ctx, row_bound=5, target_info={("lh_vv_silver.dbo", "slv_3p_poi"): (True, False, False)})
    assert any("collect_set" in e for e in captured_aggs[-1])

    res_arr = lib_ns["TableResult"](spec=s_arr, wave=1)
    tp_ns["_run_table"](res_arr, _FakeDF([]), None, ctx, row_bound=5, target_info={("lh_vv_silver.dbo", "slv_3p_poi_review"): (True, False, False)})
    assert any("countDistinct" in e for e in captured_aggs[-1])
    assert not any("collect_set" in e for e in captured_aggs[-1])
    assert prune_bounds_seen == [5, 5]

    enr_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_enrichment_cdc.py", lib_ns)
    enr_ns["append_rows"] = lambda _t, _r: None
    enr_ns["read_raw"] = lambda _c, _cols: _FakeDF([{"data": "{}"}], ["data"])
    enr_ns["classify_docs"] = lambda _r, _f: _FakeDF([{"_status": "VALID"}], ["_status"])
    enr_ns["profile_docs"] = lambda _c, specs: (
        lib_ns["Profile"](read_rows=1, valid_rows=1),
        {s.trg_tbl: 0 for s in specs},
        {"unmapped_top_keys": {}, "mapped_heads_missing": {}},
        {},
    )
    s_enr = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_enr_poi_destination", None, "$", 1, (c_poi,), load_mode="DOC")

    sp._tables[lib_ns["T_CDC_STATE"]] = _FakeDF(rows=[], columns=["src_tbl", "cdc_ts_ms"])
    sp._sql_calls.clear()
    enr_ns["process_run"](_make_ctx(lib_ns, src_tbl="brz_enrichment_result"), [s_enr], lib_ns["RunOutcome"]())
    assert not any("DELETE FROM" in q for q, _ in sp._sql_calls)

    sp._tables[lib_ns["T_CDC_STATE"]] = _FakeDF(
        rows=[{"src_tbl": "brz_enrichment_result", "cdc_ts_ms": 1700000000000}],
        columns=["src_tbl", "cdc_ts_ms"],
    )
    sp._sql_calls.clear()
    enr_ns["process_run"](_make_ctx(lib_ns, src_tbl="brz_enrichment_result"), [s_enr], lib_ns["RunOutcome"]())
    assert any("DELETE FROM" in q for q, _ in sp._sql_calls)


def test_build_fabric_compiles_all_notebooks_with_valid_ast(tmp_path: Path) -> None:
    built = build_all_fabric_notebooks(ROOT, out_dir=tmp_path)
    by_name = {p.name: p for p in built}
    expected_extracts = {
        "NB_LIB_EXTRACT_RAWDATA.ipynb",
        "NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV.ipynb",
        "NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.ipynb",
        "NB_EXTRACT_CMS_CDC_BRZ_TO_SLV.ipynb",
        "NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.ipynb",
        "NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV.ipynb",
    }
    assert expected_extracts.issubset(by_name)


def test_review_r1_subset_probe_poisoning_and_row_level_state_pruning() -> None:
    sp = _make_fake_spark()
    ns = _load_rawdata_lib_ns(sp)
    col_spec = ns["ColumnSpec"]("id", "id", "string", "NONE", True, 1, False, 1)
    s_populated = ns["TableSpec"]("lh_vv_silver.dbo", "slv_populated", None, "$", 1, (col_spec,), load_mode="DOC")
    s_empty = ns["TableSpec"]("lh_vv_silver.dbo", "slv_empty_new", None, "$", 1, (col_spec,), load_mode="DOC")
    s_alt_schema = ns["TableSpec"]("lh_vv_silver.alt", "slv_populated", None, "$", 1, (col_spec,), load_mode="DOC")

    sp._exists.update({s_populated.fq_name, s_empty.fq_name, s_alt_schema.fq_name})
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([{"trg_schema": "lh_vv_silver.dbo", "trg_tbl": "slv_populated"}])
    sp._tables[ns["T_CDC_STATE"]] = _FakeDF(
        rows=[
            {
                "trg_schema": "lh_vv_silver.dbo",
                "trg_tbl": "slv_populated",
                "entity_key": "k_cross",
                "src_tbl": "legacy_other_src",
                "cdc_ts_ms": 100,
                "cdc_lsn": None,
                "raw_ingested_at": None,
                "is_deleted": False,
                "cdc_op": "e1",
            },
            {
                "trg_schema": "lh_vv_silver.dbo",
                "trg_tbl": "slv_populated",
                "entity_key": "k_null_src",
                "src_tbl": None,
                "cdc_ts_ms": 200,
                "cdc_lsn": None,
                "raw_ingested_at": None,
                "is_deleted": False,
                "cdc_op": "e2",
            },
            {
                "trg_schema": "lh_vv_silver.dbo",
                "trg_tbl": "slv_populated",
                "entity_key": "k_same_src",
                "src_tbl": "cms_raw_data",
                "cdc_ts_ms": 300,
                "cdc_lsn": None,
                "raw_ingested_at": None,
                "is_deleted": False,
                "cdc_op": "e3",
            },
            {
                "trg_schema": "lh_vv_silver.alt",
                "trg_tbl": "slv_populated",
                "entity_key": "k_alt",
                "src_tbl": "cms_raw_data",
                "cdc_ts_ms": 400,
                "cdc_lsn": None,
                "raw_ingested_at": None,
                "is_deleted": False,
                "cdc_op": "e4",
            },
        ],
        columns=["trg_schema", "trg_tbl", "entity_key", "src_tbl", "cdc_ts_ms", "cdc_lsn", "raw_ingested_at", "is_deleted", "cdc_op"],
    )

    shared_ctx = _make_ctx(ns, src_tbl="cms_raw_data")
    target_info = ns["check_nonempty_targets"]([s_populated, s_empty, s_alt_schema], src_tbl="cms_raw_data", ctx=shared_ctx)
    assert target_info[("lh_vv_silver.dbo", "slv_populated")] == (True, False, False)
    assert target_info[("lh_vv_silver.dbo", "slv_empty_new")] == (True, True, False)
    assert target_info[("lh_vv_silver.alt", "slv_populated")] == (True, True, True)
    assert shared_ctx._prune_by_src is False

    loaded = ns["load_state"]([s_populated, s_empty], src_tbl="cms_raw_data", ctx=shared_ctx)
    assert {r["_st_key"] for r in loaded.rows} == {"k_cross", "k_null_src", "k_same_src"}

    enr_loaded = ns["load_enrichment_state"]([s_populated, s_empty], src_tbl="cms_raw_data", ctx=shared_ctx)
    assert {r["_st_key"] for r in enr_loaded.rows} == {"k_cross", "k_null_src", "k_same_src"}

    subset_ctx = _make_ctx(ns, src_tbl="cms_raw_data")
    st_sub = ns["load_state"]([s_empty], src_tbl="cms_raw_data", ctx=subset_ctx)
    assert subset_ctx._prune_by_src is True
    assert st_sub.rows == []
    st_sup = ns["load_state"]([s_empty, s_populated], src_tbl="cms_raw_data", ctx=subset_ctx)
    assert subset_ctx._prune_by_src is False
    assert {r["_st_key"] for r in st_sup.rows} == {"k_cross", "k_null_src", "k_same_src"}

    typed = _FakeDF(
        rows=[{"_entity_key": "k_cross"}, {"_entity_key": None}, {"_entity_key": "unseen"}],
        columns=["_entity_key"],
    )
    cached_list: list[_FakeDF] = []
    pruned = ns["prune_table_state"](s_populated, typed, st_sup, cached_list, row_bound=3)
    assert pruned is not None
    assert [r["_st_key"] for r in pruned.rows] == ["k_cross"]
    keep_df = _FakeDF(rows=[{"_entity_key": "k_cross"}], columns=["_entity_key"])
    cached_list.append(keep_df)
    ns["release_cached_frames"](cached_list, keep=(keep_df,))
    assert cached_list == [keep_df]
    assert pruned.unpersisted is True

    empty_keys_typed = _FakeDF(rows=[{"_entity_key": None}], columns=["_entity_key"])
    cached_empty: list[_FakeDF] = []
    pruned_empty = ns["prune_table_state"](s_populated, empty_keys_typed, st_sup, cached_empty, row_bound=1)
    assert pruned_empty is not None and pruned_empty.rows == []

    cached_big: list[_FakeDF] = []
    pruned_big = ns["prune_table_state"](s_populated, typed, st_sup, cached_big, row_bound=ns["MICRO_BATCH_MAX_ROWS"] + 1)
    assert cached_big == []
    assert pruned_big is not None and {r["_st_key"] for r in pruned_big.rows} == {"k_cross", "k_null_src", "k_same_src"}

    orig_table = sp.table

    def _broken_state_table(name: str) -> _FakeDF:
        if name == ns["T_CDC_STATE"]:
            raise RuntimeError("delta metadata timeout")
        return orig_table(name)

    sp.table = _broken_state_table  # type: ignore[method-assign]
    err_ctx = _make_ctx(ns, src_tbl="cms_raw_data")
    assert ns["_can_prune_state_by_src"]([s_populated], "cms_raw_data", err_ctx) is False
    assert err_ctx._prune_by_src is False


def test_review_r1_3p_large_batch_no_collect_set_enrichment_retry_and_poi_merge_overrides() -> None:
    sp = _make_fake_spark()
    retry_attempts = {"hist": 0, "del": 0}

    class _RetryDelta:
        @staticmethod
        def forName(_sp: Any, tbl: str) -> Any:
            def _history(_n: int) -> _FakeDF:
                if _n == 10:
                    retry_attempts["hist"] += 1
                    if retry_attempts["hist"] == 1:
                        raise RuntimeError("ConcurrentAppendException: retry me")
                return _FakeDF(
                    rows=[
                        {
                            "version": 8 if _n == 1 else 9,
                            "operation": "MERGE",
                            "operationMetrics": {"numTargetRowsInserted": "4", "numTargetRowsUpdated": "6"},
                        }
                    ]
                )

            class _MergeBuilder:
                def alias(self, _a: str) -> _MergeBuilder:
                    return self

                def merge(self, _s: Any, _c: str) -> _MergeBuilder:
                    return self

                def whenMatchedDelete(self) -> _MergeBuilder:
                    return self

                def execute(self) -> None:
                    return None

            mb = _MergeBuilder()
            return SimpleNamespace(history=_history, alias=mb.alias)

    lib_ns = _load_rawdata_lib_ns(sp, fake_delta_cls=_RetryDelta)
    lib_ns["time"].sleep = lambda _s: None
    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([{}])
    ins, upd = lib_ns["run_merge"](
        _FakeDF([{"id": "1"}], ["id"]),
        "lh_vv_silver.dbo.slv_pn_products",
        lambda t, v: f"MERGE INTO {t} USING {v}",
        "_v_retry_hist",
    )
    assert (ins, upd) == (4, 6)
    assert retry_attempts["hist"] == 2

    tp_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_3p_cdc.py", lib_ns)
    c_poi = lib_ns["ColumnSpec"]("poi_id", "_doc.source_name,_doc.source_id", "string", "HASH_MD5_UUID", True, 1, False, 1)
    s_3p = lib_ns["TableSpec"]("lh_vv_silver.dbo", "slv_3p_poi", None, "$", 1, (c_poi,), load_mode="DOC")
    tp_ns["poi_owner_snapshot"] = lambda _s: (_FakeDF([], ["_k", "_owner"]), 10)
    tp_ns["read_raw"] = lambda _c, _cols: _FakeDF([{"raw": "1"}], ["raw"])
    tp_ns["profile_docs"] = lambda _c, specs: (
        lib_ns["Profile"](read_rows=60000, valid_rows=60000),
        {s.trg_tbl: 0 for s in specs},
        {"unmapped_top_keys": {}, "mapped_heads_missing": {}},
        {},
    )
    tp_ns["append_rows"] = lambda _t, _r: None

    pre_aggs_seen: list[tuple[str, ...]] = []

    class _LargePreDF(_FakeDF):
        def agg(self, *exprs: Any) -> _FakeDF:
            expr_reprs = tuple(repr(e) for e in exprs)
            pre_aggs_seen.append(expr_reprs)
            if any("raw_total" in r for r in expr_reprs):
                return _FakeDF(
                    [
                        {
                            "raw_total": 60000,
                            "valid_total": 60000,
                            "sgm_valid": 0,
                            "google_valid": 60000,
                        }
                    ]
                )
            return _FakeDF([{"n": 42000}])

        def where(self, cond: Any) -> _FakeDF:
            _ = cond
            return self

        def withColumn(self, name: str, expr: Any) -> _FakeDF:
            _ = (name, expr)
            return self

    tp_ns["classify_docs"] = lambda _r, _f: _LargePreDF([{"_status": "VALID"}], ["_status"])
    out_big = lib_ns["RunOutcome"]()
    tp_ns["process_run"](_make_ctx(lib_ns, src_tbl="brz_3rd_crawler_poi_stream"), [s_3p], out_big)
    assert out_big.extra["google_owned_in_run"] == 42000
    assert not any("collect_set" in expr for call in pre_aggs_seen for expr in call)
    assert any("countDistinct" in expr for call in pre_aggs_seen for expr in call)

    enr_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_enrichment_cdc.py", lib_ns)
    enr_ns["append_rows"] = lambda _t, _r: None
    enr_ns["read_raw"] = lambda _c, _cols: _FakeDF([{"data": "{}"}], ["data"])
    enr_ns["classify_docs"] = lambda _r, _f: _FakeDF([{"_status": "VALID"}], ["_status"])
    enr_ns["profile_docs"] = lambda _c, specs: (
        lib_ns["Profile"](read_rows=1, valid_rows=1),
        {s.trg_tbl: 0 for s in specs},
        {"unmapped_top_keys": {}, "mapped_heads_missing": {}},
        {},
    )
    sp._tables[lib_ns["T_CDC_STATE"]] = _FakeDF(
        rows=[{"src_tbl": "custom_enr_stream", "cdc_ts_ms": 1700000000000}],
        columns=["src_tbl", "cdc_ts_ms"],
    )

    def _delete_retry_sql(q: str, _a: Any = None) -> _FakeDF:
        if "DELETE FROM" in q:
            retry_attempts["del"] += 1
            if retry_attempts["del"] == 1:
                raise RuntimeError("ConcurrentDeleteReadException")
        return _FakeDF([])

    sp._sql_handler["fn"] = _delete_retry_sql
    sp._sql_calls.clear()
    enr_ns["process_run"](_make_ctx(lib_ns, src_tbl="custom_enr_stream"), [s_3p], lib_ns["RunOutcome"]())
    assert retry_attempts["del"] == 2
    assert any("WHERE src_tbl = 'custom_enr_stream'" in q for q, _ in sp._sql_calls if "DELETE FROM" in q)

    poi_ns = _load_extract_node_ns("lakehouse/nodes/extract/extract_poi_changes.py", lib_ns)
    ctx_poi = _make_ctx(lib_ns, src_tbl="brz_poi_changes_events_ver2")
    bad_cand = _FakeDF(
        rows=[{"entity": "poi", "record_key": None, "field_name": "name"}],
        columns=["entity", "record_key", "field_name"],
    )
    with pytest.raises(lib_ns["ConfigError"], match="khoá grain NULL"):
        poi_ns["merge_overrides"](bad_cand, ctx_poi, skip_null_check=False)

    good_cand = _FakeDF(
        rows=[{"entity": "poi", "record_key": "p1", "field_name": "name"}],
        columns=["entity", "record_key", "field_name"],
    )
    sp._exists.add(poi_ns["TARGET_FQ"])
    lib_ns["_MERGE_DIRECT_METRICS_OK"].clear()
    poi_ver_calls: list[str] = []
    poi_ns["current_version"] = lambda fq: (poi_ver_calls.append(fq) or 5)

    sp._sql_handler["fn"] = lambda _q, _a=None: _FakeDF([{"num_inserted_rows": 2, "num_updated_rows": 3}])
    assert poi_ns["merge_overrides"](good_cand, ctx_poi, skip_null_check=True) == (2, 3)
    assert poi_ver_calls == [poi_ns["TARGET_FQ"]]
    assert id(sp) in lib_ns["_MERGE_DIRECT_METRICS_OK"]

    assert poi_ns["merge_overrides"](good_cand, ctx_poi, skip_null_check=True) == (2, 3)
    assert poi_ver_calls == [poi_ns["TARGET_FQ"]]

    def _poi_fallback_sql(q: str, _a: Any = None) -> _FakeDF:
        if q.startswith("DESCRIBE HISTORY"):
            return _FakeDF(
                [
                    {
                        "version": 8,
                        "operation": "MERGE",
                        "operationMetrics": {"numTargetRowsInserted": "5", "numTargetRowsUpdated": "1"},
                    }
                ]
            )
        return _FakeDF([{}])

    sp._sql_handler["fn"] = _poi_fallback_sql
    assert poi_ns["merge_overrides"](good_cand, ctx_poi, skip_null_check=True) == (5, 1)
    assert id(sp) not in lib_ns["_MERGE_DIRECT_METRICS_OK"]

    merged_conds: list[str] = []

    class _RunLogDelta:
        @staticmethod
        def forName(_sp: Any, _tbl: str) -> Any:
            class _Builder:
                def alias(self, _a: str) -> _Builder:
                    return self

                def merge(self, _s: Any, cond: str) -> _Builder:
                    merged_conds.append(cond)
                    return self

                def whenMatchedUpdateAll(self) -> _Builder:
                    return self

                def whenNotMatchedInsertAll(self) -> _Builder:
                    return self

                def execute(self) -> None:
                    return None

            return _Builder()

    rl_ns = _load_rawdata_lib_ns(sp, fake_delta_cls=_RunLogDelta)
    sp._tables[rl_ns["T_LOG_RUN"]] = _FakeDF(
        schema=_FakeSchema([("exec_id", "string"), ("status", "string"), ("started_at", "timestamp")])
    )
    ctx_rl = _make_ctx(rl_ns)
    rl_ns["write_run_log"](rl_ns["run_log_row"](ctx_rl, "RUNNING"))
    assert merged_conds == ["t.exec_id = s.exec_id"]

    tp_ns2 = _load_extract_node_ns("lakehouse/nodes/extract/extract_3p_cdc.py", rl_ns)
    tp_ns2["poi_owner_snapshot"] = lambda _s: (_FakeDF([{"_k": "p1", "_owner": "google"}], ["_k", "_owner"]), 10)
    raw_holder: dict[str, _FakeDF] = {}

    class _SmallPreDF(_FakeDF):
        def agg(self, *_exprs: Any) -> _FakeDF:
            return _FakeDF([{"raw_total": 1, "valid_total": 1, "sgm_valid": 1, "google_valid": 0}])

        def withColumn(self, name: str, expr: Any) -> _FakeDF:
            _ = (name, expr)
            return self

    def _fake_classify_docs(_r: Any, _f: Any) -> _FakeDF:
        df = _SmallPreDF(
            [
                {
                    "_status": "VALID",
                    "_reason": None,
                    "_doc__source_name": "sgm",
                    "_doc__source_id": "s1",
                    "_doc__identity_source": "google",
                    "_gpoi": "p1",
                }
            ]
        )
        raw_holder["df"] = df
        return df

    tp_ns2["read_raw"] = lambda _c, _cols: _FakeDF([{"raw": "1"}], ["raw"])
    tp_ns2["classify_docs"] = _fake_classify_docs
    tp_ns2["apply_source_priority"] = lambda rd, _own, _te: (rd, _FakeDF([], ["_k"]))
    raw_unpersisted_during_profile: list[bool] = []

    def _check_profile_before_unpersist(_c: Any, specs: list[Any]) -> tuple[Any, ...]:
        raw_unpersisted_during_profile.append(raw_holder["df"].unpersisted)
        p = rl_ns["Profile"](read_rows=1, valid_rows=0, ignored_rows=1)
        p.ignored_detail["GOOGLE_PRIORITY"] = {"sgm": 1}
        return (p, {s.trg_tbl: 0 for s in specs}, {"unmapped_top_keys": {}, "mapped_heads_missing": {}}, {})

    tp_ns2["profile_docs"] = _check_profile_before_unpersist
    tp_ns2["append_rows"] = lambda _t, _r: None
    out_3p2 = rl_ns["RunOutcome"]()
    tp_ns2["process_run"](_make_ctx(rl_ns, src_tbl="brz_3rd_crawler_poi_stream", raw_bytes=1024), [s_3p], out_3p2)
    assert raw_unpersisted_during_profile == [False]
    assert out_3p2.extra["google_priority_skipped"] == 1


def test_wave3_fast_delta_pin_log_parser_projected_parquet_and_fallbacks() -> None:
    sp = _make_fake_spark()
    ns = _load_rawdata_lib_ns(sp)
    raw_fq = "lh_vv_bronze.dbo.partner_raw_data"
    sp._exists.add(raw_fq)
    abfs_root = "abfss://ws@onelake.dfs.fabric.microsoft.com/lh_bronze"
    tbl_loc = f"{abfs_root}/Tables/dbo/partner_raw_data"
    log_dir = f"{tbl_loc}/_delta_log"
    tid = "65f3fbf1-a67f-4580-9e87-00cd798a2196"

    base_schema_json = {
        "type": "struct",
        "fields": [
            {"name": "before", "type": "string", "nullable": True, "metadata": {}},
            {"name": "after", "type": "string", "nullable": True, "metadata": {}},
            {"name": "source", "type": "string", "nullable": True, "metadata": {}},
            {"name": "op", "type": "string", "nullable": True, "metadata": {}},
            {"name": "EventProcessedUtcTime", "type": "timestamp", "nullable": True, "metadata": {}},
            {"name": "EventEnqueuedUtcTime", "type": "timestamp", "nullable": True, "metadata": {}},
        ],
    }
    evolved_schema_json = {
        "type": "struct",
        "fields": [
            *base_schema_json["fields"],
            {"name": "extra_col", "type": "string", "nullable": True, "metadata": {}},
        ],
    }

    fs_files: dict[str, str] = {
        f"{log_dir}/_last_checkpoint": json.dumps({"version": 59560, "size": 60000}),
    }
    for v in range(59524, 59565):
        lines = [json.dumps({"commitInfo": {"version": v}})]
        if v == 59562:
            lines.append(
                json.dumps(
                    {
                        "metaData": {
                            "id": tid,
                            "schemaString": json.dumps(evolved_schema_json),
                            "partitionColumns": [],
                            "configuration": {},
                        }
                    }
                )
            )
        if v > 59524:
            lines.append(
                json.dumps(
                    {
                        "add": {
                            "path": f"part-{v:05d}.snappy.parquet",
                            "size": 1000,
                            "dataChange": (v % 2 == 1),
                        }
                    }
                )
            )
        fs_files[f"{log_dir}/{v:020d}.json"] = "\n".join(lines) + "\n"

    exists_probes: list[str] = []
    head_probes: list[str] = []

    class _FakeFS:
        def exists(self, p: str) -> bool:
            exists_probes.append(p)
            return p in fs_files

        def head(self, p: str, max_bytes: int = 65536) -> str:
            head_probes.append(p)
            if p not in fs_files:
                raise FileNotFoundError(p)
            raw_b = fs_files[p].encode("utf-8")[:max_bytes]
            return raw_b.decode("utf-8", errors="ignore")

    ns["notebookutils"] = SimpleNamespace(fs=_FakeFS())
    desc_rows: list[dict[str, str]] = [
        {"col_name": "before", "data_type": "string"},
        {"col_name": "", "data_type": ""},
        {"col_name": "# Detailed Table Information", "data_type": ""},
        {"col_name": "Provider", "data_type": "delta"},
        {"col_name": "Location", "data_type": tbl_loc},
    ]
    sp._sql_handler["fn"] = lambda q, _a=None: _FakeDF(desc_rows) if "DESCRIBE TABLE EXTENDED" in q else _FakeDF([])

    def _parquet_reader(paths: tuple[str, ...], schema_arg: Any, _opts: dict[str, Any]) -> _FakeDF:
        if any(".checkpoint." in p for p in paths):
            return _FakeDF(
                [
                    {
                        "metaData": _FakeRow(
                            {
                                "id": tid,
                                "schemaString": json.dumps(base_schema_json),
                                "partitionColumns": [],
                                "configuration": {},
                            }
                        ),
                        "protocol": None,
                    },
                    {
                        "metaData": None,
                        "protocol": _FakeRow({"minReaderVersion": 1}),
                    },
                ]
            )
        cols = [f.name for f in schema_arg.fields] if isinstance(schema_arg, _FakeSchema) else []
        return _FakeDF(
            [{"before": None, "after": "{}", "source": "{}", "op": "c", "EventProcessedUtcTime": None}],
            columns=cols,
        )

    sp._read_handler["parquet"] = _parquet_reader
    ns["current_version"] = lambda _t: (_ for _ in ()).throw(AssertionError("Should not call current_version"))
    ns["table_detail"] = lambda _t: (_ for _ in ()).throw(AssertionError("Should not call table_detail"))

    ctx_inc = _make_ctx(ns, src_version_from=59524, src_table_id_from=tid)
    ns["pin_snapshot"](ctx_inc)
    assert ctx_inc.src_version_to == 59564
    assert ctx_inc.src_table_id == tid
    assert len(exists_probes) <= 15

    sp._read_calls.clear()
    df_inc = ns["read_incremental"](ctx_inc, ["before", "after", "source", "op"], "_raw_ingested_at")
    assert sp._table_calls == []
    assert not any(c["fmt"] == "json" for c in sp._read_calls)
    pq_calls = [c for c in sp._read_calls if c["fmt"] == "parquet"]
    assert len(pq_calls) == 1
    assert pq_calls[0]["opts"] == {"basePath": tbl_loc, "mergeSchema": "false"}
    assert len(pq_calls[0]["paths"]) == 20
    assert [f.name for f in pq_calls[0]["schema"].fields] == [
        "before",
        "after",
        "source",
        "op",
        "EventProcessedUtcTime",
    ]
    assert ctx_inc.raw_bytes == 20_000
    assert ctx_inc.raw_empty is False
    assert "_prefetched_logs" not in (ctx_inc.src_detail or {})
    assert ("coalesce", 1) in df_inc.ops

    assert (
        ns["_parse_delta_log_commits"](
            {11: json.dumps({"protocol": {"minReaderVersion": True}})}, 10, 11
        )
        is None
    )
    assert (
        ns["_parse_delta_log_commits"](
            {11: json.dumps({"add": {"path": "x.parquet", "size": "bad", "dataChange": True}})}, 10, 11
        )
        is None
    )
    oversize_line = json.dumps({"add": {"path": "big.parquet", "size": 1, "dataChange": True, "pad": "x" * 50_000}})
    fs_files[f"{log_dir}/{99999:020d}.json"] = oversize_line + "\n"
    assert ns["_fetch_delta_log_jsons"](ns["notebookutils"].fs, log_dir, 99999, 99999) is None

    ctx_nodata = _make_ctx(ns, src_version_from=59564, src_table_id_from=tid)
    ns["pin_snapshot"](ctx_nodata)
    assert ctx_nodata.src_version_to == 59564
    df_nodata = ns["read_incremental"](ctx_nodata, ["before", "after", "source", "op"], "_raw_ingested_at")
    assert ctx_nodata.raw_empty is True
    assert sp._table_calls == []
    assert df_nodata.columns == ["before", "after", "source", "op", "_raw_ingested_at"]

    fallback_hits: list[str] = []
    ns["current_version"] = lambda _t: (fallback_hits.append("cv") or 3)
    ns["table_detail"] = lambda _t: (
        fallback_hits.append("td")
        or {"id": "new-table-id", "location": tbl_loc, "partitionColumns": [], "minReaderVersion": 1}
    )
    ctx_recreated = _make_ctx(ns, src_version_from=59564, src_table_id_from="different-old-id")
    ns["pin_snapshot"](ctx_recreated)
    assert fallback_hits == ["cv", "td"]
    assert ctx_recreated.src_table_id == "new-table-id"

    with pytest.raises(ns["DeltaReadUnsupported"], match="remove dataChange=true"):
        ns["_parse_delta_log_commits"](
            {11: json.dumps({"remove": {"path": "x.parquet", "dataChange": True}})}, 10, 11
        )
    with pytest.raises(ns["DeltaReadUnsupported"], match="deletion vector"):
        ns["_parse_delta_log_commits"](
            {11: json.dumps({"add": {"path": "x.parquet", "dataChange": True, "deletionVector": {"storageType": "u"}}})},
            10,
            11,
        )

    run_order: list[str] = []
    ctx_par = _make_ctx(ns, src_version_from=59564, src_table_id_from=tid)
    ns["write_run_log"] = lambda _row: run_order.append("log")
    ns["pin_snapshot"] = lambda c: (run_order.append("pin") or setattr(c, "src_version_to", 59564))
    ns["_open_run_and_pin"](ctx_par)
    assert sorted(run_order) == ["log", "pin"]
    assert ctx_par.src_version_to == 59564

    ctx_fail_log = _make_ctx(ns, src_version_from=59564, src_table_id_from=tid)

    def _boom_log(_row: Any) -> None:
        raise RuntimeError("ctrl_log_run write failed")

    ns["write_run_log"] = _boom_log
    ns["pin_snapshot"] = lambda c: (
        setattr(c, "src_version_to", 59564),
        setattr(c, "src_table_id", tid),
        setattr(c, "src_detail", {"id": tid}),
    )
    with pytest.raises(RuntimeError, match="ctrl_log_run write failed"):
        ns["_open_run_and_pin"](ctx_fail_log)
    assert ctx_fail_log.src_version_to is None
    assert ctx_fail_log.src_table_id is None
    assert ctx_fail_log.src_detail is None

    log_succeeded: list[bool] = []
    ctx_fail_pin = _make_ctx(ns, src_version_from=59564, src_table_id_from=tid)
    ns["write_run_log"] = lambda _row: log_succeeded.append(True)

    def _boom_pin(_c: Any) -> None:
        raise RuntimeError("pin_snapshot failed")

    ns["pin_snapshot"] = _boom_pin
    with pytest.raises(RuntimeError, match="pin_snapshot failed"):
        ns["_open_run_and_pin"](ctx_fail_pin)
    assert log_succeeded == [True]

    merged_state_ops: list[tuple[Any, ...]] = []

    class _StateDelta:
        @staticmethod
        def forName(_sp: Any, _tbl: str) -> Any:
            class _Builder:
                def alias(self, _a: str) -> "_Builder":
                    return self

                def merge(self, src_df: _FakeDF, _cond: str) -> "_Builder":
                    merged_state_ops.extend(src_df.ops)
                    return self

                def whenMatchedUpdateAll(self, condition: Any = None) -> "_Builder":
                    _ = condition
                    return self

                def whenNotMatchedInsertAll(self) -> "_Builder":
                    return self

                def execute(self) -> None:
                    return None

            return _Builder()

    cs_ns = _load_rawdata_lib_ns(sp, fake_delta_cls=_StateDelta)
    assert cs_ns["FAST_LOG_MAX_COMMITS"] == 512
    assert cs_ns["FAST_POST_CKPT_MAX_COMMITS"] == 512
    spec_cs = cs_ns["TableSpec"](
        trg_schema="lh_vv_silver.dbo",
        trg_tbl="slv_pn_hotel_rate_plans",
        src_object_schema="public",
        src_object="hotel_rate_plans",
        priority=1,
        columns=(cs_ns["ColumnSpec"]("id", "id", "string", None, True, 1, False, 1),),
    )
    st_cols = list(cs_ns["STATE_COLUMNS"])
    res_dedup = cs_ns["TableResult"](
        spec=spec_cs,
        status="SUCCESS",
        applicable_rows=65_807,
        entity_rows=2_334,
        state_df=_FakeDF([{c: "x" for c in st_cols}], st_cols),
    )
    cs_ns["commit_state"]([res_dedup], src_tbl="partner_raw_data")
    assert ("coalesce", 1) in merged_state_ops

    merged_state_ops.clear()
    res_mid = cs_ns["TableResult"](
        spec=spec_cs,
        status="SUCCESS",
        applicable_rows=11_262,
        entity_rows=11_262,
        state_df=_FakeDF([{c: "x" for c in st_cols}], st_cols),
    )
    cs_ns["commit_state"]([res_mid], src_tbl="brz_enrichment_result")
    assert ("coalesce", 2) in merged_state_ops
