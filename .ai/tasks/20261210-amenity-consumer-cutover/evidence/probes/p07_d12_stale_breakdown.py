# p07 (D-12, trước RUN 10.2): phân rã các dòng PLAN 10.2 sẽ xoá mềm / xoá cứng ở gld_* (dev).
# PLAN lgp-24aa39bf...: review.soft_delete_n 140225, media.soft_delete_n 42228, multi_lang.soft_delete_n 3, map.lost_n 3.
# Giả thuyết cần xác nhận: dòng lệch là khoá (review_id / media_id) chỉ có ở gold cũ dev, của POI mà prd thắng
# (lose_by_legacy_n 48725) -> đúng thiết kế D-12 "prd thắng, lệch thì xoá mềm". Không phải mất POI.
# Chỉ đọc, chỉ số đếm (không in id, tên). PySpark cell ở workspace sgr_visitvn_dev. Pins = pins của PLAN 10.2.
# Lưu output vào evidence/results/p07_d12_stale_breakdown.txt.
# Q1 review stale theo: review_id có trong poi_review dev / prd; poi_id mới thuộc prd / dev.
# Q2 media stale theo: poi_id mới thuộc prd / dev; media_id có trong poi_detail.poi_media_json của prd / dev (cùng poi).
# Q3 multi_lang stale và map lost: legacy/new id có trong poi_master dev / prd, theo lang.
from pyspark.sql import functions as F

PINS = {
    "prd": ("sgr_visitvn_prd_batch.lh_vv_gold.dbo", {"poi_master": 11090, "poi_detail": 9401, "poi_review": 69}),
    "dev": ("sgr_visitvn_dev.lh_vv_gold.dbo", {"poi_master": 1598, "poi_detail": 799, "poi_review": 145}),
}
GLD = "sgr_visitvn_dev.lh_vv_gold.dbo"
MEDIA_SCHEMA = "STRUCT<cover:STRUCT<media_id:STRING>,gallery:ARRAY<STRUCT<media_id:STRING>>>"


def src(env, t):
    db, pins = PINS[env]
    return spark.sql(f"SELECT * FROM {db}.{t} VERSION AS OF {pins[t]}")


def show(tag, df, n=50):
    print(f"## {tag}")
    print("\t".join(df.columns))
    for r in df.limit(n).collect():
        print("\t".join("" if v is None else str(v) for v in r))


def uuid_md5(a, b):
    h = F.md5(F.concat(a, b))
    return F.concat_ws("-", h.substr(1, 8), h.substr(9, 4), h.substr(13, 4), h.substr(17, 4), h.substr(21, 12))


def new_ids(env):
    pm = src(env, "poi_master")
    ok = F.col("source_id").isNotNull() & (F.trim("source_id") != "")
    nid = (F.when(ok & (F.col("ingestion_source") == "google"), uuid_md5(F.lit("google"), F.col("source_id")))
           .when(ok & (F.col("ingestion_source") == "partner_portal"), uuid_md5(F.col("source_id"), F.lit("partner"))))
    return pm.select(F.col("poi_id").alias("legacy_poi_id"), "lang", nid.alias("poi_id"))


ids = {e: new_ids(e) for e in PINS}
poi_in = {e: ids[e].select("poi_id").where("poi_id IS NOT NULL").distinct() for e in PINS}


def flag(df, key, other, name):
    return df.join(other.select(*key).distinct().withColumn(name, F.lit(1)), list(key), "left").fillna(0, [name])


def stale(fq, pk):
    return spark.table(fq).where("load_origin = 'LEGACY_INIT' AND deleted_at IS NULL")


# Q1 review
rv_src = {e: src(e, "poi_review").select("review_id").distinct() for e in PINS}
live_rv = stale(f"{GLD}.gld_srv_poi_review", ("review_id",)).select("review_id", "poi_id")
src_rv = rv_src["prd"].unionByName(rv_src["dev"]).distinct()
q1 = live_rv.join(src_rv, "review_id", "left_anti")
for e in ("prd", "dev"):
    q1 = flag(q1, ("review_id",), rv_src[e], f"rid_in_{e}")
    q1 = flag(q1, ("poi_id",), poi_in[e], f"poi_in_{e}")
show("Q1a review: target live LEGACY_INIT review_id absent from both pinned sources", q1.groupBy(
    "rid_in_prd", "rid_in_dev", "poi_in_prd", "poi_in_dev").count().orderBy(F.desc("count")))
# Q1b: review_id có ở nguồn nhưng sẽ vẫn stale (vd. POI thua/không map) - dùng lại logic theo poi.
q1b = live_rv.join(src_rv, "review_id", "left_semi")
for e in ("prd", "dev"):
    q1b = flag(q1b, ("review_id",), rv_src[e], f"rid_in_{e}")
    q1b = flag(q1b, ("poi_id",), poi_in[e], f"poi_in_{e}")
show("Q1b review: target live LEGACY_INIT review_id present in a source", q1b.groupBy(
    "rid_in_prd", "rid_in_dev", "poi_in_prd", "poi_in_dev").count().orderBy(F.desc("count")))


# Q2 media
def media_keys(env):
    det = src(env, "poi_detail").select("poi_id", F.from_json("poi_media_json", MEDIA_SCHEMA).alias("p"))
    m = ids[env].select("legacy_poi_id", F.col("poi_id").alias("_new")).distinct()
    det = det.join(m, det.poi_id == m.legacy_poi_id).select(F.col("_new").alias("poi_id"), "p")
    cover = det.select("poi_id", F.col("p.cover.media_id").alias("media_id"))
    gal = det.select("poi_id", F.explode_outer("p.gallery").alias("g")).select("poi_id", F.col("g.media_id").alias("media_id"))
    return cover.unionByName(gal).where("media_id IS NOT NULL").distinct()


mk = {e: media_keys(e) for e in PINS}
live_md = stale(f"{GLD}.gld_srv_poi_media_gallery", ("media_id", "poi_id")).select("media_id", "poi_id")
q2 = live_md
for e in ("prd", "dev"):
    q2 = flag(q2, ("media_id", "poi_id"), mk[e], f"key_in_{e}")
    q2 = flag(q2, ("poi_id",), poi_in[e], f"poi_in_{e}")
show("Q2 media: target live LEGACY_INIT rows by key/poi membership", q2.groupBy(
    "key_in_prd", "key_in_dev", "poi_in_prd", "poi_in_dev").count().orderBy(F.desc("count")))

# Q3 multi_lang + map
live_ml = stale(f"{GLD}.gld_srv_poi_multi_lang", ("poi_id", "lang")).select("poi_id", "lang")
ml_src = ids["prd"].select("poi_id", "lang").unionByName(ids["dev"].select("poi_id", "lang")).distinct()
q3 = live_ml.join(ml_src, ["poi_id", "lang"], "left_anti")
for e in ("prd", "dev"):
    q3 = flag(q3, ("poi_id",), poi_in[e], f"poi_in_{e}")
show("Q3a multi_lang: (poi_id, lang) absent from both poi_master", q3.groupBy("lang", "poi_in_prd", "poi_in_dev").count())
leg = {e: ids[e].select("legacy_poi_id", "lang").distinct() for e in PINS}
mp = spark.table(f"{GLD}.gld_poi_legacy_id_map").select("legacy_poi_id", "lang", "poi_id")
q3b = mp.join(leg["prd"].unionByName(leg["dev"]).distinct(), ["legacy_poi_id", "lang"], "left_anti")
for e in ("prd", "dev"):
    q3b = flag(q3b, ("legacy_poi_id",), leg[e], f"legacy_in_{e}")
    q3b = flag(q3b, ("poi_id",), poi_in[e], f"poi_in_{e}")
show("Q3b map: (legacy_poi_id, lang) absent from both poi_master", q3b.groupBy(
    "lang", "legacy_in_prd", "legacy_in_dev", "poi_in_prd", "poi_in_dev").count())
