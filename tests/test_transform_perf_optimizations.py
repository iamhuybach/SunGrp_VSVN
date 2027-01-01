from __future__ import annotations

import ast
import hashlib
import json
import re
import sqlite3
import subprocess
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tools.check_invariants import check_inv_006_zero_prose_comments

ROOT = Path(__file__).resolve().parents[1]
SLV_GLD_LIB_PATH = ROOT / "lakehouse" / "vsvn_core" / "transform" / "slv_gld_lib.py"

BYTE_UNCHANGED_FUNCTIONS: tuple[str, ...] = (
    "sql_merge_target",
    "sql_merge_edge_wm",
    "sql_ensure_lock_row",
    "_hash_expr",
    "add_row_hash",
    "edge_status",
    "is_data_change",
    "build_dag",
    "advance_edges",
    "build_run_multiple_dag",
    "collect_outcomes",
    "find_append_marker",
)

IN_SCOPE_TRANSFORM_SOURCES: tuple[str, ...] = (
    "lakehouse/vsvn_core/transform/slv_gld_lib.py",
    "lakehouse/nodes/orchestrators/orches_slv_to_enr.py",
    "lakehouse/nodes/orchestrators/orches_slv_to_gld.py",
    "lakehouse/nodes/silver/slv_ref_dictionary_amenities.py",
    "lakehouse/nodes/silver/slv_poi_entity_non_enrich.py",
    "lakehouse/nodes/silver/slv_poi_amenity.py",
    "lakehouse/nodes/silver/slv_poi_media_info.py",
    "lakehouse/nodes/silver/slv_pn_product_sale.py",
    "lakehouse/nodes/silver/slv_pn_hotel_room_offer.py",
    "lakehouse/nodes/silver/slv_pn_hotel_rate_offer.py",
    "lakehouse/nodes/enrich/enr_poi_info.py",
    "lakehouse/nodes/enrich/enr_poi_review.py",
    "lakehouse/nodes/gold/gld_srv_poi_info.py",
    "lakehouse/nodes/gold/gld_srv_poi_multi_lang.py",
    "lakehouse/nodes/gold/gld_srv_poi_media_gallery.py",
    "lakehouse/nodes/gold/gld_srv_poi_review.py",
    "lakehouse/nodes/gold/gld_srv_poi_amenity.py",
    "lakehouse/nodes/gold/gld_srv_product_offer.py",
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


def _is_pyspark_import_stmt(node: ast.stmt) -> bool:
    if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(("pyspark", "delta")):
        return True
    if isinstance(node, ast.Try):
        return any(
            isinstance(sub, ast.ImportFrom) and (sub.module or "").startswith(("pyspark", "delta"))
            for sub in [*node.body, *(s for h in node.handlers for s in h.body)]
        )
    return False


class _FakeRow(dict):
    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)

    def asDict(self, recursive: bool = False) -> dict[str, Any]:
        _ = recursive
        return dict(self)


class _FakeType:
    def __init__(self, type_str: str) -> None:
        self._t = type_str

    def simpleString(self) -> str:
        return self._t


class _FakeField:
    def __init__(self, name: str, dtype: str | _FakeType = "string") -> None:
        self.name = name
        self.dataType = dtype if isinstance(dtype, _FakeType) else _FakeType(str(dtype))


class _FakeSchema:
    def __init__(self, fields: list[_FakeField] | list[tuple[str, str]]) -> None:
        self.fields = [
            f if isinstance(f, _FakeField) else _FakeField(f[0], f[1])
            for f in fields
        ]
        self.names = [f.name for f in self.fields]

    def __getitem__(self, key: str) -> _FakeField:
        for f in self.fields:
            if f.name == key:
                return f
        raise KeyError(key)


def _eval_val(expr: Any, row: dict[str, Any]) -> Any:
    if isinstance(expr, _FakeCol):
        return expr.eval_row(row)
    return expr


class _FakeAgg:
    def __init__(self, kind: str, inner: Any, alias_name: str | None = None) -> None:
        self.kind = kind
        self.inner = inner
        self.alias_name = alias_name

    def alias(self, name: str) -> _FakeAgg:
        return _FakeAgg(self.kind, self.inner, name)

    def cast(self, _dtype: str) -> _FakeAgg:
        return self


class _FakeWhen:
    def __init__(self, branches: list[tuple[_FakeCol, Any]], default_val: Any = None) -> None:
        self.branches = branches
        self.default_val = default_val

    def when(self, cond: _FakeCol, val: Any) -> _FakeWhen:
        return _FakeWhen([*self.branches, (cond, val)], self.default_val)

    def otherwise(self, val: Any) -> _FakeCol:
        branches = self.branches

        def _fn(row: dict[str, Any]) -> Any:
            for c, v in branches:
                if c.eval_row(row) is True:
                    return _eval_val(v, row)
            return _eval_val(val, row)

        return _FakeCol(_fn)

    def alias(self, name: str) -> _FakeCol:
        return self.otherwise(None).alias(name)

    def cast(self, dtype: str) -> _FakeCol:
        return self.otherwise(None).cast(dtype)


class _FakeCol:
    def __init__(self, fn: Callable[[dict[str, Any]], Any], name: str | None = None) -> None:
        self._fn = fn
        self._name = name

    def eval_row(self, row: dict[str, Any]) -> Any:
        return self._fn(row)

    def alias(self, name: str) -> _FakeCol:
        return _FakeCol(self._fn, name)

    def cast(self, dtype: str) -> _FakeCol:
        dt = str(dtype).lower()

        def _casted(row: dict[str, Any]) -> Any:
            v = self._fn(row)
            if v is None:
                return None
            if dt in ("string", "varchar"):
                return str(v)
            if dt in ("int", "integer", "bigint", "long"):
                return int(v)
            if dt == "boolean":
                if isinstance(v, bool):
                    return v
                return str(v).strip().lower() in ("true", "1")
            return v

        return _FakeCol(_casted, self._name)

    def isNull(self) -> _FakeCol:
        return _FakeCol(lambda r: self._fn(r) is None)

    def isNotNull(self) -> _FakeCol:
        return _FakeCol(lambda r: self._fn(r) is not None)

    def eqNullSafe(self, other: Any) -> _FakeCol:
        return _FakeCol(lambda r: self._fn(r) == _eval_val(other, r))

    def desc(self) -> _FakeCol:
        return self

    def asc(self) -> _FakeCol:
        return self

    def isin(self, *vals: Any) -> _FakeCol:
        def _in(r: dict[str, Any]) -> Any:
            lhs = self._fn(r)
            if lhs is None:
                return None
            resolved = [_eval_val(v, r) for v in vals]
            if lhs in resolved:
                return True
            if None in resolved:
                return None
            return False

        return _FakeCol(_in)

    def _cmp(self, other: Any, op: Callable[[Any, Any], bool]) -> _FakeCol:
        def _fn(r: dict[str, Any]) -> Any:
            a = self._fn(r)
            b = _eval_val(other, r)
            if a is None or b is None:
                return None
            return op(a, b)

        return _FakeCol(_fn)

    def __eq__(self, other: object) -> _FakeCol:  # type: ignore[override]
        return self._cmp(other, lambda a, b: a == b)

    def __ne__(self, other: object) -> _FakeCol:  # type: ignore[override]
        return self._cmp(other, lambda a, b: a != b)

    def __lt__(self, other: Any) -> _FakeCol:
        return self._cmp(other, lambda a, b: a < b)

    def __le__(self, other: Any) -> _FakeCol:
        return self._cmp(other, lambda a, b: a <= b)

    def __gt__(self, other: Any) -> _FakeCol:
        return self._cmp(other, lambda a, b: a > b)

    def __ge__(self, other: Any) -> _FakeCol:
        return self._cmp(other, lambda a, b: a >= b)

    def __and__(self, other: Any) -> _FakeCol:
        def _and(r: dict[str, Any]) -> Any:
            a = self._fn(r)
            b = _eval_val(other, r)
            if a is False or b is False:
                return False
            if a is True and b is True:
                return True
            return None

        return _FakeCol(_and)

    def __or__(self, other: Any) -> _FakeCol:
        def _or(r: dict[str, Any]) -> Any:
            a = self._fn(r)
            b = _eval_val(other, r)
            if a is True or b is True:
                return True
            if a is False and b is False:
                return False
            return None

        return _FakeCol(_or)

    def __invert__(self) -> _FakeCol:
        def _not(r: dict[str, Any]) -> Any:
            a = self._fn(r)
            if a is None:
                return None
            return not bool(a)

        return _FakeCol(_not)


class _FakeF:
    @staticmethod
    def col(name: str) -> _FakeCol:
        return _FakeCol(lambda r: r.get(name), name)

    @staticmethod
    def lit(val: Any) -> _FakeCol:
        return _FakeCol(lambda _r: val)

    @staticmethod
    def coalesce(*cols: Any) -> _FakeCol:
        def _fn(r: dict[str, Any]) -> Any:
            for c in cols:
                v = _eval_val(c, r)
                if v is not None:
                    return v
            return None

        return _FakeCol(_fn)

    @staticmethod
    def when(cond: _FakeCol, val: Any) -> _FakeWhen:
        return _FakeWhen([(cond, val)])

    @staticmethod
    def broadcast(df: Any) -> Any:
        return df

    @staticmethod
    def trim(col_or_name: Any) -> _FakeCol:
        c = _FakeF.col(col_or_name) if isinstance(col_or_name, str) else col_or_name
        return _FakeCol(lambda r: None if c.eval_row(r) is None else str(c.eval_row(r)).strip())

    @staticmethod
    def lower(col_or_name: Any) -> _FakeCol:
        c = _FakeF.col(col_or_name) if isinstance(col_or_name, str) else col_or_name
        return _FakeCol(lambda r: None if c.eval_row(r) is None else str(c.eval_row(r)).lower())

    @staticmethod
    def sum(expr: Any) -> _FakeAgg:
        return _FakeAgg("sum", expr)

    @staticmethod
    def count(expr: Any) -> _FakeAgg:
        return _FakeAgg("count", expr)

    @staticmethod
    def current_timestamp() -> _FakeCol:
        return _FakeCol(lambda _r: "2026-12-31T10:00:00Z")

    @staticmethod
    def udf(fn: Any, _return_type: Any = None) -> Any:
        return fn

    @staticmethod
    def expr(sql_expr: str) -> _FakeCol:
        s = sql_expr.strip()
        if " IS NULL" in s and s.replace(" OR ", "|").count("IS NULL") >= 1:
            parts = [p.strip() for p in s.split(" OR ")]
            cols = [p[:-len(" IS NULL")].strip().strip("`") for p in parts if p.endswith(" IS NULL")]
            if len(cols) == len(parts):
                return _FakeCol(lambda r: any(r.get(c) is None for c in cols))
        if s.startswith("coalesce(lock_at <"):
            return _FakeCol(lambda r: bool(r.get("expired", False)))
        return _FakeCol(lambda _r: False)

    @staticmethod
    def sha2(expr: Any, bits: int = 256) -> _FakeCol:
        _ = bits
        return _FakeCol(
            lambda r: None
            if _eval_val(expr, r) is None
            else hashlib.sha256(str(_eval_val(expr, r)).encode("utf-8")).hexdigest()
        )

    @staticmethod
    def struct(*cols: Any) -> _FakeCol:
        def _fn(r: dict[str, Any]) -> dict[str, Any]:
            out: dict[str, Any] = {}
            for idx, c in enumerate(cols):
                if isinstance(c, str):
                    out[c] = r.get(c)
                elif isinstance(c, _FakeCol):
                    key = c._name or f"col_{idx}"
                    out[key] = c.eval_row(r)
            return out

        return _FakeCol(_fn)

    @staticmethod
    def to_json(expr: Any, _opts: Any = None) -> _FakeCol:
        def _fn(r: dict[str, Any]) -> str | None:
            v = _eval_val(expr, r)
            if v is None:
                return None
            if isinstance(v, dict):
                cleaned = {k: val for k, val in v.items() if val is not None}
                return json.dumps(cleaned, separators=(",", ":"), ensure_ascii=False)
            return json.dumps(v, separators=(",", ":"), ensure_ascii=False)

        return _FakeCol(_fn)


class _FakeDF:
    def __init__(
        self,
        rows: list[dict[str, Any]] | list[tuple[Any, ...]],
        columns: list[str] | None = None,
        dtypes: dict[str, str] | None = None,
        catalog_views: dict[str, _FakeDF] | None = None,
    ) -> None:
        if columns is not None:
            self.columns = list(columns)
        elif rows and isinstance(rows[0], dict):
            self.columns = list(rows[0].keys())
        else:
            self.columns = []
        self._rows = [
            dict(zip(self.columns, r, strict=False)) if isinstance(r, tuple) else dict(r)
            for r in rows
        ]
        self._dtypes = dict(dtypes or {c: "string" for c in self.columns})
        for c in self.columns:
            self._dtypes.setdefault(c, "string")
        self._views = catalog_views if catalog_views is not None else {}
        self.persisted = False
        self.unpersisted = False

    @property
    def dtypes(self) -> list[tuple[str, str]]:
        return [(c, self._dtypes.get(c, "string")) for c in self.columns]

    @property
    def schema(self) -> _FakeSchema:
        return _FakeSchema([(c, self._dtypes.get(c, "string")) for c in self.columns])

    def _clone(self, rows: list[dict[str, Any]], cols: list[str], dtypes: dict[str, str] | None = None) -> _FakeDF:
        return _FakeDF(rows, cols, dtypes or self._dtypes, self._views)

    def persist(self, _level: Any = None) -> _FakeDF:
        self.persisted = True
        return self

    def unpersist(self) -> _FakeDF:
        self.unpersisted = True
        return self

    def where(self, cond: Any) -> _FakeDF:
        if isinstance(cond, str):
            text = cond.strip()
            if text == "1 = 0":
                return self._clone([], self.columns)
            if text == "count > 1":
                return self._clone([r for r in self._rows if int(r.get("count") or 0) > 1], self.columns)
            if text.endswith(" IS NULL"):
                col = text[:-8].strip().strip("`")
                return self._clone([r for r in self._rows if r.get(col) is None], self.columns)
            if text.endswith(" IS NOT NULL"):
                col = text[:-12].strip().strip("`")
                return self._clone([r for r in self._rows if r.get(col) is not None], self.columns)
            raise AssertionError(f"Unsupported string filter in _FakeDF: {cond!r}")
        return self._clone([r for r in self._rows if _eval_val(cond, r) is True], self.columns)

    def filter(self, cond: Any) -> _FakeDF:
        return self.where(cond)

    def select(self, *exprs: Any) -> _FakeDF:
        out_cols: list[str] = []
        evaluators: list[tuple[str, Callable[[dict[str, Any]], Any]]] = []
        for idx, e in enumerate(exprs):
            if isinstance(e, str):
                name = e
                out_cols.append(name)
                evaluators.append((name, lambda r, n=name: r.get(n)))
            elif isinstance(e, _FakeWhen):
                col_obj = e.otherwise(None)
                name = col_obj._name or f"col_{idx}"
                out_cols.append(name)
                evaluators.append((name, col_obj.eval_row))
            elif isinstance(e, _FakeCol):
                name = e._name or f"col_{idx}"
                out_cols.append(name)
                evaluators.append((name, e.eval_row))
            else:
                raise AssertionError(f"Unsupported select expr: {e!r}")
        new_rows = [{n: fn(r) for n, fn in evaluators} for r in self._rows]
        new_dtypes = {n: self._dtypes.get(n, "string") for n in out_cols}
        return self._clone(new_rows, out_cols, new_dtypes)

    def withColumn(self, name: str, expr: Any) -> _FakeDF:
        col_obj = expr.otherwise(None) if isinstance(expr, _FakeWhen) else expr
        new_cols = list(self.columns) if name in self.columns else [*self.columns, name]
        new_rows = []
        for r in self._rows:
            nr = dict(r)
            nr[name] = _eval_val(col_obj, r)
            new_rows.append(nr)
        return self._clone(new_rows, new_cols)

    def withColumnRenamed(self, old: str, new: str) -> _FakeDF:
        new_cols = [new if c == old else c for c in self.columns]
        new_rows = [{(new if k == old else k): v for k, v in r.items()} for r in self._rows]
        new_dtypes = {(new if k == old else k): v for k, v in self._dtypes.items()}
        return self._clone(new_rows, new_cols, new_dtypes)

    def drop(self, *names: str) -> _FakeDF:
        drop_set = set(names)
        new_cols = [c for c in self.columns if c not in drop_set]
        new_rows = [{k: v for k, v in r.items() if k not in drop_set} for r in self._rows]
        return self._clone(new_rows, new_cols)

    def dropDuplicates(self, subset: list[str] | tuple[str, ...] | None = None) -> _FakeDF:
        keys = list(subset) if subset is not None else list(self.columns)
        seen: set[tuple[Any, ...]] = set()
        kept: list[dict[str, Any]] = []
        for r in self._rows:
            tup = tuple(r.get(k) for k in keys)
            if tup not in seen:
                seen.add(tup)
                kept.append(r)
        return self._clone(kept, self.columns)

    def distinct(self) -> _FakeDF:
        return self.dropDuplicates()

    def groupBy(self, *cols: str) -> Any:
        df_self = self
        key_cols = list(cols)

        class _Grouped:
            def count(self) -> _FakeDF:
                buckets: dict[tuple[Any, ...], int] = {}
                for r in df_self._rows:
                    tup = tuple(r.get(k) for k in key_cols)
                    buckets[tup] = buckets.get(tup, 0) + 1
                g_rows = [
                    {**dict(zip(key_cols, tup, strict=True)), "count": cnt}
                    for tup, cnt in buckets.items()
                ]
                return _FakeDF(g_rows, [*key_cols, "count"], {**{k: "string" for k in key_cols}, "count": "bigint"})

        return _Grouped()

    def limit(self, n: int) -> _FakeDF:
        return self._clone(self._rows[:n], self.columns)

    def count(self) -> int:
        return len(self._rows)

    def collect(self) -> list[_FakeRow]:
        return [_FakeRow(r) for r in self._rows]

    def first(self) -> _FakeRow | None:
        return _FakeRow(self._rows[0]) if self._rows else None

    def unionByName(self, other: _FakeDF) -> _FakeDF:
        combined = [*self._rows, *[{c: r.get(c) for c in self.columns} for r in other._rows]]
        return self._clone(combined, self.columns)

    def join(self, other: _FakeDF, on: str | list[str] | tuple[str, ...] | _FakeCol, how: str = "inner") -> _FakeDF:
        how_l = how.lower()
        if isinstance(on, _FakeCol):
            keys: list[str] = []
            other_non_keys = list(other.columns)

            def _matches(lr: dict[str, Any], rr: dict[str, Any]) -> bool:
                return on.eval_row({**rr, **lr}) is True
        else:
            keys = [on] if isinstance(on, str) else list(on)
            other_non_keys = [c for c in other.columns if c not in keys]

            def _matches(lr: dict[str, Any], rr: dict[str, Any]) -> bool:
                for k in keys:
                    lv, rv = lr.get(k), rr.get(k)
                    if lv is None or rv is None or lv != rv:
                        return False
                return True

        if how_l == "left_semi":
            kept = [lr for lr in self._rows if any(_matches(lr, rr) for rr in other._rows)]
            return self._clone(kept, self.columns)
        if how_l == "left_anti":
            kept = [lr for lr in self._rows if not any(_matches(lr, rr) for rr in other._rows)]
            return self._clone(kept, self.columns)

        out_cols = list(self.columns) + [c for c in other_non_keys if c not in self.columns]
        merged_dtypes = {**other._dtypes, **self._dtypes}
        out_rows: list[dict[str, Any]] = []
        used_right: set[int] = set()

        for lr in self._rows:
            matched_idx = [idx for idx, rr in enumerate(other._rows) if _matches(lr, rr)]
            if matched_idx:
                for idx in matched_idx:
                    used_right.add(idx)
                    rr = other._rows[idx]
                    row = {c: None for c in out_cols}
                    row.update(lr)
                    for c in other_non_keys:
                        row[c] = rr.get(c)
                    out_rows.append(row)
            elif how_l in ("left", "full", "outer", "full_outer"):
                row = {c: None for c in out_cols}
                row.update(lr)
                out_rows.append(row)

        if how_l in ("full", "outer", "full_outer"):
            for idx, rr in enumerate(other._rows):
                if idx in used_right:
                    continue
                row = {c: None for c in out_cols}
                for k in keys:
                    row[k] = rr.get(k)
                for c in other_non_keys:
                    row[c] = rr.get(c)
                out_rows.append(row)

        return self._clone(out_rows, out_cols, merged_dtypes)

    def agg(self, *aggs: _FakeAgg) -> _FakeDF:
        result: dict[str, Any] = {}
        for idx, a in enumerate(aggs):
            name = a.alias_name or f"agg_{idx}"
            if a.kind == "count":
                cnt = 0
                for r in self._rows:
                    if _eval_val(a.inner, r) is not None:
                        cnt += 1
                result[name] = cnt
            elif a.kind == "sum":
                if not self._rows:
                    result[name] = None
                else:
                    vals = [_eval_val(a.inner, r) for r in self._rows]
                    non_null = [v for v in vals if v is not None]
                    result[name] = sum(non_null) if non_null else None
            else:
                raise AssertionError(f"Unsupported agg kind: {a.kind}")
        return _FakeDF([result], list(result.keys()), views_or_none(self._views))

    def createOrReplaceTempView(self, name: str) -> None:
        self._views[name] = self

    @property
    def write(self) -> Any:
        df_self = self

        class _Writer:
            def format(self, _fmt: str) -> _Writer:
                return self

            def mode(self, _m: str) -> _Writer:
                return self

            def saveAsTable(self, fq: str) -> None:
                sink = df_self._views.get("__append_sink__")
                if isinstance(sink, dict):
                    sink.setdefault(fq, []).extend(df_self._rows)

        return _Writer()


def views_or_none(v: Any) -> Any:
    return None


def _load_slv_gld_lib_ns(
    fake_spark: Any,
    fake_delta_cls: Any = None,
    fake_nbu: Any = None,
) -> dict[str, Any]:
    raw = SLV_GLD_LIB_PATH.read_text(encoding="utf-8")
    tree = ast.parse(raw, filename=str(SLV_GLD_LIB_PATH))
    body = [node for node in tree.body if not _is_pyspark_import_stmt(node)]
    mod = ast.Module(body=body, type_ignores=[])

    class _DefaultDeltaTable:
        @staticmethod
        def forName(_sp: Any, fq: str) -> Any:
            raise AssertionError(f"Unexpected DeltaTable.forName({fq})")

    class _NullType(_FakeType):
        def __init__(self) -> None:
            super().__init__("void")

    class _ArrayType(_FakeType):
        def __init__(self, _inner: Any = None) -> None:
            super().__init__("array")

    class _MapType(_FakeType):
        def __init__(self, _k: Any = None, _v: Any = None) -> None:
            super().__init__("map")

    class _StringType(_FakeType):
        def __init__(self) -> None:
            super().__init__("string")

    class _BooleanType(_FakeType):
        def __init__(self) -> None:
            super().__init__("boolean")

    class _TimestampType(_FakeType):
        def __init__(self) -> None:
            super().__init__("timestamp")

    class _DateType(_FakeType):
        def __init__(self) -> None:
            super().__init__("date")

    class _LongType(_FakeType):
        def __init__(self) -> None:
            super().__init__("bigint")

    class _IntegerType(_FakeType):
        def __init__(self) -> None:
            super().__init__("int")

    class _DoubleType(_FakeType):
        def __init__(self) -> None:
            super().__init__("double")

    class _FloatType(_FakeType):
        def __init__(self) -> None:
            super().__init__("float")

    class _DecimalType(_FakeType):
        def __init__(self, *_a: Any) -> None:
            super().__init__("decimal(18,2)")

    class _StructTypeCls(_FakeType):
        def __new__(cls, fields: Any) -> Any:
            return _FakeSchema(fields)

    class _FakeT:
        StructType = _StructTypeCls
        StructField = staticmethod(lambda name, dtype: _FakeField(name, dtype))
        NullType = _NullType
        ArrayType = _ArrayType
        MapType = _MapType
        StringType = _StringType
        BooleanType = _BooleanType
        TimestampType = _TimestampType
        DateType = _DateType
        LongType = _LongType
        IntegerType = _IntegerType
        DoubleType = _DoubleType
        FloatType = _FloatType
        DecimalType = _DecimalType

    ns: dict[str, Any] = {
        "spark": fake_spark,
        "F": _FakeF,
        "T": _FakeT(),
        "Column": _FakeCol,
        "DataFrame": _FakeDF,
        "Window": SimpleNamespace(partitionBy=lambda *_a: None),
        "DeltaTable": fake_delta_cls or _DefaultDeltaTable,
        "StorageLevel": SimpleNamespace(MEMORY_AND_DISK="MEMORY_AND_DISK"),
        "AnalysisException": RuntimeError,
    }
    if fake_nbu is not None:
        ns["notebookutils"] = fake_nbu
    exec(compile(mod, str(SLV_GLD_LIB_PATH), "exec"), ns)  # noqa: S102
    return ns


def test_byte_unchanged_functions_and_out_of_scope_boundaries() -> None:
    cur_text = SLV_GLD_LIB_PATH.read_text(encoding="utf-8")
    head_text = _git_head_text("lakehouse/vsvn_core/transform/slv_gld_lib.py")
    for fn_name in BYTE_UNCHANGED_FUNCTIONS:
        assert _fn_source(cur_text, fn_name) == _fn_source(head_text, fn_name), f"Drift in {fn_name}"

    changed_files = subprocess.check_output(
        ["git", "diff", "--name-only"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    ).splitlines()
    for rel in changed_files:
        assert not rel.startswith("notebooks/"), f"Frozen legacy notebook modified: {rel}"
        assert not rel.startswith("catalog/"), f"Catalog SSoT modified unexpectedly: {rel}"
        assert not rel.startswith("lakehouse/vsvn_core/extract/"), f"Extract lib modified: {rel}"
        assert not rel.startswith("lakehouse/nodes/extract/"), f"Extract node modified: {rel}"
        assert not rel.startswith("lakehouse/nodes/bronze/"), f"Bronze node modified: {rel}"


def test_inv006_zero_prose_comments_and_persist_cache_hygiene() -> None:
    findings = check_inv_006_zero_prose_comments(
        ROOT,
        python_roots=[
            ROOT / "tools",
            ROOT / "lakehouse",
        ],
    )
    fails = [f for f in findings if f.severity == "FAIL"]
    assert fails == [], f"INV-006 violations: {fails}"

    for rel in IN_SCOPE_TRANSFORM_SOURCES:
        if not rel.startswith("lakehouse/nodes/") or "/orchestrators/" in rel:
            continue
        src = (ROOT / rel).read_text(encoding="utf-8")
        persist_count = src.count(".persist(")
        if persist_count > 0:
            has_cache_track = ("ctx.cached.append(" in src) or ("ctx.cached.extend(" in src) or (".unpersist()" in src)
            assert has_cache_track, f"{rel} calls .persist() without registering in ctx.cached or unpersisting"


def test_inv16_library_top_level_makes_zero_spark_or_notebookutils_calls() -> None:
    class _Poison:
        def __getattr__(self, name: str) -> Any:
            raise AssertionError(f"Forbidden top-level access during %run: {name}")

    ns = _load_slv_gld_lib_ns(fake_spark=_Poison(), fake_nbu=_Poison())
    assert callable(ns["register_node_spec"])
    assert callable(ns["_configure_spark_runtime"])

    conf_store: dict[str, str] = {"spark.sql.shuffle.partitions": "200"}

    class _Conf:
        def get(self, k: str, default: str | None = None) -> str | None:
            return conf_store.get(k, default)

        def set(self, k: str, v: str) -> None:
            conf_store[k] = v

    ns["spark"] = SimpleNamespace(conf=_Conf())
    ns["_configure_spark_runtime"]()
    assert conf_store["spark.sql.adaptive.enabled"] == "true"
    assert conf_store["spark.sql.shuffle.partitions"] == "32"
    assert "spark.sql.legacy.timeParserPolicy" not in conf_store

    conf_store["spark.sql.shuffle.partitions"] = "64"
    ns["_configure_spark_runtime"]()
    assert conf_store["spark.sql.shuffle.partitions"] == "64"


def test_ctrl_schema_cache_isolates_ctrl_tables_from_live_targets() -> None:
    table_reads: list[str] = []
    schemas: dict[str, list[tuple[str, str]]] = {
        "lh_vv_ctrl.dbo.ctrl_log_run": [("exec_id", "string"), ("status", "string")],
        "lh_vv_gold.dbo.gld_srv_poi_info": [("poi_id", "string")],
    }
    created_dfs: list[list[dict[str, Any]]] = []

    class _Spark:
        def table(self, fq: str) -> Any:
            table_reads.append(fq)
            return _FakeDF([], [n for n, _ in schemas[fq]], dict(schemas[fq]))

        def createDataFrame(self, data: list[dict[str, Any]], schema: _FakeSchema) -> _FakeDF:
            created_dfs.append(data)
            return _FakeDF(data, schema.names, {f.name: f.dataType.simpleString() for f in schema.fields})

    ns = _load_slv_gld_lib_ns(_Spark())
    cols1 = ns["table_columns"]("lh_vv_ctrl.dbo.ctrl_log_run")
    cols2 = ns["table_columns"]("lh_vv_ctrl.dbo.ctrl_log_run")
    assert cols1 == {"exec_id": "string", "status": "string"}
    assert cols2 == cols1
    assert table_reads.count("lh_vv_ctrl.dbo.ctrl_log_run") == 1

    schemas["lh_vv_ctrl.dbo.ctrl_log_run"].append(("output_versions_json", "string"))
    ns["append_rows"](
        "lh_vv_ctrl.dbo.ctrl_log_run",
        [{"exec_id": "e1", "status": "SUCCESS", "output_versions_json": "{}"}],
    )
    assert table_reads.count("lh_vv_ctrl.dbo.ctrl_log_run") == 2
    assert created_dfs[-1][0] == ("e1", "SUCCESS", "{}")

    assert ns["table_columns"]("lh_vv_gold.dbo.gld_srv_poi_info") == {"poi_id": "string"}
    schemas["lh_vv_gold.dbo.gld_srv_poi_info"].append(("load_origin", "string"))
    assert ns["table_columns"]("lh_vv_gold.dbo.gld_srv_poi_info") == {"poi_id": "string", "load_origin": "string"}
    assert table_reads.count("lh_vv_gold.dbo.gld_srv_poi_info") == 2


def test_inv14_inv15_fast_delta_log_reader_prewarm_parity_and_fallbacks() -> None:
    files: dict[str, str] = {}
    fallback_state_calls: list[str] = []
    fallback_hist_calls: list[tuple[str, int]] = []

    def _commit_json(
        version: int,
        ts_ms: int,
        op: str,
        metrics: dict[str, str],
        *,
        table_id: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> str:
        lines: list[str] = []
        if table_id is not None:
            lines.append(json.dumps({"metaData": {"id": table_id}}))
        ci: dict[str, Any] = {
            "version": version,
            "timestamp": ts_ms,
            "operation": op,
            "operationMetrics": metrics,
            "operationParameters": params or {},
        }
        lines.append(json.dumps({"commitInfo": ci}))
        return "\n".join(lines) + "\n"

    loc_a = "abfss://ws@onelake.dfs.fabric.microsoft.com/lh.Lakehouse/Tables/dbo/tbl_a"
    files[f"{loc_a}/_delta_log/00000000000000000000.json"] = _commit_json(
        0, 1700000000000, "CREATE TABLE", {}, table_id="tid-a"
    )
    files[f"{loc_a}/_delta_log/00000000000000000001.json"] = _commit_json(
        1, 1700000010000, "OPTIMIZE", {"numAddedFiles": "1"}
    )
    files[f"{loc_a}/_delta_log/00000000000000000002.json"] = _commit_json(
        2,
        1700000020000,
        "MERGE",
        {"numTargetRowsInserted": "3", "numTargetRowsUpdated": "0", "numTargetRowsDeleted": "0"},
    )
    files[f"{loc_a}/_delta_log/00000000000000000003.json"] = _commit_json(
        3,
        1700000030000,
        "MERGE",
        {"numTargetRowsInserted": "0", "numTargetRowsUpdated": "0", "numTargetRowsDeleted": "0"},
    )

    class _FakeFS:
        def exists(self, path: str) -> bool:
            prefix = path.rstrip("/") + "/"
            return path in files or any(k.startswith(prefix) for k in files)

        def head(self, path: str, max_bytes: int = 1048576) -> str:
            if path not in files:
                raise FileNotFoundError(path)
            raw = files[path].encode("utf-8")[:max_bytes]
            return raw.decode("utf-8", errors="replace")

    locations = {"lh_vv_silver.dbo.tbl_a": loc_a}

    class _Spark:
        catalog = SimpleNamespace(tableExists=lambda fq: fq in locations)

        def sql(self, query: str, args: Any = None) -> _FakeDF:
            _ = args
            for fq, loc in locations.items():
                quoted = ".".join(f"`{p}`" for p in fq.split("."))
                if f"DESCRIBE TABLE EXTENDED {quoted}" in query:
                    return _FakeDF(
                        [
                            {"col_name": "id", "data_type": "string"},
                            {"col_name": "# Detailed Table Information", "data_type": ""},
                            {"col_name": "Provider", "data_type": "delta"},
                            {"col_name": "Location", "data_type": loc},
                        ]
                    )
                if f"DESCRIBE DETAIL {quoted}" in query:
                    fallback_state_calls.append(fq)
                    return _FakeDF([{"id": "tid-fallback"}])
            raise AssertionError(f"Unexpected SQL: {query}")

    class _FakeDelta:
        @staticmethod
        def forName(_sp: Any, fq: str) -> Any:
            def _history(limit: int) -> _FakeDF:
                fallback_hist_calls.append((fq, limit))
                return _FakeDF(
                    [
                        {
                            "version": 3,
                            "operation": "MERGE",
                            "operationMetrics": {
                                "numTargetRowsInserted": "0",
                                "numTargetRowsUpdated": "0",
                                "numTargetRowsDeleted": "0",
                            },
                            "operationParameters": {},
                            "timestamp": datetime.fromtimestamp(1700000030, tz=timezone.utc).replace(tzinfo=None),
                        },
                        {
                            "version": 2,
                            "operation": "MERGE",
                            "operationMetrics": {
                                "numTargetRowsInserted": "3",
                                "numTargetRowsUpdated": "0",
                                "numTargetRowsDeleted": "0",
                            },
                            "operationParameters": {},
                            "timestamp": datetime.fromtimestamp(1700000020, tz=timezone.utc).replace(tzinfo=None),
                        },
                        {
                            "version": 1,
                            "operation": "OPTIMIZE",
                            "operationMetrics": {"numAddedFiles": "1"},
                            "operationParameters": {},
                            "timestamp": datetime.fromtimestamp(1700000010, tz=timezone.utc).replace(tzinfo=None),
                        },
                    ][:limit]
                )

            return SimpleNamespace(history=_history)

    ns = _load_slv_gld_lib_ns(_Spark(), fake_delta_cls=_FakeDelta, fake_nbu=SimpleNamespace(fs=_FakeFS()))
    hist_fast = ns["HistoryCache"](ns["DEFAULT_NON_DATA_OPS"], 1000)
    states = ns["batch_table_states"](
        ["lh_vv_silver.dbo.tbl_a"],
        anchors={"lh_vv_silver.dbo.tbl_a": {"version": 0, "table_id": "tid-a"}},
        history_cache=hist_fast,
    )
    assert fallback_state_calls == []
    assert fallback_hist_calls == []
    st_a = states["lh_vv_silver.dbo.tbl_a"]
    assert st_a["version"] == 3
    assert st_a["table_id"] == "tid-a"

    changes_fast, complete_fast = hist_fast.changes("lh_vv_silver.dbo.tbl_a", 0, 3, 3)
    assert (changes_fast, complete_fast) == ([2], True)
    assert fallback_hist_calls == []

    hist_spark = ns["HistoryCache"](ns["DEFAULT_NON_DATA_OPS"], 1000)
    changes_spark, complete_spark = hist_spark.changes("lh_vv_silver.dbo.tbl_a", 0, 3, 3)
    assert (changes_fast, complete_fast) == (changes_spark, complete_spark)

    # Recreated table with different metaData.id still triggers TABLE_RECREATED in edge_status
    dirty, reason, _vers = ns["edge_status"](
        {"version": 1, "table_id": "tid-old"},
        st_a,
        3,
        hist_fast,
        "lh_vv_silver.dbo.tbl_a",
    )
    assert (dirty, reason) == (True, "TABLE_RECREATED")

    # Unproven identity (checkpoint at v2, v0 deleted, no metaData in v2..v3) -> falls back cleanly
    del files[f"{loc_a}/_delta_log/00000000000000000000.json"]
    files[f"{loc_a}/_delta_log/_last_checkpoint"] = json.dumps({"version": 2})
    fallback_state_calls.clear()
    st_fb = ns["batch_table_states"](["lh_vv_silver.dbo.tbl_a"])["lh_vv_silver.dbo.tbl_a"]
    assert st_fb["table_id"] == "tid-fallback"
    assert fallback_state_calls == ["lh_vv_silver.dbo.tbl_a"]

    # Truncated commit file (missing trailing newline / >950KB) -> falls back cleanly
    files[f"{loc_a}/_delta_log/00000000000000000000.json"] = _commit_json(
        0, 1700000000000, "CREATE TABLE", {}, table_id="tid-a"
    )
    files[f"{loc_a}/_delta_log/00000000000000000003.json"] = '{"commitInfo": {"version": 3'
    fallback_state_calls.clear()
    ns["batch_table_states"](["lh_vv_silver.dbo.tbl_a"])
    assert fallback_state_calls == ["lh_vv_silver.dbo.tbl_a"]

    # >64 commits since anchor -> falls back cleanly
    files.clear()
    files[f"{loc_a}/_delta_log/00000000000000000000.json"] = _commit_json(
        0, 1700000000000, "CREATE TABLE", {}, table_id="tid-a"
    )
    for ver in range(1, 70):
        files[f"{loc_a}/_delta_log/{ver:020d}.json"] = _commit_json(
            ver, 1700000000000 + ver * 1000, "WRITE", {"numOutputRows": "1"}
        )
    fallback_state_calls.clear()
    ns["batch_table_states"](
        ["lh_vv_silver.dbo.tbl_a"],
        anchors={"lh_vv_silver.dbo.tbl_a": {"version": 0, "table_id": "tid-a"}},
    )
    assert fallback_state_calls == ["lh_vv_silver.dbo.tbl_a"]


def test_inv08_flow_lock_mutex_serialization_and_ensure_lock_skip() -> None:
    active_in_crit = 0
    max_concurrent = 0
    guard = threading.Lock()
    lock_owner = {"exec_id": "exec-1", "exists": True}
    merge_calls: list[str] = []

    class _Spark:
        catalog = SimpleNamespace(dropTempView=lambda _v: None)

        def createDataFrame(self, data: Any, schema: Any = None) -> _FakeDF:
            _ = schema
            return _FakeDF(data)

        def sql(self, query: str, args: dict[str, Any] | None = None) -> _FakeDF:
            _ = args
            if "MERGE INTO" in query:
                merge_calls.append(query)
                lock_owner["exists"] = True
                return _FakeDF([])
            if "SELECT lock_exec_id" in query:
                if not lock_owner["exists"]:
                    return _FakeDF([])
                return _FakeDF([{"lock_exec_id": lock_owner["exec_id"], "lock_at": datetime(2026, 12, 31), "expired": False}])
            raise AssertionError(f"Unexpected SQL: {query}")

    class _FakeWatermarkDelta:
        @staticmethod
        def forName(_sp: Any, _fq: str) -> Any:
            def _update(_cond: Any, values: dict[str, Any]) -> None:
                nonlocal active_in_crit, max_concurrent
                with guard:
                    active_in_crit += 1
                    max_concurrent = max(max_concurrent, active_in_crit)
                time.sleep(0.015)
                with guard:
                    active_in_crit -= 1
                if "lock_exec_id" in values:
                    new_owner = _eval_val(values["lock_exec_id"], {})
                    if lock_owner["exec_id"] is None or new_owner is None:
                        lock_owner["exec_id"] = new_owner

            return SimpleNamespace(update=_update)

    ns = _load_slv_gld_lib_ns(_Spark(), fake_delta_cls=_FakeWatermarkDelta)
    errors: list[Exception] = []

    def _worker() -> None:
        try:
            for _ in range(4):
                ns["refresh_flow_lock"]("PL_VV_TRANS_SLV_TO_ENR_15M", "exec-1")
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=_worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert max_concurrent == 1

    # Lost lock raises exact ConfigError
    lock_owner["exec_id"] = "other-exec"
    with pytest.raises(ns["ConfigError"], match="mất khoá trước khi ghi"):
        ns["refresh_flow_lock"]("PL_VV_TRANS_SLV_TO_ENR_15M", "exec-1")

    # _ensure_flow_lock_row skips ensure_lock_row MERGE when row already exists
    lock_owner["exec_id"] = None
    lock_owner["exists"] = True
    merge_calls.clear()
    ns["_ensure_flow_lock_row"]("PL_VV_TRANS_SLV_TO_ENR_15M", "NB_00", 90)
    ok, who = ns["acquire_flow_lock"]("PL_VV_TRANS_SLV_TO_ENR_15M", "exec-2", "run-2", 90)
    assert (ok, who) == (True, None)
    assert merge_calls == []

    # Missing lock row still triggers ensure_lock_row MERGE
    lock_owner["exec_id"] = None
    lock_owner["exists"] = False
    ns["_ensure_flow_lock_row"]("PL_VV_TRANS_SLV_TO_ENR_15M", "NB_00", 90)
    ok2, who2 = ns["acquire_flow_lock"]("PL_VV_TRANS_SLV_TO_ENR_15M", "exec-3", "run-3", 90)
    assert (ok2, who2) == (True, None)
    assert len(merge_calls) == 1


def test_inv03_node_context_current_target_pins_version_as_of() -> None:
    reads: list[tuple[str, int | None]] = []

    class _Spark:
        catalog = SimpleNamespace(tableExists=lambda _fq: True)

        def table(self, fq: str) -> _FakeDF:
            reads.append((fq, None))
            return _FakeDF([{"poi_id": "live"}])

    ns = _load_slv_gld_lib_ns(_Spark())
    ns["read_at"] = lambda fq, v: (reads.append((fq, v)) or _FakeDF([{"poi_id": f"v{v}"}]))
    spec = ns["NodeSpec"](trg_tbl="gld_srv_poi_info", inputs={}, pk=("poi_id",), build=lambda _c: None, reads_self=True)

    ctx_pinned = ns["NodeContext"](spec, "lh_vv_gold.dbo.gld_srv_poi_info", {}, {}, "exec-1", "RUN", trg_version=42, trg_exists=True)
    df = ctx_pinned.current_target()
    assert df is not None and df.collect()[0]["poi_id"] == "v42"
    assert reads == [("lh_vv_gold.dbo.gld_srv_poi_info", 42)]

    reads.clear()
    ctx_missing = ns["NodeContext"](spec, "lh_vv_gold.dbo.gld_srv_poi_info", {}, {}, "exec-1", "RUN", trg_version=None, trg_exists=False)
    assert ctx_missing.current_target() is None
    assert reads == []


def _exec_spark_merge_in_sqlite(
    conn: sqlite3.Connection,
    sql_text: str,
    target_cols: list[str],
    pk: tuple[str, ...],
) -> tuple[int, int]:
    """Execute generated Spark sql_merge_target / sql_merge_target_surgical against SQLite table `trg` and view `src`."""
    cleaned = sql_text.replace("`", "")
    cleaned = cleaned.replace("CAST(NULL AS TIMESTAMP)", "NULL")
    cleaned = cleaned.replace("CAST(NULL AS STRING)", "NULL")
    cleaned = re.sub(r"CAST\(([^()]+)\s+AS\s+STRING\)", r"CAST(\1 AS TEXT)", cleaned)
    cleaned = cleaned.replace("current_timestamp()", "'2026-12-31T10:00:00Z'")
    cleaned = re.sub(
        r"NOT\s*\(\s*([A-Za-z0-9_.]+)\s*<=>\s*([A-Za-z0-9_.]+)\s*\)",
        r"(\1 IS NOT \2)",
        cleaned,
    )
    cleaned = re.sub(
        r"([A-Za-z0-9_.]+)\s*<=>\s*([A-Za-z0-9_.]+)",
        r"(\1 IS \2)",
        cleaned,
    )

    view_match = re.search(r"USING\s+([A-Za-z0-9_]+)\s+(?:AS\s+)?s\s+ON", cleaned)
    assert view_match is not None
    view_name = view_match.group(1)

    src_rows = [dict(r) for r in conn.execute(f"SELECT * FROM {view_name}").fetchall()]
    trg_rows = [dict(r) for r in conn.execute("SELECT rowid AS __rid, * FROM trg").fetchall()]

    def _pk_match(t: dict[str, Any], s: dict[str, Any]) -> bool:
        return all(t.get(k) is not None and s.get(k) is not None and t.get(k) == s.get(k) for k in pk)

    clauses = re.split(r"\n(?=\s*WHEN\s+)", cleaned)
    when_clauses = [c.strip() for c in clauses[1:]]
    clause_ranks: list[int] = []
    for wc in when_clauses:
        if wc.startswith("WHEN MATCHED"):
            clause_ranks.append(0)
        elif wc.startswith("WHEN NOT MATCHED BY SOURCE"):
            clause_ranks.append(2)
        elif wc.startswith("WHEN NOT MATCHED"):
            clause_ranks.append(1)
        else:
            raise AssertionError(f"Unrecognized MERGE clause: {wc!r}")
    assert clause_ranks == sorted(clause_ranks), (
        f"Spark SQL SqlBaseParser.g4 MERGE clause order violated (matched -> notMatched -> notMatchedBySource): {clause_ranks}"
    )

    inserted = 0
    updated = 0
    matched_target_rids: set[int] = set()

    def _eval_sql_cond(cond_sql: str, t: dict[str, Any] | None, s: dict[str, Any] | None) -> bool:
        params: list[Any] = []

        def _sub(m: re.Match[str]) -> str:
            alias, col = m.group(1), m.group(2)
            rec = t if alias == "t" else s
            params.append(None if rec is None else rec.get(col))
            return "?"

        expr = re.sub(r"\b([ts])\.([A-Za-z0-9_]+)\b", _sub, cond_sql)
        res = conn.execute(f"SELECT CASE WHEN ({expr}) THEN 1 ELSE 0 END AS ok", params).fetchone()
        return bool(res["ok"])

    def _split_top_commas(text: str) -> list[str]:
        parts: list[str] = []
        buf: list[str] = []
        depth = 0
        for ch in text:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            if ch == "," and depth == 0:
                parts.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        if buf:
            parts.append("".join(buf).strip())
        return [p for p in parts if p]

    def _apply_set_list(set_sql: str, rid: int, t: dict[str, Any], s: dict[str, Any] | None) -> None:
        assignments = _split_top_commas(set_sql)
        new_vals: dict[str, Any] = {}
        for assign in assignments:
            lhs, rhs = [x.strip() for x in assign.split("=", 1)]
            col = lhs.split(".", 1)[1]
            bind_vals: list[Any] = []

            def _sub(m: re.Match[str], _bv: list[Any] = bind_vals) -> str:
                alias, cname = m.group(1), m.group(2)
                rec = t if alias == "t" else s
                _bv.append(None if rec is None else rec.get(cname))
                return "?"

            rhs_expr = re.sub(r"\b([ts])\.([A-Za-z0-9_]+)\b", _sub, rhs)
            val = conn.execute(f"SELECT ({rhs_expr}) AS v", bind_vals).fetchone()["v"]
            new_vals[col] = val
        set_cols = ", ".join(f"{c} = ?" for c in new_vals)
        conn.execute(f"UPDATE trg SET {set_cols} WHERE rowid = ?", [*new_vals.values(), rid])

    for s in src_rows:
        matches = [t for t in trg_rows if _pk_match(t, s)]
        if matches:
            for t in matches:
                matched_target_rids.add(t["__rid"])
                for wc in when_clauses:
                    if wc.startswith("WHEN MATCHED AND "):
                        rest = wc[len("WHEN MATCHED AND ") :]
                        cond_part, set_part = re.split(r"\s+THEN\s+UPDATE\s+SET\s+", rest, maxsplit=1)
                        if _eval_sql_cond(cond_part, t, s):
                            _apply_set_list(set_part, t["__rid"], t, s)
                            updated += 1
                            break
        else:
            for wc in when_clauses:
                if wc.startswith("WHEN NOT MATCHED") and not wc.startswith("WHEN NOT MATCHED BY SOURCE"):
                    rest = wc[len("WHEN NOT MATCHED") :]
                    if rest.lstrip().startswith("AND "):
                        cond_part, ins_part = re.split(r"\s+THEN\s+INSERT\s+", rest.lstrip()[4:], maxsplit=1)
                        if not _eval_sql_cond(cond_part, None, s):
                            continue
                    else:
                        _, ins_part = re.split(r"\s*THEN\s+INSERT\s+", rest, maxsplit=1)
                    cols_str, vals_str = re.split(r"\s+VALUES\s+", ins_part, maxsplit=1)
                    ins_cols = _split_top_commas(cols_str.strip().lstrip("(").rstrip(")"))
                    val_exprs = _split_top_commas(vals_str.strip().lstrip("(").rstrip(")"))
                    ins_vals = []
                    for ve in val_exprs:
                        bind_v: list[Any] = []

                        def _sub_ins(
                            m: re.Match[str],
                            _bv: list[Any] = bind_v,
                            _s: dict[str, Any] = s,
                        ) -> str:
                            alias, cname = m.group(1), m.group(2)
                            rec = None if alias == "t" else _s
                            _bv.append(None if rec is None else rec.get(cname))
                            return "?"

                        ve_sql = re.sub(r"\b([ts])\.([A-Za-z0-9_]+)\b", _sub_ins, ve)
                        ins_vals.append(conn.execute(f"SELECT ({ve_sql}) AS v", bind_v).fetchone()["v"])
                    placeholders = ", ".join("?" for _ in ins_cols)
                    conn.execute(f"INSERT INTO trg ({', '.join(ins_cols)}) VALUES ({placeholders})", ins_vals)
                    inserted += 1
                    break

    for wc in when_clauses:
        if wc.startswith("WHEN NOT MATCHED BY SOURCE AND "):
            rest = wc[len("WHEN NOT MATCHED BY SOURCE AND ") :]
            cond_part, set_part = re.split(r"\s+THEN\s+UPDATE\s+SET\s+", rest, maxsplit=1)
            for t in trg_rows:
                if t["__rid"] in matched_target_rids:
                    continue
                if _eval_sql_cond(cond_part, t, None):
                    _apply_set_list(set_part, t["__rid"], t, None)
                    updated += 1

    _ = target_cols
    return inserted, updated


@pytest.mark.parametrize("merge_mode", ["default", "owner", "deleted_flag", "override"])
def test_inv04_inv06_pinned_diff_parity_and_surgical_vs_full_merge_equivalence(merge_mode: str) -> None:
    target_rows_init = [
        {
            "id": "k_same",
            "val": "v1",
            "is_active": 1,
            "row_hash": "h_v1",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": None,
            "load_origin": None,
        },
        {
            "id": "k_upd",
            "val": "old",
            "is_active": 1,
            "row_hash": "h_old",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": None,
            "load_origin": "legacy" if merge_mode in ("owner", "override") else None,
        },
        {
            "id": "k_null_hash",
            "val": "v2",
            "is_active": 1,
            "row_hash": None,
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": None,
            "load_origin": None,
        },
        {
            "id": "k_resurrect",
            "val": "v3",
            "is_active": 0,
            "row_hash": "h_v3",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": "2026-01-02T00:00:00Z",
            "load_origin": None,
        },
        {
            "id": "k_gone_live",
            "val": "v4",
            "is_active": 1,
            "row_hash": "h_v4",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": None,
            "load_origin": None,
        },
        {
            "id": "k_gone_legacy",
            "val": "v5",
            "is_active": 1,
            "row_hash": "h_v5",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": None,
            "load_origin": "legacy" if merge_mode in ("owner", "override") else None,
        },
        {
            "id": "k_already_del",
            "val": "v6",
            "is_active": 0,
            "row_hash": "h_v6",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": "2026-01-02T00:00:00Z",
            "load_origin": None,
        },
        {
            "id": "k_soft_del",
            "val": "v7",
            "is_active": 1,
            "row_hash": "h_v7",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "deleted_at": None,
            "load_origin": "legacy" if merge_mode == "override" else None,
        },
    ]

    source_rows = [
        {"id": "k_same", "val": "v1", "is_active": 1, "row_hash": "h_v1"},
        {"id": "k_upd", "val": "new", "is_active": 1, "row_hash": "h_new"},
        {"id": "k_null_hash", "val": "v2", "is_active": 1, "row_hash": "h_v2"},
        {"id": "k_resurrect", "val": "v3", "is_active": 1, "row_hash": "h_v3"},
        {"id": "k_new", "val": "v8", "is_active": 1, "row_hash": "h_v8"},
        {"id": "k_soft_del", "val": "v7", "is_active": 1, "row_hash": "h_v7"},
    ]
    if merge_mode == "deleted_flag":
        for r in source_rows:
            r["_del"] = r["id"] == "k_soft_del"
        source_rows.append({"id": "k_ins_del", "val": "v9", "is_active": 0, "row_hash": "h_v9", "_del": True})
    elif merge_mode == "override":
        for r in source_rows:
            r["_ov_deleted_at"] = "2026-12-31T08:00:00Z" if r["id"] == "k_soft_del" else None
            r["_ov_keep_owner"] = r["id"] == "k_upd"

    for idx in range(25):
        pad_id = f"k_pad_{idx:02d}"
        pad_hash = f"h_pad_{idx:02d}"
        target_rows_init.append(
            {
                "id": pad_id,
                "val": f"pad_{idx}",
                "is_active": 1,
                "row_hash": pad_hash,
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "deleted_at": None,
                "load_origin": None,
            }
        )
        pad_src: dict[str, Any] = {"id": pad_id, "val": f"pad_{idx}", "is_active": 1, "row_hash": pad_hash}
        if merge_mode == "deleted_flag":
            pad_src["_del"] = False
        elif merge_mode == "override":
            pad_src["_ov_deleted_at"] = None
            pad_src["_ov_keep_owner"] = False
        source_rows.append(pad_src)

    has_owner = merge_mode in ("owner", "override")
    trg_cols = [
        "id",
        "val",
        "is_active",
        "row_hash",
        "created_at",
        "updated_at",
        "deleted_at",
        *(["load_origin"] if has_owner else []),
    ]
    trg_df = _FakeDF(
        [{c: r[c] for c in trg_cols} for r in target_rows_init],
        trg_cols,
    )
    src_cols = list(source_rows[0].keys())
    src_df = _FakeDF(source_rows, src_cols)

    class _Spark:
        catalog = SimpleNamespace(tableExists=lambda _fq: True)

        def table(self, _fq: str) -> _FakeDF:
            return trg_df

    ns = _load_slv_gld_lib_ns(_Spark())
    ns["read_at"] = lambda _fq, _v: trg_df
    spec = ns["NodeSpec"](
        trg_tbl="test_tbl",
        inputs={},
        pk=("id",),
        build=lambda _c: src_df,
        soft_delete_set={"is_active": "0"} if merge_mode != "deleted_flag" else {},
        deleted_flag="_del" if merge_mode == "deleted_flag" else None,
        deleted_at_col="_ov_deleted_at" if merge_mode == "override" else None,
        keep_owner_col="_ov_keep_owner" if merge_mode == "override" else None,
    )

    old_diff = ns["diff_counts"](
        src_df,
        "lh_vv_gold.dbo.test_tbl",
        ("id",),
        deleted_flag=spec.deleted_flag,
        deleted_at_col=spec.deleted_at_col,
        keep_owner_col=spec.keep_owner_col,
    )
    new_diff = ns["compute_pinned_diff"](
        src_df, "lh_vv_gold.dbo.test_tbl", ("id",), spec, trg_ver_before=10, target_exists_flag=True
    )
    for key in ("target_exists", "inserted", "updated", "deactivated"):
        assert new_diff[key] == old_diff[key], f"{merge_mode}:{key}"
    if merge_mode == "deleted_flag":
        for subk in ("insert_deleted", "to_deleted", "undeleted", "deleted_changed"):
            assert new_diff[subk] == old_diff[subk], f"{merge_mode}:{subk}"

    surg_df = ns["_build_surgical_view_df"](src_df, new_diff["keys_df"], spec, new_diff["deactivated"])
    biz_cols = ["id", "val", "is_active"]
    owner_arg = "load_origin" if has_owner else None
    full_sql = ns["sql_merge_target"](
        "lh_vv_gold.dbo.test_tbl",
        "_v_test_tbl_1234",
        biz_cols,
        ("id",),
        spec.soft_delete_set,
        owner_arg,
        spec.deleted_flag,
        spec.deleted_at_col,
        spec.keep_owner_col,
    )
    surg_sql = ns["sql_merge_target_surgical"](
        "lh_vv_gold.dbo.test_tbl",
        "_v_surg_test_tbl_1234",
        biz_cols,
        ("id",),
        spec.soft_delete_set,
        owner_arg,
        spec.deleted_flag,
        spec.deleted_at_col,
        spec.keep_owner_col,
    )

    def _run_sqlite(merge_sql: str, view_name: str, view_df: _FakeDF) -> tuple[list[dict[str, Any]], tuple[int, int]]:
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute(f"CREATE TABLE trg ({', '.join(trg_cols)})")
        for r in target_rows_init:
            conn.execute(
                f"INSERT INTO trg ({', '.join(trg_cols)}) VALUES ({', '.join('?' for _ in trg_cols)})",
                [r[c] for c in trg_cols],
            )
        conn.execute(f"CREATE TABLE {view_name} ({', '.join(view_df.columns)})")
        for r in view_df._rows:
            conn.execute(
                f"INSERT INTO {view_name} ({', '.join(view_df.columns)}) VALUES ({', '.join('?' for _ in view_df.columns)})",
                [r.get(c) for c in view_df.columns],
            )
        counts = _exec_spark_merge_in_sqlite(conn, merge_sql, trg_cols, ("id",))
        final_rows = [dict(r) for r in conn.execute("SELECT * FROM trg ORDER BY id").fetchall()]
        conn.close()
        return final_rows, counts

    rows_full, counts_full = _run_sqlite(full_sql, "_v_test_tbl_1234", src_df)
    rows_surg, counts_surg = _run_sqlite(surg_sql, "_v_surg_test_tbl_1234", surg_df)
    assert rows_surg == rows_full
    assert counts_surg == counts_full
    assert counts_surg == (new_diff["inserted"], new_diff["updated"] + new_diff["deactivated"])
    assert "WHEN NOT MATCHED BY SOURCE" not in surg_sql
    assert surg_sql.rindex("WHEN MATCHED ") < surg_sql.index("WHEN NOT MATCHED ")


def test_inv05_inv07_surgical_merge_guards_version_drift_and_post_commit_repair() -> None:
    executed_sqls: list[str] = []
    before_write_calls: list[int] = []
    state = {"cur_v": 10, "verified": True}
    views: dict[str, _FakeDF] = {}

    class _Spark:
        catalog = SimpleNamespace(
            tableExists=lambda _fq: True,
            dropTempView=lambda v: views.pop(v, None),
        )

        def table(self, _fq: str) -> _FakeDF:
            return _FakeDF([], ["id", "val", "row_hash", "created_at", "updated_at", "deleted_at"])

        def sql(self, query: str, args: Any = None) -> _FakeDF:
            _ = args
            executed_sqls.append(query)
            return _FakeDF([])

    ns = _load_slv_gld_lib_ns(_Spark())
    ns["_current_table_version_and_id"] = lambda _fq, **_kw: (state["cur_v"], "tid-10")
    ns["_surgical_commit_verified"] = lambda _fq, _vb, _d, **_kw: state["verified"]

    with pytest.raises(ns["ConfigError"], match="temp view"):
        ns["sql_merge_target_surgical"]("lh_vv_gold.dbo.t", "bad_view_name", ["id", "val"], ("id",), {})

    spec = ns["NodeSpec"](trg_tbl="t_node", inputs={}, pk=("id",), build=lambda _c: None)
    df = _FakeDF([{"id": "1", "val": "a", "row_hash": "h1"}], ["id", "val", "row_hash"], catalog_views=views)
    keys_df = _FakeDF([{"id": "1", "_merge_op": "UPSERT"}], ["id", "_merge_op"], catalog_views=views)

    base_diff = {
        "target_exists": True,
        "inserted": 1,
        "updated": 0,
        "deactivated": 0,
        "target_rows": 100,
        "trg_ver_before": 10,
        "trg_tid_before": "tid-10",
        "keys_df": keys_df,
        "null_pk_deactivate": 0,
        "deact_distinct_ok": True,
    }

    # 1. Clean surgical path
    ns["merge_target"](
        "lh_vv_gold.dbo.t_node",
        df,
        spec,
        "abc123",
        before_write=lambda: before_write_calls.append(1),
        diff=base_diff,
        ddl_ran=False,
    )
    assert len(executed_sqls) == 1
    assert "_v_surg_t_node_abc123" in executed_sqls[0]
    assert len(before_write_calls) == 1
    assert views == {}

    # 2. Ratio > 25% routes to full MERGE
    executed_sqls.clear()
    ns["merge_target"](
        "lh_vv_gold.dbo.t_node",
        df,
        spec,
        "abc123",
        diff={**base_diff, "target_rows": 3},
        ddl_ran=False,
    )
    assert len(executed_sqls) == 1
    assert "_v_t_node_abc123" in executed_sqls[0]
    assert "_v_surg_" not in executed_sqls[0]

    # 3. ddl_ran=True routes to full MERGE
    executed_sqls.clear()
    ns["merge_target"](
        "lh_vv_gold.dbo.t_node",
        df,
        spec,
        "abc123",
        diff=base_diff,
        ddl_ran=True,
    )
    assert "_v_surg_" not in executed_sqls[0]

    # 4. Version drift before write downgrades to full MERGE
    executed_sqls.clear()
    state["cur_v"] = 11
    ns["merge_target"](
        "lh_vv_gold.dbo.t_node",
        df,
        spec,
        "abc123",
        diff=base_diff,
        ddl_ran=False,
    )
    assert len(executed_sqls) == 1
    assert "_v_surg_" not in executed_sqls[0]

    # 5. Post-commit verification failure triggers immediate full MERGE repair + second before_write
    executed_sqls.clear()
    before_write_calls.clear()
    state["cur_v"] = 10
    state["verified"] = False
    ns["merge_target"](
        "lh_vv_gold.dbo.t_node",
        df,
        spec,
        "abc123",
        before_write=lambda: before_write_calls.append(1),
        diff=base_diff,
        ddl_ran=False,
    )
    assert len(executed_sqls) == 2
    assert "_v_surg_t_node_abc123" in executed_sqls[0]
    assert "_v_t_node_abc123" in executed_sqls[1]
    assert len(before_write_calls) == 2

    # 6. Missing trg_tid_before fails closed to full MERGE (SC-001 / SQL-002)
    executed_sqls.clear()
    state["verified"] = True
    ns["merge_target"](
        "lh_vv_gold.dbo.t_node",
        df,
        spec,
        "abc123",
        diff={**base_diff, "trg_tid_before": None},
        ddl_ran=False,
    )
    assert len(executed_sqls) == 1
    assert "_v_surg_" not in executed_sqls[0]


def _make_orchestrator_harness(
    *,
    parent_fn: Callable[[Any], _FakeDF] | None = None,
    child_fn: Callable[[Any], _FakeDF] | None = None,
    exclusive_fn: Callable[[Any], _FakeDF] | None = None,
    restore_raises: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    pl = "PL_VV_TRANS_SLV_TO_ENR_15M"
    ext_fq = "lh_vv_silver.dbo.slv_src"
    parent_fq = "lh_vv_silver.dbo.slv_parent"
    child_fq = "lh_vv_gold.dbo.gld_child"
    excl_fq = "lh_vv_gold.dbo.gld_excl"

    versions: dict[str, int] = {ext_fq: 5, parent_fq: 1, child_fq: 1, excl_fq: 1}
    table_data: dict[str, list[dict[str, Any]]] = {
        ext_fq: [{"id": "1", "val": "x", "deleted_at": None}],
        parent_fq: [{"id": "1", "val": "old", "row_hash": "h_old", "created_at": "t", "updated_at": "t", "deleted_at": None}],
        child_fq: [{"id": "1", "val": "old", "row_hash": "h_old", "created_at": "t", "updated_at": "t", "deleted_at": None}],
        excl_fq: [{"id": "1", "val": "old", "row_hash": "h_old", "created_at": "t", "updated_at": "t", "deleted_at": None}],
    }
    lock_state = {"exec_id": None}
    appended_logs: dict[str, list[list[dict[str, Any]]]] = {}
    run_log_updates: list[dict[str, Any]] = []
    advanced_calls: list[dict[str, Any]] = []
    conf_store: dict[str, str] = {"spark.sql.shuffle.partitions": "200"}
    run_multiple_calls: list[Any] = []

    class _Conf:
        def get(self, k: str, default: Any = None) -> Any:
            if k not in conf_store and default is not None:
                return default
            if k not in conf_store:
                raise KeyError(k)
            return conf_store[k]

        def set(self, k: str, v: str) -> None:
            if restore_raises and k == "spark.sql.legacy.timeParserPolicy" and v != "LEGACY":
                raise RuntimeError("Simulated conf restore failure")
            conf_store[k] = v

        def unset(self, k: str) -> None:
            if restore_raises and k == "spark.sql.legacy.timeParserPolicy":
                raise RuntimeError("Simulated conf unset failure")
            conf_store.pop(k, None)

    class _Spark:
        conf = _Conf()
        sparkContext = SimpleNamespace(setJobGroup=lambda *_a: None, cancelJobGroup=lambda *_a: None)
        catalog = SimpleNamespace(
            tableExists=lambda fq: fq in table_data,
            dropTempView=lambda _v: None,
        )

        def table(self, fq: str) -> _FakeDF:
            rows = table_data.get(fq, [])
            cols = list(rows[0].keys()) if rows else ["id", "val", "row_hash", "created_at", "updated_at", "deleted_at"]
            return _FakeDF(rows, cols)

    fake_nbu = SimpleNamespace(
        notebook=SimpleNamespace(runMultiple=lambda dag_j, _opts=None: run_multiple_calls.append(dag_j))
    )
    ns = _load_slv_gld_lib_ns(_Spark(), fake_nbu=fake_nbu)
    edge_cls = ns["Edge"]
    cfg_rows = [
        edge_cls(
            pl_name=pl,
            src_schema="lh_vv_silver.dbo",
            src_tbl="slv_src",
            trg_schema="lh_vv_silver.dbo",
            trg_tbl="slv_parent",
            nb_name="NB_PARENT",
            load_mode="RECOMPUTE",
        ),
        edge_cls(
            pl_name=pl,
            src_schema="lh_vv_silver.dbo",
            src_tbl="slv_parent",
            trg_schema="lh_vv_gold.dbo",
            trg_tbl="gld_child",
            nb_name="NB_CHILD",
            load_mode="RECOMPUTE",
        ),
        edge_cls(
            pl_name=pl,
            src_schema="lh_vv_silver.dbo",
            src_tbl="slv_src",
            trg_schema="lh_vv_gold.dbo",
            trg_tbl="gld_excl",
            nb_name="NB_EXCL",
            load_mode="RECOMPUTE",
        ),
    ]

    ns["require_ctrl_columns"] = lambda: None
    ns["_ensure_flow_lock_row"] = lambda *_a: f"wm_flow__{pl}"
    ns["load_config_rows"] = lambda: cfg_rows
    ns["load_edge_wm"] = lambda edges: {
        (e.src_fq, e.trg_fq): {"version": 1 if e.src_fq == parent_fq else 4, "table_id": f"tid-{e.src_fq}"}
        for e in edges
    }
    ns["table_state"] = lambda fq: (
        {"version": versions[fq], "table_id": f"tid-{fq}", "commit_ts": datetime(2026, 12, 31, 9, 0)}
        if fq in versions
        else None
    )
    ns["table_history"] = lambda fq, limit: [
        {
            "version": versions[fq],
            "operation": "MERGE",
            "metrics": {"numTargetRowsInserted": "1", "numTargetRowsUpdated": "0", "numTargetRowsDeleted": "0"},
            "params": {},
            "ts": datetime(2026, 12, 31, 9, 0),
        }
    ]
    ns["_current_table_version"] = lambda fq: versions[fq]
    ns["read_at"] = lambda fq, _v: _Spark().table(fq)
    ns["close_stale_runs"] = lambda *_a: None

    def _acquire(_pl: str, eid: str, _rid: str, _tm: int) -> tuple[bool, str]:
        lock_state["exec_id"] = eid
        return True, eid

    def _release(_pl: str, eid: str, _st: str) -> None:
        if lock_state["exec_id"] == eid:
            lock_state["exec_id"] = None

    def _refresh(_pl: str, eid: str, **_kw: Any) -> None:
        if lock_state["exec_id"] != eid:
            raise ns["ConfigError"]("Mất khoá")

    ns["acquire_flow_lock"] = _acquire
    ns["release_flow_lock"] = _release
    ns["refresh_flow_lock"] = _refresh
    ns["append_rows"] = lambda tbl, rows: appended_logs.setdefault(tbl, []).append(list(rows))
    ns["update_run_log"] = lambda eid, fields: run_log_updates.append({"exec_id": eid, **fields})
    ns["ensure_target"] = lambda *_a, **_kw: None

    def _fake_merge(fq: str, df: _FakeDF, _spec: Any, _tag: str, before_write: Any = None, **_kw: Any) -> None:
        if before_write is not None:
            before_write()
        versions[fq] += 1
        table_data[fq] = [
            {**r, "created_at": "t", "updated_at": "t", "deleted_at": None}
            for r in df._rows
        ]

    ns["merge_target"] = _fake_merge

    orig_advance = ns["advance_edges"]

    def _spy_advance(plan_obj: Any, outcomes_obj: Any, run_id_s: str, tag_s: str) -> int:
        advanced_calls.append(dict(outcomes_obj))
        _ = (plan_obj, run_id_s, tag_s, orig_advance)
        return sum(1 for o in outcomes_obj.values() if o["status"] in ("SUCCESS", "NO_DATA"))

    ns["advance_edges"] = _spy_advance

    p_build = parent_fn or (lambda _ctx: _FakeDF([{"id": "1", "val": "p_new"}], ["id", "val"]))
    c_build = child_fn or (lambda ctx: ctx.input("slv_parent").select("id", "val"))
    e_build = exclusive_fn or (lambda _ctx: _FakeDF([{"id": "1", "val": conf_store.get("spark.sql.legacy.timeParserPolicy", "UNSET")}], ["id", "val"]))

    ns["register_node_spec"](
        "NB_PARENT",
        lambda: ns["NodeSpec"](trg_tbl="slv_parent", inputs={"slv_src": "slv_src"}, pk=("id",), build=p_build),
    )
    ns["register_node_spec"](
        "NB_CHILD",
        lambda: ns["NodeSpec"](trg_tbl="gld_child", inputs={"slv_parent": "slv_parent"}, pk=("id",), build=c_build),
    )
    ns["register_node_spec"](
        "NB_EXCL",
        lambda: ns["NodeSpec"](trg_tbl="gld_excl", inputs={"slv_src": "slv_src"}, pk=("id",), build=e_build),
        session_conf={"spark.sql.legacy.timeParserPolicy": "LEGACY"},
    )

    state = {
        "pl": pl,
        "orch_defaults": {
            "p_pl_name": pl,
            "p_mode": "RUN",
            "p_max_parallel": "4",
            "p_node_timeout_min": "30",
            "p_dag_timeout_min": "60",
            "p_lock_timeout_min": "90",
            "p_history_limit": "1000",
        },
        "versions": versions,
        "table_data": table_data,
        "lock_state": lock_state,
        "appended_logs": appended_logs,
        "run_log_updates": run_log_updates,
        "advanced_calls": advanced_calls,
        "conf_store": conf_store,
        "run_multiple_calls": run_multiple_calls,
    }
    return ns, state


def test_inv09_inv10_inv12_in_process_waves_propagation_exclusive_conf_and_res_shape() -> None:
    observed_parent_policy: list[str | None] = []

    def _parent_build(_ctx: Any) -> _FakeDF:
        observed_parent_policy.append(state["conf_store"].get("spark.sql.legacy.timeParserPolicy"))
        return _FakeDF([{"id": "1", "val": "propagated"}], ["id", "val"])

    ns, state = _make_orchestrator_harness(parent_fn=_parent_build)
    summary = ns["orchestrate"](
        **state["orch_defaults"],
        p_in_process="true",
    )
    assert summary["status"] == "SUCCESS"
    assert summary["tbl_success_count"] == 3
    assert state["lock_state"]["exec_id"] is None
    assert observed_parent_policy == [None]
    assert "spark.sql.legacy.timeParserPolicy" not in state["conf_store"]
    assert state["table_data"]["lh_vv_gold.dbo.gld_excl"][0]["val"] == "LEGACY"
    assert state["table_data"]["lh_vv_gold.dbo.gld_child"][0]["val"] == "propagated"

    # Batched 1 append per wave (wave 1 has NB_PARENT + NB_EXCL, wave 2 has NB_CHILD)
    table_log_batches = state["appended_logs"][ns["T_LOG_TABLE_RUN"]]
    assert len(table_log_batches) == 2
    assert len(table_log_batches[0]) == 2
    assert len(table_log_batches[1]) == 1

    out_v = json.loads(state["run_log_updates"][-1]["output_versions_json"])
    assert out_v == {
        "lh_vv_silver.dbo.slv_parent": 2,
        "lh_vv_gold.dbo.gld_child": 2,
        "lh_vv_gold.dbo.gld_excl": 2,
    }

    # Standalone run_node returns exact res keys with zero extra internal keys
    standalone_spec = ns["REGISTERED_NODE_SPECS"]["NB_PARENT"]["factory"]()
    res = ns["run_node"](standalone_spec, p_mode="DRY_RUN", p_pl_name=state["pl"])
    assert set(res.keys()) == {
        "status",
        "node",
        "pl_name",
        "mode",
        "exec_id",
        "error",
        "inserted",
        "updated",
        "deactivated",
        "trg_version",
        "src_versions",
        "qg",
    }


def test_f6_partial_failure_skips_descendants_while_siblings_complete() -> None:
    child_called = []

    def _fail_parent(_ctx: Any) -> _FakeDF:
        raise RuntimeError("boom parent")

    def _child(_ctx: Any) -> _FakeDF:
        child_called.append(True)
        return _FakeDF([{"id": "1", "val": "never"}], ["id", "val"])

    ns, state = _make_orchestrator_harness(parent_fn=_fail_parent, child_fn=_child)
    with pytest.raises(RuntimeError, match="PARTIAL_FAILED"):
        ns["orchestrate"](**state["orch_defaults"], p_in_process="true")

    assert child_called == []
    assert state["lock_state"]["exec_id"] is None
    outcomes = state["advanced_calls"][0]
    assert outcomes["lh_vv_silver.dbo.slv_parent"]["status"] == "FAILED"
    assert outcomes["lh_vv_gold.dbo.gld_child"]["status"] == "SKIPPED"
    assert outcomes["lh_vv_gold.dbo.gld_excl"]["status"] == "SUCCESS"


def test_inv13_f7_node_timeout_sets_cancel_flag_and_blocks_late_merge() -> None:
    started_ev = threading.Event()
    unblock_ev = threading.Event()
    late_errors: list[str] = []

    def _slow_parent(_ctx: Any) -> _FakeDF:
        started_ev.set()
        unblock_ev.wait(timeout=2.0)
        return _FakeDF([{"id": "1", "val": "late"}], ["id", "val"])

    ns, state = _make_orchestrator_harness(parent_fn=_slow_parent)
    orig_validate = ns["_validate_orch_params"]

    def _fast_timeout_validate(*args: Any, **kwargs: Any) -> dict[str, Any]:
        p = orig_validate(*args, **kwargs)
        p["p_node_timeout_min"] = 0.001
        return p

    ns["_validate_orch_params"] = _fast_timeout_validate

    orig_merge = ns["merge_target"]

    def _checked_merge(fq: str, df: _FakeDF, spec: Any, tag: str, before_write: Any = None, **kw: Any) -> None:
        try:
            orig_merge(fq, df, spec, tag, before_write=before_write, **kw)
        except Exception as exc:
            late_errors.append(f"{fq}:{exc}")
            raise

    ns["merge_target"] = _checked_merge

    with pytest.raises(RuntimeError, match="PARTIAL_FAILED"):
        ns["orchestrate"](**state["orch_defaults"], p_in_process="true")

    unblock_ev.set()
    time.sleep(0.08)

    assert state["versions"]["lh_vv_silver.dbo.slv_parent"] == 1
    assert state["lock_state"]["exec_id"] is None
    outcomes = state["advanced_calls"][0]
    assert outcomes["lh_vv_silver.dbo.slv_parent"]["status"] == "FAILED"
    assert outcomes["lh_vv_gold.dbo.gld_child"]["status"] == "SKIPPED"


def test_f11_and_f12_conf_restore_failure_aborts_waves_and_fallback_switch() -> None:
    child_ran: list[bool] = []
    ns, state = _make_orchestrator_harness(
        child_fn=lambda _c: (child_ran.append(True) or _FakeDF([{"id": "1", "val": "c"}], ["id", "val"])),
        restore_raises=True,
    )
    with pytest.raises(RuntimeError, match="Simulated conf unset failure"):
        ns["orchestrate"](**state["orch_defaults"], p_in_process="true")
    assert child_ran == []
    assert state["lock_state"]["exec_id"] is None
    assert state["run_log_updates"][-1]["status"] == "FAILED"

    # F-12: p_in_process="false" falls back to notebookutils.notebook.runMultiple
    ns2, state2 = _make_orchestrator_harness()
    ns2["collect_outcomes"] = lambda _eid, plan: {
        fq: {"status": "SUCCESS", "error": None, "src_versions": {}, "log": {"trg_version": 2}}
        for fq in plan.candidates
    }
    res2 = ns2["orchestrate"](**state2["orch_defaults"], p_in_process="false")
    assert res2["status"] == "SUCCESS"
    assert len(state2["run_multiple_calls"]) == 1


def test_inv11_inv18_udf_closure_purity_and_null_safe_dedup_parity() -> None:
    def _assert_pure_closure(fn: Any) -> None:
        cells = getattr(fn, "__closure__", None) or ()
        for cell in cells:
            obj = cell.cell_contents
            assert not isinstance(obj, (_FakeDF, _FakeCol)), f"UDF captured DataFrame/Column: {obj!r}"
            cls_name = type(obj).__name__
            assert cls_name not in ("SparkSession", "NodeContext", "_Spark"), f"UDF captured {cls_name}"
            if callable(obj):
                _assert_pure_closure(obj)

    # 1. slv_poi_entity_non_enrich JSON helpers
    ent_raw = (ROOT / "lakehouse" / "nodes" / "silver" / "slv_poi_entity_non_enrich.py").read_text(encoding="utf-8")
    ent_json_cell = ent_raw.split("# %% cell id=b1entityjson", 1)[1].split("# %% cell id=b1entitybuild", 1)[0]
    ent_ns: dict[str, Any] = {}
    exec(compile(ent_json_cell, "b1entityjson", "exec"), ent_ns)  # noqa: S102
    _assert_pure_closure(ent_ns["top_level_text"])
    _assert_pure_closure(ent_ns["_place_type_scan"])
    web_lambda = eval("lambda text: top_level_text(text, 'website_url')", ent_ns)  # noqa: S307
    _assert_pure_closure(web_lambda)
    assert web_lambda(None) == (None, "NULL_JSON")
    assert ent_ns["top_level_text"](None, "website_url") == (None, "NULL_JSON")
    assert ent_ns["top_level_text"]('{"website_url": "https://sun.vn"}', "website_url") == ("https://sun.vn", "OK")
    assert ent_ns["_place_type_scan"](None, "main_category") == (None, "NULL_JSON", 0, False)
    assert ent_ns["_place_type_scan"](None, None) == (None, "NULL_JSON", 0, False)
    assert ent_ns["_place_type_scan"]('{"a": {"main_category": "Hotel"}}', None) == (None, "NO_VALUE", 0, False)

    # 2. gld_srv_poi_info operating_hours helper parity on NULL/duplicate tuples
    info_raw = (ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_poi_info.py").read_text(encoding="utf-8")
    hours_cell = info_raw.split("# %% cell id=srvinfohours", 1)[1].split("# %% cell id=srvinfobuild", 1)[0]
    info_ns: dict[str, Any] = {}
    exec(compile(hours_cell, "srvinfohours", "exec"), info_ns)  # noqa: S102
    op_hours = info_ns["operating_hours"]
    _assert_pure_closure(op_hours)
    hours_lambda = eval("lambda source, text: operating_hours(source, text)", info_ns)  # noqa: S307
    _assert_pure_closure(hours_lambda)
    sample_inputs = [
        ("google", None),
        ("partner", None),
        (None, None),
        ("unknown", None),
        ("google", '[{"open_hour":0,"open_minute":0,"day_of_week":0}]'),
        ("google", '[{"open_hour":0,"open_minute":0,"day_of_week":0}]'),
        ("partner", "{}"),
    ]
    direct = [op_hours(s, t) for s, t in sample_inputs]
    dedup_map = {pair: op_hours(*pair) for pair in dict.fromkeys(sample_inputs)}
    via_null_safe_join = [dedup_map[(s, t)] for s, t in sample_inputs]
    assert via_null_safe_join == direct

    # 3. slv_pn_product_sale decode_price NULL bypass equivalence
    sale_raw = (ROOT / "lakehouse" / "nodes" / "silver" / "slv_pn_product_sale.py").read_text(encoding="utf-8")
    sale_build = sale_raw.split("# %% cell id=pnsalebuild", 1)[1].split("# %% cell id=pnsaleres", 1)[0]
    decode_fn_src = "\n".join(
        ln
        for ln in sale_build.split("DECODE = F.udf", 1)[0].splitlines()
        if not ln.lstrip().startswith("from pyspark")
    )
    sale_ns: dict[str, Any] = {
        "F": _FakeF,
        "T": type("_AnyT", (), {"__getattr__": lambda _s, _n: (lambda *_a, **_kw: None)})(),
        "NodeSpec": lambda **kw: kw,
        "ConfigError": RuntimeError,
        "QualityGateError": RuntimeError,
        "StorageLevel": SimpleNamespace(MEMORY_AND_DISK="MEMORY_AND_DISK"),
        "uuid_md5": lambda *_a: None,
    }
    exec(compile(decode_fn_src, "slvpnsalebuild", "exec"), sale_ns)  # noqa: S102
    _assert_pure_closure(sale_ns["decode_price"])
    for udf_fn in sale_ns["DECODE"].values():
        _assert_pure_closure(udf_fn)
    assert sale_ns["decode_price"](None, 2) is None
    assert sale_ns["decode_price"]("", 2) is None
    assert sale_ns["decode_price"]("125000", 2) == 125000.0
    assert 'F.when(c.isNull(), F.lit(None).cast("double")).otherwise(DECODE[scale](c))' in sale_raw


def test_review_r1_fixes_cancel_recheck_append_fencing_tempview_and_dag_deadline() -> None:
    # 1. SC-001: cancel_event set during refresh_flow_lock round-trip aborts before returning to DDL/MERGE
    cancel_ev = threading.Event()

    class _LockSpark:
        def sql(self, query: str, args: Any = None) -> _FakeDF:
            _ = (query, args)
            cancel_ev.set()
            return _FakeDF([{"lock_exec_id": "exec-1", "lock_at": datetime(2026, 12, 31), "expired": False}])

    class _LockDelta:
        @staticmethod
        def forName(_sp: Any, _fq: str) -> Any:
            return SimpleNamespace(update=lambda *_a: None)

    ns_lock = _load_slv_gld_lib_ns(_LockSpark(), fake_delta_cls=_LockDelta)
    with pytest.raises(RuntimeError, match="quá thời gian"):
        ns_lock["refresh_flow_lock"]("PL_VV_TRANS_SLV_TO_ENR_15M", "exec-1", cancel_event=cancel_ev)

    # 2. SC-002 / SPARK-002: append_target invokes before_write inside with_retry on every attempt
    append_fences: list[int] = []
    append_attempts = {"n": 0}
    views_sink: dict[str, Any] = {"__append_sink__": {}}

    class _FlakyAppendDF(_FakeDF):
        @property
        def write(self) -> Any:
            class _W:
                def format(self, _f: str) -> _W:
                    return self

                def mode(self, _m: str) -> _W:
                    return self

                def option(self, _k: str, _v: str) -> _W:
                    return self

                def saveAsTable(self, _fq: str) -> None:
                    append_attempts["n"] += 1
                    if append_attempts["n"] == 1:
                        raise RuntimeError("ConcurrentAppendException: simulated transient retry")

            return _W()

    ns_app = _load_slv_gld_lib_ns(SimpleNamespace())
    ns_app["find_append_marker"] = lambda *_a, **_kw: None
    ns_app["table_state"] = lambda _fq: {"version": 9, "table_id": "t", "commit_ts": datetime(2026, 12, 31)}
    orig_retry = ns_app["with_retry"]
    ns_app["with_retry"] = lambda fn, lbl, attempts=3, base_s=0.001: orig_retry(fn, lbl, attempts=attempts, base_s=base_s)
    ver_out = ns_app["append_target"](
        "lh_vv_gold.dbo.gld_app",
        _FlakyAppendDF([{"id": "1"}], ["id"], catalog_views=views_sink),
        '{"vv_append":1}',
        "exec-a",
        1000,
        before_write=lambda: append_fences.append(1),
    )
    assert ver_out == 9
    assert len(append_fences) == 2

    # 3. SC-005: _apply_exclusive_session_conf rolls back already-applied keys if a second key fails
    applied_store = {"k1": "orig1"}

    class _PartialFailConf:
        def get(self, k: str, default: Any = None) -> Any:
            if k in applied_store:
                return applied_store[k]
            if default is not None:
                return default
            raise KeyError(k)

        def set(self, k: str, v: str) -> None:
            if k == "k2":
                raise RuntimeError("k2 rejected")
            applied_store[k] = v

        def unset(self, k: str) -> None:
            applied_store.pop(k, None)

    ns_conf = _load_slv_gld_lib_ns(SimpleNamespace(conf=_PartialFailConf()))
    with pytest.raises(RuntimeError, match="k2 rejected"):
        ns_conf["_apply_exclusive_session_conf"]({"k1": "new1", "k2": "new2"})
    assert applied_store["k1"] == "orig1"

    # 4. SC-007 / SQL-007: merge_target drops surg_view in finally even if sql_merge_target_surgical raises
    cat_views: dict[str, _FakeDF] = {}

    class _ViewSpark:
        catalog = SimpleNamespace(
            tableExists=lambda _fq: True,
            dropTempView=lambda v: cat_views.pop(v, None),
        )

        def table(self, _fq: str) -> _FakeDF:
            return _FakeDF([], ["id", "val", "row_hash", "created_at", "updated_at", "deleted_at"])

        def sql(self, _q: str, args: Any = None) -> _FakeDF:
            _ = args
            return _FakeDF([])

    ns_v = _load_slv_gld_lib_ns(_ViewSpark())
    ns_v["sql_merge_target_surgical"] = lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("boom surgical builder"))
    spec_v = ns_v["NodeSpec"](trg_tbl="t_v", inputs={}, pk=("id",), build=lambda _c: None)
    df_v = _FakeDF([{"id": "1", "val": "a", "row_hash": "h1"}], ["id", "val", "row_hash"], catalog_views=cat_views)
    keys_v = _FakeDF([{"id": "1", "_merge_op": "UPSERT"}], ["id", "_merge_op"], catalog_views=cat_views)
    ns_v["merge_target"](
        "lh_vv_gold.dbo.t_v",
        df_v,
        spec_v,
        "tag99",
        diff={
            "target_exists": True,
            "inserted": 1,
            "updated": 0,
            "deactivated": 0,
            "target_rows": 50,
            "trg_ver_before": 3,
            "keys_df": keys_v,
            "null_pk_deactivate": 0,
        },
        ddl_ran=False,
    )
    assert cat_views == {}

    # 5. SC-003 / SPARK-001: expired dag_deadline does not spawn workers or mutate exclusive session_conf
    spawned: list[str] = []
    ns_d, state_d = _make_orchestrator_harness(
        parent_fn=lambda _c: (spawned.append("parent") or _FakeDF([{"id": "1", "val": "p"}], ["id", "val"])),
        exclusive_fn=lambda _c: (spawned.append("excl") or _FakeDF([{"id": "1", "val": "e"}], ["id", "val"])),
    )
    orig_val = ns_d["_validate_orch_params"]
    ns_d["_validate_orch_params"] = lambda *a, **kw: {**orig_val(*a, **kw), "p_dag_timeout_min": 0}
    with pytest.raises(RuntimeError, match="PARTIAL_FAILED"):
        ns_d["orchestrate"](**state_d["orch_defaults"], p_in_process="true")
    assert spawned == []
    assert "spark.sql.legacy.timeParserPolicy" not in state_d["conf_store"]


def test_unmocked_surgical_commit_verified_and_table_id_drift() -> None:
    history_state: dict[str, Any] = {
        "version": 11,
        "table_id": "tid-orig",
        "commits": [],
    }
    executed_sqls: list[str] = []
    views: dict[str, _FakeDF] = {}

    class _VerifySpark:
        catalog = SimpleNamespace(
            tableExists=lambda _fq: True,
            dropTempView=lambda v: views.pop(v, None),
        )

        def table(self, _fq: str) -> _FakeDF:
            return _FakeDF([], ["id", "val", "row_hash", "created_at", "updated_at", "deleted_at"])

        def sql(self, query: str, args: Any = None) -> _FakeDF:
            _ = args
            executed_sqls.append(query)
            return _FakeDF([])

    ns = _load_slv_gld_lib_ns(_VerifySpark())
    ns["_get_fabric_fs"] = lambda: None
    ns["table_state"] = lambda _fq: {
        "version": history_state["version"],
        "table_id": history_state["table_id"],
        "commit_ts": datetime(2026, 12, 31, tzinfo=timezone.utc),
    }
    ns["table_history"] = lambda _fq, _limit=20: list(history_state["commits"])

    diff = {
        "target_exists": True,
        "inserted": 2,
        "updated": 3,
        "deactivated": 1,
        "target_rows": 100,
        "trg_ver_before": 10,
        "trg_tid_before": "tid-orig",
        "null_pk_deactivate": 0,
        "deact_distinct_ok": True,
    }

    # 1. Exact single MERGE commit in (10, 11] passes
    history_state["version"] = 11
    history_state["table_id"] = "tid-orig"
    history_state["commits"] = [
        {
            "version": 11,
            "operation": "MERGE",
            "metrics": {
                "numTargetRowsInserted": "2",
                "numTargetRowsUpdated": "4",
                "numTargetRowsDeleted": "0",
            },
            "params": {},
        }
    ]
    assert ns["_surgical_commit_verified"]("lh_vv_gold.dbo.t_v", 10, diff) is True

    # 2. Auto-compact OPTIMIZE commit alongside MERGE in (10, 12] passes
    history_state["version"] = 12
    history_state["commits"] = [
        {
            "version": 12,
            "operation": "OPTIMIZE",
            "metrics": {"numAddedFiles": "1"},
            "params": {},
        },
        {
            "version": 11,
            "operation": "MERGE",
            "metrics": {
                "numTargetRowsInserted": "2",
                "numTargetRowsUpdated": "4",
                "numTargetRowsDeleted": "0",
            },
            "params": {},
        },
    ]
    assert ns["_surgical_commit_verified"]("lh_vv_gold.dbo.t_v", 10, diff) is True

    # 3. Interleaved foreign data commit in (10, 12] fails closed
    history_state["commits"] = [
        {
            "version": 12,
            "operation": "UPDATE",
            "metrics": {"numUpdatedRows": "1"},
            "params": {},
        },
        history_state["commits"][1],
    ]
    assert ns["_surgical_commit_verified"]("lh_vv_gold.dbo.t_v", 10, diff) is False

    # 4. Missing commit in (10, 12] (version 11 absent) fails closed
    history_state["commits"] = [
        {
            "version": 12,
            "operation": "MERGE",
            "metrics": {
                "numTargetRowsInserted": "2",
                "numTargetRowsUpdated": "4",
                "numTargetRowsDeleted": "0",
            },
            "params": {},
        }
    ]
    assert ns["_surgical_commit_verified"]("lh_vv_gold.dbo.t_v", 10, diff) is False

    # 5. Non-MERGE operation, missing metrics, numTargetRowsDeleted > 0, and count mismatch all fail closed
    history_state["version"] = 11
    for bad_commit in (
        {"version": 11, "operation": "WRITE", "metrics": {"numOutputRows": "6"}, "params": {}},
        {"version": 11, "operation": "MERGE", "metrics": {}, "params": {}},
        {
            "version": 11,
            "operation": "MERGE",
            "metrics": {"numTargetRowsInserted": "2", "numTargetRowsUpdated": "4", "numTargetRowsDeleted": "1"},
            "params": {},
        },
        {
            "version": 11,
            "operation": "MERGE",
            "metrics": {"numTargetRowsInserted": "2", "numTargetRowsUpdated": "3", "numTargetRowsDeleted": "0"},
            "params": {},
        },
    ):
        history_state["commits"] = [bad_commit]
        assert ns["_surgical_commit_verified"]("lh_vv_gold.dbo.t_v", 10, diff) is False

    # 6. Post-commit table_id mismatch (dropped & recreated at v11 with matching counts) fails closed
    history_state["table_id"] = "tid-recreated"
    history_state["commits"] = [
        {
            "version": 11,
            "operation": "MERGE",
            "metrics": {
                "numTargetRowsInserted": "2",
                "numTargetRowsUpdated": "4",
                "numTargetRowsDeleted": "0",
            },
            "params": {},
        }
    ]
    assert ns["_surgical_commit_verified"]("lh_vv_gold.dbo.t_v", 10, diff) is False

    # 7. Pre-write table_id drift at the exact same version number (cur_v == 10, tid-recreated != tid-orig)
    # downgrades to full MERGE without executing surgical MERGE
    spec = ns["NodeSpec"](trg_tbl="t_v", inputs={}, pk=("id",), build=lambda _c: None)
    df = _FakeDF([{"id": "1", "val": "a", "row_hash": "h1"}], ["id", "val", "row_hash"], catalog_views=views)
    keys_df = _FakeDF([{"id": "1", "_merge_op": "UPSERT"}], ["id", "_merge_op"], catalog_views=views)
    history_state["version"] = 10
    history_state["table_id"] = "tid-recreated"
    executed_sqls.clear()
    ns["merge_target"](
        "lh_vv_gold.dbo.t_v",
        df,
        spec,
        "tagtid",
        diff={**diff, "inserted": 1, "updated": 0, "deactivated": 0, "keys_df": keys_df},
        ddl_ran=False,
    )
    assert len(executed_sqls) == 1
    assert "_v_surg_" not in executed_sqls[0]
    assert "_v_t_v_tagtid" in executed_sqls[0]


def test_inv04_inv05_diff_edge_cases_null_pk_duplicate_pk_max_rows_and_unpersist_on_error() -> None:
    views: dict[str, _FakeDF] = {}
    target_holder: dict[str, _FakeDF] = {}
    executed_sqls: list[str] = []

    class _DiffSpark:
        catalog = SimpleNamespace(
            tableExists=lambda _fq: True,
            dropTempView=lambda v: views.pop(v, None),
        )

        def table(self, _fq: str) -> _FakeDF:
            return target_holder["df"]

        def sql(self, query: str, args: Any = None) -> _FakeDF:
            _ = args
            executed_sqls.append(query)
            return _FakeDF([])

    ns = _load_slv_gld_lib_ns(_DiffSpark())
    ns["read_at"] = lambda _fq, _v: target_holder["df"]
    ns["_current_table_version"] = lambda _fq: 5
    ns["_surgical_commit_verified"] = lambda *_a, **_kw: True

    # 1. Composite PK with NULL component in active target DEACTIVATE row -> null_pk_deactivate == 1 -> full MERGE
    comp_spec = ns["NodeSpec"](trg_tbl="t_comp", inputs={}, pk=("k1", "k2"), build=lambda _c: None)
    target_holder["df"] = _FakeDF(
        [
            {"k1": "a", "k2": "1", "val": "v1", "row_hash": "h1", "deleted_at": None},
            {"k1": "b", "k2": None, "val": "orphan", "row_hash": "h2", "deleted_at": None},
            *[
                {"k1": f"p{i}", "k2": "1", "val": "v", "row_hash": f"hp{i}", "deleted_at": None}
                for i in range(10)
            ],
        ],
        ["k1", "k2", "val", "row_hash", "deleted_at"],
    )
    src_comp_full = _FakeDF(
        [
            {"k1": "a", "k2": "1", "val": "v1", "row_hash": "h1"},
            *[{"k1": f"p{i}", "k2": "1", "val": "v", "row_hash": f"hp{i}"} for i in range(10)],
        ],
        ["k1", "k2", "val", "row_hash"],
        catalog_views=views,
    )
    diff_null_pk = ns["compute_pinned_diff"](src_comp_full, "lh_vv_gold.dbo.t_comp", ("k1", "k2"), comp_spec, 5)
    assert diff_null_pk["deactivated"] == 1
    assert diff_null_pk["null_pk_deactivate"] == 1
    assert diff_null_pk["keys_df"] is None

    # 2. Duplicate-PK active target DEACTIVATE rows -> deact_distinct_ok == False -> full MERGE
    id_spec = ns["NodeSpec"](trg_tbl="t_dup", inputs={}, pk=("id",), build=lambda _c: None)
    target_holder["df"] = _FakeDF(
        [
            {"id": "dup", "val": "x1", "row_hash": "hx1", "deleted_at": None},
            {"id": "dup", "val": "x2", "row_hash": "hx2", "deleted_at": None},
            *[{"id": f"ok_{i}", "val": "v", "row_hash": f"hok_{i}", "deleted_at": None} for i in range(10)],
        ],
        ["id", "val", "row_hash", "deleted_at"],
    )
    src_dup = _FakeDF(
        [{"id": f"ok_{i}", "val": "v", "row_hash": f"hok_{i}"} for i in range(10)],
        ["id", "val", "row_hash"],
        catalog_views=views,
    )
    diff_dup = ns["compute_pinned_diff"](src_dup, "lh_vv_gold.dbo.t_dup", ("id",), id_spec, 5)
    assert diff_dup["deactivated"] == 2
    assert diff_dup["deact_distinct_ok"] is False
    executed_sqls.clear()
    ns["merge_target"]("lh_vv_gold.dbo.t_dup", src_dup, id_spec, "tagdup", diff=diff_dup, ddl_ran=False)
    assert len(executed_sqls) == 1
    assert "_v_surg_" not in executed_sqls[0]

    # 3. total_chg == 0 -> keys_df is None; total_chg > SURGICAL_MERGE_MAX_ROWS -> full MERGE
    target_holder["df"] = _FakeDF(
        [{"id": "1", "val": "v1", "row_hash": "h1", "deleted_at": None}],
        ["id", "val", "row_hash", "deleted_at"],
    )
    src_same = _FakeDF([{"id": "1", "val": "v1", "row_hash": "h1"}], ["id", "val", "row_hash"], catalog_views=views)
    diff_zero = ns["compute_pinned_diff"](src_same, "lh_vv_gold.dbo.t_dup", ("id",), id_spec, 5)
    assert (diff_zero["inserted"], diff_zero["updated"], diff_zero["deactivated"]) == (0, 0, 0)
    assert diff_zero["keys_df"] is None

    executed_sqls.clear()
    ns["merge_target"](
        "lh_vv_gold.dbo.t_dup",
        src_same,
        id_spec,
        "tagbig",
        diff={
            "target_exists": True,
            "inserted": 50001,
            "updated": 0,
            "deactivated": 0,
            "target_rows": 500000,
            "trg_ver_before": 5,
            "keys_df": _FakeDF([{"id": "1", "_merge_op": "UPSERT"}], ["id", "_merge_op"], catalog_views=views),
            "null_pk_deactivate": 0,
            "deact_distinct_ok": True,
        },
        ddl_ran=False,
    )
    assert len(executed_sqls) == 1
    assert "_v_surg_" not in executed_sqls[0]

    # 4. Non-null t.row_hash vs NULL s.row_hash & keep_owner_col when target lacks load_origin
    ov_spec = ns["NodeSpec"](
        trg_tbl="t_ov",
        inputs={},
        pk=("id",),
        build=lambda _c: None,
        deleted_at_col="_ov_del",
        keep_owner_col="_ov_keep",
    )
    target_holder["df"] = _FakeDF(
        [{"id": "1", "val": "v1", "row_hash": "h_non_null", "deleted_at": None}],
        ["id", "val", "row_hash", "deleted_at"],
    )
    src_ov = _FakeDF(
        [{"id": "1", "val": "v1", "row_hash": None, "_ov_del": None, "_ov_keep": True}],
        ["id", "val", "row_hash", "_ov_del", "_ov_keep"],
    )
    diff_ov = ns["compute_pinned_diff"](src_ov, "lh_vv_gold.dbo.t_ov", ("id",), ov_spec, 5)
    assert diff_ov["updated"] == 1

    # 5. STATE-004: exception during agg().first() unpersists joined DataFrame cleanly
    unpersisted_joined: list[bool] = []
    orig_df_join = _FakeDF.join

    def _boom_join(self_df: _FakeDF, other: _FakeDF, on: Any, how: str = "inner") -> _FakeDF:
        j = orig_df_join(self_df, other, on, how)
        orig_unpersist = j.unpersist
        j.unpersist = lambda: (unpersisted_joined.append(True) or orig_unpersist())  # type: ignore[method-assign]
        j.agg = lambda *_a: (_ for _ in ()).throw(RuntimeError("agg boom"))  # type: ignore[method-assign]
        return j

    _FakeDF.join = _boom_join  # type: ignore[method-assign]
    try:
        src_boom = _FakeDF([{"id": "1", "val": "v1", "row_hash": "h1"}], ["id", "val", "row_hash"])
        with pytest.raises(RuntimeError, match="agg boom"):
            ns["compute_pinned_diff"](src_boom, "lh_vv_gold.dbo.t_dup", ("id",), id_spec, 5)
    finally:
        _FakeDF.join = orig_df_join  # type: ignore[method-assign]
    assert unpersisted_joined == [True]


def test_state001_cancel_recheck_before_sql_and_zombie_retains_lock_and_session_conf() -> None:
    # 1. Cancel event firing during _current_table_version_and_id (after before_write) blocks spark.sql
    cancel_ev = threading.Event()
    executed_sqls: list[str] = []
    views: dict[str, _FakeDF] = {}

    class _CancelSpark:
        catalog = SimpleNamespace(
            tableExists=lambda _fq: True,
            dropTempView=lambda v: views.pop(v, None),
        )

        def table(self, _fq: str) -> _FakeDF:
            return _FakeDF([], ["id", "val", "row_hash", "created_at", "updated_at", "deleted_at"])

        def sql(self, query: str, args: Any = None) -> _FakeDF:
            _ = args
            executed_sqls.append(query)
            return _FakeDF([])

    ns = _load_slv_gld_lib_ns(_CancelSpark())

    def _slow_version_sets_cancel(_fq: str, **_kw: Any) -> tuple[int, str]:
        cancel_ev.set()
        return 10, "tid-10"

    ns["_current_table_version_and_id"] = _slow_version_sets_cancel
    spec = ns["NodeSpec"](trg_tbl="t_cancel", inputs={}, pk=("id",), build=lambda _c: None)
    df = _FakeDF([{"id": "1", "val": "a", "row_hash": "h1"}], ["id", "val", "row_hash"], catalog_views=views)
    keys_df = _FakeDF([{"id": "1", "_merge_op": "UPSERT"}], ["id", "_merge_op"], catalog_views=views)
    with pytest.raises(RuntimeError, match="quá thời gian"):
        ns["merge_target"](
            "lh_vv_gold.dbo.t_cancel",
            df,
            spec,
            "tagc",
            before_write=lambda: None,
            check_cancel=lambda: (_ for _ in ()).throw(RuntimeError("quá thời gian")) if cancel_ev.is_set() else None,
            diff={
                "target_exists": True,
                "inserted": 1,
                "updated": 0,
                "deactivated": 0,
                "target_rows": 50,
                "trg_ver_before": 10,
                "trg_tid_before": "tid-10",
                "keys_df": keys_df,
                "null_pk_deactivate": 0,
                "deact_distinct_ok": True,
            },
            ddl_ran=False,
        )
    assert executed_sqls == []
    assert views == {}

    # 2. Unkillable exclusive zombie thread: session_conf is NOT restored under live thread and flow lock is RETAINED
    excl_unblock = threading.Event()
    excl_finished = threading.Event()
    observed_midflight_conf: list[str | None] = []

    def _zombie_exclusive(_ctx: Any) -> _FakeDF:
        try:
            excl_unblock.wait(timeout=10.0)
            observed_midflight_conf.append(state_z["conf_store"].get("spark.sql.legacy.timeParserPolicy"))
            return _FakeDF([{"id": "1", "val": "z"}], ["id", "val"])
        finally:
            excl_finished.set()

    ns_z, state_z = _make_orchestrator_harness(exclusive_fn=_zombie_exclusive)
    ns_z["ZOMBIE_SLOT_WAIT_MAX_S"] = 0.05
    ns_z["ZOMBIE_FINAL_WAIT_MIN_S"] = 0.05
    ns_z["ZOMBIE_FINAL_WAIT_MAX_S"] = 0.08
    orig_val_z = ns_z["_validate_orch_params"]
    ns_z["_validate_orch_params"] = lambda *a, **kw: {**orig_val_z(*a, **kw), "p_node_timeout_min": 0.008}

    try:
        with pytest.raises(RuntimeError, match="PARTIAL_FAILED"):
            ns_z["orchestrate"](**state_z["orch_defaults"], p_in_process="true")

        # While zombie thread is still alive right after orchestrate exits:
        assert state_z["conf_store"].get("spark.sql.legacy.timeParserPolicy") == "LEGACY"
        assert state_z["lock_state"]["exec_id"] is not None
        assert "giữ khoá luồng" in (state_z["run_log_updates"][-1]["error_message"] or "")
    finally:
        excl_unblock.set()
        excl_finished.wait(timeout=5.0)

    assert observed_midflight_conf == ["LEGACY"]


def test_sql001_quarantine_null_safe_antijoin_and_spark_rt02_batch_scan_parity() -> None:
    # 1. SQL-001: slv_ref_dictionary_amenities.quarantine removes conflicting rows even when a KEY column is NULL
    dict_raw = (ROOT / "lakehouse" / "nodes" / "silver" / "slv_ref_dictionary_amenities.py").read_text(encoding="utf-8")
    dict_build = dict_raw.split("# %% cell id=dictbuild", 1)[1].split("# %% cell id=dictselftest", 1)[0]
    q_src = dict_build.split("def _explode_labels", 1)[0]
    dict_ns: dict[str, Any] = {
        "F": _FakeF,
        "Window": SimpleNamespace(partitionBy=lambda *_a: SimpleNamespace(orderBy=lambda *_o: None)),
        "StorageLevel": SimpleNamespace(MEMORY_AND_DISK="MEMORY_AND_DISK"),
        "QualityGateError": RuntimeError,
    }
    exec(compile(q_src, "dict_quarantine", "exec"), dict_ns)  # noqa: S102
    key_cols = list(dict_ns["KEY"])
    all_cols = [*key_cols, "is_category", "enum_map_id", "business_sector_code"]
    j_df = _FakeDF(
        [
            {
                "source_name": "google",
                "map_type": "gg_type",
                "enum_map_value": "spa",
                "enum_group_code": "main_category",
                "enum_code": None,
                "lang": "vi",
                "is_category": True,
                "enum_map_id": "m1",
                "business_sector_code": "spa_n_wellness",
            },
            {
                "source_name": "google",
                "map_type": "gg_type",
                "enum_map_value": "spa",
                "enum_group_code": "core_competency",
                "enum_code": "spa_2",
                "lang": "vi",
                "is_category": True,
                "enum_map_id": "m2",
                "business_sector_code": "spa_n_wellness",
            },
            {
                "source_name": "google",
                "map_type": "gg_type",
                "enum_map_value": "hotel",
                "enum_group_code": "main_category",
                "enum_code": "hotel_1",
                "lang": "vi",
                "is_category": True,
                "enum_map_id": "m3",
                "business_sector_code": "accommodation",
            },
        ],
        all_cols,
    )
    out_j, q_counts = dict_ns["quarantine"](j_df)
    assert q_counts["gg_type_multi_category"] == 2
    assert out_j.count() == 1
    assert out_j.collect()[0]["enum_map_value"] == "hotel"

    # 2. SPARK-RT-02: _place_type_scan_batch single-parse parity against _place_type_scan across all groups & NULL/invalid
    ent_raw = (ROOT / "lakehouse" / "nodes" / "silver" / "slv_poi_entity_non_enrich.py").read_text(encoding="utf-8")
    ent_json_cell = ent_raw.split("# %% cell id=b1entityjson", 1)[1].split("# %% cell id=b1entitybuild", 1)[0]
    ent_ns: dict[str, Any] = {}
    exec(compile(ent_json_cell, "b1entityjson_batch", "exec"), ent_ns)  # noqa: S102
    scan_one = ent_ns["_place_type_scan"]
    scan_batch = ent_ns["_place_type_scan_batch"]
    groups = ("business_category", "core_competency", "main_category")
    docs = [
        None,
        "null",
        "{bad_json",
        '["array_root"]',
        '{"policies": {"main_category": "Ignored"}, "facilities": {"main_category": ["Hotel", "Resort"]}}',
        '{"a_sec": {"main_category": "Hotel"}, "b_sec": {"core_competency": "Spa"}}',
        '{"a_sec": {"main_category": 123}}',
    ]
    for raw_doc in docs:
        by_group, null_status, hit_groups = scan_batch(raw_doc, groups)
        assert (None, null_status, 0, False) == scan_one(raw_doc, None)
        expected_hits = []
        for eg in groups:
            got_eg = by_group.get(eg, (None, null_status, 0, False))
            assert got_eg == scan_one(raw_doc, eg)
            if got_eg[0] is not None:
                expected_hits.append(eg)
        assert hit_groups == expected_hits


def test_stage2_fused_actions_empty_roles_qg_fastpath_and_lock_preread() -> None:
    ns = _load_slv_gld_lib_ns(SimpleNamespace())

    read_lock_calls = 0

    def _fake_read_lock(_pl: str, _to: int) -> dict[str, Any]:
        nonlocal read_lock_calls
        read_lock_calls += 1
        out_exec = "exec-fast" if read_lock_calls >= 2 else None
        return {"lock_exec_id": out_exec, "lock_at": "2026-12-31T00:00:00", "expired": False}

    ns["read_flow_lock"] = _fake_read_lock
    ns["_update_lock_row"] = lambda *_a, **_kw: None
    ns["_ensure_flow_lock_row"]("PL_VV_TRANS_SLV_TO_ENR_15M", "NB_00", 35)
    ok, who = ns["acquire_flow_lock"]("PL_VV_TRANS_SLV_TO_ENR_15M", "exec-fast", "run-fast", 35)
    assert (ok, who) == (True, None)
    assert read_lock_calls == 2

    collect_calls = 0

    class _UnionProbeDF:
        def __init__(self, rows: list[dict[str, str]]) -> None:
            self._rows = rows

        def select(self, *_a: Any) -> _UnionProbeDF:
            return self

        def limit(self, n: int) -> _UnionProbeDF:
            return _UnionProbeDF(self._rows[:n])

        def unionAll(self, other: _UnionProbeDF) -> _UnionProbeDF:
            return _UnionProbeDF(self._rows + other._rows)

        def collect(self) -> list[dict[str, str]]:
            nonlocal collect_calls
            collect_calls += 1
            return list(self._rows)

    role_data = {"a": [{"_role": "a"}], "b": [], "c": [{"_role": "c"}]}
    dummy_spec = ns["NodeSpec"](trg_tbl="t", inputs={"a": "ta", "b": "tb", "c": "tc"}, pk=("id",), build=lambda _c: None)
    ctx = ns["NodeContext"](dummy_spec, "lh.dbo.t", {}, {}, "e1", "DRY_RUN")
    ctx.input = lambda r, live_only=True: _UnionProbeDF(role_data[r])  # type: ignore[method-assign]
    missing_roles = ctx.empty_roles(("a", "b", "c"))
    assert missing_roles == ["b"]
    assert collect_calls == 1

    ns["F"].countDistinct = lambda *_cols: _FakeCol("cd")  # type: ignore[attr-defined]
    groupby_calls = 0

    class _QgDF:
        def __init__(self, agg_dict: dict[str, int], dup_cnt: int = 0) -> None:
            self._agg = agg_dict
            self._dup = dup_cnt

        def agg(self, *_exprs: Any) -> Any:
            return SimpleNamespace(first=lambda: _FakeRow(self._agg))

        def where(self, *_a: Any) -> _QgDF:
            return self

        def groupBy(self, *_a: Any) -> Any:
            nonlocal groupby_calls
            groupby_calls += 1
            return SimpleNamespace(count=lambda: SimpleNamespace(where=lambda _w: SimpleNamespace(count=lambda: self._dup)))

    spec_qg = ns["NodeSpec"](
        trg_tbl="t_qg",
        inputs={},
        pk=("id",),
        build=lambda _c: None,
        unique_checks=(("u_code", ("code",), "src = 'p'"),),
    )
    ctx_qg = ns["NodeContext"](spec_qg, "lh.dbo.t_qg", {}, {}, "e2", "DRY_RUN")
    qg_ok = ns["quality_gate"](
        spec_qg,
        _QgDF({"_rows": 100, "_pk_null": 0, "_pk_dist": 100, "_uc_n_0": 10, "_uc_d_0": 10}),
        ctx_qg,
    )
    assert qg_ok["blocks"] == {"pk_null": 0, "pk_duplicate": 0, "u_code": 0}
    assert groupby_calls == 0

    with pytest.raises(ns["QualityGateError"]):
        ns["quality_gate"](
            spec_qg,
            _QgDF({"_rows": 100, "_pk_null": 0, "_pk_dist": 99, "_uc_n_0": 10, "_uc_d_0": 9}, dup_cnt=1),
            ctx_qg,
        )
    assert groupby_calls == 2

