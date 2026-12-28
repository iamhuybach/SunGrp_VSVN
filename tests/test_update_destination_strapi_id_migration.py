from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_PATH = ROOT / "lakehouse" / "migrations" / "20261223_01_update_destination_strapi_id.py"
PG_SCRIPT_PATH = ROOT / "sql" / "postgres" / "20261223_01_update_destination_strapi_id.pg.sql"
POI_INFO_NODE_PATH = ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_poi_info.py"
PRODUCT_OFFER_NODE_PATH = ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_product_offer.py"

EXPECTED_ID_MAP = {
    "u7yat2bqh1nt6fsr0n1oetxi": "qvmhgxzoo374tri8vgv32ovs",
    "bp8qiwiqxt7ewmytbcj7xpux": "z5ijlxf358vecs043y36w6s2",
    "a1c4sgog7dla67o3g5sax1su": "nwzsg28kmk8h4xkai5udjwy7",
    "w19enljopssk76xuywtxg835": "fh2ik0okgqebb0cfcds25e46",
}


def _load_migration_module() -> Any:
    spec = importlib.util.spec_from_file_location("mig_update_dest_strapi_id", MIGRATION_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_assign_literal(path: Path, name: str) -> Any:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found in {path}")


class _FakeSparkRow(tuple):
    __fields__: tuple[str, ...]

    def __new__(cls, data: dict[str, Any]) -> _FakeSparkRow:
        obj = super().__new__(cls, data.values())
        obj.__fields__ = tuple(data.keys())
        return obj

    def __getitem__(self, item: Any) -> Any:
        if isinstance(item, str):
            return super().__getitem__(self.__fields__.index(item))
        return super().__getitem__(item)

    def asDict(self, recursive: bool = False) -> dict[str, Any]:
        _ = recursive
        return dict(zip(self.__fields__, self, strict=True))


def test_module_imports_without_pyspark_and_constants_match_d01_and_nodes() -> None:
    src = MIGRATION_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(MIGRATION_PATH))
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("pyspark")
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("pyspark")

    mod = _load_migration_module()
    assert mod.MIGRATION_ID == "20261223_01_update_destination_strapi_id"
    assert mod.LOCK_ID == "wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M"
    assert mod.BRZ_INIT_3P_STAGING_FQ == "lh_vv_bronze.dbo.brz_init_3rd_crawler_poi_stream"
    assert "sgr_visitvn_dev." not in mod.BRZ_INIT_3P_STAGING_FQ
    assert mod.ID_MAP == EXPECTED_ID_MAP
    assert set(mod.ID_MAP.keys()).isdisjoint(set(mod.ID_MAP.values()))
    for val in list(mod.ID_MAP.keys()) + list(mod.ID_MAP.values()):
        assert re.fullmatch(r"^[a-z0-9]{24}$", val), f"Bad ID format: {val}"

    frozen_poi_hash_cols = (
        "poi_id",
        "poi_name",
        "source_name",
        "business_sector",
        "business_category",
        "subcategory_tags",
        "destination_id",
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
    assert mod.POI_INFO_HASH_COLS == frozen_poi_hash_cols
    assert len(mod.POI_INFO_HASH_COLS) == 36
    assert "is_active" in mod.POI_INFO_HASH_COLS
    poi_out_cols = _parse_assign_literal(POI_INFO_NODE_PATH, "OUT_COLS")
    assert set(mod.POI_INFO_HASH_COLS) <= set(poi_out_cols)

    offer_out_types = _parse_assign_literal(PRODUCT_OFFER_NODE_PATH, "OUT_TYPES")
    expected_offer_cols = tuple(k for k in offer_out_types.keys() if k != "is_active")
    assert mod.PRODUCT_OFFER_HASH_COLS == expected_offer_cols
    assert "is_active" not in mod.PRODUCT_OFFER_HASH_COLS


def test_fake_spark_row_mimics_tuple_contains_and_latest_history_reads_metrics() -> None:
    mod = _load_migration_module()
    row = _FakeSparkRow(
        {"version": 42, "operation": "MERGE", "operationMetrics": {"numTargetRowsUpdated": "7"}}
    )
    assert ("operationMetrics" in row) is False
    assert mod._row_as_dict(row)["operationMetrics"] == {"numTargetRowsUpdated": "7"}


def test_remap_id_array_json_invariants() -> None:
    mod = _load_migration_module()

    assert mod.remap_id_array_json(None) == (None, mod.STATUS_UNCHANGED)
    assert mod.remap_id_array_json('["other",null]') == (None, mod.STATUS_UNCHANGED)

    raw = '["u7yat2bqh1nt6fsr0n1oetxi",null,"bp8qiwiqxt7ewmytbcj7xpux","qvmhgxzoo374tri8vgv32ovs"]'
    new_val, status = mod.remap_id_array_json(raw)
    assert status == mod.STATUS_REMAPPED
    assert new_val == '["qvmhgxzoo374tri8vgv32ovs",null,"z5ijlxf358vecs043y36w6s2","qvmhgxzoo374tri8vgv32ovs"]'
    assert len(new_val) == len(raw)

    assert mod.remap_id_array_json(new_val) == (None, mod.STATUS_UNCHANGED)

    assert mod.remap_id_array_json('["u7yat2bqh1nt6fsr0n1oetxi", "other"]') == (None, mod.STATUS_NON_CANONICAL)
    assert mod.remap_id_array_json("u7yat2bqh1nt6fsr0n1oetxi") == (None, mod.STATUS_INVALID_JSON)
    assert mod.remap_id_array_json("{bad json") == (None, mod.STATUS_INVALID_JSON)
    assert mod.remap_id_array_json('"u7yat2bqh1nt6fsr0n1oetxi"') == (None, mod.STATUS_SHAPE_BLOCKED)
    assert mod.remap_id_array_json('[{"id":"u7yat2bqh1nt6fsr0n1oetxi"}]') == (None, mod.STATUS_SHAPE_BLOCKED)
    assert mod.remap_id_array_json('[123,"u7yat2bqh1nt6fsr0n1oetxi"]') == (None, mod.STATUS_SHAPE_BLOCKED)


def test_remap_destination_objects_and_bronze_payload_preserve_keys_and_order() -> None:
    mod = _load_migration_module()

    raw_dest = (
        '[{"id":"d1","kind":"city","level":1,"name":"Hà Nội","status":"active",'
        '"strapi_document_id":"a1c4sgog7dla67o3g5sax1su","extra":true},'
        '{"id":"d2","name":"Keep","strapi_document_id":null}]'
    )
    new_dest, status = mod.remap_destination_objects_json(raw_dest)
    assert status == mod.STATUS_REMAPPED
    assert new_dest is not None
    assert len(new_dest) == len(raw_dest)
    parsed = json.loads(new_dest)
    assert list(parsed[0].keys()) == ["id", "kind", "level", "name", "status", "strapi_document_id", "extra"]
    assert parsed[0]["strapi_document_id"] == "nwzsg28kmk8h4xkai5udjwy7"
    assert parsed[0]["name"] == "Hà Nội"
    assert parsed[1]["strapi_document_id"] is None
    assert mod.remap_destination_objects_json(new_dest) == (None, mod.STATUS_UNCHANGED)

    assert mod.remap_destination_objects_json(
        '[{"strapi_document_id": "a1c4sgog7dla67o3g5sax1su"}]'
    ) == (None, mod.STATUS_NON_CANONICAL)
    assert mod.remap_destination_objects_json('[{"strapi_document_id":123}]') == (None, mod.STATUS_SHAPE_BLOCKED)
    assert mod.remap_destination_objects_json("not-json") == (None, mod.STATUS_INVALID_JSON)

    assert mod.check_silver_destination_alignment(
        raw_dest, '["a1c4sgog7dla67o3g5sax1su",null]'
    )
    assert mod.check_silver_destination_alignment(
        new_dest, '["nwzsg28kmk8h4xkai5udjwy7",null]'
    )

    raw_brz = (
        '{"poi_id":"p1","poi_address":{"city":"HN","destination_extra_infos":['
        '{"destinationId":"d1","strapiDestinationIds":"w19enljopssk76xuywtxg835","kind":"city"}]}}'
    )
    new_brz, brz_st = mod.remap_bronze_payload_json(raw_brz)
    assert brz_st == mod.STATUS_REMAPPED
    assert new_brz is not None
    assert len(new_brz) == len(raw_brz)
    assert json.loads(new_brz)["poi_address"]["destination_extra_infos"][0]["strapiDestinationIds"] == (
        "fh2ik0okgqebb0cfcds25e46"
    )
    assert mod.remap_bronze_payload_json(new_brz) == (None, mod.STATUS_UNCHANGED)


def test_delta_retry_behavior_and_original_exception() -> None:
    mod = _load_migration_module()
    calls = {"n": 0}

    def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 2:
            raise RuntimeError("ConcurrentAppendException: retry me")
        return "ok"

    assert mod._with_delta_retry(flaky, max_attempts=3) == "ok"
    assert calls["n"] == 2

    non_retry_exc = ValueError("fatal validation error")
    non_retry_calls = {"n": 0}

    def fail_fast() -> None:
        non_retry_calls["n"] += 1
        raise non_retry_exc

    with pytest.raises(ValueError) as exc_info:
        mod._with_delta_retry(fail_fast, max_attempts=3)
    assert exc_info.value is non_retry_exc
    assert non_retry_calls["n"] == 1

    last_exc = RuntimeError("ConcurrentWriteException: exhausted")

    def always_retryable() -> None:
        raise last_exc

    with pytest.raises(RuntimeError) as exc_info2:
        mod._with_delta_retry(always_retryable, max_attempts=2)
    assert exc_info2.value is last_exc


def test_build_hash_sql_and_merge_sql_guards() -> None:
    mod = _load_migration_module()

    schema = {
        "poi_id": "string",
        "destination_id": "string",
        "is_active": "boolean",
        "rating_overall": "decimal(4,2)",
        "event_ts": "timestamp",
        "event_dt": "date",
    }
    cols = ("poi_id", "destination_id", "is_active", "rating_overall", "event_ts", "event_dt")
    h_cur = mod.build_hash_sql(schema, cols, alias="t")
    assert h_cur == (
        "sha2(to_json(named_struct("
        "'poi_id', t.`poi_id`, "
        "'destination_id', t.`destination_id`, "
        "'is_active', t.`is_active`, "
        "'rating_overall', t.`rating_overall`, "
        "'event_ts', unix_micros(t.`event_ts`), "
        "'event_dt', CAST(t.`event_dt` AS STRING)"
        ")), 256)"
    )
    h_new = mod.build_hash_sql(schema, cols, alias="t", destination_id_override="s.`new_text`")
    assert "'destination_id', s.`new_text`" in h_new
    assert "'poi_id', t.`poi_id`" in h_new

    slv_sql = mod.build_slv_dest_merge_sql("_v_dest")
    assert "t.`destination` <=> s.`old_destination`" in slv_sql
    assert "t.`destination_id` <=> s.`old_destination_id`" in slv_sql
    set_part = slv_sql.split("UPDATE SET", 1)[1]
    assert set(re.findall(r"t\.`([^`]+)`\s*=", set_part)) == {"destination", "destination_id"}
    assert "updated_at" not in set_part
    assert "NOT MATCHED" not in slv_sql.upper()
    assert "DELETE" not in slv_sql.upper()
    assert "INSERT" not in slv_sql.upper()
    assert "REPLACE(" not in slv_sql.upper()

    ov_sql = mod.build_slv_override_merge_sql("_v_ov")
    assert "t.`entity` = 'srv_poi_info'" in ov_sql
    assert "t.`field_name` = 'destination_id'" in ov_sql
    ov_set = ov_sql.split("UPDATE SET", 1)[1]
    assert set(re.findall(r"t\.`([^`]+)`\s*=", ov_set)) == {"field_value"}
    assert "NOT MATCHED" not in ov_sql.upper()

    poi_schema = {c: "string" for c in mod.POI_INFO_HASH_COLS}
    poi_schema["is_active"] = "boolean"
    poi_sql_same = mod.build_gld_poi_info_merge_sql("_v_poi", poi_schema, mod.POI_INFO_HASH_COLS)
    assert poi_sql_same.count("WHEN MATCHED AND t.`row_hash` =") == 1
    poi_set_cols = set(re.findall(r"t\.`([^`]+)`\s*=", poi_sql_same.split("UPDATE SET", 1)[1]))
    assert poi_set_cols == {"destination_id", "row_hash", "updated_at"}
    assert "NOT MATCHED" not in poi_sql_same.upper()

    alt_phys = tuple(reversed(mod.POI_INFO_HASH_COLS))
    poi_sql_dual = mod.build_gld_poi_info_merge_sql("_v_poi", poi_schema, alt_phys)
    assert poi_sql_dual.count("WHEN MATCHED AND t.`row_hash` =") == 2

    offer_schema = {c: "string" for c in mod.PRODUCT_OFFER_HASH_COLS}
    offer_sql = mod.build_gld_product_offer_merge_sql("_v_offer", offer_schema)
    assert offer_sql.count("WHEN MATCHED AND t.`row_hash` =") == 1
    offer_set_cols = set(re.findall(r"t\.`([^`]+)`\s*=", offer_sql.split("UPDATE SET", 1)[1]))
    assert offer_set_cols == {"destination_id", "row_hash", "updated_at"}
    assert "is_active" not in offer_sql.split("UPDATE SET", 1)[1]
    assert "NOT MATCHED" not in offer_sql.upper()

    dest_agg_sql = mod.build_slv_dest_new_id_agg_sql()
    assert "array()" not in dest_agg_sql
    assert "CASE WHEN from_json(`destination`" in dest_agg_sql
    arr_agg_sql = mod.build_array_new_id_agg_sql(mod.GLD_POI_INFO_FQ, "destination_id")
    assert "array()" not in arr_agg_sql


class _FakeDF:
    def __init__(self, rows: list[dict[str, Any]], dtypes: list[tuple[str, str]] | None = None):
        self._rows = [_FakeSparkRow(r) for r in rows]
        self.dtypes = dtypes or []
        self.columns = [c for c, _ in self.dtypes]

    def collect(self) -> list[_FakeSparkRow]:
        return list(self._rows)

    def first(self) -> _FakeSparkRow | None:
        return self._rows[0] if self._rows else None

    def count(self) -> int:
        return len(self._rows)

    def createOrReplaceTempView(self, name: str) -> None:
        self._view_name = name


class _FakeSpark:
    def __init__(self, mod: Any, tables: dict[str, dict[str, Any]]):
        self.mod = mod
        self.tables = tables
        self.snapshots: dict[tuple[str, int], list[dict[str, Any]]] = {
            (fq, t["version"]): [dict(r) for r in t["rows"]] for fq, t in tables.items()
        }
        self.history: dict[str, list[dict[str, Any]]] = {
            fq: [
                {
                    "version": t["version"],
                    "operation": t.get("operation", "WRITE"),
                    "operationMetrics": dict(t.get("metrics") or {}),
                }
            ]
            for fq, t in tables.items()
        }
        self.simulate_auto_compact_fqs: set[str] = set()
        self.simulate_pre_merge_optimize_fqs: set[str] = set()
        self.views: dict[str, list[dict[str, Any]]] = {}
        self.merge_calls: list[str] = []
        self.created_schemas: list[Any] = []

        class _Cat:
            def __init__(self, outer: _FakeSpark):
                self._outer = outer

            def tableExists(self, fq: str) -> bool:
                return fq in self._outer.tables

            def dropTempView(self, name: str) -> bool:
                self._outer.views.pop(name, None)
                return True

        self.catalog = _Cat(self)

    def _rows_at(self, fq: str, version: int | None) -> list[dict[str, Any]]:
        if version is not None and (fq, version) in self.snapshots:
            return self.snapshots[(fq, version)]
        return self.tables[fq]["rows"]

    def table(self, fq: str) -> _FakeDF:
        t = self.tables[fq]
        return _FakeDF(t["rows"], dtypes=t["dtypes"])

    def createDataFrame(self, rows: list[tuple[Any, ...]], schema: Any) -> _FakeDF:
        self.created_schemas.append(schema)
        if hasattr(schema, "fieldNames"):
            col_names = list(schema.fieldNames())
        else:
            col_names = list(schema)
        dicts = [dict(zip(col_names, r, strict=True)) for r in rows]
        df = _FakeDF(dicts)

        def _reg(name: str) -> None:
            self.views[name] = dicts

        df.createOrReplaceTempView = _reg  # type: ignore[method-assign]
        return df

    def _matches_any(self, val: Any, tokens: tuple[str, ...]) -> bool:
        return isinstance(val, str) and any(tok in val for tok in tokens)

    def sql(self, query: str) -> _FakeDF:
        q = query.strip()
        if q.startswith("DESCRIBE HISTORY"):
            parts = q.split()
            fq = parts[2]
            lim = int(parts[4]) if len(parts) >= 5 and parts[3].upper() == "LIMIT" else 1
            hist = list(reversed(self.history[fq]))[:lim]
            return _FakeDF(hist)

        if q.startswith("SELECT COUNT(*) AS cnt FROM"):
            fq = q.split()[5]
            return _FakeDF([{"cnt": len(self.tables[fq]["rows"])}])

        if q.startswith("SELECT COUNT(*) AS new_rows,"):
            m_fq = re.search(r"FROM (\S+)(?: VERSION AS OF (\d+))?", q)
            assert m_fq
            fq = m_fq.group(1)
            ver = int(m_fq.group(2)) if m_fq.group(2) else None
            rows = self._rows_at(fq, ver)
            if fq == self.mod.SLV_DEST_FQ:
                new_rows = 0
                dest_occ = {nid: 0 for nid in self.mod.NEW_IDS}
                did_occ = {nid: 0 for nid in self.mod.NEW_IDS}
                for r in rows:
                    if self._matches_any(r.get("destination"), self.mod.NEW_IDS) or self._matches_any(
                        r.get("destination_id"), self.mod.NEW_IDS
                    ):
                        new_rows += 1
                        oc_d, _ = self.mod.count_id_occurrences_in_dest_objects(
                            r.get("destination"), self.mod.NEW_IDS
                        )
                        oc_did, _ = self.mod.count_id_occurrences_in_array(
                            r.get("destination_id"), self.mod.NEW_IDS
                        )
                        for nid in self.mod.NEW_IDS:
                            dest_occ[nid] += oc_d[nid]
                            did_occ[nid] += oc_did[nid]
                out_row: dict[str, Any] = {"new_rows": new_rows}
                for i, nid in enumerate(self.mod.NEW_IDS):
                    out_row[f"dest_occ_{i}"] = dest_occ[nid]
                    out_row[f"did_occ_{i}"] = did_occ[nid]
                return _FakeDF([out_row])
            val_col = "field_value" if fq == self.mod.SLV_OVERRIDE_FQ else "destination_id"
            new_rows = 0
            occ = {nid: 0 for nid in self.mod.NEW_IDS}
            for r in rows:
                if fq == self.mod.SLV_OVERRIDE_FQ and (
                    r.get("entity") != "srv_poi_info" or r.get("field_name") != "destination_id"
                ):
                    continue
                if self._matches_any(r.get(val_col), self.mod.NEW_IDS):
                    new_rows += 1
                    oc, _ = self.mod.count_id_occurrences_in_array(r.get(val_col), self.mod.NEW_IDS)
                    for nid in self.mod.NEW_IDS:
                        occ[nid] += oc[nid]
            out_row = {"new_rows": new_rows}
            for i, nid in enumerate(self.mod.NEW_IDS):
                out_row[f"occ_{i}"] = occ[nid]
            return _FakeDF([out_row])

        if q.startswith("SELECT `destination`, `destination_id`, COUNT(*) AS cnt FROM"):
            fq = self.mod.SLV_DEST_FQ
            grouped: dict[tuple[Any, Any], int] = {}
            for r in self.tables[fq]["rows"]:
                if self._matches_any(r.get("destination"), self.mod.OLD_IDS) or self._matches_any(
                    r.get("destination_id"), self.mod.OLD_IDS
                ):
                    k = (r.get("destination"), r.get("destination_id"))
                    grouped[k] = grouped.get(k, 0) + 1
            return _FakeDF([{"destination": k[0], "destination_id": k[1], "cnt": v} for k, v in grouped.items()])

        if q.startswith("SELECT `field_value`, COUNT(*) AS cnt FROM"):
            fq = self.mod.SLV_OVERRIDE_FQ
            grouped_ov: dict[Any, int] = {}
            for r in self.tables[fq]["rows"]:
                if (
                    r.get("entity") == "srv_poi_info"
                    and r.get("field_name") == "destination_id"
                    and self._matches_any(r.get("field_value"), self.mod.OLD_IDS)
                ):
                    k = r["field_value"]
                    grouped_ov[k] = grouped_ov.get(k, 0) + 1
            return _FakeDF([{"field_value": k, "cnt": v} for k, v in grouped_ov.items()])

        if q.startswith("SELECT `destination_id`, COUNT(*) AS cnt FROM"):
            fq = q.split()[6]
            grouped_g: dict[Any, int] = {}
            for r in self.tables[fq]["rows"]:
                if self._matches_any(r.get("destination_id"), self.mod.OLD_IDS):
                    k = r["destination_id"]
                    grouped_g[k] = grouped_g.get(k, 0) + 1
            return _FakeDF([{"destination_id": k, "cnt": v} for k, v in grouped_g.items()])

        if q.startswith("SELECT `source_id`, `normalized_payload`, COUNT(*) AS cnt FROM"):
            fq = self.mod.BRZ_INIT_3P_STAGING_FQ
            grouped_b: dict[tuple[Any, Any], int] = {}
            for r in self.tables[fq]["rows"]:
                if r.get("source_id") is not None and self._matches_any(
                    r.get("normalized_payload"), self.mod.OLD_IDS
                ):
                    k = (r["source_id"], r["normalized_payload"])
                    grouped_b[k] = grouped_b.get(k, 0) + 1
            return _FakeDF(
                [{"source_id": k[0], "normalized_payload": k[1], "cnt": v} for k, v in grouped_b.items()]
            )

        if q.startswith("SELECT COALESCE(t.`load_origin`, '__NULL__') AS load_origin_class"):
            fq = self.mod.GLD_POI_INFO_FQ
            m_v = re.search(r"INNER JOIN (\S+) AS m", q)
            assert m_v
            target_texts = {vr["target_text"] for vr in self.views[m_v.group(1)]}
            m_anti = re.search(
                r"LEFT ANTI JOIN \(SELECT p\.`poi_id`, p\.`destination_id`, p\.`row_hash`, p\.`updated_at` FROM \S+ VERSION AS OF (\d+)",
                q,
            )
            excluded_keys: set[tuple[Any, Any, Any, Any]] = set()
            if m_anti:
                pre_ver = int(m_anti.group(1))
                excluded_keys = {
                    (r["poi_id"], r.get("destination_id"), r.get("row_hash"), r.get("updated_at"))
                    for r in self._rows_at(fq, pre_ver)
                    if r.get("destination_id") in target_texts
                }
            by_cls: dict[str, dict[str, int]] = {}
            for r in self.tables[fq]["rows"]:
                row_key = (r["poi_id"], r.get("destination_id"), r.get("row_hash"), r.get("updated_at"))
                if r.get("destination_id") not in target_texts or row_key in excluded_keys:
                    continue
                cls = r.get("load_origin") or "__NULL__"
                slot = by_cls.setdefault(cls, {"total_rows": 0, "matched_node": 0, "matched_phys": 0, "unproven": 0})
                slot["total_rows"] += 1
                if r.get("row_hash") == f"hash:{r.get('destination_id')}":
                    slot["matched_node"] += 1
                else:
                    slot["unproven"] += 1
            return _FakeDF([{"load_origin_class": k, **v} for k, v in by_cls.items()])

        if q.startswith("SELECT 'ALL' AS load_origin_class"):
            fq = self.mod.GLD_PRODUCT_OFFER_FQ
            m_v = re.search(r"INNER JOIN (\S+) AS m", q)
            assert m_v
            target_texts = {vr["target_text"] for vr in self.views[m_v.group(1)]}
            m_anti = re.search(
                r"LEFT ANTI JOIN \(SELECT p\.`product_id`, p\.`destination_id`, p\.`row_hash`, p\.`updated_at` FROM \S+ VERSION AS OF (\d+)",
                q,
            )
            excluded_keys = set()
            if m_anti:
                pre_ver = int(m_anti.group(1))
                excluded_keys = {
                    (r["product_id"], r.get("destination_id"), r.get("row_hash"), r.get("updated_at"))
                    for r in self._rows_at(fq, pre_ver)
                    if r.get("destination_id") in target_texts
                }
            slot = {"total_rows": 0, "matched_node": 0, "matched_phys": 0, "unproven": 0}
            for r in self.tables[fq]["rows"]:
                row_key = (r["product_id"], r.get("destination_id"), r.get("row_hash"), r.get("updated_at"))
                if r.get("destination_id") not in target_texts or row_key in excluded_keys:
                    continue
                slot["total_rows"] += 1
                if r.get("row_hash") == f"hash:{r.get('destination_id')}":
                    slot["matched_node"] += 1
                else:
                    slot["unproven"] += 1
            return _FakeDF([{"load_origin_class": "ALL", **slot}])

        if q.startswith("MERGE INTO"):
            self.merge_calls.append(q)
            m = re.search(r"MERGE INTO (\S+) AS t\s+USING (\S+) AS s", q)
            assert m
            fq, view = m.group(1), m.group(2)
            vrows = self.views[view]
            updated = 0
            if fq == self.mod.SLV_DEST_FQ:
                keys = [(vr["old_destination"], vr["old_destination_id"]) for vr in vrows]
                assert len(keys) == len(set(keys)), "Duplicate merge source keys in slv_dest"
                lookup = {(vr["old_destination"], vr["old_destination_id"]): vr for vr in vrows}
                for r in self.tables[fq]["rows"]:
                    k = (r.get("destination"), r.get("destination_id"))
                    if k in lookup:
                        r["destination"] = lookup[k]["new_destination"]
                        r["destination_id"] = lookup[k]["new_destination_id"]
                        updated += 1
            elif fq == self.mod.SLV_OVERRIDE_FQ:
                keys_ov = [vr["old_text"] for vr in vrows]
                assert len(keys_ov) == len(set(keys_ov)), "Duplicate merge source keys in override"
                lookup_ov = {vr["old_text"]: vr["new_text"] for vr in vrows}
                for r in self.tables[fq]["rows"]:
                    if (
                        r.get("entity") == "srv_poi_info"
                        and r.get("field_name") == "destination_id"
                        and r.get("field_value") in lookup_ov
                    ):
                        r["field_value"] = lookup_ov[r["field_value"]]
                        updated += 1
            elif fq in {self.mod.GLD_POI_INFO_FQ, self.mod.GLD_PRODUCT_OFFER_FQ}:
                keys_g = [vr["old_text"] for vr in vrows]
                assert len(keys_g) == len(set(keys_g)), "Duplicate merge source keys in gold"
                lookup_g = {vr["old_text"]: vr["new_text"] for vr in vrows}
                for r in self.tables[fq]["rows"]:
                    old_val = r.get("destination_id")
                    if old_val in lookup_g and r.get("row_hash") == f"hash:{old_val}":
                        new_val = lookup_g[old_val]
                        r["destination_id"] = new_val
                        r["row_hash"] = f"hash:{new_val}"
                        r["updated_at"] = "2026-12-23T10:00:00Z"
                        updated += 1
            elif fq == self.mod.BRZ_INIT_3P_STAGING_FQ:
                keys_b = [(vr["source_id"], vr["old_text"]) for vr in vrows]
                assert len(keys_b) == len(set(keys_b)), "Duplicate merge source keys in bronze staging"
                lookup_b = {(vr["source_id"], vr["old_text"]): vr["new_text"] for vr in vrows}
                for r in self.tables[fq]["rows"]:
                    k_b = (r.get("source_id"), r.get("normalized_payload"))
                    if k_b in lookup_b:
                        r["normalized_payload"] = lookup_b[k_b]
                        updated += 1
            if fq in self.simulate_pre_merge_optimize_fqs:
                self.tables[fq]["version"] += 1
                self.tables[fq]["operation"] = "OPTIMIZE"
                self.tables[fq]["metrics"] = {"numAddedFiles": "1"}
                self.history[fq].append(
                    {
                        "version": self.tables[fq]["version"],
                        "operation": "OPTIMIZE",
                        "operationMetrics": {"numAddedFiles": "1"},
                    }
                )
                self.snapshots[(fq, self.tables[fq]["version"])] = [dict(r) for r in self.tables[fq]["rows"]]
            self.tables[fq]["version"] += 1
            self.tables[fq]["operation"] = "MERGE"
            self.tables[fq]["metrics"] = {"numTargetRowsUpdated": str(updated)}
            self.history[fq].append(
                {
                    "version": self.tables[fq]["version"],
                    "operation": "MERGE",
                    "operationMetrics": {"numTargetRowsUpdated": str(updated)},
                }
            )
            self.snapshots[(fq, self.tables[fq]["version"])] = [dict(r) for r in self.tables[fq]["rows"]]
            if fq in self.simulate_auto_compact_fqs:
                self.tables[fq]["version"] += 1
                self.tables[fq]["operation"] = "OPTIMIZE"
                self.tables[fq]["metrics"] = {"numAddedFiles": "1"}
                self.history[fq].append(
                    {
                        "version": self.tables[fq]["version"],
                        "operation": "OPTIMIZE",
                        "operationMetrics": {"numAddedFiles": "1"},
                    }
                )
                self.snapshots[(fq, self.tables[fq]["version"])] = [dict(r) for r in self.tables[fq]["rows"]]
            return _FakeDF([])

        raise AssertionError(f"Unexpected SQL: {q[:140]}")


def _make_clean_tables(mod: Any) -> dict[str, dict[str, Any]]:
    old_arr = '["u7yat2bqh1nt6fsr0n1oetxi","other"]'
    old_dest = '[{"id":"1","name":"Dest1","strapi_document_id":"u7yat2bqh1nt6fsr0n1oetxi"},{"id":"2","name":"Other","strapi_document_id":"other"}]'
    brz_payload = (
        '{"poi_id":"p1","poi_address":{"destination_extra_infos":['
        '{"destinationId":"1","strapiDestinationIds":"w19enljopssk76xuywtxg835"}]}}'
    )
    return {
        mod.SLV_DEST_FQ: {
            "version": 10,
            "metrics": {},
            "dtypes": [(c, "string") for c in mod.SLV_DEST_REQUIRED_COLS] + [("updated_at", "timestamp")],
            "rows": [
                {
                    "poi_id": "p1",
                    "destination": old_dest,
                    "destination_id": old_arr,
                    "destination_portal_id": '["1","2"]',
                    "destination_name": '["Dest1","Other"]',
                    "updated_at": "2026-12-01T00:00:00Z",
                },
                {
                    "poi_id": "p2",
                    "destination": '[{"id":"9","strapi_document_id":"qvmhgxzoo374tri8vgv32ovs"}]',
                    "destination_id": '["qvmhgxzoo374tri8vgv32ovs"]',
                    "destination_portal_id": '["9"]',
                    "destination_name": '["Existing"]',
                    "updated_at": "2026-12-01T00:00:00Z",
                },
            ],
        },
        mod.SLV_OVERRIDE_FQ: {
            "version": 5,
            "metrics": {},
            "dtypes": [(c, "string") for c in mod.SLV_OVERRIDE_REQUIRED_COLS],
            "rows": [
                {
                    "entity": "srv_poi_info",
                    "field_name": "destination_id",
                    "field_value": '["bp8qiwiqxt7ewmytbcj7xpux"]',
                    "is_explicit_null": False,
                },
                {
                    "entity": "srv_poi_info",
                    "field_name": "poi_name",
                    "field_value": "bp8qiwiqxt7ewmytbcj7xpux",
                    "is_explicit_null": False,
                },
            ],
        },
        mod.GLD_POI_INFO_FQ: {
            "version": 20,
            "metrics": {},
            "dtypes": [(c, "string") for c in mod.GLD_POI_INFO_REQUIRED_COLS],
            "rows": [
                {
                    "poi_id": "p1",
                    "destination_id": old_arr,
                    "is_active": False,
                    "deleted_at": None,
                    "load_origin": "LEGACY_INIT",
                    "row_hash": f"hash:{old_arr}",
                    "updated_at": "2026-12-01T00:00:00Z",
                },
                {
                    "poi_id": "p3",
                    "destination_id": '["a1c4sgog7dla67o3g5sax1su"]',
                    "is_active": True,
                    "deleted_at": "2026-12-10T00:00:00Z",
                    "load_origin": None,
                    "row_hash": 'hash:["a1c4sgog7dla67o3g5sax1su"]',
                    "updated_at": "2026-12-01T00:00:00Z",
                },
                {
                    "poi_id": "p_preexisting_new_broken_hash",
                    "destination_id": '["qvmhgxzoo374tri8vgv32ovs","other"]',
                    "is_active": True,
                    "deleted_at": None,
                    "load_origin": "LEGACY_INIT",
                    "row_hash": "legacy_unmatched_hash_should_not_block_verify",
                    "updated_at": "2026-11-01T00:00:00Z",
                },
            ],
        },
        mod.GLD_PRODUCT_OFFER_FQ: {
            "version": 30,
            "metrics": {},
            "dtypes": [(c, "string") for c in mod.GLD_PRODUCT_OFFER_REQUIRED_COLS],
            "rows": [
                {
                    "product_id": "prod1",
                    "destination_id": '["w19enljopssk76xuywtxg835"]',
                    "is_active": True,
                    "deleted_at": None,
                    "row_hash": 'hash:["w19enljopssk76xuywtxg835"]',
                    "updated_at": "2026-12-01T00:00:00Z",
                }
            ],
        },
        mod.BRZ_INIT_3P_STAGING_FQ: {
            "version": 2,
            "metrics": {},
            "dtypes": [("source_id", "string"), ("normalized_payload", "string")],
            "rows": [
                {"source_id": "s1", "normalized_payload": brz_payload},
                {"source_id": "s1", "normalized_payload": brz_payload},
            ],
        },
    }


def test_migration_plan_apply_verify_idempotency_and_duplicate_bronze_dedup() -> None:
    mod = _load_migration_module()
    mig = mod.build_migration(ROOT)
    assert mig.migration_id == mod.MIGRATION_ID
    assert mig.rollback_fn is None

    tables = _make_clean_tables(mod)
    spark = _FakeSpark(mod, tables)

    plan = mig.plan_fn(spark)
    assert plan["blocking"] == []
    assert spark.merge_calls == []
    json.dumps(plan)

    applied = mig.apply_fn(spark)
    json.dumps(applied)
    assert len(spark.merge_calls) == 5
    assert applied["tables"]["slv_enr_poi_destination"]["rows_updated"] == 1
    assert applied["tables"]["slv_poi_change_field_override"]["rows_updated"] == 1
    assert applied["tables"]["gld_srv_poi_info"]["rows_updated"] == 2
    assert applied["tables"]["gld_srv_product_offer"]["rows_updated"] == 1
    assert applied["bronze_staging"]["status"] == "UPDATED"
    assert applied["bronze_staging"]["rows_updated"] == 2

    assert tables[mod.SLV_DEST_FQ]["rows"][0]["updated_at"] == "2026-12-01T00:00:00Z"
    assert tables[mod.SLV_OVERRIDE_FQ]["rows"][1]["field_value"] == "bp8qiwiqxt7ewmytbcj7xpux"
    assert tables[mod.GLD_POI_INFO_FQ]["rows"][0]["is_active"] is False
    assert tables[mod.GLD_POI_INFO_FQ]["rows"][0]["load_origin"] == "LEGACY_INIT"
    assert tables[mod.GLD_POI_INFO_FQ]["rows"][1]["deleted_at"] == "2026-12-10T00:00:00Z"

    assert mig.verify_fn(spark) == []

    spark.merge_calls.clear()
    applied_again = mig.apply_fn(spark)
    assert spark.merge_calls == []
    assert all(v["rows_updated"] == 0 for v in applied_again["tables"].values())
    assert applied_again["bronze_staging"]["status"] == "NOOP"
    assert mig.verify_fn(spark) == []

    tables[mod.GLD_POI_INFO_FQ]["rows"].pop()
    errs = mig.verify_fn(spark)
    assert any("row_count changed" in e for e in errs)


def test_delta_auto_compact_optimize_after_merge_succeeds() -> None:
    mod = _load_migration_module()
    mig = mod.build_migration(ROOT)
    tables = _make_clean_tables(mod)
    spark = _FakeSpark(mod, tables)
    spark.simulate_auto_compact_fqs.add(mod.SLV_DEST_FQ)
    spark.simulate_pre_merge_optimize_fqs.add(mod.GLD_POI_INFO_FQ)
    spark.simulate_auto_compact_fqs.add(mod.GLD_POI_INFO_FQ)

    applied = mig.apply_fn(spark)
    assert applied["tables"]["slv_enr_poi_destination"]["rows_updated"] == 1
    assert applied["tables"]["slv_enr_poi_destination"]["v_post"] == 11
    assert tables[mod.SLV_DEST_FQ]["version"] == 12
    assert applied["tables"]["gld_srv_poi_info"]["v_post"] == 22
    assert tables[mod.GLD_POI_INFO_FQ]["version"] == 23
    assert mig.verify_fn(spark) == []


def test_verify_without_apply_reports_missing_baseline() -> None:
    mod = _load_migration_module()
    mig = mod.build_migration(ROOT)
    tables = _make_clean_tables(mod)
    spark = _FakeSpark(mod, tables)
    errs = mig.verify_fn(spark)
    assert any("missing apply_fn run_state baseline" in e for e in errs)


def test_blocking_gate_prevents_any_write_on_non_canonical_or_unproven_hash() -> None:
    mod = _load_migration_module()
    mig = mod.build_migration(ROOT)

    bad_canon = _make_clean_tables(mod)
    bad_canon[mod.SLV_DEST_FQ]["rows"][0]["destination_id"] = '["u7yat2bqh1nt6fsr0n1oetxi", "other"]'
    spark_bad = _FakeSpark(mod, bad_canon)
    with pytest.raises(RuntimeError, match="NON_CANONICAL"):
        mig.apply_fn(spark_bad)
    assert spark_bad.merge_calls == []

    bad_hash = _make_clean_tables(mod)
    bad_hash[mod.GLD_POI_INFO_FQ]["rows"][0]["row_hash"] = "wrong_hash"
    spark_hash = _FakeSpark(mod, bad_hash)
    with pytest.raises(RuntimeError, match="hash proof failed"):
        mig.apply_fn(spark_hash)
    assert spark_hash.merge_calls == []


def test_postgres_script_contract_and_id_map_parity() -> None:
    sql = PG_SCRIPT_PATH.read_text(encoding="utf-8")
    mod = _load_migration_module()

    assert len(re.findall(r"(?m)^BEGIN;$", sql)) == 1
    assert "SET LOCAL transaction_isolation = 'repeatable read';" in sql
    assert "SET LOCAL timezone = 'UTC';" in sql
    assert "LOCK TABLE apps.srv_poi_info IN SHARE ROW EXCLUSIVE MODE;" in sql
    assert len(re.findall(r"(?m)^COMMIT;$", sql)) == 1
    assert "SET LOCAL lock_timeout = '5s';" in sql
    assert "SET LOCAL statement_timeout = '120s';" in sql
    assert "CREATE OR REPLACE FUNCTION pg_temp.try_jsonb" in sql
    assert "untranslatable_character" in sql
    assert "DROP FUNCTION IF EXISTS pg_temp.try_jsonb(text);" in sql
    assert "@>" not in sql
    assert not re.search(r"\b(?:regexp_)?replace\s*\(", sql, re.IGNORECASE)

    update_match = re.search(
        r"UPDATE\s+apps\.srv_poi_info\s+AS\s+t\s+SET(.*?)FROM\s+tmp_dest_touched\s+AS\s+u\s+WHERE(.*?)RETURNING",
        sql,
        re.S | re.I,
    )
    assert update_match, "Expected compare-and-swap UPDATE on apps.srv_poi_info"
    set_clause = update_match.group(1)
    where_clause = update_match.group(2)
    assigned = set(re.findall(r"([a-z_]+)\s*=", set_clause))
    assert assigned == {"destination_id", "updated_at"}
    assert "cover_" not in set_clause
    assert "row_hash" not in set_clause
    assert "t.destination_id = u.old_text" in where_clause

    pg_pairs = dict(re.findall(r"\('([a-z0-9]{24})',\s*'([a-z0-9]{24})'\)", sql))
    assert pg_pairs == mod.ID_MAP


def test_nb_migrate_runner_auto_registers_migration(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT))
    from tools.build_fabric import compile_migrate_runner_notebook

    nb = compile_migrate_runner_notebook(ROOT)
    all_src = "\n".join("".join(c.get("source", [])) for c in nb["cells"])
    assert "20261223_01_update_destination_strapi_id" in all_src
