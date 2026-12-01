# Probe e3 (read-only). Fabric DEV, notebook tạm. Không ghi, không đặt timeParserPolicy, không chạy SELECT trên chín bảng silver.
# Câu hỏi: (A) registry DEV của chín bảng đang dùng convert_rule nào, (B) ai đang giữ lock của
# wm_transform_partner_raw_data, (C) version/lịch sử ngắn của chín bảng, (D) lib extract trên DEV có rule nào.
# Chỉ metadata (DESCRIBE, ctrl). Lưu output vào evidence/results/e3_dev_state_snapshot.txt.

try:
    print("policy=" + str(spark.conf.get("spark.sql.legacy.timeParserPolicy")))
except Exception as exc:
    print("policy=<unset>", type(exc).__name__)

TABLES = [
    "slv_pn_product_posts", "slv_pn_products", "slv_pn_product_variants",
    "slv_pn_product_business_service_relation", "slv_pn_product_attributes",
    "slv_pn_product_attribute_values", "slv_pn_product_translations",
    "slv_pn_product_attribute_translations", "slv_pn_product_variant_translations",
]
tbl_list = ", ".join(f"'{t}'" for t in TABLES)

print("--- A. registry DEV: convert_rule theo bảng cho 2 cột nguồn")
spark.sql(f"""
  SELECT trg_tbl, trg_column, convert_rule, data_type, is_active, src_tbl, trg_schema
  FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
  WHERE trg_tbl IN ({tbl_list}) AND trg_column IN ('src_created_at', 'src_updated_at')
  ORDER BY trg_tbl, trg_column
""").show(40, truncate=False)
spark.sql(f"""
  SELECT convert_rule, count(*) AS n
  FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
  WHERE trg_tbl IN ({tbl_list}) AND trg_column IN ('src_created_at', 'src_updated_at')
  GROUP BY convert_rule
""").show(truncate=False)

print("--- A2. mọi rule epoch đang dùng trong registry (toàn bộ), để đối chiếu phạm vi")
spark.sql("""
  SELECT convert_rule, count(*) AS n FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
  WHERE convert_rule LIKE 'EPOCH%' GROUP BY convert_rule
""").show(truncate=False)

print("--- B. watermark: nguồn partner và khoá luồng")
spark.sql("""
  SELECT watermark_id, status, lock_exec_id, lock_at, last_src_version, last_success_at, updated_at, flow_name
  FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
  WHERE watermark_id = 'wm_transform_partner_raw_data' OR watermark_id LIKE 'wm_flow__%'
""").show(truncate=False)

print("--- C. chín bảng: version mới nhất và 3 dòng history gần nhất (không collect cả history)")
for t in TABLES:
    fq = f"lh_vv_silver.dbo.{t}"
    n = spark.sql(f"DESCRIBE DETAIL {fq}").first()
    print(t, "numFiles", n["numFiles"], "sizeInBytes", n["sizeInBytes"])
    for r in spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 3").select("version", "timestamp", "operation", "userMetadata").collect():
        print("   v", r["version"], r["timestamp"], r["operation"], r["userMetadata"])

print("--- D. lib NB_LIB_EXTRACT_RAWDATA trên DEV (đếm token, không in nội dung)")
try:
    definition = notebookutils.notebook.getDefinition("NB_LIB_EXTRACT_RAWDATA")
    for token in ("EPOCH_AUTO_TS", "EPOCH_S_TS", "EPOCH_MS_TS", "EPOCH_FN", "pnepoch"):
        print("   ", token, definition.count(token))
    print("    length", len(definition))
except Exception as exc:
    print("LIB_DEFINITION_FAIL", type(exc).__name__, str(exc)[:200])
    print("-> kiểm tra tay: mở NB_LIB_EXTRACT_RAWDATA trên DEV, tìm EPOCH_AUTO_TS và EPOCH_S_TS, báo số lần xuất hiện")
print("E3_DONE")
