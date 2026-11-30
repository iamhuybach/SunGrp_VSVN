# Môi trường: Fabric DEV. Chỉ đọc. Không ghi, MERGE, OPTIMIZE. Không in giá trị review.
# Nguồn: sgr_visitvn_prd_batch.lh_vv_gold.dbo.ai_enriched_poi. Cùng OLD ở cell lgpconst của NB_SETUP_LEGACY_GOLD_POI.
# Version: history mới nhất. Đó là pin mặc định khi p_pin_json không ghim ai_enriched_poi.
# Tham số: không có. Cột khóa: ref_review_summary. Không đổi tên cột.
# Bước 1: Mở notebook Fabric DEV đọc được bảng OLD ở trên.
# Bước 2: Dán cả file này vào một cell và chạy.
# Bước 3: Copy toàn bộ phần in.
# Đạt: có VERSION, HAS_COLUMN, và khi cột có thật thì SPARK_TYPE, ROW_COUNTS, SUM_CHECK = PASS.
# Không đạt: exception, HAS_COLUMN = false, hoặc SUM_CHECK = FAIL. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_legacy_ref_review_summary.txt
# Giới hạn: count và kiểu. Không mẫu, không nội dung review. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.
# Quyết định: cột có thật không, kiểu Spark, số null và số chuỗi rỗng sau trim.

FQ = "sgr_visitvn_prd_batch.lh_vv_gold.dbo.ai_enriched_poi"
quoted = ".".join(f"`{part}`" for part in FQ.split("."))
version = int(spark.sql(f"DESCRIBE HISTORY {quoted} LIMIT 1").first()["version"])
frame = spark.sql(f"SELECT * FROM {quoted} VERSION AS OF {version}")
print("## VERSION")
print(version)
present = "ref_review_summary" in frame.columns
print("\n## HAS_COLUMN")
print("true" if present else "false")
if not present:
    print("\n## STOP")
    raise SystemExit(0)

from pyspark.sql import functions as F

kind = dict(frame.dtypes)["ref_review_summary"]
column = F.col("ref_review_summary")
print("\n## SPARK_TYPE")
print(kind)
rows = frame.count()
nulls = frame.where(column.isNull()).count()
if kind == "string":
    blank = frame.where(column.isNotNull() & (F.trim(column) == F.lit(""))).count()
    nonempty = frame.where(column.isNotNull() & (F.trim(column) != F.lit(""))).count()
else:
    blank = 0
    nonempty = frame.where(column.isNotNull()).count()
print("\n## ROW_COUNTS")
print("metric\trows")
print(f"rows\t{rows}")
print(f"null\t{nulls}")
print(f"blank_trim\t{blank}")
print(f"nonempty\t{nonempty}")
print("\n## SUM_CHECK")
status = "PASS" if nulls + blank + nonempty == rows else "FAIL"
print(f"sum={nulls + blank + nonempty}\texpected={rows}\t{status}")
print("\n## STOP")
