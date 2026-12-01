# Script s1 (chỉ đọc) = baseline B1-B3 + probe e7 của runtime-runbook.md. Fabric DEV, notebook tạm, gắn lh_vv_silver.
# Điều kiện: đã deploy NB_LIB_EXTRACT_RAWDATA và NB_SETUP_PN_PRODUCT_TS từ commit 84b13a2 (không sync HEAD cũ 09babe3).
# Không ghi, không đặt timeParserPolicy, không SELECT dữ liệu chín bảng.
#
# CELL 1 (chạy riêng một cell):
#     %run NB_LIB_EXTRACT_RAWDATA
#
# CELL 2: dán phần dưới đây. Gửi nguyên output vào chat (hoặc lưu evidence/results/s1_baseline_e7.txt).

TABLES = [
    "slv_pn_product_posts", "slv_pn_products", "slv_pn_product_variants",
    "slv_pn_product_business_service_relation", "slv_pn_product_attributes",
    "slv_pn_product_attribute_values", "slv_pn_product_translations",
    "slv_pn_product_attribute_translations", "slv_pn_product_variant_translations",
]

try:
    print("policy=" + str(spark.conf.get("spark.sql.legacy.timeParserPolicy")))
except Exception as exc:
    print("policy=<unset>", type(exc).__name__)

print("--- B1 watermark (mong đợi mọi lock_exec_id NULL)")
spark.sql("""
    SELECT watermark_id, status, lock_exec_id, lock_at, last_src_version, last_success_at, updated_at
    FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
    WHERE watermark_id = 'wm_transform_partner_raw_data' OR watermark_id LIKE 'wm_flow__%'
    ORDER BY watermark_id LIMIT 50
""").show(truncate=False)

print("--- B2 registry EPOCH_AUTO_TS (mong đợi 18 dòng)")
rows = spark.sql("""
    SELECT trg_tbl, trg_column, convert_rule FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
    WHERE convert_rule = 'EPOCH_AUTO_TS' AND is_active = true ORDER BY trg_tbl, trg_column LIMIT 50
""").collect()
print("B2_ROWS", len(rows))

print("--- B3 head của chín bảng (mong đợi posts 8, products 8, bảy bảng còn lại 7)")
for t in TABLES:
    r = spark.sql(f"DESCRIBE HISTORY lh_vv_silver.dbo.{t} LIMIT 1").first()
    print(t, r["version"], r["operation"], r["userMetadata"], r["timestamp"])

print("--- e7 rule agreement")
EXPECTED_AUTO_SQL = (
    "CASE WHEN CAST(c AS BIGINT) = 0 THEN NULL "
    "WHEN c RLIKE '^[0-9]+$' AND length(c) = 13 THEN timestamp_millis(CAST(c AS BIGINT)) "
    "WHEN c RLIKE '^[0-9]+$' AND length(c) <= 10 THEN timestamp_seconds(CAST(c AS BIGINT)) END"
)
assert_utc_format()
got = time_rule_sql("c", "EPOCH_AUTO_TS")
print("CAST_FN", CAST_FN)
print("AUTO_SQL", got)
print("EPOCH_FN keys", sorted(EPOCH_FN))
same = got == EXPECTED_AUTO_SQL.replace("CAST(", CAST_FN + "(")
print("AUTO_SQL_EQUALS_LOCAL_TEST", same)
reg = spark.sql("""
    SELECT convert_rule, count(*) AS n FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
    WHERE src_tbl = 'partner_raw_data' AND convert_rule LIKE 'EPOCH%' AND is_active = true
    GROUP BY convert_rule ORDER BY convert_rule
""").collect()
counts = {r["convert_rule"]: int(r["n"]) for r in reg}
print("REGISTRY_COUNTS", counts)
ok = (
    same and counts == {"EPOCH_AUTO_TS": 18, "EPOCH_MS_TS": 11, "EPOCH_S_TS": 22} and len(rows) == 18
    and sorted(EPOCH_FN) == ["EPOCH_MS_TS", "EPOCH_S_TS", "EPOCH_US_TS"]
)
print("E7_PASS" if ok else "E7_FAIL")
