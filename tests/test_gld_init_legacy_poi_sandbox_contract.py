"""Contract checks for the hand-run gld_init sandbox. No Spark."""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SIX = (
    "gld_init_poi_legacy_id_map",
    "gld_init_srv_poi_info",
    "gld_init_srv_poi_multi_lang",
    "gld_init_srv_poi_review",
    "gld_init_srv_poi_amenity",
    "gld_init_srv_poi_media_gallery",
)
FQ_OF = {
    "gld_init_poi_legacy_id_map": "MAP_FQ",
    "gld_init_srv_poi_info": "INFO_FQ",
    "gld_init_srv_poi_multi_lang": "ML_FQ",
    "gld_init_srv_poi_review": "REV_FQ",
    "gld_init_srv_poi_amenity": "AMENITY_FQ",
    "gld_init_srv_poi_media_gallery": "MEDIA_FQ",
}
MARKER = ("write_insert_only(", "stage = ", 'old("', "single_payload(", "USER_DECISION")


def _notebook(name: str) -> dict:
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _cell(nb: dict, cell_id: str) -> str:
    return "".join(next(cell["source"] for cell in nb["cells"] if cell.get("id") == cell_id))


def _func(source: str, name: str) -> str:
    lines = source.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"def {name}("))
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("def ")), len(lines))
    return "\n".join(lines[start:end])


def _code(nb: dict) -> str:
    return "\n".join("".join(cell["source"]) for cell in nb["cells"] if cell["cell_type"] == "code")


def _specs():
    source = _cell(_notebook("NB_SETUP_GLD_INIT_DDL.ipynb"), "gidspecs")
    block = source.split("# BEGIN_GLD_INIT_SPECS", 1)[1].split("# END_GLD_INIT_SPECS", 1)[0]
    namespace: dict = {}
    exec(block, namespace)  # noqa: S102
    return namespace


def _assign(source: str, name: str):
    module = ast.parse(source)
    for node in module.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError(f"missing assignment {name}")


def _marked(source: str) -> list[str]:
    return [line for line in source.splitlines() if any(token in line for token in MARKER)]


def test_init_specs_six_gld_init_tables():
    namespace = _specs()
    tables = [spec["table"] for spec in namespace["INIT_SPECS"]]
    assert tables == list(SIX)
    bound = namespace["bind"]("ws")
    assert [spec["fq"] for spec in bound] == [f"ws.lh_vv_gold.dbo.{name}" for name in SIX]
    for name in ("NB_SETUP_GLD_INIT_DDL.ipynb", "NB_SETUP_GLD_INIT_LEGACY_POI.ipynb"):
        assert "slv_init" not in _code(_notebook(name))


def test_init_serving_cols_match_initial_ddl():
    init_source = _cell(_notebook("NB_SETUP_INITIAL_DDL.ipynb"), "init_tables")
    init_ns: dict = {}
    exec(init_source, init_ns)  # noqa: S102
    by_fq = {spec["fq"]: spec for spec in init_ns["TABLE_SPECS"]}
    for spec in _specs()["INIT_SPECS"]:
        if spec["table"] == "gld_init_poi_legacy_id_map":
            continue
        original = by_fq[f"lh_vv_gold.dbo.{spec['source']}"]
        assert spec["cols"] == original["cols"] + [("load_origin", "STRING", None)]


def test_init_map_cols_match_legacyid():
    legacy = _cell(_notebook("NB_CREATE_DDL.ipynb"), "legacyidpy")
    namespace = _specs()
    spec = next(item for item in namespace["INIT_SPECS"] if item["table"] == "gld_init_poi_legacy_id_map")
    assert [(name, dtype) for name, dtype, _comment in spec["cols"]] == _assign(legacy, "MAP_COLS")
    assert namespace["OWNER"] == _assign(legacy, "OWNER")


def test_init_helpers_verbatim():
    init_source = _cell(_notebook("NB_SETUP_INITIAL_DDL.ipynb"), "init_tables")
    spec_source = _cell(_notebook("NB_SETUP_GLD_INIT_DDL.ipynb"), "gidspecs")
    for name in ("create_sql", "schema_diff", "_q"):
        assert _func(spec_source, name) == _func(init_source, name)


def test_init_keys_match_map_writes():
    main = _cell(_notebook("NB_SETUP_GLD_INIT_LEGACY_POI.ipynb"), "gilmain")
    for spec in _specs()["INIT_SPECS"]:
        fq = FQ_OF[spec["table"]]
        match = re.search(rf"write_insert_only\(\s*{fq},", main)
        assert match, fq
        window = main[match.start():match.start() + 500]
        parts = r",\s*".join(rf"""['\"]{re.escape(part)}['\"]""" for part in spec["key"])
        assert re.search(rf"\({parts},?\s*\)", window), spec["key"]


def test_init_print_only_default_and_order():
    nb = _notebook("NB_SETUP_GLD_INIT_DDL.ipynb")
    assert 'p_apply = "false"' in _cell(nb, "gidparams")
    ids = [cell.get("id") for cell in nb["cells"]]
    assert ids.index("gidplan") < ids.index("gidddl") < ids.index("gidverify") < ids.index("gidexit")
    assert "if APPLY:" in _cell(nb, "gidddl")
    plan = _cell(nb, "gidplan")
    assert "blocked and APPLY" in plan
    assert "raise RuntimeError" in plan


def test_init_no_destructive_or_ctrl_sql():
    text = _code(_notebook("NB_SETUP_GLD_INIT_DDL.ipynb"))
    for token in (
        "ALTER", "DROP", "DELETE", "TRUNCATE", "UPDATE", "MERGE", "INSERT",
        "saveAsTable", "ctrl_", "lh_vv_silver",
    ):
        assert token not in text


def test_map_constants_target_gld_init():
    legacy = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    sandbox = _notebook("NB_SETUP_GLD_INIT_LEGACY_POI.ipynb")
    const = _cell(sandbox, "gilconst")
    for name in SIX:
        assert f"gld_init_{name[len('gld_init_'):]}" in const
        assert f".lh_vv_gold.dbo.{name}" in const
    assert "INIT_TARGETS" in const
    assert 'OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo"' in const
    assert 'DICT_FQ = f"{TARGET_WS}.lh_vv_silver.dbo.ref_dictionary_amenities"' in const
    assert "PL =" not in const
    assert _cell(sandbox, "gilparams") == _cell(legacy, "lgpparams")


def test_map_no_operating_target_or_lock():
    text = _code(_notebook("NB_SETUP_GLD_INIT_LEGACY_POI.ipynb"))
    for token in (
        "gld_srv_", '"gld_poi_legacy_id_map', ".gld_poi_legacy_id_map", "flow_lock",
        "PL_VV_", "ctrl_", "saveAsTable", ".write.", "DROP", "DELETE", "TRUNCATE",
    ):
        assert token not in text


def test_map_write_guard_allowlist():
    main = _cell(_notebook("NB_SETUP_GLD_INIT_LEGACY_POI.ipynb"), "gilmain")
    assert "if fq not in INIT_TARGETS:" in main
    check = "missing = [fq for fq in (*INIT_TARGETS, DICT_FQ) if not table_exists(fq)]"
    assert check in main
    assert main.index(check) < main.index('EXEC = "gil-"')


def test_map_rerun_skips_unchanged_serving_rows():
    """Second RUN must not UPDATE an unchanged LEGACY_INIT row, so version and updated_at stay."""
    legacy = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    sandbox = _notebook("NB_SETUP_GLD_INIT_LEGACY_POI.ipynb")
    assert _cell(sandbox, "gilpure") == _cell(legacy, "lgppure")
    main = _cell(sandbox, "gilmain")
    namespace = {"quote_name": lambda fq: fq}
    exec(_func(_cell(legacy, "lgppure"), "legacy_upsert_sql"), namespace)  # noqa: S102
    exec(_func(main, "_legacy_change_predicate"), namespace)  # noqa: S102
    cols = ["poi_id", "poi_name", "row_hash", "updated_at", "created_at", "load_origin"]
    pk = ("poi_id",)
    guard = namespace["_legacy_change_predicate"](cols, pk)
    assert "updated_at" not in guard
    assert "poi_name" in guard and "row_hash" in guard
    base = namespace["legacy_upsert_sql"]("ws.lh_vv_gold.dbo.gld_init_srv_poi_info", "v", cols, pk)
    needle = "WHEN MATCHED AND t.`load_origin` = 'LEGACY_INIT' THEN UPDATE SET "
    sql = base.replace(needle, needle.replace(" THEN UPDATE SET ", f" AND ({guard}) THEN UPDATE SET "), 1)
    assert f"AND ({guard}) THEN UPDATE SET " in sql
    assert "t.`updated_at` = s.`updated_at`" in sql
    assert "NOT (t.`updated_at` <=> s.`updated_at`)" not in sql
    assert "_legacy_change_predicate(df.columns, pk, keep_cols)" in main
    for fq in ("INFO_FQ", "ML_FQ", "REV_FQ", "MEDIA_FQ", "AMENITY_FQ"):
        assert re.search(rf"write_insert_only\(\s*{fq},[\s\S]{{0,400}}True", main)


def test_sandbox_vi_key_block_and_no_conflict_branches():
    notebook = _notebook("NB_SETUP_GLD_INIT_LEGACY_POI.ipynb")
    main = _cell(notebook, "gilmain")
    pure = _cell(notebook, "gilpure")
    block = """    vi_rows = (mp.where(F.col("lang") == "vi")
               .select(F.col("legacy_poi_id").alias("poi_id"), F.col("poi_id").alias("_new"), "source_name"))
    vi_collision_n = vi_rows.groupBy("_new").count().where("count > 1").count()
    arrived = old("poi_master").where(F.col("lang") == "vi").select("poi_id", "created_at")
    vi_order = Window.partitionBy("_new").orderBy(F.col("created_at").desc_nulls_last(), F.col("poi_id").desc())
    vi_key = (vi_rows.join(arrived, "poi_id", "left")
              .withColumn("_rn", F.row_number().over(vi_order))
              .where(F.col("_rn") == 1)
              .select("poi_id", "_new", "source_name"))"""
    assert block in main
    assert main.count("F.row_number().over(vi_order)") == 1
    assert main.index(block) < main.index('stage = "destination"')
    lost = 'mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")'
    assert main.index(lost) < main.index('stage = "destination"')
    assert "single_payload" not in main and "single_payload" not in pure
    assert "USER_DECISION" not in main
    for token in (
        'F.size("_cmp") == 1', 'F.size("_vi") <= 1', 'F.size("_n") == 1',
        'F.size("_e") == 1', 'F.size("_f") == 1', 'F.max("blob_url")',
    ):
        assert token not in main


def test_map_logic_cells_verbatim():
    legacy = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    sandbox = _notebook("NB_SETUP_GLD_INIT_LEGACY_POI.ipynb")
    assert _cell(sandbox, "gilhours") == _cell(legacy, "lgphours")
    assert _cell(sandbox, "gilpure") == _cell(legacy, "lgppure")
    assert _marked(_cell(sandbox, "gilmain")) == _marked(_cell(legacy, "lgpmain"))
    assert re.search(r"write_insert_only\(MAP_FQ,", _cell(sandbox, "gilmain"))
