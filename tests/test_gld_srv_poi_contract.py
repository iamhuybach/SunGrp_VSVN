"""Contract of gld_srv hours and node specs. No Spark."""
import ast
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAPPING = ROOT / "docs" / "context" / "mapping_gld_srv_poi_info.md"
ML_MAPPING = ROOT / "docs" / "context" / "mapping_gld_srv_poi_multi_lang.md"
TECH = ("row_hash", "created_at", "updated_at", "deleted_at")
INFO_FQ = "lh_vv_gold.dbo.gld_srv_poi_info"
ML_FQ = "lh_vv_gold.dbo.gld_srv_poi_multi_lang"
# 20261211-d13-label-code-contract D-22: khoá nullable trong init_tables (khớp bảng Fabric; Delta không cho SET NOT NULL).
D22_NULLABLE = {
    "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang": ("poi_id",),
    "lh_vv_silver.dbo.slv_enr_poi_destination": ("poi_id",),
    ML_FQ: ("poi_id", "lang"),
}


def _d22_nullable(cols: list, keys: tuple) -> list:
    """DDL lịch sử (khoá NOT NULL) -> dạng init_tables sau D-22: chỉ bỏ NOT NULL ở keys; lịch sử phải đang NOT NULL."""
    out = []
    for name, dtype in cols:
        if name in keys:
            assert dtype.endswith(" NOT NULL"), name
            dtype = dtype[:-len(" NOT NULL")]
        out.append((name, dtype))
    return out
OLDPRICE_INFO = [("old_address", "STRING"), ("price_level", "INT"), ("price_min", "DECIMAL(18,2)"), ("price_max", "DECIMAL(18,2)")]
OLDPRICE_ML = [("story", "STRING"), ("local_tips", "STRING")]
ML_BASE = [
    ("poi_id", "STRING NOT NULL"), ("lang", "STRING NOT NULL"), ("poi_name", "STRING"), ("source_name", "STRING"),
    ("time_to_spend", "STRING"), ("best_time", "STRING"), ("cost", "STRING"), ("description", "STRING"),
    ("experience", "STRING"), ("row_hash", "STRING"), ("created_at", "TIMESTAMP"), ("updated_at", "TIMESTAMP"),
    ("deleted_at", "TIMESTAMP"),
]
PRICE_EDGE = (1, "slv_3p_poi_price", "lh_vv_gold.dbo", "gld_srv_poi_info", "RECOMPUTE", "NB_GLD_SRV_POI_INFO", 1)
NEW_INFO = [("rating_overall", "DECIMAL(4,2)"), ("rating_count", "INT"), ("review_count", "INT")]
NEW_EDGES = [
    (1, "slv_3p_poi_rating", "lh_vv_gold.dbo", "gld_srv_poi_info", "RECOMPUTE", "NB_GLD_SRV_POI_INFO", 1),
    (2, "slv_3p_poi_review", "lh_vv_gold.dbo", "gld_srv_poi_info", "RECOMPUTE", "NB_GLD_SRV_POI_INFO", 1),
]
PARTNER_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _nb(name):
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _cell(name, cid):
    found = [cell for cell in _nb(name)["cells"] if cell.get("id") == cid]
    assert len(found) == 1
    return "".join(found[0]["source"])


def _hours():
    env: dict = {}
    exec(_cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfohours"), env)  # noqa: S102
    return env


def _fence(text):
    match = re.search(r"```json\n(.*?)```", text, re.S)
    assert match
    return json.loads(match.group(1))


def _case(number):
    text = MAPPING.read_text(encoding="utf-8")
    block = text.split(f"#### Case {number}", 1)[1]
    if "#### Case" in block:
        block = block.split("#### Case", 1)[0]
    fences = re.findall(r"```json\n(.*?)```", block, re.S)
    before, after = json.loads(fences[0]), json.loads(fences[1])
    return json.dumps(before, ensure_ascii=False), after


def _keys(rows):
    return [list(row) for row in rows]


def _week(**overrides):
    doc = {
        key: {"status": False, "hours": [{"open_time": "8:00", "close_time": "17:00"}]}
        for key in PARTNER_DAYS
    }
    for key, value in overrides.items():
        if value is None:
            doc.pop(key, None)
        else:
            doc[key] = value
    return json.dumps(doc, ensure_ascii=False)


def _assign(source, name):
    tree = ast.parse(source)
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


def _spec(source):
    tree = ast.parse(source)
    return next(
        node.value for node in tree.body
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SPEC" for t in node.targets)
    )


def test_google_case1():
    env = _hours()
    raw, after = _case(1)
    out, err = env["google_hours"](raw)
    assert err is None
    got = json.loads(out)
    assert got == after
    assert _keys(got) == _keys(after)


def test_google_case2_all_day():
    env = _hours()
    raw, after = _case(2)
    out, err = env["google_hours"](raw)
    assert err is None
    got = json.loads(out)
    assert got == after
    assert _keys(got) == _keys(after)


def test_google_multi_period_rule9():
    text = MAPPING.read_text(encoding="utf-8")
    example = _fence(text.split("9. Nhiều", 1)[1].split("### 1.4", 1)[0])
    raw = json.dumps([
        {"open_hour": 8, "open_minute": 0, "close_hour": 12, "close_minute": 0, "day_of_week": 1},
        {"open_hour": 13, "open_minute": 0, "close_hour": 17, "close_minute": 0, "day_of_week": 1},
    ])
    out, err = _hours()["google_hours"](raw)
    assert err is None
    got = json.loads(out)
    assert got[:2] == example
    assert len(got) == 8
    assert [row["day_of_week"] for row in got] == [1, 1, 2, 3, 4, 5, 6, 7]


def test_google_null_and_empty():
    env = _hours()
    assert env["google_hours"](None) == (None, None)
    out, err = env["google_hours"]("[]")
    assert err is None
    got = json.loads(out)
    assert len(got) == 7
    assert all(row["is_closed"] and row["value"] == "Đóng cửa" for row in got)


def test_google_stop_codes():
    env = _hours()
    assert env["google_hours"]("{")[1] == "GOOGLE_INVALID_JSON"
    assert env["google_hours"]("{}")[1] == "GOOGLE_NOT_ARRAY"
    assert env["google_hours"](json.dumps([{"day_of_week": 7, "open_hour": 8, "open_minute": 0,
                                           "close_hour": 12, "close_minute": 0}]))[1] == "GOOGLE_BAD_DAY"
    assert env["google_hours"](json.dumps([{"day_of_week": 1, "open_hour": True, "open_minute": 0,
                                           "close_hour": 12, "close_minute": 0}]))[1] == "GOOGLE_BAD_TIME"
    assert env["google_hours"](json.dumps([{"day_of_week": 1, "open_hour": 8, "open_minute": 0}]))[1] == "GOOGLE_BAD_TIME"
    assert env["google_hours"](json.dumps([{"open_hour": 0.0, "open_minute": 0, "day_of_week": 0}]))[1] == "GOOGLE_BAD_TIME"


def test_partner_single_hours():
    out, err = _hours()["partner_hours"](_week())
    assert err is None
    got = json.loads(out)
    assert len(got) == 7
    assert all(row["open_time"] == "8:00" and row["close_time"] == "17:00" and not row["is_closed"] for row in got)


def test_partner_closed_forms():
    fn = _hours()["partner_hours"]
    missing, err = fn(_week(sunday=None))
    assert err is None and json.loads(missing)[6]["is_closed"]
    no_hours, err = fn(_week(monday={"status": True}))
    assert err is None and json.loads(no_hours)[0]["is_closed"]
    empty, err = fn(_week(tuesday={"status": False, "hours": []}))
    assert err is None and json.loads(empty)[1]["is_closed"]
    status_only = json.dumps({key: {"status": False} for key in PARTNER_DAYS})
    out, err = fn(status_only)
    assert err is None
    assert all(row["is_closed"] for row in json.loads(out))


def test_partner_stop_codes():
    fn = _hours()["partner_hours"]
    three = _week(monday={"hours": [{"open_time": "08:00", "close_time": "09:00"}] * 3})
    assert fn(three)[1] == "PARTNER_MULTI_HOURS"
    assert fn(_week(tuesday={"hours": None}))[1] == "PARTNER_BAD_HOURS"
    raw = json.loads(_week())
    raw["wednesday"] = None
    assert fn(json.dumps(raw))[1] == "PARTNER_BAD_DAY"
    assert fn(_week(thursday={"hours": [{"open_time": 8, "close_time": "17:00"}]}))[1] == "PARTNER_BAD_HOURS"


def test_partner_two_hours():
    fn = _hours()["partner_hours"]
    single = json.loads(fn(_week())[0])[0]
    two = _week(monday={"status": True, "hours": [{"open_time": "08:00", "close_time": "09:00"},
                                                  {"open_time": "11:00", "close_time": "22:00"}]})
    out, err = fn(two)
    assert err is None
    got = json.loads(out)
    assert [row["day_of_week"] for row in got] == [1, 1, 2, 3, 4, 5, 6, 7]
    assert [row["value"] for row in got[:2]] == ["08:00 - 09:00", "11:00 - 22:00"]
    assert all(list(row) == list(single) and row["label"] == "Thứ Hai" and not row["is_closed"]
               and not row["is_open_all_day"] for row in got[:2])
    swapped = _week(monday={"hours": [{"open_time": "11:00", "close_time": "22:00"},
                                      {"open_time": "08:00", "close_time": "09:00"}]})
    assert [row["open_time"] for row in json.loads(fn(swapped)[0])[:2]] == ["11:00", "08:00"]
    bad = _week(monday={"hours": [{"open_time": "08:00", "close_time": "09:00"},
                                  {"open_time": 11, "close_time": "22:00"}]})
    assert fn(bad) == (None, "PARTNER_BAD_HOURS")


def test_partner_hours_mapping_text():
    section = MAPPING.read_text(encoding="utf-8").split("### 1.5.", 1)[1].split("\n---\n", 1)[0]
    assert "Nhiều hơn một phần tử `hours`" not in section
    assert "Đúng hai phần tử `hours`" in section and "Hơn hai phần tử `hours`" in section
    assert "PARTNER_MULTI_HOURS" in section


def test_unknown_source_stops():
    env = _hours()
    assert env["operating_hours"]("bing", "[]") == (None, "SOURCE_NOT_GOOGLE_PARTNER")
    assert env["operating_hours"](None, "[]") == (None, "SOURCE_NOT_GOOGLE_PARTNER")


def test_node_specs():
    builds = {
        "NB_GLD_SRV_POI_MULTI_LANG.ipynb": "srvmlbuild",
        "NB_GLD_SRV_POI_INFO.ipynb": "srvinfobuild",
    }
    expected = {
        "srvmlbuild": {
            "pk": ("poi_id", "lang"),
            # 20261211-d13-label-code-contract (A-1): nhãn đọc từ điển, input bắt buộc.
            "inputs": {"multi_lang": "slv_enr_poi_info_multi_lang", "entity": "slv_poi_entity_non_enrich",
                       "i18n": "slv_pn_business_service_i18ns", "dict": "slv_ref_dictionary_amenities"},
            "required_inputs": ("multi_lang", "entity", "dict"),
        },
        "srvinfobuild": {
            "pk": ("poi_id",),
            "inputs": {"entity": "slv_poi_entity_non_enrich", "destination": "slv_enr_poi_destination",
                       "multi_lang": "slv_enr_poi_info_multi_lang", "rating": "slv_3p_poi_rating",
                       "review": "slv_3p_poi_review", "media": "slv_poi_media_info",
                       "price": "slv_3p_poi_price"},
            "required_inputs": ("entity",),
        },
    }
    for name, cid in builds.items():
        source = _cell(name, cid)
        code = "\n".join(
            line for line in source.splitlines()
            if not line.strip().startswith("#") and "GOLD_FQ" not in line and "cost_vnd" not in line
        )
        assert "lh_vv_gold" not in code
        assert "deleted" not in code
        assert source.count("live_only=False") == 3
        spec = _spec(source)
        kwargs = {kw.arg: ast.literal_eval(kw.value) for kw in spec.keywords if kw.arg != "build"}
        assert kwargs["write_mode"] == "MERGE"
        assert kwargs["pk"] == expected[cid]["pk"]
        assert kwargs["inputs"] == expected[cid]["inputs"]
        assert kwargs["required_inputs"] == expected[cid]["required_inputs"]
    multi = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    assert 'PARTNER = "partner"' in multi
    assert 'uuid_md5(F.col("business_service_id"), F.lit(PARTNER))' in multi


def test_build_columns_match_ddl():
    gold = _assign(_cell("NB_CREATE_DDL.ipynb", "srvpoipy"), "GOLD_COLS")
    oldprice = _assign(_cell("NB_CREATE_DDL.ipynb", "oldpricepy"), "TABLE_COLS")
    gold[INFO_FQ] = oldprice[INFO_FQ]
    init: dict = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    ml_spec = [
        (col[0], col[1]) for col in next(
            item["cols"] for item in init["TABLE_SPECS"] if item["fq"] == ML_FQ)
    ]
    # 20261211-d13-label-code-contract D-20: init_tables có load_origin cuối (cột chủ dòng legacy, không phải cột build).
    assert ml_spec[-1] == OWNER
    ml_spec = ml_spec[:-1]
    review = _assign(_cell("NB_CREATE_DDL.ipynb", "srvmlrevpy"), "TABLE_COLS")
    tips = oldprice[ML_FQ].index(("local_tips", "STRING"))
    # 20261211-d13-label-code-contract (A-4): srvmlrevpy là lịch sử; init_tables = srvmlrevpy + 2 nhãn sau review_summary.
    labels = [("business_sector_label", "STRING"), ("business_category_label", "STRING")]
    ml_review = oldprice[ML_FQ][:tips + 1] + [("review_summary", "STRING")] + oldprice[ML_FQ][tips + 1:]
    assert review[ML_FQ] == ml_review
    ml_review = _d22_nullable(ml_review, D22_NULLABLE[ML_FQ])  # D-22
    assert ml_spec == ml_review[:tips + 2] + labels + ml_review[tips + 2:]
    gold[ML_FQ] = ml_spec
    pairs = {
        "gld_srv_poi_multi_lang": _assign(_cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild"), "OUT_COLS"),
        "gld_srv_poi_info": _assign(_cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild"), "OUT_COLS"),
    }
    for table, cols in pairs.items():
        fq = "lh_vv_gold.dbo." + table
        expected = [name for name, _dtype in gold[fq]]
        # 20261211-d13-label-code-contract: amcutpy từng ADD COLUMN business_category_code (cutover §5.6);
        # D-13 bỏ cột đó, nên info = oldpricepy (không có cột mã).
        assert list(cols) + list(TECH) == expected
    amcut = _assign(_cell("NB_CREATE_DDL.ipynb", "amcutpy"), "ADD_COLS")
    assert amcut[INFO_FQ] == ("business_category_code", "STRING")
    init_info = [col[0] for col in next(item["cols"] for item in init["TABLE_SPECS"] if item["fq"] == INFO_FQ)]
    assert init_info == [name for name, _dtype in oldprice[INFO_FQ]] + [OWNER[0]]  # D-20


def test_review_node_spec():
    source = _cell("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild")
    code = "\n".join(line for line in source.splitlines() if not line.strip().startswith("#"))
    assert "lh_vv_gold" not in code
    assert "deleted" not in code
    assert ".cast(" not in "\n".join(line for line in source.splitlines() if not line.strip().startswith("#")).replace(
        'F.lit(None).cast("string").alias("title")', "", 1)
    assert source.count(".cast(") == 1
    assert 'F.lit(None).cast("string").alias("title")' in source
    assert 'F.col("text").alias("review_text")' in source
    spec = _spec(source)
    kwargs = {kw.arg: ast.literal_eval(kw.value) for kw in spec.keywords if kw.arg != "build"}
    assert kwargs["write_mode"] == "MERGE"
    assert kwargs["pk"] == ("review_id",)
    assert kwargs["inputs"] == {
        "review": "slv_3p_poi_review",
        "rating": "slv_3p_poi_rating",
        "poi": "slv_3p_poi",
    }
    assert kwargs["required_inputs"] == ("review", "poi")
    types = _assign(source, "SOURCE_TYPES")
    assert types["slv_3p_poi_review"] == {"rating": "decimal(4,2)"}
    assert types["slv_3p_poi_rating"] == {"rating_overall": "decimal(4,2)", "rating_count": "bigint"}


def test_review_parent_gate():
    source = _cell("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild")
    fn = next(
        ast.unparse(node) for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "gate_parent"
    )
    assert "left_semi" in fn and "left_anti" in fn
    body = next(
        ast.unparse(node) for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "build"
    )
    assert body.index("gate_parent(rv, poi, ctx)") < body.index("rv.select(")
    assert 'ctx.warn("orphan_poi_dropped"' in source


def test_review_build_columns_match_ddl():
    cols = _assign(_cell("NB_CREATE_DDL.ipynb", "poidestpy"), "TABLE_COLS")[
        "lh_vv_gold.dbo.gld_srv_poi_review"]
    out = _assign(_cell("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild"), "OUT_COLS")
    assert list(out) + list(TECH) == [name for name, _dtype in cols]


def test_review_mapping_targets():
    text = (ROOT / "docs" / "context" / "mapping_gld_srv_poi_review.md").read_text(encoding="utf-8")
    table = text.split("## 2. Field Mapping", 1)[1]
    rows = [line.split("|")[1:-1] for line in table.splitlines() if line.startswith("|")][2:]
    out = _assign(_cell("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild"), "OUT_COLS")
    assert [cells[3].strip() for cells in rows] == list(out) + ["created_at", "updated_at"]


def test_info_rating_patch():
    ids = [cell.get("id") for cell in _nb("NB_CREATE_DDL.ipynb")["cells"]]
    ids = ids[: ids.index("lgpnamepy") + 1]
    assert ids[-10:] == ["enrbrzcfgmd", "enrbrzcfgpy", "enrbrzmd", "enrbrzpy", "enrgldmd", "enrgldpy", "legacyidmd", "legacyidpy", "lgpnamemd", "lgpnamepy"]
    ids = ids[:-10]
    assert ids[-30:-22] == [
        "srvpoimd", "srvpoipy", "srvratemd", "srvratepy",
        "mediaddlmd", "mediaddlpy", "amenddlmd", "amenddlpy",
    ]
    assert ids[-22:-20] == ["plcadmd", "plcadpy"]
    assert ids[-20:-18] == ["mlexpmd", "mlexppy"]
    assert ids[-18:-16] == ["srvrevmd", "srvrevpy"]
    assert ids[-16:-12] == ["rvi18nenrmd", "rvi18nenrpy", "rvi18ngldmd", "rvi18ngldpy"]
    assert ids[-12:-10] == ["mlsrcmd", "mlsrcpy"]
    assert ids[-10:-8] == ["cmscfgmd", "cmscfgpy"]
    assert ids[-8:-6] == ["srvcovermd", "srvcoverpy"]
    assert ids[-6:-4] == ["poidestmd", "poidestpy"]
    assert ids[-4:-2] == ["enrmergemd", "enrmergepy"]
    assert ids[-2:] == ["srvactivemd", "srvactivepy"]
    patch = _cell("NB_CREATE_DDL.ipynb", "srvratepy")
    base = _assign(_cell("NB_CREATE_DDL.ipynb", "srvpoipy"), "GOLD_COLS")[INFO_FQ]
    assert _assign(patch, "INFO_NEW_COLS") == NEW_INFO
    assert _assign(patch, "INFO_COLS") == base[:-len(TECH)] + NEW_INFO + base[-len(TECH):]
    assert _assign(patch, "EDGES_ON") == NEW_EDGES
    order = ["held = True", "Dừng trước khi ghi", "ALTER TABLE", "INSERT INTO {CFG}", "Sau khi ghi", "finally:"]
    positions = [patch.index(token) for token in order]
    assert positions == sorted(positions)
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "UPDATE {CFG}", "REPLACE", "columnMapping", "<<<"):
        assert token not in code
    assert code.count("ALTER TABLE") == 1 and " AFTER " in code
    assert "LEASE_MINUTES = 90" in patch and "lock_exec_id = '{LOCK}'" in patch
    assert patch.rindex("_refresh_lock()") < patch.index("INSERT INTO {CFG}")


def test_mapping_targets_match_out_cols():
    table = MAPPING.read_text(encoding="utf-8").split("### 1.2. Field Mapping", 1)[1].split("### 1.3", 1)[0]
    rows = [line.split("|")[1:-1] for line in table.splitlines() if line.startswith("|")][2:]
    out = _assign((ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_poi_info.py").read_text(encoding="utf-8"), "OUT_COLS")
    assert [cells[3].strip() for cells in rows] == list(out) + ["created_at", "updated_at"]
    types = {cells[3].strip(): cells[1].strip() for cells in rows}
    assert types["rating_overall"] == "decimal(4,2)"
    assert types["rating_count"] == types["review_count"] == "integer"


def _entity_out_cols(source):
    parts = ("POI_COLS", "CONTACT_COLS", "ADDRESS_COLS", "CATEGORY_COLS", "ESTIMATE_COLS", "HOURS_COLS", "DETAIL_COLS")
    return tuple(col for name in parts for col in _assign(source, name))


def test_partner_without_destination_branch():
    gold = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    entity_out = _entity_out_cols(_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild"))
    assert _assign(gold, "ENTITY_OUT_COLS") == entity_out
    dest_names = _assign(gold, "DEST_COLS")[2:]
    from_entity = tuple(name for name in dest_names if name in entity_out)
    absent = tuple(name for name in dest_names if name not in entity_out)
    assert from_entity == ("full_address", "ward", "city", "lat", "lng")
    assert "street" not in dest_names
    assert "formatted_address" in absent and "ward_with_type" in absent and "city_with_type" in absent
    assert "FROM_ENTITY = tuple(name for name in DEST_COLS[2:] if name in ENTITY_OUT_COLS)" in gold
    assert 'des = des.withColumn("_has_dest", F.lit(True))' in gold
    assert 'is_partner = F.coalesce(SRC == "partner", F.lit(False))' in gold
    assert 'partner_without_dest = is_partner & F.col("_has_dest").isNull()' in gold
    assert "*from_dest" in gold
    assert 'if name in ("ward", "district", "city")' in gold
    assert 'F.coalesce(_text_or_null(name), _text_or_null(f"old_{name}"))' in gold
    assert 'F.coalesce(F.col(f"_e_' not in gold
    assert 'inputs={"entity": "slv_poi_entity_non_enrich"' in gold
    text = MAPPING.read_text(encoding="utf-8")
    handling = text.split("### 1.1. Xử lý", 1)[1].split("### 1.2", 1)[0]
    assert "MISSING" in handling and "_has_dest" in handling
    table = text.split("### 1.2. Field Mapping", 1)[1].split("### 1.3", 1)[0]
    rows = [line for line in table.splitlines() if line.startswith("|")]
    for name in from_entity:
        row = next(line for line in rows if line.rstrip().endswith(f"| {name} |"))
        assert f"slv_poi_entity_non_enrich.{name}" in row
        if name in ("ward", "city"):
            assert f"old_{name}" in row
        else:
            assert "Không coalesce" in row
    gold_absent = tuple(name for name in absent if name not in ("formatted_address", "ward_with_type", "city_with_type"))
    for name in gold_absent:
        row = next(line for line in rows if line.rstrip().endswith(f"| {name} |"))
        assert "null" in row
        assert "slv_poi_entity_non_enrich" not in row
        if name == "district":
            assert "old_district" in row


def test_info_rating_build_rules():
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    code = "\n".join(line for line in source.splitlines() if not line.strip().startswith("#"))
    assert "countDistinct" not in code and "F.count(F.lit(1))" in code
    assert "INT_MIN, INT_MAX = -2147483648, 2147483647" in code
    assert "poi_id có hơn một dòng" in code and "ngoài miền INT" in code
    assert code.count("F.when(is_google,") == 4
    assert "coalesce(F.col(\"review_count\")" not in code


def _insert_after(cols, name, new):
    out = []
    for col in cols:
        out.append(col)
        if col[0] == name:
            out.append(new)
    return out


def test_multi_lang_experience_patch():
    patch = _cell("NB_CREATE_DDL.ipynb", "mlexppy")
    new = ("experience", "STRING")
    assert _assign(patch, "NEW_COL") == new
    tables = _assign(patch, "TABLE_COLS")
    ml = "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang"
    gld = "lh_vv_gold.dbo.gld_srv_poi_multi_lang"
    landing = _assign(_cell("NB_CREATE_DDL.ipynb", "enrflagpy"), "LANDING_COLS")[ml]
    gold = _assign(_cell("NB_CREATE_DDL.ipynb", "srvpoipy"), "GOLD_COLS")[gld]
    assert tables[ml] == _insert_after(landing, "description", new)
    assert tables[gld] == _insert_after(gold, "description", new)
    assert _assign(patch, "PL") == _assign(_cell("NB_CREATE_DDL.ipynb", "plcadpy"), "RENAMES")[1][1]
    assert "LEASE_MINUTES = 90" in patch
    order = ["held = True", "Dừng trước khi ghi", "_refresh_lock()", "ALTER TABLE", "Sau khi ghi", "finally:"]
    positions = [patch.index(token) for token in order]
    assert positions == sorted(positions)
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in (
        "CREATE TABLE", "INSERT INTO {CFG}", "UPDATE {CFG}", "MERGE INTO {WM}",
        "DROP", "DELETE", "TRUNCATE", "REPLACE", "RESTORE", "columnMapping",
    ):
        assert token not in code
    assert code.count("ALTER TABLE") == 1 and " AFTER " in code
    assert "lock_exec_id = '{LOCK}'" in patch


def test_multi_lang_experience_rule():
    source = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    assert _assign(source, "ML_COLS")[-1] == "experience"
    # 20261211-d13-label-code-contract: OUT_COLS = BASE_COLS + LABEL_COLS (2 nhãn cuối).
    assert _assign(source, "BASE_COLS")[-4:] == ("experience", "story", "local_tips", "review_summary")
    assert _assign(source, "OUT_COLS")[-6:] == ("experience", "story", "local_tips", "review_summary",
                                                "business_sector_label", "business_category_label")
    rule = 'F.when(partner, F.coalesce(F.col("usps"), F.col("experience"))).otherwise(F.col("experience"))'
    assert rule in source
    assert '("business_service_id", "locale", "bio", "usps")' in source
    assert "hash_exclude" not in source


def test_multi_lang_i18n_only_branch():
    source = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    code = "\n".join(line for line in source.splitlines() if not line.strip().startswith("#"))
    assert _assign(source, "MEASURE_COLS") == ("time_to_spend", "best_time", "cost")
    assert _assign(source, "I18N_ONLY_WARN") == "multi_lang_i18n_only_rows"
    assert _assign(source, "I18N_KEY_BLANK_WARN") == "multi_lang_i18n_key_blank"
    assert "source_name" not in _assign(source, "ML_COLS")
    for line in (
        'bio = i18n.select(uuid_md5(F.col("business_service_id"), F.lit(PARTNER)).alias("_pid"),',
        'partner = F.coalesce(F.lower(F.trim(F.col("source_name"))) == PARTNER, F.lit(False))',
        'rows = (ml.select(*ML_COLS).join(ent.select("poi_id", "source_name"), "poi_id", "left")',
        '.join(bio, partner & (F.col("poi_id") == F.col("_pid")) & (F.col("lang") == F.col("_loc")), "left"))',
        'ctx.warn("multi_lang_source_name_null", rows.where(F.col("source_name").isNull()).count())',
        'description = F.when(partner, F.coalesce(F.col("bio"), F.col("description"))).otherwise(F.col("description"))',
        'p1 = (rows.withColumn("description", description).withColumn("experience", experience)',
        # 20261211-d13-label-code-contract: union rồi mới gắn nhãn (P1 và P2 cùng BASE_COLS).
        "rows = p1.unionByName(_i18n_only(ctx, ml, i18n, p1.schema))",
        '.withColumn("poi_name", poi_name).withColumn("review_summary", review_summary).select(*BASE_COLS))',
        'out = with_labels(rows.join(codes, "poi_id", "left"), sec, cat, "_sc", "_cc").persist()',
        "return out.select(*OUT_COLS)",
    ):
        assert line in source
    assert code.count("unionByName") == 1
    assert 'return F.coalesce(F.trim(F.col(name).cast("string")), F.lit("")) != ""' in source
    branch = source.split("def _i18n_only", 1)[1].split("\ndef ", 1)[0]
    for line in (
        'key_ok = _filled("business_service_id") & _filled("locale")',
        "ctx.warn(I18N_KEY_BLANK_WARN, i18n.where(~key_ok).count())",
        'ml_keys = ml.select(F.col("poi_id").alias("_pid"), F.col("lang").alias("_loc"))',
        'only = keyed.join(ml_keys, ["_pid", "_loc"], "left_anti")',
        'F.lit(PARTNER).alias("source_name"), *[F.lit(None).alias(c) for c in MEASURE_COLS],',
        'F.col("bio").alias("description"), F.col("usps").alias("experience"), *I18N_TEXT_COLS)',
        ".select(*[F.col(c).cast(types[c]).alias(c) for c in BASE_COLS]))",
        "ctx.warn(I18N_ONLY_WARN, p2.count())",
    ):
        assert line in branch
    assert 'F.col("source_name")' not in branch and "partner &" not in branch
    assert "coalesce(F.col(" not in branch and not re.search(r"\bent\b", branch)
    assert ".isin(" not in code and '"vi"' not in code


def test_multi_lang_mapping_targets():
    text = ML_MAPPING.read_text(encoding="utf-8")
    handling = text.split("### 1.1. Xử lý", 1)[1].split("### 1.2", 1)[0]
    for token in ("left_anti", "(poi_id, lang)", "'partner'", "mọi `locale`",
                  "multi_lang_i18n_only_rows", "multi_lang_i18n_key_blank", "`required_inputs`"):
        assert token in handling
    table = text.split("### 1.2. Field Mapping", 1)[1]
    rows = [line.split("|")[1:-1] for line in table.splitlines() if line.startswith("|")][2:]
    out = _assign(_cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild"), "OUT_COLS")
    assert [cells[3].strip() for cells in rows] == list(out) + ["created_at", "updated_at"]
    transform = {cells[3].strip(): cells[2] for cells in rows}
    for name in out:
        assert "P2:" in transform[name]
    for name in _assign(_cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild"), "MEASURE_COLS"):
        assert "P2: null" in transform[name]


def test_multi_lang_source_name_patch():
    patch = _cell("NB_CREATE_DDL.ipynb", "mlsrcpy")
    ml = "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang"
    new = ("source_name", "STRING")
    assert _assign(patch, "NEW_COL") == new and _assign(patch, "ML_FQ") == ml
    tables = _assign(patch, "TABLE_COLS")
    assert list(tables) == [ml]
    base = _assign(_cell("NB_CREATE_DDL.ipynb", "mlexppy"), "TABLE_COLS")[ml]
    assert tables[ml] == _insert_after(base, "experience", new)
    assert _assign(patch, "PL") == _assign(_cell("NB_CREATE_DDL.ipynb", "plcadpy"), "RENAMES")[1][1]
    assert "LEASE_MINUTES = 90" in patch and "lock_exec_id = '{LOCK}'" in patch
    order = ["held = True", "Dừng trước khi ghi", "_refresh_lock()", "ALTER TABLE", "Sau khi ghi", "finally:"]
    positions = [patch.index(token) for token in order]
    assert positions == sorted(positions)
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("CREATE TABLE", "INSERT INTO", "UPDATE {CFG}", "MERGE INTO", "DROP", "DELETE", "TRUNCATE",
                  "REPLACE", "RESTORE", "columnMapping", "lh_vv_gold"):
        assert token not in code
    assert code.count("ALTER TABLE") == 1 and " AFTER " in code
    acquire = patch.split("held = False", 1)[1].split("issues = []", 1)[0]
    assert acquire.index("held = True") < acquire.index("SELECT lock_exec_id")
    assert acquire.index("held = False") < acquire.index("raise RuntimeError")
    assert "raise failed from cleanup_exc" in patch


def test_review_text_and_title_rule():
    source = _cell("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild")
    assert "slv_enr_poi_review_multi_lang" not in source
    assert '"lang"' not in source
    assert 'F.col("text").alias("review_text")' in source
    assert 'F.lit(None).cast("string").alias("title")' in source


def test_review_source_patch_cell():
    patch = _cell("NB_CREATE_DDL.ipynb", "rvi18ngldpy")
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "REPLACE", "RESTORE", "columnMapping", "ALTER TABLE", "INSERT INTO", "SET is_active = 1"):
        assert token not in code
    assert re.search(r"(?m)^\s*_refresh_lock\(\)", patch)
    assert patch.index("Dừng trước khi ghi") < re.search(r"(?m)^\s*_refresh_lock\(\)", patch).start()
    assert _assign(patch, "EDGES_OFF") == [("slv_enr_poi_review_multi_lang", "lh_vv_gold.dbo", "gld_srv_poi_review")]
    assert _assign(patch, "EDGES_KEEP") == ("slv_3p_poi_review", "slv_3p_poi_rating")
    strange = patch.split("for (pl, src_schema, src, flag), n in rows.items():", 1)[1].split("flags =", 1)[0]
    assert "flag == 1" not in strange
    assert "cạnh lạ" in strange
    assert patch.index("if issues:") < patch.index("UPDATE {CFG}")
    acquire = patch.split("owns_lock = False", 1)[1].split("issues = []", 1)[0]
    assert acquire.index("owns_lock = True") < acquire.index("SELECT lock_exec_id")
    assert "owns_lock = False" in acquire.split("SELECT lock_exec_id", 1)[1]
    assert "raise failed from cleanup_exc" in patch
    ids = [cell.get("id") for cell in _nb("NB_CREATE_DDL.ipynb")["cells"]]
    ids = ids[: ids.index("lgpnamepy") + 1]
    assert ids[-10:] == ["enrbrzcfgmd", "enrbrzcfgpy", "enrbrzmd", "enrbrzpy", "enrgldmd", "enrgldpy", "legacyidmd", "legacyidpy", "lgpnamemd", "lgpnamepy"]
    ids = ids[:-10]
    assert ids[-16:-12] == ["rvi18nenrmd", "rvi18nenrpy", "rvi18ngldmd", "rvi18ngldpy"]
    assert ids[-12:-10] == ["mlsrcmd", "mlsrcpy"]
    assert ids[-10:-8] == ["cmscfgmd", "cmscfgpy"]
    assert ids[-8:-6] == ["srvcovermd", "srvcoverpy"]
    assert ids[-6:-4] == ["poidestmd", "poidestpy"]
    assert ids[-4:-2] == ["enrmergemd", "enrmergepy"]
    assert ids[-2:] == ["srvactivemd", "srvactivepy"]


def test_review_source_name_literal():
    source = _cell("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild")
    assert _assign(source, "SOURCE_NAME") == "google"
    assert 'F.lit(SOURCE_NAME).alias("source_name")' in source
    assert _assign(source, "OUT_COLS")[-2:] == ("author_name", "source_name")
    # D-02: đúng hai literal bảng cha (nhãn _require và input `poi`). Bảng slv_3p_poi_* khác không được thêm.
    assert source.count('slv_3p_poi"') == 2


def test_info_destination_name_passthrough():
    source = (ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_poi_info.py").read_text(encoding="utf-8")
    assert _assign(source, "DEST_COLS")[2:5] == ("destination_id", "destination_portal_id", "destination_name")
    out = _assign(source, "OUT_COLS")
    assert out[out.index("destination_id"):out.index("destination_id") + 3] == (
        "destination_id", "destination_portal_id", "destination_name",
    )
    assert "destination_name_filled" in source


def test_info_is_active_patch_cell():
    patch = _cell("NB_CREATE_DDL.ipynb", "srvactivepy")
    assert _assign(patch, "NEW_COL") == ("is_active", "BOOLEAN")
    assert _assign(patch, "ANCHOR") == "is_bookable"
    poidest = _assign(_cell("NB_CREATE_DDL.ipynb", "poidestpy"), "TABLE_COLS")[INFO_FQ]
    at = [name for name, _dtype in poidest].index("is_bookable") + 1
    assert _assign(patch, "TABLE_COLS")[INFO_FQ] == poidest[:at] + [("is_active", "BOOLEAN")] + poidest[at:]
    assert _assign(patch, "PL") == _assign(_cell("NB_CREATE_DDL.ipynb", "plcadpy"), "RENAMES")[1][1]
    order = ["held = True", "Dừng trước khi ghi", "_refresh_lock()", "ADD COLUMNS", "Sau khi ghi", "finally:"]
    assert [patch.index(token) for token in order] == sorted(patch.index(token) for token in order)
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "REPLACE", "RESTORE", "columnMapping", "INSERT", "UPDATE {CFG}", "MERGE INTO"):
        assert token not in code
    assert code.count("ALTER TABLE") == 1 and code.count("ADD COLUMNS") == 1 and " AFTER " in code
    assert "LEASE_MINUTES = 90" in patch and "lock_exec_id = '{LOCK}'" in patch
    assert "raise failed from cleanup_exc" in patch


def test_info_is_active_retains_false():
    """20261212-gld-info-is-active-retention: cờ false của bản hiện tại được giữ, không còn hằng true."""
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    out = _assign(source, "OUT_COLS")
    assert out[out.index("is_bookable") + 1] == "is_active"
    assert "_was_inactive" not in out
    assert 'F.lit(True).alias("is_active")' not in source
    assert source.count('F.when(F.col("_was_inactive").isNotNull(), F.lit(False)).otherwise(F.lit(True)).alias("is_active")') == 1
    helper = source.split("def _was_inactive(ctx):", 1)[1].split("\ndef ", 1)[0]
    code = "\n".join(line for line in helper.splitlines() if not line.strip().startswith("#"))
    assert "ctx.current_target()" in code and "ctx.input(" not in code
    # Chỉ lọc theo is_active: thêm điều kiện chủ dòng hay xoá mềm là mất cờ.
    assert code.count(".where(") == 1
    assert 'cur.where(F.col("is_active") == F.lit(False)).select("poi_id").distinct()' in code
    assert 'ctx.warn("is_active_no_prior_state", 1)' in code
    assert 'rows.join(F.broadcast(kept), "poi_id", "left")' in source
    assert 'alias("is_active_false_kept")' in source
    assert "hash_exclude" not in source
    spec = {kw.arg: kw.value for kw in _spec(source).keywords}
    assert ast.literal_eval(spec["reads_self"]) is True
    for call in re.findall(r"ctx\.input\((.*?)\)", source):
        assert "is_active" not in call
    text = (ROOT / "docs" / "context" / "mapping_gld_srv_poi_info.md").read_text(encoding="utf-8")
    table = text.split("### 1.2. Field Mapping", 1)[1].split("### 1.3", 1)[0]
    rows = [[item.strip() for item in line.strip("|").split("|")] for line in table.splitlines() if line.startswith("|")]
    row = [cells for cells in rows if cells[-1] == "is_active"]
    assert len(row) == 1
    assert row[0][0] == "" and row[0][1] == "boolean"
    assert row[0][2].startswith("false khi dòng hiện có của gld_srv_poi_info đang false; còn lại true")


def test_info_full_address_groups_no_concat_ws():
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    assert "concat_ws" not in source
    assert 'F.concat(hn, sep, st, sep, F.col("formatted_address"))' in source
    assert "F.coalesce(g1, g2, g3)" in source
    assert 'sep = F.lit(", ")' in source


def test_info_full_address_blank_skips_group():
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    assert 'F.when(F.trim(F.col(name)) != "", F.col(name))' in source
    assert "F.when(has_dest, F.coalesce(g1, g2, g3))" in source


def test_info_street_from_entity():
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    assert "street" in _assign(source, "ENT_COLS")
    assert "street" not in _assign(source, "DEST_COLS")
    assert 'F.col("street").alias("street")' in source


def test_multi_lang_cost_guard():
    source = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    assert source.index("GOLD_FQ") < source.index("def build") or "cost_vnd" in source.split("def build", 1)[1][:500]
    assert 'raise ConfigError("gld_srv_poi_multi_lang còn cost_vnd: chạy enrgldpy của NB_CREATE_DDL (runbook B5.1)")' in source


def test_no_cost_vnd_in_active_surface():
    for path in (ROOT / "notebooks").glob("NB_*.ipynb"):
        if path.name in {"NB_CREATE_DDL.ipynb", "NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.ipynb"}:
            continue
        text = path.read_text(encoding="utf-8")
        if path.name == "NB_GLD_SRV_POI_MULTI_LANG.ipynb":
            text = text.replace("cost_vnd", "")
        assert "cost_vnd" not in text, path.name
    pg = (ROOT / "sql" / "postgres" / "gld_srv_serve.pg.sql").read_text(encoding="utf-8")
    assert "RENAME COLUMN cost_vnd TO cost" in pg
    assert pg.count("cost_vnd") == 1
    java = ROOT / "services" / "data-serving-service" / "src" / "main"
    for path in java.rglob("*.java"):
        assert "cost_vnd" not in path.read_text(encoding="utf-8"), path.name


def test_old_price_story_patch_cell():
    ids = [cell.get("id") for cell in _nb("NB_CREATE_DDL.ipynb")["cells"]]
    ids = ids[: ids.index("oldpricepy") + 1]
    assert ids[-4:] == ["lgpnamemd", "lgpnamepy", "oldpricemd", "oldpricepy"]
    patch = _cell("NB_CREATE_DDL.ipynb", "oldpricepy")
    assert _assign(patch, "NEW_COLS") == {INFO_FQ: OLDPRICE_INFO, ML_FQ: OLDPRICE_ML}
    active = _assign(_cell("NB_CREATE_DDL.ipynb", "srvactivepy"), "TABLE_COLS")[INFO_FQ]
    info = _assign(patch, "TABLE_COLS")[INFO_FQ]

    def _after(cols, anchor, extra):
        out = []
        for item in cols:
            out.append(item)
            if item[0] == anchor:
                out.extend(extra)
        return out

    want = _after(active, "full_address", [("old_address", "STRING")])
    want = _after(want, "review_count", OLDPRICE_INFO[1:])
    assert info == want
    ml = _assign(patch, "TABLE_COLS")[ML_FQ]
    assert [col for col in ml if col not in OLDPRICE_ML] == ML_BASE
    assert _assign(patch, "EDGES_ON") == [PRICE_EDGE]
    assert _assign(patch, "EDGES_KEEP") == (
        "slv_poi_entity_non_enrich", "slv_enr_poi_destination", "slv_enr_poi_info_multi_lang",
        "slv_3p_poi_rating", "slv_3p_poi_review", "slv_poi_media_info",
    )
    assert len(_assign(patch, "EDGES_KEEP")) == 6
    assert _assign(patch, "PL") == _assign(_cell("NB_CREATE_DDL.ipynb", "plcadpy"), "RENAMES")[1][1]
    assert _assign(patch, "OWNER_COL") == "load_origin"
    order = ["held = True", "Dừng trước khi ghi", "ALTER TABLE", "INSERT INTO {CFG}", "Sau khi ghi", "finally:"]
    assert [patch.index(token) for token in order] == sorted(patch.index(token) for token in order)
    assert patch.index("if issues:") < patch.index("ALTER TABLE")
    calls = [match.start() for match in re.finditer(r"(?m)^\s*_refresh_lock\(\)", patch)]
    alter, insert = patch.index("ALTER TABLE"), patch.index("INSERT INTO {CFG}")
    assert len(calls) == 2 and calls[0] < alter < calls[1] < insert
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "REPLACE", "RESTORE", "columnMapping", "MERGE INTO", "CREATE TABLE", "UPDATE {CFG}"):
        assert token not in code


def test_info_old_address_rule():
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    assert _assign(source, "OLD_ADDR") == ("old_formatted_address", "old_ward_with_type", "old_city_with_type")
    out = _assign(source, "OUT_COLS")
    assert out[out.index("full_address") + 1] == "old_address"
    for line in (
        'og1 = F.concat(hn, sep, st, sep, F.col("old_formatted_address"))',
        'og2 = F.concat(hn, sep, st, sep, F.col("old_ward_with_type"), sep, F.col("old_city_with_type"))',
        "old_address = F.when(has_dest, F.coalesce(og1, og2, g3))",
    ):
        assert line in source
    for name in ("old_house_number", "old_street", "old_full_address"):
        assert name not in source
    assert source.count('F.col("_e_full_address")') == 1
    assert set(_assign(source, "OLD_ADDR")).isdisjoint(_assign(source, "DEST_COLS"))


def test_info_price_rule():
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    assert _assign(source, "PRICE_COLS") == ("poi_id", "price_level", "price_min", "price_max")
    assert _assign(source, "PRICE_TYPES") == {"price_level": "int", "price_min": "decimal(18,2)", "price_max": "decimal(18,2)"}
    out = _assign(source, "OUT_COLS")
    assert out[out.index("review_count") + 1: out.index("review_count") + 4] == ("price_level", "price_min", "price_max")
    # 20261211-d13-label-code-contract: không còn business_category_code cuối OUT_COLS (I-3).
    assert out[-2:] == ("cover_id", "cover_blob_url")
    assert 'pr = ctx.input("price")' in source
    assert "poi_id có hơn một dòng" in source
    assert '.join(price, "poi_id", "left")' in source
    assert "currency" not in source
    body = source.split("def _price", 1)[1].split("\ndef ", 1)[0]
    code = "\n".join(line for line in body.splitlines() if not line.strip().startswith("#"))
    assert "source_name" not in code


def test_multi_lang_story_local_tips_rule():
    source = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    assert _assign(source, "I18N_TEXT_COLS") == ("story", "local_tips")
    assert source.count('F.col("locale").alias("_loc"), "bio", "usps", *I18N_TEXT_COLS)') == 2
    assert '_require(i18n, I18N_TEXT_COLS, "slv_pn_business_service_i18ns")' in source
    assert '_require(i18n, ("business_service_id", "locale", "bio", "usps"), "slv_pn_business_service_i18ns")' in source
    assert 'coalesce(F.col("story")' not in source
    assert 'coalesce(F.col("local_tips")' not in source


def test_old_price_story_mapping_rows():
    text = MAPPING.read_text(encoding="utf-8")
    table = text.split("### 1.2. Field Mapping", 1)[1].split("### 1.3", 1)[0]
    assert "old_formatted_address" in table and "old_ward_with_type" in table and "old_city_with_type" in table
    for name in ("price_level", "price_min", "price_max"):
        assert f"slv_3p_poi_price.{name}" in table
    assert "integer" in table and "decimal(18,2)" in table
    handling = text.split("### 1.1. Xử lý", 1)[1].split("### 1.6", 1)[0]
    assert "slv_3p_poi_price" in handling and "price_matched" in handling
    ml = ML_MAPPING.read_text(encoding="utf-8")
    ml_table = ml.split("### 1.2. Field Mapping", 1)[1]
    assert "slv_pn_business_service_i18ns.story" in ml_table
    assert "slv_pn_business_service_i18ns.local_tips" in ml_table
    assert "không fallback" in ml_table


def test_info_dest_cols_include_portal_id():
    source = (ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_poi_info.py").read_text(encoding="utf-8")
    assert "destination_portal_id" in _assign(source, "DEST_COLS")
    assert "destination_portal_id" in _assign(source, "OUT_COLS")


def test_multi_lang_name_review_rule():
    source = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    assert _assign(source, "GOOGLE") == "google"
    assert _assign(source, "SOURCE_OTHER_WARN") == "multi_lang_source_name_other"
    assert _assign(source, "ML_COLS")[-3:] == ("poi_name", "review_summary", "experience")
    assert 'F.when(partner, F.coalesce(_text("_name"), F.col("poi_name"))).when(google, F.col("poi_name"))' in source
    assert 'review_summary = F.when(google | partner, F.col("review_summary"))' in source
    assert 'ctx.warn(SOURCE_OTHER_WARN, rows.where(F.col("source_name").isNotNull() & ~partner & ~google).count())' in source
    branch = source.split("def _i18n_only", 1)[1].split("\ndef ", 1)[0]
    assert '_text("_name").alias("poi_name")' in branch
    assert 'F.lit(None).alias("review_summary")' in branch
    assert "left_anti" in branch


def test_multi_lang_review_patch_cell():
    patch = _cell("NB_CREATE_DDL.ipynb", "srvmlrevpy")
    ml = "lh_vv_gold.dbo.gld_srv_poi_multi_lang"
    assert _assign(patch, "NEW_COLS") == {ml: [("review_summary", "STRING")]}
    old = _assign(_cell("NB_CREATE_DDL.ipynb", "oldpricepy"), "TABLE_COLS")[ml]
    tips = old.index(("local_tips", "STRING"))
    assert _assign(patch, "TABLE_COLS")[ml] == old[:tips + 1] + [("review_summary", "STRING")] + old[tips + 1:]
    assert _assign(patch, "LEASE_MINUTES") == 90
    assert _assign(patch, "OWNER_COL") == "load_origin"
    order = ["held = True", "Dừng trước khi ghi", "_refresh_lock()", "ALTER TABLE", "Sau khi ghi", "finally:"]
    assert [patch.index(token) for token in order] == sorted(patch.index(token) for token in order)
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("INSERT INTO", "MERGE INTO", "DROP", "DELETE", "TRUNCATE"):
        assert token not in code
    assert code.count("ALTER TABLE") == 1
    assert "raise failed from cleanup_exc" in patch
    acquire = patch.split("held = False", 1)[1].split("issues = []", 1)[0]
    assert acquire.index("held = True") < acquire.index("SELECT lock_exec_id")



# 20261211-d13-label-code-contract (architecture §8, §11, §12, §23).
AMENITY_FQ = "lh_vv_gold.dbo.gld_srv_poi_amenity"
D13_NODES = {
    INFO_FQ: ("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild", ("poi_id",)),
    ML_FQ: ("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild", ("poi_id", "lang")),
    AMENITY_FQ: ("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild", ("poi_id", "amenity_group", "amenity", "lang")),
}
OWNER = ("load_origin", "STRING")


def _init_tables():
    init: dict = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    return {spec["fq"]: [(c[0], c[1]) for c in spec["cols"]] for spec in init["TABLE_SPECS"]}


def _init_specs():
    source = _cell("NB_SETUP_GLD_INIT_DDL.ipynb", "gidspecs")
    block = source.split("# BEGIN_GLD_INIT_SPECS", 1)[1].split("# END_GLD_INIT_SPECS", 1)[0]
    namespace: dict = {}
    exec(block, namespace)  # noqa: S102
    return {spec["table"]: [(c[0], c[1]) for c in spec["cols"]] for spec in namespace["INIT_SPECS"]}


def _d13():
    namespace: dict = {}
    exec(_cell("NB_CREATE_DDL.ipynb", "d13constpy"), namespace)  # noqa: S102
    return namespace


def _spec_kwargs(source):
    return {kw.arg: ast.literal_eval(kw.value) for kw in _spec(source).keywords if kw.arg != "build"}


def test_d13_node_out_cols_match_ddl():
    tables = _init_tables()
    for fq, (notebook, cell_id, pk) in D13_NODES.items():
        source = _cell(notebook, cell_id)
        out = _assign(source, "OUT_COLS")
        # D-20: bảng đích = OUT_COLS + cột kỹ thuật lib + load_origin cuối (cột chủ dòng, ngoài OUT_COLS).
        assert list(out) + list(TECH) + [OWNER[0]] == [name for name, _dtype in tables[fq]], fq
        assert tables[fq][-1] == OWNER, fq
        kwargs = _spec_kwargs(source)
        assert kwargs["pk"] == pk, fq
        assert kwargs["write_mode"] == "MERGE", fq
        not_null = [name for name, dtype in tables[fq] if "NOT NULL" in dtype]
        # D-22: multi_lang để khoá nullable khớp bảng Fabric (node vẫn kiểm pk khi MERGE); bảng khác khoá NOT NULL.
        if fq in D22_NULLABLE:
            assert not_null == [] and D22_NULLABLE[fq] == tuple(pk), fq
        else:
            assert not_null == list(pk), fq
    amenity = _cell("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild")
    # Một select đổi tên (mã trước, nhãn sau) rồi select(*OUT_COLS).
    for alias in ('F.col("category_group_code").alias("category_group")',
                  'F.col("enum_group_code").alias("amenity_group")', 'F.col("enum_code").alias("amenity")',
                  'F.col("category_group").alias("category_group_label")',
                  'F.col("amenity_group").alias("amenity_group_label")',
                  'F.col("enum_label").alias("amenity_label")'):
        assert amenity.count(alias) == 1, alias
    assert ").select(*OUT_COLS)" in amenity
    assert _assign(amenity, "OLD_SCHEMA_COL") == "enum_group_code"
    assert "if table_exists(ctx.trg_fq) and OLD_SCHEMA_COL in table_columns(ctx.trg_fq):" in amenity
    ml = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    labels = ("business_sector_label", "business_category_label")
    assert _assign(ml, "LABEL_COLS") == labels
    assert _assign(ml, "OUT_COLS") == _assign(ml, "BASE_COLS") + labels
    assert "assert OUT_COLS == BASE_COLS + LABEL_COLS" in ml


def test_d13_info_has_no_business_category_code():
    col = "business_category_code"
    source = _cell("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    ent_cols = _assign(source, "ENT_COLS")
    assert col not in _assign(source, "OUT_COLS")
    # ENT_COLS[4] là mã của entity, xuất ra thành business_category (D-07).
    assert ent_cols[4] == col and ent_cols.count(col) == 1
    assert '*ENT_COLS[:4], F.col("business_category_code").alias("business_category"),' in source
    assert 'F.col("business_category_code"),' not in source
    assert _assign(source, "OLD_SCHEMA_COL") == col
    assert "if table_exists(ctx.trg_fq) and OLD_SCHEMA_COL in table_columns(ctx.trg_fq):" in source
    assert col not in [name for name, _dtype in _init_tables()[INFO_FQ]]
    assert col not in [name for name, _dtype in _init_specs()["gld_init_srv_poi_info"]]
    assert col not in [name for name, _dtype in _d13()["INFO_NEW"]]
    pg = (ROOT / "sql" / "postgres" / "gld_srv_serve.pg.sql").read_text(encoding="utf-8")
    info = re.search(r"CREATE TABLE apps\.srv_poi_info \((.*?)\n\);", pg, re.S).group(1)
    assert col not in info
    assert "ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code;" in pg


def test_d13_multi_lang_reads_dictionary():
    source = _cell("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    kwargs = _spec_kwargs(source)
    assert kwargs["inputs"]["dict"] == "slv_ref_dictionary_amenities"
    assert "dict" in kwargs["required_inputs"]
    # Từ điển: chỉ dòng live (mặc định của ctx.input), không live_only=False.
    assert 'd = ctx.input("dict")\n' in source
    assert '_require(d, LABEL_DICT_COLS, "slv_ref_dictionary_amenities")' in source
    assert ('_require(ent, ("poi_id", "source_name", "business_sector", "business_category_code"), '
            '"slv_poi_entity_non_enrich")') in source
    assert "sec, cat = label_relations(d.select(*LABEL_DICT_COLS))" in source
    assert ('codes = ent.select("poi_id", F.col("business_sector").alias("_sc"), '
            'F.col("business_category_code").alias("_cc"))') in source
    # Node không truyền legacy_col (_cat_legacy = NULL).
    assert 'with_labels(rows.join(codes, "poi_id", "left"), sec, cat, "_sc", "_cc")' in source
    assert "if table_exists(ctx.trg_fq) and LABEL_COLS[1] not in table_columns(ctx.trg_fq):" in source
    for name, value in (("SECTOR_LABEL_MISSING_WARN", "multi_lang_sector_label_missing"),
                        ("CATEGORY_LABEL_MISSING_WARN", "multi_lang_category_label_missing"),
                        ("LABEL_EN_FALLBACK_WARN", "multi_lang_label_en_fallback")):
        assert _assign(source, name) == value
        assert f"ctx.warn({name}," in source


def test_d13constpy_new_cols_equal_installers():
    d13, tables, specs = _d13(), _init_tables(), _init_specs()
    rewrite, add = d13["REWRITE"], d13["ADD"]
    assert set(rewrite) == {INFO_FQ, AMENITY_FQ, "lh_vv_gold.dbo.gld_init_srv_poi_info",
                            "lh_vv_gold.dbo.gld_init_srv_poi_amenity"}
    assert set(add) == {"lh_vv_silver.dbo.slv_poi_amenity", ML_FQ, "lh_vv_gold.dbo.gld_init_srv_poi_multi_lang"}
    new = {fq: cols for fq, (_old, cols, _fill, _key) in rewrite.items()}
    new.update({fq: d13["with_added"](old, adds) for fq, (old, adds) in add.items()})
    assert new["lh_vv_silver.dbo.slv_poi_amenity"] == d13["SLV_AM_NEW"]
    assert new[ML_FQ] == d13["ML_NEW"] and new["lh_vv_gold.dbo.gld_init_srv_poi_multi_lang"] == d13["ML_INIT_NEW"]
    for fq, cols in new.items():
        table = fq.rsplit(".", 1)[1]
        if table.startswith("gld_init_"):
            assert cols == specs[table], fq
            # D-20: init_tables gld_srv_* đã có load_origin cuối.
            # D-22: bảng gld_srv_* nguồn có thể để khoá nullable; bản gld_init_* giữ NOT NULL.
            src = "lh_vv_gold.dbo." + table.replace("gld_init_", "gld_")
            assert _d22_nullable(cols, D22_NULLABLE.get(src, ())) == tables[src], fq
            assert cols[-1] == OWNER, fq
        elif fq.startswith("lh_vv_gold."):
            assert cols == tables[fq] and cols[-1] == OWNER, fq
        else:
            assert cols == tables[fq], fq
    # Dạng cũ = installer trước D-13 (amcutpy cho amenity, srvmlrevpy cho multi_lang).
    amcut = _assign(_cell("NB_CREATE_DDL.ipynb", "amcutpy"), "TABLE_COLS")
    assert d13["AMENITY_OLD"] == amcut[AMENITY_FQ]
    assert d13["SLV_AM_OLD"] == amcut["lh_vv_silver.dbo.slv_poi_amenity"]
    ml_rev = _assign(_cell("NB_CREATE_DDL.ipynb", "srvmlrevpy"), "TABLE_COLS")[ML_FQ] + [OWNER]
    assert d13["ML_INIT_OLD"] == ml_rev  # gld_init_srv_poi_multi_lang giữ NOT NULL
    assert d13["ML_OLD"] == _d22_nullable(ml_rev, D22_NULLABLE[ML_FQ])  # D-22
    assert d13["INFO_OLD"] == _assign(_cell("NB_CREATE_DDL.ipynb", "oldpricepy"), "TABLE_COLS")[INFO_FQ][:-len(TECH)] + [
        ("business_category_code", "STRING")] + [(n, t) for n, t in d13["INFO_NEW"][-len(TECH) - 1:]]
    assert d13["OLD_COLS"] == {**{fq: v[0] for fq, v in rewrite.items()}, **{fq: v[0] for fq, v in add.items()}}
    assert d13["EDGE"] == ("PL_VV_TRANS_SLV_TO_GLD_30M", "slv_ref_dictionary_amenities", "gld_srv_poi_multi_lang")


def test_d13constpy_fill_covers_new_columns():
    d13 = _d13()
    for fq, (old, new, fill, key) in d13["REWRITE"].items():
        old_names, new_names = [n for n, _t in old], [n for n, _t in new]
        added = [n for n in new_names if n not in old_names]
        # info không thêm cột (chỉ đổi nghĩa business_category, điền từ mã); amenity thêm cột mới.
        assert all(name in fill for name in added), fq
        assert bool(added) == (fq.endswith("_amenity")), fq
        assert set(fill) <= set(new_names), fq
        assert all(src is None or src in old_names for src in fill.values()), fq
        assert set(key) <= set(new_names), fq
        select = d13["fill_select"](new, fill)
        assert len(select) == len(new)
        for (name, dtype), expr in zip(new, select, strict=True):
            src = fill.get(name, name)
            if src is None:
                assert expr == f"CAST(NULL AS {dtype.replace(' NOT NULL', '')}) AS `{name}`", (fq, name)
            else:
                assert expr == f"`{src}` AS `{name}`", (fq, name)
        # Cột khoá NOT NULL không được điền NULL.
        assert all(fill.get(n, n) is not None for n, t in new if "NOT NULL" in t), fq
    assert d13["INFO_FILL"] == {"business_category": "business_category_code"}
    assert d13["AMENITY_FILL"] == {
        "category_group": None, "amenity_group": "enum_group_code", "amenity": "enum_code",
        "category_group_label": None, "amenity_group_label": "amenity_group", "amenity_label": "enum_label"}
    assert d13["AMENITY_KEY"] == ("poi_id", "amenity_group", "amenity", "lang") and d13["INFO_KEY"] == ("poi_id",)
    for fq, (old, adds) in d13["ADD"].items():
        names = [n for n, _t in old]
        for name, _dtype, after in adds:
            assert name not in names and (after in names or after in [a[0] for a in adds]), (fq, name)


def test_d13_rollback_cell_guarded():
    ids = [cell.get("id") for cell in _nb("NB_CREATE_DDL.ipynb")["cells"]]
    # D-22: bỏ các cell d20* (ép NOT NULL, chưa chạy). Hai cell actkeep* của 20261212-gld-info-is-active-retention ở cuối.
    at = ids.index("amdictdroppy") + 1
    assert ids[at:at + 5] == ["d13md", "d13constpy", "d13py", "d13rbmd", "d13rbpy"]
    assert ids[at + 5:] == ["actkeepmd", "actkeeppy"]
    rb = _cell("NB_CREATE_DDL.ipynb", "d13rbpy")
    guard = 'if CONFIRM != "D13_ROLLBACK":\n    raise RuntimeError('
    assert '\nCONFIRM = ""\n' in rb and guard in rb
    first_sql = rb.index("spark.sql(")
    assert rb.index(guard) < first_sql
    # Mọi backup hợp lệ trước khi ghi; ghi sau _refresh, trong try/finally nhả khoá.
    assert rb.index('raise RuntimeError("Dừng trước khi ghi: "') < rb.index('spark.sql(f"UPDATE {CFG} SET is_active = 0')
    assert rb.index('spark.sql(f"UPDATE {CFG} SET is_active = 0') < rb.index('spark.sql(f"DROP TABLE IF EXISTS {fq}")')
    assert "finally:\n    _release(held)" in rb
    assert 'LOCK = "d13rb-"' in rb
    assert "VERSION AS OF" not in rb and "RESTORE" not in rb
    # GATE-001: rollback không dựa vào FILL_MARK để quyết định, không gỡ thuộc tính nào; marker mất theo DROP bảng đích.
    assert "SET TBLPROPERTIES" not in rb and "UNSET TBLPROPERTIES" not in rb
    main = rb.split("\nheld = {}\n", 1)[1]
    assert main.index("FILL_MARK") > main.index('raise RuntimeError("Dừng trước khi ghi: "')
    assert 'marked = [fq for fq in targets if fq in REWRITE and after["marks"][fq] is not None]' in rb
    d13 = _cell("NB_CREATE_DDL.ipynb", "d13py")
    assert "CONFIRM" not in d13
    assert "sau `d13py`, `amcutpy` dừng ở DRIFT; không chạy lại." in _cell("NB_CREATE_DDL.ipynb", "amcutmd")


def test_d13_new_state_requires_marker_or_reverify():
    """GATE-001: schema mới + backup chỉ NEW khi marker khớp manifest, hoặc sau khi kiểm lại count/khoá (NEW_UNMARKED)."""
    d13 = _d13()
    assert d13["FILL_MARK"] == "vv.d13.fill_verified"
    info = {"vv.bak.src_version": "7", "vv.bak.rows": "10"}
    assert d13["fill_mark"](info) == "7:10"
    assert d13["fill_mark"](None) is None and d13["fill_mark"]({"vv.bak.src_version": "7", "vv.bak.rows": None}) is None
    new_state = d13["new_state"]

    def never():
        raise AssertionError("không được đếm khi marker khớp hoặc không có backup")

    # Môi trường mới (không backup): NEW, không đếm.
    assert new_state(None, None, None, never, never) == "NEW"
    # Marker khớp: NEW dù số dòng đã đổi do node chạy sau.
    assert new_state("7:10", "7:10", 10, never, never) == "NEW"
    # Không marker (hoặc marker của backup khác): kiểm lại.
    assert new_state("7:10", None, 10, lambda: 0, never) == "NEW_EMPTY"
    assert new_state("7:10", None, 10, lambda: 10, lambda: 10) == "NEW_UNMARKED"
    assert new_state("7:10", "6:10", 10, lambda: 10, lambda: 10) == "NEW_UNMARKED"
    assert new_state("7:10", None, 10, lambda: 9, lambda: 9) == "DRIFT"
    assert new_state("7:10", None, 10, lambda: 10, lambda: 9) == "DRIFT"
    # Backup rỗng: bảng rỗng là đã điền đúng, chỉ cần marker.
    assert new_state("7:0", None, 0, lambda: 0, lambda: 0) == "NEW_UNMARKED"


def test_d13py_marks_fill_only_after_verify():
    source = _cell("NB_CREATE_DDL.ipynb", "d13py")
    rw_state = source.split("def _rw_state(", 1)[1].split("\ndef ", 1)[0]
    assert "return new_state(want, _mark(fq), " in rw_state
    assert "want = None if info is None else fill_mark(info)" in rw_state
    mark_fill = source.split("def _mark_fill(", 1)[1].split("\ndef ", 1)[0]
    check = mark_fill.index("if want is None or n != rows or nk != n:\n        raise RuntimeError(")
    assert mark_fill.index("n, nk = _count(fq), _key_distinct(fq, key)") < check
    assert check < mark_fill.index("_refresh()") < mark_fill.index(
        "spark.sql(f\"ALTER TABLE {fq} SET TBLPROPERTIES ('{FILL_MARK}' = '{want}')\")")
    # Bước 6: INSERT từ bak rồi _mark_fill; NEW_UNMARKED chỉ kiểm lại + đặt marker; trạng thái khác NEW -> dừng.
    step6 = source.split("# 6. REWRITE", 1)[1].split("# 7. Cạnh", 1)[0]
    assert 'if st in ("NEW_EMPTY", "NEW_UNMARKED"):' in step6
    assert step6.index("SELECT {', '.join(fill_select(cols, fill))} FROM {bak}") < step6.index(
        "_mark_fill(fq, key, info)")
    assert 'elif st != "NEW":\n            raise RuntimeError(' in step6
    assert '"NEW_UNMARKED": "MARK"' in source
    # Hậu kiểm: mọi bảng REWRITE có backup mang marker khớp manifest.
    post = source.split("# 8. Hậu kiểm", 1)[1]
    assert ('unmarked = [fq for fq in REWRITE if after["backups"][fq] is not None\n'
            '                and after["marks"][fq] != fill_mark(after["backups"][fq])]') in post
    assert 'if after["edge"] != "DONE" or bad or unmarked:' in post
    assert "Dừng trước khi ghi" not in post


def test_d13py_dictionary_null_safe_precheck():
    """GATE-002: cg_null_n = 0 và distinct null-safe trên struct, cả hai trước lệnh ghi đầu tiên."""
    source = _cell("NB_CREATE_DDL.ipynb", "d13py")
    assert "from pyspark.sql import functions as F" in source
    assert 'F.countDistinct(F.struct("category_group_code", "category_group"))' in source
    assert "count(DISTINCT category_group_code, category_group)" not in source
    assert 'live = spark.table(DICT_FQ).where("deleted_at IS NULL AND is_category = false")' in source
    assert 'cg_null_n = live.where("category_group_code IS NULL OR category_group IS NULL").count()' in source
    stop = source.index('raise RuntimeError("Dừng trước khi ghi: "')
    assert source.index("if cg_null_n != 0:\n            issues.append(") < stop
    assert source.index("if cg_conflict_n != 0:\n            issues.append(") < stop
    assert source.count('"cg_null_n": cg_null_n') == 2


def _write_positions(source):
    pattern = re.compile(r'spark\.sql\((?:create_sql\(|f"(?:CREATE TABLE|ALTER TABLE|DROP TABLE|INSERT INTO|UPDATE \{CFG\}))')
    return [m.start() for m in pattern.finditer(source)]


def test_d13_refresh_precedes_every_write():
    """GATE-005: mỗi lệnh ghi bảng (CTAS, manifest, marker, DROP, CREATE, INSERT, ALTER, cạnh) có _refresh() trong cùng bước."""
    for cid, n_writes in (("d13py", 8), ("d13rbpy", 4)):
        source = _cell("NB_CREATE_DDL.ipynb", cid)
        writes = _write_positions(source)
        assert len(writes) == n_writes, cid
        prev = 0
        for pos in writes:
            start = max(prev, source.rfind("\ndef ", 0, pos), source.rfind("\n    # ", 0, pos))
            assert "_refresh()" in source[start:pos], (cid, source[pos:pos + 80])
            prev = pos + 1
        refresh = source.split("def _refresh():", 1)[1].split("\ndef ", 1)[0]
        assert 'raise RuntimeError("mất khoá trước khi ghi")' in refresh
    d13 = _cell("NB_CREATE_DDL.ipynb", "d13py")
    for stmt in ("spark.sql(f\"ALTER TABLE {fq}{BAK} SET TBLPROPERTIES", "spark.sql(f\"DROP TABLE {fq}\")",
                 "spark.sql(f\"ALTER TABLE {fq} SET TBLPROPERTIES ('{FILL_MARK}'"):
        # Dòng ngay trước lệnh ghi là _refresh().
        assert d13[:d13.index(stmt)].rsplit("\n", 2)[-2].strip().startswith("_refresh()"), stmt


# 20261211-d13-label-code-contract D-20, D-22: load_origin trong init_tables; khoá nullable khớp bảng Fabric (D-22).
D20_OWNER_TABLES = ("gld_srv_poi_info", "gld_srv_poi_multi_lang", "gld_srv_poi_amenity", "gld_srv_poi_review",
                    "gld_srv_poi_media_gallery")
D20_MARK = "# [SỬA 11/12] 20261211-d13-label-code-contract D-20"
D22_MARK = "# [SỬA 11/12] 20261211-d13-label-code-contract D-22: khớp bảng Fabric (Delta không cho SET NOT NULL)"


def test_d20_init_tables_load_origin_last():
    tables = _init_tables()
    init_source = _cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables")
    marked = [line for line in init_source.splitlines() if D20_MARK in line]
    assert len(marked) == len(D20_OWNER_TABLES)
    assert all(line.strip().startswith("('load_origin', 'STRING', None),") for line in marked)
    for table in D20_OWNER_TABLES:
        cols = tables["lh_vv_gold.dbo." + table]
        assert cols[-1] == OWNER and [name for name, _dtype in cols].count(OWNER[0]) == 1, table
    # Chỉ 5 bảng gld_srv_* và gld_enr_poi_info có load_origin; silver, gld_init_*, product_offer không.
    with_owner = sorted(fq for fq, cols in tables.items() if OWNER[0] in [name for name, _dtype in cols])
    assert with_owner == sorted(
        ["lh_vv_gold.dbo." + table for table in D20_OWNER_TABLES] + ["lh_vv_gold.enr.gld_enr_poi_info"]
    )
    # Cùng tập bảng và kiểu với legacyidpy (cột chủ dòng) và lib transform (OWNER_COL).
    legacy = _cell("NB_CREATE_DDL.ipynb", "legacyidpy")
    assert _assign(legacy, "OWNER") == OWNER
    assert "OWNER_TABLES = (" + ", ".join(f'f"{{GLD}}.{table}"' for table in (
        "gld_srv_poi_info", "gld_srv_poi_multi_lang", "gld_srv_poi_review", "gld_srv_poi_amenity",
        "gld_srv_poi_media_gallery")) + ")" in legacy
    # legacyidpy chạy lại được khi cột đã có (installer mới tạo sẵn): chỉ ADD khi thiếu.
    assert "        if OWNER[0] not in names:\n            _refresh_lock()\n" in legacy
    lib = "".join(c["source"] if isinstance(c["source"], str) else "".join(c["source"])
                  for c in _nb("NB_LIB_TRANSFORM_SLV_GLD.ipynb")["cells"])
    assert 'OWNER_COL = "load_origin"' in lib
    # ensure_target không WARN / ALTER vì load_origin; merge_target truyền owner_col khi bảng có cột.
    assert "extra = sorted(set(existing) - {n.lower() for n, _ in wanted} - {OWNER_COL})" in lib
    assert "owner = OWNER_COL if OWNER_COL in table_columns(fq) else None" in lib


def test_d22_init_tables_nullable_keys_match_fabric():
    init_source = _cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables")
    tables = _init_tables()
    # Đúng 4 cột đổi, mỗi cột một dòng có dấu D-22.
    marked = [line.strip() for line in init_source.splitlines() if D22_MARK in line]
    assert sorted(marked) == sorted(f"('{col}', 'STRING', None),  {D22_MARK}"
                                    for cols in D22_NULLABLE.values() for col in cols)
    for fq, keys in D22_NULLABLE.items():
        cols = dict(tables[fq])
        assert all(cols[key] == "STRING" for key in keys), fq
        # Ba bảng này không còn cột NOT NULL nào (khớp bảng Fabric).
        assert [name for name, dtype in tables[fq] if "NOT NULL" in dtype] == [], fq
    # Bản init (NB_SETUP_GLD_INIT_DDL gidspecs) giữ NOT NULL; d13constpy tách ML_OLD/ML_NEW (nullable) và ML_INIT_*.
    init_ml = dict(_init_specs()["gld_init_srv_poi_multi_lang"])
    assert init_ml["poi_id"] == init_ml["lang"] == "STRING NOT NULL"
    d13 = _d13()
    for name in ("ML_OLD", "ML_NEW"):
        assert dict(d13[name])["poi_id"] == dict(d13[name])["lang"] == "STRING", name
    for name in ("ML_INIT_OLD", "ML_INIT_NEW"):
        assert dict(d13[name])["poi_id"] == dict(d13[name])["lang"] == "STRING NOT NULL", name
    assert _d22_nullable(d13["ML_INIT_NEW"], ("poi_id", "lang")) == d13["ML_NEW"] == tables[ML_FQ]
    # Bảng nguồn khác của gld_init_* (info, amenity...) vẫn khoá NOT NULL ở init_tables.
    assert dict(tables[INFO_FQ])["poi_id"] == "STRING NOT NULL"


def ns_specs():
    specs_src = _cell("NB_SETUP_GLD_INIT_DDL.ipynb", "gidspecs")
    block = specs_src.split("# BEGIN_GLD_INIT_SPECS", 1)[1].split("# END_GLD_INIT_SPECS", 1)[0]
    ns: dict = {}
    exec(block, ns)  # noqa: S102
    return ns["INIT_SPECS"]


def test_d22_gidplan_source_drift_ignores_source_nullable():
    from types import SimpleNamespace

    plan = _cell("NB_SETUP_GLD_INIT_DDL.ipynb", "gidplan")
    specs_src = _cell("NB_SETUP_GLD_INIT_DDL.ipynb", "gidspecs")
    env: dict = {"re": re}
    tree = ast.parse(plan)
    allow = next(n for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "SOURCE_NULLABLE_OK")
    exec(ast.get_source_segment(plan, allow), env)  # noqa: S102
    # SPARK-002: allowlist đúng hai cột khoá D-22 của gld_srv_poi_multi_lang.
    assert env["SOURCE_NULLABLE_OK"] == {("gld_srv_poi_multi_lang", "poi_id"), ("gld_srv_poi_multi_lang", "lang")}
    for source, name in ((plan, "_source_nullable_only"), (specs_src, "schema_diff")):
        node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
        exec(ast.get_source_segment(source, node), env)  # noqa: S102
    raw_only, diff = env["_source_nullable_only"], env["schema_diff"]
    ML_SRC = "gld_srv_poi_multi_lang"

    def only(item):
        return raw_only(ML_SRC, item)

    assert only("poi_id: có ('string', True), cần ('string', False)")
    assert only("lang: có ('string', True), cần ('string', False)")
    assert not only("poi_id: có ('string', False), cần ('string', True)")  # nguồn NOT NULL, spec nullable
    assert not only("poi_id: có ('int', True), cần ('string', False)")  # khác kiểu
    assert not only("poi_id: có ('string', True), cần ('string', True)")
    assert not only("thiếu poi_id") and not only("thừa x") and not only("partition: có [], cần ['lang']")
    # SPARK-002 âm tính: cột khác của multi_lang và khoá của mọi bảng nguồn init khác vẫn hiện.
    assert not only("review_summary: có ('string', True), cần ('string', False)")
    for spec in ns_specs():
        for col, typ in ((c[0], c[1]) for c in spec["cols"] if "NOT NULL" in c[1]):
            item = f"{col}: có ('{typ.replace(' NOT NULL', '').lower()}', True), cần ('{typ.replace(' NOT NULL', '').lower()}', False)"
            expect = (spec["source"], col) in env["SOURCE_NULLABLE_OK"]
            assert raw_only(spec["source"], item) is expect, (spec["source"], col)

    def fields(cols):
        return [SimpleNamespace(name=n, nullable="NOT NULL" not in t,
                                dataType=SimpleNamespace(simpleString=lambda t=t: t.replace(" NOT NULL", "").lower()))
                for n, t in cols]

    block = specs_src.split("# BEGIN_GLD_INIT_SPECS", 1)[1].split("# END_GLD_INIT_SPECS", 1)[0]
    ns: dict = {}
    exec(block, ns)  # noqa: S102
    ml = next(spec for spec in ns["INIT_SPECS"] if spec["table"] == "gld_init_srv_poi_multi_lang")
    # Nguồn gld_srv_poi_multi_lang theo init_tables (khoá nullable): schema_diff báo 2 mục, bộ lọc bỏ cả hai.
    issues = diff(ml, fields(_init_tables()[ML_FQ]), [])
    assert sorted(issues) == ["lang: có ('string', True), cần ('string', False)",
                              "poi_id: có ('string', True), cần ('string', False)"]
    assert [i for i in issues if not only(i)] == []
    # Lệch khác vẫn hiện.
    other = diff(ml, fields(_init_tables()[ML_FQ][:-1]), [])
    assert [i for i in other if not only(i)] == ["thiếu load_origin"]
    # source_drift lọc; blocked (bảng đích) vẫn dùng _diff không lọc.
    assert ('    drift[spec["table"]] = ([i for i in _diff(src, spec) if not _source_nullable_only(spec["source"], i)]\n'
            '                             if table_exists(src) else "SOURCE_ABSENT")') in plan
    assert '        issues = _diff(spec["fq"], spec)\n' in plan
    assert "            blocked.append(f\"{spec['table']}: {issues}\")" in plan
    assert plan.count("_source_nullable_only(") == 2


def test_d22_no_set_not_null_left():
    cells = _nb("NB_CREATE_DDL.ipynb")["cells"]
    ids = [cell.get("id") or "" for cell in cells]
    # Cell migration của task: id dạng d13*/d20* (không tính id UUID trùng tiền tố).
    ours = [cell_id for cell_id in ids if re.fullmatch(r"d(13|20)[a-z]*", cell_id)]
    assert ours == ["d13md", "d13constpy", "d13py", "d13rbmd", "d13rbpy"]
    for cell in cells:
        if (cell.get("id") or "") in ours:
            source = cell["source"] if isinstance(cell["source"], str) else "".join(cell["source"])
            assert "SET NOT NULL" not in source and "DROP NOT NULL" not in source, cell.get("id")


def _actkeep():
    return _cell("NB_CREATE_DDL.ipynb", "actkeeppy")


def _actkeep_pure():
    env: dict = {}
    exec(_actkeep().split("# BEGIN_ACTKEEP_PURE", 1)[1].split("# END_ACTKEEP_PURE", 1)[0], env)  # noqa: S102
    return env


def test_actkeep_old_inactive_sql_semantics():
    """20261212-gld-info-is-active-retention: cùng ưu tiên nguồn và vi_key với NB_SETUP_LEGACY_GOLD_POI."""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE pm (pr, legacy_poi_id, lang, ingestion_source, source_id, created_at, is_active)")
    db.execute("CREATE TABLE idmap (source_id, legacy_ingestion_source, poi_id, poi_id_status)")
    db.executemany("INSERT INTO idmap VALUES (?, 'g', ?, ?)", [
        ("any", "ANY", "OK"), ("null", "NULL", "OK"), ("new", "NEW", "OK"), ("old", "OLD", "OK"), ("old2", "OLD2", "OK"),
        ("vi1", "VI", "OK"), ("vi2", "VI", "OK"), ("miss", "MISS", "MISSING_EVIDENCE"), ("dev", "DEV", "OK")])
    db.executemany("INSERT INTO pm VALUES (?, ?, ?, 'g', ?, ?, ?)", [
        (1, "a1", "vi", "any", 1, 1), (1, "a2", "en", "any", 1, 0),      # một ngôn ngữ inactive là đủ
        (1, "b1", "vi", "null", 1, None),                                # NULL là active
        (1, "c1", "vi", "new", 1, 1), (2, "c2", "vi", "new", 9, 0),      # prd thắng theo poi_id mới
        (1, "d1", "vi", "old", 1, 1), (2, "d1", "vi", "old2", 9, 0),     # prd thắng theo id cũ: OLD2 không được dùng
        (1, "e1", "vi", "vi1", 1, 0), (1, "e2", "vi", "vi2", 2, 1),      # dòng vi thua bị bỏ
        (1, "f1", "vi", "miss", 1, 0),                                   # map không OK bị bỏ
        (2, "g1", "vi", "dev", 1, 0)])                                   # chỉ có ở dev
    got = dict(db.execute(_actkeep_pure()["old_inactive_sql"]("pm", "idmap")).fetchall())
    assert got == {"ANY": 1, "NULL": 0, "NEW": 0, "OLD": 0, "VI": 0, "DEV": 1}


def test_actkeep_map_fanout_guard():
    """GATE-001: một khoá nguồn có nhiều poi_id thì G3 dừng trước khi ghi; dòng trùng y hệt hoặc không OK thì không tính."""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE idmap (source_id, legacy_ingestion_source, poi_id, poi_id_status)")
    db.executemany("INSERT INTO idmap VALUES (?, ?, ?, ?)", [
        ("s1", "g", "P1", "OK"), ("s1", "g", "P1", "OK"), ("s1", "p", "P2", "OK"), ("s1", "g", "P3", "MISSING_EVIDENCE")])
    sql = _actkeep_pure()["map_fanout_sql"]("idmap")
    assert db.execute(sql).fetchone() == (0,)
    db.execute("INSERT INTO idmap VALUES ('s1', 'g', 'P4', 'OK')")
    assert db.execute(sql).fetchone() == (1,)
    db.executemany("INSERT INTO idmap VALUES (?, 'g', ?, 'OK')", [("s2", None), ("s3", "P5"), ("s3", None)])  # chỉ NULL; lẫn NULL
    assert db.execute(sql).fetchone() == (3,)
    pre = _actkeep().split("def _precheck():", 1)[1].split("\ndef ", 1)[0]
    assert 'if out["map_fanout_n"]:\n        issues.append(' in pre


def test_actkeep_merge_sql_contract():
    env = _actkeep_pure()
    apply_sql, rollback_sql = env["apply_sql"]("t1", "v1"), env["rollback_sql"]("t1", "v1")
    for sql in (apply_sql, rollback_sql):
        sets = sql.split("UPDATE SET", 1)[1]
        assert re.findall(r"t\.(\w+) =", sets) == ["is_active", "updated_at"]
        assert sql.count("WHEN") == 1 and "WHEN MATCHED AND" in sql
        assert "NOT MATCHED" not in sql and "INSERT" not in sql
    assert "t.load_origin IS NULL AND NOT (t.is_active <=> false)" in apply_sql
    assert "t.is_active <=> false AND NOT (s.old_active <=> false)" in rollback_sql


def test_actkeep_cell_guarded():
    source = _actkeep()
    ast.parse(source)
    assert _assign(source, "ACTION") == "PLAN" and _assign(source, "PINS_JSON") == ""
    assert _assign(source, "EXPECT_OLD_INACTIVE_N") is None and _assign(source, "ROLLBACK_VERSION") is None
    assert _assign(source, "SOURCES") == ("sgr_visitvn_prd_batch", "sgr_visitvn_dev")
    assert _assign(source, "PL") == "PL_VV_TRANS_SLV_TO_GLD_30M" and _assign(source, "LEASE_MINUTES") == 90
    # Tham số mặc định: dừng trước mọi câu SQL (globals không có spark nên chạm SQL là NameError).
    try:
        exec(source, {})  # noqa: S102
        raise AssertionError("cell phải dừng khi để tham số mặc định")
    except RuntimeError as exc:
        assert "PINS_JSON" in str(exc)
    code = "\n".join(line for line in source.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "RESTORE", "ALTER TABLE", "CREATE TABLE", "INSERT"):
        assert token not in code, token
    # Mọi MERGE đi qua _merge: gia hạn khoá ngay trước khi ghi, gỡ tag, tìm commit theo tag và operation.
    assert code.count("MERGE INTO") == 2
    merge = source.split("def _merge(sql, tag):", 1)[1].split("\ndef ", 1)[0]
    assert "        _refresh()\n        spark.sql(sql)\n    finally:\n        spark.conf.unset(META)" in merge
    assert "AND operation = 'MERGE'" in source.split("def _commit_of(tag):", 1)[1].split("\ndef ", 1)[0]
    apply = source.split("def _apply():", 1)[1].split("\ndef ", 1)[0]
    order = ["_precheck()", "Dừng trước khi ghi", '"updated_n": 0', "_merge(", '"stage": "commit"', "hậu kiểm APPLY lệch"]
    assert [apply.index(token) for token in order] == sorted(apply.index(token) for token in order)
    # GATE-002: hậu kiểm chỉ so trên tập khoá nhỏ; số dòng của cả commit lấy từ operationMetrics.
    assert "FULL OUTER JOIN" not in code and apply.count("BROADCAST(s)") == 2
    assert 'post["commit_updated_n"] != want' in apply
    rollback = source.split("def _rollback():", 1)[1].split("\nCACHED", 1)[0]
    order = ["ACTKEEP:APPLY:", "Dừng trước khi ghi", "if todo == 0:", "_merge(", '"stage": "commit"', "hậu kiểm ROLLBACK lệch"]
    assert [rollback.index(token) for token in order] == sorted(rollback.index(token) for token in order)
    main = source.split("\nLOCK_STATE = ", 1)[1]
    assert main.index("_plan()") < main.index("_acquire()") < main.index("_apply()") < main.index("finally:")
    assert main.rstrip().endswith("_release()")
