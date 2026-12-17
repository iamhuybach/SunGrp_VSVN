"""Contract of POI media, gallery, and serving amenity. No Spark."""
import ast
import json
import re
import sqlite3
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TECH = ("row_hash", "created_at", "updated_at", "deleted_at")
INT_COLS = {"display_order", "width_px", "height_px"}
BOOL_COLS = {"is_cover", "is_active"}
# 20261210-amenity-consumer-cutover (§5.2): khoá mới (poi_id, enum_group_code, enum_code, lang).
# [SỬA 11/12] 20261211-d13-label-code-contract (A-4): slv_poi_amenity thêm category_group_code, category_group sau enum_label.
AMENITY_COLS = [
    ("poi_id", "STRING NOT NULL", None),
    ("business_sector", "STRING", None),
    ("enum_group_code", "STRING NOT NULL", None),
    ("enum_code", "STRING NOT NULL", None),
    ("lang", "STRING NOT NULL", None),
    ("amenity_group", "STRING", None),
    ("enum_label", "STRING", None),
    ("category_group_code", "STRING", None),
    ("category_group", "STRING", None),
    ("row_hash", "STRING", None),
    ("created_at", "TIMESTAMP", None),
    ("updated_at", "TIMESTAMP", None),
    ("deleted_at", "TIMESTAMP", None),
]


def _nb(name):
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _cell(name, cid):
    found = [cell for cell in _nb(name)["cells"] if cell.get("id") == cid]
    assert len(found) == 1
    return "".join(found[0]["source"])


def _assign(source, name):
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


CUTOVER_FQ = ("lh_vv_silver.dbo.slv_poi_amenity", "lh_vv_gold.dbo.gld_srv_poi_amenity")
# 20261211-d13-label-code-contract D-20: init_tables có load_origin cuối ở bảng gld_srv_* (cột chủ dòng, ngoài OUT_COLS).
D20_OWNER = ("load_origin", "STRING")


def _amcut():
    return _exec_names(_cell("NB_CREATE_DDL.ipynb", "amcutpy"), {"PROPS", "TABLE_COLS"})


# 20261211-d13-label-code-contract: DDL hiện hành của hai bảng amenity là d13constpy (amcutpy là lịch sử).
D13_NAMES = {"lh_vv_silver.dbo.slv_poi_amenity": "SLV_AM_NEW", "lh_vv_gold.dbo.gld_srv_poi_amenity": "AMENITY_NEW"}
# Silver -> gold: mã trước, nhãn sau (NB_GLD_SRV_POI_AMENITY srvamenitybuild).
SILVER_TO_GOLD = {
    "poi_id": "poi_id", "business_sector": "business_sector", "category_group_code": "category_group",
    "enum_group_code": "amenity_group", "enum_code": "amenity", "lang": "lang", "category_group": "category_group_label",
    "amenity_group": "amenity_group_label", "enum_label": "amenity_label",
}


def _d13():
    env: dict = {}
    exec(_cell("NB_CREATE_DDL.ipynb", "d13constpy"), env)  # noqa: S102 - hằng số và hàm thuần
    return env


def _d13_cols():
    d13 = _d13()
    return {fq: list(d13[name]) for fq, name in D13_NAMES.items()}


def _exec_names(source, names):
    tree = ast.parse(source)
    env: dict = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            exec(ast.unparse(node), env)  # noqa: S102
    return env


def _spec(source):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "SPEC" for t in node.targets):
            return {kw.arg: ast.literal_eval(kw.value) for kw in node.value.keywords if kw.arg != "build"}
    raise AssertionError("SPEC")


def _build(source):
    tree = ast.parse(source)
    return next(ast.unparse(node) for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "build")


def test_node_specs():
    silver = _spec(_cell("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild"))
    gallery = _spec(_cell("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild"))
    amenity = _spec(_cell("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild"))
    assert silver["trg_tbl"] == "slv_poi_media_info"
    assert silver["inputs"] == {
        "media_3p": "slv_3p_poi_media",
        "i18n": "slv_pn_business_service_i18ns",
        "services": "slv_pn_business_services",
        "poi": "slv_3p_poi",
    }
    assert silver["pk"] == ("media_id", "poi_id")
    assert silver["required_inputs"] == ("media_3p", "i18n", "poi")
    assert silver["unique_checks"] == (("one_cover_per_poi", ("poi_id",), "is_cover"),)
    assert silver["block_checks"] == (
        ("media_required_null", "poi_id IS NULL OR source_name IS NULL OR is_cover IS NULL OR is_active IS NULL"),
    )
    assert silver["soft_delete_set"] == {"is_active": "false"}
    assert silver["write_mode"] == "MERGE"
    assert gallery["trg_tbl"] == "gld_srv_poi_media_gallery"
    assert gallery["inputs"] == {"media": "slv_poi_media_info"}
    assert gallery["pk"] == ("media_id", "poi_id")
    assert gallery["required_inputs"] == ("media",)
    # 20261213-gld-gallery-cover-image: cover của node phải có ảnh, tối đa một mỗi POI.
    assert gallery["unique_checks"] == (("one_cover_per_poi", ("poi_id",), "is_cover"),)
    assert gallery["block_checks"] == (
        ("cover_without_image", "is_cover AND coalesce(trim(blob_url), '') = ''"),
        ("cover_inactive", "is_cover AND NOT coalesce(is_active, true)"),
        ("is_cover_null", "is_cover IS NULL"),
    )
    assert gallery["warn_checks"] == (("cover_no_display_order", "is_cover AND display_order IS NULL"),)
    assert "reads_self" not in gallery
    assert gallery["soft_delete_set"] == {"is_active": "false"}
    assert gallery["write_mode"] == "MERGE"
    assert amenity["trg_tbl"] == "gld_srv_poi_amenity"
    assert amenity["inputs"] == {"amenity": "slv_poi_amenity"}
    # 20261211-d13-label-code-contract (A-4): khoá gold đổi tên theo cột mã mới.
    assert amenity["pk"] == ("poi_id", "amenity_group", "amenity", "lang")
    assert amenity["required_inputs"] == ("amenity",)
    assert "unique_checks" not in amenity and "block_checks" not in amenity and "soft_delete_set" not in amenity
    assert amenity["write_mode"] == "MERGE"


def test_build_columns_match_ddl():
    init = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    specs = {item["fq"]: item for item in init["TABLE_SPECS"]}
    media = _exec_names(_cell("NB_CREATE_DDL.ipynb", "mediaddlpy"), {"MEDIA_COLS", "TABLE_COLS"})
    # Sau D-13, DDL hiện hành của gld_srv_poi_amenity là d13constpy AMENITY_NEW (amenddlpy, amcutpy là lịch sử).
    amenity = {"TABLE_COLS": _d13_cols()}
    silver_cols = _assign(_cell("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild"), "OUT_COLS")
    gallery_cols = _assign(_cell("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild"), "OUT_COLS")
    amenity_cols = _assign(_cell("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild"), "OUT_COLS")
    pairs = (
        ("lh_vv_silver.dbo.slv_poi_media_info", silver_cols, media),
        ("lh_vv_gold.dbo.gld_srv_poi_media_gallery", gallery_cols, media),
        ("lh_vv_gold.dbo.gld_srv_poi_amenity", amenity_cols, amenity),
    )
    for fq, out_cols, env in pairs:
        owner = [D20_OWNER] if fq.startswith("lh_vv_gold.dbo.gld_srv_") else []
        ddl = [col for col in env["TABLE_COLS"][fq] if col != D20_OWNER]
        spec_cols = specs[fq]["cols"]
        assert [name for name, _dtype in ddl] == list(out_cols) + list(TECH)
        assert spec_cols == [(name, dtype, None) for name, dtype in ddl + owner]
        for name, dtype in ddl:
            if name in INT_COLS:
                assert dtype == "INT"
            if name in BOOL_COLS:
                assert dtype == "BOOLEAN"


def test_ddl_parity_create_vs_init():
    init = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    specs = {item["fq"]: item for item in init["TABLE_SPECS"]}
    for cid, names in (
        ("mediaddlpy", {"PROPS", "MEDIA_COLS", "TABLE_COLS"}),
        ("amenddlpy", {"PROPS", "AMENITY_COLS", "TABLE_COLS"}),
    ):
        source = _cell("NB_CREATE_DDL.ipynb", cid)
        tree = ast.parse(source)
        env = _exec_names(source, names)
        fn = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "_create_sql")
        exec(ast.unparse(fn), env)  # noqa: S102
        for fq, cols in env["TABLE_COLS"].items():
            if fq in CUTOVER_FQ:
                continue  # bản lịch sử; amcutpy tạo lại bảng
            if fq.startswith("lh_vv_gold.dbo.gld_srv_"):
                cols = list(cols) + [D20_OWNER]  # D-20: DDL lịch sử + load_origin (legacyidpy) = init_tables
            assert env["_create_sql"](fq, cols) == init["create_sql"](specs[fq])
    # 20261211-d13-label-code-contract: d13constpy tạo lại / thêm cột cho hai bảng amenity; amcutpy là lịch sử
    # (dạng của nó = d13constpy *_OLD).
    d13 = _d13()
    for fq, cols in _d13_cols().items():
        assert d13["create_sql"](fq, cols) == init["create_sql"](specs[fq])
    amcut = _amcut()["TABLE_COLS"]
    assert amcut["lh_vv_silver.dbo.slv_poi_amenity"] == d13["SLV_AM_OLD"]
    assert amcut["lh_vv_gold.dbo.gld_srv_poi_amenity"] == d13["AMENITY_OLD"]


def test_edges_create_vs_init():
    seed = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_seed_ctrl"), seed)  # noqa: S102
    rows = seed["PIPELINE_CONFIG_ROWS"]
    seen = []
    renames = {old: new for old, new, _lease in _assign(_cell("NB_CREATE_DDL.ipynb", "plcadpy"), "RENAMES")}
    for cid, pl in (("mediaddlpy", "PL_VV_TRANS_SLV_TO_GLD_30M"), ("amenddlpy", "PL_VV_TRANS_SLV_TO_GLD_1H")):
        source = _cell("NB_CREATE_DDL.ipynb", cid)
        hist = _assign(source, "PL")
        assert renames.get(hist, hist) == pl
        for seq, src, schema, target, mode, notebook, priority in _assign(source, "EDGES_ON"):
            match = (pl, "lh_vv_silver.dbo", src, schema, target, 1, priority, mode, None, None, notebook)
            assert match in rows
            assert seq > 0
            seen.append((pl, "lh_vv_silver.dbo", src, schema, target))
    targets = {item[4] for item in seen}
    by_target = {}
    for pl, _ss, _src, _ts, trg, *_rest in rows:
        if trg in targets:
            by_target.setdefault(trg, set()).add(pl)
    assert by_target == {
        "slv_poi_media_info": {"PL_VV_TRANS_SLV_TO_GLD_30M"},
        "gld_srv_poi_media_gallery": {"PL_VV_TRANS_SLV_TO_GLD_30M"},
        "gld_srv_poi_amenity": {"PL_VV_TRANS_SLV_TO_GLD_1H"},
    }
    assert len(seen) == len(set(seen)) == 5


def test_amenity_cutover_edges():
    init = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    spec = next(item for item in init["TABLE_SPECS"] if item["fq"] == "lh_vv_silver.dbo.slv_poi_amenity")
    assert spec["cols"] == AMENITY_COLS
    seed = {}
    exec(_cell("NB_SETUP_INITIAL_DDL.ipynb", "init_seed_ctrl"), seed)  # noqa: S102
    enr = [
        row for row in seed["PIPELINE_CONFIG_ROWS"]
        if row[4] == "slv_poi_amenity"
    ]
    assert enr == [
        ("PL_VV_TRANS_SLV_TO_ENR_15M", "lh_vv_silver.dbo", "slv_3p_poi_amenity", "lh_vv_silver.dbo", "slv_poi_amenity",
         1, 1, "RECOMPUTE", None, None, None),
        ("PL_VV_TRANS_SLV_TO_ENR_15M", "lh_vv_silver.dbo", "slv_poi_entity_non_enrich", "lh_vv_silver.dbo", "slv_poi_amenity",
         1, 1, "RECOMPUTE", None, None, None),
        ("PL_VV_TRANS_SLV_TO_ENR_15M", "lh_vv_silver.dbo", "slv_pn_business_services", "lh_vv_silver.dbo", "slv_poi_amenity",
         1, 1, "RECOMPUTE", None, None, None),
            ("PL_VV_TRANS_SLV_TO_ENR_15M", "lh_vv_silver.dbo", "slv_pn_business_service_i18ns", "lh_vv_silver.dbo", "slv_poi_amenity",
             1, 1, "RECOMPUTE", None, None, None),
            ("PL_VV_TRANS_SLV_TO_ENR_15M", "lh_vv_silver.dbo", "slv_ref_dictionary_amenities", "lh_vv_silver.dbo", "slv_poi_amenity",
             1, 1, "RECOMPUTE", None, None, None),
        ]
    for cid in ("mediaddlpy", "amenddlpy"):
        edges = _assign(_cell("NB_CREATE_DDL.ipynb", cid), "EDGES_ON")
        assert all(trg != "slv_poi_amenity" for _seq, _src, _schema, trg, _mode, _nb, _priority in edges)
    for name, cid in (
        ("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild"),
        ("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild"),
        ("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild"),
    ):
        assert _spec(_cell(name, cid))["trg_tbl"] != "slv_poi_amenity"


def test_gold_copy_one_to_one():
    # Gallery 1-1 theo dòng và cột, trừ giá trị is_cover (20261213-gld-gallery-cover-image).
    silver = _assign(_cell("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild"), "OUT_COLS")
    gallery = _assign(_cell("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild"), "OUT_COLS")
    assert gallery == silver
    amenity = _assign(_cell("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild"), "OUT_COLS")
    amenity_nb = "\n".join("".join(cell["source"]) for cell in _nb("NB_SLV_POI_AMENITY.ipynb")["cells"])
    match = re.search(r"OUT_COLS = \((.*?)\)", amenity_nb, re.S)
    assert match
    # 20261211-d13-label-code-contract: vẫn 1-1 theo dòng và cột, chỉ đổi tên (một select, mã trước nhãn sau).
    silver_out = ast.literal_eval("(" + match.group(1) + ")")
    assert set(silver_out) == set(SILVER_TO_GOLD) and len(set(SILVER_TO_GOLD.values())) == len(SILVER_TO_GOLD)
    assert set(amenity) == {SILVER_TO_GOLD[c] for c in silver_out} and len(amenity) == len(silver_out)
    gold_src = _cell("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild")
    for src, trg in SILVER_TO_GOLD.items():
        assert (f'F.col("{src}").alias("{trg}")' in gold_src) == (src != trg), src
    for name, cid in (
        ("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild"),
        ("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild"),
    ):
        body = _build(_cell(name, cid))
        for token in ("join", "where", "withColumn", *TECH):
            assert token not in body


def test_flow_lock_before_writes():
    lib = "\n".join("".join(cell["source"]) for cell in _nb("NB_LIB_TRANSFORM_SLV_GLD.ipynb")["cells"])
    assert "def refresh_flow_lock(" in lib
    run = lib.split("def run_node(", 1)[1].split("\ndef finish_node(", 1)[0]
    first = run.index("refresh_flow_lock(pl, exec_id)")
    ensure = run.index("ensure_target(")
    second = run.index("refresh_flow_lock(pl, exec_id)", first + 1)
    merge = run.index("merge_target(")
    assert first < ensure < second < merge
    orch = lib.split("def orchestrate(", 1)[1]
    assert orch.index("refresh_flow_lock(pl, exec_id)") < orch.index("advance_edges(")


def test_media_build_static():
    source = _cell("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild")
    for token in (
        "posexplode", "asc_nulls_last", 'startswith("[")', 'isin("", "null")', 'concat_ws("|",', "sha2(",
        '"google"', '"partner"',
        'Window.partitionBy("media_id", "poi_id")', 'F.col("_src_ts").desc_nulls_last()',
        'F.col("updated_at").cast("timestamp").alias("_ui")', 'F.col("updated_at").cast("timestamp").alias("_us")',
        'F.when(empty_i, F.col("_us")).otherwise(F.col("_ui"))', 'ctx.metrics["partner_media_collapsed"]',
    ):
        assert token in source
    assert "256" in source
    assert "monotonically_increasing_id" not in source
    assert "F.first(" not in source
    assert ".count()" not in source
    assert source.count(".persist()") == 1 and source.count(".unpersist()") == 1
    metrics = source.split("cached = docs.persist()", 1)[1].split("return kept.select", 1)[0]
    assert metrics.index("try:") < metrics.index("finally:") < metrics.index("cached.unpersist()")
    # partner stats, partner elem, and gate_parent orphan count
    assert source.count(".first()") == 3
    blob = next(line for line in source.splitlines() if "blob_url" in line)
    assert "trim" not in blob
    assert 'url.alias("blob_url")' in source
    assert 'ctx.mode == "DRY_RUN"' in source
    assert source.index('ctx.mode == "DRY_RUN"') < source.index("countDistinct")
    for token in ("src_updated_at", "last_updated_at", "dropDuplicates"):
        assert token not in source


def test_media_parent_gate():
    source = _cell("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild")
    fn = next(
        ast.unparse(node) for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "gate_parent"
    )
    assert "left_semi" in fn
    body = _build(source)
    assert body.index("gate_parent(media, poi, ctx)") < body.index("google_media(media)")
    assert "partner_media(i18n, services, ctx)" in body


def test_media_collapse_before_cover():
    source = _cell("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild")
    fn = next(ast.unparse(n) for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "collapse")
    tail = fn.split("orderBy(", 1)[1]
    order = ["_src_ts", "display_order", "_pos", "blob_url", "photo_api_uri", "width_px", "height_px",
             "photographer", "source_name"]
    positions = [tail.index(f"'{name}'") for name in order]
    assert positions == sorted(positions)
    assert "row_number()" in fn and "== 1" in fn and "'_src_ts'" in fn.split(".drop(", 1)[1]
    body = _build(source)
    assert body.index("collapse(") < body.index("with_cover(")
    assert "'updated_at'" in body


def test_lakehouse_media_dimensions_dropped_ssot():
    slv_py = (ROOT / "lakehouse" / "nodes" / "silver" / "slv_poi_media_info.py").read_text(encoding="utf-8")
    gld_py = (ROOT / "lakehouse" / "nodes" / "gold" / "gld_srv_poi_media_gallery.py").read_text(encoding="utf-8")
    for text in (slv_py, gld_py):
        assert "width_px" not in text
        assert "height_px" not in text
    assert _assign(slv_py, "OUT_COLS") == _assign(gld_py, "OUT_COLS")
    fn = next(ast.unparse(n) for n in ast.parse(slv_py).body if isinstance(n, ast.FunctionDef) and n.name == "collapse")
    tail = fn.split("orderBy(", 1)[1]
    order = ["_src_ts", "display_order", "_pos", "blob_url", "photo_api_uri", "photographer", "source_name"]
    positions = [tail.index(f"'{name}'") for name in order]
    assert positions == sorted(positions)
    for yaml_path in (
        ROOT / "catalog" / "tables" / "silver" / "slv_poi_media_info.yaml",
        ROOT / "catalog" / "tables" / "gold" / "gld_srv_poi_media_gallery.yaml",
    ):
        spec = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        spark_cols = [c["name"] for c in spec["columns"]]
        assert "width_px" not in spark_cols and "height_px" not in spark_cols, yaml_path.name


def test_media_key_mapping_text():
    text = (ROOT / "docs" / "context" / "mapping_poi_media_info.md").read_text(encoding="utf-8")
    s11 = text.split("## 1.1.", 1)[1].split("## 1.2.", 1)[0]
    s2 = text.split("# 2.", 1)[1]
    assert "là `media_id`." not in s11 and "Khóa MERGE `media_id`." not in s2
    assert "(`media_id`, `poi_id`)" in s11 and "(`media_id`, `poi_id`)" in s2
    assert "`updated_at` nguồn lớn nhất" in s11 and "src_updated_at" in s11
    assert "(`media_id`, `poi_id`)" in _cell("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediamd")


def test_setup_patch_guards():
    order = ["held = True", "Dừng trước khi ghi", "CREATE TABLE IF NOT EXISTS", "INSERT INTO {CFG}", "Sau khi ghi", "finally:"]
    for cid in ("mediaddlpy", "amenddlpy"):
        patch = _cell("NB_CREATE_DDL.ipynb", cid)
        positions = [patch.index(token) for token in order]
        assert positions == sorted(positions)
        assert "LEASE_MINUTES = 90" in patch
        code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
        for token in ("DROP", "DELETE", "TRUNCATE", "UPDATE {CFG}", "ALTER TABLE"):
            assert token not in code


def test_mapping_targets_match_out_cols():
    text = (ROOT / "docs" / "context" / "mapping_poi_media_info.md").read_text(encoding="utf-8")
    section = text.split("## 1.2. Field Mapping", 1)[1].split("# 2.", 1)[0]
    targets = []
    for line in section.splitlines():
        if not line.startswith("|") or line.startswith("| source") or line.startswith("|---"):
            continue
        target = line.strip().strip("|").split("|")[-1].strip()
        if target and target != "target field":
            targets.append(target)
    out_cols = _assign((ROOT / "lakehouse" / "nodes" / "silver" / "slv_poi_media_info.py").read_text(encoding="utf-8"), "OUT_COLS")
    assert tuple(name for name in targets if name not in {"created_at", "updated_at"}) == out_cols


# ---- 20261213-gld-gallery-cover-image: quy tắc cover của node gallery, chạy đúng COVER_SQL trong sqlite. ----
def _cover_sql():
    return _exec_names(_cell("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild"), {"HAS_IMAGE", "ELIGIBLE", "COVER_SQL"})["COVER_SQL"]


def _node_covers(rows):
    """rows: (media_id, poi_id, blob_url, display_order, is_cover của silver[, is_active]). Trả {(poi_id, media_id): is_cover mới}."""
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE m (media_id TEXT, poi_id TEXT, blob_url TEXT, display_order INT, is_cover INT, is_active INT)")
    con.executemany("INSERT INTO m VALUES (?, ?, ?, ?, ?, ?)", [row if len(row) == 6 else (*row, 1) for row in rows])
    out = {(poi, media): flag for poi, media, flag in con.execute(f"SELECT poi_id, media_id, ({_cover_sql()}) FROM m")}
    con.close()
    assert len(out) == len(rows) and set(out.values()) <= {0, 1}
    return out


def _cover_of(rows, poi="p"):
    won = [media for (p, media), flag in _node_covers(rows).items() if p == poi and flag]
    assert len(won) <= 1
    return won[0] if won else None


def test_gallery_cover_rule_semantics():
    # Cover của silver có ảnh thì giữ.
    assert _cover_of([("a", "p", "u1", 1, 1), ("b", "p", "u2", 2, 0)]) == "a"
    # Cover của silver không có ảnh: NULL, rỗng, khoảng trắng. Lấy ảnh kế theo display_order, không theo media_id.
    for blank in (None, "", "  "):
        assert _cover_of([("a", "p", blank, 1, 1), ("b", "p", "u3", 3, 0), ("c", "p", "u2", 2, 0)]) == "c"
        assert _cover_of([("a", "p", blank, 1, 1), ("b", "p", blank, 2, 0)]) is None
    # Hoà display_order: cover của silver thắng, rồi media_id.
    assert _cover_of([("a", "p", "u1", 1, 0), ("b", "p", "u2", 1, 1)]) == "b"
    assert _cover_of([("x", "p", None, 0, 1), ("b", "p", "u2", 1, 0), ("a", "p", "u1", 1, 0)]) == "a"
    # display_order NULL xếp cuối, nhưng vẫn là cover khi là ảnh duy nhất.
    assert _cover_of([("x", "p", None, 0, 1), ("a", "p", "u1", None, 0), ("b", "p", "u2", 9, 0)]) == "b"
    assert _cover_of([("x", "p", None, 0, 1), ("a", "p", "u1", None, 0)]) == "a"
    # Dòng is_active = false không làm cover, kể cả khi là cover của silver; NULL coi là còn hiệu lực (SPARK-001).
    assert _cover_of([("a", "p", "u1", 1, 1, 0), ("b", "p", "u2", 2, 0, 1)]) == "b"
    assert _cover_of([("a", "p", "u1", 1, 1, 0)]) is None
    assert _cover_of([("a", "p", "u1", 1, 1, None), ("b", "p", "u2", 2, 0, 1)]) == "a"
    # Hai POI độc lập.
    two = [("a", "p", None, 1, 1), ("b", "p", "u", 2, 0), ("a", "q", "u", 1, 1), ("b", "q", "u", 2, 0)]
    assert _cover_of(two, "p") == "b" and _cover_of(two, "q") == "a"


def _api_pick(node_rows, legacy_rows):
    """Cover API chọn: display_order tăng, NULL cuối, rồi media_id. legacy_rows: (media_id, blob_url) đang là cover."""
    flags = _node_covers(node_rows) if node_rows else {}
    covers = [(order, media, blob) for media, poi, blob, order, _old in node_rows if flags[(poi, media)]]
    covers += [(None, media, blob) for media, blob in legacy_rows]
    covers.sort(key=lambda r: (r[0] is None, r[0] or 0, r[1]))
    return (covers[0][1], bool((covers[0][2] or "").strip())) if covers else None


def test_gallery_api_pick_with_legacy_rows():
    node_img, node_blank = [("n", "p", "u", 1, 1)], [("n", "p", None, 1, 1)]
    node_no_order = [("n", "p", "u", None, 1)]
    # Node có ảnh và display_order: luôn chọn node.
    for legacy in ([], [("a", "lu")], [("a", None)]):
        assert _api_pick(node_img, legacy) == ("n", True)
    # Node có ảnh, display_order NULL: node hoặc legacy theo media_id, đều có ảnh.
    assert _api_pick(node_no_order, [("a", "lu")]) == ("a", True)
    assert _api_pick(node_no_order, [("z", "lu")]) == ("n", True)
    assert _api_pick(node_no_order, []) == ("n", True)
    # R-1 (giới hạn đã biết): cover legacy không có ảnh, media_id nhỏ hơn, node không có display_order.
    assert _api_pick(node_no_order, [("a", None)]) == ("a", False)
    assert _api_pick(node_no_order, [("z", None)]) == ("n", True)
    # Lỗi gốc: node không có ảnh thì legacy được chọn.
    assert _api_pick(node_blank, [("a", "lu")]) == ("a", True)
    assert _api_pick(node_blank, [("a", None)]) == ("a", False)   # R-2
    assert _api_pick(node_blank, []) is None


def test_gallery_build_changes_only_is_cover():
    source = _cell("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild")
    body = _build(source)
    assert "F.expr(COVER_SQL).alias(c) if c == 'is_cover' else F.col(c) for c in OUT_COLS" in body
    assert body.count("COVER_SQL") == 1 and body.count("ctx.input(") == 1
    code = "\n".join(line.split("#", 1)[0] for line in source.splitlines())
    for token in ("current_target", "reads_self", "spark.sql", ".join(", ".where(", "load_origin", "LEGACY_INIT"):
        assert token not in code, token
    env = _exec_names(source, {"HAS_IMAGE", "ELIGIBLE", "COVER_SQL"})
    operand = "coalesce(trim(blob_url), '')"
    assert env["HAS_IMAGE"] == f"{operand} <> ''"
    assert env["ELIGIBLE"] == f"coalesce(is_active, true) AND {env['HAS_IMAGE']}" and env["COVER_SQL"].count(env["ELIGIBLE"]) == 2
    assert operand in dict(_spec(source)["block_checks"])["cover_without_image"]


def test_gallery_cover_docs():
    text = (ROOT / "docs" / "context" / "mapping_poi_media_info.md").read_text(encoding="utf-8").split("# 2.", 1)[1]
    for token in ("COVER_SQL", "blob_url", "LEGACY_INIT", "khác `is_cover` của silver", "cover_no_display_order"):
        assert token in text, token
    assert "select(*OUT_COLS)" not in text
