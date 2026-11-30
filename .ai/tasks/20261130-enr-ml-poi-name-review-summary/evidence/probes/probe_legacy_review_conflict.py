# Môi trường: Fabric DEV. Chỉ đọc. Không ghi. Không in nội dung review.
# Đọc: ai_enriched_poi VERSION AS OF 11726, lh_vv_gold.dbo.gld_poi_legacy_id_map, gld_srv_poi_multi_lang.
# Tham số: không có. Version 11726 là kết quả probe trước. Logic đúng mục 17 P-2.
# Bước 1: Mở notebook Fabric DEV đọc được cả gold hiện tại và gold cũ.
# Bước 2: Dán cả file này vào một cell và chạy.
# Bước 3: Copy toàn bộ phần in.
# Đạt: có AI_KEY, MAP_MISS, LANG_MISMATCH, GROUPS và STOP. Không có exception.
# Không đạt: exception. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_legacy_review_conflict.txt
# Giới hạn: chỉ count theo source_name. Không giá trị review. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.
# Quyết định: số nhóm trùng giá trị và số dòng legacy theo google hay partner.

from pyspark.sql import functions as F
ai = spark.sql("SELECT poi_id, lang, ref_review_summary AS v "
               "FROM `sgr_visitvn_prd_batch`.`lh_vv_gold`.`dbo`.`ai_enriched_poi` VERSION AS OF 11726")
mp = (spark.table("lh_vv_gold.dbo.gld_poi_legacy_id_map").where("poi_id_status = 'OK'")
      .select("legacy_poi_id", F.col("lang").alias("m_lang"), F.col("poi_id").alias("new_id"), "source_name"))
leg = (spark.table("lh_vv_gold.dbo.gld_srv_poi_multi_lang").where("load_origin = 'LEGACY_INIT'")
       .select(F.col("poi_id").alias("new_id"), F.col("lang").alias("m_lang")).withColumn("_leg", F.lit(1)))
print("## AI_KEY"); r = ai.agg(F.count("*").alias("n"), F.countDistinct("poi_id").alias("d")).first(); print(r["n"], r["d"])
j = ai.join(mp, ai.poi_id == mp.legacy_poi_id, "left")
print("## MAP_MISS"); print(j.where("legacy_poi_id IS NULL").count())
print("## LANG_MISMATCH"); print(j.where("legacy_poi_id IS NOT NULL AND NOT (lang <=> m_lang)").count())
hit = j.where("legacy_poi_id IS NOT NULL AND lang = m_lang")
fill = F.when(F.trim("v") != "", F.col("v"))
g = hit.groupBy("new_id", "m_lang", "source_name").agg(
    F.collect_set(F.coalesce("v", F.lit("\u0000"))).alias("d"), F.collect_set(fill).alias("f"),
    F.max(F.col("v").isNull().cast("int")).alias("has_null"),
    F.max(F.coalesce(F.trim("v") == "", F.lit(False)).cast("int")).alias("has_blank")).join(leg, ["new_id", "m_lang"], "left")
print("## GROUPS source\tis_legacy\tkeys\tany_conflict\tfilled_conflict\tempty_vs_filled\tnull_vs_blank\tfilled_one")
for r in g.groupBy("source_name", F.col("_leg").isNotNull().alias("is_legacy")).agg(
        F.count("*").alias("k"), F.sum((F.size("d") > 1).cast("int")).alias("a"),
        F.sum((F.size("f") > 1).cast("int")).alias("b"),
        F.sum(((F.size("f") >= 1) & (F.col("has_null") + F.col("has_blank") > 0)).cast("int")).alias("c"),
        F.sum(((F.size("f") == 0) & (F.col("has_null") == 1) & (F.col("has_blank") == 1)).cast("int")).alias("e"),
        F.sum((F.size("f") == 1).cast("int")).alias("o")).collect():
    print(*r, sep="\t")
print("## STOP")
