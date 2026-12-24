"""Contract checks for the hand-run gld_init sandbox (D-12: p_scope = gld_init of NB_SETUP_LEGACY_GOLD_POI). No Spark."""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SEVEN = (
    ("lh_vv_gold.dbo", "gld_init_poi_legacy_id_map"),
    ("lh_vv_gold.dbo", "gld_init_srv_poi_info"),
    ("lh_vv_gold.dbo", "gld_init_srv_poi_multi_lang"),
    ("lh_vv_gold.dbo", "gld_init_srv_poi_review"),
    ("lh_vv_gold.dbo", "gld_init_srv_poi_amenity"),
    ("lh_vv_gold.dbo", "gld_init_srv_poi_media_gallery"),
    ("lh_vv_gold.enr", "gld_init_enr_poi_info"),
)
FQ_OF = {
    "gld_init_poi_legacy_id_map": "MAP_FQ",
    "gld_init_srv_poi_info": "INFO_FQ",
    "gld_init_srv_poi_multi_lang": "ML_FQ",
    "gld_init_srv_poi_review": "REV_FQ",
    "gld_init_srv_poi_amenity": "AMENITY_FQ",
    "gld_init_srv_poi_media_gallery": "MEDIA_FQ",
    "gld_init_enr_poi_info": "ENR_INFO_FQ",
}
MARKER = ("write_insert_only(", "stage = ", 'old("', "single_payload(", "USER_DECISION")


# 20261211-d13-label-code-contract D-22: init_tables để poi_id/lang của gld_srv_poi_multi_lang nullable (khớp bảng Fabric);
# gld_init_srv_poi_multi_lang (INIT_SPECS) giữ NOT NULL.
D22_INIT_NN = {"gld_init_srv_poi_multi_lang": ("poi_id", "lang")}


def _d22_init_cols(table: str, cols: list) -> list:
    """Cột init_tables của bảng nguồn -> dạng INIT_SPECS: ép NOT NULL đúng cột D-22 (nguồn phải đang nullable)."""
    keys = D22_INIT_NN.get(table, ())
    out = []
    for name, dtype, *rest in cols:
        if name in keys:
            assert "NOT NULL" not in dtype, (table, name)
            dtype += " NOT NULL"
        out.append((name, dtype, *rest))
    return out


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


def test_init_specs_seven_gld_init_tables():
    namespace = _specs()
    tables = [spec["table"] for spec in namespace["INIT_SPECS"]]
    assert tables == [name for _schema, name in SEVEN]
    bound = namespace["bind"]("ws")
    assert [spec["fq"] for spec in bound] == [f"ws.{schema}.{name}" for schema, name in SEVEN]
    for name in ("NB_SETUP_GLD_INIT_DDL.ipynb", "NB_SETUP_LEGACY_GOLD_POI.ipynb"):
        assert "slv_init" not in _code(_notebook(name))


def test_init_serving_cols_match_initial_ddl():
    init_source = _cell(_notebook("NB_SETUP_INITIAL_DDL.ipynb"), "init_tables")
    init_ns: dict = {}
    exec(init_source, init_ns)  # noqa: S102
    by_fq = {spec["fq"]: spec for spec in init_ns["TABLE_SPECS"]}
    for spec in _specs()["INIT_SPECS"]:
        if spec["table"] == "gld_init_poi_legacy_id_map":
            continue
        schema = spec.get("schema", "lh_vv_gold.dbo")
        original = by_fq[f"{schema}.{spec['source']}"]
        # 20261211-d13-label-code-contract D-20 & 20261221-legacy-init-gld-enr-poi-info D-02: load_origin cuối.
        assert original["cols"][-1] == ("load_origin", "STRING", None)
        assert spec["cols"] == _d22_init_cols(spec["table"], original["cols"])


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
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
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


def _scope_ns(scope: str, target: str) -> dict:
    """Chạy cell lgpconst với tham số giả; trả namespace (D-12)."""
    namespace = {"p_scope": scope, "p_target_ws": target}
    exec(_cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpconst"), namespace)  # noqa: S102
    return namespace


def test_d12_scope_targets_and_sources():
    init = _scope_ns("gld_init", "sgr_visitvn_dev")
    assert init["TARGETS"] == tuple(f"sgr_visitvn_dev.{schema}.{name}" for schema, name in SEVEN)
    assert init["SOURCES"] == ("sgr_visitvn_dev",)
    assert init["USE_LOCK"] is False
    gld = _scope_ns("gld", "sgr_visitvn_dev")
    assert gld["SOURCES"] == ("sgr_visitvn_prd_batch", "sgr_visitvn_dev")
    assert gld["USE_LOCK"] is True and gld["PL"] == "PL_VV_TRANS_SLV_TO_GLD_30M"
    assert gld["LOCK_PLS"] == ("PL_VV_TRANS_SLV_TO_ENR_15M", "PL_VV_TRANS_SLV_TO_GLD_30M")
    assert all(".lh_vv_gold.dbo.gld_" in fq and "gld_init_" not in fq for fq in gld["TARGETS"][:-1])
    assert gld["TARGETS"][-1] == "sgr_visitvn_dev.lh_vv_gold.enr.gld_enr_poi_info"
    assert gld["TARGETS"][0].endswith(".gld_poi_legacy_id_map")
    prd = _scope_ns("gld", "sgr_visitvn_prd_batch")
    assert prd["SOURCES"] == ("sgr_visitvn_prd_batch",)
    assert gld["DICT_FQ"] == "sgr_visitvn_dev.lh_vv_silver.dbo.slv_ref_dictionary_amenities"
    assert gld["ENR_ML_FQ"] == "sgr_visitvn_dev.lh_vv_silver.dbo.slv_enr_poi_info_multi_lang"
    assert gld["ENR_DEST_FQ"] == "sgr_visitvn_dev.lh_vv_silver.dbo.slv_enr_poi_destination"
    for bad in ("", "x", "GLD"):
        try:
            _scope_ns(bad, "sgr_visitvn_dev")
        except RuntimeError:
            continue
        raise AssertionError(bad)
    assert 'p_scope = ""' in _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpparams")


def test_d12_write_guard_lock_and_missing_tables():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert "if fq not in TARGETS:" in main
    assert "if USE_LOCK:\n        for pl_name in LOCK_PLS:\n            refresh_flow_lock(pl_name, EXEC)" in main
    assert 'if p_mode == "RUN" and USE_LOCK:' in main
    check = "missing = [fq for fq in (*TARGETS, DICT_FQ, ENR_ML_FQ, ENR_DEST_FQ) if not table_exists(fq)]"
    assert check in main
    assert main.index(check) < main.index("EXEC = (")
    assert '"gil-" if SCOPE == "gld_init" else "lgp-"' in main
    for token in ("ctrl_", "saveAsTable", ".write.", "DROP", "TRUNCATE"):
        assert token not in main


def test_d12_source_priority_and_pins():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'PINS[ws] = {t: _parse_pin(given[t],' in main
    assert 'by_legacy = ids.join(higher_legacy, "legacy_poi_id", "left_semi")' in main
    assert 'by_new = ids.where(F.col("_new").isNotNull()).join(higher_new, "_new", "left_semi")' in main
    assert 'own = df.join(WIN[ws], "poi_id", "left_semi")' in main
    assert 'orphan = df.join(ALL_MASTER, "poi_id", "left_anti")' in main
    assert main.index("ALL_MASTER = ") < main.index('pm_pin = old("poi_master")')
    assert '"source_stats": SOURCE_STATS' in main


def test_d12_rerun_skips_unchanged_and_soft_deletes():
    """Second RUN must not UPDATE an unchanged LEGACY_INIT row; missing rows are soft-deleted; deleted rows revive."""
    pure = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace = {"quote_name": lambda fq: fq}
    exec(_func(pure, "legacy_upsert_sql"), namespace)  # noqa: S102
    cols = ["poi_id", "poi_name", "row_hash", "updated_at", "created_at", "deleted_at", "load_origin"]
    sql = namespace["legacy_upsert_sql"]("ws.lh_vv_gold.dbo.gld_init_srv_poi_info", "v", cols, ("poi_id",), False, (), True)
    matched = sql.split("WHEN MATCHED AND t.`load_origin` = 'LEGACY_INIT' AND (", 1)[1].split(") THEN UPDATE SET", 1)[0]
    assert "NOT (t.`poi_name` <=> s.`poi_name`)" in matched and "NOT (t.`row_hash` <=> s.`row_hash`)" in matched
    assert "updated_at" not in matched
    assert "t.`deleted_at` IS NOT NULL" in matched
    assert "t.`deleted_at` = NULL" in sql.split("THEN UPDATE SET", 1)[1].split("WHEN NOT MATCHED", 1)[0]
    gone = ("WHEN NOT MATCHED BY SOURCE AND t.`load_origin` = 'LEGACY_INIT' AND t.`deleted_at` IS NULL "
            "THEN UPDATE SET t.`deleted_at` = current_timestamp()")
    assert gone in sql
    assert "DELETE" not in sql
    plain = namespace["legacy_upsert_sql"]("ws.lh_vv_gold.dbo.t", "v", cols, ("poi_id",))
    assert "NOT MATCHED BY SOURCE" not in plain
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert "legacy_upsert_sql(fq, view, df.columns, pk, claim_null, keep_cols, True)" in main
    for name in ("info", "multi_lang", "review", "media", "amenity", "enr_info"):
        assert f'summary["{name}"]["soft_delete_n"] = stale_count(' in main
    for fq in ("INFO_FQ", "ML_FQ", "REV_FQ", "MEDIA_FQ", "AMENITY_FQ", "ENR_INFO_FQ"):
        assert re.search(rf"write_insert_only\(\s*{fq},[\s\S]{{0,400}}True", main)
    enr_cols = ["poi_id", "poi_name", "is_enriched_multi_lang", "is_enriched_destination",
                "row_hash", "updated_at", "created_at", "deleted_at", "load_origin"]
    enr_sql = namespace["legacy_upsert_sql"]("ws.lh_vv_gold.enr.gld_enr_poi_info", "v", enr_cols, ("poi_id",), False, (), True)
    assert "t.`load_origin` IS NULL" not in enr_sql
    assert "WHEN MATCHED AND t.`load_origin` = 'LEGACY_INIT'" in enr_sql
    assert gone in enr_sql


def test_d12_map_sync_hard_deletes_lost_rows():
    pure = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace = {"quote_name": lambda fq: fq}
    exec(_func(pure, "map_sync_sql"), namespace)  # noqa: S102
    cols = ["legacy_poi_id", "lang", "poi_id", "poi_id_status"]
    sql = namespace["map_sync_sql"]("ws.lh_vv_gold.dbo.gld_poi_legacy_id_map", "v", cols, ("legacy_poi_id",))
    assert "ON t.`legacy_poi_id` = s.`legacy_poi_id`" in sql
    assert "WHEN MATCHED AND (NOT (t.`lang` <=> s.`lang`) OR NOT (t.`poi_id` <=> s.`poi_id`)" in sql
    assert "WHEN NOT MATCHED THEN INSERT" in sql
    assert sql.endswith("WHEN NOT MATCHED BY SOURCE THEN DELETE")
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'write_insert_only(MAP_FQ, map_src.select(*id_cols), ("legacy_poi_id",), "map", "map", map_sync=True)' in main
    assert '"lost_n": lost_n' in main and '"field_drift_n": drift_n - lost_n' in main
    assert "map_rows = map_src.select(*id_cols)" in main


def test_d12_vi_key_block_once():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert main.count("F.row_number().over(vi_order)") == 1
    lost = 'mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")'
    assert main.index(lost) < main.index('stage = "destination"')
    assert "single_payload" not in main and "USER_DECISION" not in main


def test_d12_multi_lang_parents_after_run_state():
    """Cha multi_lang = trạng thái info sau RUN: dòng hồi sinh là cha, dòng LEGACY_INIT bị xoá mềm thì không."""
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    block = main.split("parents = (", 1)[1].split("detail = old(", 1)[0]
    assert 'info_src.select("poi_id").join(node_any, "poi_id", "left_anti")' in block
    assert 'not_legacy & F.col("deleted_at").isNull()' in block
    assert 'not_legacy = ~F.col("load_origin").eqNullSafe(F.lit("LEGACY_INIT"))' in main
    assert 'where("deleted_at IS NULL").select("poi_id")\n               .union(info_new' not in main


def test_gate201_claim_skips_pipeline_soft_deleted_rows():
    pure = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace = {"quote_name": lambda fq: fq}
    exec(_func(pure, "legacy_upsert_sql"), namespace)  # noqa: S102
    cols = ["media_id", "poi_id", "row_hash", "updated_at", "created_at", "deleted_at", "load_origin"]
    sql = namespace["legacy_upsert_sql"]("ws.lh_vv_gold.dbo.gld_srv_poi_media_gallery", "v", cols,
                                         ("media_id", "poi_id"), True, (), True)
    claim = next(line for line in sql.splitlines() if "t.`load_origin` IS NULL" in line)
    assert "t.`deleted_at` IS NULL" in claim and "t.`row_hash` = s.`row_hash`" in claim
    assert "t.`load_origin` = 'LEGACY_INIT'" in claim.split("UPDATE SET", 1)[1]


def test_gate202_run_requires_full_pins_and_pinned_dictionary():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'DICT_KEY = "slv_ref_dictionary_amenities"' in main
    assert 'ENR_ML_KEY = "slv_enr_poi_info_multi_lang"' in main
    assert 'ENR_DEST_KEY = "slv_enr_poi_destination"' in main
    assert 'if p_mode == "RUN":\n    complete = set(PINS_IN) == PIN_KEYS' in main
    assert "set(PINS_IN[ws]) == set(LEGACY_TABLES)" in main
    assert 'raise RuntimeError(f"RUN cần p_pin_json = pins của PLAN' in main
    assert 'DICT = spark.sql(f"SELECT * FROM {quote_name(DICT_FQ)} VERSION AS OF {PINS[DICT_KEY]}").cache()' in main
    assert "spark.table(DICT_FQ)" not in main
    assert "spark.table(ENR_ML_FQ)" not in main and "spark.table(ENR_DEST_FQ)" not in main
    assert "ENR_ML_IDS = _pinned_poi_ids(ENR_ML_FQ, PINS[ENR_ML_KEY]).cache()" in main
    assert "ENR_DEST_IDS = _pinned_poi_ids(ENR_DEST_FQ, PINS[ENR_DEST_KEY]).cache()" in main
    # 20261211-d13-label-code-contract: thêm lần đọc thứ 4 cho khối nhãn multi_lang, vẫn từ DICT đã ghim.
    assert main.count("DICT.where(") == 4
    assert 'label_relations(DICT.where(F.col("deleted_at").isNull()))' in main
    assert main.index("DICT = spark.sql(") < main.index('EXEC = (')
    assert main.index("complete = set(PINS_IN)") < main.index("acquire_flow_lock")


def test_d12_map_src_has_own_lineage():
    """map_rows = map_src; map_src không được dựng từ pm, nếu không pm.join(mp) là self-join (lang ambiguous)."""
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'map_src = (old("poi_master").select(F.col("poi_id").alias("legacy_poi_id"), "lang",' in main
    assert "map_src = (pm.select(" not in main
    assert main.index("map_rows = map_src.select(*id_cols)") < main.index('rows = pm.join(mp, pm["poi_id"] == mp["legacy_poi_id"])')


def test_d13_init_specs_match_init_tables_plus_owner():
    """20261211-d13-label-code-contract: INIT_SPECS info/multi_lang/amenity = init_tables (load_origin cuối, D-20) = d13constpy."""
    init_ns: dict = {}
    exec(_cell(_notebook("NB_SETUP_INITIAL_DDL.ipynb"), "init_tables"), init_ns)  # noqa: S102
    by_fq = {spec["fq"]: spec for spec in init_ns["TABLE_SPECS"]}
    d13: dict = {}
    exec(_cell(_notebook("NB_CREATE_DDL.ipynb"), "d13constpy"), d13)  # noqa: S102
    owner = ("load_origin", "STRING")
    expected = {
        "gld_init_srv_poi_info": ("gld_srv_poi_info", ("poi_id",), d13["INFO_NEW"]),
        "gld_init_srv_poi_multi_lang": ("gld_srv_poi_multi_lang", ("poi_id", "lang"), d13["ML_INIT_NEW"]),
        "gld_init_srv_poi_amenity": ("gld_srv_poi_amenity", ("poi_id", "amenity_group", "amenity", "lang"),
                                     d13["AMENITY_NEW"]),
    }
    specs = {spec["table"]: spec for spec in _specs()["INIT_SPECS"]}
    for table, (source, key, new_cols) in expected.items():
        spec = specs[table]
        assert spec["source"] == source and tuple(spec["key"]) == key, table
        cols = [(name, dtype) for name, dtype, _comment in spec["cols"]]
        original = _d22_init_cols(table, [(name, dtype) for name, dtype, _comment in by_fq[f"lh_vv_gold.dbo.{source}"]["cols"]])
        assert original[-1] == owner and cols == original, table  # D-20: init_tables đã có load_origin cuối
        assert cols == new_cols, table
    names = {table: [c[0] for c in spec["cols"]] for table, spec in specs.items()}
    assert "business_category_code" not in names["gld_init_srv_poi_info"]
    ml = names["gld_init_srv_poi_multi_lang"]
    assert ml[ml.index("review_summary") + 1:ml.index("review_summary") + 3] == [
        "business_sector_label", "business_category_label"]
    for old in ("enum_group_code", "enum_code", "enum_label"):
        assert old not in names["gld_init_srv_poi_amenity"]


def test_r2_sql_builders_unchanged_commit_order():
    """20261211-legacy-gold-init-reconcile & 20261221-legacy-init-gld-enr-poi-info: thứ tự bảy commit giữ nguyên; media_preflight trước ghi đầu."""
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    order = re.findall(r"written = write_insert_only\(\s*(\w+_FQ),", main)
    assert order == ["MAP_FQ", "INFO_FQ", "ML_FQ", "REV_FQ", "MEDIA_FQ", "AMENITY_FQ", "ENR_INFO_FQ"]
    assert main.index('stage = "media_preflight"') < main.index("write_insert_only(MAP_FQ")
