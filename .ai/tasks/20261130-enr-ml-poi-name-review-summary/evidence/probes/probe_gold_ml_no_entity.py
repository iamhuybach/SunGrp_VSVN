# Môi trường: Fabric DEV. Notebook đọc được lh_vv_silver, lh_vv_bronze và lh_vv_gold. Chỉ đọc. Không ghi.
# Mục tiêu: 3 dòng P-1 loại NO_ENTITY. In khóa và count, không in tên hay review.
# Tham số: không có. Khớp đúng điều kiện left join entity của probe_gold_ml_source_class.
# Bước 1: Mở notebook Fabric DEV đọc được ba lakehouse.
# Bước 2: Dán cả file này vào một cell và chạy.
# Bước 3: Copy toàn bộ phần in.
# Đạt: MISS_ROWS = 3, có ROWS và STOP. Mỗi dòng có poi_id, lang và các count.
# Không đạt: exception hoặc MISS_ROWS khác 3. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_gold_ml_no_entity.txt
# Giới hạn: tối đa 10 dòng khóa. Không tên, không review, không JSON. Không dữ liệu cá nhân, không secret.
# Quyết định: ba dòng là poi_id null, hay POI không có entity, và có phải ba dòng NO_TUPLE không.

from pyspark.sql import functions as F

ML = "lh_vv_silver.dbo.slv_enr_poi_info_multi_lang"
ENT = "lh_vv_silver.dbo.slv_poi_entity_non_enrich"
DEST = "lh_vv_silver.dbo.slv_enr_poi_destination"
GOLD = "lh_vv_gold.dbo.gld_srv_poi_multi_lang"
BRONZE = "lh_vv_bronze.dbo.brz_enrichment_result"

ml = spark.table(ML).select("poi_id", "lang", "_src_version")
ent = spark.table(ENT).select("poi_id").dropDuplicates(["poi_id"]).withColumn("_hit", F.lit(1))
miss = ml.join(ent, "poi_id", "left").where(F.col("_hit").isNull())
print("## MISS_ROWS")
print(miss.count())
keys = miss.select(
    F.col("poi_id").cast("string").alias("poi_id"),
    F.col("lang").cast("string").alias("lang"),
    F.col("poi_id").isNull().alias("poi_id_null"),
    F.col("_src_version").isNull().alias("tuple_null"),
)
dest = (spark.table(DEST).groupBy(F.col("poi_id").cast("string").alias("poi_id"))
        .agg(F.count(F.lit(1)).alias("dest_n")))
gold = (spark.table(GOLD).groupBy(F.col("poi_id").cast("string").alias("poi_id"),
                                  F.col("lang").cast("string").alias("lang"))
        .agg(F.count(F.lit(1)).alias("gold_n"),
             F.concat_ws(",", F.array_sort(F.collect_set(
                 F.coalesce(F.col("load_origin").cast("string"), F.lit("NULL_ORIGIN"))))).alias("gold_origins")))
bronze = spark.table(BRONZE).where(F.trim(F.col("event_type").cast("string")) == F.lit("LANG"))
source_name = "source" if "source" in bronze.columns else None
source_expr = (F.coalesce(F.col(source_name).cast("string"), F.lit("NULL_SOURCE"))
               if source_name else F.lit("NO_SOURCE_COLUMN"))
br = (bronze.groupBy(F.col("poi_id").cast("string").alias("poi_id"))
      .agg(F.count(F.lit(1)).alias("bronze_lang_n"),
           F.concat_ws(",", F.array_sort(F.collect_set(source_expr))).alias("bronze_sources")))
out = (keys.join(dest, "poi_id", "left")
           .join(gold, ["poi_id", "lang"], "left")
           .join(br, "poi_id", "left")
           .orderBy("poi_id", "lang"))
rows = out.limit(10).collect()
print("## ROWS")
print("poi_id\tlang\tpoi_id_null\ttuple_null\tdest_n\tgold_n\tgold_origins\tbronze_lang_n\tbronze_sources")
for row in rows:
    values = row.asDict()
    ordered = ["poi_id", "lang", "poi_id_null", "tuple_null", "dest_n", "gold_n",
               "gold_origins", "bronze_lang_n", "bronze_sources"]
    print("\t".join("" if values[name] is None else str(values[name]) for name in ordered))
print("## STOP")
