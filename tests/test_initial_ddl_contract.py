"""Contract of the empty-environment DDL notebook against the repository sources."""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true'"
EXCLUDED = {
    "init_cfg_partner",
    "init_cfg_3p",
    "init_registry_pure",
}
ORPHAN_GATE_EDGES = (
    ("PL_VV_TRANS_SLV_TO_GLD_30M", "lh_vv_silver.dbo", "slv_3p_poi", "lh_vv_gold.dbo",
     "gld_srv_poi_review", 1, 1, "RECOMPUTE", None, None, "NB_GLD_SRV_POI_REVIEW"),
    ("PL_VV_TRANS_SLV_TO_GLD_30M", "lh_vv_silver.dbo", "slv_3p_poi", "lh_vv_silver.dbo",
     "slv_poi_media_info", 1, 1, "RECOMPUTE", None, None, "NB_SLV_POI_MEDIA_INFO"),
)
DESTRUCTIVE = (
    "DROP ",
    "DELETE FROM",
    "TRUNCATE",
    "ALTER TABLE",
    "UPDATE ",
    "WHEN MATCHED",
    "replaceWhere",
    'mode("overwrite")',
    "INSERT INTO",
)


def _notebook(name: str) -> dict:
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _text(cell: dict) -> str:
    return "".join(cell["source"])


def _cell(nb: dict, prefix: str) -> str:
    found = [cell for cell in nb["cells"] if str(cell.get("id", "")).startswith(prefix)]
    if len(found) != 1:
        raise AssertionError(f"{prefix}: {len(found)} cells")
    return _text(found[0])


def _initial() -> dict:
    return _notebook("NB_SETUP_INITIAL_DDL.ipynb")


def _by_id(nb: dict) -> dict:
    return {cell["id"]: _text(cell) for cell in nb["cells"]}


def _marker(source: str, begin: str, end: str) -> str:
    start = source.index(begin)
    stop = source.index(end) + len(end)
    return source[start:stop].strip()


def _assign(source: str, name: str):
    tree = ast.parse(source)
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


def _exec_assigns(source: str, names: set[str]) -> dict:
    tree = ast.parse(source)
    namespace: dict = {}
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if any(isinstance(target, ast.Name) and target.id in names for target in targets):
            exec(ast.unparse(node), namespace)  # noqa: S102 - assignment copied from a repo cell
    return namespace


def strip_sql_comments(text: str) -> str:
    out: list[str] = []
    quote = False
    index = 0
    while index < len(text):
        char = text[index]
        if char == "'":
            if quote and index + 1 < len(text) and text[index + 1] == "'":
                out.append("''")
                index += 2
                continue
            quote = not quote
            out.append(char)
        elif not quote and text.startswith("--", index):
            while index < len(text) and text[index] != "\n":
                index += 1
            continue
        else:
            out.append(char)
            index += 1
            continue
        index += 1
    return "".join(out)


def _split_top(body: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    quote = False
    depth = 0
    index = 0
    while index < len(body):
        char = body[index]
        if char == "'":
            if quote and index + 1 < len(body) and body[index + 1] == "'":
                buf.append("''")
                index += 2
                continue
            quote = not quote
            buf.append(char)
        elif not quote and char == "(":
            depth += 1
            buf.append(char)
        elif not quote and char == ")":
            depth -= 1
            buf.append(char)
        elif not quote and char == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(char)
        index += 1
    if "".join(buf).strip():
        parts.append("".join(buf))
    return parts


_COL_RE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)\s+"
    r"([A-Za-z]+(?:\s*\(\s*\d+\s*(?:,\s*\d+\s*)?\))?)"
    r"(\s+NOT\s+NULL)?"
    r"(?:\s+COMMENT\s+'((?:[^']|'')*)')?\s*$",
    re.IGNORECASE,
)


def parse_creates(sql: str) -> dict:
    clean = strip_sql_comments(sql)
    specs = {}
    upper = clean.upper()
    key = "CREATE TABLE IF NOT EXISTS"
    pos = 0
    while True:
        at = upper.find(key, pos)
        if at < 0:
            break
        rest = clean[at + len(key):].lstrip()
        name, _, rest = rest.partition("(")
        depth = 1
        quote = False
        index = 0
        while index < len(rest) and depth:
            char = rest[index]
            if char == "'":
                if quote and index + 1 < len(rest) and rest[index + 1] == "'":
                    index += 2
                    continue
                quote = not quote
            elif not quote and char == "(":
                depth += 1
            elif not quote and char == ")":
                depth -= 1
            index += 1
        body, tail = rest[: index - 1], rest[index:]
        semi = None
        quote = False
        for cursor, char in enumerate(tail):
            if char == "'":
                if quote and cursor + 1 < len(tail) and tail[cursor + 1] == "'":
                    continue
                quote = not quote
            elif char == ";" and not quote:
                semi = cursor
                break
        if semi is not None:
            tail = tail[:semi]
        cols = []
        for part in _split_top(body):
            match = _COL_RE.match(" ".join(part.split()))
            if not match:
                raise AssertionError(f"bad column in {name.strip()}: {part!r}")
            dtype = " ".join(match.group(2).split())
            if match.group(3):
                dtype += " NOT NULL"
            comment = match.group(4).replace("''", "'") if match.group(4) else None
            cols.append((match.group(1), dtype, comment))
        tail_upper = tail.upper()
        partition = None
        if "PARTITIONED BY" in tail_upper:
            inner = tail[tail_upper.find("PARTITIONED BY"):].split("(", 1)[1].split(")", 1)[0]
            partition = [item.strip() for item in inner.split(",") if item.strip()]
        specs[name.strip()] = {"cols": cols, "partition": partition}
        pos = at + len(key)
    return specs


AMCUT_NAMES = {
    "CFG", "WM", "ENR", "FLOWS", "LEASE_MINUTES", "BAK", "PROPS", "DICT_FQ", "EDGE_SWITCH", "WM_TARGETS",
    "TABLE_COLS", "OLD_NAMES", "ADD_COLS", "DROP_ONLY",
}
OLD_DICT_RE = re.compile(r"(?<!slv_)ref_dictionary_(amenities|place_type)")
OWNER_COL = ("load_origin", "STRING")
ENR_OWNER_FQ = "lh_vv_gold.enr.gld_enr_poi_info"
# 20261211-d13-label-code-contract D-20: init_tables có load_origin cuối ở 5 bảng gld_srv_* (cột chủ dòng của legacy).
D20_OWNER_FQS = frozenset(f"lh_vv_gold.dbo.{table}" for table in (
    "gld_srv_poi_info", "gld_srv_poi_multi_lang", "gld_srv_poi_amenity", "gld_srv_poi_review",
    "gld_srv_poi_media_gallery")) | {ENR_OWNER_FQ}


def _d20_core(fq: str, cols: list) -> list:
    """Bỏ load_origin cuối (D-20) để so với DDL lịch sử trước legacyidpy; bảng D-20 bắt buộc có cột này cuối."""
    if fq in D20_OWNER_FQS:
        assert tuple(cols[-1][:2]) == OWNER_COL, fq
        return list(cols[:-1])
    return list(cols)


def _d20_core_spec(spec: dict) -> dict:
    return {**spec, "cols": _d20_core(spec["fq"], spec["cols"])}


def _amcut() -> dict:
    return _exec_assigns(_cell(_notebook("NB_CREATE_DDL.ipynb"), "amcutpy"), AMCUT_NAMES)


def _cut_init_cols() -> dict:
    """Cột init_tables mong đợi cho các bảng amcutpy tạo lại (gld_srv_poi_amenity và gld_enr_poi_info giữ load_origin cuối)."""
    out = {}
    for fq, cols in _amcut()["TABLE_COLS"].items():
        if fq == "lh_vv_gold.dbo.gld_srv_poi_amenity":
            assert cols[-1] == OWNER_COL
        expected = [(name, dtype, None) for name, dtype in cols]
        if fq == ENR_OWNER_FQ:
            assert cols[-1] != OWNER_COL
            expected.append((*OWNER_COL, None))
        out[fq] = expected
    return out


def _with_added(fq: str, cols: list) -> list:
    """Chèn cột ADD_COLS của amcutpy ngay sau cover_blob_url (thứ tự init_tables)."""
    name, dtype = _amcut()["ADD_COLS"][fq]
    at = [col[0] for col in cols].index("cover_blob_url") + 1
    return list(cols[:at]) + [(name, dtype)] + list(cols[at:])


D13_FQS = {
    "lh_vv_silver.dbo.slv_poi_amenity": "SLV_AM_NEW",
    "lh_vv_gold.dbo.gld_srv_poi_amenity": "AMENITY_NEW",
    "lh_vv_gold.dbo.gld_srv_poi_info": "INFO_NEW",
    "lh_vv_gold.dbo.gld_srv_poi_multi_lang": "ML_NEW",
}


def _d13() -> dict:
    """20261211-d13-label-code-contract: d13constpy chỉ có hằng số và hàm thuần (exec được)."""
    namespace: dict = {}
    exec(_cell(_notebook("NB_CREATE_DDL.ipynb"), "d13constpy"), namespace)  # noqa: S102
    return namespace


def _d13_init_cols() -> dict:
    """Cột init_tables mong đợi theo d13constpy (bảng gld_srv_* giữ load_origin cuối, D-20)."""
    d13 = _d13()
    out = {}
    for fq, name in D13_FQS.items():
        cols = d13[name]
        if fq.startswith("lh_vv_gold."):
            assert cols[-1] == OWNER_COL
        out[fq] = [(col, dtype, None) for col, dtype in cols]
    return out


def _current_init_cols() -> dict:
    """amcutpy là lịch sử: bảng d13constpy chuyển tiếp lấy danh sách cột mới (20261211-d13-label-code-contract)."""
    out = _cut_init_cols()
    out.update(_d13_init_cols())
    return out


def _specs():
    namespace: dict = {}
    exec(_by_id(_initial())["init_tables"], namespace)  # noqa: S102 - pure table spec cell
    return namespace["TABLE_SPECS"], namespace


def test_param_default_false():
    cell = next(item for item in _initial()["cells"] if item["id"] == "init_param")
    assert _text(cell) == 'p_apply = "false"\n'
    assert cell["metadata"]["tags"] == ["parameters"]


def test_plan_precedes_writes():
    cells = _initial()["cells"]
    order = [cell["id"] for cell in cells]
    assert order.index("init_param") < order.index("init_plan") < order.index("init_ddl")
    assert order.index("init_ddl") < order.index("init_seed_write")
    plan_at = order.index("init_plan")
    for cell in cells[:plan_at]:
        if cell["cell_type"] != "code":
            continue
        text = _text(cell)
        assert "spark.sql(" not in text
        assert ".write" not in text
        assert "saveAsTable" not in text
    plan = _text(cells[plan_at])
    assert "if not apply:" in plan
    assert "notebookutils.notebook.exit" in plan


def test_no_destructive_sql():
    for cell in _initial()["cells"]:
        if cell["cell_type"] != "code":
            continue
        text = _text(cell)
        if cell["id"] in EXCLUDED:
            assert "spark.sql(" not in text
            assert ".write" not in text
            assert "saveAsTable" not in text
            continue
        code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("#"))
        for token in DESTRUCTIVE:
            assert token not in code, cell["id"]
        if "MERGE INTO" in code:
            assert "WHEN NOT MATCHED THEN INSERT" in code


def test_target_duplicate_keys_block_apply_and_verify():
    cells = _by_id(_initial())
    plan = cells["init_plan"]
    verify = cells["init_verify"]
    assert "def _target_dup_keys(table, keys):" in plan
    assert "if not table_exists(table):" in plan
    assert "FROM {table} GROUP BY" in plan
    assert plan.index("_target_dup_keys(table, SEED_KEYS[name])") < plan.index('raise ConfigError("\\n".join(schema_issues))')
    assert plan.index('raise ConfigError("\\n".join(schema_issues))') < plan.index("notebookutils.notebook.exit")
    assert "_target_dup_keys(table, SEED_KEYS[name])" in verify
    assert "dup_target" in verify
    assert 'raise ConfigError("\\n".join(verify_errors))' in verify
    order = [cell["id"] for cell in _initial()["cells"]]
    assert order.index("init_plan") < order.index("init_ddl") < order.index("init_verify")


def test_table_inventory_matches_sources():
    specs, _namespace = _specs()
    found = set()
    for name in ("NB_CREATE_DDL.ipynb", "NB_SETUP_POI_ENTITY.ipynb", "NB_SETUP_POI_AMENITY.ipynb"):
        text = "\n".join(_text(cell) for cell in _notebook(name)["cells"])
        found.update(re.findall(r"CREATE TABLE IF NOT EXISTS (lh_vv_\w+\.\w+\.\w+)", text))
    enr = _cell(_notebook("NB_CREATE_DDL.ipynb"), "enrddlpy")
    found.update(_assign(enr, "INFO_COLS") and {
        "lh_vv_gold.enr.gld_enr_poi_info",
        "lh_vv_gold.enr.gld_enr_poi_review",
    })
    entity = _cell(_notebook("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb"), "b1entitybuild")
    match = re.search(r'trg_tbl\s*=\s*"([^"]+)"', entity)
    assert match
    found.add("lh_vv_silver.dbo." + match.group(1))
    ddl = _notebook("NB_CREATE_DDL.ipynb")
    found.update(_assign(_cell(ddl, "enrflagpy"), "LANDING_COLS").keys())
    found.update(_assign(_cell(ddl, "srvpoipy"), "GOLD_COLS").keys())
    found.update(_exec_assigns(_cell(ddl, "mediaddlpy"), {"MEDIA_COLS", "TABLE_COLS"})["TABLE_COLS"])
    found.update(_exec_assigns(_cell(ddl, "amenddlpy"), {"AMENITY_COLS", "TABLE_COLS"})["TABLE_COLS"])
    found.update(_assign(_cell(ddl, "srvrevpy"), "TABLE_COLS").keys())
    found.update(_assign(_cell(ddl, "gldprdddlpy"), "TABLE_COLS").keys())
    found.update(_exec_assigns(_cell(ddl, "pmddlpy"), {
        "AMENITY_COLS", "MAP_COLS", "POLICY_COLS",
        "SECTOR_COLS", "CATEGORY_COLS",
        "DICT_COLS", "TABLE_COLS",
    })["TABLE_COLS"])
    assert {spec["fq"] for spec in specs} == found
    assert len(specs) == 32
    plan = _by_id(_initial())["init_plan"]
    assert f"len(fqs) != {len(specs)}" in plan
    assert f"TABLE_SPECS cần {len(specs)} fq duy nhất" in plan


def test_columns_match_sources():
    specs, _namespace = _specs()
    by_fq = {spec["fq"]: spec for spec in specs}
    parsed = {}
    ddl = _notebook("NB_CREATE_DDL.ipynb")
    for prefix in ("80154b61", "3ea73e14", "d06c9671", "7dad05d9"):
        parsed.update(parse_creates(_cell(ddl, prefix)))
    parsed.update(parse_creates(_cell(_notebook("NB_SETUP_POI_ENTITY.ipynb"), "a1setupddl")))
    parsed.update(parse_creates(_cell(_notebook("NB_SETUP_POI_AMENITY.ipynb"), "c1setupddl")))
    pipe = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config"
    cut = _current_init_cols()
    added = _amcut()["ADD_COLS"]
    for fq, cols in cut.items():
        assert by_fq[fq]["cols"] == cols
        assert by_fq[fq]["props"] == PROPS and by_fq[fq]["partition"] is None
    assert parsed[pipe]["cols"] == by_fq[pipe]["cols"][:-1]
    assert by_fq[pipe]["cols"][-1] == ("nb_name", "STRING", None)
    flag = _cell(ddl, "enrflagpy")
    ml_cols = {**_assign(_cell(ddl, "mlexppy"), "TABLE_COLS"), **_assign(_cell(ddl, "mlsrcpy"), "TABLE_COLS")}
    rev = _assign(_cell(ddl, "srvrevpy"), "TABLE_COLS")
    info_cols = _assign(_cell(ddl, "rvi18nenrpy"), "INFO_COLS")
    tech = [(name, dtype, None) for name, dtype in _assign(_cell(ddl, "enrmergepy"), "TECH_ADD")]
    assert "lh_vv_gold.enr.gld_enr_poi_info" in cut and info_cols
    assert by_fq["lh_vv_gold.enr.gld_enr_poi_review"]["cols"] == [
        (col, dtype, None) for col, dtype in _assign(flag, "REVIEW_COLS")
    ] + tech
    assert by_fq["lh_vv_gold.enr.gld_enr_poi_info"]["props"] == PROPS
    assert by_fq["lh_vv_gold.enr.gld_enr_poi_review"]["props"] == PROPS
    dest = "lh_vv_silver.dbo.slv_enr_poi_destination"
    poidest = _assign(_cell(ddl, "poidestpy"), "TABLE_COLS")
    srv = _cell(ddl, "srvpoipy")
    rewritten = {
        "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang",
        "lh_vv_silver.dbo.slv_enr_poi_destination",
        "lh_vv_gold.dbo.gld_srv_poi_multi_lang",
    }
    for fq, cols in _assign(flag, "LANDING_COLS").items():
        if fq in rewritten or fq in cut:
            continue
        if fq == dest:
            cols = poidest[fq]
        if fq in ml_cols:
            cols = ml_cols[fq]
        if fq in rev:
            cols = rev[fq]
        assert by_fq[fq]["cols"] == [(col, dtype, None) for col, dtype in cols]
        assert by_fq[fq]["props"] == PROPS
    gold = _assign(srv, "GOLD_COLS")
    gold["lh_vv_gold.dbo.gld_srv_poi_info"] = _with_added(
        "lh_vv_gold.dbo.gld_srv_poi_info",
        _assign(_cell(ddl, "oldpricepy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_info"],
    )
    assert "lh_vv_gold.dbo.gld_srv_poi_info" in added
    # 20261211-d13-label-code-contract: DDL trước D-13 (amcutpy ADD_COLS) = d13constpy INFO_OLD bỏ load_origin;
    # init_tables theo INFO_NEW (vòng `cut` ở trên), nên vòng gold dưới đây bỏ qua bảng này.
    d13 = _d13()
    assert d13["INFO_OLD"][:-1] == gold["lh_vv_gold.dbo.gld_srv_poi_info"] and d13["INFO_OLD"][-1] == OWNER_COL
    gold["lh_vv_gold.dbo.gld_srv_poi_multi_lang"] = ml_cols["lh_vv_gold.dbo.gld_srv_poi_multi_lang"]
    gold["lh_vv_gold.dbo.gld_srv_poi_review"] = poidest["lh_vv_gold.dbo.gld_srv_poi_review"]
    for fq, cols in gold.items():
        if fq == "lh_vv_gold.dbo.gld_srv_poi_multi_lang":
            names = [col[0] for col in by_fq[fq]["cols"]]
            assert "cost" in names and "cost_vnd" not in names
            continue
        if fq in cut:
            continue
        assert _d20_core(fq, by_fq[fq]["cols"]) == [(col, dtype, None) for col, dtype in cols]
        assert by_fq[fq]["props"] == PROPS
    for cell_id, names in (
        ("mediaddlpy", {"MEDIA_COLS", "TABLE_COLS"}),
        ("amenddlpy", {"AMENITY_COLS", "TABLE_COLS"}),
    ):
        for fq, cols in _exec_assigns(_cell(ddl, cell_id), names)["TABLE_COLS"].items():
            if fq in cut:
                continue
            assert _d20_core(fq, by_fq[fq]["cols"]) == [(col, dtype, None) for col, dtype in cols]
            assert by_fq[fq]["props"] == PROPS
    offer = "lh_vv_gold.dbo.gld_srv_product_offer"
    offer_cols = _assign(_cell(ddl, "gldprdddlpy"), "TABLE_COLS")[offer]
    assert by_fq[offer]["cols"] == [(col, dtype, None) for col, dtype in offer_cols]
    assert by_fq[offer]["props"] == PROPS
    assert by_fq["lh_vv_ctrl.dbo.ctrl_cdc_state"]["partition"] == ["src_tbl"]
    assert by_fq["lh_vv_ctrl.dbo.ctrl_cdc_reject"]["partition"] == ["src_tbl"]
    # 20261211-d13-label-code-contract: chạy cuối để các kiểm tra trên không bị che khi một DDL nguồn
    # (NB_SETUP_POI_AMENITY c1setupddl) lệch init_tables.
    for fq, source in parsed.items():
        if fq == pipe:
            continue
        if fq in cut:
            assert source["cols"] == cut[fq], fq
        assert by_fq[fq]["cols"] == source["cols"]
        assert by_fq[fq]["partition"] == source["partition"]


def test_poi_entity_columns_derived():
    specs, namespace = _specs()
    spec = next(item for item in specs if item["fq"] == "lh_vv_silver.dbo.slv_poi_entity_non_enrich")
    initial = _by_id(_initial())
    pure = _marker(initial["init_registry_pure"], "# BEGIN_REGISTRY_PURE", "# END_REGISTRY_PURE")
    env: dict = {}
    exec(pure, env)  # noqa: S102 - pure registry helpers
    exec(initial["init_cfg_3p"], env)  # noqa: S102 - verbatim config cell
    exec(initial["init_cfg_partner"], env)  # noqa: S102 - verbatim config cell
    rows = env["flatten_table_configs"](env["TABLE_CONFIGS_3P"], "lh_vv_bronze.dbo", "brz_3rd_crawler_poi_stream")
    registry = [
        (row["trg_column"], row["data_type"])
        for row in sorted(
            (row for row in rows if row["trg_tbl"] == "slv_3p_poi" and row["is_active"]),
            key=lambda row: row["column_order"],
        )
    ]
    extract = _cell(_notebook("NB_LIB_EXTRACT_RAWDATA.ipynb"), "b756d39b")
    transform = _cell(_notebook("NB_LIB_TRANSFORM_SLV_GLD.ipynb"), "9ff87eee")
    build = _cell(_notebook("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb"), "b1entitybuild")
    snap = _exec_assigns(extract, {"AUDIT_COLUMNS", "SNAPSHOT_TECH_COLUMNS"})
    tech = _exec_assigns(transform, {"TECH_COLUMNS", "TECH_NAMES"})
    poi_cols = _assign(build, "POI_COLS")
    contact_cols = _assign(build, "CONTACT_COLS")
    address_cols = _assign(build, "ADDRESS_COLS")
    category = _assign(build, "CATEGORY_COLS")
    estimate_cols = _assign(build, "ESTIMATE_COLS")
    expected_types = {name: dtype for name, dtype in _amcut()["TABLE_COLS"][spec["fq"]]}
    names = set(tech["TECH_NAMES"])
    snap_names = {name for name, _dtype in snap["SNAPSHOT_TECH_COLUMNS"]}
    address = {
        row["trg_column"]: row["data_type"]
        for row in rows
        if row["trg_tbl"] == "slv_3p_poi_address" and row["is_active"]
    }
    contact = {
        row["trg_column"]: row["data_type"]
        for row in rows
        if row["trg_tbl"] == "slv_3p_poi_contact" and row["is_active"]
    }
    svc = {
        row["trg_column"]: row["data_type"]
        for row in env["flatten_table_configs"](env["TABLE_CONFIGS"], "lh_vv_bronze.dbo", "partner_raw_data")
        if row["trg_tbl"] == "slv_pn_business_services" and row["is_active"]
    }
    expected = [col for col in registry if col[0] not in names and col[0] not in snap_names]
    expected += [(name, contact[name]) for name in contact_cols]
    expected += [(name, address[name]) for name in address_cols]
    expected += [(name, expected_types[name]) for name in category]
    hours = {
        row["trg_column"]: row["data_type"]
        for row in rows
        if row["trg_tbl"] == "slv_3p_poi_opening_hours" and row["is_active"]
    }
    assert hours["periods_json"].lower() == "string"
    assert _assign(build, "HOURS_COLS") == ("opening_hours_text",)
    assert _assign(build, "DETAIL_COLS") == ("phone", "email", "holiday_exceptions")
    assert contact["phone"].lower() == svc["phone"].lower() == svc["email"].lower() == "string"
    expected += [(name, expected_types[name]) for name in estimate_cols]
    expected += [("opening_hours_text", hours["periods_json"])]
    expected += [("phone", contact["phone"]), ("email", svc["email"]), ("holiday_exceptions", "string")]
    expected += list(tech["TECH_COLUMNS"])
    got = [(name, dtype.lower()) for name, dtype, _comment in spec["cols"]]
    assert got == [(name, dtype.lower()) for name, dtype in expected]
    assert [name for name, _dtype in expected if name in set(poi_cols)][:len(poi_cols)] == list(poi_cols)
    assert all("NOT NULL" not in dtype and comment is None for _name, dtype, comment in spec["cols"])
    assert spec["props"] == PROPS and spec["partition"] is None
    assert spec["fq"] == "lh_vv_silver.dbo.slv_poi_entity_non_enrich"
    kept = {name for name, _dtype in tech["TECH_COLUMNS"]}
    assert (snap_names - kept).isdisjoint({name for name, _dtype, _comment in spec["cols"]})
    assert _assign(build, "POI_COLS") == poi_cols
    assert _assign(build, "ADDRESS_COLS") == address_cols
    assert category == ("business_sector", "business_category", "business_category_code")
    assert estimate_cols == ()
    assert "create_sql" in namespace


def test_create_sql_renders():
    specs, namespace = _specs()
    create_sql = namespace["create_sql"]
    partitioned = []
    for spec in specs:
        sql = create_sql(spec)
        assert sql.startswith("CREATE TABLE IF NOT EXISTS " + spec["fq"])
        for name, _dtype, _comment in spec["cols"]:
            assert f"`{name}`" in sql
        if "PARTITIONED BY (src_tbl)" in sql:
            partitioned.append(spec["fq"])
    assert partitioned == [
        "lh_vv_ctrl.dbo.ctrl_cdc_state",
        "lh_vv_ctrl.dbo.ctrl_cdc_reject",
    ]


def test_registry_configs_equal_create_ddl():
    initial = _by_id(_initial())
    ddl = _notebook("NB_CREATE_DDL.ipynb")
    assert initial["init_cfg_partner"].strip() == _cell(ddl, "28e2be98").strip()
    assert initial["init_cfg_3p"].strip() == _cell(ddl, "e9c137c5").strip()


def test_registry_rows_valid():
    initial = _by_id(_initial())
    env: dict = {}
    exec(_marker(initial["init_registry_pure"], "# BEGIN_REGISTRY_PURE", "# END_REGISTRY_PURE"), env)  # noqa: S102
    exec(initial["init_cfg_3p"], env)  # noqa: S102
    rows = env["flatten_table_configs"](env["TABLE_CONFIGS_3P"], "lh_vv_bronze.dbo", "brz_3rd_crawler_poi_stream")
    env["validate_rows"](env["TABLE_CONFIGS_3P"], rows)
    assert len(rows) == 53
    keys = [(row["src_schema"], row["src_tbl"], row["trg_schema"], row["trg_tbl"], row["trg_column"]) for row in rows]
    assert len(keys) == len(set(keys))


def test_ref_seed_blocks_identical():
    # 20261210-amenity-consumer-cutover: hai khối seed từ điển cũ đã bỏ ở cả ba notebook.
    initial = _by_id(_initial())
    assert "init_seed_place_type" not in initial and "init_seed_amenity" not in initial
    for name, prefix in (("NB_SETUP_POI_ENTITY.ipynb", "a1setupseed"), ("NB_SETUP_POI_AMENITY.ipynb", "c1setupseed")):
        assert not any(str(cell.get("id", "")).startswith(prefix) for cell in _notebook(name)["cells"])
    for marker in ("BEGIN_PLACE_TYPE_SEED", "BEGIN_AMENITY_SEED", "PLACE_TYPE_ROWS", "AMENITY_ROWS"):
        assert not any(marker in text for text in initial.values()), marker


def _sql_string(token: str):
    token = token.strip()
    if token.upper() == "NULL":
        return None
    assert token.startswith("'") and token.endswith("'")
    return token[1:-1].replace("''", "'")


def test_pipeline_config_rows_match_sources():
    ddl = _notebook("NB_CREATE_DDL.ipynb")
    cfg = _cell(ddl, "80154b61")
    partner_sql, _, third_sql = cfg.partition("-- 3. INSERT")
    partner = re.findall(r"\(\s*\d+\s*,\s*'(slv_pn_[^']+)'\s*\)", partner_sql)
    third = re.findall(
        r"\(\s*\d+\s*,\s*'([^']+)'\s*,\s*'([^']+)'\s*,\s*(NULL|'(?:[^']*)')\s*,\s*(NULL|'(?:[^']*)')\s*,\s*(\d+)\s*\)",
        third_sql,
    )
    edges = _assign(_cell(ddl, "enrddlpy"), "EDGES")
    merge = set(_assign(_cell(ddl, "enrmergepy"), "MERGE_TARGETS"))
    off = set(map(tuple, _assign(_cell(ddl, "enrinfopy"), "EDGES_OFF")))
    added = _assign(_cell(ddl, "enrinfopy"), "EDGES_ON")
    flagged = _assign(_cell(ddl, "enrflagpy"), "EDGES_ON")
    hours_off = {(src, target) for src, _schema, target in _assign(_cell(ddl, "ohpasspy"), "EDGES_OFF")}
    hours_on = _assign(_cell(ddl, "ohpasspy"), "EDGES_ON")
    review_off = {(src, target) for src, _schema, target in _assign(_cell(ddl, "rvi18nenrpy"), "EDGES_OFF")}
    srv_off = {(src, target) for src, _schema, target in _assign(_cell(ddl, "rvi18ngldpy"), "EDGES_OFF")}
    deleted = {(src, target) for src, _schema, target in _assign(_cell(ddl, "mvpoipy"), "EDGES_DELETE")}
    bronze, silver = "lh_vv_bronze.dbo", "lh_vv_silver.dbo"
    flow = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00"
    enr = "PL_VV_TRANS_SLV_TO_ENR_15M"
    expected = []
    for target in partner:
        priority = 2 if target.startswith("slv_pn_product") else 1
        expected.append((flow, bronze, "partner_raw_data", silver, target, 1, priority, "CDC", None, None, None))
    for target, mode, align, dedup, active in third:
        expected.append((
            flow, bronze, "brz_3rd_crawler_poi_stream", silver, target, int(active), 1, mode,
            _sql_string(align), _sql_string(dedup), None,
        ))
    for target in (
        "slv_cms_blog", "slv_cms_destination", "slv_cms_news", "slv_cms_promotion_article",
    ):
        expected.append((flow, bronze, "cms_raw_data", silver, target, 1, 1, "DOC", None, None, None))
    for target in ("slv_enr_poi_info_multi_lang", "slv_enr_poi_destination"):
        expected.append((flow, bronze, "brz_enrichment_result", silver, target, 1, 1, "DOC", None, None, None))
    for _seq, src, schema, target, mode, notebook, priority in edges:
        if (src, target) in deleted:
            continue
        active = 0 if (src, target) in off or (src, target) in hours_off or (src, target) in review_off else 1
        expected.append((enr, silver, src, schema, target, active, priority, "RECOMPUTE" if target in merge else mode, None, None, notebook))
    for seq, src, schema, target, mode, notebook, priority in added:
        if (src, target) in deleted:
            continue
        expected.append((enr, silver, src, schema, target, 1, priority, "RECOMPUTE" if target in merge else mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in flagged:
        if (src, target) in deleted:
            continue
        expected.append((enr, silver, src, schema, target, 0 if (src, target) in review_off else 1, priority, "RECOMPUTE" if target in merge else mode, None, None, notebook))
        assert seq > 0
    for src in (
        "slv_3p_poi", "slv_3p_poi_address", "ref_dictionary_place_type",
        "slv_pn_business_services", "slv_pn_business_service_i18ns", "slv_3p_poi_contact",
    ):
        expected.append((enr, silver, src, silver, "slv_poi_entity_non_enrich", 1, 1, "RECOMPUTE", None, None, None))
    for src, schema, trg, mode in hours_on:
        expected.append((enr, silver, src, schema, trg, 1, 1, mode, None, None, None))
    for src in ("slv_3p_poi_amenity", "slv_poi_entity_non_enrich", "ref_dictionary_amenities"):
        expected.append((enr, silver, src, silver, "slv_poi_amenity", 1, 1, "RECOMPUTE", None, None, None))
    for _seq, src, schema, target, mode, _nb_name, priority in _assign(_cell(ddl, "amenpnpy"), "EDGES_ON"):
        expected.append((enr, silver, src, schema, target, 1, priority, mode, None, None, None))
    gld = "PL_VV_TRANS_SLV_TO_GLD_30M"
    renames = {old: new for old, new, _lease in _assign(_cell(ddl, "plcadpy"), "RENAMES")}
    assert renames[_assign(_cell(ddl, "srvpoipy"), "PL")] == gld
    assert [new for old, new in renames.items() if old in _cell(ddl, "enrddlpy")] == [enr]
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "srvpoipy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "srvratepy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "mediaddlpy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "amenddlpy"), "EDGES_ON"):
        expected.append(("PL_VV_TRANS_SLV_TO_GLD_1H", silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "srvrevpy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 0 if (src, target) in srv_off else 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "srvcoverpy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "oldpricepy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "pnl2edgepy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    for seq, src, schema, target, mode, notebook, priority in _assign(_cell(ddl, "gldprdddlpy"), "EDGES_ON"):
        expected.append((gld, silver, src, schema, target, 1, priority, mode, None, None, notebook))
        assert seq > 0
    expected.extend(ORPHAN_GATE_EDGES)
    expected.append((enr, silver, "slv_pm_amenity", silver, "slv_ref_dictionary_amenities", 1, 1, "RECOMPUTE", None, None, "NB_SLV_REF_DICTIONARY_AMENITIES"))
    expected.append((enr, silver, "slv_pm_amenity_map_source", silver, "slv_ref_dictionary_amenities", 1, 1, "RECOMPUTE", None, None, "NB_SLV_REF_DICTIONARY_AMENITIES"))
    expected.append((enr, silver, "slv_pm_business_sector", silver, "slv_ref_dictionary_amenities", 1, 1, "RECOMPUTE", None, None, "NB_SLV_REF_DICTIONARY_AMENITIES"))
    expected.append((enr, silver, "slv_pm_business_category", silver, "slv_ref_dictionary_amenities", 1, 1, "RECOMPUTE", None, None, "NB_SLV_REF_DICTIONARY_AMENITIES"))
    expected.append((enr, silver, "slv_ref_dictionary_amenities", silver, "slv_poi_entity_non_enrich", 1, 1, "RECOMPUTE", None, None, None))
    expected.append((enr, silver, "slv_ref_dictionary_amenities", silver, "slv_poi_amenity", 1, 1, "RECOMPUTE", None, None, None))
    # 20261211-d13-label-code-contract: cạnh d13constpy EDGE (từ điển -> multi_lang, GLD_30M) nối cuối seed.
    d13_pl, d13_src, d13_trg = _d13()["EDGE"]
    assert d13_pl == gld
    expected.append((gld, silver, d13_src, "lh_vv_gold.dbo", d13_trg, 1, 1, "RECOMPUTE", None, None, "NB_GLD_SRV_POI_MULTI_LANG"))
    # 20261210-amenity-consumer-cutover: seed mới không có 3 cạnh amcutpy tắt (EDGE_SWITCH sau = 0).
    retired = {(src, trg) for src, trg, _before, after in _amcut()["EDGE_SWITCH"] if after == 0}
    assert len(retired) == 3
    expected = [row for row in expected if not (row[0] == enr and (row[2], row[4]) in retired)]
    namespace: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], namespace)  # noqa: S102
    assert namespace["PIPELINE_CONFIG_ROWS"] == expected
    assert len(expected) == 105


def test_cms_seed_rows_present():
    initial = _by_id(_initial())
    env: dict = {}
    exec(_marker(initial["init_registry_pure"], "# BEGIN_REGISTRY_PURE", "# END_REGISTRY_PURE"), env)  # noqa: S102
    exec(initial["init_cfg_3p"], env)  # noqa: S102
    exec(initial["init_cfg_cms"], env)  # noqa: S102
    rows = env["flatten_table_configs"](env["TABLE_CONFIGS_CMS"], "lh_vv_bronze.dbo", "cms_raw_data")
    env["validate_rows"](env["TABLE_CONFIGS_CMS"], rows)
    tables = {cfg["target_table"] for cfg in env["TABLE_CONFIGS_CMS"]}
    assert tables == {
        "slv_cms_blog", "slv_cms_destination", "slv_cms_news", "slv_cms_promotion_article",
    }
    assert all(cfg["source_table"] == "$" for cfg in env["TABLE_CONFIGS_CMS"])
    seed = initial["init_seed_ctrl"]
    for table in tables:
        assert f"'cms_raw_data', _S, '{table}', 1, 1, 'DOC'" in seed
    assert "wm_transform_cms_raw_data" in seed


def test_review_edges_inactive_in_seed():
    namespace: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], namespace)  # noqa: S102
    rows = namespace["PIPELINE_CONFIG_ROWS"]
    review = [row for row in rows if row[4] == "gld_enr_poi_review"]
    assert review and all(row[5] == 0 for row in review)
    srv = [row for row in rows if row[4] == "gld_srv_poi_review"]
    inactive = {row[2] for row in srv if row[5] == 0}
    active = {row[2] for row in srv if row[5] == 1}
    assert inactive == {"slv_enr_poi_review_multi_lang"}
    assert active == {"slv_3p_poi_review", "slv_3p_poi_rating", "slv_3p_poi"}


def test_watermark_rows_match_source():
    source = _cell(_notebook("NB_CREATE_DDL.ipynb"), "3ea73e14")
    namespace: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], namespace)  # noqa: S102
    rows = namespace["WATERMARK_ROWS"]
    assert rows == [
        ("wm_transform_partner_raw_data", "lh_vv_bronze.dbo", "partner_raw_data", "EventProcessedUtcTime",
         "INITIALIZED", "NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV", -1),
        ("wm_transform_brz_3rd_crawler_poi_stream", "lh_vv_bronze.dbo", "brz_3rd_crawler_poi_stream", "crawled_at",
         "INITIALIZED", "NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV", -1),
        ("wm_transform_cms_raw_data", "lh_vv_bronze.dbo", "cms_raw_data", "crawled_at",
         "INITIALIZED", "NB_EXTRACT_CMS_CDC_BRZ_TO_SLV", -1),
        ("wm_transform_brz_enrichment_result", "lh_vv_bronze.dbo", "brz_enrichment_result", "EventProcessedUtcTime",
         "INITIALIZED", "NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV", -1),
    ]
    for row in rows:
        assert row[0] in source and row[3] in source and row[5] in source


def test_example_patch_dual_update():
    enr = _cell(_notebook("NB_CREATE_DDL.ipynb"), "enrddlpy")
    assert 'if "nb_name" not in cols:' in enr
    assert "ALTER TABLE lh_vv_ctrl.dbo.ctrl_mng_pipeline_config ADD COLUMNS (nb_name STRING)" in enr
    specs, _namespace = _specs()
    assert ("nb_name", "STRING", None) in specs[0]["cols"]
    create = _cell(_notebook("NB_CREATE_DDL.ipynb"), "80154b61").split("-- 2. INSERT", 1)[0]
    assert "nb_name" not in create
    assert "ADD COLUMNS" not in "\n".join(_text(cell) for cell in _initial()["cells"])


def test_dropped_l1_columns_unread():
    initial = _by_id(_initial())
    env: dict = {}
    exec(_marker(initial["init_registry_pure"], "# BEGIN_REGISTRY_PURE", "# END_REGISTRY_PURE"), env)  # noqa: S102
    exec(initial["init_cfg_3p"], env)  # noqa: S102
    rows = env["flatten_table_configs"](env["TABLE_CONFIGS_3P"], "lh_vv_bronze.dbo", "brz_3rd_crawler_poi_stream")
    pairs = {(row["trg_tbl"], row["trg_column"]) for row in rows}
    assert ("slv_3p_poi", "subcategory_tags_json") not in pairs
    assert ("slv_3p_poi_address", "state_province") not in pairs
    specs, _namespace = _specs()
    names = {name for spec in specs for name, _dtype, _comment in spec["cols"]}
    assert "subcategory_tags_json" not in names
    assert "state_province" not in names

    def code(name):
        parts = []
        for item in _notebook(name)["cells"]:
            if item.get("cell_type") != "code":
                continue
            for line in _text(item).splitlines():
                if line.strip().startswith("#"):
                    continue
                parts.append(line.split("#", 1)[0])
        return "\n".join(parts)

    for name in ("NB_ENR_POI_INFO.ipynb", "NB_SLV_POI_ENTITY_NON_ENRICH.ipynb"):
        text = code(name)
        assert "state_province" not in text
        assert "subcategory_tags_json" not in text


def test_roles_documented():
    naming = (ROOT / "docs/context/02_NAMING_CONVENTION.md").read_text(encoding="utf-8")
    assert "### 2.1 Hai notebook DDL" in naming
    assert "NB_SETUP_INITIAL_DDL" in naming and "NB_CREATE_DDL" in naming
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "NB_SETUP_INITIAL_DDL" in agents
    assert (ROOT / "AGENTS.md").stat().st_size < 8192


def test_flag_patch_create_matches_init():
    specs, namespace = _specs()
    patch = _cell(_notebook("NB_CREATE_DDL.ipynb"), "enrflagpy")
    module = ast.parse(patch)
    selected = []
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_create_sql":
            selected.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "PROPS" for target in node.targets
        ):
            selected.append(node)
    env: dict = {}
    exec(ast.unparse(ast.Module(body=selected, type_ignores=[])), env)  # noqa: S102
    contracts = {
        "lh_vv_gold.enr.gld_enr_poi_info": _assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "rvi18nenrpy"), "INFO_COLS"),
        "lh_vv_gold.enr.gld_enr_poi_review": _assign(patch, "REVIEW_COLS"),
        **_assign(patch, "LANDING_COLS"),
    }
    dest = "lh_vv_silver.dbo.slv_enr_poi_destination"
    poidest = _assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "poidestpy"), "TABLE_COLS")
    ml = "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang"
    ml_cols = {**_assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "mlexppy"), "TABLE_COLS"), **_assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "mlsrcpy"), "TABLE_COLS")}
    rev = _assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "srvrevpy"), "TABLE_COLS")
    create_sql = namespace["create_sql"]
    tech = _assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "enrmergepy"), "TECH_ADD")
    enr_targets = {
        "lh_vv_gold.enr.gld_enr_poi_info",
        "lh_vv_gold.enr.gld_enr_poi_review",
    }
    rewritten = {
        "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang",
        "lh_vv_silver.dbo.slv_enr_poi_destination",
    }
    cut = _cut_init_cols()
    for fq, cols in contracts.items():
        if fq in cut:  # bảng amcutpy tạo lại: test_amcut_specs_equal_init_tables
            continue
        if fq in rewritten:
            spec = next(item for item in specs if item["fq"] == fq)
            names = [col[0] for col in spec["cols"]]
            assert "cost_vnd" not in names and "street" not in names
            continue
        if fq == dest:
            cols = poidest[fq]
        if fq == ml:
            cols = ml_cols[fq]
        if fq in rev:
            cols = rev[fq]
        if fq in enr_targets:
            cols = cols + tech
        spec = next(item for item in specs if item["fq"] == fq)
        assert env["_create_sql"](fq, cols) == create_sql(spec)


def test_gld_srv_patch_create_matches_init():
    specs, namespace = _specs()
    patch = _cell(_notebook("NB_CREATE_DDL.ipynb"), "srvpoipy")
    module = ast.parse(patch)
    selected = []
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_create_sql":
            selected.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in {"PROPS", "DEST_BASE", "DEST_NEW_COLS", "GOLD_COLS"}
            for target in node.targets
        ):
            selected.append(node)
    env: dict = {}
    exec(ast.unparse(ast.Module(body=selected, type_ignores=[])), env)  # noqa: S102
    create_sql = namespace["create_sql"]
    dest = "lh_vv_silver.dbo.slv_enr_poi_destination"
    poidest = _assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "poidestpy"), "TABLE_COLS")
    contracts = {fq: cols for fq, cols in env["GOLD_COLS"].items()}
    contracts[dest] = poidest[dest]
    before_d13 = _with_added("lh_vv_gold.dbo.gld_srv_poi_info", _assign(
        _cell(_notebook("NB_CREATE_DDL.ipynb"), "oldpricepy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_info"])
    # 20261211-d13-label-code-contract: info trước D-13 = INFO_OLD; init_tables theo INFO_NEW (bỏ load_origin).
    d13 = _d13()
    assert d13["INFO_OLD"][:-1] == before_d13
    contracts["lh_vv_gold.dbo.gld_srv_poi_info"] = d13["INFO_NEW"][:-1]
    cut = _cut_init_cols()
    contracts["lh_vv_gold.dbo.gld_srv_poi_multi_lang"] = _assign(
        _cell(_notebook("NB_CREATE_DDL.ipynb"), "mlexppy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_multi_lang"]
    rewritten = {
        "lh_vv_silver.dbo.slv_enr_poi_destination",
        "lh_vv_gold.dbo.gld_srv_poi_multi_lang",
    }
    for fq, cols in contracts.items():
        if fq in cut:
            continue
        if fq in rewritten:
            spec = next(item for item in specs if item["fq"] == fq)
            names = [col[0] for col in spec["cols"]]
            assert "cost_vnd" not in names and "street" not in names
            if fq.endswith("gld_srv_poi_multi_lang"):
                assert "cost" in names
            continue
        spec = next(item for item in specs if item["fq"] == fq)
        assert env["_create_sql"](fq, cols) == create_sql(_d20_core_spec(spec))
    flag = _cell(_notebook("NB_CREATE_DDL.ipynb"), "enrflagpy")
    assert env["DEST_BASE"] == _assign(flag, "LANDING_COLS")[dest]


def test_gld_srv_review_patch_create_matches_init():
    specs, namespace = _specs()
    patch = _cell(_notebook("NB_CREATE_DDL.ipynb"), "srvrevpy")
    module = ast.parse(patch)
    selected = []
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_create_sql":
            selected.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in {"PROPS", "TABLE_COLS", "ML_FQ", "NEW_COLS"}
            for target in node.targets
        ):
            selected.append(node)
    env: dict = {}
    exec(ast.unparse(ast.Module(body=selected, type_ignores=[])), env)  # noqa: S102
    create_sql = namespace["create_sql"]
    cols_by_fq = dict(env["TABLE_COLS"])
    cols_by_fq["lh_vv_gold.dbo.gld_srv_poi_review"] = _assign(
        _cell(_notebook("NB_CREATE_DDL.ipynb"), "poidestpy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_review"]
    for fq, cols in cols_by_fq.items():
        spec = next(item for item in specs if item["fq"] == fq)
        assert env["_create_sql"](fq, cols) == create_sql(_d20_core_spec(spec))
    landing = _assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "enrflagpy"), "LANDING_COLS")[env["ML_FQ"]]
    poi = next(i for i, (name, _dtype) in enumerate(landing) if name == "poi_id")
    assert env["TABLE_COLS"][env["ML_FQ"]] == landing[:poi + 1] + env["NEW_COLS"] + landing[poi + 1:]


def test_gld_srv_review_patch_guards():
    ddl = _notebook("NB_CREATE_DDL.ipynb")
    patch = _cell(ddl, "srvrevpy")
    order = [
        "held = True", "Dừng trước khi ghi", "ALTER TABLE", "_create_sql(REVIEW_FQ",
        "INSERT INTO {CFG}", "Sau khi ghi", "finally:",
    ]
    assert [patch.index(token) for token in order] == sorted(patch.index(token) for token in order)
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "UPDATE {CFG}", "REPLACE", "RESTORE", "columnMapping"):
        assert token not in code
    assert code.count("ALTER TABLE") == 1 and " AFTER " in code
    calls = [match.start() for match in re.finditer(r"(?m)^\s*_refresh_lock\(\)", patch)]
    alter, create, insert = (patch.index(token) for token in ("ALTER TABLE", "_create_sql(REVIEW_FQ", "INSERT INTO {CFG}"))
    assert len(calls) == 3 and calls[0] < alter < calls[1] < create < calls[2] < insert
    assert _assign(patch, "PL") == _assign(_cell(ddl, "plcadpy"), "RENAMES")[1][1]
    assert "LEASE_MINUTES = 90" in patch and "lock_exec_id = '{LOCK}'" in patch
    edges = [
        (1, "slv_enr_poi_review_multi_lang", "lh_vv_gold.dbo", "gld_srv_poi_review", "RECOMPUTE", "NB_GLD_SRV_POI_REVIEW", 1),
        (2, "slv_3p_poi_review", "lh_vv_gold.dbo", "gld_srv_poi_review", "RECOMPUTE", "NB_GLD_SRV_POI_REVIEW", 1),
        (3, "slv_3p_poi_rating", "lh_vv_gold.dbo", "gld_srv_poi_review", "RECOMPUTE", "NB_GLD_SRV_POI_REVIEW", 1),
    ]
    assert _assign(patch, "EDGES_ON") == edges
    seed: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], seed)  # noqa: S102
    got = [
        row for row in seed["PIPELINE_CONFIG_ROWS"]
        if row[4] == "gld_srv_poi_review" and row[2] != "slv_3p_poi"
    ]
    assert got == [
        (seed["_GLD30"], seed["_S"], src, schema, trg, 0 if src == "slv_enr_poi_review_multi_lang" else 1, priority, mode, None, None, nb)
        for _seq, src, schema, trg, mode, nb, priority in edges
    ]
    assert [row for row in seed["PIPELINE_CONFIG_ROWS"] if row[4] == "gld_srv_poi_review" and row[2] == "slv_3p_poi"] == [
        ORPHAN_GATE_EDGES[0]
    ]


def _node_spec_inputs(notebook: str, cell_id: str) -> dict:
    source = _cell(_notebook(notebook), cell_id)
    tree = ast.parse(source)
    spec = next(
        node.value for node in tree.body
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SPEC" for t in node.targets)
    )
    return {kw.arg: ast.literal_eval(kw.value) for kw in spec.keywords if kw.arg != "build"}["inputs"]


def test_orphan_gate_edges_seed():
    namespace: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], namespace)  # noqa: S102
    rows = namespace["PIPELINE_CONFIG_ROWS"]
    for edge in ORPHAN_GATE_EDGES:
        assert rows.count(edge) == 1
    assert not any(row[4] == "slv_3p_poi" and row[7] in ("RECOMPUTE", "APPEND") for row in rows)
    gld = "PL_VV_TRANS_SLV_TO_GLD_30M"
    specs = {
        "gld_srv_poi_review": _node_spec_inputs("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild"),
        "slv_poi_media_info": _node_spec_inputs("NB_SLV_POI_MEDIA_INFO.ipynb", "slvmediabuild"),
    }
    for trg, inputs in specs.items():
        roles = {row[2] for row in rows if row[0] == gld and row[4] == trg and row[5] == 1}
        assert roles == set(inputs.values())


def test_gld_srv_patch_guards():
    patch = _cell(_notebook("NB_CREATE_DDL.ipynb"), "srvpoipy")
    order = ["held = True", "Dừng trước khi ghi", "ALTER TABLE", "INSERT INTO {CFG}", "Sau khi ghi", "finally:"]
    positions = [patch.index(token) for token in order]
    assert positions == sorted(positions)
    code = "\n".join(line for line in patch.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "UPDATE {CFG}", "REPLACE", "columnMapping", " AFTER "):
        assert token not in code
    assert code.count("ALTER TABLE") == 1
    assert "LEASE_MINUTES = 90" in patch
    assert "lock_exec_id = '{LOCK}'" in patch
    assert patch.count("_refresh_lock()") == 4
    assert patch.index("_refresh_lock()") < patch.index("ALTER TABLE")
    assert patch.rindex("_refresh_lock()") < patch.index("INSERT INTO {CFG}")
    assert "src_schema, src_tbl, trg_schema, trg_tbl, is_active, priority, load_mode, nb_name" in patch


def test_enr_initial_edge_state():
    from test_enr_poi_contract import INFO_INPUTS_CUT

    seed = _by_id(_initial())["init_seed_ctrl"]
    namespace: dict = {}
    exec(seed, namespace)  # noqa: S102
    rows = namespace["PIPELINE_CONFIG_ROWS"]
    enr = "PL_VV_TRANS_SLV_TO_ENR_15M"
    removed = {"slv_pn_poi", "gld_enr_poi_coordinate"}
    old_info = {
        ("slv_3p_poi", "gld_enr_poi_info"),
        ("slv_3p_poi_address", "gld_enr_poi_info"),
        ("slv_3p_poi_contact", "gld_enr_poi_info"),
    }
    active = {src for _pl, _ss, src, _ts, trg, active_flag, *_rest in rows if trg == "gld_enr_poi_info" and active_flag == 1}
    review_active = {
        src for _pl, _ss, src, _ts, trg, active_flag, *_rest in rows
        if trg == "gld_enr_poi_review" and active_flag == 1
    }
    assert active == set(INFO_INPUTS_CUT)
    assert "slv_poi_amenity" not in active
    assert review_active == set()
    assert not any(row[0] == "PL_VV_TRANS_SLV_TO_SLV_1H" for row in rows)
    assert not any(src in removed or trg in removed for _pl, _ss, src, _ts, trg, *_rest in rows)
    assert not any((src, trg) in old_info for _pl, _ss, src, _ts, trg, *_rest in rows)
    owners: dict = {}
    for pl, _ss, _src, schema, trg, active_flag, *_rest in rows:
        if active_flag == 1:
            owners.setdefault((schema, trg), set()).add(pl)
    assert all(len(names) == 1 for names in owners.values())
    assert owners[("lh_vv_silver.dbo", "slv_poi_entity_non_enrich")] == {enr}
    assert owners[("lh_vv_silver.dbo", "slv_poi_amenity")] == {enr}
    assert sum(trg == "gld_enr_poi_coordinate" for _pl, _ss, _src, _ts, trg, *_rest in rows) == 0
    specs, _namespace = _specs()
    assert not any(spec["fq"] == "lh_vv_gold.enr.gld_enr_poi_coordinate" for spec in specs)
    assert "_SLV1H" not in seed


def test_enr_15p_dag_order():
    namespace: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], namespace)  # noqa: S102
    enr = "PL_VV_TRANS_SLV_TO_ENR_15M"
    active = {
        (src, trg)
        for pl, _ss, src, _ts, trg, active_flag, *_rest in namespace["PIPELINE_CONFIG_ROWS"]
        if pl == enr and active_flag == 1
    }
    assert ("slv_poi_entity_non_enrich", "slv_poi_amenity") in active
    assert ("slv_poi_entity_non_enrich", "gld_enr_poi_info") in active
    assert ("slv_poi_amenity", "gld_enr_poi_info") not in active
    assert ("slv_ref_dictionary_amenities", "slv_poi_entity_non_enrich") in active
    assert ("slv_ref_dictionary_amenities", "slv_poi_amenity") in active


OLD_SUFFIX_RE = re.compile(r"(?<![A-Za-z0-9])PL_\w*?_(?:15|30)P\b|(?<![A-Za-z0-9_])ENR_(?:15|30)P\b|`_(?:15|30)P`")


def _renames() -> list:
    return _assign(_cell(_notebook("NB_CREATE_DDL.ipynb"), "plcadpy"), "RENAMES")


def _cadence():
    lib = _by_id(_notebook("NB_LIB_TRANSFORM_SLV_GLD.ipynb"))["9ff87eee"]
    pattern = re.search(r'CADENCE_RE = re\.compile\(r"([^"]+)"\)', lib).group(1)
    assert pattern == r"_(\d+)([MHD])$"
    regex, unit = re.compile(pattern), {"M": 1, "H": 60, "D": 1440}

    def minutes(pl):
        m = regex.search(pl)
        return int(m.group(1)) * unit[m.group(2)] if m else None
    return minutes


def test_pl_cadence_seed():
    minutes = _cadence()
    ns: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], ns)  # noqa: S102
    rows = [r for r in ns["PIPELINE_CONFIG_ROWS"] if r[7] in ("RECOMPUTE", "APPEND")]
    assert {r[0] for r in rows} == {new for _o, new, _l in _renames()} | {"PL_VV_TRANS_SLV_TO_GLD_1H"}
    assert all(minutes(r[0]) for r in rows)
    owner = {(r[3], r[4]): r[0] for r in rows if r[5] == 1}
    for pl, src_schema, src, _ts, _trg, active, *_rest in rows:
        other = owner.get((src_schema, src))
        if active == 1 and other and other != pl:
            assert minutes(other) <= minutes(pl), (pl, src, other)


def test_pl_cadence_patch_cell():
    ddl = _notebook("NB_CREATE_DDL.ipynb")
    ids = [c.get("id") for c in ddl["cells"]]
    ids = ids[: ids.index("lgpnamepy") + 1]
    assert ids[-10:] == ["enrbrzcfgmd", "enrbrzcfgpy", "enrbrzmd", "enrbrzpy", "enrgldmd", "enrgldpy", "legacyidmd", "legacyidpy", "lgpnamemd", "lgpnamepy"]
    ids = ids[:-10]
    assert ids[-22:-20] == ["plcadmd", "plcadpy"]
    assert _cell(ddl, "plcadmd").startswith("# [THÊM 26/10] 20261026-pl-name-cadence-suffix")
    patch, renames, minutes = _cell(ddl, "plcadpy"), _renames(), _cadence()
    seed: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], seed)  # noqa: S102
    assert [new for _o, new, _l in renames] == [seed["_ENR"], seed["_GLD30"]]
    for old, new, _lease in renames:
        assert old.endswith("P") and new == old[:-1] + "M" and minutes(old) is None and minutes(new)
    assert renames[1][0] == _assign(_cell(ddl, "srvpoipy"), "PL")
    assert renames[1][2] == _assign(_cell(ddl, "srvpoipy"), "LEASE_MINUTES")
    assert renames[0][0] in _cell(ddl, "enrddlpy")
    orch = "".join("".join(c["source"]) for c in _notebook("NB_00_ORCHES_SLV_TO_ENR.ipynb")["cells"])
    assert re.search(r'^p_pl_name = "([^"]+)"', orch, re.M).group(1) == renames[0][1]
    assert int(re.search(r'^p_lock_timeout_min = "(\d+)"', orch, re.M).group(1)) == renames[0][2]
    for banned in ("DROP ", "DELETE ", "TRUNCATE"):
        assert banned not in patch.upper()
    assert "UPDATE {CFG} SET pl_name = '{new}' WHERE pl_name = '{old}'" in patch
    assert "SET watermark_id = '{new_id}', src_tbl = '{new}'" in patch
    assert patch.index("Dừng trước khi ghi") < patch.index("_refresh_lock(old)") < patch.index("SET watermark_id = '{new_id}'")
    assert patch.index("_refresh_lock(new)") < patch.index("UPDATE {CFG} SET pl_name")
    assert "Sau khi ghi" in patch and "finally:" in patch and "lock_exec_id = '{LOCK}'" in patch


def test_no_old_cadence_suffix_in_active_surface():
    paths = [p for p in (ROOT / "notebooks").glob("*.ipynb") if p.name != "NB_CREATE_DDL.ipynb"]
    paths += list((ROOT / "pipelines").rglob("*.json")) + [ROOT / "AGENTS.md"]
    hits = [p.relative_to(ROOT).as_posix() for p in paths if OLD_SUFFIX_RE.search(p.read_text(encoding="utf-8"))]
    hits += [p.name for p in (ROOT / "pipelines").iterdir() if OLD_SUFFIX_RE.search(p.name)]
    naming = (ROOT / "docs" / "context" / "02_NAMING_CONVENTION.md").read_text(encoding="utf-8")
    if OLD_SUFFIX_RE.search(naming[naming.index("## 3. Pipeline"):naming.index("## 4.")]):
        hits.append("02_NAMING_CONVENTION.md §3")
    assert hits == []


def test_pl_cadence_dup_key_before_write():
    patch = _cell(_notebook("NB_CREATE_DDL.ipynb"), "plcadpy")
    marker = "GROUP BY pl_name, src_schema, src_tbl, trg_schema, trg_tbl"
    assert marker in patch and "HAVING count(*) > 1" in patch
    assert patch.index(marker) < patch.index("UPDATE {CFG} SET pl_name")
    assert patch.index(marker) < patch.index("_refresh_lock(old)")
    assert patch.index("issues, n_old = _issues(old, new)") < patch.index("đã đổi, không ghi")
    assert patch.count("issues, n_old = _issues(old, new)") == 1


def test_pl_cadence_rename_is_conditional():
    """A new lock id must not be renamed into, and a raced duplicate is reverted."""
    patch = _cell(_notebook("NB_CREATE_DDL.ipynb"), "plcadpy")
    rename_at = patch.index("SET watermark_id = '{new_id}', src_tbl = '{new}'")
    before = patch[patch.rindex("_refresh_lock(old)", 0, rename_at):rename_at]
    assert "SELECT count(*) AS n FROM {WM} WHERE watermark_id = '{new_id}'" in before
    assert "(SELECT count(*)" not in patch
    revert_at = patch.index("SET watermark_id = '{old_id}', src_tbl = '{old}'")
    config_at = patch.index("UPDATE {CFG} SET pl_name")
    assert rename_at < revert_at < config_at
    assert "n_new_after != 1" in patch[rename_at:revert_at]
    assert "for target in (old_id, new_id)" in patch
    assert patch.index("có cả {old_id} và {new_id}") < rename_at

    def rename(rows: list[str], new_exists: bool) -> list[str]:
        if new_exists:
            return list(rows)
        return ["new" if row == "old" else row for row in rows]

    assert rename(["old"], new_exists=True) == ["old"]
    assert rename(["old"], new_exists=False).count("new") == 1
    assert rename(["new"], new_exists=True).count("new") == 1


def test_pl_cadence_rerun_checks_lock():
    patch = _cell(_notebook("NB_CREATE_DDL.ipynb"), "plcadpy")
    done = patch.index('đã đổi, không ghi')
    head = patch[:done]
    assert "watermark_id = '{new_id}' AND src_tbl = '{new}'" in head
    assert "không có đúng 1 cặp" in head
    assert "đang giữ khoá" in head
    assert "INTERVAL {lease} MINUTES" in head
    assert head.index("không có đúng 1 cặp") < done
    recover = head[head.rindex("UPDATE {WM}"):done]
    assert "lock_exec_id = NULL" in recover
    assert "lock_exec_id = '{owner_sql}'" in recover
    assert "for _attempt in range(3)" in head
    assert head.index("for _attempt in range(3)") < head.rindex("UPDATE {WM}") < head.rindex(".collect()")
    assert "vẫn hết hạn sau 3 lần" in head
    assert "DELETE " not in patch.upper()
    lock_update = patch.index("SET lock_exec_id = '{LOCK}'")
    assert patch.rindex("held = True", 0, lock_update) < lock_update
    assert "if failed is None:" in patch[patch.index("finally:"):]


def test_enr_registry_configs_equal_create_ddl():
    initial = _by_id(_initial())
    env_a, env_b = {}, {}
    exec(initial["init_cfg_enr"], env_a)  # noqa: S102
    source = _cell(_notebook("NB_CREATE_DDL.ipynb"), "enrbrzcfgpy")
    exec(source[:source.index("ENR_PIPELINE")], env_b)  # noqa: S102
    assert env_a["TABLE_CONFIGS_ENR"] == env_b["TABLE_CONFIGS_ENR"]


def test_enr_destination_registry_paths():
    initial = _by_id(_initial())
    env: dict = {}
    exec(_marker(initial["init_registry_pure"], "# BEGIN_REGISTRY_PURE", "# END_REGISTRY_PURE"), env)  # noqa: S102
    exec(initial["init_cfg_enr"], env)  # noqa: S102
    rows = env["flatten_table_configs"](env["TABLE_CONFIGS_ENR"], None, "$")
    dest = [row for row in rows if row["trg_tbl"] == "slv_enr_poi_destination"]
    paths = {row["trg_column"]: row["json_path"] for row in dest}
    assert paths["destination_id"] == "destinations.strapi_document_id"
    assert paths["destination_portal_id"] == "destinations.id"
    assert paths["destination_name"] == "destinations.name"
    order = {row["trg_column"]: row["column_order"] for row in dest}
    assert order["destination_portal_id"] == order["destination_id"] + 1


def test_slv_enr_poi_destination_portal_after_id():
    env: dict = {}
    exec(_by_id(_initial())["init_tables"], env)  # noqa: S102
    cols = next(spec["cols"] for spec in env["TABLE_SPECS"] if spec["fq"].endswith("slv_enr_poi_destination"))
    names = [col[0] for col in cols]
    index = names.index("destination_id")
    assert names[index + 1:index + 3] == ["destination_portal_id", "destination_name"]


def test_enr_multi_lang_name_review_registry():
    initial = _by_id(_initial())
    env: dict = {}
    exec(_marker(initial["init_registry_pure"], "# BEGIN_REGISTRY_PURE", "# END_REGISTRY_PURE"), env)  # noqa: S102
    exec(initial["init_cfg_enr"], env)  # noqa: S102
    exec(initial["init_tables"], env)  # noqa: S102
    rows = env["flatten_table_configs"](env["TABLE_CONFIGS_ENR"], None, "$")
    ml = [row for row in rows if row["trg_tbl"] == "slv_enr_poi_info_multi_lang"]
    dest = [row for row in rows if row["trg_tbl"] == "slv_enr_poi_destination"]
    assert len(ml) == 11 and len(dest) == 23 and len(rows) == 34
    by_name = {row["trg_column"]: row for row in ml}
    for name in ("poi_name", "review_summary"):
        assert by_name[name]["json_path"] == name
        assert by_name[name]["data_type"] == "string"
        assert by_name[name]["convert_rule"] == "NONE"
    order = {row["trg_column"]: row["column_order"] for row in ml}
    assert order["poi_name"] == order["translated_at"] + 1
    assert order["review_summary"] == order["translated_at"] + 2
    silver = next(spec["cols"] for spec in env["TABLE_SPECS"] if spec["fq"].endswith("slv_enr_poi_info_multi_lang"))
    silver_names = [col[0] for col in silver]
    anchor = silver_names.index("translated_at")
    assert silver_names[anchor + 1:anchor + 3] == ["poi_name", "review_summary"]
    gold = next(spec["cols"] for spec in env["TABLE_SPECS"] if spec["fq"].endswith("gld_srv_poi_multi_lang"))
    gold_names = [col[0] for col in gold]
    assert gold_names[gold_names.index("local_tips") + 1] == "review_summary"


def test_pmddlpy_self_contained():
    cell = _cell(_notebook("NB_CREATE_DDL.ipynb"), "pmddlpy")
    assert "p_apply" not in cell
    assert "to_bool" not in cell
    assert "CREATE TABLE IF NOT EXISTS" in cell
    assert "Dừng trước khi ghi" in cell
    assert "Sau khi ghi lệch" in cell
    assert "lock_exec_id" not in cell
    tables = _exec_assigns(cell, {
        "AMENITY_COLS", "MAP_COLS", "POLICY_COLS",
        "SECTOR_COLS", "CATEGORY_COLS",
        "DICT_COLS", "TABLE_COLS",
    })["TABLE_COLS"]
    assert len(tables) == 11
    assert sum(fq.startswith("lh_vv_bronze.") for fq in tables) == 5
    assert sum(fq.startswith("lh_vv_silver.") for fq in tables) == 6
    for name in ("amenity", "amenity_map_source", "policy", "business_sector", "business_category"):
        bronze = tables[f"lh_vv_bronze.dbo.brz_pm_{name}"]
        assert tables[f"lh_vv_silver.dbo.slv_pm_{name}"] == bronze
        assert all(nullable for _name, _dtype, nullable in bronze)
    dictionary = tables["lh_vv_silver.dbo.slv_ref_dictionary_amenities"]
    dict_nullability = {name: nullable for name, _dtype, nullable in dictionary[:15]}
    for col in ("category_group_code", "category_group", "amenity_group"):
        assert dict_nullability[col] is True
    for col, is_null in dict_nullability.items():
        if col not in ("category_group_code", "category_group", "amenity_group"):
            assert is_null is False
    assert [nullable for _name, _dtype, nullable in dictionary[15:]] == [True] * 4
    assert cell.count("TBLPROPERTIES") == 1


# --- 20261210-amenity-consumer-cutover -------------------------------------------------------------------

CUT_FQS = (
    "lh_vv_silver.dbo.slv_poi_entity_non_enrich",
    "lh_vv_silver.dbo.slv_poi_amenity",
    "lh_vv_gold.enr.gld_enr_poi_info",
    "lh_vv_gold.dbo.gld_srv_poi_amenity",
)
CUT_EDGES = (
    ("ref_dictionary_amenities", "slv_poi_amenity", 1, 0),
    ("ref_dictionary_place_type", "slv_poi_entity_non_enrich", 1, 0),
    ("slv_poi_amenity", "gld_enr_poi_info", 1, 0),
    ("slv_ref_dictionary_amenities", "slv_poi_entity_non_enrich", 0, 1),
    ("slv_ref_dictionary_amenities", "slv_poi_amenity", 0, 1),
)
CONSUMER_NOTEBOOKS = (
    "NB_SLV_POI_ENTITY_NON_ENRICH.ipynb",
    "NB_SLV_POI_AMENITY.ipynb",
    "NB_ENR_POI_INFO.ipynb",
    "NB_GLD_SRV_POI_AMENITY.ipynb",
    "NB_GLD_SRV_POI_INFO.ipynb",
    "NB_SETUP_LEGACY_GOLD_POI.ipynb",
)


def _code(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.strip().startswith("#"))


def _seed_rows() -> list:
    namespace: dict = {}
    exec(_by_id(_initial())["init_seed_ctrl"], namespace)  # noqa: S102
    return namespace["PIPELINE_CONFIG_ROWS"]


def test_no_ref_dictionary_specs_or_seed():
    specs, _namespace = _specs()
    assert len(specs) == 32
    assert not any(OLD_DICT_RE.search(spec["fq"]) for spec in specs)
    assert any(spec["fq"] == "lh_vv_silver.dbo.slv_ref_dictionary_amenities" for spec in specs)
    initial = _by_id(_initial())
    assert "init_seed_place_type" not in initial and "init_seed_amenity" not in initial
    for cell_id in ("init_plan", "init_seed_write", "init_verify", "init_exit", "init_md", "init_tables"):
        assert not OLD_DICT_RE.search(initial[cell_id]), cell_id
    assert "len(fqs) != 32" in initial["init_plan"]
    ids = [cell.get("id") for cell in _notebook("NB_CREATE_DDL.ipynb")["cells"]]
    assert "dictseedmd" not in ids and "dictseedpy" not in ids


def test_cutover_edge_state_in_seed():
    assert _amcut()["EDGE_SWITCH"] == CUT_EDGES
    enr = "PL_VV_TRANS_SLV_TO_ENR_15M"
    rows = _seed_rows()
    for src, trg, _before, after in CUT_EDGES:
        got = [row for row in rows if row[0] == enr and row[2] == src and row[4] == trg]
        if after == 0:
            assert got == [], (src, trg)
        else:
            assert len(got) == 1 and got[0][5] == 1 and got[0][1] == got[0][3] == "lh_vv_silver.dbo", (src, trg)
    assert not any(OLD_DICT_RE.search(row[2]) or OLD_DICT_RE.search(row[4]) for row in rows)


def test_amcut_cell_contract():
    ddl = _notebook("NB_CREATE_DDL.ipynb")
    ids = [cell.get("id") for cell in ddl["cells"]]
    at = ids.index("pmedgepy")
    assert ids[at + 1:at + 5] == ["amcutmd", "amcutpy", "amdictdropmd", "amdictdroppy"]
    cut = _amcut()
    assert cut["FLOWS"] == ("PL_VV_TRANS_SLV_TO_ENR_15M", "PL_VV_TRANS_SLV_TO_GLD_30M", "PL_VV_TRANS_SLV_TO_GLD_1H")
    assert cut["ENR"] == cut["FLOWS"][0] and cut["LEASE_MINUTES"] == 90
    assert cut["BAK"] == "_bak_20261210"
    assert cut["DICT_FQ"] == "lh_vv_silver.dbo.slv_ref_dictionary_amenities"
    assert cut["WM_TARGETS"] == tuple(fq.rsplit(".", 1)[1] for fq in CUT_FQS)
    assert tuple(cut["TABLE_COLS"]) == CUT_FQS
    assert set(cut["OLD_NAMES"]) == set(CUT_FQS) | set(cut["DROP_ONLY"])
    assert cut["DROP_ONLY"] == ("lh_vv_gold.dbo.gld_init_srv_poi_amenity",)
    assert cut["ADD_COLS"] == {
        "lh_vv_gold.dbo.gld_srv_poi_info": ("business_category_code", "STRING"),
        "lh_vv_gold.dbo.gld_init_srv_poi_info": ("business_category_code", "STRING"),
    }
    for fq, cols in cut["TABLE_COLS"].items():
        assert {name for name, _dtype in cols} != set(cut["OLD_NAMES"][fq]), fq
    cell = _cell(ddl, "amcutpy")
    code = _code(cell)
    # Khoá: lấy theo FLOWS, khi NULL hoặc lease quá hạn (quy tắc lib); nhả trong finally.
    assert "for pl in FLOWS:\n        held[pl] = _acquire(pl)" in code
    assert "AND (lock_exec_id IS NULL OR {EXPIRED_SQL})" in code
    assert 'EXPIRED_SQL = f"coalesce(lock_at < current_timestamp() - INTERVAL {LEASE_MINUTES} MINUTES, true)"' in code
    assert "finally:\n    _release(held)" in code
    assert code.rstrip().endswith("_release(held)")
    # Thứ tự: kiểm tra -> sao lưu -> đổi cạnh -> xoá wm_e__ -> DROP/CREATE -> ALTER -> DROP_ONLY -> hậu kiểm.
    main = code[code.index("held = {}"):]
    order = [
        'raise RuntimeError("Dừng trước khi ghi: "',
        "_backup(fq)",
        'spark.sql(f"UPDATE {CFG} SET is_active',
        'spark.sql(f"DELETE FROM {WM} WHERE {WM_PREFIX_SQL}")',
        'spark.sql(f"DROP TABLE {fq}")',
        "spark.sql(_create_sql(fq, cols))",
        'spark.sql(f"ALTER TABLE {fq} ADD COLUMNS',
        "for fq in DROP_ONLY:\n        if _state",
        "after = _snapshot(pairs)",
    ]
    positions = [main.index(token) for token in order]
    assert positions == sorted(positions)
    assert main.index("held[pl] = _acquire(pl)") < main.index('raise RuntimeError("Dừng trước khi ghi: "')
    # Mỗi lệnh ghi bảng hoặc ctrl ngay sau _refresh() (trừ ghi manifest lên chính backup vừa tạo).
    lines = code.splitlines()
    writes = [i for i, line in enumerate(lines)
              if re.search(r'spark\.sql\((f?"(CREATE TABLE|DROP TABLE|ALTER TABLE|DELETE FROM)|_create_sql)', line)
              and "TBLPROPERTIES" not in line]
    writes += [i for i, line in enumerate(lines) if 'spark.sql(f"UPDATE {CFG}' in line]
    assert len(writes) == 7
    for i in writes:
        assert lines[i - 1].strip() == "_refresh()", lines[i]
    # wm_e__ theo tiền tố chính xác, không LIKE; DROP chỉ hai chỗ trên bảng liệt kê.
    assert "substr(watermark_id, 1, {len(p)}) = '{p}'" in code and 'f"wm_e__{t}__"' in code
    assert "LIKE" not in code.upper().replace("UNLIKE", "")
    assert code.count("DROP TABLE") == 2 and "IF EXISTS" not in code
    for token in ("TRUNCATE", "RESTORE", "columnMapping", "INSERT INTO", "MERGE INTO", 'mode("overwrite")', "replaceWhere"):
        assert token not in code, token
    assert "WHERE pl_name = '{ENR}' AND ({pairs})" in code


def _fn(code, name):
    tree = ast.parse(code)
    return next(ast.unparse(n) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)


def test_amcut_backup_manifest():
    """GATE-001 (D-10): backup chụp đúng version, mang manifest; chỉ dùng khi manifest khớp; kiểm lại ngay trước DROP/ALTER."""
    code = _code(_cell(_notebook("NB_CREATE_DDL.ipynb"), "amcutpy"))
    cut = _exec_assigns(_cell(_notebook("NB_CREATE_DDL.ipynb"), "amcutpy"), {"BAK_KEYS"})
    assert cut["BAK_KEYS"] == ("vv.bak.src_fq", "vv.bak.src_version", "vv.bak.schema_hash", "vv.bak.rows", "vv.bak.attempt")
    backup = _fn(code, "_backup")
    assert "VERSION AS OF {v}" in backup and "SET TBLPROPERTIES" in backup
    assert backup.index("_refresh()") < backup.index("CREATE TABLE") < backup.index("SET TBLPROPERTIES")
    issue = _fn(code, "_bak_issue")
    for token in ("BAK_KEYS", "vv.bak.rows", "vv.bak.schema_hash", "vv.bak.src_version", "_version(fq)", "_schema_hash(fq)"):
        assert token in issue, token
    assert "hashlib.sha256" in _fn(code, "_schema_hash")
    main = code[code.index("held = {}"):]
    for token in ('spark.sql(f"DROP TABLE {fq}")', 'spark.sql(f"ALTER TABLE {fq} ADD COLUMNS'):
        for at in [m.start() for m in re.finditer(re.escape(token), main)]:
            assert main.rfind("_require_bak(fq)", 0, at) > main.rfind("for fq", 0, at), token
    assert "_count(fq + BAK) != _count(fq)" not in code


def test_amcut_lock_release_and_init_tables():
    """GATE-002, GATE-003 (D-10)."""
    code = _code(_cell(_notebook("NB_CREATE_DDL.ipynb"), "amcutpy"))
    release = _fn(code, "_release")
    assert "try:" in release and "except Exception" in release and "errors.append" in release
    assert "lock_exec_id = '{LOCK}'" in release.split("left =", 1)[1] and "raise RuntimeError" in release
    cut = _exec_assigns(_cell(_notebook("NB_CREATE_DDL.ipynb"), "amcutpy"), {"INFO_REQUIRED", "INIT_SET"})
    assert cut["INFO_REQUIRED"] == "lh_vv_gold.dbo.gld_srv_poi_info"
    assert cut["INIT_SET"] == ("lh_vv_gold.dbo.gld_init_srv_poi_info", "lh_vv_gold.dbo.gld_init_srv_poi_amenity")
    assert "if not _exists(INFO_REQUIRED):" in code
    assert "init_absent = all(not _exists(fq) and before[\"backups\"][fq] is None for fq in INIT_SET)" in code
    assert "skipped" not in code and "bỏ qua ADD COLUMN" not in code
    assert "not (fq in INIT_SET and init_absent)" in code


def test_amcut_specs_equal_init_tables():
    specs, namespace = _specs()
    by_fq = {spec["fq"]: spec for spec in specs}
    cut = _amcut()
    env: dict = {}
    cell = _cell(_notebook("NB_CREATE_DDL.ipynb"), "amcutpy")
    tree = ast.parse(cell)
    env["PROPS"] = cut["PROPS"]
    exec(ast.unparse(ast.Module(body=[node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_create_sql"], type_ignores=[])), env)  # noqa: S102
    assert cut["PROPS"] == PROPS
    d13_cols = _d13_init_cols()
    for fq, cols in _cut_init_cols().items():
        if fq in d13_cols:
            # 20261211-d13-label-code-contract: amcutpy là lịch sử với bảng này; init_tables theo d13constpy.
            assert by_fq[fq]["cols"] != cols, fq
            continue
        assert by_fq[fq]["cols"] == cols, fq
        assert env["_create_sql"](fq, [(name, dtype) for name, dtype, _c in cols]) == namespace["create_sql"](by_fq[fq])
    assert cut["TABLE_COLS"]["lh_vv_gold.dbo.gld_srv_poi_amenity"][-1] == OWNER_COL
    amen = [name for name, _dtype in cut["TABLE_COLS"]["lh_vv_silver.dbo.slv_poi_amenity"]]
    assert amen == [name for name, _dtype in cut["TABLE_COLS"]["lh_vv_gold.dbo.gld_srv_poi_amenity"]][:-1]
    for fq in ("lh_vv_silver.dbo.slv_poi_amenity", "lh_vv_gold.dbo.gld_srv_poi_amenity"):
        not_null = [name for name, dtype in cut["TABLE_COLS"][fq] if "NOT NULL" in dtype]
        assert not_null == ["poi_id", "enum_group_code", "enum_code", "lang"]
    for fq in ("lh_vv_silver.dbo.slv_poi_entity_non_enrich", "lh_vv_gold.enr.gld_enr_poi_info"):
        names = [name for name, _dtype in cut["TABLE_COLS"][fq]]
        assert names[names.index("business_category") + 1] == "business_category_code"
        for gone in ("business_category_vi", "category_group", "range_low_min", "range_high_min", "avg_range_min",
                     "candidate_best_time_code", "canonical_candidate", "service_flag"):
            assert gone not in names
    # 20261211-d13-label-code-contract: info không còn business_category_code (D-07, I-3).
    info = [name for name, _dtype, _c in by_fq["lh_vv_gold.dbo.gld_srv_poi_info"]["cols"]]
    assert "business_category_code" not in info
    assert info[info.index("cover_blob_url") + 1] == "row_hash"


def test_amdictdrop_cell_contract():
    cell = _cell(_notebook("NB_CREATE_DDL.ipynb"), "amdictdroppy")
    code = _code(cell)
    env = _exec_assigns(cell, {"ENR", "WID", "BAK", "OLD_DICTS", "OLD_NAMES_T", "NEW_DICT", "CONSUMERS", "EDGE_POST",
                               "BAK_KEYS", "LEASE_MINUTES", "CONSUMER_FQ"})
    cut = _amcut()
    assert env["ENR"] == cut["ENR"] and env["WID"] == f"wm_flow__{cut['ENR']}" and env["BAK"] == cut["BAK"]
    assert env["EDGE_POST"] == tuple((src, trg, after) for src, trg, _before, after in cut["EDGE_SWITCH"])
    assert env["OLD_DICTS"] == ("lh_vv_silver.dbo.ref_dictionary_amenities", "lh_vv_silver.dbo.ref_dictionary_place_type")
    assert env["OLD_NAMES_T"] == tuple(fq.rsplit(".", 1)[1] for fq in env["OLD_DICTS"])
    assert env["NEW_DICT"] == cut["DICT_FQ"].rsplit(".", 1)[1]
    assert env["CONSUMERS"] == ("slv_poi_entity_non_enrich", "slv_poi_amenity")
    assert set(env["CONSUMER_FQ"].values()) <= set(cut["TABLE_COLS"])
    assert env["BAK_KEYS"] == _exec_assigns(_cell(_notebook("NB_CREATE_DDL.ipynb"), "amcutpy"), {"BAK_KEYS"})["BAK_KEYS"]
    assert env["LEASE_MINUTES"] == 90 and "AND (lock_exec_id IS NULL OR {EXPIRED_SQL})" in code
    order = [
        "AND (lock_exec_id IS NULL OR {EXPIRED_SQL})",
        "try:",
        "_post_cutover_runs(trg)",
        'raise RuntimeError("Dừng trước khi ghi: "',
        'spark.sql(f"CREATE TABLE {fq}{BAK} AS SELECT * FROM {fq} VERSION AS OF {v}")',
        "SET TBLPROPERTIES",
        'spark.sql(f"DROP TABLE {fq}")',
        "finally:",
    ]
    main = code[code.index("prev = spark.sql"):]
    positions = [main.index(token) for token in order]
    assert positions == sorted(positions)
    lines = code.splitlines()
    for i, line in enumerate(lines):
        if 'spark.sql(f"CREATE TABLE' in line or 'spark.sql(f"DROP TABLE' in line:
            assert lines[i - 1].strip() == "_refresh()", line
    assert code.count("DROP TABLE") == 1 and "for fq in OLD_DICTS:" in code
    assert main.rfind("_bak_issue(fq)", 0, main.index('spark.sql(f"DROP TABLE {fq}")')) > main.index("SET TBLPROPERTIES")
    assert "_release(prev[\"status\"])" in code[code.index("finally:"):]
    for token in ("TRUNCATE", "DELETE FROM", "UPDATE {CFG}", "INSERT INTO", "MERGE INTO", "LIKE"):
        assert token not in code, token
    assert code.count("ALTER TABLE") == 1 and "ALTER TABLE {fq}{BAK} SET TBLPROPERTIES" in code


def test_amdictdrop_checks_every_post_cutover_success():
    """GATE-005 (D-10): không chọn "lần cuối" theo ended_at; mọi SUCCESS sau khi tạo bảng consumer mới phải đọc từ điển mới."""
    code = _code(_cell(_notebook("NB_CREATE_DDL.ipynb"), "amdictdroppy"))
    runs = _fn(code, "_post_cutover_runs")
    assert "DESCRIBE HISTORY {CONSUMER_FQ[trg]}" in runs and "F.col('version').asc()" in runs
    assert "F.col('status') == 'SUCCESS'" in runs and "F.col('started_at') > F.lit(first['timestamp'])" in runs
    assert "LIMIT" not in runs and "ended_at" not in code
    # GATE-101: lệnh Delta DESCRIBE HISTORY không được nằm trong subquery hay so với TIMESTAMP literal tự định dạng.
    assert not re.search(r"FROM\s*\(\s*DESCRIBE", code, re.I)
    assert "TIMESTAMP '" not in code
    assert "if not rows:" in code and "if bad:" in code
    release = _fn(code, "_release")
    assert "except Exception" in release and "raise RuntimeError" in release


def test_no_consumer_reads_old_dictionaries():
    for name in CONSUMER_NOTEBOOKS:
        for cell in _notebook(name)["cells"]:
            assert not OLD_DICT_RE.search(_text(cell)), (name, cell.get("id"))
    for name in ("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "NB_SLV_POI_AMENITY.ipynb"):
        text = "\n".join(_text(cell) for cell in _notebook(name)["cells"] if cell["cell_type"] == "code")
        assert "slv_ref_dictionary_amenities" in text, name


# 20261211-d13-label-code-contract (architecture §8, §23).
D13_SLV_AMENITY = [
    ("poi_id", "STRING NOT NULL"), ("business_sector", "STRING"), ("enum_group_code", "STRING NOT NULL"),
    ("enum_code", "STRING NOT NULL"), ("lang", "STRING NOT NULL"), ("amenity_group", "STRING"),
    ("enum_label", "STRING"), ("category_group_code", "STRING"), ("category_group", "STRING"),
    ("row_hash", "STRING"), ("created_at", "TIMESTAMP"), ("updated_at", "TIMESTAMP"), ("deleted_at", "TIMESTAMP"),
]
D13_GLD_AMENITY = [
    ("poi_id", "STRING NOT NULL"), ("business_sector", "STRING"), ("category_group", "STRING"),
    ("amenity_group", "STRING NOT NULL"), ("amenity", "STRING NOT NULL"), ("lang", "STRING NOT NULL"),
    ("category_group_label", "STRING"), ("amenity_group_label", "STRING"), ("amenity_label", "STRING"),
    ("row_hash", "STRING"), ("created_at", "TIMESTAMP"), ("updated_at", "TIMESTAMP"), ("deleted_at", "TIMESTAMP"),
]
D13_ML_LABELS = [("business_sector_label", "STRING"), ("business_category_label", "STRING")]


def test_d13_init_tables_target_columns():
    specs, namespace = _specs()
    by_fq = {spec["fq"]: spec for spec in specs}
    ddl = _notebook("NB_CREATE_DDL.ipynb")

    def cols(fq):
        return [(name, dtype) for name, dtype, _c in by_fq[fq]["cols"]]

    assert cols("lh_vv_silver.dbo.slv_poi_amenity") == D13_SLV_AMENITY
    assert cols("lh_vv_gold.dbo.gld_srv_poi_amenity") == D13_GLD_AMENITY + [OWNER_COL]  # D-20
    # multi_lang: danh sách trước D-13 (srvmlrevpy) + 2 nhãn ngay sau review_summary.
    ml_fq = "lh_vv_gold.dbo.gld_srv_poi_multi_lang"
    ml_before = _assign(_cell(ddl, "srvmlrevpy"), "TABLE_COLS")[ml_fq]
    at = [name for name, _dtype in ml_before].index("review_summary") + 1
    # 20261211-d13-label-code-contract D-22: init_tables để poi_id/lang nullable (khớp bảng Fabric); srvmlrevpy là NOT NULL.
    assert ml_before[:2] == [("poi_id", "STRING NOT NULL"), ("lang", "STRING NOT NULL")]
    ml_before = [("poi_id", "STRING"), ("lang", "STRING")] + ml_before[2:]
    assert cols(ml_fq) == ml_before[:at] + D13_ML_LABELS + ml_before[at:] + [OWNER_COL]  # D-20
    # info: danh sách trước D-13 (oldpricepy + amcutpy ADD_COLS) bỏ business_category_code.
    info_fq = "lh_vv_gold.dbo.gld_srv_poi_info"
    info_before = _with_added(info_fq, _assign(_cell(ddl, "oldpricepy"), "TABLE_COLS")[info_fq])
    assert ("business_category_code", "STRING") in info_before
    assert cols(info_fq) == [col for col in info_before if col[0] != "business_category_code"] + [OWNER_COL]  # D-20
    # d13constpy dựng đúng các bảng này (bảng gld_srv_* thêm load_origin cuối), cùng câu CREATE.
    d13 = _d13()
    for fq, expected in _d13_init_cols().items():
        assert by_fq[fq]["cols"] == expected, fq
        assert d13["create_sql"](fq, [(n, t) for n, t, _c in expected]) == namespace["create_sql"](by_fq[fq]), fq
        assert by_fq[fq]["props"] == PROPS and by_fq[fq]["partition"] is None


def test_d13_seed_dictionary_edge_multi_lang():
    rows = _seed_rows()
    gld, silver, gold = "PL_VV_TRANS_SLV_TO_GLD_30M", "lh_vv_silver.dbo", "lh_vv_gold.dbo"
    edge = (gld, silver, "slv_ref_dictionary_amenities", gold, "gld_srv_poi_multi_lang",
            1, 1, "RECOMPUTE", None, None, "NB_GLD_SRV_POI_MULTI_LANG")
    assert rows.count(edge) == 1
    assert [r for r in rows if r[2] == edge[2] and r[4] == edge[4]] == [edge]
    d13 = _d13()
    assert d13["EDGE"] == (gld, edge[2], edge[4])
    # Mẫu payload của d13py: cạnh cùng pl/trg từ EDGE_TEMPLATE_SRC phải có trong seed, cùng schema/mode/nb.
    template = [r for r in rows if r[0] == gld and r[2] == d13["EDGE_TEMPLATE_SRC"] and r[4] == edge[4]]
    assert len(template) == 1
    assert (template[0][1], template[0][3], template[0][7], template[0][10]) == (silver, gold, "RECOMPUTE", edge[10])
    ml_inputs = set(_node_spec_inputs("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild").values())
    assert {r[2] for r in rows if r[4] == "gld_srv_poi_multi_lang" and r[5] == 1} == ml_inputs
    assert {r[0] for r in rows if r[4] == "gld_srv_poi_multi_lang"} == {gld}


def test_enr_poi_info_has_load_origin_and_amcut_unchanged():
    """20261221-legacy-init-gld-enr-poi-info: init_tables gld_enr_poi_info ends with load_origin; amcutpy is untouched."""
    specs, _ns = _specs()
    by_fq = {spec["fq"]: spec for spec in specs}
    assert by_fq[ENR_OWNER_FQ]["cols"][-1] == (*OWNER_COL, None)
    amcut_cols = _amcut()["TABLE_COLS"][ENR_OWNER_FQ]
    assert amcut_cols[-1] != OWNER_COL
    assert [(n, t) for n, t, _c in by_fq[ENR_OWNER_FQ]["cols"]] == list(amcut_cols) + [OWNER_COL]
