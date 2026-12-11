# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold. Chỉ đọc.
# Mục đích: so chi tiết gold cũ (poi_review, poi_rating) với gld_init_srv_poi_review theo review_id: thiếu/thừa,
#   review_id trùng, và từng cột theo case. review_text / author_name / title chỉ so bằng nhau, KHÔNG hiển thị.
#   display() chỉ để xem trên Fabric. Chỉ chép JSON số đếm in cuối cell vào evidence/results/p09c_diff_review.json.
import json
from pyspark.sql import functions as F
from pyspark.sql.window import Window

SAMPLE = 20
G = "lh_vv_gold.dbo"
PINS = {"poi_review": 145, "poi_rating": 134}


def old(t):
    return spark.sql(f"SELECT * FROM {G}.{t} VERSION AS OF {PINS[t]}")


def show(title, df, n=SAMPLE):
    print(f"\n### {title}")
    display(df.limit(n))


def case(o, n, kind="str"):
    if kind == "num":
        oc, nc = F.col(o).cast("decimal(20,4)"), F.col(n).cast("decimal(20,4)")
    else:
        oc, nc = F.col(o).cast("string"), F.col(n).cast("string")
    return (F.when(oc.isNull() & nc.isNull(), "both_null").when(oc.eqNullSafe(nc), "same")
             .when(oc.isNull(), "old_null_new_value").when(nc.isNull(), "old_value_new_null").otherwise("different"))


def dist(df, col):
    return {str(r[0]): int(r[1]) for r in df.groupBy(col).count().collect()}


MAP = spark.table(f"{G}.gld_init_poi_legacy_id_map").select("legacy_poi_id", "poi_id", "source_name")
rv = old("poi_review").withColumnRenamed("poi_id", "legacy_poi_id")
rt = old("poi_rating").select(F.col("poi_id").alias("legacy_poi_id"), F.col("overall").alias("o_rating_overall"),
                              F.col("total_reviews").alias("o_rating_count"))
new = spark.table(f"{G}.gld_init_srv_poi_review")
out = {"reasons": {
    "key": "khoá review_id; poi_id = poi_id mới của poi_id cũ trong map; review của poi_id cũ không có trong map -> bỏ",
    "rating_join": "rating_overall / rating_count lấy từ poi_rating của poi_id cũ; poi_rating nhiều dòng / POI làm 1 review_id ra nhiều dòng -> giữ dòng rating_count, rating_overall lớn nhất (picked_n)",
    "source_name": "coalesce(poi_review.source, source_name của map)",
    "review_date": "cast string",
}}

rt_dup = rt.groupBy("legacy_poi_id").count().where("count > 1")
out["rows"] = {
    "old_rows": rv.count(), "old_review_id_n": rv.select("review_id").distinct().count(),
    "old_review_id_dup_n": rv.groupBy("review_id").count().where("count > 1").count(),
    "old_unmapped_rows": rv.join(MAP, "legacy_poi_id", "left_anti").count(),
    "new_rows": new.count(),
    "poi_rating_multi_row_poi_n": rt_dup.count(),
    "reviews_of_multi_rating_poi_n": rv.join(rt_dup, "legacy_poi_id", "left_semi").count(),
}
show("POI cũ có nhiều dòng poi_rating (nguồn của picked_n)",
     rt.join(rt_dup.select("legacy_poi_id"), "legacy_poi_id").orderBy("legacy_poi_id"), SAMPLE * 2)

# Dòng cũ đại diện: rating lớn nhất như notebook
o = (rv.join(MAP, "legacy_poi_id", "left").join(rt, "legacy_poi_id", "left")
     .withColumn("_rk", F.row_number().over(Window.partitionBy("review_id").orderBy(
         F.col("o_rating_count").cast("bigint").desc_nulls_last(), F.col("o_rating_overall").cast("decimal(4,2)").desc_nulls_last())))
     .where("_rk = 1").drop("_rk"))
o = o.select("review_id", "legacy_poi_id", F.col("poi_id").alias("o_poi_id"), "o_rating_overall", "o_rating_count",
             F.col("title").alias("o_title"), F.col("review_text").alias("o_review_text"), F.col("rating").alias("o_rating"),
             F.col("review_date").cast("string").alias("o_review_date"), F.col("reviewer_name").alias("o_author_name"),
             F.coalesce(F.col("source"), F.col("source_name")).alias("o_source_name"))
n = new.select("review_id", *[F.col(c).alias(f"n_{c}") for c in new.columns if c != "review_id"])
full = o.withColumn("_o", F.lit(1)).join(n.withColumn("_n", F.lit(1)), "review_id", "full_outer")
out["keys"] = {"old_only": full.where("_n IS NULL").count(), "new_only": full.where("_o IS NULL").count(),
               "old_only_unmapped": full.where("_n IS NULL AND o_poi_id IS NULL").count()}
show("review_id có ở cũ, thiếu ở mới", full.where("_n IS NULL").select("review_id", "legacy_poi_id", "o_poi_id"))
show("review_id có ở mới, không có ở cũ", full.where("_o IS NULL").select("review_id", "n_poi_id"))

both = full.where("_o = 1 AND _n = 1")
PAIRS = [("poi_id", "o_poi_id", "n_poi_id", "str", True), ("rating", "o_rating", "n_rating", "num", True),
         ("rating_overall", "o_rating_overall", "n_rating_overall", "num", True),
         ("rating_count", "o_rating_count", "n_rating_count", "num", True),
         ("review_date", "o_review_date", "n_review_date", "str", True),
         ("source_name", "o_source_name", "n_source_name", "str", True),
         ("title", "o_title", "n_title", "str", False), ("review_text", "o_review_text", "n_review_text", "str", False),
         ("author_name", "o_author_name", "n_author_name", "str", False)]
out["columns"] = {}
for name, oc, nc, kind, visible in PAIRS:
    d = both.withColumn("_case", case(oc, nc, kind))
    out["columns"][name] = dist(d, "_case")
    bad = d.where(~F.col("_case").isin("same", "both_null"))
    if bad.limit(1).count():
        show(f"{name}: dòng khác", bad.select("review_id", "legacy_poi_id", "_case", *([oc, nc] if visible else [])))

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
