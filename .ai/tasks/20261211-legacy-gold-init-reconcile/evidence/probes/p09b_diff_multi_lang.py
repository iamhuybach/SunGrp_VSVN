# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold. Chỉ đọc.
# Mục đích: so chi tiết gold cũ (poi_enrichment_display, poi_master, ai_enriched_poi) với gld_init_srv_poi_multi_lang:
#   dòng mồ côi / thiếu / thừa theo khoá (poi_id, lang), từng cột theo case, và dòng ai_enriched_poi không đặt được.
#   display() chỉ để xem trên Fabric. Chỉ chép JSON số đếm in cuối cell vào evidence/results/p09b_diff_multi_lang.json.
# Lưu ý: trước RUN 7.1, business_sector_label / business_category_label còn NULL (d13py chỉ thêm cột).
import json
from pyspark.sql import functions as F

SAMPLE = 20
G = "lh_vv_gold.dbo"
PINS = {"poi_master": 1598, "poi_enrichment_display": 837, "ai_enriched_poi": 2709, "poi_detail": 799, "poi_review": 145}


def old(t):
    return spark.sql(f"SELECT * FROM {G}.{t} VERSION AS OF {PINS[t]}")


def show(title, df, n=SAMPLE):
    print(f"\n### {title}")
    display(df.limit(n))


def case(o, n):
    oc, nc = F.col(o).cast("string"), F.col(n).cast("string")
    return (F.when(oc.isNull() & nc.isNull(), "both_null").when(oc.eqNullSafe(nc), "same")
             .when(oc.isNull(), "old_null_new_value").when(nc.isNull(), "old_value_new_null").otherwise("different"))


def dist(df, col):
    return {str(r[0]): int(r[1]) for r in df.groupBy(col).count().collect()}


MAP = spark.table(f"{G}.gld_init_poi_legacy_id_map").select("legacy_poi_id", F.col("lang").alias("m_lang"), "poi_id")
disp = old("poi_enrichment_display").withColumnRenamed("poi_id", "legacy_poi_id")
new = spark.table(f"{G}.gld_init_srv_poi_multi_lang")
out = {"reasons": {
    "orphan": "poi_id cũ của display không có trong poi_master (không dựng được poi_id mới) -> bỏ",
    "key": "khoá mới (poi_id mới, lang của dòng poi_master); mỗi poi_id cũ đã là 1 lang nên không gộp",
    "poi_name": "lấy từ poi_master của cùng poi_id cũ",
    "story/local_tips/review_summary": "từ ai_enriched_poi cùng (poi_id cũ, lang); review_summary rỗng -> NULL",
    "unplaced": "dòng ai_enriched_poi có (poi_id mới, lang) không có dòng display -> không có chỗ ghi",
    "labels": "business_sector_label / business_category_label ghi ở RUN 7.1 (D-13)",
}}

j = disp.join(MAP, "legacy_poi_id", "left")
orphan = j.where("poi_id IS NULL")
pm_ids = old("poi_master").select(F.col("poi_id").alias("legacy_poi_id")).withColumn("_in_master", F.lit(1))
det_ids = old("poi_detail").select(F.col("poi_id").alias("legacy_poi_id")).withColumn("_in_detail", F.lit(1))
rv_ids = old("poi_review").select(F.col("poi_id").alias("legacy_poi_id")).distinct().withColumn("_in_review", F.lit(1))
ai_ids = old("ai_enriched_poi").select(F.col("poi_id").alias("legacy_poi_id")).distinct().withColumn("_in_ai", F.lit(1))
orph = (orphan.select("legacy_poi_id", "lang").join(pm_ids, "legacy_poi_id", "left").join(det_ids, "legacy_poi_id", "left")
        .join(rv_ids, "legacy_poi_id", "left").join(ai_ids, "legacy_poi_id", "left"))
out["rows"] = {
    "display_rows": disp.count(), "orphan_n": orphan.count(),
    "orphan_by_lang": dist(orphan, "lang"),
    "orphan_also_in_detail_n": orph.where("_in_detail = 1").count(),
    "orphan_also_in_review_n": orph.where("_in_review = 1").count(),
    "orphan_also_in_ai_n": orph.where("_in_ai = 1").count(),
    "lang_mismatch_n": j.where("poi_id IS NOT NULL AND NOT (lang <=> m_lang)").count(),
    "null_lang_n": disp.where("lang IS NULL").count(),
}
try:  # poi_id cũ mồ côi có ở prd không (cần quyền đọc workspace prd; lỗi thì bỏ qua)
    prd = (spark.sql("SELECT poi_id AS legacy_poi_id FROM sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master")
           .withColumn("_in_prd", F.lit(1)))
    out["rows"]["orphan_in_prd_master_n"] = orph.join(prd, "legacy_poi_id", "left").where("_in_prd = 1").count()
except Exception as exc:  # noqa: BLE001
    out["rows"]["orphan_in_prd_master_n"] = f"không đọc được prd: {type(exc).__name__}"
show("Dòng display mồ côi (poi_id cũ không có trong poi_master) và nơi khác còn poi_id đó", orph)

# [SỬA 12/12] display có cột poi_name riêng -> đặt tên o_disp_poi_name; o_poi_name chỉ lấy từ poi_master (như notebook),
#   tránh AMBIGUOUS_REFERENCE.
oldk = j.where("poi_id IS NOT NULL").select(
    "poi_id", F.col("m_lang").alias("lang"), "legacy_poi_id",
    *[F.col(c).alias("o_disp_poi_name" if c == "poi_name" else f"o_{c}")
      for c in disp.columns if c not in ("legacy_poi_id", "lang")])
names = old("poi_master").select(F.col("poi_id").alias("legacy_poi_id"), F.col("poi_name").alias("o_poi_name"))
oldk = oldk.join(names, "legacy_poi_id", "left")
n = new.select("poi_id", "lang", *[F.col(c).alias(f"n_{c}") for c in new.columns if c not in ("poi_id", "lang")])
full = oldk.withColumn("_o", F.lit(1)).join(n.withColumn("_n", F.lit(1)), ["poi_id", "lang"], "full_outer")
out["keys"] = {"old_keys": oldk.count(), "new_rows": new.count(),
               "old_dup_key_n": oldk.groupBy("poi_id", "lang").count().where("count > 1").count(),
               "old_only": full.where("_n IS NULL").count(), "new_only": full.where("_o IS NULL").count()}
show("Khoá có ở cũ, thiếu ở mới (kỳ vọng rỗng)", full.where("_n IS NULL").select("poi_id", "lang", "legacy_poi_id"))
show("Khoá có ở mới, không có ở cũ (kỳ vọng rỗng)", full.where("_o IS NULL").select("poi_id", "lang"))

both = full.where("_o = 1 AND _n = 1")
PAIRS = [("poi_name", "o_poi_name", "n_poi_name"), ("description", "o_description", "n_description"),
         ("time_to_spend", "o_time_to_spend", "n_time_to_spend"), ("best_time", "o_best_time", "n_best_time"),
         ("cost", "o_cost", "n_cost"), ("experience", "o_experiences", "n_experience")]
out["columns"] = {}
for name, oc, nc in PAIRS:
    if oc not in both.columns or nc not in both.columns:
        out["columns"][name] = "cột không có"
        continue
    d = both.withColumn("_case", case(oc, nc))
    out["columns"][name] = dist(d, "_case")
    bad = d.where(~F.col("_case").isin("same", "both_null"))
    if bad.limit(1).count():
        show(f"{name}: dòng khác", bad.select("poi_id", "lang", "legacy_poi_id", "_case", oc, nc))

# ai_enriched_poi -> story / local_tips / review_summary
ai = old("ai_enriched_poi").select(F.col("poi_id").alias("legacy_poi_id"), F.col("lang").alias("ai_lang"), "story",
                                   "local_tips_or_neighborhood", "ref_review_summary")
aj = ai.join(MAP, "legacy_poi_id", "left")
out["ai"] = {"ai_rows": ai.count(), "ai_unmapped_n": aj.where("poi_id IS NULL").count(),
             "ai_lang_mismatch_n": aj.where("poi_id IS NOT NULL AND NOT (ai_lang <=> m_lang)").count()}
am = aj.where("poi_id IS NOT NULL AND ai_lang <=> m_lang").select(
    "poi_id", F.col("m_lang").alias("lang"), "legacy_poi_id", F.col("story").alias("a_story"),
    F.col("local_tips_or_neighborhood").alias("a_local_tips"),
    F.when(F.trim("ref_review_summary") != "", F.col("ref_review_summary")).alias("a_review_summary"))
in_new = am.join(n.select("poi_id", "lang"), ["poi_id", "lang"], "left_anti")
out["ai"]["ai_rows_without_multi_lang_row_n"] = in_new.count()
out["ai"]["ai_without_row_with_review_summary_n"] = in_new.where("a_review_summary IS NOT NULL").count()
out["ai"]["ai_without_row_with_story_or_tips_n"] = in_new.where("a_story IS NOT NULL OR a_local_tips IS NOT NULL").count()
show("ai_enriched_poi không có dòng multi_lang để đặt (poi_id cũ, lang) và lý do: không có dòng display",
     in_new.join(disp.select("legacy_poi_id").distinct().withColumn("_has_display_any_lang", F.lit(1)), "legacy_poi_id", "left")
           .select("poi_id", "lang", "legacy_poi_id", "_has_display_any_lang",
                   F.col("a_review_summary").isNotNull().alias("has_review_summary")))
AI_PAIRS = [(nm, oc, nc) for nm, oc, nc in [("story", "a_story", "n_story"), ("local_tips", "a_local_tips", "n_local_tips"),
                                             ("review_summary", "a_review_summary", "n_review_summary")]
            if nc in n.columns]
for nm in ("story", "local_tips", "review_summary"):
    if f"n_{nm}" not in n.columns:
        out["columns"][nm] = "cột không có"
pj = am.join(n.select("poi_id", "lang", *[nc for _, _, nc in AI_PAIRS]), ["poi_id", "lang"], "inner")
for name, oc, nc in AI_PAIRS:
    d = pj.withColumn("_case", case(oc, nc))
    out["columns"][name] = dist(d, "_case")
    bad = d.where(~F.col("_case").isin("same", "both_null"))
    if bad.limit(1).count():
        show(f"{name}: dòng khác", bad.select("poi_id", "lang", "legacy_poi_id", "_case"))

for c in ("business_sector_label", "business_category_label"):
    if c in new.columns:
        out[f"{c}_null_n"] = new.where(F.col(c).isNull()).count()

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
