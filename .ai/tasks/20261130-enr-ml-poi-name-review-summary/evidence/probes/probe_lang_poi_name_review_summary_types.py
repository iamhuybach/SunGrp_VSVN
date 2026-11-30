# Môi trường: Fabric DEV. Notebook gắn lakehouse lh_vv_bronze. Chỉ đọc. Không ghi, MERGE, OPTIMIZE.
# Điều kiện: bảng lh_vv_bronze.dbo.brz_enrichment_result có thật. Chạy cả file này trong một cell.
# Tham số: không có. Lọc trim(event_type) = LANG. Path khóa data.poi_name và data.review_summary. Không đổi path.
# Bước 1: Mở notebook trên lh_vv_bronze trong Fabric DEV.
# Bước 2: Dán toàn bộ file này vào một cell.
# Bước 3: Chạy cell đó.
# Bước 4: Copy toàn bộ phần in.
# Đạt: có DATA_TYPE, LANG_ROWS, KIND_COUNTS cho cả hai field, SUM_CHECK = PASS và tổng bằng LANG_ROWS.
# Không đạt: exception hoặc SUM_CHECK = FAIL. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_lang_poi_name_review_summary_types.txt
# Giới hạn: chỉ count và nhãn kiểu. Không in giá trị JSON, tên, hay review. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.
# Quyết định: kiểu JSON và null, vắng key, hoặc blank của hai path trên dòng LANG.

import json

from pyspark.sql import functions as F
from pyspark.sql.types import IntegerType, StringType, StructField, StructType

TABLE = "lh_vv_bronze.dbo.brz_enrichment_result"
LIMIT = 50
KEYS = ("poi_name", "review_summary")

frame = spark.table(TABLE)
data_type = frame.schema["data"].dataType
print("## DATA_TYPE")
print(data_type.simpleString())
if not isinstance(data_type, StringType):
    print("\n## STOP")
    print("DATA_NOT_STRING")
    raise SystemExit(0)

lang = frame.filter(F.trim(F.col("event_type").cast("string")) == F.lit("LANG"))
lang_rows = lang.count()
print("\n## LANG_ROWS")
print(lang_rows)


def classify(raw, key):
    if raw is None:
        return ("data_null", None)
    if not isinstance(raw, str):
        raw = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
    try:
        obj = json.loads(raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        return ("bad_json", None)
    if not isinstance(obj, dict):
        return ("data_not_object", None)
    if key not in obj:
        return ("key_absent", None)
    value = obj[key]
    if value is None:
        return ("json_null", None)
    if isinstance(value, str):
        kind = "blank_string" if value.strip() == "" else "string"
        return (kind, len(value))
    if isinstance(value, bool):
        return ("boolean", None)
    if isinstance(value, (int, float)):
        return ("number", None)
    if isinstance(value, list):
        return ("array", None)
    if isinstance(value, dict):
        return ("object", None)
    return ("other", None)


out_schema = StructType([
    StructField("poi_kind", StringType()),
    StructField("poi_len", IntegerType()),
    StructField("rev_kind", StringType()),
    StructField("rev_len", IntegerType()),
])


def both(raw):
    poi_kind, poi_len = classify(raw, "poi_name")
    rev_kind, rev_len = classify(raw, "review_summary")
    return (poi_kind, poi_len, rev_kind, rev_len)


labeled = lang.withColumn("_k", F.udf(both, out_schema)(F.col("data").cast("string")))
long = labeled.select(F.explode(F.array(
    F.struct(F.lit("poi_name").alias("field"), F.col("_k.poi_kind").alias("kind"), F.col("_k.poi_len").alias("n")),
    F.struct(F.lit("review_summary").alias("field"), F.col("_k.rev_kind").alias("kind"), F.col("_k.rev_len").alias("n")),
)).alias("x")).select("x.field", "x.kind", "x.n")
counts = (
    long.groupBy("field", "kind")
    .agg(F.count(F.lit(1)).alias("rows"), F.max("n").alias("max_chars"))
    .orderBy("field", F.desc("rows"), "kind")
)
rows = counts.limit(LIMIT).collect()
print("\n## KIND_COUNTS")
print("field\tkind\trows\tmax_chars")
for row in rows:
    max_chars = "" if row["max_chars"] is None else str(row["max_chars"])
    print(f"{row['field']}\t{row['kind']}\t{row['rows']}\t{max_chars}")

print("\n## SUM_CHECK")
by_field = {key: 0 for key in KEYS}
for row in counts.collect():
    by_field[row["field"]] = by_field.get(row["field"], 0) + int(row["rows"])
for key in KEYS:
    status = "PASS" if by_field[key] == lang_rows else "FAIL"
    print(f"{key}\tsum={by_field[key]}\texpected={lang_rows}\t{status}")

print("\n## STOP")
