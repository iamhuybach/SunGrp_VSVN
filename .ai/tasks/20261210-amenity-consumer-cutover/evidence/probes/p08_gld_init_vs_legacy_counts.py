# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold. Chỉ đọc.
# Mục đích: giải thích vì sao gld_init_srv_poi_* ít dòng hơn gold cũ (poi_master, poi_enrichment_display,
#   poi_review, poi_detail). Tách chênh lệch theo từng quy tắc của NB_SETUP_LEGACY_GOLD_POI (p_scope = gld_init):
#   (1) gold cũ 1 dòng / poi_id cũ / lang, model mới 1 poi_id cho mọi lang (gộp theo source_name + source_id);
#   (2) dòng thiếu bằng chứng (ingestion_source ngoài google/partner_portal hoặc source_id trống) bị loại;
#   (3) multi_lang/review: dòng có poi_id cũ không có trong poi_master (mồ côi) hoặc thiếu lang bị loại;
#   (4) amenity/media chỉ lấy poi_detail của dòng lang = 'vi' (vi_key), amenity cần business_sector và khớp từ điển;
#   (5) pin: gld_init chạy ở version cố định, gold cũ có thể đã có dữ liệu mới hơn.
# Kết quả: dán output JSON vào evidence/results/p08_gld_init_vs_legacy_counts.json. Chỉ số đếm, không có dữ liệu.
import json
from pyspark.sql import functions as F

OLD = "lh_vv_gold.dbo"
INIT = "lh_vv_gold.dbo.gld_init_srv_poi"
# Pin của RUN 10.1 gld_init (gil-03fc1988…), decision.md 2026-12-11.
PINS = {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145}


def src(t):
    return spark.sql(f"SELECT * FROM {OLD}.{t} VERSION AS OF {PINS[t]}")


def latest(t):
    v = spark.sql(f"DESCRIBE HISTORY {OLD}.{t} LIMIT 1").first()["version"]
    return {"pin": PINS[t], "latest_version": int(v), "pin_n": src(t).count(), "latest_n": spark.table(f"{OLD}.{t}").count()}


def init_counts(t, key):
    df = spark.table(f"{INIT}_{t}")
    r = df.agg(F.count("*").alias("n"), F.count_if(F.col("deleted_at").isNull()).alias("live_n"),
               F.countDistinct(*key).alias("key_n")).first()
    return r.asDict()


out = {"versions": {t: latest(t) for t in PINS}}

# ---- (1)(2) poi_master -> info: 1 dòng / poi_id mới.
pm = src("poi_master").withColumn(
    "_sn", F.when(F.col("ingestion_source") == "google", "google")
             .when(F.col("ingestion_source") == "partner_portal", "partner"))
ok = F.col("_sn").isNotNull() & F.col("source_id").isNotNull() & (F.trim("source_id") != "")
pm = pm.withColumn("_ok", ok).withColumn("_new", F.when(ok, F.concat_ws("\u001f", "_sn", "source_id")))
r = pm.agg(
    F.count("*").alias("master_rows"),
    F.countDistinct("poi_id").alias("legacy_poi_id_n"),
    F.count_if(F.col("_sn").isNull()).alias("source_not_google_partner_n"),
    F.count_if(F.col("_sn").isNotNull() & ~ok).alias("source_id_blank_n"),
    F.count_if(ok).alias("ok_rows"),
    F.countDistinct("_new").alias("new_poi_id_n"),
).first().asDict()
r["lang_rows"] = {x["lang"]: x["count"] for x in pm.groupBy("lang").count().collect()}
r["rows_merged_into_same_poi_n"] = r["ok_rows"] - r["new_poi_id_n"]
r["langs_per_new_poi"] = {str(x["k"]): x["count"] for x in
                          pm.where("_ok").groupBy("_new").agg(F.countDistinct("lang").alias("k"))
                            .groupBy("k").count().collect()}
r["gld_init_info"] = init_counts("info", ["poi_id"])
r["expected_info_n"] = r["new_poi_id_n"]
out["info"] = r

# ---- (3) poi_enrichment_display -> multi_lang: 1 dòng / (poi_id mới, lang).
mp = pm.where("_ok").select(F.col("poi_id").alias("_lp"), "_new", F.col("lang").alias("_m_lang"))
disp = src("poi_enrichment_display")
j = disp.join(mp, disp["poi_id"] == mp["_lp"], "left")
m = j.agg(
    F.count("*").alias("display_rows"),
    F.count_if(F.col("_lp").isNull()).alias("orphan_or_missing_evidence_n"),
    F.count_if(F.col("lang").isNull()).alias("null_lang_n"),
).first().asDict()
picked = j.where(F.col("_lp").isNotNull() & F.col("lang").isNotNull())
m["picked_rows"] = picked.count()
m["new_poi_lang_n"] = picked.select("_new", "_m_lang").distinct().count()
m["rows_merged_into_same_key_n"] = m["picked_rows"] - m["new_poi_lang_n"]
m["gld_init_multi_lang"] = init_counts("multi_lang", ["poi_id", "lang"])
out["multi_lang"] = m

# ---- review: 1 dòng / review_id, chỉ review của poi_id cũ có trong map.
rv = src("poi_review")
rj = rv.join(mp, rv["poi_id"] == mp["_lp"], "left")
v = rj.agg(
    F.count("*").alias("review_rows"),
    F.countDistinct("review_id").alias("review_id_n"),
    F.count_if(F.col("_lp").isNull()).alias("unmapped_rows"),
).first().asDict()
v["mapped_review_id_n"] = rj.where(F.col("_lp").isNotNull()).select("review_id").distinct().count()
v["gld_init_review"] = init_counts("review", ["review_id"])
out["review"] = v

# ---- (4) poi_detail -> amenity / media: chỉ chi tiết của dòng vi (vi_key = 1 poi_id cũ vi / poi_id mới).
det = src("poi_detail").select(F.col("poi_id").alias("_dp"), "amenities_json", "poi_media_json")
dj = det.join(pm.select(F.col("poi_id").alias("_dp"), "lang", "_ok", "_new", "business_sector"), "_dp", "left")
has_am = F.col("amenities_json").isNotNull() & (F.trim("amenities_json") != "")
d = dj.agg(
    F.count("*").alias("detail_rows"),
    F.count_if(has_am).alias("with_amenities_n"),
    F.count_if(has_am & (F.col("lang") != "vi")).alias("amenities_on_non_vi_row_n"),
    F.count_if(has_am & F.col("_dp").isNotNull() & F.col("lang").isNull()).alias("amenities_orphan_n"),
    F.count_if(has_am & (F.col("lang") == "vi") & ~F.col("_ok")).alias("amenities_vi_missing_evidence_n"),
    F.count_if(has_am & (F.col("lang") == "vi") & F.col("_ok")
               & (F.col("business_sector").isNull() | (F.trim("business_sector") == ""))).alias("amenities_vi_no_sector_n"),
).first().asDict()
d["amenity_candidate_poi_n"] = (dj.where(has_am & (F.col("lang") == "vi") & F.col("_ok")
                                         & F.col("business_sector").isNotNull() & (F.trim("business_sector") != ""))
                                  .select("_new").distinct().count())
am = spark.table(f"{INIT}_amenity")
d["gld_init_amenity"] = init_counts("amenity", ["poi_id", "enum_group_code", "enum_code", "lang"]
                                    if "enum_code" in am.columns else ["poi_id", "amenity_group", "amenity", "lang"])
d["gld_init_amenity"]["poi_n"] = am.select("poi_id").distinct().count()
d["amenity_poi_without_dictionary_match_n"] = d["amenity_candidate_poi_n"] - d["gld_init_amenity"]["poi_n"]
d["gld_init_media"] = init_counts("media_gallery", ["poi_id", "media_id"])
out["detail"] = d

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
