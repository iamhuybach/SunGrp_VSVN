"""Contract checks for slv_poi_amenity after 20261210-amenity-consumer-cutover. No Spark.

Từ điển: lh_vv_silver.dbo.slv_ref_dictionary_amenities (is_category = false). Seed và tập khớp ghim cứng của
từ điển cũ đã bỏ (D-43, AD-6); test seed cũ bỏ cùng cell seed.
"""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD_DICT_RE = re.compile(r"(?<!slv_)ref_dictionary_(amenities|place_type)")
NEW_KEY = ("poi_id", "enum_group_code", "enum_code", "lang")
NEW_OUT = ("poi_id", "business_sector", "enum_group_code", "enum_code", "lang", "amenity_group", "enum_label")
# 20261211-d13-label-code-contract (§8, A-4, A-5): silver thêm category_group_code, category_group sau enum_label;
# gold đổi tên (mã trước, nhãn sau) với khoá (poi_id, amenity_group, amenity, lang).
D13_SLV_OUT = NEW_OUT + ("category_group_code", "category_group")
D13_VALUE_COLS = ("business_sector", "amenity_group", "enum_label", "category_group_code", "category_group")
D13_NULL_CHECK = ("business_sector IS NULL OR amenity_group IS NULL OR enum_label IS NULL"
                  " OR category_group_code IS NULL OR category_group IS NULL")
GLD_KEY = ("poi_id", "amenity_group", "amenity", "lang")
GLD_OUT = ("poi_id", "business_sector", "category_group", "amenity_group", "amenity", "lang",
           "category_group_label", "amenity_group_label", "amenity_label")
TECH = ["row_hash", "created_at", "updated_at", "deleted_at"]
PINNED = ("FLAG_KEYS", "OBJECT_KEYS", "FLAG_MATCH", "TYPE_MATCH", "JSON_MATCH", "resolve_condition",
          "is_legacy_form", "match_conditions", "legacy_blocks_write", "match_coverage", "partner_multi_match")


def _cells(name: str) -> list:
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))["cells"]


def _nb(name: str) -> str:
    return "".join("".join(cell["source"]) for cell in _cells(name))


def _cell(name: str, cell_id: str) -> str:
    for item in _cells(name):
        if item.get("id") == cell_id:
            return "".join(item["source"])
    raise AssertionError(cell_id)


def _between(text, start, end):
    start_at = text.index(start)
    return text[start_at:text.index(end, start_at)]


def _match_ns():
    ns: dict = {}
    exec(_between(_nb("NB_SLV_POI_AMENITY.ipynb"), "# BEGIN_AMENITY_MATCH", "# END_AMENITY_MATCH"), ns)  # noqa: S102
    return ns


def _assign(source: str, name: str):
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


def _spec_kwargs(source: str) -> dict:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "NodeSpec":
            return {kw.arg: kw.value for kw in node.keywords}
    raise AssertionError("NodeSpec")


def _init_spec(fq):
    ns: dict = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), ns)  # noqa: S102
    return next(spec for spec in ns["TABLE_SPECS"] if spec["fq"] == fq)


def test_amenity_parameter_cell_is_tagged():
    cell = next(item for item in _cells("NB_SLV_POI_AMENITY.ipynb") if item["id"] == "d1amenparam")
    assert "parameters" in cell["metadata"].get("tags", [])


def test_amenity_spec_new_key():
    build = _cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    kw = _spec_kwargs(build)
    # I-10: mọi kwarg của SPEC trừ build là literal.
    for name, value in kw.items():
        if name != "build":
            ast.literal_eval(value)
    assert ast.literal_eval(kw["trg_tbl"]) == "slv_poi_amenity"
    assert ast.literal_eval(kw["pk"]) == NEW_KEY
    assert ast.literal_eval(kw["write_mode"]) == "MERGE"
    assert ast.literal_eval(kw["inputs"]) == {
        "amenity": "slv_3p_poi_amenity", "entity": "slv_poi_entity_non_enrich",
        "dict": "slv_ref_dictionary_amenities", "svc": "slv_pn_business_services",
        "i18n": "slv_pn_business_service_i18ns",
    }
    assert ast.literal_eval(kw["required_inputs"]) == ("amenity", "entity", "dict", "svc", "i18n")
    assert ast.literal_eval(kw["block_checks"]) == (("null_value_cols", D13_NULL_CHECK),)
    assert _assign(build, "OUT_COLS") == D13_SLV_OUT
    assert _match_ns()["AMENITY_KEY"] == NEW_KEY
    assert "KEY = AMENITY_KEY" in build
    assert "value_cols_conflict" in build
    assert "countDistinct(" in build


def test_amenity_no_pinned_match_sets():
    src = _nb("NB_SLV_POI_AMENITY.ipynb")
    for name in PINNED:
        assert name not in src, name
    for token in ("amenity_raw", "amenity_en", "amenity_vi", "service_flags", "is_active", "json_type", "types[]"):
        assert token not in src, token


def test_amenity_dict_is_category_false():
    src = _nb("NB_SLV_POI_AMENITY.ipynb")
    assert not OLD_DICT_RE.search(src)
    build = _cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    values = build[build.index("def _values"):build.index("def _partner_facts")]
    assert '~F.col("is_category")' in values
    assert 'F.col("is_category")' not in values.replace('~F.col("is_category")', "")
    assert 'F.col("business_sector_code").alias("business_sector")' in values
    assert _assign(build, "DICT_COLS") == (
        "source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang", "is_category",
        "business_sector_code", "amenity_group", "enum_label", "category_group_code", "category_group")
    assert _assign(build, "GG_MAP_TYPES") == ("gg_bool", "gg_type")
    # Khớp theo (map_type, enum_map_value, business_sector); sector của POI lấy từ entity (D-69).
    assert 'on = ["map_type", "enum_map_value", "business_sector"]' in build
    assert '_values(d, GOOGLE, GG_MAP_TYPES)' in build


def test_amenity_partner_specialty_tags_group():
    match = _match_ns()
    assert match["PARTNER"] == "partner"
    assert match["PARTNER_GROUP"] == "specialty_tags"
    assert match["PARTNER_TAGS"] == "struct<facilities:struct<specialty_tags:array<string>>>"
    build = _cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    assert '_values(d, PARTNER, ("enum",), PARTNER_GROUP)' in build
    values = build[build.index("def _values"):build.index("def _partner_facts")]
    assert 'F.col("enum_group_code") == group' in values
    facts = build[build.index("def _partner_facts"):build.index("def build")]
    assert 'F.lit("enum").alias("map_type")' in facts
    assert 'F.trim("_l").alias("enum_map_value")' in facts
    # Sector NULL không còn dừng: chỉ đếm (§8).
    assert "partner_sector_null" in facts
    assert "QualityGateError" not in facts


def test_aggregate_conflicts_cases():
    agg = _match_ns()["aggregate_conflicts"]

    def row(poi, code, lang, sector="accommodation", group="general_amenities", label="Pool"):
        # 20261211-d13-label-code-contract: VALUE_COLS có thêm category_group_code, category_group (giữ cố định ở đây).
        return {"poi_id": poi, "enum_group_code": "general_amenities", "enum_code": code, "lang": lang,
                "business_sector": sector, "amenity_group": group, "enum_label": label,
                "category_group_code": "facilities", "category_group": "Facilities"}

    assert agg([]) == []
    same = [row("p1", "c1", "en"), row("p1", "c1", "en"), row("p1", "c1", "vi", label="Hồ bơi")]
    assert agg(same) == []
    clash = [row("p2", "c1", "en"), row("p2", "c1", "en", label="Swimming pool"),
             row("p1", "c1", "en"), row("p1", "c1", "en", group="other")]
    assert agg(clash) == [("p1", "general_amenities", "c1", "en"), ("p2", "general_amenities", "c1", "en")]
    # GATE-002: NULL là một giá trị (cùng countDistinct(struct(VALUE_COLS))): khác NULL / có giá trị -> xung đột.
    assert agg([row("p3", "c1", "en"), row("p3", "c1", "en", label=None)]) == [("p3", "general_amenities", "c1", "en")]
    # Cùng một bộ có NULL ở mọi dòng -> không xung đột; NULL bị null_value_cols chặn trước MERGE.
    assert agg([row("p4", "c1", "en", label=None), row("p4", "c1", "en", label=None)]) == []


def test_amenity_ddl_matches_node():
    node = _assign(_cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild"), "OUT_COLS")
    src = _cell("NB_SETUP_POI_AMENITY.ipynb", "c1setupddl")
    start = src.index("CREATE TABLE IF NOT EXISTS lh_vv_silver.dbo.slv_poi_amenity")
    ddl = src[start:src.index("TBLPROPERTIES", start)]
    names = re.findall(r"^\s+([a-z_]+)\s+", ddl, re.M)
    spec = _init_spec("lh_vv_silver.dbo.slv_poi_amenity")
    assert [c[0] for c in spec["cols"]] == list(node) + TECH
    not_null = [c[0] for c in spec["cols"] if "NOT NULL" in c[1]]
    assert not_null == list(NEW_KEY)
    # Kiểm cuối: c1setupddl của NB_SETUP_POI_AMENITY phải theo cùng danh sách cột (D-13 thêm 2 cột).
    assert names == list(node) + TECH, "NB_SETUP_POI_AMENITY c1setupddl lệch OUT_COLS / init_tables"


def test_amenity_node_contract():
    src = _nb("NB_SLV_POI_AMENITY.ipynb")
    build = _cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    assert '"map<string,string>"' in src
    assert '"array<string>"' in src
    assert "F.broadcast(" in src
    assert "business_category" not in src
    assert "explode_outer" not in src
    assert "get_json_object" not in src
    assert "types_json" in src
    assert "dropDuplicates" in src
    # gg_bool: khoá lá có giá trị chuỗi "true"; gg_type: phần tử types_json của POI google.
    assert 'F.col("_v") == "true"' in build
    assert 'F.lit("gg_bool").alias("map_type")' in build
    assert 'F.lit("gg_type").alias("map_type")' in build
    assert 'F.lower(F.trim("source_name")) == GOOGLE' in build
    # D-48: không khớp không tạo dòng; log top 50.
    assert '"left_anti"' in build
    assert ".limit(50)" in build
    assert "unmatched_by_source_sector" in build
    assert 'ctx.warn("unmatched_values"' in build
    assert 'hits.groupBy(*KEY)' in build
    assert "ConfigError(f\"slv_ref_dictionary_amenities thiếu cột" in build


def test_partner_poi_id_matches_entity():
    amenity = _nb("NB_SLV_POI_AMENITY.ipynb")
    entity = _nb("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb")
    expr = 'uuid_md5(F.col("id"), F.lit(PARTNER))'
    assert expr in amenity
    assert expr in entity


def test_partner_live_filter_matches_entity():
    amenity = _nb("NB_SLV_POI_AMENITY.ipynb")
    entity = _nb("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb")
    expr = '~F.coalesce(F.col("deleted"), F.lit(False))'
    assert expr in amenity
    assert expr in entity


def test_partner_branch_contract():
    src = _nb("NB_SLV_POI_AMENITY.ipynb")
    # D-11: specialty_tags của i18n vi, NULL thì cùng path trên svc.
    assert 'F.coalesce("_vi_tags", "_svc_tags")' in src
    assert 'locale") == "vi"' in src
    assert 'vi.join(svc, "id", "left")' in src
    assert 'labels.join(pent, "poi_id")' in src
    assert 'F.lower(F.trim("source_name")) == PARTNER' in src
    assert "get_json_object" not in src
    assert "explode_outer" not in src


def test_gold_amenity_follows_silver():
    gold = _cell("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild")
    assert "select(*OUT_COLS)" in gold
    # 20261211-d13-label-code-contract: gold đổi tên từ silver (mã trước, nhãn sau), khoá mới.
    assert _assign(gold, "OUT_COLS") == GLD_OUT
    kw = _spec_kwargs(gold)
    assert ast.literal_eval(kw["pk"]) == GLD_KEY
    assert ast.literal_eval(kw["inputs"]) == {"amenity": "slv_poi_amenity"}
    info = _nb("NB_GLD_SRV_POI_INFO.ipynb")
    assert "slv_enr_poi_destination" in info
    assert "slv_enr_poi_info_multi_lang" in info


def test_setup_amenity_ddl_and_edges():
    src = _nb("NB_SETUP_POI_AMENITY.ipynb")
    ids = [cell.get("id") for cell in _cells("NB_SETUP_POI_AMENITY.ipynb")]
    assert "c1setupseed" not in ids and "c1setupmerge" not in ids
    assert not OLD_DICT_RE.search(_cell("NB_SETUP_POI_AMENITY.ipynb", "c1setupddl"))
    assert "sgm" not in src
    assert 'p_apply = "false"' in src
    assert "BEGIN_AMENITY_SEED" not in src and "_seed_merge" not in src
    ddl_cell = _cell("NB_SETUP_POI_AMENITY.ipynb", "c1setupddl")
    assert ddl_cell.count("CREATE TABLE") == 1
    assert "CREATE TABLE IF NOT EXISTS lh_vv_silver.dbo.slv_poi_amenity" in ddl_cell
    ddl = ddl_cell[ddl_cell.index("CREATE TABLE"):ddl_cell.index("TBLPROPERTIES")]
    not_null = re.findall(r"^\s+([a-z_]+)\s+STRING NOT NULL", ddl, re.M)
    assert not_null == list(NEW_KEY)
    edges = src[src.index("# BEGIN_EDGE_PRECHECK"):src.index("with_retry(_write_edges")]
    for row in (
        "(1, 'lh_vv_silver.dbo', 'slv_3p_poi_amenity', 'lh_vv_silver.dbo', 'slv_poi_amenity', 'UPSERT')",
        "(2, 'lh_vv_silver.dbo', 'slv_poi_entity_non_enrich', 'lh_vv_silver.dbo', 'slv_poi_amenity', 'UPSERT')",
        "(3, 'lh_vv_silver.dbo', 'slv_ref_dictionary_amenities', 'lh_vv_silver.dbo', 'slv_poi_amenity', 'UPSERT')",
        "(0, 'lh_vv_silver.dbo', 'slv_poi_entity', 'lh_vv_silver.dbo', 'slv_poi_amenity', 'RETIRE')",
        "(0, 'lh_vv_silver.dbo', 'ref_dictionary_amenities', 'lh_vv_silver.dbo', 'slv_poi_amenity', 'RETIRE')",
    ):
        assert row in edges, row
    assert "(3, 'lh_vv_silver.dbo', 'ref_dictionary_amenities'" not in edges
    assert '("slv_ref_dictionary_amenities", "slv_poi_amenity")' in edges
    assert '("ref_dictionary_amenities", "slv_poi_amenity")}' in edges
    merge_at = edges.index("MERGE INTO")
    pre = edges[:merge_at]
    match_on = edges[edges.index("ON t.pl_name"):edges.index("WHEN MATCHED")]
    assert "t.src_schema = s.src_schema" in match_on and "t.trg_schema = s.trg_schema" in match_on
    for token in (
        "entity_edges_ok != 7",
        "'slv_ref_dictionary_amenities'",
        "còn cạnh active ngoài cạnh chuẩn",
        "slv_poi_amenity: còn cạnh active slv_poi_entity",
        "src_schema = 'lh_vv_silver.dbo'",
        "trg_schema = 'lh_vv_silver.dbo'",
    ):
        assert token in pre
    assert "slv_poi_amenity: chưa có cạnh slv_poi_entity_non_enrich, chạy NB_SETUP_POI_ENTITY trước" in src
    assert "'slv_3p_poi_contact'" in src
    assert "PL_VV_TRANS_SLV_TO_ENR_15M" in src
    assert "PL_VV_TRANS_SLV_TO_SLV_1H" not in src
    assert "pl_name IS NULL" in src
    assert "RECOMPUTE" in src
    assert "src_tbl IN ('slv_poi_entity', 'ref_dictionary_amenities')" in src
    assert "acquire_flow_lock" in src
    assert "finally:" in src[src.index("acquire_flow_lock"):src.index("release_flow_lock")]


def test_amenity_partner_edges_patch():
    src = _cell("NB_CREATE_DDL.ipynb", "amenpnpy")
    start = src.index("EDGES_ON = [")
    end = src.index("]", start)
    ns: dict = {}
    exec(src[start:end + 1], ns)  # noqa: S102
    assert ns["EDGES_ON"] == [
        (1, "slv_pn_business_services", "lh_vv_silver.dbo", "slv_poi_amenity", "RECOMPUTE", None, 1),
        (2, "slv_pn_business_service_i18ns", "lh_vv_silver.dbo", "slv_poi_amenity", "RECOMPUTE", None, 1),
    ]
    assert "WHEN NOT MATCHED THEN INSERT" in src
    assert "_refresh_lock()" in src
    assert "MODE" in src
    assert "PL_VV_TRANS_SLV_TO_ENR_15M" in src
    assert "DELETE FROM" not in src
    assert "DROP" not in src


def test_initial_seed_has_partner_amenity_edges():
    ns: dict = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_seed_ctrl"), ns)  # noqa: S102
    enr = [row for row in ns["PIPELINE_CONFIG_ROWS"] if row[4] == "slv_poi_amenity" and row[0] == ns["_ENR"]]
    assert [row[2] for row in enr] == [
        "slv_3p_poi_amenity",
        "slv_poi_entity_non_enrich",
        "slv_pn_business_services",
        "slv_pn_business_service_i18ns",
        "slv_ref_dictionary_amenities",
    ]
    assert all(row[7] == "RECOMPUTE" for row in enr)
    assert [row[5] for row in enr] == [1, 1, 1, 1, 1]
    # ENR không còn đọc slv_poi_amenity (cạnh 78).
    assert not [row for row in ns["PIPELINE_CONFIG_ROWS"] if row[2] == "slv_poi_amenity" and row[4] == "gld_enr_poi_info"]


def _setup_upserts(nb_name, cell_id):
    cell = _cell(nb_name, cell_id)
    rows = re.findall(r"\(\d+, 'lh_vv_silver\.dbo', '(\w+)', 'lh_vv_silver\.dbo', '(\w+)', 'UPSERT'\)", cell)
    out: dict = {}
    for src, trg in rows:
        out.setdefault(trg, set()).add(src)
    return out


def _spec_inputs(nb_name, cell_id):
    source = _cell(nb_name, cell_id)
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "SPEC" for t in node.targets):
            kw = {k.arg: ast.literal_eval(k.value) for k in node.value.keywords if k.arg in ("trg_tbl", "inputs")}
            return kw["trg_tbl"], set(kw["inputs"].values())
    raise AssertionError(cell_id)


def test_setup_edges_equal_node_inputs():
    """GATE-004 (D-10): cạnh UPSERT của notebook setup = SPEC.inputs của node, đúng từng bảng đích."""
    entity = _spec_inputs("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    amenity = _spec_inputs("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    both = _setup_upserts("NB_SETUP_POI_ENTITY.ipynb", "a1setupedges")
    assert both == {entity[0]: entity[1], amenity[0]: amenity[1]}
    assert _setup_upserts("NB_SETUP_POI_AMENITY.ipynb", "c1setupedges") == {amenity[0]: amenity[1]}
    seqs = re.findall(r"\((\d+), 'lh_vv_silver\.dbo', '\w+', 'lh_vv_silver\.dbo', '\w+', 'UPSERT'\)",
                      _cell("NB_SETUP_POI_ENTITY.ipynb", "a1setupedges"))
    assert len(seqs) == len(set(seqs))


def test_d13_value_cols_include_category_group():
    match = _match_ns()
    assert match["VALUE_COLS"] == D13_VALUE_COLS
    assert match["AMENITY_KEY"] == NEW_KEY
    build = _cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    values = build[build.index("def _values"):build.index("def _partner_facts")]
    assert '"category_group_code", "category_group")' in values
    # Gộp theo KEY: min từng cột giá trị, countDistinct trên đủ VALUE_COLS.
    for col in D13_VALUE_COLS:
        assert f'F.min("{col}").alias("{col}")' in build, col
    assert 'F.countDistinct(F.struct(*VALUE_COLS)).alias("_n")' in build
    assert 'raise QualityGateError(f"slv_poi_amenity: value_cols_conflict {conflict} khóa")' in build


def test_d13_aggregate_conflicts_category_group():
    agg = _match_ns()["aggregate_conflicts"]

    def row(poi, cg_code="facilities", cg="Facilities"):
        return {"poi_id": poi, "enum_group_code": "general_amenities", "enum_code": "pool", "lang": "en",
                "business_sector": "accommodation", "amenity_group": "General", "enum_label": "Pool",
                "category_group_code": cg_code, "category_group": cg}

    # Hai dòng chỉ khác category_group_code -> xung đột; chỉ khác category_group -> xung đột.
    assert agg([row("p1"), row("p1", cg_code="services")]) == [("p1", "general_amenities", "pool", "en")]
    assert agg([row("p2"), row("p2", cg="Tiện ích")]) == [("p2", "general_amenities", "pool", "en")]
    assert agg([row("p3"), row("p3")]) == []
    # GATE-002: NULL category_group* cạnh giá trị khác NULL -> xung đột (null-safe), không bị bỏ qua.
    assert agg([row("p4"), row("p4", cg_code=None)]) == [("p4", "general_amenities", "pool", "en")]
    assert agg([row("p5"), row("p5", cg=None)]) == [("p5", "general_amenities", "pool", "en")]
    # NULL đồng nhất trong khoá -> không xung đột ở đây; null_value_cols chặn.
    assert agg([row("p6", cg_code=None), row("p6", cg_code=None)]) == []


def test_d13_gate002_null_safe_distinct_and_block_before_write():
    """GATE-002: đếm distinct null-safe trên struct; NULL category_group* chặn bằng block_checks (QG trước MERGE)."""
    build = _cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    # Không còn countDistinct nhiều cột (bỏ bộ có NULL); mọi countDistinct trong build đi qua F.struct.
    assert re.search(r"countDistinct\((?!F\.struct\()", build) is None
    assert 'F.countDistinct(F.struct(*VALUE_COLS)).alias("_n")' in build
    assert 'F.countDistinct(F.struct(*KEY)).alias("n")' in build
    # Xung đột dừng trước khi trả DataFrame (trước QG và MERGE của run_node).
    assert build.index('out.where("_n > 1").count()') < build.index("return out.select(*OUT_COLS)")
    kw = _spec_kwargs(build)
    assert ast.literal_eval(kw["write_mode"]) == "MERGE"
    checks = dict(ast.literal_eval(kw["block_checks"]))
    for col in ("category_group_code", "category_group"):
        assert f"{col} IS NULL" in checks["null_value_cols"], col
    # Thư viện: quality_gate chạy block_checks và raise QualityGateError trước merge_target.
    lib = "\n".join("".join(c["source"]) for c in json.loads(
        (ROOT / "notebooks" / "NB_LIB_TRANSFORM_SLV_GLD.ipynb").read_text(encoding="utf-8"))["cells"])
    assert 'raise QualityGateError(f"QG chặn {spec.trg_tbl}: {json_dumps(failed)}")' in lib
    run = lib[lib.index("def run_node("):]
    assert run.index("quality_gate(spec, df, ctx)") < run.index("merge_target(trg_fq, df, spec")


def test_d13_silver_out_cols_and_null_check():
    build = _cell("NB_SLV_POI_AMENITY.ipynb", "d1amenbuild")
    assert _assign(build, "OUT_COLS") == D13_SLV_OUT
    assert ast.literal_eval(_spec_kwargs(build)["block_checks"]) == (("null_value_cols", D13_NULL_CHECK),)
    spec = _init_spec("lh_vv_silver.dbo.slv_poi_amenity")
    assert [(c[0], c[1]) for c in spec["cols"]][len(NEW_OUT):len(D13_SLV_OUT)] == [
        ("category_group_code", "STRING"), ("category_group", "STRING")]
    assert [c[0] for c in spec["cols"]] == list(D13_SLV_OUT) + TECH
    assert ast.literal_eval(_spec_kwargs(build)["pk"]) == NEW_KEY
