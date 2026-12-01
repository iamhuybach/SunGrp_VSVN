# Script s3 (chỉ đọc): kiểm tra nội dung lh_vv_silver.dbo.slv_pn_product_sale sau run 30M (runbook bước 10, phần kiểm tra thêm).
# Fabric DEV, notebook tạm gắn lh_vv_silver, phiên MỚI (không chạy NB_GLD_SRV_PRODUCT_OFFER trong phiên này).
# Không ghi, không đặt timeParserPolicy. Chỉ số tổng hợp, không in giá trị dòng. Dán output vào chat.

try:
    print("policy=" + str(spark.conf.get("spark.sql.legacy.timeParserPolicy")))
except Exception as exc:
    print("policy=<unset>", type(exc).__name__)

fq = "lh_vv_silver.dbo.slv_pn_product_sale"
print("--- history (3 commit gần nhất)")
for r in spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 3").select("version", "timestamp", "operation", "userMetadata").collect():
    print(r["version"], r["timestamp"], r["operation"], r["userMetadata"])

print("--- schema")
print([f"{f.name}:{f.dataType.simpleString()}" for f in spark.table(fq).schema.fields])

print("--- nội dung (tổng hợp)")
spark.sql(f"""
    SELECT count(*) AS n,
           count(DISTINCT product_id) AS n_product,
           sum(CASE WHEN product_post_id IS NULL THEN 1 ELSE 0 END) AS no_post,
           sum(CASE WHEN original_price IS NULL THEN 1 ELSE 0 END) AS no_original_price,
           sum(CASE WHEN marketing_price IS NULL THEN 1 ELSE 0 END) AS no_marketing_price,
           sum(CASE WHEN markup_percent IS NULL THEN 1 ELSE 0 END) AS no_markup,
           sum(CASE WHEN is_bookable THEN 1 ELSE 0 END) AS bookable,
           sum(CASE WHEN is_bookable IS NULL THEN 1 ELSE 0 END) AS bookable_null
    FROM {fq}
""").show(truncate=False)

print("--- đầu vào")
spark.sql("""
    SELECT (SELECT count(*) FROM lh_vv_silver.dbo.slv_pn_products) AS products,
           (SELECT count(*) FROM lh_vv_silver.dbo.slv_pn_product_posts) AS posts,
           (SELECT count(*) FROM lh_vv_silver.dbo.slv_pn_product_variants) AS variants
""").show(truncate=False)

print("--- product không có trong sale (mong đợi 0)")
print(spark.sql(f"""
    SELECT count(*) AS missing FROM lh_vv_silver.dbo.slv_pn_products p
    LEFT ANTI JOIN {fq} s ON p.id = s.product_id
""").collect()[0]["missing"])
print("S3_DONE")
