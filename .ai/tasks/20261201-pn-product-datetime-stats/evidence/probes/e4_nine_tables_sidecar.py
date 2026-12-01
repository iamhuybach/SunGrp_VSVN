# Probe e4 (read-only). Fabric DEV, notebook tạm. Không ghi, không đặt timeParserPolicy, không SELECT bảng silver.
# Câu hỏi: sidecar _delta_log/_stats/_latest_v1 của từng bảng trong chín bảng có min/max năm 5 chữ số
# ở src_created_at / src_updated_at không, và sidecar mới nhất khớp deltaVersion nào của bảng.
# Lưu output vào evidence/results/e4_nine_tables_sidecar.txt.

from pyspark.sql import functions as F

TABLES = [
    "slv_pn_product_posts", "slv_pn_products", "slv_pn_product_variants",
    "slv_pn_product_business_service_relation", "slv_pn_product_attributes",
    "slv_pn_product_attribute_values", "slv_pn_product_translations",
    "slv_pn_product_attribute_translations", "slv_pn_product_variant_translations",
]

for t in TABLES:
    fq = f"lh_vv_silver.dbo.{t}"
    loc = spark.sql(f"DESCRIBE DETAIL {fq}").first()["location"].rstrip("/")
    head = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()
    print("TABLE", t, "table_version", int(head["version"]))
    latest = loc + "/_delta_log/_stats/_latest_v1"
    try:
        print("  _last_stats", repr(mssparkutils.fs.head(latest + "/_last_stats", 64)))
        files = sorted(i.path for i in mssparkutils.fs.ls(latest) if i.name.endswith(".parquet"))
    except Exception as exc:
        print("  NO_SIDECAR", type(exc).__name__)
        continue
    print("  sidecar_files", len(files))
    for path in files[-2:]:
        df = spark.read.parquet(path)
        h = df.select("deltaVersion", "numRecords").first()
        ex = df.select(F.explode("columnStats").alias("c")).select("c.*")
        rows = ex.where(F.col("name").isin("src_created_at", "src_updated_at")).collect()
        print("  ", path.rsplit("/", 1)[-1], "deltaVersion", h["deltaVersion"], "numRecords", h["numRecords"])
        for r in rows:
            print("     ", r["name"], "min=", r["minValue"], "max=", r["maxValue"])
print("E4_DONE")
