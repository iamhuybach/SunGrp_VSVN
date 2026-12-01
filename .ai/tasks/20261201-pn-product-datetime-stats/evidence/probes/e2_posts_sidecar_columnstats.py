# Probe e2 (read-only). Fabric DEV, notebook tạm. Không ghi, không xoá, không đổi property, không đặt timeParserPolicy.
# Câu hỏi: sidecar _latest_v1 của slv_pn_product_posts dừng ở version nào, cột nào giữ chuỗi 58774,
# và _last_stats trỏ tới đâu. Chỉ đọc cột string của sidecar (minValue/maxValue), không đọc bảng dữ liệu.
# Lưu output vào evidence/results/e2_posts_sidecar_columnstats.txt (tối đa 50 dòng chính, không dữ liệu cá nhân).

from pyspark.sql import functions as F

fq = "lh_vv_silver.dbo.slv_pn_product_posts"
loc = spark.sql(f"DESCRIBE DETAIL {fq}").first()["location"].rstrip("/")
log = loc + "/_delta_log"
latest = log + "/_stats/_latest_v1"

print("--- _last_stats (21 byte)")
print(repr(mssparkutils.fs.head(latest + "/_last_stats", 64)))

print("--- _delta_log json: số file và version lớn nhất")
names = [i.name for i in mssparkutils.fs.ls(log) if i.name.endswith(".json")]
print("json_count", len(names), "max", max(names) if names else None)

print("--- _latest_v1 parquet: deltaVersion, numRecords, số cột có 58774 trong min/max")
files = sorted(i.path for i in mssparkutils.fs.ls(latest) if i.name.endswith(".parquet"))
for path in files:
    df = spark.read.parquet(path)
    head = df.select("deltaVersion", "numRecords", "modificationTime").first()
    ex = df.select(F.explode("columnStats").alias("c")).select("c.*")
    bad = ex.where(
        F.col("minValue").contains("58774") | F.col("maxValue").contains("58774")
    ).select("name", "type", "minValue", "maxValue", "nullCount")
    rows = bad.limit(10).collect()
    print(path.rsplit("/", 1)[-1], "deltaVersion", head["deltaVersion"], "numRecords", head["numRecords"],
          "bad_cols", len(rows))
    for r in rows:
        print("   ", r["name"], r["type"], "min=", r["minValue"], "max=", r["maxValue"], "nulls=", r["nullCount"])

print("--- cột timestamp trong sidecar mới nhất (name, type, min, max)")
path = files[-1]
ex = spark.read.parquet(path).select(F.explode("columnStats").alias("c")).select("c.*")
for r in ex.where(F.col("name").rlike("src_(created|updated)_at|created_at|updated_at|validity")).collect():
    print("   ", r["name"], r["type"], "min=", r["minValue"], "max=", r["maxValue"])
print("E2_DONE")
