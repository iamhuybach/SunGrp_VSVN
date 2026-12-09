"""Contract of the portal-master pipeline, dictionary node, and ENR gate."""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = (
    ROOT / "pipelines" / "PL_VV_TRANSFORM_PM_TO_SILVER_FL_00"
    / "PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json"
)
ENR = ROOT / "pipelines" / "PL_VV_TRANS_SLV_TO_ENR_15M" / "PL_VV_TRANS_SLV_TO_ENR_15M.json"
DDL = ROOT / "sql" / "portal" / "init" / "portal_master_ddl.pg.sql"
SEED = ROOT / "sql" / "portal" / "init" / "portal_master_seed.pg.sql"
DICT = ROOT / "notebooks" / "NB_SLV_REF_DICTIONARY_AMENITIES.ipynb"
CREATE = ROOT / "notebooks" / "NB_CREATE_DDL.ipynb"
GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
TECH = ("_loaded_at", "_pipeline_run_id", "_watermark_from")
CHILD_LISTS = ("activities", "ifTrueActivities", "ifFalseActivities")


def _text(cell: dict) -> str:
    return "".join(cell["source"])


def _cell(nb: dict, prefix: str) -> str:
    found = [cell for cell in nb["cells"] if str(cell.get("id", "")).startswith(prefix)]
    assert len(found) == 1, prefix
    return _text(found[0])


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _props(doc: dict) -> dict:
    return doc["resources"][0]["properties"]


def _walk(activities: list):
    names = [item.get("name") for item in activities]
    for activity in activities:
        yield activity, names
        props = activity.get("typeProperties") or {}
        for key in CHILD_LISTS:
            if key in props:
                yield from _walk(props[key])


def _by_name(doc: dict, name: str) -> dict:
    found = [activity for activity, _names in _walk(_props(doc)["activities"]) if activity.get("name") == name]
    assert len(found) == 1, name
    return found[0]


def _assign(source: str, name: str):
    tree = ast.parse(source)
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


def _portal_columns(table: str) -> list[str]:
    ddl = DDL.read_text(encoding="utf-8")
    match = re.search(rf"CREATE TABLE {table} \((.*?)\n\);", ddl, re.S)
    assert match, table
    columns = []
    for line in match.group(1).splitlines():
        found = re.match(r"\s*([a-z_]+)\s+(text|boolean|timestamptz|integer)\b", line)
        if found:
            columns.append(found.group(1))
    return columns


def _calls(text: str) -> list[tuple[str, int]]:
    found = []
    index = 0
    while index < len(text):
        match = re.search(r"\b(or|and)\(", text[index:])
        if not match:
            break
        start = index + match.end()
        depth = 1
        args = 1
        cursor = start
        while cursor < len(text) and depth:
            char = text[cursor]
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            elif char == "," and depth == 1:
                args += 1
            cursor += 1
        found.append((match.group(1), args))
        index = start
    return found


def _quotes_balanced(text: str) -> bool:
    index = 0
    inside = False
    while index < len(text):
        if text[index] == "'":
            if inside and index + 1 < len(text) and text[index + 1] == "'":
                index += 2
                continue
            inside = not inside
        index += 1
    return not inside


def _query_values(doc: dict) -> list[str]:
    values = []
    for activity, _names in _walk(_props(doc)["activities"]):
        source = (activity.get("typeProperties") or {}).get("source") or {}
        for key in ("query", "sqlReaderQuery"):
            value = source.get(key)
            if isinstance(value, dict):
                values.append(value.get("value", ""))
    return values


def test_pm_pipeline_shape():
    doc = _load(PIPELINE)
    assert doc["resources"][0]["name"] == "PL_VV_TRANSFORM_PM_TO_SILVER_FL_00"
    props = _props(doc)
    assert props["concurrency"] == 1
    assert [item["name"] for item in props["activities"]] == [
        "Validate_Binding", "Filter_Tables", "If_Bad_Tables", "ForEach_Table",
    ]
    foreach = _by_name(doc, "ForEach_Table")
    assert foreach["typeProperties"]["isSequential"] is True
    inner = [item["name"] for item in foreach["typeProperties"]["activities"]]
    assert inner == ["Lookup_WM", "Lookup_SRC_FP", "Lookup_L1_FP", "If_Load"]
    for activity, names in _walk(props["activities"]):
        assert activity.get("type") != "Switch"
        for dep in activity.get("dependsOn") or []:
            assert dep["activity"] in names
            assert dep["dependencyConditions"] == ["Succeeded"]
    for name, timeout in (
        ("Lookup_WM", "0.00:05:00"),
        ("Lookup_SRC_FP", "0.00:05:00"),
        ("Lookup_L1_FP", "0.00:05:00"),
        ("Copy_BRZ", "0.00:15:00"),
        ("Copy_L1", "0.00:15:00"),
    ):
        policy = _by_name(doc, name)["policy"]
        assert policy["timeout"] == timeout
        assert policy["retry"] == 2
        assert policy["retryIntervalInSeconds"] == 60
    bronze = _by_name(doc, "Copy_BRZ")["typeProperties"]
    assert bronze["source"]["additionalColumns"] == [
        {"name": "_pipeline_run_id", "value": {"value": "@pipeline().RunId", "type": "Expression"}},
    ]
    assert bronze["sink"]["tableActionOption"] == "Append"
    assert bronze["sink"]["translator"]["value"] == "@item().translator"
    silver = _by_name(doc, "Copy_L1")["typeProperties"]
    assert silver["sink"]["tableActionOption"] == "OverwriteSchema"
    assert silver["sink"]["enableTimestampNtz"] is False
    assert "translator" not in silver["sink"]
    assert [item["t"] for item in props["variables"]["v_tables_cfg"]["defaultValue"]] == [
        "amenity", "amenity_map_source", "policy",
    ]


def test_pm_guard_and_queries():
    doc = _load(PIPELINE)
    validate = _by_name(doc, "Validate_Binding")["typeProperties"]["expression"]["value"]
    for name in ("workspace_id", "lh_vv_bronze_id", "lh_vv_silver_id"):
        assert f"empty(pipeline().parameters.{name})" in validate
        assert f"contains(pipeline().parameters.{name}, 'PENDING')" in validate
    assert "empty(variables('v_portal_schema'))" in validate
    assert "contains(variables('v_portal_schema'), 'PENDING')" in validate
    bad = _by_name(doc, "If_Bad_Tables")["typeProperties"]["expression"]["value"]
    assert "activity('Filter_Tables').output.Value" in bad
    assert "pipeline().parameters.p_tables" in bad
    load = _by_name(doc, "If_Load")["typeProperties"]["expression"]["value"]
    assert load.startswith("@or(pipeline().parameters.p_full_reload, not(and(")
    assert "Lookup_SRC_FP" in load and "Lookup_L1_FP" in load
    queries = {
        "Lookup_WM": _by_name(doc, "Lookup_WM")["typeProperties"]["source"]["sqlReaderQuery"]["value"],
        "Lookup_SRC_FP": _by_name(doc, "Lookup_SRC_FP")["typeProperties"]["source"]["query"]["value"],
        "Lookup_L1_FP": _by_name(doc, "Lookup_L1_FP")["typeProperties"]["source"]["sqlReaderQuery"]["value"],
        "Copy_BRZ": _by_name(doc, "Copy_BRZ")["typeProperties"]["source"]["query"]["value"],
    }
    assert "DATEADD(MINUTE, -10, MAX(updated_at))" in queries["Lookup_WM"]
    assert "dbo.slv_pm_" in queries["Lookup_WM"]
    assert "variables('v_portal_schema')" in queries["Lookup_SRC_FP"]
    assert "date_trunc(''second'', updated_at)" in queries["Lookup_SRC_FP"]
    assert "if(empty(" in queries["Lookup_SRC_FP"]
    assert "DATEDIFF_BIG(MICROSECOND" in queries["Lookup_L1_FP"]
    assert "_loaded_at = (SELECT MAX(_loaded_at)" in queries["Lookup_L1_FP"]
    assert "if(empty(" in queries["Lookup_L1_FP"]
    assert "formatDateTime(pipeline().TriggerTime, 'yyyy-MM-ddTHH:mm:ss.ffffffZ')" in queries["Copy_BRZ"]
    assert "NULL::text" in queries["Copy_BRZ"]
    assert "item().cols" in queries["Copy_BRZ"]
    for value in queries.values():
        assert _quotes_balanced(value)


def test_pm_no_guid_no_credentials():
    raw = PIPELINE.read_text(encoding="utf-8")
    assert not GUID.search(raw)
    lowered = raw.lower()
    for word in ("password", "secret", "pwd=", "user id"):
        assert word not in lowered
    assert "[parameters('conn_portal_pg')]" in raw
    assert "[parameters('conn_lh_vv_silver_by_sqlep')]" in raw


def test_pm_expression_calls_binary():
    for name, arity in _calls(PIPELINE.read_text(encoding="utf-8")):
        assert arity == 2, (name, arity)


def test_pm_p_tables_not_interpolated():
    doc = _load(PIPELINE)
    for value in _query_values(doc):
        assert "p_tables" not in value
    condition = _by_name(doc, "Filter_Tables")["typeProperties"]["condition"]["value"]
    assert "pipeline().parameters.p_tables" in condition
    assert "item().t" in condition


def test_pm_cols_match_portal_ddl():
    doc = _load(PIPELINE)
    configs = _props(doc)["variables"]["v_tables_cfg"]["defaultValue"]
    cell = _cell(_load(CREATE), "pmddlpy")
    fabric = {
        "amenity": _assign(cell, "AMENITY_COLS"),
        "amenity_map_source": _assign(cell, "MAP_COLS"),
        "policy": _assign(cell, "POLICY_COLS"),
    }
    by_name = {item["t"]: item for item in configs}
    for table, columns in fabric.items():
        portal = _portal_columns(table)
        assert [name for name, _dtype, _nullable in columns] == [*portal, *TECH]
        assert by_name[table]["cols"] == ",".join(portal)
        mapped = [item["source"]["name"] for item in by_name[table]["translator"]["mappings"]]
        assert mapped == [item["sink"]["name"] for item in by_name[table]["translator"]["mappings"]]
        assert mapped == [*portal, *TECH]


def test_pm_portal_schema_variable():
    doc = _load(PIPELINE)
    props = _props(doc)
    assert "v_portal_schema" not in props["parameters"]
    schema = props["variables"]["v_portal_schema"]["defaultValue"]
    assert schema == "poi_mgmt"
    assert SCHEMA_RE.fullmatch(schema)
    validate = _by_name(doc, "Validate_Binding")["typeProperties"]["expression"]["value"]
    assert "variables('v_portal_schema')" in validate
    for path in (DDL, SEED):
        assert f"SET LOCAL search_path TO {schema};" in path.read_text(encoding="utf-8")


def test_dict_node_contract():
    nb = _load(DICT)
    assert [cell["id"] for cell in nb["cells"]] == [
        "dictparam", "dictlib", "dictbuild", "dictselftest", "dictnode", "dictexit",
    ]
    param = _cell(nb, "dictparam")
    assert nb["cells"][0]["metadata"]["tags"] == ["parameters"]
    for name in (
        "p_exec_id", "p_run_id", "p_pl_name", "p_trg_fq", "p_pinned_json",
        "p_mode", "p_force", "p_history_limit", "p_selftest",
    ):
        assert re.search(rf"(?m)^{name}\s*=", param)
    assert 'p_selftest = "false"' in param
    assert _cell(nb, "dictlib").strip() == "%run NB_LIB_TRANSFORM_SLV_GLD"
    build = _cell(nb, "dictbuild")
    ast.parse(build)
    assert 'trg_tbl="slv_ref_dictionary_amenities"' in build
    assert '"amenity": "slv_pm_amenity"' in build
    assert '"map": "slv_pm_amenity_map_source"' in build
    assert 'pk=KEY' in build
    assert 'required_inputs=("amenity", "map")' in build
    assert "null_business_column" in build
    assert "category_gg_bool" in build
    assert "hash_exclude=()" in build
    assert "soft_delete_set={}" in build
    assert "dau_ra_rong" in build
    selftest = _cell(nb, "dictselftest")
    ast.parse(selftest)
    assert "full_gate" in selftest and "(1, 0)" in selftest
    assert "QualityGateError" in selftest
    assert "notebookutils.notebook.exit" in selftest
    assert 'p_selftest' in selftest
    node = _cell(nb, "dictnode")
    assert node.startswith("RES = run_node(SPEC,")
    assert _cell(nb, "dictexit").strip() == "notebookutils.notebook.exit(finish_node(RES))"


def test_dict_d35_only_here():
    build = _cell(_load(DICT), "dictbuild")
    needle = '"main_category", "core_competency", "main_cuisine", "business_category"'
    assert needle in build
    assert '"business_model", "vehicle_types", "business_type"' in build
    for folder in ("notebooks", "pipelines", "sql", "scripts"):
        for path in (ROOT / folder).rglob("*"):
            if not path.is_file() or "node_modules" in path.parts:
                continue
            if path.suffix.lower() not in {".py", ".ipynb", ".sql", ".json", ".md"}:
                continue
            if path.resolve() == DICT.resolve():
                continue
            assert needle not in path.read_text(encoding="utf-8", errors="replace")


def test_enr_gate_pm_reason():
    sql = _by_name(_load(ENR), "Get_Flow_Gate_ENR")["typeProperties"]["scripts"][0]["text"]["value"]
    upstream = sql.index("THEN 'UPSTREAM_CHANGED'")
    changed = sql.index("THEN 'PM_MASTER_CHANGED'")
    idle = sql.index("THEN 'IDLE_BACKSTOP'")
    assert upstream < changed < idle
    assert "pm AS (" in sql and "dict AS (" in sql
    assert "lh_vv_silver.dbo.slv_pm_amenity" in sql
    assert "lh_vv_silver.dbo.slv_pm_amenity_map_source" in sql
    assert "slv_pm_policy" not in sql
    assert "CROSS JOIN pm CROSS JOIN dict" in sql
    assert "pm.pm_loaded_at" in sql and "dict.seen" in sql
    assert "JSON_VALUE(l.qg_json, '$.metrics.l1_max_loaded_at')" in sql
    assert "trg_tbl = 'slv_ref_dictionary_amenities' AND is_active = 1" in sql
    for reason in ("FIRST_RUN", "LAST_RUN_NOT_OK", "UPSTREAM_CHANGED", "IDLE_BACKSTOP", "NO_DATA"):
        assert reason in sql


def test_pm_edges_match_seed_shape():
    source = _cell(_load(CREATE), "pmedgepy")
    ast.parse(source)
    edges = _assign(source, "EDGES")
    assert edges == (
        (1, "slv_pm_amenity", "lh_vv_silver.dbo", "slv_ref_dictionary_amenities",
         "RECOMPUTE", "NB_SLV_REF_DICTIONARY_AMENITIES", 1, 1),
        (2, "slv_pm_amenity_map_source", "lh_vv_silver.dbo", "slv_ref_dictionary_amenities",
         "RECOMPUTE", "NB_SLV_REF_DICTIONARY_AMENITIES", 1, 1),
        (3, "slv_ref_dictionary_amenities", "lh_vv_silver.dbo", "slv_poi_entity_non_enrich",
         "RECOMPUTE", None, 1, 0),
        (4, "slv_ref_dictionary_amenities", "lh_vv_silver.dbo", "slv_poi_amenity",
         "RECOMPUTE", None, 1, 0),
    )
    assert "WHEN NOT MATCHED THEN INSERT" in source
    assert "WHEN MATCHED" not in source
    assert "wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M" in source or 'WID = f"wm_flow__{PL}"' in source
    assert "LEASE_MINUTES = 90" in source
    assert "Dừng trước khi ghi" in source
    assert source.index("Dừng trước khi ghi") < source.index("MERGE INTO {CFG}")
    assert "finally:" in source
    dict_cols = _assign(source, "DICT_COLS")
    pm_cols = _assign(_cell(_load(CREATE), "pmddlpy"), "DICT_COLS")
    assert dict_cols == pm_cols
