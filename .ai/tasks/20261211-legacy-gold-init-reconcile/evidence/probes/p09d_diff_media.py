# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold. Chỉ đọc.
# Mục đích: so chi tiết poi_detail.poi_media_json (gold cũ, MỌI lang) với gld_init_srv_poi_media_gallery theo khoá
#   (poi_id, media_id): media chỉ có ở dòng lang khác vi (notebook chỉ đọc dòng vi), POI không có dòng vi, thiếu/thừa,
#   lệch blob_url / is_cover. display() chỉ để xem trên Fabric. Chỉ chép JSON số đếm in cuối cell vào
#   evidence/results/p09d_diff_media.json.
import json
from pyspark.sql import functions as F

SAMPLE = 20
G = "lh_vv_gold.dbo"
PINS = {"poi_detail": 799, "poi_master": 1598}
SCHEMA = "STRUCT<cover:STRUCT<media_id:STRING,blob_url:STRING>,gallery:ARRAY<STRUCT<media_id:STRING,blob_url:STRING>>>"


def old(t):
    return spark.sql(f"SELECT * FROM {G}.{t} VERSION AS OF {PINS[t]}")


def show(title, df, n=SAMPLE):
    print(f"\n### {title}")
    display(df.limit(n))


def dist(df, col):
    return {str(r[0]): int(r[1]) for r in df.groupBy(col).count().collect()}


MAP = spark.table(f"{G}.gld_init_poi_legacy_id_map").select("legacy_poi_id", "lang", "poi_id")
out = {"reasons": {
    "vi_only": "notebook chỉ đọc poi_detail của dòng vi (vi_key); media chỉ có ở dòng en/ko không được nạp",
    "no_vi": "POI không có dòng vi -> không có media",
    "dedup": "khoá (poi_id mới, media_id); cover và gallery trùng media_id -> 1 dòng, is_cover = true",
}}
det = old("poi_detail").select(F.col("poi_id").alias("legacy_poi_id"), F.from_json("poi_media_json", SCHEMA).alias("p"))
det = det.join(MAP, "legacy_poi_id", "inner")
cover = det.select("poi_id", "lang", "legacy_poi_id", F.col("p.cover.media_id").alias("media_id"),
                   F.col("p.cover.blob_url").alias("blob_url"), F.lit(True).alias("is_cover"))
gal = det.select("poi_id", "lang", "legacy_poi_id", F.explode_outer("p.gallery").alias("g")).select(
    "poi_id", "lang", "legacy_poi_id", F.col("g.media_id").alias("media_id"), F.col("g.blob_url").alias("blob_url"),
    F.lit(False).alias("is_cover"))
allm = cover.unionByName(gal).where("media_id IS NOT NULL")
per_key = allm.groupBy("poi_id", "media_id").agg(
    F.max((F.col("lang") == "vi").cast("int")).alias("on_vi"),
    F.collect_set("lang").alias("langs"),
    F.size(F.collect_set("blob_url")).alias("blob_variants"),
    F.max(F.when(F.col("lang") == "vi", F.col("is_cover").cast("int"))).alias("o_is_cover_vi"),
    F.max(F.when(F.col("lang") == "vi", F.col("blob_url"))).alias("o_blob_vi"))
new = spark.table(f"{G}.gld_init_srv_poi_media_gallery")
n = new.select("poi_id", "media_id", F.col("blob_url").alias("n_blob_url"), F.col("is_cover").cast("int").alias("n_is_cover"),
               F.lit(1).alias("_n"))
full = per_key.withColumn("_o", F.lit(1)).join(n, ["poi_id", "media_id"], "full_outer")
has_vi = MAP.groupBy("poi_id").agg(F.max((F.col("lang") == "vi").cast("int")).alias("poi_has_vi"))
full = full.join(has_vi, "poi_id", "left")
c = (F.when(F.col("_o").isNull(), "new_only")
      .when((F.col("on_vi") == 1) & F.col("_n").isNotNull(), "vi_and_new")
      .when((F.col("on_vi") == 1) & F.col("_n").isNull(), "vi_missing_in_new")
      .when(F.col("poi_has_vi") == 0, "lost_poi_without_vi_row")
      .otherwise("lost_only_on_non_vi_rows"))
full = full.withColumn("_case", c)
out["rows"] = {"old_media_rows_all_langs": allm.count(), "old_distinct_keys": per_key.count(), "new_rows": new.count(),
               "case": dist(full, "_case"),
               "poi_with_lost_media_n": full.where(F.col("_case").startswith("lost")).select("poi_id").distinct().count(),
               "key_blob_url_differs_across_langs_n": per_key.where("blob_variants > 1").count()}
both = full.where("_case = 'vi_and_new'")
out["columns"] = {
    "blob_url": dist(both.withColumn("_c", F.when(F.col("o_blob_vi").eqNullSafe(F.col("n_blob_url")), "same").otherwise("different")), "_c"),
    "is_cover": dist(both.withColumn("_c", F.when(F.col("o_is_cover_vi").eqNullSafe(F.col("n_is_cover")), "same").otherwise("different")), "_c"),
}
show("Media bị bỏ: chỉ có ở dòng lang khác vi", full.where("_case = 'lost_only_on_non_vi_rows'").select("poi_id", "media_id", "langs"))
show("Media bị bỏ: POI không có dòng vi", full.where("_case = 'lost_poi_without_vi_row'").select("poi_id", "media_id", "langs"))
show("Media ở dòng vi nhưng thiếu ở mới (kỳ vọng rỗng)", full.where("_case = 'vi_missing_in_new'").select("poi_id", "media_id"))
show("Media ở mới nhưng không có ở cũ (kỳ vọng rỗng)", full.where("_case = 'new_only'").select("poi_id", "media_id", "n_blob_url"))
show("Cùng media_id nhưng blob_url khác giữa các lang", per_key.where("blob_variants > 1").select("poi_id", "media_id", "langs", "blob_variants"))
# So số media mỗi POI giữa các lang: POI có bộ media khác nhau theo lang
sets = allm.groupBy("poi_id", "lang").agg(F.sort_array(F.collect_set("media_id")).alias("ids"))
out["rows"]["poi_media_set_differs_across_langs_n"] = (sets.groupBy("poi_id").agg(F.size(F.collect_set("ids")).alias("k"))
                                                       .where("k > 1").count())
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
