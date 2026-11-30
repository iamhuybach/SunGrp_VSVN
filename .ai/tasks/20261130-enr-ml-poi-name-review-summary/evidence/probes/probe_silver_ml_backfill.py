# Môi trường: Fabric DEV. Notebook đọc được lh_vv_silver và lh_vv_bronze. Chỉ đọc. Không ghi.
# Đọc: slv_enr_poi_info_multi_lang và brz_enrichment_result, event_type LANG.
# Tham số: không có. Logic đúng mục 17 P-3 của architecture.md.
# Bước 1: Mở notebook Fabric DEV đọc được cả hai lakehouse.
# Bước 2: Dán cả file này vào một cell và chạy.
# Bước 3: Copy toàn bộ phần in, kể cả khi có NO_EVENT, DUP_PAYLOAD hoặc NO_TUPLE.
# Đạt: có COLUMNS, ROWS, CLASS, SUM_CHECK = PASS, BRONZE_KEYS_NOT_IN_SILVER và STOP.
# Không đạt: exception hoặc SUM_CHECK = FAIL. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_silver_ml_backfill.txt
# Giới hạn: schema và count. Không giá trị tên hay review. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.
# Quyết định: số dòng silver khớp đúng bộ event, và số review_summary rỗng trên nhóm ONE.

from pyspark.sql import functions as F
S, B = "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang", "lh_vv_bronze.dbo.brz_enrichment_result"
t = spark.table(S)
print("## COLUMNS"); print([(f.name, f.dataType.simpleString(), f.nullable) for f in t.schema])
print("## ROWS"); n = t.count(); print(n, t.select("poi_id", "lang").distinct().count())
b = (spark.table(B).where(F.trim("event_type") == "LANG")
     .select("poi_id", "lang", F.col("version").cast("bigint").alias("v"),
             F.col("EventProcessedUtcTime").cast("timestamp").alias("ts"), F.col("event_id").cast("string").alias("eid"),
             F.from_json("data", "poi_name string, review_summary string",
                         {"allowUnquotedControlChars": "true", "allowSingleQuotes": "true"}).alias("d")))
s = t.select("poi_id", "lang", "_src_version", "_event_processed_at", "_event_id").alias("s")
b = b.alias("b")
j = s.join(b, F.expr("s.poi_id = b.poi_id AND s.lang <=> b.lang AND s._src_version <=> b.v "
                    "AND s._event_processed_at <=> b.ts AND s._event_id <=> b.eid"), "left")
g = j.groupBy("s.poi_id", "s.lang", "s._src_version", "s._event_processed_at", "s._event_id").agg(
    F.count("b.eid").alias("ev"), F.collect_set(F.struct("b.d.poi_name", "b.d.review_summary")).alias("p"),
    F.max("b.d.review_summary").alias("rs"))
k = (F.when(F.col("_src_version").isNull(), "NO_TUPLE").when(F.col("ev") == 0, "NO_EVENT")
     .when(F.size("p") > 1, "DUP_PAYLOAD").otherwise("ONE"))
print("## CLASS\trows\tblank_review")
total = 0
for r in g.groupBy(k.alias("k")).agg(F.count("*").alias("n"),
        F.sum(F.coalesce(F.col("rs") == "", F.lit(False)).cast("int")).alias("blank")).collect():
    total += r["n"]; print(r["k"], r["n"], r["blank"], sep="\t")
print("## SUM_CHECK"); print(total, n, "PASS" if total == n else "FAIL")
print("## BRONZE_KEYS_NOT_IN_SILVER")
print(b.select("poi_id", "lang").distinct().join(t.select("poi_id", "lang"), ["poi_id", "lang"], "left_anti").count())
print("## STOP")
