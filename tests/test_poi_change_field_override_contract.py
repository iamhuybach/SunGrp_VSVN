from __future__ import annotations

import ast
import importlib.util
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog
from lakehouse.vsvn_core.catalog_apply.reconciler import normalize_spark_type
from tools.build_fabric import build_all_fabric_notebooks

ROOT = Path(__file__).resolve().parents[1]
EXTRACT_PATH = ROOT / "lakehouse" / "nodes" / "extract" / "extract_poi_changes.py"
SLV_GLD_LIB_PATH = ROOT / "lakehouse" / "vsvn_core" / "transform" / "slv_gld_lib.py"
MIGRATION_PATH = ROOT / "lakehouse" / "migrations" / "20261218_01_seed_poi_change_override_ctrl.py"

GOLD_SERVING_NODES: dict[str, tuple[str, tuple[str, ...], bool]] = {
    "srv_poi_info": ("lakehouse/nodes/gold/gld_srv_poi_info.py", ("poi_id",), False),
    "srv_poi_multi_lang": ("lakehouse/nodes/gold/gld_srv_poi_multi_lang.py", ("poi_id", "lang"), False),
    "srv_poi_media_gallery": ("lakehouse/nodes/gold/gld_srv_poi_media_gallery.py", ("media_id", "poi_id"), True),
    "srv_poi_amenity": ("lakehouse/nodes/gold/gld_srv_poi_amenity.py", ("poi_id", "amenity_group", "amenity", "lang"), False),
    "srv_poi_review": ("lakehouse/nodes/gold/gld_srv_poi_review.py", ("review_id",), False),
}

TECH_EXCLUDED = frozenset({"row_hash", "created_at", "updated_at", "load_origin"})


def _load_extract_pure_namespace() -> dict[str, Any]:
    raw = EXTRACT_PATH.read_text(encoding="utf-8")
    tree = ast.parse(raw, filename=str(EXTRACT_PATH))
    pure_names = {
        "TARGET_SCHEMA",
        "TARGET_TABLE",
        "TARGET_FQ",
        "REQUIRED_RAW_COLS",
        "OPTIONAL_RAW_COLS",
        "IGNORED_PG_ONLY_FIELDS",
        "ENTITY_PK_COLS",
        "ENTITY_FIELD_TYPES",
        "SUPPORTED_ENTITIES",
        "ISO_INSTANT_REGEX",
        "ISO_INSTANT_COMPILED",
        "INT_MIN",
        "INT_MAX",
        "BIGINT_MIN",
        "BIGINT_MAX",
        "DECIMAL_LIMITS",
        "DOUBLE_TEXT_REGEX",
        "DOUBLE_TEXT_COMPILED",
        "OVERRIDE_COLS",
        "parse_iso_instant_ns_rem",
        "validate_field_value_pure",
        "build_override_ddl_sql",
        "build_override_merge_sql",
    }
    ns: dict[str, Any] = {
        "quote_name": lambda fq: ".".join(f"`{p}`" for p in fq.split(".")),
    }
    exec("from datetime import datetime\nfrom decimal import Decimal, InvalidOperation, ROUND_HALF_UP\nimport math, re\n", ns)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in pure_names for t in targets):
                mod = ast.Module(body=[node], type_ignores=[])
                exec(compile(mod, str(EXTRACT_PATH), "exec"), ns)
            elif any(
                isinstance(t, ast.Tuple) and any(isinstance(e, ast.Name) and e.id in pure_names for e in t.elts)
                for t in node.targets
            ):
                mod = ast.Module(body=[node], type_ignores=[])
                exec(compile(mod, str(EXTRACT_PATH), "exec"), ns)
        elif isinstance(node, ast.FunctionDef) and node.name in pure_names:
            mod = ast.Module(body=[node], type_ignores=[])
            exec(compile(mod, str(EXTRACT_PATH), "exec"), ns)
    return ns


def _load_slv_gld_sql_helpers() -> dict[str, Any]:
    raw = SLV_GLD_LIB_PATH.read_text(encoding="utf-8")
    tree = ast.parse(raw, filename=str(SLV_GLD_LIB_PATH))
    needed = {
        "ConfigError",
        "is_identifier",
        "quote_name",
        "_flag_name_ok",
        "reject_deleted_flag",
        "_internal_cols",
        "reject_internal_cols",
        "sql_merge_target",
        "OVERRIDE_DELETED_AT_COL",
        "OVERRIDE_KEEP_OWNER_COL",
        "OVERRIDE_REQUIRED_COLS",
    }
    needed.add("OVERRIDE_OWNER_VALUE")
    ns: dict[str, Any] = {}
    exec(
        "from dataclasses import dataclass, field\nfrom typing import Callable, Optional\nimport re\n"
        "IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')\n",
        ns,
    )
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in needed | {"NodeSpec"}:
            mod = ast.Module(body=[node], type_ignores=[])
            exec(compile(mod, str(SLV_GLD_LIB_PATH), "exec"), ns)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in needed for t in targets):
                mod = ast.Module(body=[node], type_ignores=[])
                exec(compile(mod, str(SLV_GLD_LIB_PATH), "exec"), ns)
    return ns


def _extract_node_spec_kwargs(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    tree = ast.parse(raw, filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "SPEC" and isinstance(node.value, ast.Call):
                    out: dict[str, Any] = {}
                    for kw in node.value.keywords:
                        if kw.arg == "build":
                            continue
                        if isinstance(kw.value, ast.Name):
                            out[kw.arg] = kw.value.id
                        else:
                            out[kw.arg] = ast.literal_eval(kw.value)
                    return out
    raise AssertionError(f"SPEC not found in {path}")


def test_catalog_silver_table_watermarks_and_pipeline_edges() -> None:
    manifest = load_catalog(ROOT)
    tables_by_fq = {t["fq"]: t for t in manifest.tables}
    ov_fq = "lh_vv_silver.dbo.slv_poi_change_field_override"
    assert ov_fq in tables_by_fq
    ov_spec = tables_by_fq[ov_fq]
    col_names = [c["name"] for c in ov_spec["columns"]]
    assert not ({"row_hash", "deleted_at"} <= set(col_names))
    for col in ov_spec["columns"]:
        assert col.get("nullable", True) is True, col
        assert "NOT NULL" not in str(col["spark_type"]).upper(), col

    wms_v1 = [w for w in manifest.watermarks if w.get("src_tbl") == "brz_poi_changes_events"]
    assert wms_v1 == []

    wms = [w for w in manifest.watermarks if w.get("src_tbl") == "brz_poi_changes_events_ver2"]
    assert len(wms) == 1
    assert wms[0]["watermark_id"] == "wm_transform_brz_poi_changes_events_ver2"
    assert wms[0]["watermark_col"] == "ingest_timestamp"
    assert wms[0]["notebook_name"] == "NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV"

    fl00_edges = [
        e for e in manifest.pipelines["PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00"]
        if e["trg_tbl"] == "slv_poi_change_field_override"
    ]
    assert len(fl00_edges) == 1
    assert fl00_edges[0]["is_active"] == 1
    assert fl00_edges[0]["src_tbl"] == "brz_poi_changes_events_ver2"
    assert fl00_edges[0]["load_mode"] not in ("RECOMPUTE", "APPEND")
    assert fl00_edges[0]["nb_name"] == "NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV"

    gld30_ov = {
        (e["trg_tbl"], e["nb_name"], e["load_mode"])
        for e in manifest.pipelines["PL_VV_TRANS_SLV_TO_GLD_30M"]
        if e["src_tbl"] == "slv_poi_change_field_override" and e["is_active"] == 1
    }
    assert gld30_ov == {
        ("gld_srv_poi_info", "NB_GLD_SRV_POI_INFO", "RECOMPUTE"),
        ("gld_srv_poi_multi_lang", "NB_GLD_SRV_POI_MULTI_LANG", "RECOMPUTE"),
        ("gld_srv_poi_media_gallery", "NB_GLD_SRV_POI_MEDIA_GALLERY", "RECOMPUTE"),
        ("gld_srv_poi_review", "NB_GLD_SRV_POI_REVIEW", "RECOMPUTE"),
    }

    gld1h_ov = {
        (e["trg_tbl"], e["nb_name"], e["load_mode"])
        for e in manifest.pipelines["PL_VV_TRANS_SLV_TO_GLD_1H"]
        if e["src_tbl"] == "slv_poi_change_field_override" and e["is_active"] == 1
    }
    assert gld1h_ov == {
        ("gld_srv_poi_amenity", "NB_GLD_SRV_POI_AMENITY", "RECOMPUTE"),
    }


def test_extractor_field_whitelist_matches_gold_catalog_yaml() -> None:
    manifest = load_catalog(ROOT)
    tables_by_name = {t["table"]: t for t in manifest.tables}
    ns = _load_extract_pure_namespace()
    entity_fields = ns["ENTITY_FIELD_TYPES"]
    entity_pks = ns["ENTITY_PK_COLS"]
    ignored_pg = ns["IGNORED_PG_ONLY_FIELDS"]

    assert set(entity_fields.keys()) == set(GOLD_SERVING_NODES.keys())
    assert "enr_poi_info" not in entity_fields

    for entity, (_rel, pk, _allow_ins) in GOLD_SERVING_NODES.items():
        assert entity_pks[entity] == pk
        gold_spec = tables_by_name[f"gld_{entity}"]
        expected: dict[str, str] = {}
        for col in gold_spec["columns"]:
            cname = str(col["name"])
            if cname in pk or cname in TECH_EXCLUDED:
                continue
            expected[cname] = normalize_spark_type(str(col["spark_type"]))
        assert entity_fields[entity] == expected, entity
        assert not (set(entity_fields[entity]) & ignored_pg), entity

    ov_spec = tables_by_name["slv_poi_change_field_override"]
    ddl_sql = ns["build_override_ddl_sql"]()
    ddl_cols = re.findall(r"^\s*`([a-zA-Z0-9_]+)`\s+([A-Z]+(?:\(\d+,\s*\d+\))?)", ddl_sql, re.M)
    catalog_cols = [(c["name"], normalize_spark_type(c["spark_type"])) for c in ov_spec["columns"]]
    assert [(n, normalize_spark_type(t)) for n, t in ddl_cols] == catalog_cols


def test_iso_nanosecond_parsing_and_type_validation_rules() -> None:
    ns = _load_extract_pure_namespace()
    parse_ns = ns["parse_iso_instant_ns_rem"]
    validate = ns["validate_field_value_pure"]

    assert parse_ns("2026-11-30T06:40:18.422154434Z") == 434
    assert parse_ns("2026-11-30T06:40:18.4221544Z") == 400
    assert parse_ns("2026-11-30T06:40:18.422154Z") == 0
    assert parse_ns("2026-11-30T06:40:18Z") == 0
    assert parse_ns("2026-11-30T13:40:18.000000999+07:00") == 999
    assert parse_ns("2026-11-30T13:40:18+18:00") == 0
    assert parse_ns("2026-11-30T13:40:18+19:00") is None
    assert parse_ns("2026-02-30T00:00:00Z") is None
    assert parse_ns("2026-11-30 06:40:18") is None
    assert parse_ns("2026-13-01T00:00:00Z") is None
    assert parse_ns("not-a-timestamp") is None

    assert validate(None, True, "int") == (True, None, None)
    assert validate(None, True, "boolean") == (True, None, None)
    assert validate(None, False, "string")[0] is False
    assert validate("true", False, "boolean") == (True, "true", None)
    assert validate("FALSE", False, "boolean") == (True, "false", None)
    assert validate("maybe", False, "boolean")[0] is False
    assert validate("19", False, "int") == (True, "19", None)
    assert validate("2147483648", False, "int")[0] is False
    assert validate("9" * 40, False, "int")[0] is False
    assert validate("9" * 40, False, "bigint")[0] is False
    assert validate("19.5", False, "int")[0] is False
    assert validate("2147483648", False, "bigint") == (True, "2147483648", None)
    assert validate("10.776889", False, "double")[0] is True
    assert validate("1e5", False, "double")[0] is True
    assert validate("-0.5", False, "double")[0] is True
    assert validate("+3.", False, "double")[0] is True
    assert validate("1.5d", False, "double")[0] is False
    assert validate("1.5f", False, "double")[0] is False
    assert validate("0x1p3", False, "double")[0] is False
    assert validate("1_000", False, "double")[0] is False
    assert validate("1e309", False, "double")[0] is False
    assert validate("-1e309", False, "double")[0] is False
    assert validate("NaN", False, "double")[0] is False
    assert validate("Infinity", False, "double")[0] is False
    assert validate("4.85", False, "decimal(4,2)")[0] is True
    assert validate("99.999", False, "decimal(4,2)")[0] is False
    assert validate("100.00", False, "decimal(4,2)")[0] is False
    assert validate("999999999999.99", False, "decimal(18,2)")[0] is True
    assert validate("2026-11-25T03:40:00Z", False, "timestamp")[0] is True
    assert validate("2026-11-25", False, "timestamp")[0] is False


def test_silver_merge_sql_monotonic_order_and_redelivery_noop() -> None:
    ns = _load_extract_pure_namespace()
    sql = ns["build_override_merge_sql"]("lh_vv_silver.dbo.slv_poi_change_field_override", "_v_cand")
    assert "ON t.`entity` = s.`entity`" in sql
    assert "AND t.`record_key` = s.`record_key`" in sql
    assert "AND t.`field_name` = s.`field_name`" in sql
    assert "struct(" not in sql.lower()
    assert "s.`occurred_at_ts` > t.`occurred_at_ts`" in sql
    assert "s.`occurred_at_ns_rem` > t.`occurred_at_ns_rem`" in sql
    assert "s.`ingest_timestamp` > t.`ingest_timestamp`" in sql
    assert "s.`event_id` > t.`event_id`" in sql
    assert "NOT (s.`event_id` <=> t.`event_id`)" in sql
    assert "NOT (s.`field_value` <=> t.`field_value`)" in sql
    assert "NOT (s.`is_explicit_null` <=> t.`is_explicit_null`)" in sql
    assert "WHEN NOT MATCHED THEN INSERT" in sql


def test_extract_notebook_source_invariants() -> None:
    raw = EXTRACT_PATH.read_text(encoding="utf-8")
    assert "to_json(F.array(" in raw
    assert "OUT_OF_SCOPE" in raw
    assert "MISSING_RECORD_KEY" in raw
    assert "INVALID_PAYLOAD" in raw
    assert "INVALID_FIELD_TYPE" in raw
    assert "try_cast(" in raw
    assert "F.when(F.size(ci_vals) > 0, F.element_at(ci_vals, 1))" in raw
    assert "F.map_concat(" not in raw
    assert "F.concat(F.map_entries(parsed_map), synth_entries)" in raw
    assert "DOUBLE_TEXT_REGEX" in raw
    assert "F.coalesce(raw_ok, F.lit(False))" in raw
    assert 'float("inf")' in raw
    assert "allow_full_scan         = False" in raw
    assert "ctx.table_filter" in raw
    assert "OPTIONAL_RAW_COLS = (\"version\", \"lang\", \"deleted\", \"correlationId\")" in raw
    assert "F.lit(\"vi\")" not in raw
    assert "F.lit('vi')" not in raw
    assert "FROM (DESCRIBE HISTORY" not in raw.upper()


def test_slv_gld_sql_merge_target_backward_compat_and_override_branches() -> None:
    ns = _load_slv_gld_sql_helpers()
    sql_merge = ns["sql_merge_target"]
    cfg_err = ns["ConfigError"]

    legacy_sql = sql_merge(
        "lh_vv_gold.dbo.gld_srv_poi_info",
        "_v_src",
        ["poi_id", "poi_name", "is_active"],
        ("poi_id",),
        {},
        owner_col="load_origin",
    )
    assert "t.`deleted_at` = NULL" in legacy_sql
    assert "t.`deleted_at` IS NOT NULL" in legacy_sql
    assert "t.`load_origin` = CAST(NULL AS STRING)" in legacy_sql
    assert "t.`load_origin` IS NOT NULL" in legacy_sql
    assert "WHEN NOT MATCHED BY SOURCE AND t.`deleted_at` IS NULL AND t.`load_origin` IS NULL" in legacy_sql

    ov_sql = sql_merge(
        "lh_vv_gold.dbo.gld_srv_poi_media_gallery",
        "_v_src",
        ["media_id", "poi_id", "blob_url", "is_cover", "is_active"],
        ("media_id", "poi_id"),
        {"is_active": "false"},
        owner_col="load_origin",
        deleted_at_col="_ov_deleted_at",
        keep_owner_col="_ov_keep_owner",
    )
    assert "NOT (t.`deleted_at` <=> s.`_ov_deleted_at`)" in ov_sql
    assert "t.`deleted_at` = s.`_ov_deleted_at`" in ov_sql
    assert "s.`_ov_deleted_at`)" in ov_sql
    assert "t.`load_origin` = CASE WHEN s.`_ov_keep_owner` THEN COALESCE(t.`load_origin`, 'POI_CHANGE_OVERRIDE') ELSE CAST(NULL AS STRING) END" in ov_sql
    assert "NOT coalesce(s.`_ov_keep_owner`, false) AND t.`load_origin` IS NOT NULL" in ov_sql
    assert "coalesce(s.`_ov_keep_owner`, false) AND t.`load_origin` IS NULL" in ov_sql
    assert "CASE WHEN s.`_ov_keep_owner` THEN 'POI_CHANGE_OVERRIDE' ELSE CAST(NULL AS STRING) END" in ov_sql
    assert "WHEN NOT MATCHED BY SOURCE AND t.`deleted_at` IS NULL AND t.`load_origin` IS NULL" in ov_sql
    assert "t.`_ov_deleted_at`" not in ov_sql
    assert "t.`_ov_keep_owner`" not in ov_sql
    ins_header = ov_sql.split("WHEN NOT MATCHED THEN INSERT (", 1)[1].split(")", 1)[0]
    assert "`load_origin`" in ins_header
    assert "_ov_deleted_at" not in ins_header
    assert "_ov_keep_owner" not in ins_header

    with pytest.raises(cfg_err):
        sql_merge(
            "lh_vv_gold.dbo.gld_srv_poi_info",
            "_v_src",
            ["poi_id", "poi_name"],
            ("poi_id",),
            {},
            deleted_flag="_is_deleted",
            deleted_at_col="_ov_deleted_at",
        )
    with pytest.raises(cfg_err):
        sql_merge(
            "lh_vv_gold.dbo.gld_srv_poi_info",
            "_v_src",
            ["poi_id", "_ov_deleted_at"],
            ("poi_id",),
            {},
            deleted_at_col="_ov_deleted_at",
        )
    with pytest.raises(cfg_err):
        sql_merge(
            "lh_vv_gold.dbo.gld_srv_poi_info",
            "_v_src",
            ["poi_id", "poi_name"],
            ("poi_id",),
            {},
            deleted_at_col="_same",
            keep_owner_col="_same",
        )


def test_apply_field_overrides_uses_presence_check_not_coalesce() -> None:
    raw = SLV_GLD_LIB_PATH.read_text(encoding="utf-8")
    idx = raw.index("def apply_field_overrides(")
    body = raw[idx:]
    assert "F.when(ov_c.isNull(), fallback)" in body
    assert ".when(is_null_c, F.lit(None).cast(types[col_name]))" in body
    assert ".when(casted.isNotNull(), casted)" in body
    assert 'ctx.warn("override_cast_failed"' in body
    assert "F.lit(True).alias(keep_owner_col)" in body
    assert "override_unmatched_pk" in body


def test_unlocked_gallery_cover_arbitration_matches_legacy_cover_sql() -> None:
    gallery_path = ROOT / GOLD_SERVING_NODES["srv_poi_media_gallery"][0]
    gallery_src = gallery_path.read_text(encoding="utf-8")
    tree = ast.parse(gallery_src, filename=str(gallery_path))
    order_args: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "cover_w" for t in node.targets):
                assert isinstance(node.value, ast.Call)
                order_args = [ast.unparse(a) for a in node.value.args]
    assert order_args == [
        "F.when(eligible & locked_true, F.lit(0)).when(can_be_cover, F.lit(1)).otherwise(F.lit(2))",
        "meta.getField('ots').desc_nulls_last()",
        "meta.getField('ons').desc_nulls_last()",
        "meta.getField('its').desc_nulls_last()",
        "meta.getField('eid').desc_nulls_last()",
        "F.col('is_cover').desc_nulls_last()",
        "F.col('display_order').asc_nulls_last()",
        "F.col('media_id').asc()",
    ]
    assert 'F.coalesce(F.trim(F.col("blob_url")), F.lit("")) != ""' in gallery_src
    assert 'F.col(OVERRIDE_DELETED_AT_COL).isNull() & F.coalesce(F.col("is_active"), F.lit(True)) & has_image' in gallery_src

    legacy_has_image = "coalesce(trim(blob_url), '') <> ''"
    legacy_eligible = f"coalesce(is_active, true) AND {legacy_has_image}"
    frozen_legacy_cover_sql = (
        f"{legacy_eligible} AND row_number() OVER (PARTITION BY poi_id ORDER BY "
        f"CASE WHEN {legacy_eligible} THEN 0 ELSE 1 END, is_cover DESC NULLS LAST, "
        "display_order ASC NULLS LAST, media_id ASC) = 1"
    )

    def _legacy_covers_sqlite(rows: list[dict[str, Any]]) -> dict[str, bool]:
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE m (media_id TEXT, poi_id TEXT, blob_url TEXT, display_order INT, is_cover INT, is_active INT)")
        con.executemany(
            "INSERT INTO m VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    r["media_id"],
                    "p",
                    r["blob_url"],
                    r["display_order"],
                    None if r["is_cover"] is None else int(bool(r["is_cover"])),
                    None if r["is_active"] is None else int(bool(r["is_active"])),
                )
                for r in rows
            ],
        )
        out = {
            media: bool(flag)
            for media, flag in con.execute(f"SELECT media_id, ({frozen_legacy_cover_sql}) FROM m")
        }
        con.close()
        return out

    def _eligible(row: dict[str, Any]) -> bool:
        return (row.get("is_active") is not False) and bool((row.get("blob_url") or "").strip())

    def _new_unlocked_covers(rows: list[dict[str, Any]]) -> dict[str, bool]:
        ranked = sorted(
            rows,
            key=lambda r: (
                1 if _eligible(r) else 2,
                0 if r["is_cover"] is True else (1 if r["is_cover"] is False else 2),
                (0, r["display_order"]) if r["display_order"] is not None else (1, 0),
                r["media_id"],
            ),
        )
        winner = ranked[0]["media_id"] if ranked and _eligible(ranked[0]) else None
        return {r["media_id"]: (r["media_id"] == winner) for r in rows}

    fixtures = [
        [
            {"media_id": "m1", "blob_url": "https://a/1.jpg", "is_active": True, "is_cover": True, "display_order": 2},
            {"media_id": "m2", "blob_url": "https://a/2.jpg", "is_active": True, "is_cover": True, "display_order": 1},
        ],
        [
            {"media_id": "m1", "blob_url": "   ", "is_active": True, "is_cover": True, "display_order": 1},
            {"media_id": "m2", "blob_url": "https://a/2.jpg", "is_active": True, "is_cover": False, "display_order": 2},
        ],
        [
            {"media_id": "m1", "blob_url": "https://a/1.jpg", "is_active": True, "is_cover": False, "display_order": None},
            {"media_id": "m2", "blob_url": "https://a/2.jpg", "is_active": True, "is_cover": False, "display_order": 3},
        ],
        [
            {"media_id": "m1", "blob_url": "https://a/1.jpg", "is_active": False, "is_cover": True, "display_order": 1},
            {"media_id": "m2", "blob_url": None, "is_active": True, "is_cover": False, "display_order": 2},
        ],
        [
            {"media_id": "m1", "blob_url": "", "is_active": False, "is_cover": None, "display_order": 0},
            {"media_id": "m2", "blob_url": "   ", "is_active": True, "is_cover": False, "display_order": 1},
        ],
        [
            {"media_id": "m1", "blob_url": "https://a/1.jpg", "is_active": True, "is_cover": None, "display_order": 1},
            {"media_id": "m2", "blob_url": "https://a/2.jpg", "is_active": True, "is_cover": False, "display_order": 2},
        ],
        [
            {"media_id": "m1", "blob_url": "https://a/1.jpg", "is_active": None, "is_cover": True, "display_order": 5},
            {"media_id": "m2", "blob_url": "https://a/2.jpg", "is_active": True, "is_cover": None, "display_order": 1},
        ],
    ]
    for fx in fixtures:
        assert _new_unlocked_covers(fx) == _legacy_covers_sqlite(fx)


def test_gallery_outside_frame_cover_guard_contract() -> None:
    gallery_src = (ROOT / "lakehouse/nodes/gold/gld_srv_poi_media_gallery.py").read_text(encoding="utf-8")
    assert "cur = ctx.current_target()" in gallery_src
    assert "F.col(OWNER_COL).isNotNull()" in gallery_src
    assert 'F.col("deleted_at").isNull()' in gallery_src
    assert 'F.coalesce(F.col("is_cover"), F.lit(False))' in gallery_src
    assert '.join(df.select("media_id", "poi_id").distinct(), ["media_id", "poi_id"], "left_anti")' in gallery_src
    assert "keep_owner = F.coalesce(F.col(OVERRIDE_KEEP_OWNER_COL), F.lit(False))" in gallery_src
    assert "blocked_outside = keep_owner & has_outside_cover & (~locked_true)" in gallery_src
    assert "can_be_cover = eligible & (~locked_false) & (~blocked_outside)" in gallery_src
    assert 'ctx.warn("override_cover_outside_frame", warns["outside_frame"])' in gallery_src

    def _run_model(
        rows: list[dict[str, Any]],
        outside_tagged_covers: list[dict[str, Any]],
    ) -> tuple[dict[str, bool], int]:
        frame_keys = {r["media_id"] for r in rows}
        has_out = any(
            (o.get("load_origin") is not None)
            and (o.get("deleted_at") is None)
            and bool(o.get("is_cover"))
            and (o["media_id"] not in frame_keys)
            for o in outside_tagged_covers
        )

        def _eligible(r: dict[str, Any]) -> bool:
            return (
                r.get("deleted_at") is None
                and (r.get("is_active") is not False)
                and bool((r.get("blob_url") or "").strip())
            )

        enriched = []
        for r in rows:
            el = _eligible(r)
            lt = r.get("lock") is True
            lf = r.get("lock") is False or r.get("lock") == "NULL"
            ko = bool(r.get("keep_owner"))
            blocked = ko and has_out and (not lt)
            can = el and (not lf) and (not blocked)
            enriched.append((r, el, lt, lf, blocked, can))

        ranked = sorted(
            enriched,
            key=lambda item: (
                0 if (item[1] and item[2]) else (1 if item[5] else 2),
                0 if item[0]["is_cover"] is True else (1 if item[0]["is_cover"] is False else 2),
                (0, item[0]["display_order"]) if item[0]["display_order"] is not None else (1, 0),
                item[0]["media_id"],
            ),
        )
        winner = ranked[0][0]["media_id"] if ranked and ranked[0][5] else None
        covers = {item[0]["media_id"]: (item[0]["media_id"] == winner) for item in enriched}
        warns = sum(
            1
            for item in enriched
            if (item[1] and (not item[3]) and item[4])
            or (covers[item[0]["media_id"]] and has_out and item[2])
        )
        return covers, warns

    out_legacy = [{"media_id": "legacy_cov", "load_origin": "LEGACY_INIT", "deleted_at": None, "is_cover": True}]

    covers_1, warn_1 = _run_model(
        [
            {"media_id": "slv_no_img", "blob_url": None, "is_active": True, "is_cover": False, "display_order": 1, "keep_owner": False, "lock": None},
            {"media_id": "case_c_img", "blob_url": "https://cdn/meo.jpg", "is_active": True, "is_cover": False, "display_order": 19, "keep_owner": True, "lock": None},
        ],
        out_legacy,
    )
    assert covers_1 == {"slv_no_img": False, "case_c_img": False}
    assert warn_1 == 1

    covers_2, warn_2 = _run_model(
        [
            {"media_id": "case_c_locked", "blob_url": "https://cdn/meo.jpg", "is_active": True, "is_cover": True, "display_order": 19, "keep_owner": True, "lock": True},
        ],
        out_legacy,
    )
    assert covers_2 == {"case_c_locked": True}
    assert warn_2 == 1

    covers_3, warn_3 = _run_model(
        [
            {"media_id": "slv_img", "blob_url": "https://cdn/slv.jpg", "is_active": True, "is_cover": False, "display_order": 1, "keep_owner": False, "lock": None},
        ],
        out_legacy,
    )
    assert covers_3 == {"slv_img": True}
    assert warn_3 == 0

    covers_4, warn_4 = _run_model(
        [
            {"media_id": "case_c_no_out", "blob_url": "https://cdn/meo.jpg", "is_active": True, "is_cover": False, "display_order": 19, "keep_owner": True, "lock": None},
        ],
        [],
    )
    assert covers_4 == {"case_c_no_out": True}
    assert warn_4 == 0


def test_all_five_gold_nodes_wire_overrides_and_gallery_arbitration() -> None:
    for entity, (rel_path, pk, allow_insert) in GOLD_SERVING_NODES.items():
        path = ROOT / rel_path
        raw = path.read_text(encoding="utf-8")
        spec = _extract_node_spec_kwargs(path)
        assert spec["inputs"]["overrides"] == "slv_poi_change_field_override", entity
        assert "overrides" not in spec["required_inputs"], entity
        assert spec["pk"] == pk, entity
        assert spec["reads_self"] is True, entity
        assert spec["deleted_at_col"] == "_ov_deleted_at", entity
        assert spec["keep_owner_col"] == "_ov_keep_owner", entity
        assert f'"{entity}"' in raw, entity
        assert f"allow_insert={allow_insert}" in raw, entity

    gallery_src = (ROOT / GOLD_SERVING_NODES["srv_poi_media_gallery"][0]).read_text(encoding="utf-8")
    assert "arbitrate_gallery_cover(overlaid, ctx)" in gallery_src
    assert 'ctx.warn("override_cover_ineligible"' in gallery_src
    assert 'ctx.warn("override_cover_multi_locked"' in gallery_src
    assert 'ctx.warn("override_cover_null_locked"' in gallery_src
    assert 'F.coalesce(can_be_cover & (F.col("_ov_rn") == 1), F.lit(False))' in gallery_src
    assert 'return_field_meta=("is_cover",)' in gallery_src

    info_src = (ROOT / GOLD_SERVING_NODES["srv_poi_info"][0]).read_text(encoding="utf-8")
    assert ".persist(StorageLevel.MEMORY_AND_DISK)" in info_src


def test_migration_20261218_01_plan_apply_verify_and_regression_guard() -> None:
    spec_mod = importlib.util.spec_from_file_location("mig_poi_override", MIGRATION_PATH)
    assert spec_mod and spec_mod.loader
    mod = importlib.util.module_from_spec(spec_mod)
    spec_mod.loader.exec_module(mod)

    mig = mod.build_migration(ROOT)
    assert mig.migration_id == "20261218_01_seed_poi_change_override_ctrl"

    state: dict[str, Any] = {"exists": False, "rows": 0, "wm": [], "edges": []}

    class _FakeDF:
        def __init__(self, rows: list[dict[str, Any]], cnt: int | None = None):
            self._rows = rows
            self._cnt = cnt if cnt is not None else len(rows)

        def first(self) -> dict[str, Any]:
            return self._rows[0]

        def collect(self) -> list[dict[str, Any]]:
            return list(self._rows)

        def count(self) -> int:
            return self._cnt

    class _FakeCatalog:
        def tableExists(self, fq: str) -> bool:
            return fq == mod.TARGET_FQ and state["exists"]

    class _FakeSpark:
        catalog = _FakeCatalog()

        def table(self, fq: str) -> _FakeDF:
            assert fq == mod.TARGET_FQ
            return _FakeDF([], cnt=state["rows"])

        def sql(self, query: str) -> _FakeDF:
            q = query.strip()
            if q.startswith("CREATE TABLE IF NOT EXISTS"):
                state["exists"] = True
                return _FakeDF([])
            if q.startswith(f"MERGE INTO {mod.WATERMARK_FQ}"):
                if not state["wm"]:
                    state["wm"].append({"watermark_id": mod.WATERMARK_ID, "watermark_column": mod.WATERMARK_COL})
                return _FakeDF([])
            if q.startswith(f"MERGE INTO {mod.PIPELINE_CFG_FQ}"):
                state["edges"] = [
                    {
                        "pl_name": pl,
                        "src_schema": ss,
                        "src_tbl": st,
                        "trg_schema": ts,
                        "trg_tbl": tt,
                        "is_active": act,
                        "load_mode": lm,
                        "nb_name": nb,
                    }
                    for pl, ss, st, ts, tt, act, _pri, lm, nb in mod.PIPELINE_EDGES
                ]
                return _FakeDF([])
            if "SELECT COUNT(*) AS n FROM" in q:
                return _FakeDF([{"n": len(state["wm"])}])
            if f"FROM {mod.WATERMARK_FQ}" in q:
                return _FakeDF(state["wm"])
            if f"FROM {mod.PIPELINE_CFG_FQ}" in q:
                return _FakeDF(state["edges"])
            raise AssertionError(f"Unexpected SQL: {q[:100]}")

    spark = _FakeSpark()
    plan = mig.plan_fn(spark)
    assert plan["target_exists"] is False
    assert plan["expected_edge_count"] == 6

    applied = mig.apply_fn(spark)
    assert applied["edges_seeded"] == 6
    assert mig.verify_fn(spark) == []

    state["rows"] = 10
    mig.apply_fn(spark)
    state["rows"] = 5
    errs = mig.verify_fn(spark)
    assert any("row count regressed" in e for e in errs)


def test_build_fabric_compiles_new_extract_notebook(tmp_path: Path) -> None:
    built = build_all_fabric_notebooks(ROOT, out_dir=tmp_path)
    by_name = {p.name: p for p in built}
    assert "NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV.ipynb" in by_name
    doc = json.loads(by_name["NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV.ipynb"].read_text(encoding="utf-8"))
    code_sources = ["".join(c["source"]) for c in doc["cells"] if c["cell_type"] == "code"]
    assert any(s.strip() == "%run NB_LIB_EXTRACT_RAWDATA" for s in code_sources)
    assert any("parameters" in (c.get("metadata", {}).get("tags") or []) for c in doc["cells"])
    param_src = next(
        "".join(c["source"]) for c in doc["cells"]
        if "parameters" in (c.get("metadata", {}).get("tags") or [])
    )
    assert 'src_tbl                 = "brz_poi_changes_events_ver2"' in param_src


def test_migration_20261221_01_cutover_plan_apply_verify_and_guards() -> None:
    mig_path = ROOT / "lakehouse" / "migrations" / "20261221_01_cutover_poi_changes_ver2.py"
    spec_mod = importlib.util.spec_from_file_location("mig_poi_ver2", mig_path)
    assert spec_mod and spec_mod.loader
    mod = importlib.util.module_from_spec(spec_mod)
    spec_mod.loader.exec_module(mod)

    mig = mod.build_migration(ROOT)
    assert mig.migration_id == "20261221_01_cutover_poi_changes_ver2"

    state: dict[str, Any] = {
        "target_exists": True,
        "v2_exists": True,
        "v2_cols": list(mod.REQUIRED_V2_COLS) + ["lang", "correlationId"],
        "v2_partition_cols": [],
        "v2_min_reader": 1,
        "rows": 6,
        "wm": [
            {
                "watermark_id": "wm_transform_brz_poi_changes_events",
                "src_schema": mod.SRC_BRONZE_SCHEMA,
                "src_tbl": mod.OLD_SRC_TBL,
                "watermark_column": mod.WATERMARK_COL,
                "last_src_version": 104,
                "status": "SUCCESS",
            }
        ],
        "edges": [
            {
                "pl_name": mod.FL00_PL,
                "src_schema": mod.SRC_BRONZE_SCHEMA,
                "src_tbl": mod.OLD_SRC_TBL,
                "trg_schema": "lh_vv_silver.dbo",
                "trg_tbl": "slv_poi_change_field_override",
                "is_active": 1,
                "load_mode": "DOC",
                "nb_name": mod.EXTRACT_NB,
            },
            *[
                {
                    "pl_name": pl,
                    "src_schema": "lh_vv_silver.dbo",
                    "src_tbl": "slv_poi_change_field_override",
                    "trg_schema": "lh_vv_gold.dbo",
                    "trg_tbl": tt,
                    "is_active": 1,
                    "load_mode": "RECOMPUTE",
                    "nb_name": nb,
                }
                for pl, tt, nb in mod.GOLD_EXPECTED_EDGES
            ],
        ],
    }

    wm_sql_txt = mod.build_watermark_merge_sql()
    assert "WHEN NOT MATCHED THEN INSERT" in wm_sql_txt
    assert "WHEN MATCHED" not in wm_sql_txt
    assert "trg_tbl IS NULL" in wm_sql_txt
    assert "CAST(-1 AS BIGINT)" in wm_sql_txt
    assert "<=>" in mod.build_pipeline_config_merge_sql()
    assert f"src_tbl = '{mod.OLD_SRC_TBL}'" in mod.build_delete_v1_watermark_sql()
    assert f"src_tbl = '{mod.OLD_SRC_TBL}'" in mod.build_delete_v1_edge_sql()

    class _FakeDF:
        def __init__(self, rows: list[dict[str, Any]], cnt: int | None = None, columns: list[str] | None = None):
            self._rows = rows
            self._cnt = cnt if cnt is not None else len(rows)
            self.columns = columns or []

        def collect(self) -> list[dict[str, Any]]:
            return list(self._rows)

        def count(self) -> int:
            return self._cnt

    class _FakeCatalog:
        def tableExists(self, fq: str) -> bool:
            if fq == mod.NEW_SRC_FQ:
                return state["v2_exists"]
            return fq == mod.TARGET_FQ and state["target_exists"]

    class _FakeSpark:
        catalog = _FakeCatalog()

        def table(self, fq: str) -> _FakeDF:
            if fq == mod.NEW_SRC_FQ:
                return _FakeDF([], columns=state["v2_cols"])
            assert fq == mod.TARGET_FQ
            return _FakeDF([], cnt=state["rows"])

        def sql(self, query: str) -> _FakeDF:
            q = query.strip()
            if q.startswith(f"DESCRIBE DETAIL {mod.NEW_SRC_FQ}"):
                return _FakeDF(
                    [{"partitionColumns": state["v2_partition_cols"], "minReaderVersion": state["v2_min_reader"]}]
                )
            if q.startswith(f"MERGE INTO {mod.WATERMARK_FQ}"):
                if not any(w["src_tbl"] == mod.NEW_SRC_TBL for w in state["wm"]):
                    state["wm"].append(
                        {
                            "watermark_id": mod.NEW_WATERMARK_ID,
                            "src_schema": mod.SRC_BRONZE_SCHEMA,
                            "src_tbl": mod.NEW_SRC_TBL,
                            "watermark_column": mod.WATERMARK_COL,
                            "last_src_version": -1,
                            "status": "INITIALIZED",
                        }
                    )
                return _FakeDF([])
            if q.startswith(f"MERGE INTO {mod.PIPELINE_CFG_FQ}"):
                if not any(e["pl_name"] == mod.FL00_PL and e["src_tbl"] == mod.NEW_SRC_TBL for e in state["edges"]):
                    state["edges"].append(
                        {
                            "pl_name": mod.FL00_PL,
                            "src_schema": mod.SRC_BRONZE_SCHEMA,
                            "src_tbl": mod.NEW_SRC_TBL,
                            "trg_schema": "lh_vv_silver.dbo",
                            "trg_tbl": "slv_poi_change_field_override",
                            "is_active": 1,
                            "load_mode": "DOC",
                            "nb_name": mod.EXTRACT_NB,
                        }
                    )
                return _FakeDF([])
            if q.startswith(f"DELETE FROM {mod.WATERMARK_FQ}"):
                state["wm"] = [w for w in state["wm"] if w["src_tbl"] != mod.OLD_SRC_TBL]
                return _FakeDF([])
            if q.startswith(f"DELETE FROM {mod.PIPELINE_CFG_FQ}"):
                state["edges"] = [
                    e for e in state["edges"]
                    if not (e["pl_name"] == mod.FL00_PL and e["src_tbl"] == mod.OLD_SRC_TBL)
                ]
                return _FakeDF([])
            if f"FROM {mod.WATERMARK_FQ}" in q:
                if f"src_tbl = '{mod.OLD_SRC_TBL}'" in q:
                    return _FakeDF([w for w in state["wm"] if w["src_tbl"] == mod.OLD_SRC_TBL])
                if f"src_tbl = '{mod.NEW_SRC_TBL}'" in q:
                    return _FakeDF([w for w in state["wm"] if w["src_tbl"] == mod.NEW_SRC_TBL])
                return _FakeDF([w for w in state["wm"] if w["src_tbl"] in (mod.OLD_SRC_TBL, mod.NEW_SRC_TBL)])
            if f"FROM {mod.PIPELINE_CFG_FQ}" in q:
                if "src_tbl = 'slv_poi_change_field_override'" in q:
                    return _FakeDF(
                        [
                            e for e in state["edges"]
                            if e["src_schema"] == "lh_vv_silver.dbo"
                            and e["src_tbl"] == "slv_poi_change_field_override"
                            and e["trg_schema"] == "lh_vv_gold.dbo"
                            and e["is_active"] == 1
                        ]
                    )
                return _FakeDF([e for e in state["edges"] if e["pl_name"] == mod.FL00_PL and e["trg_tbl"] == "slv_poi_change_field_override"])
            raise AssertionError(f"Unexpected SQL: {q[:120]}")

    spark = _FakeSpark()
    state["target_exists"] = False
    with pytest.raises(RuntimeError, match="does not exist"):
        mig.apply_fn(spark)
    state["target_exists"] = True

    state["v2_exists"] = False
    with pytest.raises(RuntimeError, match="does not exist"):
        mig.apply_fn(spark)
    state["v2_exists"] = True

    state["v2_min_reader"] = 2
    with pytest.raises(RuntimeError, match="minReaderVersion=2"):
        mig.apply_fn(spark)
    state["v2_min_reader"] = 1

    plan = mig.plan_fn(spark)
    assert plan["target_row_count"] == 6
    assert len(plan["existing_watermarks"]) == 1
    mig.apply_fn(spark)
    assert mig.verify_fn(spark) == []
    assert [w["src_tbl"] for w in state["wm"]] == [mod.NEW_SRC_TBL]
    fl00 = [e for e in state["edges"] if e["pl_name"] == mod.FL00_PL]
    assert len(fl00) == 1 and fl00[0]["src_tbl"] == mod.NEW_SRC_TBL and fl00[0]["is_active"] == 1

    state["wm"][0]["last_src_version"] = 4
    mig.apply_fn(spark)
    assert state["wm"][0]["last_src_version"] == 4
    assert mig.verify_fn(spark) == []

    state["rows"] = 5
    errs = mig.verify_fn(spark)
    assert any("row count regressed" in e for e in errs)
