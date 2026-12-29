"""Contract checks for slv_poi_entity_non_enrich and its slv_ref_dictionary_amenities lookup. No Spark."""
import ast
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAPPING = ROOT / "docs" / "context" / "3p-google" / "mapping_place_type.md"

SECTOR = {"1": "accommodation", "2": "f_n_b", "3": "spa_n_wellness", "4": "shopping_n_retail",
          "5": "attraction", "6": "vehicle_rental", "7": "other"}
SKIP = {"Partner Portal bổ sung", "Partner Portal Bổ sung", "Fallback", "Không có"}
SECTION_RE = re.compile(r"^#\s+\*\*1\.(\d)")
TOKEN_RE = re.compile(r"[a-z0-9_]+")
ROLES = (("Partner Portal Enum", "partner"), ("Google Place API", "google"), ("(VI)", "vi"),
         ("(EN)", "en"), ("Fabric Enum", "fabric"))
U2_TOKENS = {"national_park", "hiking_area", "church", "hindu_temple", "mosque", "synagogue"}


def _cell(text):
    text = text.replace("**", "").replace("`", "").replace("\xa0", " ").strip()
    return text or None


def parse_mapping(md):
    rows, sector, cols = [], None, None
    for line in md.splitlines():
        m = SECTION_RE.match(line)
        if m:
            sector, cols = SECTOR.get(m.group(1)), None
            continue
        if not line.lstrip().startswith("|"):
            continue
        cells = [_cell(c) for c in line.strip().strip("|").split("|")]
        if all(c is None or set(c) <= {"-"} for c in cells):
            continue
        if any(c and "Google Place API" in c for c in cells):
            cols = {role: i for i, c in enumerate(cells) for key, role in ROLES if c and key in c}
            continue
        if cols is None:
            continue
        get = lambda r: cells[cols[r]] if r in cols else None  # noqa: B023
        en, vi = (get("fabric"), None) if "fabric" in cols else (get("en"), get("vi"))
        partner, google = get("partner"), get("google")
        if partner and partner not in SKIP:
            rows.append(("partner", partner, sector, en, vi))
        if google and google not in SKIP:
            for tok in (t.strip() for t in google.split(",")):
                if tok and not TOKEN_RE.fullmatch(tok):
                    raise ValueError(f"bad token {tok!r} in {sector}")
                if tok:
                    rows.append(("google", tok, sector, en, vi))
    seen, out, conflicts = {}, [], set()
    for r in rows:
        k = r[:2]
        if k not in seen:
            seen[k] = r
            out.append(r)
        elif seen[k] != r:
            conflicts.add(k)
    return out, conflicts


def _nb(name: str) -> str:
    nb = json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))
    return "".join("".join(cell["source"]) for cell in nb["cells"])


def _nb_cell(name: str, cell_id: str) -> str:
    nb = json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))
    for item in nb["cells"]:
        if item.get("id") == cell_id:
            return "".join(item["source"])
    raise AssertionError(cell_id)


def test_seed_conflicts_pinned():
    rows, conflicts = parse_mapping(MAPPING.read_text(encoding="utf-8"))
    assert {place for _source, place in conflicts} == U2_TOKENS
    winners = {place: (sector, en, vi) for source, place, sector, en, vi in rows if source == "google"}
    assert winners["national_park"] == ("attraction", "Nature Reserve", "Khu bảo tồn thiên nhiên")
    assert winners["hiking_area"] == ("attraction", "Nature Reserve", "Khu bảo tồn thiên nhiên")
    for place in ("church", "hindu_temple", "mosque", "synagogue"):
        assert winners[place] == ("attraction", "Religious Site", "Điểm đến tâm linh")


def test_entity_node_contract():
    src = _nb("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb")
    assert 'trg_tbl="slv_poi_entity_non_enrich"' in src
    for role in (
        '"poi": "slv_3p_poi"',
        '"address": "slv_3p_poi_address"',
        '"contact": "slv_3p_poi_contact"',
        '"dict": "slv_ref_dictionary_amenities"',
        '"svc": "slv_pn_business_services"',
        '"i18n": "slv_pn_business_service_i18ns"',
        '"hours": "slv_3p_poi_opening_hours"',
    ):
        assert role in src
    assert "HOURS_COLS" in src
    assert 'pk=("poi_id",)' in src
    assert 'write_mode="MERGE"' in src
    assert 'required_inputs=("poi", "address", "contact", "dict", "svc", "i18n")' in src
    build = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    for name in ("website_url_of", "top_level_text", '"_web.value"', "ESTIMATE_COLS = ()", '"slv_3p_poi_contact: "'):
        assert name in src
    for name in ("_crawled_at", "_event_id", "_first_seen_at", "_last_seen_at"):
        assert name not in build
    assert 'get_json_object("website_urls"' not in src
    assert 'uuid_md5(F.col("id"), F.lit(PARTNER))' in src
    assert '"operation_status"' in src
    assert '== "vi"' in src
    partner = next(item for item in ast.parse(build).body if isinstance(item, ast.FunctionDef) and item.name == "_partner")
    vi = next(
        node for node in partner.body
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "vi" for target in node.targets)
    )
    vi_text = ast.get_source_segment(build, vi)
    assert vi_text and vi_text.startswith("vi = (")
    assert 'F.col("name").alias("_vi_name")' in vi_text
    base = next(
        node for node in partner.body
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "base" for target in node.targets)
    )
    base_text = ast.get_source_segment(build, base)
    assert base_text and 'vi.join(svc, "id", "left")' in base_text
    assert "$.policies.operating_hours" in base_text
    assert "opening_hours_other_source" in build
    assert "partner_opening_hours_null" in build
    assert "subcategory_tags_json" not in src
    assert "posexplode(" in src
    assert "min_by(" in src
    assert '"_pos"' in src
    assert 'F.lit(None).cast("string")' in src
    assert "== GOOGLE" in src
    assert "posexplode_outer" not in src
    assert "explode(" not in src.replace("posexplode(", "")
    assert src.index('F.col("_p")') < src.index('F.col("_m")')


def test_setup_contract():
    src = _nb("NB_SETUP_POI_ENTITY.ipynb")
    assert 'p_apply = "false"' in src
    # 20261210-amenity-consumer-cutover: setup không còn tạo/seed từ điển; chỉ kiểm tra cột consumer cần.
    assert "CREATE TABLE" not in src
    assert "MERGE INTO lh_vv_silver.dbo.ref_dictionary" not in src
    assert "SEED_ROWS" not in src
    assert 'DICT_FQ = "lh_vv_silver.dbo.slv_ref_dictionary_amenities"' in src
    ddl = _nb_cell("NB_SETUP_POI_ENTITY.ipynb", "a1setupddl")
    entity = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    assert set(_assign(entity, "DICT_COLS")) <= set(_assign(ddl, "DICT_COLS"))
    assert "raise ConfigError" in ddl
    edges = src[src.index("# BEGIN_EDGE_PRECHECK"):src.index("with_retry(_write_edges")]
    merge_at = edges.index("MERGE INTO")
    pre = edges[:merge_at]
    match_on = edges[edges.index("ON t.pl_name"):edges.index("WHEN MATCHED")]
    assert "t.src_schema = s.src_schema" in match_on and "t.trg_schema = s.trg_schema" in match_on
    for token in (
        "cạnh active không đúng",
        "còn cạnh active ngoài cạnh chuẩn",
        "slv_poi_entity: còn",
        "slv_poi_amenity: còn cạnh active slv_poi_entity",
        "src_schema = 'lh_vv_silver.dbo'",
        "trg_schema = 'lh_vv_silver.dbo'",
    ):
        assert token in pre
    assert "'slv_poi_amenity'" in edges and "'slv_3p_poi_amenity'" in edges
    assert "<=>" in edges
    assert "src_schema = 'lh_vv_silver.dbo'" in edges
    assert "trg_schema = 'lh_vv_silver.dbo'" in edges
    assert "PL_VV_TRANS_SLV_TO_ENR_15M" in edges
    assert "RECOMPUTE" in edges
    assert "WHEN MATCHED" in edges
    assert "WHEN NOT MATCHED" in edges
    assert "NOT EXISTS" in edges
    assert "pl_name <> 'PL_VV_TRANS_SLV_TO_ENR_15M'" in edges
    assert "is_active = 1" in edges
    assert "priority = 1" in edges
    assert "'slv_3p_poi'" in edges
    assert "'ref_dictionary_place_type'" in edges
    assert "'ref_dictionary_amenities'" in edges
    assert "cạnh active không đúng" in edges
    for name in (
        "slv_3p_poi", "slv_3p_poi_address", "slv_3p_poi_contact", "slv_ref_dictionary_amenities",
        "slv_pn_business_services", "slv_pn_business_service_i18ns",
    ):
        assert f"'{name}'" in edges
    assert "'RETIRE'" in edges
    assert "is_active = 0" in edges
    assert "acquire_flow_lock" in src
    assert "finally:" in src[src.index("acquire_flow_lock"):src.index("release_flow_lock")]
    assert "PL_VV_TRANS_SLV_TO_SLV_1H" not in src
    assert "pl_name IS NULL" in src


def _edge_precheck(notebook: str):
    text = _nb(notebook)
    start = text.index("# BEGIN_EDGE_PRECHECK")
    end = text.index("# END_EDGE_PRECHECK")
    ns: dict = {}
    exec(text[start:end], ns)  # noqa: S102
    return ns["setup_edge_issues"]


def _edge(src_tbl, trg_tbl, **overrides):
    row = {
        "pl_name": "PL_VV_TRANS_SLV_TO_ENR_15M",
        "src_schema": "lh_vv_silver.dbo",
        "src_tbl": src_tbl,
        "trg_schema": "lh_vv_silver.dbo",
        "trg_tbl": trg_tbl,
        "is_active": 1,
    }
    row.update(overrides)
    return row


_ENTITY_UPSERTS = {
    ("slv_3p_poi", "slv_poi_entity_non_enrich"),
    ("slv_3p_poi_address", "slv_poi_entity_non_enrich"),
    ("slv_ref_dictionary_amenities", "slv_poi_entity_non_enrich"),
    ("slv_pn_business_services", "slv_poi_entity_non_enrich"),
    ("slv_pn_business_service_i18ns", "slv_poi_entity_non_enrich"),
    ("slv_3p_poi_contact", "slv_poi_entity_non_enrich"),
    ("slv_3p_poi_amenity", "slv_poi_amenity"),
    ("slv_poi_entity_non_enrich", "slv_poi_amenity"),
    ("slv_ref_dictionary_amenities", "slv_poi_amenity"),
}
_ENTITY_RETIRES = {
    ("slv_3p_poi", "slv_poi_entity"),
    ("ref_dictionary_place_type", "slv_poi_entity"),
    ("slv_poi_entity", "slv_poi_amenity"),
    ("ref_dictionary_place_type", "slv_poi_entity_non_enrich"),
    ("ref_dictionary_amenities", "slv_poi_amenity"),
}
_AMENITY_UPSERTS = {
    ("slv_3p_poi_amenity", "slv_poi_amenity"),
    ("slv_poi_entity_non_enrich", "slv_poi_amenity"),
    ("slv_ref_dictionary_amenities", "slv_poi_amenity"),
}
_AMENITY_RETIRES = {("slv_poi_entity", "slv_poi_amenity"), ("ref_dictionary_amenities", "slv_poi_amenity")}


def test_edge_precheck_blocks_are_identical():
    entity = _nb("NB_SETUP_POI_ENTITY.ipynb")
    amenity = _nb("NB_SETUP_POI_AMENITY.ipynb")
    def block(text):
        return text[text.index("# BEGIN_EDGE_PRECHECK"):text.index("# END_EDGE_PRECHECK")]
    assert block(entity) == block(amenity)


def test_legacy_retire_and_foreign_schema_do_not_block():
    check = _edge_precheck("NB_SETUP_POI_ENTITY.ipynb")
    legacy = [_edge("slv_poi_entity", "slv_poi_amenity")]
    assert check(legacy, _ENTITY_UPSERTS, _ENTITY_RETIRES) == []
    assert check(legacy, _AMENITY_UPSERTS, _AMENITY_RETIRES) == []
    other_owner = [_edge("slv_poi_entity", "slv_poi_amenity", pl_name="OTHER")]
    blocked = check(other_owner, _ENTITY_UPSERTS, _ENTITY_RETIRES)
    assert any("còn cạnh active ngoài cạnh chuẩn" in item for item in blocked)
    wrong_schema = [_edge("slv_poi_entity", "slv_poi_amenity", src_schema="other.dbo")]
    assert check(wrong_schema, _ENTITY_UPSERTS, _ENTITY_RETIRES) == []
    foreign = [_edge(
        "slv_3p_poi", "slv_poi_entity", src_schema="other.dbo", trg_schema="other.dbo",
    )]
    assert check(foreign, _ENTITY_UPSERTS, _ENTITY_RETIRES) == []
    unexpected = [_edge("other_src", "slv_poi_entity")]
    stale = check(unexpected, _ENTITY_UPSERTS, _ENTITY_RETIRES)
    assert any(item.startswith("slv_poi_entity: còn") for item in stale)


def _assign(source: str, name: str):
    tree = ast.parse(source)
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


def _partner_json():
    text = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entityjson")
    ns: dict = {}
    exec(text, ns)  # noqa: S102
    return ns["first_child_value"], ns


def test_partner_json_first():
    first, ns = _partner_json()
    assert first('{"facilities": {"classification": {"main_category": ["Hotel"]}}}', "main_category") == ("Hotel", "OK")
    assert first('{"main_category": ["", "Hostel"]}', "main_category") == ("Hostel", "OK")
    assert first('{"x": {"main_category": "A"}, "main_category": "B"}', "main_category") == ("A", "OK")
    assert first('{"main_category": "", "x": {"main_category": "Later"}}', "main_category") == ("Later", "OK")
    assert first("null", "main_category") == (None, ns["JSON_NULL"])
    assert first(None, "main_category") == (None, ns["JSON_NULL"])
    assert first("{", "main_category") == (None, ns["JSON_INVALID"])
    assert first('{"other": "Hotel"}', "main_category") == (None, ns["JSON_NO_VALUE"])


def test_partner_json_depth():
    first, ns = _partner_json()
    limit = ns["MAX_JSON_DEPTH"]
    ok = '{"k":' * (limit - 1) + '{"main_category": "Hotel"}' + "}" * (limit - 1)
    assert first(ok, "main_category") == ("Hotel", "OK")
    too_deep = '{"k":' * limit + '{"main_category": "Hotel"}' + "}" * limit
    assert first(too_deep, "main_category") == (None, ns["JSON_INVALID"])
    bomb = "[" * 3000 + "]" * 3000
    assert first(bomb, "main_category") == (None, ns["JSON_INVALID"])


CATEGORY_GROUPS = (
    ("Lodging", ("lodging", "hotel", "resort_hotel", "motel", "guest_house", "hostel", "bed_and_breakfast", "resort")),
    ("Main Meals", ("restaurant", "food", "meal_takeaway", "seafood_restaurant", "bistro")),
    ("Light Snacks / Cafe", ("cafe", "bakery", "coffee_shop", "tea_house")),
    ("Heavy Entertainment", ("amusement_park", "theme_park", "water_park", "zoo", "aquarium", "national_park", "hiking_area")),
    ("Light Sightseeing / Culture & Nature", ("tourist_attraction", "museum", "place_of_worship", "beach", "park", "historical_landmark", "pagoda", "church")),
    ("Shopping & Nightlife", ("shopping_mall", "market", "night_market", "bar", "night_club", "souvenir_store")),
)


def _md_tables(md, heading):
    body = md.split(heading, 1)[1]
    stop = re.search(r"^#{1,3} ", body, re.M)
    body = body[:stop.start()] if stop else body
    tables = []
    current = None
    for line in body.splitlines():
        if not line.lstrip().startswith("|"):
            if current:
                tables.append(current)
                current = None
            continue
        cells = [_cell(part) for part in line.strip().strip("|").split("|")]
        if all(part is None or set(part) <= {"-"} for part in cells):
            continue
        if current is None:
            current = []
        current.append(cells)
    if current:
        tables.append(current)
    return tables


def section_1_8_lookup(md):
    table = _md_tables(md, "# **1.8. Category Group**")[0]
    lookup = {}
    groups = []
    for cells in table[1:]:
        group, raw = cells[0], cells[1]
        tokens = tuple(re.findall(r"[a-z0-9_]+", raw))
        groups.append((group, tokens))
        for token in tokens:
            lookup[token] = group
    return groups, lookup


def test_category_group_from_section_1_8():
    md = MAPPING.read_text(encoding="utf-8")
    groups, lookup = section_1_8_lookup(md)
    assert groups == list(CATEGORY_GROUPS)
    assert lookup["pagoda"] == "Light Sightseeing / Culture & Nature"
    assert lookup["night_market"] == "Shopping & Nightlife"
    assert lookup["theme_park"] == "Heavy Entertainment"


def test_no_category_group_function():
    for name in ("NB_SETUP_POI_ENTITY.ipynb", "NB_SETUP_INITIAL_DDL.ipynb"):
        src = _nb(name)
        assert "def category_group" not in src
        assert "with_category_group" not in src


def test_section_1_9_preserved():
    md = MAPPING.read_text(encoding="utf-8")
    for heading in (
        "# **1.9. Category Group Estimation**",
        "## 1.9.1 Để tính candidate_time_to_spend_minutes",
        "## 1.9.2 Để tính candidate_best_time_code và candidate_best_time",
        "## 1.9.3 deterministic_cost_vnd",
    ):
        assert heading in md
    assert "deterministic_cost_vnd = ROUND((price_min + price_max) / 2)" in md


def test_create_ddl_patch():
    nb = json.loads((ROOT / "notebooks" / "NB_CREATE_DDL.ipynb").read_text(encoding="utf-8"))
    ids = [cell.get("id") for cell in nb["cells"]]
    ids = ids[: ids.index("lgpnamepy") + 1]
    assert ids[-10:] == ["enrbrzcfgmd", "enrbrzcfgpy", "enrbrzmd", "enrbrzpy", "enrgldmd", "enrgldpy", "legacyidmd", "legacyidpy", "lgpnamemd", "lgpnamepy"]
    ids = ids[:-10]
    assert ids[-40:-34] == ["enrinfomd", "enrinfopy", "mvpoimd", "mvpoipy", "enrflagmd", "enrflagpy"]
    assert ids[-34:-32] == ["ohpassmd", "ohpasspy"]
    assert ids[-32:-30] == ["peholmd", "peholpy"]
    assert ids[-30:-28] == ["srvpoimd", "srvpoipy"]
    assert ids[-28:-26] == ["srvratemd", "srvratepy"]
    assert ids[-26:-22] == ["mediaddlmd", "mediaddlpy", "amenddlmd", "amenddlpy"]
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
    assert ids[ids.index("entwebpy") - 1] == "entwebmd"
    assert ids.index("entwebpy") < ids.index("enrinfomd")


def test_entity_detail_columns():
    build = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    tree = ast.parse(build)
    google_node = next(item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == "_google")
    partner_node = next(item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == "_partner")
    google = ast.get_source_segment(build, google_node)
    partner = ast.get_source_segment(build, partner_node)
    assert google and partner
    assert '.select("poi_id", *CONTACT_COLS, "phone")' in google
    assert 'F.lit(None).cast("string").alias("email")' in google
    assert 'F.lit(None).cast("string").alias("holiday_exceptions")' in google
    assert "dup_contact" in google  # D-PEH-08: biến của QG, không phải string literal
    assert "$.policies.holiday_exceptions" not in google
    vi = next(
        node for node in partner_node.body
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "vi" for t in node.targets)
    )
    vi_text = ast.get_source_segment(build, vi)
    assert vi_text and vi_text.startswith("vi = (")
    base = next(
        node for node in partner_node.body
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "base" for t in node.targets)
    )
    base_text = ast.get_source_segment(build, base)
    assert base_text
    assert "$.policies.operating_hours" in base_text
    assert "$.policies.holiday_exceptions" in base_text
    assert '"phone": F.col("phone")' in partner
    assert '"email": F.col("email")' in partner
    assert '"holiday_exceptions": F.col("_holiday")' in partner
    assert partner.count('F.col("_holiday")') == 1
    assert "+ HOURS_COLS + DETAIL_COLS" in build
    assert "phone_email_holiday_other_source" in build
    assert "opening_hours_other_source" in build
    assert "partner_opening_hours_null" in build


def test_entity_detail_patch_cell():
    nb = json.loads((ROOT / "notebooks" / "NB_CREATE_DDL.ipynb").read_text(encoding="utf-8"))
    markdown = "".join(next(cell["source"] for cell in nb["cells"] if cell.get("id") == "peholmd"))
    title = "# [THÊM 23/10] 20261023-entity-phone-email-holiday"
    assert markdown.strip() == title
    raw = _nb_cell("NB_CREATE_DDL.ipynb", "peholpy")
    assert raw.startswith(title)
    code = "\n".join(line for line in raw.splitlines() if not line.strip().startswith("#"))
    for token in (
        "DROP", "DELETE", "TRUNCATE", "REPLACE", "RESTORE", "columnMapping",
        " AFTER ", "ALTER COLUMN", "ctrl_mng", "MERGE", "UPDATE", "INSERT",
        "CREATE TABLE", "lock_exec_id",
    ):
        assert token not in code
    entity = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    assert _assign(raw, "NEW_COLS") == tuple((name, "STRING") for name in _assign(entity, "DETAIL_COLS"))
    assert _assign(raw, "ANCHOR") == _assign(entity, "HOURS_COLS")[-1]
    assert raw.count("ALTER TABLE") == 1
    stop, alter, after = (raw.index(token) for token in ("Dừng trước khi ghi", "ALTER TABLE", "Sau khi ghi"))
    assert stop < alter < after
    from test_initial_ddl_contract import _specs

    specs, _namespace = _specs()
    spec = next(item for item in specs if item["fq"] == "lh_vv_silver.dbo.slv_poi_entity_non_enrich")
    names = [name for name, _dtype, _comment in spec["cols"]]
    at = names.index("opening_hours_text")
    assert [name for name, _dtype in _assign(raw, "NEW_COLS")] == names[at + 1:at + 4]
    assert any(cell.get("id") == "nonenrpy" for cell in nb["cells"])
    # 20261210-amenity-consumer-cutover: dictseedmd/dictseedpy (DDL + seed từ điển cũ) đã bỏ khỏi NB_CREATE_DDL.
    assert not any(cell.get("id") in ("dictseedmd", "dictseedpy") for cell in nb["cells"])


def test_partner_website_top_level():
    _first, ns = _partner_json()
    top = ns["top_level_text"]
    assert top('{"website_url": "https://a.example/"}', "website_url") == ("https://a.example/", "OK")
    assert top('{"website_url": ""}', "website_url") == ("", "OK")
    assert top('{"website_url": " x "}', "website_url") == (" x ", "OK")
    for text in (
        '{"website_url": 1}',
        '{"website_url": true}',
        '{"website_url": {"a": 1}}',
        '{"website_url": ["u"]}',
    ):
        assert top(text, "website_url") == (None, "NOT_STRING")
    assert top('{"website_url": null}', "website_url") == (None, "NO_VALUE")
    assert top('{"x": {"website_url": "u"}}', "website_url") == (None, "NO_VALUE")
    assert top('["u"]', "website_url") == (None, "NO_VALUE")
    assert top(None, "website_url") == (None, "NULL_JSON")
    assert top("null", "website_url") == (None, "NULL_JSON")
    assert top("{", "website_url") == (None, "INVALID_JSON")
    assert top("[" * 3000 + "]" * 3000, "website_url") == (None, "INVALID_JSON")


def test_create_ddl_contact_edge_patch():
    src = _nb_cell("NB_CREATE_DDL.ipynb", "entwebpy")
    for token in ("INSERT INTO", "WHERE NOT EXISTS", "'slv_3p_poi_contact'", "wm_flow__", "RECOMPUTE"):
        assert token in src
    for token in ("DROP ", "DELETE FROM", "ALTER TABLE"):
        assert token not in src
    assert src.count("UPDATE ") == 2
    parts = src.split("UPDATE {WM}")
    assert len(parts) == 3
    acquire_where = parts[1].split("WHERE", 1)[1]
    assert "lock_exec_id = '{LOCK}'" not in acquire_where
    assert "lock_exec_id = '{LOCK}'" in parts[2]
    assert "lock_exec_id IS NULL" in parts[1]
    assert "INTERVAL {LEASE_MINUTES} MINUTES" in parts[1]
    assert 'owner["lock_exec_id"] != LOCK' in src
    assert "uuid.uuid4().hex" in src
    assert 'status = "FAILED" if failed else "SUCCESS"' in src
    assert "finally:" in src
    start = src.index("from datetime import timedelta")
    end = src.index('LOCK = "entweb-"')
    ns: dict = {}
    exec(src[start:end], ns)  # noqa: S102
    now = datetime(2026, 10, 20, 16, 0, 0)
    free = ns["lock_is_free"]
    assert free(None, None, now)
    assert free("stale", None, now)
    assert not free("live", now - timedelta(minutes=1), now)
    assert free("stale", now - timedelta(minutes=90), now)
    state = {"owner": None, "lock_at": None}
    assert free(state["owner"], state["lock_at"], now)
    state = {"owner": "A", "lock_at": now}
    assert state["owner"] != "B"
    assert not free(state["owner"], state["lock_at"], now)
    state = {"owner": "old", "lock_at": now - timedelta(minutes=91)}
    assert free(state["owner"], state["lock_at"], now)
    state = {"owner": "new", "lock_at": now}
    assert state["owner"] != "old"


def test_partner_i18n_driving():
    build = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    assert 'vi.join(svc, "id", "left")' in build
    assert 'F.coalesce("_vi_name", "_svc_name")' in build
    assert 'F.coalesce("_vi_am", "_svc_am")' in build
    assert "$.policies.holiday_exceptions" in build
    assert "svc.join(vi, \"id\")." not in build
    assert "không dòng nào có bản i18n vi" not in build
    assert 'ctx.warn("partner_without_service"' in build


# 20261210-amenity-consumer-cutover: entity phân loại bằng slv_ref_dictionary_amenities (is_category = true).


def _code_cells(name: str) -> str:
    nb = json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))
    return "".join("".join(cell["source"]) for cell in nb["cells"] if cell["cell_type"] == "code")


def _func(source: str, name: str) -> str:
    node = next(item for item in ast.parse(source).body if isinstance(item, ast.FunctionDef) and item.name == name)
    text = ast.get_source_segment(source, node)
    assert text
    return text


def test_entity_reads_slv_ref_dictionary_only():
    code = _code_cells("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb")
    assert '"dict": "slv_ref_dictionary_amenities"' in code
    assert "ref_dictionary_place_type" not in code
    assert "ref_dictionary_amenities\"" not in code.replace("slv_ref_dictionary_amenities", "")
    build = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    cols = _assign(build, "DICT_COLS")
    for name in ("source_name", "map_type", "enum_map_value", "enum_group_code", "enum_code", "lang",
                 "is_category", "business_sector_code", "business_sector", "enum_label"):
        assert name in cols
    assert "category_group_code" not in cols
    dictionary = _func(build, "_dictionary")
    assert 'F.col("is_category") & (F.col("lang") == "en")' in dictionary
    assert "ConfigError" in dictionary
    assert '(F.col("map_type") == "gg_type")' in _func(build, "_google")


def test_place_type_value_cases():
    _first, ns = _partner_json()
    value = ns["place_type_value"]
    scan = ns["_place_type_scan"]
    assert ns["CLASSIFICATION"] == "classification"
    assert value('{"facilities": {"main_category": "Hotel"}}', "main_category") == ("Hotel", "OK", 1)
    assert value('{"facilities": {"classification": {"main_category": ["Hotel", "Villa"]}}}',
                 "main_category") == ("Hotel", "OK", 2)
    # Đường dẫn trực tiếp thắng classification.
    assert value('{"f": {"m": "A", "classification": {"m": "B"}}}', "m") == ("A", "OK", 1)
    assert value('{"f": {"m": " Hotel "}}', "m") == (" Hotel ", "OK", 1)
    assert value('{"f": {"m": []}}', "m") == (None, "NOT_STRING", 0)
    assert value('{"f": {"m": [1]}}', "m") == (None, "NOT_STRING", 1)
    assert value('{"f": {"m": 1}}', "m") == (None, "NOT_STRING", 0)
    assert value('{"f": {"m": null}}', "m") == (None, "NO_VALUE", 0)
    assert value('{"f": "x"}', "m") == (None, "NO_VALUE", 0)
    assert value('{"f": {"m": "A"}}', None) == (None, "NO_VALUE", 0)
    assert value('["A"]', "m") == (None, "NO_VALUE", 0)
    assert value(None, "m") == (None, "NULL_JSON", 0)
    assert value("{", "m") == (None, "INVALID_JSON", 0)
    # I-07: policy sections bị bỏ qua; nhiều section duyệt theo thứ tự key tăng dần và bật multi=True.
    assert value('{"policies": {"main_category": "Bad"}, "destination_regulations": {"main_category": "Bad2"}}',
                 "main_category") == (None, "NO_VALUE", 0)
    assert value('{"terms_and_conditions": {"main_category": "Bad"}, "facilities": {"main_category": "Hotel"}}',
                 "main_category") == ("Hotel", "OK", 1)
    assert scan('{"a_sec": {"m": "First"}, "b_sec": {"m": "Second"}}', "m") == ("First", "OK", 1, True)
    assert scan('{"a_sec": {"m": 123}, "b_sec": {"m": "Second"}}', "m") == (None, "NOT_STRING", 0, True)


def test_entity_sector_label_min_before_join():
    build = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    dictionary = _func(build, "_dictionary")
    label = dictionary[dictionary.index("sector_en ="):dictionary.index("return")]
    # D-97: nhãn ngành = min(business_sector) trên mọi dòng en (cả hai is_category), gộp trước join.
    assert 'F.col("lang") == "en"' in label
    assert "is_category" not in label
    assert 'groupBy(F.col("business_sector_code").alias("business_sector"))' in label
    assert 'F.min("business_sector").alias("_sector_label")' in label
    assert "F.broadcast(sector_en)" in dictionary
    for name in ("_google", "_partner_place", "_partner"):
        assert "sector_en" in _func(build, name).splitlines()[0]


def test_entity_no_estimate_or_category_group():
    build = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    assert _assign(build, "ESTIMATE_COLS") == ()
    assert _assign(build, "CATEGORY_COLS") == ("business_sector", "business_category", "business_category_code")
    for token in ("main_category_of", "OTHER_GROUP", "ESTIMATE_TYPES", '"category_group"', "range_low_min",
                  "avg_range_min", "candidate_best_time_code", "canonical_candidate", "business_category_vi"):
        assert token not in build
    assert 'F.col("is_active")' not in build


def test_entity_fallback_rules():
    build = _nb_cell("NB_SLV_POI_ENTITY_NON_ENRICH.ipynb", "b1entitybuild")
    assert _assign(build, "OTHER") == "other"
    google = _func(build, "_google")
    # D-92: không khớp -> ngành google = other; nhãn = nhãn ngành; mã = ngành.
    assert 'F.coalesce(pick("business_sector"), F.lit(OTHER))' in google
    assert 'F.coalesce(pick("business_category"), F.col("_sector_label"), F.lit(OTHER))' in google
    assert 'F.coalesce(pick("business_category_code"), F.col("business_sector"))' in google
    assert "QualityGateError" in google
    partner = _func(build, "_partner")
    assert 'F.coalesce(F.col("_pc.business_category_code"), F.col("business_sector"))' in partner
    assert 'F.coalesce(F.col("_pc.business_category"), F.col("_sector_label"), F.col("business_sector"))' in partner
    for metric in ("partner_place_matched", "partner_place_fallback", "partner_sector_null", "partner_place_multi_section"):
        assert metric in build
    place = _func(build, "_partner_place")
    assert place.count("QualityGateError") >= 2
    assert '"enum_group_code"' in place
    assert "category_group_code" not in place
    assert "category_code_without_label" in build
    assert '("place_type_fallback", "business_category_code <=> business_sector")' in build
    assert "partner_primary_type_unmatched" not in build


def test_setup_entity_edges_switched():
    plan = _nb_cell("NB_SETUP_POI_ENTITY.ipynb", "a1setupplan")
    assert 'DICT_FQ = "lh_vv_silver.dbo.slv_ref_dictionary_amenities"' in plan
    assert '"slv_ref_dictionary_amenities"' in plan
    assert "ref_dictionary_place_type -> slv_poi_entity_non_enrich" in plan
    assert "ref_dictionary_amenities -> slv_poi_amenity" in plan
    nb = json.loads((ROOT / "notebooks" / "NB_SETUP_POI_ENTITY.ipynb").read_text(encoding="utf-8"))
    ids = {cell.get("id") for cell in nb["cells"]}
    assert not ids & {"a1setupseed", "a1setupmerge"}
    edges = _nb_cell("NB_SETUP_POI_ENTITY.ipynb", "a1setupedges")
    for pair in _ENTITY_UPSERTS | _ENTITY_RETIRES:
        assert '("%s", "%s")' % pair in edges
    assert not any(src.startswith("ref_dictionary") for src, _trg in _ENTITY_UPSERTS)
    check = _edge_precheck("NB_SETUP_POI_ENTITY.ipynb")
    old = [_edge("ref_dictionary_place_type", "slv_poi_entity_non_enrich")]
    assert check(old, _ENTITY_UPSERTS, _ENTITY_RETIRES) == []
    assert check([_edge("ref_dictionary_amenities", "slv_poi_amenity")], _AMENITY_UPSERTS, _AMENITY_RETIRES) == []
