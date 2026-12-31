from __future__ import annotations

import ast
import collections
import hashlib
import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import pytest

from lakehouse.vsvn_core.migrations.kit import LockGuard, MigrationError, MigrationRunner

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_PATH = (
    ROOT / "lakehouse" / "migrations" / "20261229_01_backfill_gld_srv_poi_info_source_id.py"
)
POI_INFO_NODE_PATH = ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_poi_info.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("mig_20261229_01", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_assign_literal(path: Path, name: str) -> Any:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return ast.literal_eval(node.value)
    raise AssertionError(f"Assignment {name!r} not found in {path}")


def _uuid_md5(*parts: str) -> str:
    h = hashlib.md5("".join(parts).encode("utf-8")).hexdigest()
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def _compute_row_hash(row: dict[str, Any], cols: tuple[str, ...]) -> str:
    payload = {c: row[c] for c in cols if row.get(c) is not None}
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _realistic_gld_dtypes(mod: Any) -> list[tuple[str, str]]:
    overrides = {
        "lat": "double",
        "lng": "double",
        "is_verified": "boolean",
        "is_recommended": "boolean",
        "is_bookable": "boolean",
        "is_active": "boolean",
        "rating_overall": "decimal(4,2)",
        "rating_count": "int",
        "review_count": "int",
        "price_level": "int",
        "price_min": "decimal(18,2)",
        "price_max": "decimal(18,2)",
    }
    return [(c, overrides.get(c, "string")) for c in mod.NODE_HASH_COLS] + [
        ("row_hash", "string"),
        ("created_at", "timestamp"),
        ("updated_at", "timestamp"),
        ("deleted_at", "timestamp"),
        ("load_origin", "string"),
    ]


def _make_gld_row(
    mod: Any,
    *,
    poi_id: str,
    source_name: str | None,
    source_id: str | None,
    load_origin: str | None = None,
    deleted_at: str | None = None,
    is_active: bool = True,
    row_hash: str | None = "__AUTO__",
    hash_cols: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {c: None for c in mod.NODE_HASH_COLS}
    row["poi_id"] = poi_id
    row["poi_name"] = f"POI {poi_id[:6]}"
    row["source_name"] = source_name
    row["source_id"] = source_id
    row["is_active"] = is_active
    row["is_recommended"] = source_name == "partner"
    row["rating_count"] = 12 if source_name == "google" else None
    cols = hash_cols if hash_cols is not None else mod.NODE_HASH_COLS
    row["row_hash"] = _compute_row_hash(row, cols) if row_hash == "__AUTO__" else row_hash
    row["created_at"] = "2026-12-01T00:00:00Z"
    row["updated_at"] = "2026-12-20T00:00:00Z"
    row["deleted_at"] = deleted_at
    row["load_origin"] = load_origin
    return row


class _FakeDF:
    def __init__(
        self,
        rows: list[dict[str, Any]],
        dtypes: list[tuple[str, str]] | None = None,
        spark: _FakeSpark | None = None,
    ) -> None:
        self._rows = [dict(r) for r in rows]
        self.dtypes = dtypes or []
        self._spark = spark
        self.persisted = False
        self.unpersisted = False

    def persist(self) -> _FakeDF:
        self.persisted = True
        return self

    def unpersist(self) -> _FakeDF:
        self.unpersisted = True
        return self

    def count(self) -> int:
        return len(self._rows)

    def collect(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._rows]

    def createOrReplaceTempView(self, name: str) -> None:
        assert self._spark is not None
        self._spark.views[name] = [dict(r) for r in self._rows]


class _FakeCatalog:
    def __init__(self, spark: _FakeSpark) -> None:
        self._spark = spark

    def tableExists(self, fq: str) -> bool:
        return fq in self._spark.tables

    def dropTempView(self, name: str) -> bool:
        self._spark.views.pop(name, None)
        return True


class _FakeSpark:
    def __init__(
        self,
        mod: Any,
        *,
        gld_rows: list[dict[str, Any]],
        slv_rows: list[dict[str, Any]],
        lmap_rows: list[dict[str, Any]] | None = None,
        gld_dtypes: list[tuple[str, str]] | None = None,
        slv_dtypes: list[tuple[str, str]] | None = None,
        lmap_dtypes: list[tuple[str, str]] | None = None,
        fail_merge_once_with: Exception | None = None,
        corrupt_merge_metrics: dict[str, Any] | None = None,
        tamper_non_target_col_on_merge: bool = False,
        append_concurrent_commit_after_merge: bool = False,
    ) -> None:
        self.mod = mod
        self.catalog = _FakeCatalog(self)
        self.views: dict[str, list[dict[str, Any]]] = {}
        self.sql_log: list[str] = []
        self.merge_calls = 0
        self.fail_merge_once_with = fail_merge_once_with
        self.corrupt_merge_metrics = corrupt_merge_metrics
        self.tamper_non_target_col_on_merge = tamper_non_target_col_on_merge
        self.append_concurrent_commit_after_merge = append_concurrent_commit_after_merge

        self.tables: dict[str, dict[str, Any]] = {
            mod.GLD_FQ: {
                "dtypes": gld_dtypes if gld_dtypes is not None else _realistic_gld_dtypes(mod),
                "snapshots": {1: [dict(r) for r in gld_rows]},
                "history": [{"version": 1, "operation": "ADD COLUMNS", "operationMetrics": {}}],
            },
            mod.SLV_FQ: {
                "dtypes": slv_dtypes
                if slv_dtypes is not None
                else [("poi_id", "string"), ("source_name", "string"), ("source_id", "string")],
                "snapshots": {1: [dict(r) for r in slv_rows]},
                "history": [{"version": 1, "operation": "MERGE", "operationMetrics": {}}],
            },
        }
        if lmap_rows is not None:
            self.tables[mod.LEGACY_MAP_FQ] = {
                "dtypes": lmap_dtypes
                if lmap_dtypes is not None
                else [
                    ("poi_id", "string"),
                    ("source_name", "string"),
                    ("source_id", "string"),
                    ("poi_id_status", "string"),
                ],
                "snapshots": {1: [dict(r) for r in lmap_rows]},
                "history": [{"version": 1, "operation": "WRITE", "operationMetrics": {}}],
            }

    def _latest_ver(self, fq: str) -> int:
        return max(self.tables[fq]["snapshots"])

    def _rows_at(self, fq: str, ver: int | None = None) -> list[dict[str, Any]]:
        v = self._latest_ver(fq) if ver is None else ver
        return [dict(r) for r in self.tables[fq]["snapshots"][v]]

    def _canon(self, sn: str | None, sid: str | None) -> str | None:
        if not sn or not sn.strip() or not sid or not sid.strip():
            return None
        if sn.strip().lower() == "partner":
            return _uuid_md5(sid, "partner")
        return _uuid_md5(sn, sid)

    def _classify_rows(self, v_gld: int, v_slv: int, v_lmap: int | None) -> list[dict[str, Any]]:
        gld_rows = self._rows_at(self.mod.GLD_FQ, v_gld)
        slv_by_id = {r["poi_id"]: r for r in self._rows_at(self.mod.SLV_FQ, v_slv)}
        lmap_by_id: dict[str, dict[str, Any]] = {}
        if v_lmap is not None:
            lmap_valid = [
                r
                for r in self._rows_at(self.mod.LEGACY_MAP_FQ, v_lmap)
                if r.get("poi_id_status") == "OK"
                and r.get("poi_id")
                and r.get("source_id") is not None
                and str(r["source_id"]).strip()
            ]
            lmap_valid.sort(key=lambda r: (1 if r.get("source_name") is None else 0, r.get("source_name") or "", r["source_id"]))
            for r in lmap_valid:
                lmap_by_id.setdefault(r["poi_id"], r)

        gld_cols = [n for n, _ in self.tables[self.mod.GLD_FQ]["dtypes"]]
        phys_cols = self.mod.physical_hash_cols(gld_cols)

        out: list[dict[str, Any]] = []
        for g in gld_rows:
            if g.get("source_id") is not None and str(g["source_id"]).strip() != "":
                continue
            h_node = _compute_row_hash(g, self.mod.NODE_HASH_COLS)
            h_phys = _compute_row_hash(g, phys_cols)
            hash_ok = g.get("row_hash") is not None and g["row_hash"] in (h_node, h_phys)
            s = slv_by_id.get(g["poi_id"])
            l = lmap_by_id.get(g["poi_id"]) if v_lmap is not None else None
            cand_sid = None

            if s is not None:
                s_sid = s.get("source_id")
                if s_sid is None or str(s_sid).strip() == "":
                    cls = "SILVER_NULL_LIVE" if g.get("deleted_at") is None else "SILVER_NULL_DELETED"
                else:
                    cand_sid = s_sid
                    src_ok = (g.get("source_name") == s.get("source_name")) or (
                        g.get("source_name") is None and g.get("load_origin") == "LEGACY_INIT"
                    )
                    if not src_ok:
                        cls = "SOURCE_MISMATCH"
                    elif g["poi_id"] != self._canon(s.get("source_name"), s_sid):
                        cls = "POI_ID_MISMATCH"
                    elif not hash_ok:
                        cls = "UNPROVEN_HASH"
                    else:
                        cls = "FILLABLE_SILVER"
            elif l is not None:
                cand_sid = l["source_id"]
                src_ok = (g.get("source_name") == l.get("source_name")) or (
                    g.get("source_name") is None and g.get("load_origin") == "LEGACY_INIT"
                )
                if not src_ok:
                    cls = "SOURCE_MISMATCH"
                elif g["poi_id"] != self._canon(l.get("source_name"), l["source_id"]):
                    cls = "POI_ID_MISMATCH"
                elif not hash_ok:
                    cls = "UNPROVEN_HASH"
                else:
                    cls = "FILLABLE_LEGACY_MAP"
            else:
                if g.get("deleted_at") is None and g.get("load_origin") == "LEGACY_INIT":
                    cls = "ORPHAN_OWNER_KEPT"
                elif g.get("deleted_at") is None:
                    cls = "ORPHAN_LIVE_BLOCKING"
                else:
                    cls = "ORPHAN_SOFT_DELETED"

            out.append(
                {
                    "poi_id": g["poi_id"],
                    "load_origin_cls": g.get("load_origin") or "__NULL__",
                    "is_live": g.get("deleted_at") is None,
                    "old_hash": g.get("row_hash"),
                    "candidate_source_id": cand_sid,
                    "cls": cls,
                }
            )
        return out

    def sql(self, query: str) -> _FakeDF:
        self.sql_log.append(query)
        q = " ".join(query.strip().split())

        assert not re.search(r"\(\s*DESCRIBE\s+HISTORY\b", q, re.I), (
            f"INV-007 violation: DESCRIBE HISTORY inside subquery: {q}"
        )
        assert not q.upper().startswith("RESTORE "), "RESTORE TABLE must never be executed"

        m_hist = re.match(r"^DESCRIBE HISTORY (\S+) LIMIT (\d+)$", q, re.I)
        if m_hist:
            fq, lim = m_hist.group(1), int(m_hist.group(2))
            entries = list(reversed(self.tables[fq]["history"]))[:lim]
            return _FakeDF(entries, spark=self)

        m_lim0 = re.match(r"^SELECT \* FROM (\S+) VERSION AS OF (\d+) LIMIT 0$", q, re.I)
        if m_lim0:
            fq = m_lim0.group(1)
            return _FakeDF([], dtypes=list(self.tables[fq]["dtypes"]), spark=self)

        m_cnt_ver = re.match(r"^SELECT COUNT\(\*\) AS cnt FROM (\S+) VERSION AS OF (\d+)$", q, re.I)
        if m_cnt_ver:
            fq, ver = m_cnt_ver.group(1), int(m_cnt_ver.group(2))
            return _FakeDF([{"cnt": len(self._rows_at(fq, ver))}], spark=self)

        if q.startswith("SELECT COUNT(*) AS dup_cnt FROM"):
            m = re.search(r"FROM (\S+) VERSION AS OF (\d+)", q)
            assert m is not None
            rows = self._rows_at(m.group(1), int(m.group(2)))
            counts: dict[Any, int] = {}
            for r in rows:
                counts[r["poi_id"]] = counts.get(r["poi_id"], 0) + 1
            dups = sum(1 for c in counts.values() if c > 1)
            return _FakeDF([{"dup_cnt": dups}], spark=self)

        if q.startswith("SELECT COUNT(*) AS conflict_cnt FROM"):
            m = re.search(r"FROM (\S+) VERSION AS OF (\d+)", q)
            assert m is not None
            rows = self._rows_at(m.group(1), int(m.group(2)))
            by_poi: dict[str, set[tuple[bool, Any, str]]] = {}
            for r in rows:
                if (
                    r.get("poi_id_status") == "OK"
                    and r.get("poi_id")
                    and r.get("source_id") is not None
                    and str(r["source_id"]).strip()
                ):
                    sn = r.get("source_name")
                    by_poi.setdefault(r["poi_id"], set()).add((sn is None, sn, r["source_id"]))
            conflicts = sum(1 for vals in by_poi.values() if len(vals) > 1)
            return _FakeDF([{"conflict_cnt": conflicts}], spark=self)

        if q.startswith("SELECT COUNT(*) AS mismatch_cnt FROM"):
            m = re.search(r"FROM (\S+) VERSION AS OF (\d+)", q)
            assert m is not None
            rows = self._rows_at(m.group(1), int(m.group(2)))
            cnt = 0
            for r in rows:
                sid = r.get("source_id")
                if sid is not None and str(sid).strip() != "":
                    if r.get("poi_id") != self._canon(r.get("source_name"), sid):
                        cnt += 1
            return _FakeDF([{"mismatch_cnt": cnt}], spark=self)

        if q.startswith("SELECT `cls`, `load_origin_cls`, `is_live`, COUNT(*) AS `cnt`"):
            v_gld, v_slv, v_lmap = self._extract_versions(q)
            classified = self._classify_rows(v_gld, v_slv, v_lmap)
            grouped: dict[tuple[str, str, bool], int] = {}
            for r in classified:
                key = (r["cls"], r["load_origin_cls"], r["is_live"])
                grouped[key] = grouped.get(key, 0) + 1
            rows = [
                {"cls": k[0], "load_origin_cls": k[1], "is_live": k[2], "cnt": v}
                for k, v in sorted(grouped.items())
            ]
            return _FakeDF(rows, spark=self)

        if q.startswith("SELECT `poi_id`, `candidate_source_id` AS `source_id`, `old_hash`"):
            v_gld, v_slv, v_lmap = self._extract_versions(q)
            classified = self._classify_rows(v_gld, v_slv, v_lmap)
            rows = [
                {"poi_id": r["poi_id"], "source_id": r["candidate_source_id"], "old_hash": r["old_hash"]}
                for r in classified
                if r["cls"] in self.mod.FILLABLE_CLASSES
            ]
            return _FakeDF(rows, spark=self)

        if q.startswith("MERGE INTO "):
            self.merge_calls += 1
            if self.fail_merge_once_with is not None:
                exc = self.fail_merge_once_with
                self.fail_merge_once_with = None
                raise exc
            m = re.match(r"^MERGE INTO (\S+) AS t USING (\S+) AS s ", q)
            assert m is not None
            fq, view_name = m.group(1), m.group(2)
            vrows = self.views[view_name]
            lookup: dict[str, list[dict[str, Any]]] = {}
            for vr in vrows:
                lookup.setdefault(vr["poi_id"], []).append(vr)
            cur = self._rows_at(fq)
            updated = 0
            new_rows: list[dict[str, Any]] = []
            for r in cur:
                nr = dict(r)
                matches = lookup.get(nr["poi_id"], [])
                is_null_or_blank = nr.get("source_id") is None or str(nr["source_id"]).strip() == ""
                matched = [vr for vr in matches if is_null_or_blank and nr.get("row_hash") == vr.get("old_hash")]
                if len(matched) > 1:
                    raise RuntimeError("DELTA_MULTIPLE_SOURCE_ROW_MATCHING_TARGET_ROW_IN_MERGE")
                if len(matched) == 1:
                    nr["source_id"] = str(matched[0]["source_id"])
                    nr["row_hash"] = _compute_row_hash(nr, self.mod.NODE_HASH_COLS)
                    nr["updated_at"] = "2026-12-29T01:00:00Z"
                    if self.tamper_non_target_col_on_merge:
                        nr["is_active"] = not bool(nr["is_active"])
                    updated += 1
                new_rows.append(nr)
            next_v = self._latest_ver(fq) + 1
            self.tables[fq]["snapshots"][next_v] = new_rows
            metrics = (
                dict(self.corrupt_merge_metrics)
                if self.corrupt_merge_metrics is not None
                else {
                    "numTargetRowsUpdated": str(updated),
                    "numTargetRowsInserted": "0",
                    "numTargetRowsDeleted": "0",
                }
            )
            self.tables[fq]["history"].append(
                {"version": next_v, "operation": "MERGE", "operationMetrics": metrics}
            )
            if self.append_concurrent_commit_after_merge:
                extra_v = next_v + 1
                tampered_head = [dict(r, poi_name="MUTATED_AT_HEAD") for r in new_rows]
                self.tables[fq]["snapshots"][extra_v] = tampered_head
                self.tables[fq]["history"].append(
                    {"version": extra_v, "operation": "OPTIMIZE", "operationMetrics": {}}
                )
            return _FakeDF([], spark=self)

        if q.startswith("SELECT COUNT(*) AS live_null_cnt FROM"):
            m = re.search(r"FROM (\S+) VERSION AS OF (\d+)", q)
            assert m is not None, f"live_null_cnt query must be version-pinned: {q}"
            cur = self._rows_at(m.group(1), int(m.group(2)))
            cnt = sum(
                1
                for r in cur
                if r.get("deleted_at") is None
                and (r.get("source_id") is None or str(r["source_id"]).strip() == "")
            )
            return _FakeDF([{"live_null_cnt": cnt}], spark=self)

        if q.startswith("SELECT COUNT(*) AS bad_hash_cnt FROM"):
            m = re.search(r"FROM (\S+) VERSION AS OF (\d+)", q)
            assert m is not None, f"bad_hash_cnt query must be version-pinned: {q}"
            rows = self._rows_at(m.group(1), int(m.group(2)))
            gld_cols = [n for n, _ in self.tables[m.group(1)]["dtypes"]]
            phys_cols = self.mod.physical_hash_cols(gld_cols)
            bad = 0
            for r in rows:
                sid = r.get("source_id")
                if sid is not None and str(sid).strip() != "":
                    h_node = _compute_row_hash(r, self.mod.NODE_HASH_COLS)
                    h_phys = _compute_row_hash(r, phys_cols)
                    if r.get("row_hash") not in (h_node, h_phys):
                        bad += 1
            return _FakeDF([{"bad_hash_cnt": bad}], spark=self)

        if q.startswith("SELECT COUNT(*) AS touched_cnt"):
            v_gld, v_slv, v_lmap = self._extract_versions(q)
            m_ver = re.search(rf"LEFT JOIN {re.escape(self.mod.GLD_FQ)} VERSION AS OF (\d+) t", q)
            assert m_ver is not None, f"parity query must pin target version: {q}"
            v_verify = int(m_ver.group(1))
            classified = self._classify_rows(v_gld, v_slv, v_lmap)
            fillable = [r for r in classified if r["cls"] in self.mod.FILLABLE_CLASSES]
            cur_by_id = {r["poi_id"]: r for r in self._rows_at(self.mod.GLD_FQ, v_verify)}
            src_mism = 0
            hash_mism = 0
            for f in fillable:
                t = cur_by_id.get(f["poi_id"])
                if t is None or t.get("source_id") != f["candidate_source_id"]:
                    src_mism += 1
                if t is None or t.get("row_hash") != _compute_row_hash(t, self.mod.NODE_HASH_COLS):
                    hash_mism += 1
            return _FakeDF(
                [
                    {
                        "touched_cnt": len(fillable),
                        "source_mismatch_cnt": src_mism,
                        "hash_mismatch_cnt": hash_mism,
                    }
                ],
                spark=self,
            )

        if q.startswith("SELECT COUNT(*) AS diff_cnt FROM"):
            assert "EXCEPT ALL" in q, "Must use multiset EXCEPT ALL"
            vers = [int(v) for v in re.findall(r"VERSION AS OF (\d+)", q)]
            assert len(vers) == 4, f"Both EXCEPT ALL branches must pin pre and verify versions: {q}"
            v_gld, v_verify = vers[0], vers[1]
            unchanged_cols = [
                n
                for n, _ in self.tables[self.mod.GLD_FQ]["dtypes"]
                if n.lower() not in self.mod.MUTATED_COLS_LOWER
            ]
            pre_bag = collections.Counter(
                tuple(r.get(c) for c in unchanged_cols) for r in self._rows_at(self.mod.GLD_FQ, v_gld)
            )
            post_bag = collections.Counter(
                tuple(r.get(c) for c in unchanged_cols) for r in self._rows_at(self.mod.GLD_FQ, v_verify)
            )
            diff_cnt = sum((pre_bag - post_bag).values()) + sum((post_bag - pre_bag).values())
            return _FakeDF([{"diff_cnt": diff_cnt}], spark=self)

        raise AssertionError(f"Unhandled fake SQL: {q}")

    def _extract_versions(self, q: str) -> tuple[int, int, int | None]:
        m_g = re.search(rf"{re.escape(self.mod.GLD_FQ)} VERSION AS OF (\d+)", q)
        m_s = re.search(rf"{re.escape(self.mod.SLV_FQ)} VERSION AS OF (\d+)", q)
        m_l = re.search(rf"{re.escape(self.mod.LEGACY_MAP_FQ)} VERSION AS OF (\d+)", q)
        assert m_g is not None and m_s is not None
        return int(m_g.group(1)), int(m_s.group(1)), (int(m_l.group(1)) if m_l else None)


def _run_migration(
    spark: _FakeSpark,
    mod: Any,
    *,
    apply: bool,
    allow_missing_legacy_map: bool = False,
) -> dict[str, Any]:
    spec = mod.build_migration(allow_missing_legacy_map=allow_missing_legacy_map)
    history: dict[str, dict[str, Any]] = {}
    runner = MigrationRunner(
        load_history_fn=lambda: dict(history),
        record_history_fn=lambda rec: history.__setitem__(rec["migration_id"], rec),
        lock_factory=lambda lid, eid: LockGuard(
            lambda _l, _e: None, lambda _l, _e: None, lambda _l, _e: None, lid, eid
        ),
    )
    return runner.run(spark, spec, apply=apply)


def test_module_constants_and_sql_builders_match_contract() -> None:
    mod = _load_mod()
    node_out_cols = _parse_assign_literal(POI_INFO_NODE_PATH, "OUT_COLS")
    frozen_backfill_hash_cols = (
        "poi_id",
        "poi_name",
        "source_name",
        "source_id",
        "business_sector",
        "business_category",
        "subcategory_tags",
        "destination_id",
        "destination_portal_id",
        "destination_name",
        "full_address",
        "old_address",
        "street",
        "ward",
        "district",
        "city",
        "country_code",
        "postal_code",
        "lat",
        "lng",
        "phone",
        "email",
        "website_url",
        "operating_status",
        "is_verified",
        "is_recommended",
        "is_bookable",
        "is_active",
        "booking_status",
        "booking_method",
        "booking_url",
        "operating_hours",
        "holiday_exceptions",
        "rating_overall",
        "rating_count",
        "review_count",
        "price_level",
        "price_min",
        "price_max",
        "cover_id",
        "cover_blob_url",
    )
    assert mod.NODE_HASH_COLS == frozen_backfill_hash_cols
    assert len(mod.NODE_HASH_COLS) == 41
    assert set(mod.NODE_HASH_COLS) <= set(node_out_cols)
    assert mod.LOCK_ID == "wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M"

    dtypes = dict(_realistic_gld_dtypes(mod))
    merge_sql = mod.build_backfill_merge_sql("_v_test", dtypes)
    assert "t.`source_id` IS NULL OR trim(t.`source_id`) = ''" in merge_sql
    assert "t.`row_hash` <=> s.`old_hash`" in merge_sql
    assert "t.`source_id` = CAST(s.`source_id` AS STRING)" in merge_sql
    assert "CAST(s.`source_id` AS STRING)" in merge_sql
    assert "t.`row_hash` =" in merge_sql
    assert "t.`updated_at` = current_timestamp()" in merge_sql
    assert "WHEN NOT MATCHED" not in merge_sql
    assert "BY SOURCE" not in merge_sql

    cls_sql = mod.build_classified_candidates_sql(dtypes, mod.NODE_HASH_COLS, 1, 1, 1)
    assert "g.`load_origin` <=> 'LEGACY_INIT'" in cls_sql
    assert "coalesce((g.`source_name` <=> s.`source_name`)" in cls_sql
    assert "'__NULL__'" not in mod.build_legacy_map_conflict_sql(mod.LEGACY_MAP_FQ, 1)
    assert "MIN(named_struct(" in cls_sql

    except_sql = mod.build_verify_except_sql(
        mod.GLD_FQ,
        5,
        6,
        list(mod.NODE_HASH_COLS) + ["row_hash", "created_at", "updated_at", "deleted_at", "load_origin"],
    )
    assert "EXCEPT ALL" in except_sql
    assert "VERSION AS OF 5" in except_sql
    assert "VERSION AS OF 6" in except_sql
    assert "`is_active`" in except_sql
    assert "`load_origin`" in except_sql
    assert "`source_id`" not in except_sql
    assert "`row_hash`" not in except_sql
    assert "`updated_at`" not in except_sql

    hash_sql = mod.build_hash_sql(
        {"a": "timestamp", "b": "timestamp_ntz", "c": "date", "source_id": "string"},
        ("a", "b", "c", "source_id"),
        alias="t",
        source_id_override="CAST(s.`source_id` AS STRING)",
    )
    assert "unix_micros(t.`a`)" in hash_sql
    assert "unix_micros(t.`b`)" not in hash_sql
    assert "CAST(t.`c` AS STRING)" in hash_sql
    assert "CAST(s.`source_id` AS STRING)" in hash_sql


def test_plan_apply_verify_silver_and_legacy_map_and_noop_rerun() -> None:
    mod = _load_mod()
    p_pid = _uuid_md5("pn-100", "partner")
    g_pid = _uuid_md5("google", "ChIJ-gg-1")
    ws_pid = _uuid_md5("google", " ChIJ-keep-ws ")
    leg_pid = _uuid_md5("google", "ChIJ-leg-1")
    already_pid = _uuid_md5("google", "ChIJ-ok-1")

    gld_rows = [
        _make_gld_row(mod, poi_id=p_pid, source_name="partner", source_id=None, is_active=True),
        _make_gld_row(mod, poi_id=g_pid, source_name="google", source_id="   ", is_active=True),
        _make_gld_row(mod, poi_id=ws_pid, source_name="google", source_id=None, is_active=True),
        _make_gld_row(
            mod,
            poi_id=leg_pid,
            source_name="google",
            source_id=None,
            load_origin="LEGACY_INIT",
            is_active=False,
        ),
        _make_gld_row(mod, poi_id=already_pid, source_name="google", source_id="ChIJ-ok-1", is_active=True),
    ]
    slv_rows = [
        {"poi_id": p_pid, "source_name": "partner", "source_id": "pn-100"},
        {"poi_id": g_pid, "source_name": "google", "source_id": "ChIJ-gg-1"},
        {"poi_id": ws_pid, "source_name": "google", "source_id": " ChIJ-keep-ws "},
        {"poi_id": already_pid, "source_name": "google", "source_id": "ChIJ-ok-1"},
    ]
    lmap_rows = [
        {"poi_id": leg_pid, "source_name": "google", "source_id": "ChIJ-leg-1", "poi_id_status": "OK"},
        {"poi_id": leg_pid, "source_name": "google", "source_id": "ChIJ-leg-1", "poi_id_status": "OK"},
    ]

    spark = _FakeSpark(
        mod,
        gld_rows=gld_rows,
        slv_rows=slv_rows,
        lmap_rows=lmap_rows,
        append_concurrent_commit_after_merge=True,
    )

    dry = _run_migration(spark, mod, apply=False)
    assert dry["status"] == "DRY_RUN_PLAN"
    assert dry["plan"]["blocking_errors"] == []
    assert dry["plan"]["fillable_count"] == 4
    assert dry["plan"]["class_counts"]["FILLABLE_SILVER"] == 3
    assert dry["plan"]["class_counts"]["FILLABLE_LEGACY_MAP"] == 1
    assert spark.merge_calls == 0

    res = _run_migration(spark, mod, apply=True)
    assert res["status"] == "APPLIED"
    assert res["apply"]["status"] == "APPLIED"
    assert res["apply"]["updated_rows"] == 4
    assert spark.merge_calls == 1

    post_by_id = {r["poi_id"]: r for r in spark._rows_at(mod.GLD_FQ, res["apply"]["merge_version"])}
    assert post_by_id[p_pid]["source_id"] == "pn-100"
    assert post_by_id[g_pid]["source_id"] == "ChIJ-gg-1"
    assert post_by_id[ws_pid]["source_id"] == " ChIJ-keep-ws "
    assert post_by_id[leg_pid]["source_id"] == "ChIJ-leg-1"
    assert post_by_id[leg_pid]["is_active"] is False
    assert post_by_id[leg_pid]["load_origin"] == "LEGACY_INIT"
    assert post_by_id[already_pid]["source_id"] == "ChIJ-ok-1"


def test_reordered_physical_cols_h1_and_noop_coherence_check() -> None:
    mod = _load_mod()
    base_dtypes = _realistic_gld_dtypes(mod)
    reordered = [pair for pair in base_dtypes if pair[0] != "source_id"] + [("source_id", "string")]
    phys_cols = mod.physical_hash_cols([n for n, _ in reordered])
    assert phys_cols != mod.NODE_HASH_COLS

    p_pid = _uuid_md5("pn-phys", "partner")
    gld_rows = [
        _make_gld_row(
            mod,
            poi_id=p_pid,
            source_name="partner",
            source_id=None,
            hash_cols=phys_cols,
        )
    ]
    slv_rows = [{"poi_id": p_pid, "source_name": "partner", "source_id": "pn-phys"}]
    spark = _FakeSpark(mod, gld_rows=gld_rows, slv_rows=slv_rows, lmap_rows=[], gld_dtypes=reordered)

    res = _run_migration(spark, mod, apply=True)
    assert res["status"] == "APPLIED"
    assert res["plan"]["physical_order_equals_node_cols"] is False

    spec = mod.build_migration()
    noop = spec.apply_fn(spark)
    assert noop["status"] == "NOOP"
    assert spark.merge_calls == 1
    assert spec.verify_fn(spark) == []

    latest_v = spark._latest_ver(mod.GLD_FQ)
    spark.tables[mod.GLD_FQ]["snapshots"][latest_v][0]["row_hash"] = "corrupted-hash"
    spec2 = mod.build_migration()
    spec2.apply_fn(spark)
    noop_errors = spec2.verify_fn(spark)
    assert any("NOOP coherence" in err for err in noop_errors)


@pytest.mark.parametrize(
    "case_name,gld_builder,slv_builder,lmap_builder,extra_kwargs,expected_token",
    [
        (
            "source_mismatch",
            lambda mod: [
                _make_gld_row(mod, poi_id=_uuid_md5("pn-1", "partner"), source_name="google", source_id=None)
            ],
            lambda mod: [{"poi_id": _uuid_md5("pn-1", "partner"), "source_name": "partner", "source_id": "pn-1"}],
            lambda mod: [],
            {},
            "SOURCE_MISMATCH",
        ),
        (
            "null_source_name_with_null_load_origin_is_source_mismatch",
            lambda mod: [
                _make_gld_row(
                    mod,
                    poi_id=_uuid_md5("pn-3vl", "partner"),
                    source_name=None,
                    source_id=None,
                    load_origin=None,
                )
            ],
            lambda mod: [{"poi_id": _uuid_md5("pn-3vl", "partner"), "source_name": "partner", "source_id": "pn-3vl"}],
            lambda mod: [],
            {},
            "SOURCE_MISMATCH",
        ),
        (
            "poi_id_mismatch",
            lambda mod: [_make_gld_row(mod, poi_id="wrong-poi-id", source_name="partner", source_id=None)],
            lambda mod: [{"poi_id": "wrong-poi-id", "source_name": "partner", "source_id": "pn-1"}],
            lambda mod: [],
            {},
            "POI_ID_MISMATCH",
        ),
        (
            "silver_null_live",
            lambda mod: [
                _make_gld_row(mod, poi_id=_uuid_md5("google", "g1"), source_name="google", source_id=None)
            ],
            lambda mod: [{"poi_id": _uuid_md5("google", "g1"), "source_name": "google", "source_id": None}],
            lambda mod: [],
            {},
            "SILVER_NULL_LIVE",
        ),
        (
            "orphan_live_blocking",
            lambda mod: [
                _make_gld_row(mod, poi_id=_uuid_md5("google", "orphan-1"), source_name="google", source_id=None)
            ],
            lambda mod: [],
            lambda mod: [],
            {},
            "ORPHAN_LIVE_BLOCKING",
        ),
        (
            "orphan_unexpected_load_origin_blocking",
            lambda mod: [
                _make_gld_row(
                    mod,
                    poi_id=_uuid_md5("google", "orphan-other"),
                    source_name="google",
                    source_id=None,
                    load_origin="UNKNOWN_OWNER",
                )
            ],
            lambda mod: [],
            lambda mod: [],
            {},
            "ORPHAN_LIVE_BLOCKING",
        ),
        (
            "unproven_hash",
            lambda mod: [
                _make_gld_row(
                    mod,
                    poi_id=_uuid_md5("pn-2", "partner"),
                    source_name="partner",
                    source_id=None,
                    row_hash="bad-hash",
                )
            ],
            lambda mod: [{"poi_id": _uuid_md5("pn-2", "partner"), "source_name": "partner", "source_id": "pn-2"}],
            lambda mod: [],
            {},
            "UNPROVEN_HASH",
        ),
        (
            "target_duplicate_poi_id",
            lambda mod: [
                _make_gld_row(mod, poi_id=_uuid_md5("pn-dup", "partner"), source_name="partner", source_id=None),
                _make_gld_row(mod, poi_id=_uuid_md5("pn-dup", "partner"), source_name="partner", source_id=None),
            ],
            lambda mod: [{"poi_id": _uuid_md5("pn-dup", "partner"), "source_name": "partner", "source_id": "pn-dup"}],
            lambda mod: [],
            {},
            "duplicate poi_id",
        ),
        (
            "silver_duplicate_poi_id",
            lambda mod: [
                _make_gld_row(mod, poi_id=_uuid_md5("pn-3", "partner"), source_name="partner", source_id=None)
            ],
            lambda mod: [
                {"poi_id": _uuid_md5("pn-3", "partner"), "source_name": "partner", "source_id": "pn-3"},
                {"poi_id": _uuid_md5("pn-3", "partner"), "source_name": "partner", "source_id": "pn-3"},
            ],
            lambda mod: [],
            {},
            "duplicate poi_id",
        ),
        (
            "legacy_map_conflict_null_vs_literal_sentinel",
            lambda mod: [
                _make_gld_row(
                    mod,
                    poi_id=_uuid_md5("google", "leg-c"),
                    source_name="google",
                    source_id=None,
                    load_origin="LEGACY_INIT",
                )
            ],
            lambda mod: [],
            lambda mod: [
                {
                    "poi_id": _uuid_md5("google", "leg-c"),
                    "source_name": None,
                    "source_id": "leg-c",
                    "poi_id_status": "OK",
                },
                {
                    "poi_id": _uuid_md5("google", "leg-c"),
                    "source_name": "__NULL__",
                    "source_id": "leg-c",
                    "poi_id_status": "OK",
                },
            ],
            {},
            "conflicting",
        ),
        (
            "missing_legacy_map_blocks_by_default",
            lambda mod: [
                _make_gld_row(mod, poi_id=_uuid_md5("pn-4", "partner"), source_name="partner", source_id=None)
            ],
            lambda mod: [{"poi_id": _uuid_md5("pn-4", "partner"), "source_name": "partner", "source_id": "pn-4"}],
            lambda mod: None,
            {},
            "Missing legacy map table",
        ),
        (
            "non_string_silver_source_id_dtype",
            lambda mod: [
                _make_gld_row(mod, poi_id=_uuid_md5("pn-5", "partner"), source_name="partner", source_id=None)
            ],
            lambda mod: [{"poi_id": _uuid_md5("pn-5", "partner"), "source_name": "partner", "source_id": "pn-5"}],
            lambda mod: [],
            {"slv_dtypes": [("poi_id", "string"), ("source_name", "string"), ("source_id", "bigint")]},
            "expected string dtype",
        ),
    ],
)
def test_blocking_classes_fail_before_write(
    case_name: str,
    gld_builder: Any,
    slv_builder: Any,
    lmap_builder: Any,
    extra_kwargs: dict[str, Any],
    expected_token: str,
) -> None:
    mod = _load_mod()
    spark = _FakeSpark(
        mod,
        gld_rows=gld_builder(mod),
        slv_rows=slv_builder(mod),
        lmap_rows=lmap_builder(mod),
        **extra_kwargs,
    )
    with pytest.raises(RuntimeError, match=expected_token):
        _run_migration(spark, mod, apply=True)
    assert spark.merge_calls == 0, case_name


def test_reported_only_orphans_and_soft_deleted_do_not_block() -> None:
    mod = _load_mod()
    p_pid = _uuid_md5("pn-ok", "partner")
    owner_orphan = _uuid_md5("google", "owner-only")
    soft_del = _uuid_md5("google", "deleted-only")
    slv_null_del = _uuid_md5("google", "slv-null-del")

    gld_rows = [
        _make_gld_row(mod, poi_id=p_pid, source_name="partner", source_id=None),
        _make_gld_row(
            mod,
            poi_id=owner_orphan,
            source_name="google",
            source_id=None,
            load_origin="LEGACY_INIT",
            is_active=False,
        ),
        _make_gld_row(
            mod,
            poi_id=soft_del,
            source_name="google",
            source_id=None,
            deleted_at="2026-12-10T00:00:00Z",
        ),
        _make_gld_row(
            mod,
            poi_id=slv_null_del,
            source_name="google",
            source_id=None,
            deleted_at="2026-12-10T00:00:00Z",
        ),
    ]
    slv_rows = [
        {"poi_id": p_pid, "source_name": "partner", "source_id": "pn-ok"},
        {"poi_id": slv_null_del, "source_name": "google", "source_id": None},
    ]

    spark = _FakeSpark(mod, gld_rows=gld_rows, slv_rows=slv_rows, lmap_rows=[])
    res = _run_migration(spark, mod, apply=True)
    assert res["status"] == "APPLIED"
    assert res["apply"]["updated_rows"] == 1
    assert res["plan"]["class_counts"]["ORPHAN_OWNER_KEPT"] == 1
    assert res["plan"]["class_counts"]["ORPHAN_SOFT_DELETED"] == 1
    assert res["plan"]["class_counts"]["SILVER_NULL_DELETED"] == 1


def test_retry_on_concurrent_delta_error_and_metric_mismatch_and_except_guard() -> None:
    mod = _load_mod()
    p_pid = _uuid_md5("pn-r1", "partner")
    gld_rows = [_make_gld_row(mod, poi_id=p_pid, source_name="partner", source_id=None)]
    slv_rows = [{"poi_id": p_pid, "source_name": "partner", "source_id": "pn-r1"}]

    spark_retry = _FakeSpark(
        mod,
        gld_rows=gld_rows,
        slv_rows=slv_rows,
        lmap_rows=[],
        fail_merge_once_with=RuntimeError("ConcurrentAppendException: concurrent commit"),
    )
    res = _run_migration(spark_retry, mod, apply=True)
    assert res["status"] == "APPLIED"
    assert res["apply"]["attempts"] == 2
    assert spark_retry.merge_calls == 2

    spark_none_metrics = _FakeSpark(
        mod,
        gld_rows=gld_rows,
        slv_rows=slv_rows,
        lmap_rows=[],
        corrupt_merge_metrics={
            "numTargetRowsUpdated": None,
            "numTargetRowsInserted": "0",
            "numTargetRowsDeleted": "0",
        },
    )
    with pytest.raises(RuntimeError, match="mutated_uncertain"):
        _run_migration(spark_none_metrics, mod, apply=True)

    spark_tamper = _FakeSpark(
        mod,
        gld_rows=gld_rows,
        slv_rows=slv_rows,
        lmap_rows=[],
        tamper_non_target_col_on_merge=True,
    )
    with pytest.raises(MigrationError, match="EXCEPT ALL"):
        _run_migration(spark_tamper, mod, apply=True)
