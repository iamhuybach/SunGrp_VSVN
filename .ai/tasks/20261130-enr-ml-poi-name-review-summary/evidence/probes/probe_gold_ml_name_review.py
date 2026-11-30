# Môi trường: Fabric DEV. Notebook đọc được lh_vv_silver và lh_vv_gold. Chỉ đọc. Không ghi, MERGE, OPTIMIZE.
# Đọc: slv_enr_poi_info_multi_lang, slv_poi_entity_non_enrich, gld_srv_poi_multi_lang.
# Tham số: không có.
# Bước 1: Mở notebook Fabric DEV trên workspace DEV.
# Bước 2: Dán cả file này vào một cell và chạy.
# Bước 3: Copy toàn bộ phần in, kể cả khi CHECK = FAIL.
# Đạt: CHECK = PASS. Ba dòng poi 000...0001 có hai cột null ở silver và gold.
# P2 review_summary khác null = 0. P1 google/partner review_summary khớp silver, kể cả null.
# P1 google poi_name khớp silver. Nguồn null = 3 và nguồn khác = 0.
# Không đạt: exception hoặc CHECK = FAIL. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_gold_ml_name_review.txt
# Giới hạn: chỉ count. Không tên, không review, không poi_id khác placeholder. Tối đa 50 dòng.
# Quyết định: gold sau NB_00 có đúng rule poi_name và review_summary hay không.

from pyspark.sql import functions as F

ZERO = "00000000-0000-0000-0000-000000000001"

def live(name):
    df = spark.table(name)
    if "deleted_at" in {c.lower() for c in df.columns}:
        df = df.where(F.col("deleted_at").isNull())
    return df

silver = live("lh_vv_silver.dbo.slv_enr_poi_info_multi_lang").select(
    "poi_id", "lang", "poi_name", "review_summary")
gold = live("lh_vv_gold.dbo.gld_srv_poi_multi_lang").select(
    "poi_id", "lang", "poi_name", "review_summary", "source_name")
entity = live("lh_vv_silver.dbo.slv_poi_entity_non_enrich").select("poi_id", "source_name")

def key_dup(df):
    return df.groupBy("poi_id", "lang").count().where("count > 1").count()

def entity_dup():
    return entity.groupBy("poi_id").count().where("count > 1").count()

def placeholder(df):
    rows = df.where(F.col("poi_id") == ZERO)
    bad = rows.where(F.col("poi_name").isNotNull() | F.col("review_summary").isNotNull()).count()
    return rows.count(), bad

src = F.lower(F.trim(F.col("e.source_name")))
classified = silver.join(entity.alias("e"), "poi_id", "left")
null_n = classified.where(F.col("e.source_name").isNull()).count()
other_n = classified.where(
    F.col("e.source_name").isNotNull() & ~src.isin("google", "partner")).count()

p1 = (gold.alias("g").join(silver.alias("s"), ["poi_id", "lang"])
      .join(entity.alias("e"), "poi_id", "left"))
gp = p1.where(src.isin("google", "partner"))
review_bad = gp.where(~F.col("g.review_summary").eqNullSafe(F.col("s.review_summary"))).count()
google_name_bad = p1.where(src == "google").where(
    ~F.col("g.poi_name").eqNullSafe(F.col("s.poi_name"))).count()
p2 = gold.join(silver.select("poi_id", "lang"), ["poi_id", "lang"], "left_anti")
p2_filled = p2.where(F.col("review_summary").isNotNull()).count()
s_zero, s_bad = placeholder(silver)
g_zero, g_bad = placeholder(gold)
s_dup, g_dup, e_dup = key_dup(silver), key_dup(gold), entity_dup()
s_n, g_n, p1_n, p2_n = silver.count(), gold.count(), p1.count(), p2.count()

print("## COUNTS")
print(f"silver_n\t{s_n}")
print(f"gold_n\t{g_n}")
print(f"p1_n\t{p1_n}")
print(f"p2_n\t{p2_n}")
print(f"silver_key_dup\t{s_dup}")
print(f"gold_key_dup\t{g_dup}")
print(f"entity_dup\t{e_dup}")
print(f"zero_silver_n\t{s_zero}")
print(f"zero_silver_value_n\t{s_bad}")
print(f"zero_gold_n\t{g_zero}")
print(f"zero_gold_value_n\t{g_bad}")
print(f"null_source_n\t{null_n}")
print(f"other_source_n\t{other_n}")
print(f"p1_review_mismatch_n\t{review_bad}")
print(f"google_poi_name_mismatch_n\t{google_name_bad}")
print(f"p2_review_filled_n\t{p2_filled}")
ok = (s_dup == g_dup == e_dup == 0 and s_zero == g_zero == 3 and s_bad == g_bad == 0
      and null_n == 3 and other_n == 0 and review_bad == google_name_bad == p2_filled == 0
      and p1_n == s_n and p1_n + p2_n == g_n)
print("## CHECK")
print("PASS" if ok else "FAIL")
print("## STOP")
