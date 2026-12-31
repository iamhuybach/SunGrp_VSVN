"""Serving contract: gold catalog YAML + NodeSpec pk == PostgreSQL DDL == JPA entities. No Spark, no JDK, no Docker."""
import ast
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "services" / "data-serving-service"
ENTITY_DIR = SERVICE / "src" / "main" / "java" / "vn" / "visitvietnam" / "dataserving" / "domain" / "entity"
PG_DDL = ROOT / "sql" / "postgres" / "gld_srv_serve.pg.sql"
GOLD_PREFIX = "lh_vv_gold.dbo.gld_"
CATALOG_GOLD = ROOT / "catalog" / "tables" / "gold"
GOLD_NODES = ROOT / "lakehouse" / "nodes" / "gold"
BUILD_CELLS = {
    "srv_poi_info": ("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild"),
    "srv_poi_multi_lang": ("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild"),
    "srv_poi_amenity": ("NB_GLD_SRV_POI_AMENITY.ipynb", "srvamenitybuild"),
    "srv_poi_media_gallery": ("NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb", "srvgallerybuild"),
    "srv_poi_review": ("NB_GLD_SRV_POI_REVIEW.ipynb", "srvrvbuild"),
}
# Ánh xạ kiểu Fabric -> PostgreSQL theo đầu file gld_srv_serve.pg.sql (decision D-TYPE, D-BIGINT).
GOLD_TO_PG = {
    "STRING": "text", "BOOLEAN": "boolean", "INT": "integer", "BIGINT": "int8",
    "DOUBLE": "double precision", "TIMESTAMP": "timestamp without time zone",
}
GOLD_TO_JAVA = {
    "STRING": "String", "BOOLEAN": "Boolean", "INT": "Integer", "BIGINT": "Long",
    "DOUBLE": "Double", "TIMESTAMP": "LocalDateTime",
}
PG_ONLY = {"ingestion_ts": ("timestamp without time zone", "LocalDateTime")}  # D-3: chỉ PostgreSQL, mọi bảng apps
# 20261216-add-cdn-url-media-gallery (D-01, D-03): các cột PG-only do service upload CDN bên ngoài ghi.
PG_ONLY_BY_TABLE = {
    "srv_poi_info": {
        "cover_cdn_url": ("text", "String"),
        "cover_file_id": ("text", "String"),
        "cover_blur_hash": ("text", "String"),
        "cover_width_px": ("integer", "Integer"),
        "cover_height_px": ("integer", "Integer"),
        "cover_mime_type": ("text", "String"),
    },
    "srv_poi_media_gallery": {
        "width_px": ("integer", "Integer"),
        "height_px": ("integer", "Integer"),
        "cdn_url": ("text", "String"),
        "file_id": ("text", "String"),
        "blur_hash": ("text", "String"),
        "mime_type": ("text", "String"),
    },
}
# 20261211-d13-label-code-contract D-20: cột chủ dòng legacy, cuối mọi bảng gld_srv_poi_* của init_tables; chỉ có ở gold.
GOLD_OWNER = ("load_origin", "STRING")
LEGACY_MAP = "srv_poi_legacy_id_map"


def _notebook(name: str) -> dict:
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _cell_source(name: str, cell_id: str) -> str:
    found = [cell for cell in _notebook(name)["cells"] if cell.get("id") == cell_id]
    assert len(found) == 1, f"{name}: cell {cell_id}"
    return "".join(found[0]["source"])


def _normalize_gold_type(value: str) -> str:
    base = value.upper().replace(" NOT NULL", "").strip()
    return base


def _pg_only_for(name: str) -> dict[str, tuple[str, str]]:
    return {**PG_ONLY, **PG_ONLY_BY_TABLE.get(name, {})}


def gold_tables() -> dict[str, dict]:
    tables: dict[str, dict] = {}
    for path in sorted(CATALOG_GOLD.glob("gld_srv_poi_*.yaml")):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        fq = spec["fq"]
        name = fq[len(GOLD_PREFIX):]
        cols = {col["name"]: _normalize_gold_type(col["spark_type"]) for col in spec["columns"]}
        node_src = (GOLD_NODES / f"gld_{name}.py").read_text(encoding="utf-8")
        tree = ast.parse(node_src)
        spec_call = next(
            node.value for node in ast.walk(tree)
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "SPEC" for t in node.targets)
        )
        kwargs = {kw.arg: ast.literal_eval(kw.value) for kw in spec_call.keywords if kw.arg != "build"}
        tables[name] = {"cols": cols, "pk": tuple(kwargs["pk"])}
    assert set(tables) == set(BUILD_CELLS)
    return tables


def pg_tables() -> dict[str, dict]:
    text = PG_DDL.read_text(encoding="utf-8")
    tables: dict[str, dict] = {}
    for match in re.finditer(r"CREATE TABLE apps\.(\w+) \((.*?)\n\);", text, re.S):
        name, body = match.group(1), match.group(2)
        cols: dict[str, str] = {}
        pk: tuple[str, ...] = ()
        for raw in body.split("\n"):
            line = raw.strip().rstrip(",")
            if not line:
                continue
            if line.upper().startswith("PRIMARY KEY"):
                pk = tuple(item.strip() for item in line[line.index("(") + 1:line.rindex(")")].split(","))
                continue
            col, rest = line.split(" ", 1)
            cols[col] = rest.replace(" NOT NULL", "").strip()
        tables[name] = {"cols": cols, "pk": pk}
    return tables


def entity_tables() -> dict[str, dict]:
    tables: dict[str, dict] = {}
    for path in sorted(ENTITY_DIR.glob("Srv*.java")):
        text = path.read_text(encoding="utf-8")
        table = re.search(r'@Table\(name = "(\w+)", schema = "apps"\)', text)
        assert table, f"{path.name}: @Table(name=..., schema=\"apps\") required"
        cols: dict[str, str] = {}
        pk: list[str] = []
        pending_id = False
        for line in text.splitlines():
            stripped = line.strip()
            if stripped == "@Id":
                pending_id = True
                continue
            column = re.match(r'@Column\(name = "(\w+)"', stripped)
            if column:
                current = column.group(1)
                cols[current] = ""
                if pending_id:
                    pk.append(current)
                    pending_id = False
                continue
            field = re.match(r"private (\w+) (\w+);", stripped)
            if field and cols and not cols[current]:
                cols[current] = field.group(1)
        tables[table.group(1)] = {"cols": cols, "pk": tuple(pk), "id_class": "@IdClass(" in text}
    return tables


def _require_service() -> None:
    if not SERVICE.is_dir():
        pytest.skip("services/data-serving-service not imported yet (CT-3)")


def test_gold_and_pg_columns_and_types_match():
    gold, pg = gold_tables(), pg_tables()
    assert set(gold) == set(pg) - {LEGACY_MAP}
    for name, spec in gold.items():
        pg_only = _pg_only_for(name)
        assert set(pg_only).isdisjoint(spec["cols"]), name
        for col, (pg_type, _java) in pg_only.items():
            assert pg[name]["cols"][col] == pg_type, f"{name}.{col}"
        compared = {c: t for c, t in spec["cols"].items() if c not in _gold_only(name)}
        assert set(compared) == set(pg[name]["cols"]) - set(pg_only), name
        for col, gold_type in compared.items():
            expected = GOLD_TO_PG.get(gold_type)
            if expected is None:
                decimal = re.fullmatch(r"DECIMAL\((\d+),(\d+)\)", gold_type)
                assert decimal, f"{name}.{col}: unmapped gold type {gold_type}"
                expected = f"numeric({decimal.group(1)}, {decimal.group(2)})"
            assert pg[name]["cols"][col] == expected, f"{name}.{col}: {pg[name]['cols'][col]} != {expected}"
        assert pg[name]["pk"] == spec["pk"], f"{name}: pk {pg[name]['pk']} != NodeSpec {spec['pk']}"


def test_entities_match_gold_columns_types_and_keys():
    _require_service()
    gold, entities = gold_tables(), entity_tables()
    assert set(gold) == set(entities) - {LEGACY_MAP}
    for name, spec in gold.items():
        entity = entities[name]
        pg_only = _pg_only_for(name)
        assert set(pg_only).isdisjoint(spec["cols"]), name
        for col, (_pg_type, java_type) in pg_only.items():
            assert entity["cols"][col] == java_type, f"{name}.{col}"
        gold_cols = {c: t for c, t in spec["cols"].items() if c not in _gold_only(name)}
        assert set(entity["cols"]) - set(pg_only) == set(gold_cols), f"{name}: entity columns differ from gold"
        for col, gold_type in gold_cols.items():
            expected = GOLD_TO_JAVA.get(gold_type, "BigDecimal" if gold_type.startswith("DECIMAL(") else None)
            assert entity["cols"][col] == expected, f"{name}.{col}: {entity['cols'][col]} != {expected}"
        assert set(entity["pk"]) == set(spec["pk"]), f"{name}: @Id columns {entity['pk']} != {spec['pk']}"
        assert entity["id_class"] == (len(spec["pk"]) > 1), f"{name}: @IdClass must match composite pk"


AMENITY_ORDER = ["poi_id", "business_sector", "enum_group_code", "enum_code", "lang", "amenity_group", "enum_label"]
# 20261211-d13-label-code-contract (§8): silver thêm 2 cột sau enum_label; gold mã trước, nhãn sau, khoá mới.
SLV_AMENITY_ORDER = AMENITY_ORDER + ["category_group_code", "category_group"]
GLD_AMENITY_ORDER = ["poi_id", "business_sector", "category_group", "amenity_group", "amenity", "lang",
                     "category_group_label", "amenity_group_label", "amenity_label"]
GLD_AMENITY_PK = ("poi_id", "amenity_group", "amenity", "lang")


def _d13() -> dict:
    namespace: dict = {}
    exec(_cell_source("NB_CREATE_DDL.ipynb", "d13constpy"), namespace)  # noqa: S102 - hằng số và hàm thuần
    return namespace


def test_amenity_enum_label_order_across_layers():
    # 20261210-amenity-consumer-cutover: gold spec, amcutpy và PG cùng thứ tự cột; Java là T3.
    # [SỬA 11/12] 20261211-d13-label-code-contract: amcutpy là lịch sử (dạng cũ = d13constpy *_OLD);
    # init_tables, d13constpy *_NEW và PG theo thứ tự D-13.
    namespace: dict = {}
    exec(_cell_source("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), namespace)  # noqa: S102
    amcut = _literal(_cell_source("NB_CREATE_DDL.ipynb", "amcutpy"), "TABLE_COLS")
    d13 = _d13()
    layers = {
        "lh_vv_silver.dbo.slv_poi_amenity": (SLV_AMENITY_ORDER, d13["SLV_AM_OLD"], d13["SLV_AM_NEW"]),
        "lh_vv_gold.dbo.gld_srv_poi_amenity": (GLD_AMENITY_ORDER, d13["AMENITY_OLD"], d13["AMENITY_NEW"]),
    }
    for fq, (order, old, new) in layers.items():
        spec = next(item for item in namespace["TABLE_SPECS"] if item["fq"] == fq)
        assert [col[0] for col in spec["cols"]][:len(order)] == order
        assert [name for name, _t in new][:len(order)] == order
        assert [name for name, _t in amcut[fq]][:len(AMENITY_ORDER)] == AMENITY_ORDER
        assert amcut[fq] == old
    pg = pg_tables()["srv_poi_amenity"]
    assert list(pg["cols"])[:len(GLD_AMENITY_ORDER)] == GLD_AMENITY_ORDER
    assert pg["pk"] == GLD_AMENITY_PK


def test_review_entity_source_name_only():
    _require_service()
    text = (ENTITY_DIR / "SrvPoiReview.java").read_text(encoding="utf-8")
    assert "source_name" in text and '"lang"' not in text and '"source"' not in text


def test_no_flyway_in_service():
    _require_service()
    assert not list(SERVICE.rglob("db/migration"))
    assert "flyway" not in (SERVICE / "pom.xml").read_text(encoding="utf-8").lower()
    for yml in SERVICE.rglob("application*.yml"):
        assert "flyway" not in yml.read_text(encoding="utf-8").lower(), yml


COVER = [("cover_id", "STRING"), ("cover_blob_url", "STRING")]
TECH = ("row_hash", "created_at", "updated_at", "deleted_at")
INFO_SOURCES = ("slv_poi_entity_non_enrich", "slv_enr_poi_destination", "slv_enr_poi_info_multi_lang",
                "slv_3p_poi_rating", "slv_3p_poi_review")
COVER_EDGE = (1, "slv_poi_media_info", "lh_vv_gold.dbo", "gld_srv_poi_info", "RECOMPUTE", "NB_GLD_SRV_POI_INFO", 1)
GOLD_ONLY = {
    "srv_poi_info": {"old_address", "price_level", "price_min", "price_max"},
    "srv_poi_multi_lang": {"story", "local_tips", "review_summary"},
}


def _gold_only(name: str) -> set:
    """Cột chỉ có ở gold: GOLD_ONLY của bảng + load_origin (D-20, mọi bảng)."""
    return GOLD_ONLY.get(name, set()) | {GOLD_OWNER[0]}


OLDPRICE_INFO = {("old_address", "STRING"), ("price_level", "INT"), ("price_min", "DECIMAL(18,2)"), ("price_max", "DECIMAL(18,2)")}


def _literal(source: str, name: str):
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == name for t in n.targets))
    return ast.literal_eval(node.value)


def _code(source: str) -> str:
    return "\n".join(line for line in source.splitlines() if not line.strip().startswith("#"))


def _info_spec() -> dict:
    tree = ast.parse(_cell_source("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild"))
    call = next(n.value for n in ast.walk(tree)
                if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "SPEC" for t in n.targets))
    return {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords if kw.arg != "build"}


def _with_category_code(cols):
    # 20261210-amenity-consumer-cutover: amcutpy ADD COLUMN business_category_code trước cột kỹ thuật.
    add = tuple(_literal(_cell_source("NB_CREATE_DDL.ipynb", "amcutpy"), "ADD_COLS")["lh_vv_gold.dbo.gld_srv_poi_info"])
    cols = list(cols)
    at = [name for name, _dtype in cols].index("row_hash")
    return cols[:at] + [add] + cols[at:]


def test_info_cover_patch_cell():
    ids = [cell.get("id") for cell in _notebook("NB_CREATE_DDL.ipynb")["cells"]]
    ids = ids[: ids.index("lgpnamepy") + 1]
    assert ids[-10:] == ["enrbrzcfgmd", "enrbrzcfgpy", "enrbrzmd", "enrbrzpy", "enrgldmd", "enrgldpy", "legacyidmd", "legacyidpy", "lgpnamemd", "lgpnamepy"]
    ids = ids[:-10]
    assert ids[-8:-6] == ["srvcovermd", "srvcoverpy"]
    assert ids[-6:-4] == ["poidestmd", "poidestpy"]
    assert ids[-4:-2] == ["enrmergemd", "enrmergepy"]
    assert ids[-2:] == ["srvactivemd", "srvactivepy"]
    patch = _cell_source("NB_CREATE_DDL.ipynb", "srvcoverpy")
    base = _literal(_cell_source("NB_CREATE_DDL.ipynb", "srvratepy"), "INFO_COLS")
    at = [name for name, _dtype in base].index("review_count") + 1
    assert _literal(patch, "INFO_NEW_COLS") == COVER
    assert _literal(patch, "INFO_COLS") == base[:at] + COVER + base[at:]
    assert _literal(patch, "EDGES_ON") == [COVER_EDGE]
    assert _literal(patch, "EDGES_KEEP") == INFO_SOURCES
    assert _literal(patch, "PL") == _literal(_cell_source("NB_CREATE_DDL.ipynb", "plcadpy"), "RENAMES")[1][1]
    order = ["held = True", "Dừng trước khi ghi", "ALTER TABLE", "INSERT INTO {CFG}", "Sau khi ghi", "finally:"]
    assert [patch.index(t) for t in order] == sorted(patch.index(t) for t in order)
    code = _code(patch)
    for token in ("DROP", "DELETE", "TRUNCATE", "UPDATE {CFG}", "REPLACE", "RESTORE", "columnMapping", "_30P"):
        assert token not in code
    assert code.count("ALTER TABLE") == 1 and " AFTER " in code
    calls = [m.start() for m in re.finditer(r"(?m)^\s*_refresh_lock\(\)", patch)]
    alter, insert = patch.index("ALTER TABLE"), patch.index("INSERT INTO {CFG}")
    assert len(calls) == 2 and calls[0] < alter < calls[1] < insert
    assert "LEASE_MINUTES = 90" in patch and "lock_exec_id = '{LOCK}'" in patch
    assert "raise failed from cleanup_exc" in patch


def test_info_cover_build_rule():
    source = _cell_source("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild")
    code = _code(source)
    # 20261211-d13-label-code-contract: business_category_code không còn cuối OUT_COLS (I-3).
    assert _literal(source, "OUT_COLS")[-2:] == ("cover_id", "cover_blob_url")
    assert "business_category_code" not in _literal(source, "OUT_COLS")
    assert _literal(source, "COVER_COLS") == ("poi_id", "media_id", "blob_url", "is_cover")
    assert 'md = ctx.input("media")' in code
    assert '.where(F.col("is_cover"))' in code
    assert 'F.col("media_id").alias("cover_id")' in code
    assert 'F.col("blob_url").alias("cover_blob_url")' in code
    assert 'join(cover, "poi_id", "left")' in code
    assert "có hơn một cover" in code
    for token in ("with_cover", "row_number", "lh_vv_gold", "deleted"):
        assert token not in code
    spec = _info_spec()
    assert spec["pk"] == ("poi_id",) and spec["write_mode"] == "MERGE"
    assert spec["required_inputs"] == ("entity",)
    assert spec["inputs"]["media"] == "slv_poi_media_info"
    assert tuple(v for k, v in spec["inputs"].items() if k not in ("media", "price")) == INFO_SOURCES
    assert spec["inputs"]["price"] == "slv_3p_poi_price"


def test_info_cover_seed_and_init_ddl():
    seed: dict = {}
    exec(_cell_source("NB_SETUP_INITIAL_DDL.ipynb", "init_seed_ctrl"), seed)  # noqa: S102
    rows = [r for r in seed["PIPELINE_CONFIG_ROWS"] if r[4] == "gld_srv_poi_info"]
    all_rows = seed["PIPELINE_CONFIG_ROWS"]
    price_at = next(
        index for index, row in enumerate(all_rows)
        if row[2] == "slv_3p_poi_price" and row[4] == "gld_srv_poi_info"
    )
    assert all_rows[price_at - 1:price_at + 1] == [
        (seed["_GLD30"], seed["_S"], "slv_poi_media_info", seed["_G"], "gld_srv_poi_info",
         1, 1, "RECOMPUTE", None, None, "NB_GLD_SRV_POI_INFO"),
        (seed["_GLD30"], seed["_S"], "slv_3p_poi_price", seed["_G"], "gld_srv_poi_info",
         1, 1, "RECOMPUTE", None, None, "NB_GLD_SRV_POI_INFO"),
    ]
    assert all_rows[price_at + 1][4] == "slv_pn_product_sale"
    assert sorted(r[2] for r in rows if r[5] == 1) == sorted(_info_spec()["inputs"].values())
    assert {r[0] for r in rows} == {"PL_VV_TRANS_SLV_TO_GLD_30M"}
    init: dict = {}
    exec(_cell_source("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    spec = next(s for s in init["TABLE_SPECS"] if s["fq"] == "lh_vv_gold.dbo.gld_srv_poi_info")
    active = _literal(_cell_source("NB_CREATE_DDL.ipynb", "srvactivepy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_info"]
    info = _literal(_cell_source("NB_CREATE_DDL.ipynb", "oldpricepy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_info"]
    # 20261211-d13-label-code-contract: dạng trước D-13 (oldpricepy + amcutpy ADD_COLS) = d13constpy INFO_OLD;
    # init_tables = oldpricepy (business_category_code đã bỏ).
    assert _d13()["INFO_OLD"][:-1] == _with_category_code(info)
    assert [(c[0], c[1]) for c in spec["cols"]] == info + [GOLD_OWNER]  # D-20
    assert [c for c in info if c not in OLDPRICE_INFO] == active
    cover = _literal(_cell_source("NB_CREATE_DDL.ipynb", "srvcoverpy"), "INFO_COLS")
    poidest_info = _literal(_cell_source("NB_CREATE_DDL.ipynb", "poidestpy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_info"]
    at = [name for name, _dtype in cover].index("destination_id") + 1
    assert poidest_info == cover[:at] + [("destination_name", "STRING")] + cover[at:]
    book = [name for name, _dtype in poidest_info].index("is_bookable") + 1
    assert active == poidest_info[:book] + [("is_active", "BOOLEAN")] + poidest_info[book:]
    out = _literal(_cell_source("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild"), "OUT_COLS")
    assert list(out) + list(TECH) + [GOLD_OWNER[0]] == [c[0] for c in spec["cols"]]


def test_info_cover_mapping_and_pg_ddl():
    text = (ROOT / "docs" / "context" / "mapping_gld_srv_poi_info.md").read_text(encoding="utf-8")
    table = text.split("### 1.2. Field Mapping", 1)[1].split("### 1.3", 1)[0]
    rows = {line.split("|")[4].strip(): line for line in table.splitlines() if line.startswith("|")}
    assert "slv_poi_media_info.media_id" in rows["cover_id"] and "is_cover" in rows["cover_id"]
    assert "slv_poi_media_info.blob_url" in rows["cover_blob_url"]
    handling = text.split("### 1.1. Xử lý", 1)[1].split("### 1.2", 1)[0]
    assert "`media` = `slv_poi_media_info`" in handling and "cover_matched" in handling
    pg = PG_DDL.read_text(encoding="utf-8")
    body = re.search(r"CREATE TABLE apps\.srv_poi_info \((.*?)\n\);", pg, re.S).group(1)
    assert "    review_count integer,\n    cover_id text,\n    cover_blob_url text,\n" in body
    assert not re.search(r"(?m)^\s*ALTER\s", pg)


def test_destination_name_patch_cell():
    ids = [cell.get("id") for cell in _notebook("NB_CREATE_DDL.ipynb")["cells"]]
    ids = ids[: ids.index("lgpnamepy") + 1]
    assert ids[-10:] == ["enrbrzcfgmd", "enrbrzcfgpy", "enrbrzmd", "enrbrzpy", "enrgldmd", "enrgldpy", "legacyidmd", "legacyidpy", "lgpnamemd", "lgpnamepy"]
    ids = ids[:-10]
    assert ids[-6:-4] == ["poidestmd", "poidestpy"]
    assert ids[-4:-2] == ["enrmergemd", "enrmergepy"]
    assert ids[-2:] == ["srvactivemd", "srvactivepy"]
    patch = _cell_source("NB_CREATE_DDL.ipynb", "poidestpy")
    tables = _literal(patch, "TABLE_COLS")
    new_cols = _literal(patch, "NEW_COLS")
    assert new_cols["lh_vv_silver.dbo.slv_enr_poi_destination"] == ("destination_name", "STRING")
    assert new_cols["lh_vv_gold.dbo.gld_srv_poi_info"] == ("destination_name", "STRING")
    assert new_cols["lh_vv_gold.dbo.gld_srv_poi_review"] == ("source_name", "STRING")
    info = tables["lh_vv_gold.dbo.gld_srv_poi_info"]
    names = [name for name, _dtype in info]
    assert names[names.index("destination_id") + 1] == "destination_name"
    review = tables["lh_vv_gold.dbo.gld_srv_poi_review"]
    review_names = [name for name, _dtype in review]
    assert review_names[review_names.index("author_name") + 1] == "source_name"
    dest = tables["lh_vv_silver.dbo.slv_enr_poi_destination"]
    assert dest[-2:] == [("lng", "DOUBLE"), ("destination_name", "STRING")]
    assert _literal(patch, "PL") == _literal(_cell_source("NB_CREATE_DDL.ipynb", "plcadpy"), "RENAMES")[1][1]
    order = ["held = True", "Dừng trước khi ghi", "_refresh_lock()", "ADD COLUMNS", "Sau khi ghi", "finally:"]
    assert [patch.index(token) for token in order] == sorted(patch.index(token) for token in order)
    code = _code(patch)
    for token in ("DROP", "DELETE", "TRUNCATE", "REPLACE", "RESTORE", "columnMapping", "INSERT", "UPDATE {CFG}"):
        assert token not in code
    assert code.count("ADD COLUMNS") == 1 and " AFTER " in code
    assert "LEASE_MINUTES = 90" in patch and "lock_exec_id = '{LOCK}'" in patch
    assert "raise failed from cleanup_exc" in patch


def test_destination_name_and_review_source_across_layers():
    _require_service()
    tables = _literal(_cell_source("NB_CREATE_DDL.ipynb", "poidestpy"), "TABLE_COLS")
    # 20261211-d13-label-code-contract: info = oldpricepy (D-13 bỏ cột business_category_code của amcutpy).
    tables["lh_vv_gold.dbo.gld_srv_poi_info"] = _literal(
        _cell_source("NB_CREATE_DDL.ipynb", "oldpricepy"), "TABLE_COLS")["lh_vv_gold.dbo.gld_srv_poi_info"]
    init: dict = {}
    exec(_cell_source("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    moved = {"lh_vv_silver.dbo.slv_enr_poi_destination"}
    for fq, cols in tables.items():
        if fq in moved:
            continue
        spec = next(item for item in init["TABLE_SPECS"] if item["fq"] == fq)
        owner = [GOLD_OWNER] if fq.startswith(GOLD_PREFIX + "srv_poi_") else []  # D-20
        assert [(c[0], c[1]) for c in spec["cols"]] == list(cols) + owner
    dest_names = [c[0] for c in next(item["cols"] for item in init["TABLE_SPECS"]
                                     if item["fq"] == "lh_vv_silver.dbo.slv_enr_poi_destination")]
    assert "street" not in dest_names
    assert "source_name" in dest_names and "formatted_address" in dest_names
    pg = PG_DDL.read_text(encoding="utf-8")
    info = re.search(r"CREATE TABLE apps\.srv_poi_info \((.*?)\n\);", pg, re.S).group(1)
    review = re.search(r"CREATE TABLE apps\.srv_poi_review \((.*?)\n\);", pg, re.S).group(1)
    assert "    destination_id text,\n    destination_portal_id text,\n    destination_name text,\n" in info
    assert "    author_name text,\n    source_name text,\n" in review
    poi = (ENTITY_DIR / "SrvPoiInfo.java").read_text(encoding="utf-8")
    rev = (ENTITY_DIR / "SrvPoiReview.java").read_text(encoding="utf-8")
    assert (
        poi.index('@Column(name = "destination_id")')
        < poi.index('@Column(name = "destination_portal_id")')
        < poi.index('@Column(name = "destination_name")')
    )
    assert rev.index('@Column(name = "author_name")') < rev.index('@Column(name = "source_name")')


def test_pg_only_ingestion_ts_and_is_active_positions():
    _require_service()
    pg, entities = pg_tables(), entity_tables()
    assert set(pg) == set(entities)
    for name in pg:
        pg_names = list(pg[name]["cols"])
        entity_names = list(entities[name]["cols"])
        if "deleted_at" in pg[name]["cols"]:
            assert pg_names[pg_names.index("deleted_at") + 1] == "ingestion_ts", name
            assert entity_names[entity_names.index("deleted_at") + 1] == "ingestion_ts", name
        else:
            assert pg_names[-1] == "ingestion_ts", name
            assert entity_names[-1] == "ingestion_ts", name
    info_pg = list(pg["srv_poi_info"]["cols"])
    info_entity = list(entities["srv_poi_info"]["cols"])
    assert info_pg[info_pg.index("is_bookable") + 1] == "is_active"
    assert pg["srv_poi_info"]["cols"]["is_active"] == "boolean"
    assert info_entity[info_entity.index("is_bookable") + 1] == "is_active"
    assert entities["srv_poi_info"]["cols"]["is_active"] == "Boolean"
    init: dict = {}
    exec(_cell_source("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), init)  # noqa: S102
    spec = next(item for item in init["TABLE_SPECS"] if item["fq"] == "lh_vv_gold.dbo.gld_srv_poi_info")
    gold_names = [col[0] for col in spec["cols"]]
    assert gold_names[gold_names.index("is_bookable") + 1] == "is_active"
    out = _literal(_cell_source("NB_GLD_SRV_POI_INFO.ipynb", "srvinfobuild"), "OUT_COLS")
    assert out[out.index("is_bookable") + 1] == "is_active"


def test_new_columns_stay_out_of_api():
    _require_service()
    banned = ("is_active", "isActive", "ingestion_ts", "ingestionTs", "file_key", "fileKey", "getBlobUrl", "getCoverBlobUrl")
    java = SERVICE / "src" / "main" / "java" / "vn" / "visitvietnam" / "dataserving"
    for folder in ("api", "service"):
        for path in (java / folder).rglob("*"):
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                for token in banned:
                    assert token not in text, f"{path}: {token}"
    for path in (ROOT / "notebooks").glob("*.ipynb"):
        assert "ingestion_ts" not in path.read_text(encoding="utf-8"), path
    for path in (ROOT / "docs" / "context" / "api-mapping").glob("*.md"):
        assert "ingestion_ts" not in path.read_text(encoding="utf-8"), path
    poi_docs = ROOT / "docs" / "poi-serving-api"
    if poi_docs.is_dir():
        for path in poi_docs.rglob("*"):
            if path.is_file():
                assert "ingestion_ts" not in path.read_text(encoding="utf-8"), path


def test_gallery_column_order_inv_h():
    _require_service()
    expected = [
        "media_id", "poi_id", "source_name", "photo_api_uri", "display_order",
        "width_px", "height_px", "photographer", "blob_url",
        "cdn_url", "file_id", "blur_hash", "mime_type", "thumbnail_url",
        "is_cover", "is_active", "row_hash", "created_at", "updated_at", "deleted_at", "ingestion_ts",
    ]
    assert list(pg_tables()["srv_poi_media_gallery"]["cols"]) == expected
    assert list(entity_tables()["srv_poi_media_gallery"]["cols"]) == expected
    spec = yaml.safe_load((CATALOG_GOLD / "gld_srv_poi_media_gallery.yaml").read_text(encoding="utf-8"))
    assert [c["name"] for c in spec["postgres_serving"]["columns"]] == expected


def test_legacy_id_map_matches_gold_map_cols():
    _require_service()
    cols = _literal(_cell_source("NB_CREATE_DDL.ipynb", "legacyidpy"), "MAP_COLS")
    by_name = {name: typ for name, typ in cols}
    kept = (
        "legacy_poi_id", "lang", "legacy_ingestion_source", "source_id", "source_name",
        "poi_id", "poi_id_status",
    )
    pg = pg_tables()[LEGACY_MAP]
    entity = entity_tables()[LEGACY_MAP]
    assert list(pg["cols"]) == [*kept, "ingestion_ts"]
    assert list(entity["cols"]) == [*kept, "ingestion_ts"]
    for name in kept:
        gold_type = _normalize_gold_type(by_name[name])
        assert pg["cols"][name] == GOLD_TO_PG[gold_type], name
        assert entity["cols"][name] == GOLD_TO_JAVA[gold_type], name
    assert pg["cols"]["ingestion_ts"] == PG_ONLY["ingestion_ts"][0]
    assert entity["cols"]["ingestion_ts"] == PG_ONLY["ingestion_ts"][1]
    assert pg["pk"] == ("legacy_poi_id",)
    assert entity["pk"] == ("legacy_poi_id",)
    assert entity["id_class"] is False
    ddl = PG_DDL.read_text(encoding="utf-8")
    assert "legacy_poi_id text NOT NULL" in ddl
    assert "poi_id_status text NOT NULL" in ddl
    entity_src = (ENTITY_DIR / "SrvPoiLegacyIdMap.java").read_text(encoding="utf-8")
    assert '@Column(name = "legacy_poi_id", nullable = false)' in entity_src
    assert '@Column(name = "poi_id_status", nullable = false)' in entity_src
    assert 'write_insert_only(MAP_FQ, map_src.select(*id_cols), ("legacy_poi_id",)' in _cell_source(
        "NB_SETUP_LEGACY_GOLD_POI.ipynb", "lgpmain")


def test_multi_lang_poi_name_across_layers():
    namespace: dict = {}
    exec(_cell_source("NB_SETUP_INITIAL_DDL.ipynb", "init_tables"), namespace)  # noqa: S102
    spec = next(item for item in namespace["TABLE_SPECS"] if item["fq"] == "lh_vv_gold.dbo.gld_srv_poi_multi_lang")
    names = [col[0] for col in spec["cols"]]
    assert names[names.index("lang") + 1] == "poi_name"
    assert spec["cols"][names.index("poi_name")][1] == "STRING"
    source = _cell_source("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    assert _literal(source, "OUT_COLS")[2] == "poi_name"
    assert "poi_name" in _literal(source, "ML_COLS")
    assert 'F.when(partner, F.coalesce(_text("_name"), F.col("poi_name"))).when(google, F.col("poi_name"))' in source
    assert '_text("_name").alias("poi_name")' in source
    assert 'F.when(google | partner, F.col("review_summary"))' in source
    assert 'F.lit(None).alias("review_summary")' in source
    pg = PG_DDL.read_text(encoding="utf-8")
    assert "    lang text NOT NULL,\n    poi_name text,\n" in pg
    assert "ADD COLUMN poi_name text" in pg
    if SERVICE.is_dir():
        entity = (ENTITY_DIR / "SrvPoiMultiLang.java").read_text(encoding="utf-8")
        assert entity.index('@Column(name = "lang", nullable = false)') < entity.index('@Column(name = "poi_name")')
        java = SERVICE / "src" / "main" / "java" / "vn" / "visitvietnam" / "dataserving"
        for folder in ("service", "api"):
            for path in (java / folder).rglob("*.java"):
                assert "SrvPoiMultiLang::getPoiName" not in path.read_text(encoding="utf-8")


def test_gold_only_columns_stay_out_of_serving():
    gold, pg = gold_tables(), pg_tables()
    for name, cols in GOLD_ONLY.items():
        assert cols <= set(gold[name]["cols"])
        assert cols.isdisjoint(pg[name]["cols"])
    for name, spec in gold.items():  # D-20: load_origin cuối mọi bảng gold, không lên apps
        assert list(spec["cols"])[-1] == GOLD_OWNER[0] and spec["cols"][GOLD_OWNER[0]] == GOLD_OWNER[1], name
        assert GOLD_OWNER[0] not in pg[name]["cols"], name
    if SERVICE.is_dir():
        entities = entity_tables()
        for name, cols in GOLD_ONLY.items():
            assert cols.isdisjoint(entities[name]["cols"])
        for name in gold:
            assert GOLD_OWNER[0] not in entities[name]["cols"], name


def test_destination_portal_id_across_serving_layers():
    text = (ROOT / "docs" / "context" / "mapping_gld_srv_poi_info.md").read_text(encoding="utf-8")
    assert "destination_portal_id" in text
    gold = gold_tables()
    assert gold["srv_poi_info"]["cols"]["destination_portal_id"] == "STRING"
    for name, spec in gold.items():
        if name != "srv_poi_info":
            assert "destination_portal_id" not in spec["cols"], name
    pg = pg_tables()
    assert pg["srv_poi_info"]["cols"]["destination_portal_id"] == "text"
    for name, spec in pg.items():
        if name != "srv_poi_info":
            assert "destination_portal_id" not in spec["cols"], name
    if SERVICE.is_dir():
        entities = entity_tables()
        assert entities["srv_poi_info"]["cols"]["destination_portal_id"] == "String"
        for name, spec in entities.items():
            if name != "srv_poi_info":
                assert "destination_portal_id" not in spec["cols"], name
    node_src = (GOLD_NODES / "gld_srv_poi_info.py").read_text(encoding="utf-8")
    dest_cols = _literal(node_src, "DEST_COLS")
    out_cols = _literal(node_src, "OUT_COLS")
    assert dest_cols[2:5] == ("destination_id", "destination_portal_id", "destination_name")
    assert out_cols[out_cols.index("destination_id"):out_cols.index("destination_id") + 3] == (
        "destination_id", "destination_portal_id", "destination_name",
    )
    assert "destination_portal_id" not in _literal(node_src, "ENTITY_OUT_COLS")
    silver_yaml = yaml.safe_load((ROOT / "catalog" / "tables" / "silver" / "slv_enr_poi_destination.yaml").read_text(encoding="utf-8"))
    silver_portal = next((col for col in silver_yaml["columns"] if col["name"] == "destination_portal_id"), None)
    assert silver_portal is not None and silver_portal["spark_type"] == "STRING" and silver_portal["nullable"] is True
    assert GOLD_ONLY == {
        "srv_poi_info": {"old_address", "price_level", "price_min", "price_max"},
        "srv_poi_multi_lang": {"story", "local_tips", "review_summary"},
    }


def test_booking_fields_and_source_id_across_layers():
    booking = ("booking_status", "booking_method", "booking_url")
    reg = yaml.safe_load((ROOT / "catalog" / "registry" / "partner" / "slv_pn_business_services.yaml").read_text(encoding="utf-8"))
    assert tuple(reg["columns"][-3:]) == booking
    assert "booking_url" in reg["toast_columns"]

    ent_yaml = yaml.safe_load((ROOT / "catalog" / "tables" / "silver" / "slv_poi_entity_non_enrich.yaml").read_text(encoding="utf-8"))
    ent_names = [c["name"] for c in ent_yaml["columns"]]
    assert tuple(ent_names[ent_names.index("holiday_exceptions") + 1:ent_names.index("row_hash")]) == (*booking, "partner_id")

    ent_src = (ROOT / "lakehouse" / "nodes" / "silver" / "slv_poi_entity_non_enrich.py").read_text(encoding="utf-8")
    assert _literal(ent_src, "BOOKING_COLS") == booking
    assert "booking_other_source" in ent_src
    assert "booking_toast_sentinel" in ent_src

    enr_yaml = yaml.safe_load((ROOT / "catalog" / "tables" / "gold" / "gld_enr_poi_info.yaml").read_text(encoding="utf-8"))
    assert "postgres_serving" not in enr_yaml
    enr_names = [c["name"] for c in enr_yaml["columns"]]
    assert tuple(enr_names[enr_names.index("is_enriched_destination") + 1:enr_names.index("created_at")]) == booking

    enr_src = (ROOT / "lakehouse" / "nodes" / "enrich" / "enr_poi_info.py").read_text(encoding="utf-8")
    assert all(c in _literal(enr_src, "REQUIRED_COLS")["entity"] for c in booking)
    assert "booking_not_partner" in enr_src

    gold = gold_tables()
    assert gold["srv_poi_info"]["cols"]["source_id"] == "STRING"
    for col in booking:
        assert gold["srv_poi_info"]["cols"][col] == "STRING"

    info_yaml = yaml.safe_load((CATALOG_GOLD / "gld_srv_poi_info.yaml").read_text(encoding="utf-8"))
    pg_spec_cols = info_yaml["postgres_serving"]["columns"]
    pg_spec_names = [c["name"] for c in pg_spec_cols]
    assert pg_spec_names[pg_spec_names.index("source_name") + 1] == "source_id"
    src_id_spec = next(c for c in pg_spec_cols if c["name"] == "source_id")
    assert src_id_spec["pg_type"] == "text" and src_id_spec["nullable"] is True

    pg = pg_tables()
    pg_cols = list(pg["srv_poi_info"]["cols"])
    assert pg["srv_poi_info"]["cols"]["source_id"] == "text"
    assert pg_cols[pg_cols.index("source_name") + 1] == "source_id"
    # INV-A: raw DDL nullability/no-default/no-index checks (pg_tables strips NOT NULL).
    legacy_info_body = re.search(
        r"CREATE TABLE apps\.srv_poi_info \((.*?)\n\);", PG_DDL.read_text(encoding="utf-8"), re.S
    ).group(1)
    assert "    source_name text,\n    source_id text,\n    business_sector text,\n" in legacy_info_body
    gen_ddl_text = (SERVICE / "db" / "generated" / "srv_poi_tables.pg.sql").read_text(encoding="utf-8")
    gen_info_body = re.search(r"CREATE TABLE apps\.srv_poi_info \((.*?)\n\);", gen_ddl_text, re.S).group(1)
    assert "    source_name text,\n    source_id text,\n    business_sector text,\n" in gen_info_body
    assert not re.search(r"CREATE\s+(?:UNIQUE\s+)?INDEX\b[^\n;]*\bsource_id\b", gen_ddl_text, re.I)
    active_at = pg_cols.index("is_active")
    assert tuple(pg_cols[active_at + 1:active_at + 4]) == booking
    for col in booking:
        assert pg["srv_poi_info"]["cols"][col] == "text"

    node_src = (GOLD_NODES / "gld_srv_poi_info.py").read_text(encoding="utf-8")
    assert _literal(node_src, "ENT_COLS")[:4] == ("poi_id", "poi_name", "source_name", "business_sector")
    assert _literal(node_src, "ENT_COLS")[-4:] == ("source_id", *booking)
    out_cols = _literal(node_src, "OUT_COLS")
    assert out_cols[out_cols.index("source_name") + 1] == "source_id"
    assert out_cols[out_cols.index("is_active") + 1:out_cols.index("is_active") + 4] == booking
    assert 'F.lit(None).cast("boolean").alias("is_bookable")' in node_src
    assert "booking_status_filled" in node_src
    assert "source_id_filled" in node_src
    assert "source_id_null" in node_src
    assert 'override_source_id_ignored' in node_src
    assert 'F.lower(F.trim(F.col("entity"))) == F.lit("srv_poi_info")' in node_src
    assert 'F.lower(F.trim(F.col("field_name"))) == F.lit("source_id")' in node_src
    assert 'source_id bị đổi sau override' in node_src
    assert node_src.index('if ctx.metrics["source_id_null"] > 0:') < node_src.index('out = out.drop("_err"')
    assert '("source_id_null", "source_id IS NULL OR trim(source_id) = \'\'")' in node_src
    assert "google_source_id_null" in ent_src
    assert "partner_source_id_null" in ent_src
    assert 'slv_3p_poi.source_id kiểu' in ent_src
    assert 'slv_pn_business_services.id kiểu' in ent_src
    assert '("source_id_null", "coalesce(lower(trim(source_name)), \'\') IN (\'google\', \'partner\') "' in ent_src

    if SERVICE.is_dir():
        entities = entity_tables()
        ent_java_cols = list(entities["srv_poi_info"]["cols"])
        assert entities["srv_poi_info"]["cols"]["source_id"] == "String"
        assert ent_java_cols[ent_java_cols.index("source_name") + 1] == "source_id"
        # INV-A: raw JPA @Column check (entity_tables ignores nullable/length/columnDefinition attributes).
        entity_src = (ENTITY_DIR / "SrvPoiInfo.java").read_text(encoding="utf-8")
        assert '    @Column(name = "source_id")\n    private String sourceId;\n' in entity_src
        java_active_at = ent_java_cols.index("is_active")
        assert tuple(ent_java_cols[java_active_at + 1:java_active_at + 4]) == booking
        for col in booking:
            assert entities["srv_poi_info"]["cols"][col] == "String"
        java_main = SERVICE / "src" / "main" / "java" / "vn" / "visitvietnam" / "dataserving"
        for folder in ("api", "service"):
            for path in (java_main / folder).rglob("*"):
                if path.is_file():
                    content = path.read_text(encoding="utf-8")
                    for token in ("source_id", "sourceId", "getSourceId"):
                        assert token not in content, f"{path}: {token}"



# 20261211-d13-label-code-contract (architecture §8, §23; FILE: block).
D13_PG = ("srv_poi_info", "srv_poi_multi_lang", "srv_poi_amenity")


def test_d13_pg_matches_gold_minus_gold_only():
    gold, pg = gold_tables(), pg_tables()
    for name in D13_PG:
        expected = [c for c in gold[name]["cols"] if c not in _gold_only(name)]
        if name == "srv_poi_info":
            cover_at = expected.index("cover_blob_url") + 1
            expected = expected[:cover_at] + list(PG_ONLY_BY_TABLE["srv_poi_info"]) + expected[cover_at:]
        at = expected.index("deleted_at") + 1
        assert list(pg[name]["cols"]) == expected[:at] + list(PG_ONLY) + expected[at:], name
    assert "business_category_code" not in pg["srv_poi_info"]["cols"]
    ml = list(pg["srv_poi_multi_lang"]["cols"])
    assert ml[ml.index("experience") + 1:ml.index("experience") + 3] == ["business_sector_label", "business_category_label"]
    assert {pg["srv_poi_multi_lang"]["cols"][c] for c in ("business_sector_label", "business_category_label")} == {"text"}
    for old in ("enum_group_code", "enum_code", "enum_label"):
        assert old not in pg["srv_poi_amenity"]["cols"]


def test_d13_pg_amenity_primary_key():
    pg = pg_tables()["srv_poi_amenity"]
    assert pg["pk"] == GLD_AMENITY_PK == gold_tables()["srv_poi_amenity"]["pk"]
    body = re.search(r"CREATE TABLE apps\.srv_poi_amenity \((.*?)\n\);", PG_DDL.read_text(encoding="utf-8"), re.S).group(1)
    not_null = [line.strip().split(" ", 1)[0] for line in body.splitlines() if "NOT NULL" in line]
    assert not_null == list(GLD_AMENITY_PK)
    assert "    PRIMARY KEY (poi_id, amenity_group, amenity, lang)" in body


def test_d13_pg_migration_note_present():
    text = PG_DDL.read_text(encoding="utf-8")
    lines = text.split("-- DB đã có bảng trước 20261211-d13-label-code-contract", 1)[1].splitlines()
    end = next(i for i, line in enumerate(lines[1:], 1) if not line.startswith("--"))
    note = "\n".join(lines[:end])
    for token in (
        "poi-amenity-api-enum-fields",
        "runtime-runbook.md của task 20261211-d13-label-code-contract",
        "Copy Job đang dừng",
        "map theo tên cột",
        "CREATE TABLE apps.srv_poi_amenity_bak_20261211 AS TABLE apps.srv_poi_amenity",
        "BEGIN;",
        "DROP TABLE apps.srv_poi_amenity;",
        "ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code;",
        "ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN business_sector_label text, ADD COLUMN business_category_label text;",
        "COMMIT;",
        "CREATE TABLE apps.srv_poi_info_bak_20261211 AS TABLE apps.srv_poi_info",
        "CREATE TABLE apps.srv_poi_multi_lang_bak_20261211 AS TABLE apps.srv_poi_multi_lang",
        # GATE-003: API mới chỉ deploy sau khi Copy Job ghi lại mọi dòng và đối chiếu md5 đạt.
        "ghi lại mọi dòng của ba bảng",
        "Chỉ deploy API mới sau khi R11-D13 đối chiếu md5",
    ):
        assert token in note, token
    assert note.index("BEGIN;") < note.index("DROP TABLE apps.srv_poi_amenity;") < note.index("COMMIT;")
    # Ghi chú cũ của cutover (ADD COLUMN business_category_code, khoá enum_*) đã được thay.
    assert "ADD COLUMN business_category_code" not in text
    assert "enum_group_code" not in text
    assert not re.search(r"(?m)^\s*(ALTER|DROP)\b", text)


def test_source_id_pg_migration_note_present():
    text = PG_DDL.read_text(encoding="utf-8")
    lines = text.split("-- DB đã có bảng trước 20261230-add-source-id-srv-poi-info:", 1)[1].splitlines()
    end = next(i for i, line in enumerate(lines[1:], 1) if not line.startswith("--"))
    note = "\n".join(lines[:end])
    assert "hoàn tất bước 3" not in note
    for token in (
        "hoàn tất bước 5",
        "PL_VV_TRANS_SLV_TO_GLD_30M",
        "SET LOCAL lock_timeout = '5s';",
        "ALTER TABLE apps.srv_poi_info ADD COLUMN IF NOT EXISTS source_id text;",
        "data_type = 'text'",
        "is_nullable = 'YES'",
        "column_default IS NULL",
        "trg_srv_poi_info_invalidate_cdn",
        "CREATE TABLE IF NOT EXISTS apps.srv_poi_info_bak_20261230 AS TABLE apps.srv_poi_info;",
        "cover_cdn_url",
        "cover_file_id",
        "cover_blur_hash",
        "cover_width_px",
        "cover_height_px",
        "cover_mime_type",
        "ingestion_ts",
        "old_address",
        "price_level",
        "price_min",
        "price_max",
        "load_origin",
        "KHÔNG truncate, overwrite",
        "reset watermark",
        "VACUUM (ANALYZE) apps.srv_poi_info;",
        "IS NOT DISTINCT FROM",
        "0 == 0",
        "KHÔNG chạy `DROP COLUMN`",
        "lặp lại bước 4",
    ):
        assert token in note, token
    alter_idx = note.index("ALTER TABLE apps.srv_poi_info ADD COLUMN IF NOT EXISTS source_id text;")
    copy_idx = note.index("Cập nhật & kiểm tra Copy Job")
    reset_idx = note.index("reset watermark")
    run_copy_idx = note.index("Chạy 1 chu kỳ Copy Job")
    parity_idx = note.index("đối chiếu parity")
    api_idx = note.index("Chỉ deploy image API mới")
    assert alter_idx < copy_idx < reset_idx < run_copy_idx < parity_idx < api_idx
    assert not re.search(r"(?m)^\s*(ALTER|DROP)\b", text)


def test_partner_id_across_layers():
    reg = yaml.safe_load((ROOT / "catalog" / "registry" / "partner" / "slv_pn_business_services.yaml").read_text(encoding="utf-8"))
    assert "partner_id" in reg["columns"]
    assert "partner_id" not in reg.get("toast_columns", [])

    ent_yaml = yaml.safe_load((ROOT / "catalog" / "tables" / "silver" / "slv_poi_entity_non_enrich.yaml").read_text(encoding="utf-8"))
    ent_cols = {c["name"]: c for c in ent_yaml["columns"]}
    ent_names = [c["name"] for c in ent_yaml["columns"]]
    assert ent_cols["partner_id"]["spark_type"] == "STRING"
    assert ent_cols["partner_id"]["nullable"] is True
    assert ent_names[ent_names.index("booking_url") + 1] == "partner_id"
    assert ent_names[ent_names.index("partner_id") + 1] == "row_hash"

    ent_src = (ROOT / "lakehouse" / "nodes" / "silver" / "slv_poi_entity_non_enrich.py").read_text(encoding="utf-8")
    assert _literal(ent_src, "PARTNER_REF_COLS") == ("partner_id",)
    assert "partner_with_partner_id" in ent_src
    assert "slv_pn_business_services.partner_id kiểu" in ent_src
    assert "partner_id_other_source" in ent_src
    assert "partner_id_toast_sentinel" in ent_src
    assert "partner_partner_id_null" in ent_src
    assert "json_ignore_null_fields" in ent_src
    assert 'spark.sql.jsonGenerator.ignoreNullFields' in ent_src

    gold = gold_tables()
    assert gold["srv_poi_info"]["cols"]["partner_id"] == "STRING"
    gold_names = list(gold["srv_poi_info"]["cols"])
    assert gold_names[gold_names.index("booking_url") + 1] == "partner_id"

    info_yaml = yaml.safe_load((CATALOG_GOLD / "gld_srv_poi_info.yaml").read_text(encoding="utf-8"))
    pg_spec_cols = info_yaml["postgres_serving"]["columns"]
    pg_spec_names = [c["name"] for c in pg_spec_cols]
    assert pg_spec_names[pg_spec_names.index("booking_url") + 1] == "partner_id"
    partner_id_spec = next(c for c in pg_spec_cols if c["name"] == "partner_id")
    assert partner_id_spec["pg_type"] == "text" and partner_id_spec["nullable"] is True

    pg = pg_tables()
    pg_cols = list(pg["srv_poi_info"]["cols"])
    assert pg["srv_poi_info"]["cols"]["partner_id"] == "text"
    assert pg_cols[pg_cols.index("booking_url") + 1] == "partner_id"
    legacy_info_body = re.search(
        r"CREATE TABLE apps\.srv_poi_info \((.*?)\n\);", PG_DDL.read_text(encoding="utf-8"), re.S
    ).group(1)
    assert "    booking_url text,\n    partner_id text,\n    operating_hours text,\n" in legacy_info_body
    gen_ddl_text = (SERVICE / "db" / "generated" / "srv_poi_tables.pg.sql").read_text(encoding="utf-8")
    gen_info_body = re.search(r"CREATE TABLE apps\.srv_poi_info \((.*?)\n\);", gen_ddl_text, re.S).group(1)
    assert "    booking_url text,\n    partner_id text,\n    operating_hours text,\n" in gen_info_body
    assert not re.search(r"CREATE\s+(?:UNIQUE\s+)?INDEX\b[^\n;]*\bpartner_id\b", gen_ddl_text, re.I)

    node_src = (GOLD_NODES / "gld_srv_poi_info.py").read_text(encoding="utf-8")
    ent_cols_lit = _literal(node_src, "ENT_COLS")
    assert ent_cols_lit[ent_cols_lit.index("source_id") - 1] == "partner_id"
    assert _literal(node_src, "ENTITY_OUT_COLS")[-1] == "partner_id"
    out_cols = _literal(node_src, "OUT_COLS")
    assert out_cols[out_cols.index("booking_url") + 1] == "partner_id"
    assert "partner_id_filled" in node_src
    assert "override_partner_id_ignored" in node_src
    assert 'F.lower(F.trim(F.col("field_name"))) == F.lit("partner_id")' in node_src
    assert "partner_id bị đổi sau override" in node_src
    assert "partner_id_other_source" in node_src
    assert "partner_id_toast_sentinel" in node_src
    assert "json_ignore_null_fields" in node_src
    assert 'spark.sql.jsonGenerator.ignoreNullFields' in node_src

    if SERVICE.is_dir():
        entities = entity_tables()
        ent_java_cols = list(entities["srv_poi_info"]["cols"])
        assert entities["srv_poi_info"]["cols"]["partner_id"] == "String"
        assert ent_java_cols[ent_java_cols.index("booking_url") + 1] == "partner_id"
        entity_src = (ENTITY_DIR / "SrvPoiInfo.java").read_text(encoding="utf-8")
        assert '    @Column(name = "partner_id")\n    private String partnerId;\n' in entity_src
        java_main = SERVICE / "src" / "main" / "java" / "vn" / "visitvietnam" / "dataserving"
        for folder in ("api", "service"):
            for path in (java_main / folder).rglob("*"):
                if path.is_file():
                    content = path.read_text(encoding="utf-8")
                    for token in ("partner_id", "partnerId", "getPartnerId"):
                        assert token not in content, f"{path}: {token}"


def test_partner_id_pg_migration_note_present():
    text = PG_DDL.read_text(encoding="utf-8")
    lines = text.split("-- DB đã có bảng trước 20261231-add-partner-id-poi-info:", 1)[1].splitlines()
    end = next(i for i, line in enumerate(lines[1:], 1) if not line.startswith("--"))
    note = "\n".join(lines[:end])
    for token in (
        "20261229_01_backfill_gld_srv_poi_info_source_id",
        "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00",
        "PL_VV_TRANS_SLV_TO_GLD_30M",
        "external CDN uploader",
        "SET LOCAL lock_timeout = '5s';",
        "ALTER TABLE apps.srv_poi_info ADD COLUMN IF NOT EXISTS partner_id text;",
        "data_type = 'text'",
        "is_nullable = 'YES'",
        "column_default IS NULL",
        "trg_srv_poi_info_invalidate_cdn",
        "CREATE TABLE IF NOT EXISTS apps.srv_poi_info_bak_20261231 AS TABLE apps.srv_poi_info;",
        "NB_APPLY_CATALOG",
        "NB_SLV_POI_ENTITY_NON_ENRICH",
        "p_force = 'true'",
        "NB_GLD_SRV_POI_INFO",
        "NB_SETUP_LEGACY_GOLD_POI",
        "partner_id_filled > 0",
        "VACUUM (ANALYZE) apps.srv_poi_info;",
        "NULLIF(btrim(partner_id",
        "IS NOT DISTINCT FROM",
        "KHÔNG chạy `DROP COLUMN`",
        "KHÔNG khôi phục toàn bảng từ `apps.srv_poi_info_bak_20261231`",
    ):
        assert token in note, token
    alter_idx = note.index("ALTER TABLE apps.srv_poi_info ADD COLUMN IF NOT EXISTS partner_id text;")
    apply_idx = note.index("Chạy `NB_APPLY_CATALOG`")
    copy_idx = note.index("Cập nhật & kiểm tra Copy Job")
    node_idx = note.index("Chạy `NB_SLV_POI_ENTITY_NON_ENRICH`")
    parity_idx = note.index("đối chiếu parity")
    api_idx = note.index("Chỉ deploy image API mới")
    assert alter_idx < apply_idx < copy_idx < node_idx < parity_idx < api_idx
    assert not re.search(r"(?m)^\s*(ALTER|DROP)\b", text)
