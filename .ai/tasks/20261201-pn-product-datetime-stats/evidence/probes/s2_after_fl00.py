# Script s2 (chỉ đọc): kiểm tra log và watermark sau khi chạy tay PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00 một lần (runbook bước 9, L1, L2, L5).
# Fabric DEV, notebook tạm gắn lh_vv_silver. Không ghi, không SELECT chín bảng silver. Dán output vào chat.

TABLES = [
    "slv_pn_product_posts", "slv_pn_products", "slv_pn_product_variants",
    "slv_pn_product_business_service_relation", "slv_pn_product_attributes",
    "slv_pn_product_attribute_values", "slv_pn_product_translations",
    "slv_pn_product_attribute_translations", "slv_pn_product_variant_translations",
]
in_list = ", ".join(f"'{t}'" for t in TABLES)

print("--- B1 watermark")
spark.sql("""
    SELECT watermark_id, status, lock_exec_id, lock_at, last_src_version, last_success_at, updated_at, error_message
    FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
    WHERE watermark_id = 'wm_transform_partner_raw_data' OR watermark_id LIKE 'wm_flow__%'
    ORDER BY watermark_id LIMIT 50
""").show(truncate=False)

print("--- L1 run extract partner (5 gần nhất)")
spark.sql("""
    SELECT exec_id, run_id, status, read_mode, src_version_from, src_version_to, read_rows, rejected_rows,
           tbl_success_count, tbl_failed_count, tbl_no_data_count, started_at, ended_at, error_message
    FROM lh_vv_ctrl.dbo.ctrl_log_run
    WHERE pl_name = 'PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00' AND src_tbl = 'partner_raw_data'
    ORDER BY started_at DESC LIMIT 5
""").show(truncate=False)

latest = spark.sql("""
    SELECT exec_id FROM lh_vv_ctrl.dbo.ctrl_log_run
    WHERE pl_name = 'PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00' AND src_tbl = 'partner_raw_data'
    ORDER BY started_at DESC LIMIT 1
""").collect()
if latest:
    ex = latest[0]["exec_id"]
    print("--- L2 chín bảng trong run mới nhất, exec_id =", ex)
    spark.sql(f"""
        SELECT trg_tbl, status, attempt_no, input_rows, inserted_rows, updated_rows, cast_null_rows, rejected_rows, error_message
        FROM lh_vv_ctrl.dbo.ctrl_log_table_run
        WHERE exec_id = '{ex}' AND trg_tbl IN ({in_list})
        ORDER BY trg_tbl LIMIT 50
    """).show(truncate=False)
else:
    print("L1 không có dòng nào")

print("--- B3 head chín bảng")
for t in TABLES:
    r = spark.sql(f"DESCRIBE HISTORY lh_vv_silver.dbo.{t} LIMIT 1").first()
    print(t, r["version"], r["operation"], r["userMetadata"], r["timestamp"])
