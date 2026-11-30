# Môi trường: Fabric DEV. Notebook đọc được lh_vv_silver. Chỉ đọc. Không ghi, MERGE, OPTIMIZE.
# Đọc: lh_vv_silver.dbo.slv_enr_poi_info_multi_lang và slv_poi_entity_non_enrich.
# Tham số: không có. Logic đúng mục 17 P-1 của architecture.md.
# Bước 1: Mở notebook Fabric DEV trên lh_vv_silver.
# Bước 2: Dán cả file này vào một cell và chạy.
# Bước 3: Copy toàn bộ phần in, kể cả khi SUM_CHECK = FAIL.
# Đạt: có ENTITY_DUP, CLASS, SUM_CHECK và ENTITY_DUP = 0, hai số SUM_CHECK bằng nhau.
# Không đạt: exception hoặc SUM_CHECK = FAIL. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_gold_ml_source_class.txt
# Giới hạn: chỉ nhãn lớp và count. Không tên, không review. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.
# Quyết định: số dòng P1 theo google, partner, null, nguồn khác, và dòng không có entity.

from pyspark.sql import functions as F
ml = spark.table("lh_vv_silver.dbo.slv_enr_poi_info_multi_lang").select("poi_id", "lang")
ent = spark.table("lh_vv_silver.dbo.slv_poi_entity_non_enrich").select("poi_id", "source_name")
dup = ent.groupBy("poi_id").count().where("count > 1").count()
j = ml.join(ent.withColumn("_hit", F.lit(1)), "poi_id", "left")
n = F.lower(F.trim("source_name"))
cls = (F.when(F.col("_hit").isNull(), "NO_ENTITY").when(n.isNull(), "NULL_SOURCE")
       .when(n == "google", "GOOGLE").when(n == "partner", "PARTNER").otherwise("OTHER"))
print("## ENTITY_DUP"); print(dup)
print("## CLASS")
rows = j.groupBy(cls.alias("c")).count().collect()
for r in rows:
    print(f"{r['c']}\t{r['count']}")
a, b = sum(r["count"] for r in rows), ml.count()
print("## SUM_CHECK"); print(a, b, "PASS" if a == b and dup == 0 else "FAIL")
print("## STOP")
