"""Contract tests: rule EPOCH_AUTO_TS and the repair notebook NB_SETUP_PN_PRODUCT_TS (task 20261201-pn-product-datetime-stats)."""
import ast
import json
import re
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
NINE = {
    "slv_pn_product_posts",
    "slv_pn_products",
    "slv_pn_product_variants",
    "slv_pn_product_business_service_relation",
    "slv_pn_product_attributes",
    "slv_pn_product_attribute_values",
    "slv_pn_product_translations",
    "slv_pn_product_attribute_translations",
    "slv_pn_product_variant_translations",
}
OUT_OF_SCOPE = {
    "slv_pn_hotel_room_types",
    "slv_pn_hotel_rate_plans",
    "slv_pn_product_post_translations",
    "slv_pn_product_attribute_value_translations",
}
AUTO_SQL = (
    "CASE WHEN CAST(c AS BIGINT) = 0 THEN NULL "
    "WHEN c RLIKE '^[0-9]+$' AND length(c) = 13 THEN timestamp_millis(CAST(c AS BIGINT)) "
    "WHEN c RLIKE '^[0-9]+$' AND length(c) <= 10 THEN timestamp_seconds(CAST(c AS BIGINT)) END"
)


def _nb(name: str) -> dict:
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _cell_by(nb: dict, needle: str) -> str:
    return "".join(next(c["source"] for c in nb["cells"] if needle in "".join(c["source"])))


def _repair_cell() -> str:
    return _cell_by(_nb("NB_SETUP_PN_PRODUCT_TS.ipynb"), "def table_state")


def _lib_namespace() -> dict:
    """Chạy riêng phần thuần của cell convert_utils, không cần Spark."""
    tree = ast.parse(_cell_by(_nb("NB_LIB_EXTRACT_RAWDATA.ipynb"), "def time_rule_sql"))
    wanted_assign = {"CONVERT_RULES", "TIME_RULES", "EPOCH_FN", "EPOCH_AUTO_RULE", "ISO_INSTANT_RE", "UTC_SELF_CHECK"}
    body = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) in wanted_assign for t in node.targets):
            body.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in {"time_rule_sql", "unset_raw_sql"}:
            body.append(node)
    ns: dict = {"CAST_FN": "CAST"}
    exec(compile(ast.Module(body=body, type_ignores=[]), "lib", "exec"), ns)  # noqa: S102
    return ns


def _repair_namespace(*names: str) -> dict:
    tree = ast.parse(_repair_cell())
    body = []

    def _target_names(node):
        for t in node.targets:
            yield from (e.id for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Name))

    for node in tree.body:
        if isinstance(node, ast.Assign) and set(_target_names(node)) & set(names):
            body.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in set(names):
            body.append(node)
    ns: dict = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), "repair", "exec"), ns)  # noqa: S102
    return ns


def _table_configs(nb_name: str, needle: str):
    ns: dict = {}
    exec(_cell_by(_nb(nb_name), needle), ns)  # noqa: S102
    return ns["TABLE_CONFIGS"]


def _rule_counts(configs):
    counts: dict = {}
    for table in configs:
        for spec in table["columns"].values():
            rule = spec.get("rule")
            if rule and rule.startswith("EPOCH"):
                counts[rule] = counts.get(rule, 0) + 1
    return counts


def test_auto_rule_sql_boundaries():
    lib = _lib_namespace()
    assert lib["time_rule_sql"]("c", "EPOCH_AUTO_TS") == AUTO_SQL
    assert lib["time_rule_sql"]("c", "EPOCH_S_TS") == "CASE WHEN CAST(c AS BIGINT) = 0 THEN NULL ELSE timestamp_seconds(CAST(c AS BIGINT)) END"
    assert lib["time_rule_sql"]("c", "EPOCH_MS_TS") == "CASE WHEN CAST(c AS BIGINT) = 0 THEN NULL ELSE timestamp_millis(CAST(c AS BIGINT)) END"
    assert lib["time_rule_sql"]("c", "EPOCH_US_TS") == "CASE WHEN CAST(c AS BIGINT) = 0 THEN NULL ELSE timestamp_micros(CAST(c AS BIGINT)) END"


def test_auto_rule_not_in_epoch_fn():
    lib = _lib_namespace()
    assert sorted(lib["EPOCH_FN"]) == ["EPOCH_MS_TS", "EPOCH_S_TS", "EPOCH_US_TS"]
    assert "EPOCH_AUTO_TS" in lib["TIME_RULES"]
    assert "EPOCH_AUTO_TS" in lib["CONVERT_RULES"]
    assert lib["EPOCH_AUTO_RULE"] == "EPOCH_AUTO_TS"


def test_auto_rule_zero_is_unset():
    lib = _lib_namespace()
    for rule in ("EPOCH_AUTO_TS", "EPOCH_S_TS"):
        sql = lib["unset_raw_sql"](SimpleNamespace(convert_rule=rule, raw_col="x"))
        assert "= 0" in sql and "`x`" in sql
    assert lib["unset_raw_sql"](SimpleNamespace(convert_rule="NONE", raw_col="x")) == "false"
    assert lib["unset_raw_sql"](SimpleNamespace(convert_rule="ISO_UTC_TS", raw_col="x")) == "false"


def test_auto_self_check_cases():
    cases = [(raw, expected) for raw, rule, expected in _lib_namespace()["UTC_SELF_CHECK"] if rule == "EPOCH_AUTO_TS"]
    assert dict(cases) == {
        "1791562801123": 1791562801123,
        "1791562801": 1791562801000,
        "0": None,
        "17915628011": None,
        "253402214400": None,
        "17915628011234": None,
        "-1791562801": None,
        "abc": None,
    }


def test_registry_auto_rows_exactly_nine_tables():
    create = _table_configs("NB_CREATE_DDL.ipynb", "TABLE_CONFIGS = [")
    initial = _table_configs("NB_SETUP_INITIAL_DDL.ipynb", "TABLE_CONFIGS = [")
    assert create == initial
    assert _rule_counts(create) == {"EPOCH_AUTO_TS": 18, "EPOCH_S_TS": 22, "EPOCH_MS_TS": 11}
    auto = [
        (t["target_table"], name)
        for t in create
        for name, spec in t["columns"].items()
        if spec.get("rule") == "EPOCH_AUTO_TS"
    ]
    assert sorted(auto) == sorted((t, c) for t in NINE for c in ("src_created_at", "src_updated_at"))


def test_out_of_scope_rules_unchanged():
    configs = {t["target_table"]: t for t in _table_configs("NB_CREATE_DDL.ipynb", "TABLE_CONFIGS = [")}
    for name in OUT_OF_SCOPE & set(configs):
        for col, spec in configs[name]["columns"].items():
            assert spec.get("rule") != "EPOCH_AUTO_TS", (name, col)
    posts = configs["slv_pn_product_posts"]["columns"]
    assert posts["validity_from"]["rule"] == "EPOCH_S_TS"
    assert posts["validity_to"]["rule"] == "EPOCH_S_TS"
    assert configs["slv_pn_hotel_rate_plans"]["columns"]["valid_to"]["rule"] == "EPOCH_S_TS"


def test_repair_defaults_to_plan():
    nb = _nb("NB_SETUP_PN_PRODUCT_TS.ipynb")
    params = "".join(next(c["source"] for c in nb["cells"] if "parameters" in c.get("metadata", {}).get("tags", [])))
    assert 'p_apply = "false"' in params
    assert 'p_tables = ""' in params


def test_repair_pins():
    pins = _repair_namespace("PINS")["PINS"]
    assert set(pins) == NINE
    assert pins["slv_pn_product_posts"] == (8, 8)
    assert pins["slv_pn_products"] == (8, 7)
    assert all(v == (7, 7) for k, v in pins.items() if k not in {"slv_pn_product_posts", "slv_pn_products"})


def test_repair_has_no_forbidden_statement():
    code = _repair_cell()
    for token in ("DROP TABLE", "RESTORE", "VACUUM", "INSERT OVERWRITE", "DELETE", "TRUNCATE"):
        assert token not in code, token
    assert "timeParserPolicy" in code  # chỉ đọc để kiểm tra
    assert not re.search(r"conf\.set\([^)]*timeParserPolicy", code)
    assert code.count("conf.set(") == 1 and "conf.set(META_KEY" in code
    assert not re.search(r"(UPDATE|INSERT INTO|MERGE INTO)\s+\{?REG", code)
    assert "ctrl_cfg_schema_registry" in code and "UPDATE {REG}" not in code


def test_repair_fixed_expr():
    ns = _repair_namespace("LIMIT_S", "MS_LO", "MS_HI", "MARKER", "fixed_expr")
    assert (ns["LIMIT_S"], ns["MS_LO"], ns["MS_HI"], ns["MARKER"]) == (9999999999, 1000000000000, 9999999999999, 253402300799)
    assert ns["fixed_expr"]("src_created_at") == (
        "CASE WHEN unix_seconds(`src_created_at`) BETWEEN 1000000000000 AND 9999999999999 "
        "THEN timestamp_millis(unix_seconds(`src_created_at`)) ELSE `src_created_at` END AS `src_created_at`"
    )


def test_repair_lock_contract():
    code = _repair_cell()
    acquire = code[code.index("def acquire_lock"):code.index("def refresh_lock")]
    assert "lock_exec_id IS NULL" in acquire and "read_lock()" in acquire and "không bị cướp" in acquire
    release = code[code.index("def release_lock"):code.index("def rebuild")]
    assert "lock_exec_id = '{exec_id}'" in release
    apply_fn = code[code.index("def apply_table"):code.index("# --- Điểm vào")]
    assert "refresh_lock(exec_id)" in apply_fn
    main = code[code.index("# --- Điểm vào"):]
    assert re.search(r"try:\n(?:.*\n)+?\s*finally:\n\s+release_lock\(exec_id\)", main)
    # Nhận khoá nằm trong try để lỗi đọc chủ khoá vẫn đi qua finally (nhả theo exec_id của mình).
    assert main.index("    try:\n        acquire_lock(exec_id)") < main.index("release_lock(exec_id)")
    # Khoá luồng gold/enr: kiểm tra trước khi nhận, sau khi nhận, và trước mỗi lần ghi.
    assert main.count("assert_no_flow_lock()") == 2
    assert "assert_no_flow_lock()" in apply_fn
    assert "LIKE 'wm_flow__%'" in code


def test_repair_plan_before_write():
    main = _repair_cell()
    main = main[main.index("# --- Điểm vào"):]
    first_plan = main.index("plan = [table_state(n) for n in selected]")
    blocked_gate = main.index("có bảng BLOCKED, không ghi gì")
    lock_call = main.index("        acquire_lock(exec_id)")
    write_call = main.index("= apply_table(")
    assert first_plan < blocked_gate < lock_call < write_call
    assert "if not APPLY" not in main and "if APPLY:" in main


def test_repair_retry_only_own_commits():
    code = _repair_cell()
    assert 'TAG = "PN_TS_REBUILD:"' in code
    assert "startswith(TAG)" in code
    assert "PLANNED_RETRY" in code and "DONE" in code and "BLOCKED" in code


def test_repair_canary_not_a_sink():
    code = _repair_cell()
    assert "noop" not in code
    canary = code[code.index("def canary"):code.index("def shape")]
    # SELECT * đọc thật, giải mã trên executor, driver chỉ nhận một số đếm (không gom hay stream dòng về driver).
    assert "SELECT * FROM" in canary and ".rdd.mapPartitions(" in canary and ".sum()" in canary
    assert "toLocalIterator" not in canary and "toPandas" not in canary
    assert "LIMIT 1" in canary and "limit(1).count()" in canary
    assert "SELECT * FROM {fq}\").collect()" not in canary


def test_repair_registry_gate_is_exact_multiset():
    code = _repair_cell()
    assert "want_keys = {(t, c) for t in PINS for c in COLS}" in code
    assert "set(got_keys) != want_keys" in code and "len(got_keys) != 18" in code


def test_repair_done_requires_ownership_and_content():
    code = _repair_cell()
    state = code[code.index("def table_state"):code.index("def read_lock")] if "def flow_locks_held" not in code else code[code.index("def table_state"):code.index("def flow_locks_held")]
    done = state.index('info["status"] = "DONE"')
    for needle in ("owned and", "n_keys", "frames_differ(cur_frame, expected_frame(fq, loc, src_v))", "sidecar_clean(sc, head)"):
        assert needle in state and state.index(needle) < done, needle
    chain = code[code.index("def chain_owned"):code.index("def frames_differ")]
    assert "startswith(TAG)" in chain and "endswith(f\":{name}\")" in chain


def test_repair_rebuild_keeps_source_parallelism():
    code = _repair_cell()
    assert "coalesce(" not in code and "repartition(" not in code


def test_protected_notebooks_untouched_contract():
    for name in ("NB_SLV_PN_PRODUCT_SALE.ipynb", "NB_LIB_TRANSFORM_SLV_GLD.ipynb", "NB_GLD_SRV_PRODUCT_OFFER.ipynb"):
        path = ROOT / "notebooks" / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        if name == "NB_GLD_SRV_PRODUCT_OFFER.ipynb":
            continue  # tự đặt policy riêng từ trước, ngoài phạm vi
        assert "timeParserPolicy" not in text, name
