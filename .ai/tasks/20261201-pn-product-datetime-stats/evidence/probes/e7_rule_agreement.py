# Probe e7 (chỉ đọc). Fabric DEV, notebook tạm gắn lh_vv_silver. Không ghi, không đặt timeParserPolicy.
# Câu hỏi: lib NB_LIB_EXTRACT_RAWDATA đã deploy (từ commit git) và registry DEV có cùng rule EPOCH_AUTO_TS không.
# Cell 1 (chạy riêng một cell):   %run NB_LIB_EXTRACT_RAWDATA
# Cell 2: phần bên dưới. Lưu output vào evidence/results/e7_rule_agreement.txt.

EXPECTED_AUTO_SQL = (
    "CASE WHEN CAST(c AS BIGINT) = 0 THEN NULL "
    "WHEN c RLIKE '^[0-9]+$' AND length(c) = 13 THEN timestamp_millis(CAST(c AS BIGINT)) "
    "WHEN c RLIKE '^[0-9]+$' AND length(c) <= 10 THEN timestamp_seconds(CAST(c AS BIGINT)) END"
)  # khớp tests/test_pn_product_ts_contract.py::AUTO_SQL (CAST_FN = CAST khi ANSI tắt)

assert_utc_format()  # tự kiểm tra của lib, gồm tám ca EPOCH_AUTO_TS; sai thì ném ConfigError
got = time_rule_sql("c", "EPOCH_AUTO_TS")
print("CAST_FN", CAST_FN)
print("AUTO_SQL", got)
print("EPOCH_FN keys", sorted(EPOCH_FN))
print("TIME_RULES", TIME_RULES)
same = got == EXPECTED_AUTO_SQL.replace("CAST(", CAST_FN + "(")
print("AUTO_SQL_EQUALS_LOCAL_TEST", same)

reg = spark.sql("""
    SELECT convert_rule, count(*) AS n FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
    WHERE src_tbl = 'partner_raw_data' AND convert_rule LIKE 'EPOCH%' AND is_active = true
    GROUP BY convert_rule ORDER BY convert_rule
""").collect()
counts = {r["convert_rule"]: int(r["n"]) for r in reg}
print("REGISTRY_COUNTS", counts)
rows = spark.sql("""
    SELECT trg_tbl, trg_column, convert_rule FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
    WHERE convert_rule = 'EPOCH_AUTO_TS' ORDER BY trg_tbl, trg_column
""").collect()
print("AUTO_ROWS", len(rows))
for r in rows:
    print("  ", r["trg_tbl"], r["trg_column"], r["convert_rule"])
ok = same and counts == {"EPOCH_AUTO_TS": 18, "EPOCH_MS_TS": 11, "EPOCH_S_TS": 22} and len(rows) == 18 \
    and sorted(EPOCH_FN) == ["EPOCH_MS_TS", "EPOCH_S_TS", "EPOCH_US_TS"]
print("E7_PASS" if ok else "E7_FAIL")
