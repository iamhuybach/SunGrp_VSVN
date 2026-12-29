"""Contract checks for the one-time legacy gold init. No Spark."""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _notebook(name: str) -> dict:
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _cell(nb: dict, cell_id: str) -> str:
    return "".join(next(cell["source"] for cell in nb["cells"] if cell.get("id") == cell_id))


def _func(source: str, name: str) -> str:
    lines = source.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"def {name}("))
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("def ")), len(lines))
    return "\n".join(lines[start:end])


def test_owner_col_constants():
    source = _cell(_notebook("NB_LIB_TRANSFORM_SLV_GLD.ipynb"), "9ff87eee")
    start = source.index("TECH_COLUMNS = ")
    end = source.index("TABLE_PROPERTIES = ")
    namespace: dict = {}
    exec(source[start:end], namespace)  # noqa: S102
    assert namespace["OWNER_COL"] == "load_origin"
    assert namespace["TECH_NAMES"] == tuple(name for name, _dtype in namespace["TECH_COLUMNS"]) + ("load_origin",)


def test_sql_merge_target_without_owner_is_unchanged():
    source = _cell(_notebook("NB_LIB_TRANSFORM_SLV_GLD.ipynb"), "926a3f9c")
    namespace = {"quote_name": lambda fq: fq, "Optional": __import__("typing").Optional}
    exec(_func(source, "sql_merge_target"), namespace)  # noqa: S102
    sql = namespace["sql_merge_target"]("lh.dbo.t", "v", ["poi_id", "poi_name"], ("poi_id",), {})
    matched = "WHEN MATCHED AND (t.`row_hash` IS NULL OR t.`row_hash` <> s.`row_hash` OR t.`deleted_at` IS NOT NULL) THEN UPDATE SET"
    assert matched in sql
    assert "WHEN NOT MATCHED BY SOURCE AND t.`deleted_at` IS NULL THEN UPDATE SET" in sql
    assert "load_origin" not in sql


def test_sql_merge_target_owner_predicates():
    source = _cell(_notebook("NB_LIB_TRANSFORM_SLV_GLD.ipynb"), "926a3f9c")
    namespace = {"quote_name": lambda fq: fq, "Optional": __import__("typing").Optional}
    exec(_func(source, "sql_merge_target"), namespace)  # noqa: S102
    sql = namespace["sql_merge_target"]("lh.dbo.t", "v", ["poi_id"], ("poi_id",), {}, "load_origin")
    assert "t.`load_origin` = CAST(NULL AS STRING)" in sql
    assert "OR t.`load_origin` IS NOT NULL" in sql
    assert "WHEN NOT MATCHED BY SOURCE AND t.`deleted_at` IS NULL AND t.`load_origin` IS NULL THEN UPDATE SET" in sql


def test_merge_target_passes_owner_only_when_column_present():
    source = _cell(_notebook("NB_LIB_TRANSFORM_SLV_GLD.ipynb"), "926a3f9c")
    assert "owner = OWNER_COL if OWNER_COL in table_columns(fq) else None" in source
    assert "sql_merge_target(fq, view, cols, spec.pk, spec.soft_delete_set, owner, spec.deleted_flag)" in source
    assert "before_write()" in source
    assert "merge_target(trg_fq, df, spec, tag, lambda: refresh_flow_lock(pl, exec_id))" in source


def test_diff_counts_mirrors_owner():
    source = _func(_cell(_notebook("NB_LIB_TRANSFORM_SLV_GLD.ipynb"), "926a3f9c"), "diff_counts")
    assert "_t_own" in source
    assert 'F.col("_t_own").isNotNull()' in source
    assert 'F.col("_t_own").isNull()' in source


def test_insert_only_sql_has_no_update_or_delete():
    source = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace = {"quote_name": lambda fq: fq}
    exec(_func(source, "insert_only_sql"), namespace)  # noqa: S102
    sql = namespace["insert_only_sql"]("sgr_visitvn_dev.lh_vv_gold.dbo.t", "v", ["poi_id"], ("poi_id",))
    assert "WHEN NOT MATCHED THEN INSERT" in sql
    assert "UPDATE SET" not in sql
    assert "DELETE" not in sql


def test_legacy_upsert_updates_only_legacy_rows():
    source = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace = {"quote_name": lambda fq: fq}
    exec(_func(source, "legacy_upsert_sql"), namespace)  # noqa: S102
    sql = namespace["legacy_upsert_sql"](
        "sgr_visitvn_dev.lh_vv_gold.dbo.t",
        "v",
        ["poi_id", "poi_name", "created_at", "deleted_at", "load_origin"],
        ("poi_id",),
    )
    update = sql.split("UPDATE SET", 1)[1].split("WHEN NOT MATCHED", 1)[0]
    assert "t.`load_origin` = 'LEGACY_INIT'" in sql
    assert "WHEN NOT MATCHED THEN INSERT" in sql
    assert "t.`poi_name` = s.`poi_name`" in update
    assert "created_at" not in update
    # D-12: deleted_at chỉ được đặt NULL (hồi sinh dòng LEGACY_INIT đã xoá mềm), không chép từ nguồn.
    assert "t.`deleted_at` = s.`deleted_at`" not in update and "t.`deleted_at` = NULL" in update
    assert "load_origin" not in update
    plain = namespace["legacy_upsert_sql"](
        "sgr_visitvn_dev.lh_vv_gold.dbo.t", "v", ["poi_id", "row_hash", "load_origin"], ("poi_id",))
    claimed = namespace["legacy_upsert_sql"](
        "sgr_visitvn_dev.lh_vv_gold.dbo.t", "v", ["poi_id", "row_hash", "load_origin"], ("poi_id",), True)
    assert "load_origin IS NULL" not in plain
    assert "t.`load_origin` IS NULL AND t.`deleted_at` IS NULL AND t.`row_hash` = s.`row_hash`" in claimed
    assert "t.`load_origin` = 'LEGACY_INIT'" in claimed
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert '"info", "info", True, keep_cols=("destination_id",))' in main
    assert '"multi_lang", True)' in main
    assert 'display["experiences"].alias("experience")' in main
    assert '"media", "media", True, True)' in main
    assert 'MEDIA_FQ = f"{TARGET_WS}.lh_vv_gold.dbo.{PREFIX}srv_poi_media_gallery"' in _cell(
        _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpconst")


def test_new_poi_id_hash_order():
    source = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    google = source.index('uuid_md5(F.lit("google"), source_id)')
    partner = source.index('uuid_md5(source_id, F.lit("partner"))')
    assert google < partner
    assert "partner_portal" not in _func(source, "new_poi_id")


def test_init_target_workspace_param():
    notebook = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    constants = _cell(notebook, "lgpconst")
    assert 'p_target_ws = ""' in _cell(notebook, "lgpparams")
    assert "sgr_visitvn_dev" not in constants
    # D-12: nguồn theo p_scope; prd_batch là nguồn ưu tiên của luồng gld.
    assert 'PRD_WS = "sgr_visitvn_prd_batch"' in constants
    assert 'OLD_OF = {ws: f"{ws}.lh_vv_gold.dbo" for ws in SOURCES}' in constants
    for name in ("MAP_FQ", "INFO_FQ", "ML_FQ", "REV_FQ", "AMENITY_FQ", "MEDIA_FQ", "DICT_FQ"):
        assert f'{name} = f"{{TARGET_WS}}.' in constants
    main = _cell(notebook, "lgpmain")
    assert "sgr_visitvn_dev" not in main
    assert "_workspace_name() != TARGET_WS" in main
    assert "if fq not in TARGETS:" in main
    assert 'F.col("_s_legacy_poi_id").isNotNull()' in main
    assert "LEGACY_INIT:{EXEC}" in main
    assert "isinstance(raw, dict)" in main
    assert 'if status == "SUCCESS":' in main
    assert '"vi_key_lost_n"' in main


def test_legacyid_ddl_cell_contract():
    source = _cell(_notebook("NB_CREATE_DDL.ipynb"), "legacyidpy")
    assert "gld_poi_legacy_id_map" in source
    assert "CREATE TABLE IF NOT EXISTS" in source
    assert "ADD COLUMNS" in source
    assert 'OWNER = ("load_origin", "STRING")' in source
    for table in ("gld_srv_poi_info", "gld_srv_poi_multi_lang", "gld_srv_poi_review", "gld_srv_poi_amenity", "gld_srv_poi_media_gallery"):
        assert table in source
    assert "currentWorkspaceName" in source
    assert "sgr_visitvn_dev" not in source


def test_amenity_enum_values_and_dictionary_join():
    pure = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace = {}
    exec(_func(pure, "amenity_enum_values"), namespace)  # noqa: S102
    raw = (
        '{"facilities":{"specialty_tags":{"enum":["seafood_restaurant"," seafood_restaurant "],'
        '"type":"array"},"empty":{"enum":["", "  "]}}}'
    )
    rows = namespace["amenity_enum_values"](raw)
    assert rows == ["seafood_restaurant\x1ffacilities.specialty_tags"]
    flag = '{"parkingOptions":{"freeStreetParking":true}}'
    assert namespace["amenity_enum_values"](flag) == ["true\x1fparkingOptions.freeStreetParking"]
    assert namespace["amenity_enum_values"]("{") == []
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    const = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpconst")
    assert 'lh_vv_silver.dbo.slv_ref_dictionary_amenities"' in const
    assert ".ref_dictionary_amenities" not in const
    # 20261210-amenity-consumer-cutover Appendix C: raw / label / flag trên dòng is_category = false.
    assert '~F.col("is_category")' in main
    assert '(tok == F.col("d._raw"))' in main
    assert 'F.col("d.lang").isin("en", "vi") & (tok == F.col("d._label"))' in main
    assert r'F.element_at(F.split(path, "\\."), -1) == F.col("d._raw")' in main
    assert '(F.lower(F.trim(F.col("e.business_sector"))) == F.col("d._sector"))' in main
    # 20261211-d13-label-code-contract (A-4): khoá ghi đổi tên theo gold mới.
    assert '("poi_id", "amenity_group", "amenity", "lang"), "amenity", "amenity", True)' in main
    assert '("poi_id", "enum_group_code", "enum_code", "lang"), "amenity", "amenity", True)' not in main


def _hours_span(text: str) -> str:
    start = text.index("# BEGIN_HOURS_PURE")
    end = text.index("# END_HOURS_PURE") + len("# END_HOURS_PURE")
    return text[start:end]


def test_hours_block_is_verbatim_copy():
    gold = _cell(_notebook("NB_GLD_SRV_POI_INFO.ipynb"), "srvinfohours")
    init = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgphours")
    assert _hours_span(gold) == _hours_span(init)


def test_legacy_hours_rules():
    nb = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    namespace: dict = {}
    exec(_cell(nb, "lgphours"), namespace)  # noqa: S102
    exec(_func(_cell(nb, "lgppure"), "legacy_hours"), namespace)  # noqa: S102
    legacy_hours = namespace["legacy_hours"]
    assert legacy_hours("google", None) == (None, "NO_PERIODS")
    assert legacy_hours("partner", "[]") == (None, "NO_PERIODS")
    sunday = json.dumps([{
        "day_of_week": 0, "open_hour": 8, "open_minute": 0, "close_hour": 17, "close_minute": 0,
    }])
    value, err = legacy_hours("partner", sunday)
    assert err is None
    rows = json.loads(value)
    assert len(rows) == 7
    assert rows[6]["day_of_week"] == 7 and rows[6]["value"] == "08:00 - 17:00" and rows[6]["is_closed"] is False
    assert all(row["is_closed"] and row["value"] == "Đóng cửa" for row in rows[:6])
    extra = json.dumps([{
        "day_of_week": 1, "open_hour": 8, "open_minute": 0, "close_hour": 17, "close_minute": 0, "close_day": 1,
    }])
    value, err = legacy_hours("google", extra)
    assert err is None and value
    missing_close = json.dumps([{
        "day_of_week": 1, "open_hour": 8, "open_minute": 0, "close_hour": None, "close_minute": 0,
    }])
    assert legacy_hours("google", missing_close) == (None, "GOOGLE_BAD_TIME")
    assert legacy_hours("google", "{")[1] == "GOOGLE_INVALID_JSON"
    assert legacy_hours("google", "{}")[1] == "GOOGLE_NOT_ARRAY"
    assert legacy_hours("other", "[]") == (None, "SOURCE_NOT_GOOGLE_PARTNER")


def test_init_hours_and_holiday_paths():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert '"$.periods_json"' in main
    assert '"$.holiday_exceptions_json"' in main
    assert "F.udf(legacy_hours" in main
    assert "$.hours_weekday_text" not in main
    assert '"$.holiday_exceptions")' not in main


def test_init_rating_review_recommended():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    info = main.split('stage = "multi_lang"', 1)[0]
    assert 'old("poi_review")' in info
    # 20261211-legacy-gold-init-reconcile (D-06 U6): cờ cũ trước, NULL mới theo quy tắc partner.
    assert '.withColumn("is_recommended", F.coalesce(F.col("is_recommended"), is_p))' in info
    assert '.withColumn("is_recommended", is_p)' not in info
    assert 'F.when(is_g, F.col("_tr"))' in info
    assert 'F.when(is_g, F.col("_rc"))' in info
    assert '"review_count_dup_n"' in info
    assert '"hours_reason"' in info
    assert "info_src.count() != n_before" in info
    assert 'F.col("created_at").desc_nulls_last()' in info
    assert "F.row_number().over(vi_order)" in info
    assert '"vi_key_collision_n"' in info
    assert 'dropDuplicates(["_new"])' not in info


def test_legacy_hours_is_24_7():
    nb = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    namespace: dict = {}
    exec(_cell(nb, "lgphours"), namespace)  # noqa: S102
    exec(_func(_cell(nb, "lgppure"), "legacy_hours"), namespace)  # noqa: S102
    legacy_hours = namespace["legacy_hours"]
    case2 = namespace["google_hours"]('[{"open_hour":0,"open_minute":0,"day_of_week":0}]')[0]
    missing_close = json.dumps([{
        "day_of_week": 1, "open_hour": 8, "open_minute": 0, "close_hour": None, "close_minute": 0,
    }])
    sunday = json.dumps([{
        "day_of_week": 0, "open_hour": 8, "open_minute": 0, "close_hour": 17, "close_minute": 0,
    }])
    assert legacy_hours("google", missing_close, True) == (case2, "IS_24_7")
    assert legacy_hours("partner", None, True) == (case2, "IS_24_7")
    assert legacy_hours("google", "{", True) == (case2, "IS_24_7")
    assert legacy_hours("partner", sunday, True) == (case2, "IS_24_7")
    assert legacy_hours("google", "[]", True) == (case2, "IS_24_7")
    assert legacy_hours("other", "[]", True) == (None, "SOURCE_NOT_GOOGLE_PARTNER")
    assert legacy_hours("google", missing_close, False) == (None, "GOOGLE_BAD_TIME")
    rows = json.loads(case2)
    assert [row["day_of_week"] for row in rows] == [1, 2, 3, 4, 5, 6, 7]
    assert all(row["is_open_all_day"] is True and row["is_closed"] is False for row in rows)
    assert all("open_time" not in row and "close_time" not in row and "value" not in row for row in rows)


def test_init_is_24_7_path():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    info = main.split('stage = "multi_lang"', 1)[0]
    assert 'F.lower(F.trim(F.get_json_object(F.col("poi_opening_hours_json"), "$.is_24_7")))' in info
    assert '== F.lit("true")' in info
    assert '"$.periods_json"), is_247)' in info
    assert 'F.coalesce(F.col("_hours_reason")' in info
    assert '"hours_24_7_partner_n"' in info
    assert '.otherwise(F.coalesce(F.col("_hours_reason"), F.lit("NO_DETAIL")))' not in info
    assert 'total_reviews").cast("long")).cast("int").alias("review_count")' not in info


def test_destination_ids_shape_classes():
    source = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    assert 'DEST_ACCEPT = ("NULL", "EMPTY", "STRINGS")' in source
    namespace = {}
    exec(_func(source, "destination_ids_shape"), namespace)  # noqa: S102
    shape = namespace["destination_ids_shape"]
    assert shape(None) == "NULL"
    assert shape("") == "NOT_JSON" and shape("abc") == "NOT_JSON"
    assert shape('{"a":1}') == "NOT_ARRAY" and shape('"x"') == "NOT_ARRAY"
    assert shape("[]") == "EMPTY"
    assert shape('["a","b"]') == "STRINGS" and shape(' ["a"] ') == "STRINGS"
    assert shape('["a",null]') == "NULL_ELEMENT"
    assert shape("[1]") == "NON_STRING_ELEMENT" and shape('[["a"]]') == "NON_STRING_ELEMENT"


def test_init_destination_full_array_before_writes():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert "$[0]" not in main
    assert 'F.to_json(F.from_json(F.col("_ids"), "array<string>"))' in main
    assert '.otherwise(F.col("_ids")))' in main
    assert main.index('stage = "destination"') < main.index("write_insert_only(MAP_FQ")
    assert 'master_cols = ["is_recommended", "destination_name"]' in main
    assert main.index('.join(dest_one, "legacy_poi_id", "left")') < main.index("n_before = info_src.count()")


def test_init_ml_poi_name_per_lang():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'F.col("_pm_name").alias("poi_name")' in main
    assert "ml_src = picked.dropDuplicates()" in main
    assert "name_conflict_n" not in main
    assert 'ddl_hint("lgpnamepy")' in main
    assert 'return f"chạy {cell} của NB_CREATE_DDL trước"' in _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpconst")


def test_poi_name_ddl_cell_contract():
    source = _cell(_notebook("NB_CREATE_DDL.ipynb"), "lgpnamepy")
    assert 'NEW_COL = ("poi_name", "STRING")' in source
    assert 'ANCHOR = "lang"' in source
    order = ["held = True", "Dừng trước khi ghi", "_refresh_lock()", "ADD COLUMNS", "Sau khi ghi", "finally:"]
    assert [source.index(token) for token in order] == sorted(source.index(token) for token in order)
    code = "\n".join(line for line in source.splitlines() if not line.strip().startswith("#"))
    for token in ("DROP", "DELETE", "TRUNCATE", "INSERT", "UPDATE {CFG}", "sgr_visitvn_dev"):
        assert token not in code
    assert code.count("ADD COLUMNS") == 1 and " AFTER " in code
    assert "LEASE_MINUTES = 90" in source and "lock_exec_id = '{LOCK}'" in source
    assert "raise failed from cleanup_exc" in source


def test_init_enriched_pins_and_types():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert '"ai_enriched_poi"' in main
    assert "AI_TYPES" in main and "local_tips_or_neighborhood" in main
    assert main.index("AI_TYPES") < main.index('EXEC = (')
    assert 'ddl_hint("oldpricepy")' in main


def test_init_enriched_metrics_no_stop():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'stage = "enriched"' in main
    assert main.index('stage = "enriched"') < main.index("write_insert_only(MAP_FQ")
    assert "USER_DECISION" not in main
    assert '"lang_mismatch_n"' in main


def test_init_info_enriched_vi_row():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert main.index("n_before = info_src.count()") < main.index('F.col("_ai_lang") == "vi"')
    assert 'F.col("price_min").cast("decimal(18,2)")' in main
    assert 'F.col("price_max").cast("decimal(18,2)")' in main
    assert 'vi_key["_new"]' in main


def test_init_ml_story_tips_per_lang():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'ai["_ai_id"] == mp["legacy_poi_id"]' in main
    assert 'ai["_ai_lang"] == mp["lang"]' in main
    assert "enr_one = enr_ml.dropDuplicates()" in main
    assert "multi_lang guard: enriched join changed rows" in main


def test_init_old_tables_allowlist():
    import re
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert set(re.findall(r'old\("(\w+)"\)', main)) == {
        "poi_master", "poi_enrichment_display", "poi_detail", "poi_review", "poi_rating", "ai_enriched_poi",
    }


def test_init_destination_unchanged_guard():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert "destination_changed_n" in main
    assert main.index("destination_changed_n") < main.index("write_insert_only(INFO_FQ")
    assert 'load_origin = \'LEGACY_INIT\'' in main
    assert 'if p_mode == "RUN" and summary["info"]["destination_changed_n"] > 0:' not in main
    assert 'keep_cols=("destination_id",)' in main
    assert "pin không khớp map đã ghi" not in main
    # D-12: map ghi theo nguồn (map_sync_sql); dòng lệch ghi lại, dòng mất nguồn xoá cứng.
    assert 'write_insert_only(MAP_FQ, map_src.select(*id_cols), ("legacy_poi_id",), "map", "map", map_sync=True)' in main
    assert "map_rows = map_src.select(*id_cols)" in main
    source = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace = {"quote_name": lambda fq: fq}
    exec(_func(source, "legacy_upsert_sql"), namespace)  # noqa: S102
    sql = namespace["legacy_upsert_sql"](
        "ws.lh_vv_gold.dbo.t", "v",
        ["poi_id", "destination_id", "old_address", "created_at", "load_origin"],
        ("poi_id",), False, ("destination_id",),
    )
    update = sql.split("UPDATE SET", 1)[1].split("WHEN NOT MATCHED", 1)[0]
    assert "t.`old_address` = s.`old_address`" in update
    assert "t.`destination_id`" not in update
    assert "`destination_id`" in sql.split("WHEN NOT MATCHED THEN INSERT", 1)[1]


def test_init_ml_review_summary():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert '"ref_review_summary": "string"' in main
    assert main.index('ddl_hint("srvmlrevpy")') < main.index('EXEC = (')
    rs = main.split("rs = (ai.join", 1)[1].split("if ml_src.count() != n_ml:", 1)[0]
    assert '.where("review_summary IS NOT NULL").dropDuplicates()' in rs
    assert 'F.when(F.trim(F.col("_rs")) != ""' in rs
    assert "source_name" not in rs
    assert main.index("ml_src.join(rs_one") < main.index("multi_lang guard: enriched join changed rows")
    for name in ("review_summary_dup_n", "review_summary_filled_n", "review_summary_unplaced_n"):
        assert name in main


VI_KEY_BLOCK = """    vi_rows = (mp.where(F.col("lang") == "vi")
               .select(F.col("legacy_poi_id").alias("poi_id"), F.col("poi_id").alias("_new"), "source_name"))
    vi_collision_n = vi_rows.groupBy("_new").count().where("count > 1").count()
    arrived = old("poi_master").where(F.col("lang") == "vi").select("poi_id", "created_at")
    vi_order = Window.partitionBy("_new").orderBy(F.col("created_at").desc_nulls_last(), F.col("poi_id").desc())
    vi_key = (vi_rows.join(arrived, "poi_id", "left")
              .withColumn("_rn", F.row_number().over(vi_order))
              .where(F.col("_rn") == 1)
              .select("poi_id", "_new", "source_name"))"""

REV_ORDER = """    rev_order = Window.partitionBy("review_id").orderBy(
        F.col("rating_count").desc_nulls_last(), F.col("rating_overall").desc_nulls_last())"""


def test_init_vi_key_block_verbatim():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert VI_KEY_BLOCK in main
    assert main.count("F.row_number().over(vi_order)") == 1
    assert main.index(VI_KEY_BLOCK) < main.index('stage = "destination"')


def test_init_vi_key_losers_left_out():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    lost = 'mp = mp.join(vi_lost, "legacy_poi_id", "left_anti")'
    assert lost in main
    assert main.index(lost) < main.index('stage = "destination"')
    assert main.count("map_rows.where(\"poi_id_status = 'OK'\")") == 1
    assert 'write_insert_only(MAP_FQ, map_src.select(*id_cols),' in main


def test_init_no_conflict_branches():
    notebook = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    main = _cell(notebook, "lgpmain")
    pure = _cell(notebook, "lgppure")
    assert "single_payload" not in main and "single_payload" not in pure
    assert "USER_DECISION" not in main
    for token in (
        'F.size("_cmp") == 1', 'F.size("_vi") <= 1', 'F.size("_n") == 1',
        'F.size("_e") == 1', 'F.size("_f") == 1', 'F.max("blob_url")',
    ):
        assert token not in main


def test_init_info_from_vi_key_row():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert '.where(is_vi | (F.col("_has_vi") == 0))' in main
    assert '"no_vi_n"' in main
    assert '"cross_lang_diff_n"' in main


def test_init_review_pick_d13():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert REV_ORDER in main
    assert "F.rank().over(rev_order)" in main
    assert "row_number().over(rev_order)" not in main
    assert '"lost_present_n"' in main


def test_init_media_one_row_is_cover():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    notebook = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    assert main.count('.groupBy("poi_id", "media_id", "blob_url", "source_name")') == 1
    assert '"cover_and_gallery_n"' in main
    # 20261211-legacy-gold-init-reconcile (D-08): một cover mỗi POI theo thứ tự lang; _vi chỉ để đếm, không ghi.
    assert 'MEDIA_LANG_ORDER = ("vi", "en", "ko")' in _cell(notebook, "lgppure")
    assert "F.row_number().over(cover_order) == F.lit(1)" in main
    assert '.alias("_vi")' in main and "_vi = 0" in main


def test_init_amenity_label_drop_full_key():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    # 20261211-d13-label-code-contract (A-5): bỏ khoá theo khoá nguồn đủ 4 cột (src_key), tập giá trị thêm
    # category_group_code, category_group; khoá ghi (am_key) là khoá gold mới.
    assert 'src_key = ["poi_id", "enum_group_code", "enum_code", "lang"]' in main
    assert "am_w = Window.partitionBy(*src_key)" in main
    assert ('F.struct("business_sector", "amenity_group", "enum_label",\n'
            '                                                   "category_group_code", "category_group")).over(am_w)') in main
    assert 'label_drop_n = hit.where(F.col("_labels_n") > 1).select(*src_key).dropDuplicates().count()' in main
    assert 'am_key = ["poi_id", "amenity_group", "amenity", "lang"]' in main
    assert '"label_drop_n"' in main
    assert "single_payload(hit" not in main


def test_init_dup_key_reported_every_target():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert main.count('"dup_key_n"') >= 5


def _all_code(name: str) -> str:
    return "\n".join("".join(c["source"]) for c in _notebook(name)["cells"] if c["cell_type"] == "code")


def test_legacy_category_code_other_fallback_d11():
    """D-07 + D-11 (A1): `other` là ngành fallback được nhận; ngành ngoài từ điển khác vẫn dừng RUN; không alias, giữ nhãn."""
    for name in ("NB_SETUP_LEGACY_GOLD_POI.ipynb",):
        code = _all_code(name)
        assert 'LEGACY_FALLBACK_SECTORS = ("other",)' in code
        # tour & activities sửa ở dữ liệu nguồn: không ánh xạ nhãn ngành trong code.
        assert "LEGACY_SECTOR_ALIAS" not in code and "sector_alias_n" not in code
        assert 'sector_norm = F.lower(F.trim("business_sector"))' in code
        assert '.otherwise(F.coalesce(F.col("_code"), F.col("_sector_norm"))))' in code
        assert '.where(~F.col("_sector").isin(*LEGACY_FALLBACK_SECTORS))' in code
        assert '"sector_fallback_n"' in code
        assert 'if p_mode == "RUN" and summary["info"]["category_code"]["sector_not_in_dict"]:' in code
        # [SỬA 11/12] 20261211-d13-label-code-contract (D-07, D-10, A-3): A1 bị thay. business_category = mã vừa
        # tính, bỏ cột business_category_code; nhãn cũ chỉ còn ở multi_lang (D-06).
        assert 'info_src = info_src.drop("_sector_norm")' not in code
        assert code.count('withColumn("business_category"') == 1
        assert '(info_src.withColumn("business_category", F.col("business_category_code"))' in code
        assert '.drop("business_category_code", "_sector_norm"))' in code



# 20261211-d13-label-code-contract (architecture §9, §10, §23).
LABEL_BEGIN, LABEL_END = "# BEGIN_LABEL_RULE", "# END_LABEL_RULE"


def _label_block(notebook: str, cell_id: str) -> str:
    source = _cell(_notebook(notebook), cell_id)
    assert source.count(LABEL_BEGIN) == 1 and source.count(LABEL_END) == 1, (notebook, cell_id)
    return source[source.index(LABEL_BEGIN):source.index(LABEL_END) + len(LABEL_END)]


def _label_ns() -> dict:
    namespace: dict = {}
    exec(_label_block("NB_SETUP_LEGACY_GOLD_POI.ipynb", "lgppure"), namespace)  # noqa: S102 - hằng số và def
    return namespace


def test_d13_label_rule_block_identical():
    node = _label_block("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "srvmlbuild")
    legacy = _label_block("NB_SETUP_LEGACY_GOLD_POI.ipynb", "lgppure")
    assert node == legacy
    for name in ("label_relations", "_rel_join", "with_labels"):
        assert f"\ndef {name}(" in node
    # Cả hai notebook chỉ có một định nghĩa (không bản thứ hai ngoài khối).
    for notebook in ("NB_GLD_SRV_POI_MULTI_LANG.ipynb", "NB_SETUP_LEGACY_GOLD_POI.ipynb"):
        code = "\n".join("".join(c["source"]) for c in _notebook(notebook)["cells"] if c["cell_type"] == "code")
        assert code.count("def with_labels(") == 1 and code.count("def label_relations(") == 1, notebook
    # Legacy truyền nhãn business_category cũ theo (poi_id, lang) làm legacy_col (D-06); node không truyền.
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    assert 'lab = with_labels(lab, sec, cat, "_sc", "_cc", "_old_cat")' in main
    assert 'raise RuntimeError("multi_lang guard: label join changed rows")' in main
    assert '"label": ml_label,' in main
    for key in ("sector_label_missing_n", "category_label_missing_n", "en_fallback_n", "category_from_legacy_n"):
        assert f'"{key}"' in main, key
    assert '.groupBy("poi_id", "lang")\n               .agg(F.min("_oc").alias("_old_cat")' in main


def test_d13_label_precedence_constants():
    ns = _label_ns()
    assert ns["OTHER_CODE"] == "other" and ns["FALLBACK_LANG"] == "en"
    # A-2 / D-09: ngành lang -> en -> 'other'; loại (ngành, mã, lang) -> mã-là-ngành lang -> nhãn legacy -> en -> 'other'.
    assert ns["SECTOR_LABEL_ORDER"] == ("_sec_lang", "_sec_en", "_sec_other")
    assert ns["CATEGORY_LABEL_ORDER"] == ("_cat_lang", "_catsec_lang", "_cat_legacy", "_cat_en", "_catsec_en", "_cat_other")
    assert ns["LABEL_DICT_COLS"] == ("business_sector_code", "business_sector", "enum_code", "enum_label", "lang",
                                     "is_category")
    block = _label_block("NB_SETUP_LEGACY_GOLD_POI.ipynb", "lgppure")
    # Mỗi ô nhãn join đúng quan hệ và khoá.
    for line in (
        'out = _rel_join(df, sec, "_sec_lang", [("_k_code", s), ("_k_lang", lang)])',
        'out = _rel_join(out, sec, "_sec_en", [("_k_code", s), ("_k_lang", en)])',
        'out = _rel_join(out, cat, "_cat_lang", [("_k_sector", s), ("_k_code", c), ("_k_lang", lang)])',
        'out = _rel_join(out, cat, "_cat_en", [("_k_sector", s), ("_k_code", c), ("_k_lang", en)])',
        'out = _rel_join(out, sec, "_catsec_lang", [("_k_code", c), ("_k_lang", lang)])',
        'out = _rel_join(out, sec, "_catsec_en", [("_k_code", c), ("_k_lang", en)])',
        '.withColumn("_sec_other", F.when(s == OTHER_CODE, F.lit(OTHER_CODE)))',
        '.withColumn("_cat_other", F.when(c == OTHER_CODE, F.lit(OTHER_CODE)))',
        'F.coalesce(*[F.col(x) for x in SECTOR_LABEL_ORDER])',
        'F.coalesce(*[F.col(x) for x in CATEGORY_LABEL_ORDER])',
        '.drop(*SECTOR_LABEL_ORDER, *CATEGORY_LABEL_ORDER))',
    ):
        assert line in block, line
    # Nhãn legacy chỉ khi có mã và nhãn cũ không rỗng; quan hệ gộp về khoá duy nhất trước join (D-97).
    assert 'F.when(c.isNotNull() & (F.trim(F.col(legacy_col)) != ""), F.col(legacy_col))' in block
    assert block.count(".agg(F.min(") == 2 and 'd.where(F.col("is_category"))' in block
    assert block.count('"left"') == 1


def test_d13_legacy_amenity_key_renamed():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    stage = main[main.index("dictionary = (DICT.where("):]
    assert '"amenity_group", "enum_label", "category_group_code", "category_group",' in stage
    for alias in ('F.col("category_group_code").alias("category_group")',
                  'F.col("enum_group_code").alias("amenity_group")', 'F.col("enum_code").alias("amenity")',
                  'F.col("category_group").alias("category_group_label")',
                  'F.col("amenity_group").alias("amenity_group_label")',
                  'F.col("enum_label").alias("amenity_label")'):
        assert stage.count(alias) == 1, alias
    assert 'am_key = ["poi_id", "amenity_group", "amenity", "lang"]' in stage
    assert stage.index("am_src = (hit.where(") < stage.index("am_key = [")
    assert 'stale_count(am_src, AMENITY_FQ, am_key)' in stage
    assert '"dup_key_n": am_src.groupBy(*am_key).count()' in stage
    spec_source = _cell(_notebook("NB_SETUP_GLD_INIT_DDL.ipynb"), "gidspecs")
    assert "\"key\": ('poi_id', 'amenity_group', 'amenity', 'lang')" in spec_source


def test_d13_legacy_info_drops_code_column():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    for line in (
        'sector_code = F.when(sector_blank, F.lit(None).cast("string")).otherwise(F.lower(F.trim("business_sector")))',
        # GATE-004: sector_normalized_n và guard số dòng trong một aggregate.
        'F.sum(F.when(~F.col("business_sector").eqNullSafe(sector_code), 1).otherwise(0)).alias("norm")).first()',
        'summary["info"]["category_code"]["sector_normalized_n"] = int(irow["norm"] or 0)',
        'info_src = (info_src.withColumn("business_category", F.col("business_category_code"))',
        '.withColumn("business_sector", sector_code)',
        '.drop("business_category_code", "_sector_norm"))',
    ):
        assert line in main, line
    drop_at = main.index('.drop("business_category_code", "_sector_norm"))')
    assert main.index("irow = info_src.agg(") < drop_at < main.index('if int(irow["rows"]) != n_before:', drop_at)
    # Mã ngành/loại của multi_lang lấy theo info sau RUN: node sống giữ mã của node, còn lại lấy info_src.
    assert 'node_codes = (spark.table(INFO_FQ).where("load_origin IS NULL AND deleted_at IS NULL")' in main
    assert '.join(node_codes.select("poi_id"), "poi_id", "left_anti"))' in main
    spec_source = _cell(_notebook("NB_SETUP_GLD_INIT_DDL.ipynb"), "gidspecs")
    init_ns: dict = {}
    exec(spec_source.split("# BEGIN_GLD_INIT_SPECS", 1)[1].split("# END_GLD_INIT_SPECS", 1)[0], init_ns)  # noqa: S102
    srv_info_cols = [c[0] for c in next(s for s in init_ns["INIT_SPECS"] if s["table"] == "gld_init_srv_poi_info")["cols"]]
    assert "business_category_code" not in srv_info_cols


def test_d13_legacy_schema_guard_hint():
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    guards = (
        'if "business_category_code" in table_columns(INFO_FQ):',
        'if "business_category_label" not in table_columns(ML_FQ):',
        'if "amenity" not in table_columns(AMENITY_FQ):',
    )
    last_owner = main.index('raise RuntimeError(f"{fq} chưa có load_origin string: " + ddl_hint("legacyidpy"))')
    first_read = main.index("DICT = spark.sql(")
    for guard in guards:
        at = main.index(guard)
        assert last_owner < at < first_read, guard
        assert 'ddl_hint("d13py")' in main[at:at + 250].split("\nif ", 1)[0], guard
    assert main.count('ddl_hint("d13py")') == 3
    assert 'dict_missing = [c for c in (*LABEL_DICT_COLS, "category_group_code", "category_group") if c not in DICT.columns]' in main


def test_d13_gate004_multi_lang_label_dag_materialized_once():
    """GATE-004: DAG nhãn multi_lang persist một lần, một aggregate cho guard + metric, unpersist sau ghi và ở finally."""
    main = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")
    stage = main[main.index('stage = "multi_lang"\n    ML_PAY'):main.index('stage = "review"')]
    persist = 'lab = with_labels(lab, sec, cat, "_sc", "_cc", "_old_cat").persist(StorageLevel.MEMORY_AND_DISK)'
    assert stage.count(persist) == 1 and stage.count(".persist(") == 1
    assert "CACHED.append(lab)" in stage
    # Một aggregate trên lab: số dòng (guard) + metric nhãn + metric điền giá trị; không action riêng nào khác trên lab.
    agg = stage[stage.index("lrow = lab.agg("):stage.index(").first()", stage.index("lrow = lab.agg("))]
    for alias in ("rows", "s_miss", "c_miss", "en", "legacy", "name_n", "story_n", "tips_n", "rs_n"):
        assert f'.alias("{alias}")' in agg, alias
    assert stage.count("lab.agg(") == 1 and "lab.count()" not in stage
    guard = 'if int(lrow["rows"]) != n_lab:\n        raise RuntimeError("multi_lang guard: label join changed rows")'
    assert stage.index(persist) < stage.index("lrow = lab.agg(") < stage.index(guard)
    for removed in ('ml_src.where("poi_name IS NOT NULL").count()', 'ml_src.where("story IS NOT NULL").count()',
                    'ml_src.where("local_tips IS NOT NULL").count()',
                    'ml_src.where("review_summary IS NOT NULL").count()', '"candidates": ml_src.count()',
                    "before_parent - ml_src.count()"):
        assert removed not in stage, removed
    assert '"candidates": n_lab' in stage and '"no_parent_n": before_parent - n_lab' in stage
    # Unpersist sau consumer cuối (ghi multi_lang), trước stage sau.
    write = stage.index('written = write_insert_only(ML_FQ, to_target(ml_src, ML_FQ, batch_ts)')
    assert write < stage.index("lab.unpersist()")
    assert stage.count("lab.unpersist()") == 1
    # Lỗi giữa chừng: finally giải phóng CACHED trước khi nhả khoá, lỗi dọn cache không che lỗi chính.
    assert main.index("CACHED = []") < main.index("try:\n    if p_mode == \"RUN\" and USE_LOCK:")
    tail = main[main.rindex("finally:"):]
    assert tail.index("for cached_df in CACHED:") < tail.index("if locked:")
    assert "cached_df.unpersist()" in tail and 'summary["unpersist_error"]' in tail


# 20261211-legacy-gold-init-reconcile: R1 (D-04), U6 và U1 (D-06, D-08), R2 (D-05, D-07).
def _legacy_main() -> str:
    return _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgpmain")


def _between(source: str, start: str, end: str) -> str:
    i = source.index(start)
    return source[i:source.index(end, i)]


def test_r1_is_active_from_legacy_any_lang():
    main = _legacy_main()
    info = _between(main, 'stage = "info"', 'stage = "multi_lang"')
    assert 'F.max(F.when(F.col("_old_active") == F.lit(False), 1).otherwise(0)).alias("_inactive")' in info
    assert '(F.col("_inactive") == F.lit(0)).alias("is_active")' in info
    assert 'F.lit(True).alias("is_active")' not in info
    assert '"new_inactive_n": info_src.where("NOT is_active").count()' in info
    assert '"lost_row_inactive_n": lost_row_inactive_n' in info
    guard = 'for flag in ("is_active", "is_recommended"):\n    if dict(pm_pin.dtypes).get(flag) != "boolean":'
    assert main.index(guard) < main.index("EXEC = (")
    # is_active không nằm trong keep_cols: RUN phải ghi được false lên dòng LEGACY_INIT đã có.
    assert 'True, keep_cols=("destination_id",))' in info
    # R1 (c): media không đổi theo cờ của POI.
    assert 'F.lit(True).alias("is_active")' in _between(main, 'stage = "media_preflight"', "blob_conflict_n = ")


def test_u6_is_recommended_old_flag_then_partner():
    main = _legacy_main()
    line = '.withColumn("is_recommended", F.coalesce(F.col("is_recommended"), is_p))'
    metric = 'summary["info"]["recommended_from_old_n"] = info_src.where("is_recommended IS NOT NULL").count()'
    assert main.count(line) == 1 and main.index(metric) < main.index(line)
    assert 'master_cols = ["is_recommended", "destination_name"]' in main


def test_u1_media_all_langs_cover_order():
    notebook = _notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb")
    pure, main = _cell(notebook, "lgppure"), _cell(notebook, "lgpmain")
    namespace: dict = {}
    exec(next(ln for ln in pure.splitlines() if ln.startswith("MEDIA_LANG_ORDER = ")), namespace)  # noqa: S102
    assert namespace["MEDIA_LANG_ORDER"] == ("vi", "en", "ko")
    block = _between(main, 'stage = "media_preflight"', "blob_conflict_n = ")
    assert 'mp.select("legacy_poi_id", "poi_id", "lang", "source_name")' in block
    # GATE-002: thứ tự toàn phần, không dựa vào poi_detail.poi_id duy nhất.
    assert ('cover_order = Window.partitionBy("poi_id").orderBy(\n        lang_rank, F.col("lang"), '
            'F.col("legacy_poi_id").desc(), F.col("media_id"), F.col("blob_url"))') in block
    assert '"detail_dup_id_n": detail_dup_id_n' in main
    assert "parsed = det.select(" not in main and "vi_key" not in block
    # info.cover_id vẫn từ dòng vi_key (D-08).
    assert 'det = detail.join(vi_key, "poi_id", "inner")' in main
    assert '_j("poi_media_json", "$.cover.media_id").alias("cover_id")' in main


def test_u1_media_guard_before_first_write():
    main = _legacy_main()
    first_write = main.index("write_insert_only(MAP_FQ")
    guard = ('    if p_mode == "RUN" and blob_conflict_n:\n'
             '        raise RuntimeError(f"media guard: blob_conflict_n={blob_conflict_n}')
    assert main.index('stage = "media_preflight"') < main.index(guard) < first_write
    assert '"blob_conflict_n": blob_conflict_n' in main


def test_r2_keep_only_pinned_frames():
    """Frame persist không được đọc bảng đích: mọi lần đọc đích phải lazy để thấy đúng trạng thái trước/sau ghi."""
    main = _legacy_main()
    kept = re.findall(r"(?m)^    (\w+) = keep\((\w+)\)", main)
    assert kept and all(left == right for left, right in kept)
    names = {left for left, _ in kept}
    assert {"pm", "map_src", "mp", "vi_key", "rows", "info_src", "rev_src", "am_src"} <= names
    banned = {"stored", "compared", "info_existing", "info_new", "info_t", "node_any", "parents", "prev", "kept", "cat_hit",
              "info_out", "node_codes", "codes", "ml_existing", "ml_new"}
    assert not names & banned
    # Hai frame dựng ngay trong keep(...): chỉ từ old(...) hoặc từ frame đã persist.
    for start in ('DETAIL = keep(old("poi_detail")', "media_src = keep(cover_all"):
        block = _between(main, start, "\n    media_schema" if start.startswith("DETAIL") else "\n    blob_conflict_n")
        assert "_FQ" not in block and "spark.table(" not in block
    assert main.count("keep(") == len(kept) + 3  # + def keep, DETAIL, media_src
    tail = _between(main, "prev = spark.table(INFO_FQ)", 'stage = "multi_lang"')
    assert re.findall(r"(\w+) = keep\(", tail) == ["raw_rating", "review_cnt"]


def test_r2_timing_in_summary():
    main = _legacy_main()
    assert '"timing": TIMING' in main[main.index("summary = {"):main.index("CACHED = []")]
    body = main[main.index('try:\n    if p_mode == "RUN" and USE_LOCK:'):]
    stages = re.findall(r'(?m)^    stage = "(\w+)"$', body)
    marks = re.findall(r'(?m)^    mark\("(\w+)"\)\n    stage = "(\w+)"$', body)
    assert len(stages) == 12 and marks == [(name, name) for name in stages]
    assert 'except Exception:\n    mark("end")\n    status = "FAILED"' in body
    writer = _func(main, "write_insert_only")
    merge = writer.index('TIMING["merge_s"][slot]')
    assert writer.index("spark.sql(sql)") < merge < writer.index("result = _commit_lookup(fq, v_pre)")
    assert 'TIMING["dup_check_s"][slot]' in writer


def test_r2_sql_builders_unchanged():
    """Chuỗi kỳ vọng chụp từ code trước 20261211-legacy-gold-init-reconcile: ba hàm dựng MERGE không được đổi."""
    pure = _cell(_notebook("NB_SETUP_LEGACY_GOLD_POI.ipynb"), "lgppure")
    namespace: dict = {"quote_name": lambda fq: fq}
    for name in ("insert_only_sql", "legacy_upsert_sql", "map_sync_sql"):
        exec(_func(pure, name), namespace)  # noqa: S102
    cols = ["poi_id", "flag", "destination_id", "row_hash", "updated_at", "deleted_at", "load_origin"]
    insert = ("WHEN NOT MATCHED THEN INSERT (`poi_id`, `flag`, `destination_id`, `row_hash`, `updated_at`, `deleted_at`, "
              "`load_origin`)\nVALUES (s.`poi_id`, s.`flag`, s.`destination_id`, s.`row_hash`, s.`updated_at`, "
              "s.`deleted_at`, s.`load_origin`)")
    head = "MERGE INTO t1 AS t\nUSING v AS s\nON t.`poi_id` = s.`poi_id`\n"
    sets = "t.`flag` = s.`flag`, t.`row_hash` = s.`row_hash`, t.`updated_at` = s.`updated_at`"
    assert namespace["insert_only_sql"]("t1", "v", cols, ("poi_id",)) == head + insert
    assert namespace["legacy_upsert_sql"]("t1", "v", cols, ("poi_id",), True, ("destination_id",), True) == (
        head
        + "WHEN MATCHED AND t.`load_origin` = 'LEGACY_INIT' AND (NOT (t.`flag` <=> s.`flag`) OR "
        + "NOT (t.`row_hash` <=> s.`row_hash`) OR t.`deleted_at` IS NOT NULL) "
        + f"THEN UPDATE SET {sets}, t.`deleted_at` = NULL\n"
        + "WHEN MATCHED AND t.`load_origin` IS NULL AND t.`deleted_at` IS NULL AND t.`row_hash` = s.`row_hash` "
        + f"THEN UPDATE SET {sets}, t.`load_origin` = 'LEGACY_INIT'\n"
        + insert + "\n"
        + "WHEN NOT MATCHED BY SOURCE AND t.`load_origin` = 'LEGACY_INIT' AND t.`deleted_at` IS NULL "
        + "THEN UPDATE SET t.`deleted_at` = current_timestamp(), t.`updated_at` = current_timestamp()")
    assert namespace["map_sync_sql"]("t1", "v", ["legacy_poi_id", "poi_id"], ("legacy_poi_id",)) == (
        "MERGE INTO t1 AS t\nUSING v AS s\nON t.`legacy_poi_id` = s.`legacy_poi_id`\n"
        "WHEN MATCHED AND (NOT (t.`poi_id` <=> s.`poi_id`)) THEN UPDATE SET t.`poi_id` = s.`poi_id`\n"
        "WHEN NOT MATCHED THEN INSERT (`legacy_poi_id`, `poi_id`)\nVALUES (s.`legacy_poi_id`, s.`poi_id`)\n"
        "WHEN NOT MATCHED BY SOURCE THEN DELETE")


def test_gate001_helpers_never_rebound():
    """GATE-001: biến trùng tên hàm (keep = DataFrame) làm mọi PLAN/RUN lỗi; mỗi hàm/hằng helper chỉ gán một lần."""
    tree = ast.parse(_legacy_main())
    functions = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    assert {"keep", "release", "mark", "write_insert_only"} <= set(functions) and len(functions) == len(set(functions))
    stored = [node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)]
    assert not set(functions) & set(stored)
    assert stored.count("TIMING") == stored.count("_clock") == 1


def test_enr_poi_info_init_invariants_and_pipeline_ownership():
    """20261221-legacy-init-gld-enr-poi-info: INV-01..INV-11 contract guards for enr.gld_enr_poi_info."""
    main = _legacy_main()
    # INV-01 & INV-10 (D-04, D-05): all enr_* work runs inside stage="enr_info" after AMENITY_FQ commits, pure Catalyst (no info_src/hours_udf).
    stage = _between(main, 'stage = "enr_info"', 'mark("end")')
    assert 'enr_active_ids = enr_poi_flags.where((F.col("_inactive") == 0) & (F.col("_has_vi") == 1)).select("poi_id")' in stage
    stage_code = "\n".join(ln for ln in stage.splitlines() if not ln.strip().startswith("#"))
    assert 'info_src' not in stage_code and 'hours_udf' not in stage_code and 'spark.table(INFO_FQ)' not in stage_code
    assert main.index('write_insert_only(\n            AMENITY_FQ') < main.index('stage = "enr_info"')
    assert 'try_cast(review_date AS TIMESTAMP)' in stage and '{"timeZone": "UTC"}' in stage
    assert 'spark.conf.set("spark.sql.session.timeZone", "UTC")' in stage
    assert 'def _parse_pin(val, label):' in main
    # INV-03: NB_ENR_POI_INFO SPEC keeps write_mode="MERGE" and no keep_owner_col so slv_gld_lib protects LEGACY_INIT.
    enr_node = (ROOT / "lakehouse" / "nodes" / "enrich" / "enr_poi_info.py").read_text(encoding="utf-8")
    assert 'write_mode="MERGE"' in enr_node
    assert "keep_owner_col" not in enr_node
    # INV-04: fail-closed preflight for ENR_INFO_FQ load_origin and silver poi_id before any source read.
    enr_owner_guard = 'if table_columns(ENR_INFO_FQ).get("load_origin") != "string":'
    assert enr_owner_guard in main
    assert main.index(enr_owner_guard) < main.index("DICT = spark.sql(")
    assert 'for fq in (ENR_ML_FQ, ENR_DEST_FQ):' in main
    # INV-07 & INV-09: google-only guard, enrich_flag_null guard, and two-way primary_type column-coverage check.
    assert 'enr_col_mismatch = sorted((enr_unloaded ^ {"primary_type"}) | enr_extra_cols)' in stage
    assert '"google_cols_not_google"' in stage and '"enrich_flag_null"' in stage
    assert 'F.lit("vi").alias("language_code")' in stage
    assert 'write_insert_only(ENR_INFO_FQ, to_target(enr_src, ENR_INFO_FQ, batch_ts), ("poi_id",), "enr_info", "enr_info", True)' in stage
    # INV-11: dual-lock acquire, refresh, and per-lock reverse release without masking FAILED.
    tail = main[main.rindex("finally:"):]
    assert "for pl_name in reversed(locked):" in tail
    assert 'if status == "SUCCESS":' in tail
    assert "for pl_name in LOCK_PLS:" in main
    assert "locked.append(pl_name)" in main


def test_legacy_info_populates_and_guards_source_id():
    """20261229-fix-gld-srv-poi-info-null-source-id: stage info populates source_id from mp and guards non-null."""
    main = _legacy_main()
    info = _between(main, 'stage = "info"', 'stage = "multi_lang"')
    assert 'mp["poi_id"], mp["legacy_poi_id"], mp["source_name"], mp["source_id"]' in info
    assert 'F.struct("source_name", "source_id", *CMP)' in info
    assert '.select("poi_id", "source_name", "source_id", *CMP,' in info
    assert '"source_id_null_n": info_src.where("source_id IS NULL OR trim(source_id) = \'\'").count()' in info
    guard = 'if p_mode == "RUN" and summary["info"]["source_id_null_n"]:'
    assert guard in info
    assert info.index(guard) < info.index('info_out = to_target(info_src.drop("_inactive"), INFO_FQ, batch_ts)')

