# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold. Chỉ đọc.
# Mục đích: so chi tiết gold cũ (poi_master, poi_detail, poi_rating, poi_review) với gld_init_srv_poi_info, theo từng
#   cột: số dòng mỗi case (same / different / old_null_new_value / old_value_new_null / both_null) và lý do theo quy tắc
#   của NB_SETUP_LEGACY_GOLD_POI. display() chỉ để xem trên Fabric (mẫu tối đa SAMPLE dòng, chỉ mã/định danh, không
#   phone/email). Chỉ chép JSON số đếm in cuối cell vào evidence/results/p09a_diff_info.json.
# Lưu ý: chạy TRƯỚC RUN 7.1 thì gld_init_srv_poi_info là dữ liệu RUN 10.1 sau d13py (business_category = mã).
import json
from pyspark.sql import functions as F
from pyspark.sql.window import Window

SAMPLE = 20
G = "lh_vv_gold.dbo"
PINS = {"poi_master": 1598, "poi_detail": 799, "poi_review": 145, "poi_rating": 134}  # pin RUN 10.1 / PLAN 7.1


def old(t):
    return spark.sql(f"SELECT * FROM {G}.{t} VERSION AS OF {PINS[t]}")


def show(title, df, n=SAMPLE):
    print(f"\n### {title}")
    display(df.limit(n))


def case(o, n, kind="str"):
    if kind == "num":
        oc, nc = F.col(o).cast("decimal(20,4)"), F.col(n).cast("decimal(20,4)")
    elif kind == "ci":
        oc, nc = F.lower(F.trim(F.col(o).cast("string"))), F.lower(F.trim(F.col(n).cast("string")))
    else:
        oc, nc = F.col(o).cast("string"), F.col(n).cast("string")
    return (F.when(oc.isNull() & nc.isNull(), "both_null").when(oc.eqNullSafe(nc), "same")
             .when(oc.isNull(), "old_null_new_value").when(nc.isNull(), "old_value_new_null").otherwise("different"))


def dist(df, col):
    return {str(r[0]): int(r[1]) for r in df.groupBy(col).count().collect()}


MAP = spark.table(f"{G}.gld_init_poi_legacy_id_map").select("legacy_poi_id", "poi_id", "source_name")
pm = old("poi_master").withColumnRenamed("poi_id", "legacy_poi_id")
lm = pm.join(MAP, "legacy_poi_id", "left")
new = spark.table(f"{G}.gld_init_srv_poi_info")
out = {"reasons": {
    "rows": "gold cũ 1 dòng / poi_id cũ / lang; mới 1 dòng / poi_id mới (md5 source_name + source_id), chọn dòng vi",
    "cross_lang": "các lang của cùng POI có giá trị khác nhau: mới lấy giá trị dòng vi",
    "business_sector": "mới = lower(trim(cũ)); rỗng -> NULL",
    "business_category": "mới = mã loại: khớp nhãn en/vi trong từ điển cùng ngành -> enum_code; không khớp -> mã ngành; ngành rỗng -> NULL",
    "is_active": "mới luôn true (POI cũ is_active = false vẫn nạp, đếm old_inactive_n)",
    "rating": "rating_overall chỉ giữ cho google; rating_count = poi_rating.total_reviews (google); review_count = số review google",
    "is_recommended": "mới = true khi source_name = partner (không lấy cờ cũ)",
    "detail": "địa chỉ/liên hệ lấy từ poi_detail của dòng vi",
}}

# 1. Số dòng
per_new = lm.groupBy("poi_id").agg(F.countDistinct("lang").alias("langs"), F.count("*").alias("rows"),
                                   F.max((F.col("lang") == "vi").cast("int")).alias("has_vi"))
keys = new.select("poi_id").withColumn("_in_new", F.lit(1))
cov = per_new.join(keys, "poi_id", "full_outer")
out["rows"] = {
    "legacy_rows": pm.count(), "legacy_unmapped_rows": lm.where("poi_id IS NULL").count(),
    "new_poi_from_legacy_n": per_new.where("poi_id IS NOT NULL").count(), "gld_init_info_n": new.count(),
    "legacy_rows_per_new_poi": dist(per_new, "rows"), "no_vi_poi_n": per_new.where("has_vi = 0").count(),
    "legacy_poi_missing_in_new_n": cov.where("_in_new IS NULL").count(),
    "new_poi_without_legacy_n": cov.where("langs IS NULL").count(),
}
show("POI có ở gold cũ nhưng thiếu ở gld_init (kỳ vọng rỗng)", cov.where("_in_new IS NULL").select("poi_id", "langs", "rows"))
show("POI không có dòng vi (lấy dòng lang khác)", per_new.where("has_vi = 0"))

# 2. Khác nhau giữa các lang của cùng POI
CMP = ["poi_name", "business_sector", "business_category", "subcategory_tags", "operating_status", "is_verified",
       "is_bookable", "is_active", "rating_overall", "rating_count", "destination_ids"]
agg = lm.groupBy("poi_id").agg(*[F.size(F.collect_set(F.coalesce(F.col(c).cast("string"), F.lit("<NULL>")))).alias(c)
                                 for c in CMP])
out["cross_lang_diff_poi_n"] = {c: agg.where(F.col(c) > 1).count() for c in CMP}
for c in ("business_sector", "business_category", "is_active"):
    ids = agg.where(F.col(c) > 1).select("poi_id").limit(SAMPLE)
    show(f"POI có {c} khác nhau giữa các lang", lm.join(ids, "poi_id").select("poi_id", "legacy_poi_id", "lang", c)
         .orderBy("poi_id", "lang"), SAMPLE * 3)

# 3. Dòng được chọn (vi trước) so với dòng mới
w = Window.partitionBy("poi_id").orderBy((F.col("lang") == "vi").cast("int").desc(), "lang")
ch = lm.where("poi_id IS NOT NULL").withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")
inactive_any = lm.groupBy("poi_id").agg(F.max((F.col("is_active") == F.lit(False)).cast("int")).alias("_any_inactive"))
det = old("poi_detail").select(
    F.col("poi_id").alias("legacy_poi_id"),
    F.get_json_object("poi_address_json", "$.full_address").alias("d_full_address"),
    F.get_json_object("poi_address_json", "$.address_line1").alias("d_street"),
    F.get_json_object("poi_address_json", "$.ward").alias("d_ward"),
    F.get_json_object("poi_address_json", "$.city").alias("d_city"),
    F.get_json_object("poi_address_json", "$.lat").cast("double").alias("d_lat"),
    F.get_json_object("poi_address_json", "$.lng").cast("double").alias("d_lng"),
    F.get_json_object("poi_contact_json", "$.phone").alias("d_phone"),
    F.get_json_object("poi_contact_json", "$.email").alias("d_email"),
    F.get_json_object("poi_contact_json", "$.website_url").alias("d_website_url"))
rt = old("poi_rating").select(F.col("poi_id").alias("legacy_poi_id"), F.col("overall").alias("r_overall"),
                              F.col("total_reviews").alias("r_total"))
rc = (old("poi_review").select(F.col("poi_id").alias("legacy_poi_id")).join(MAP, "legacy_poi_id")
      .groupBy("poi_id").agg(F.count("*").alias("r_review_n")))
o = ch.select("poi_id", "legacy_poi_id", "source_name", *[F.col(c).alias(f"o_{c}") for c in pm.columns if c != "legacy_poi_id"])
o = o.join(det, "legacy_poi_id", "left").join(rt, "legacy_poi_id", "left").join(rc, "poi_id", "left").join(inactive_any, "poi_id", "left")
n = new.select(*[F.col(c).alias(f"n_{c}") if c != "poi_id" else F.col(c) for c in new.columns])
j = o.join(n, "poi_id", "inner")

PAIRS = [  # (tên, cột cũ, cột mới, kiểu so, hiển thị giá trị?)
    ("poi_name", "o_poi_name", "n_poi_name", "str", True),
    ("business_sector_raw", "o_business_sector", "n_business_sector", "str", True),
    ("business_sector_norm", "o_business_sector", "n_business_sector", "ci", True),
    ("subcategory_tags", "o_subcategory_tags", "n_subcategory_tags", "str", True),
    ("operating_status", "o_operating_status", "n_operating_status", "str", True),
    ("is_verified", "o_is_verified", "n_is_verified", "str", True),
    ("is_bookable", "o_is_bookable", "n_is_bookable", "str", True),
    ("is_active", "o_is_active", "n_is_active", "str", True),
    ("is_recommended", "o_is_recommended", "n_is_recommended", "str", True),
    ("rating_overall_vs_master", "o_rating_overall", "n_rating_overall", "num", True),
    ("rating_count_vs_master", "o_rating_count", "n_rating_count", "num", True),
    ("rating_count_vs_poi_rating", "r_total", "n_rating_count", "num", True),
    ("review_count_vs_poi_review", "r_review_n", "n_review_count", "num", True),
    ("destination_name", "o_destination_names", "n_destination_name", "str", True),
    ("destination_id", "o_destination_ids", "n_destination_id", "str", True),
    ("district", "o_district", "n_district", "str", True),
    ("full_address", "d_full_address", "n_full_address", "str", True),
    ("street", "d_street", "n_street", "str", True),
    ("ward", "d_ward", "n_ward", "str", True),
    ("city", "d_city", "n_city", "str", True),
    ("lat", "d_lat", "n_lat", "num", True),
    ("lng", "d_lng", "n_lng", "num", True),
    ("website_url", "d_website_url", "n_website_url", "str", True),
    ("phone", "d_phone", "n_phone", "str", False),
    ("email", "d_email", "n_email", "str", False),
]
out["columns"] = {}
for name, oc, nc, kind, visible in PAIRS:
    if oc not in j.columns or nc not in j.columns:
        out["columns"][name] = "cột không có"
        continue
    d = j.withColumn("_case", case(oc, nc, kind))
    out["columns"][name] = dist(d, "_case")
    bad = d.where(~F.col("_case").isin("same", "both_null"))
    if bad.limit(1).count():
        cols = ["poi_id", "source_name", "_case"] + ([oc, nc] if visible else [])
        show(f"{name}: dòng khác (case + giá trị cũ/mới)", bad.select(*cols))
# Theo nguồn cho rating: kỳ vọng non-google -> NULL
out["rating_overall_by_source"] = {f"{r['source_name']}|{r['_c']}": int(r["count"]) for r in
                                   j.withColumn("_c", case("o_rating_overall", "n_rating_overall", "num"))
                                    .groupBy("source_name", "_c").count().collect()}
# old inactive
out["old_inactive"] = {"chosen_row_inactive_n": j.where("o_is_active = false").count(),
                       "any_lang_inactive_n": j.where("_any_inactive = 1").count(),
                       "new_inactive_n": j.where("n_is_active = false").count()}
show("POI cũ is_active = false (mới true)", j.where("_any_inactive = 1").select("poi_id", "legacy_poi_id", "o_is_active", "n_is_active", "o_operating_status"))

# 4. business_category: nhãn cũ -> mã mới
sec = F.lower(F.trim("o_business_sector"))
cat = (j.withColumn("_case", F.when(F.col("n_business_category").isNull(), "NULL_sector_blank")
                     .when(F.col("n_business_category") == sec, "FALLBACK_to_sector_code")
                     .otherwise("MATCHED_dictionary_code")))
out["business_category_case"] = dist(cat, "_case")
show("business_category: nhóm (ngành cũ, loại cũ, mã mới, case) nhiều dòng nhất",
     cat.groupBy("o_business_sector", "o_business_category", "n_business_category", "_case").count()
        .orderBy(F.desc("count")), 50)
show("business_category FALLBACK: nhãn cũ không khớp từ điển", cat.where("_case = 'FALLBACK_to_sector_code'")
     .groupBy("o_business_sector", "o_business_category").count().orderBy(F.desc("count")), 50)

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
