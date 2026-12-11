# Môi trường: Fabric DEV, một cell PySpark trong notebook bất kỳ gắn lh_vv_silver (truy vấn three-part name). Chỉ đọc, chạy lại được.
# Mục đích: architecture.md §24 P01-P03, chạy TRƯỚC khi deploy (DỪNG S1).
#   P01: xung đột category_group trong từ điển (A-5, D-12). Phải = 0; khác 0 thì DỪNG, hỏi người dùng.
#   P02: lang của multi_lang/i18n không có trong từ điển; độ phủ nhãn en của mã ngành/loại (ước lượng en_fallback, label_missing ở S2).
#   P03: schema + số dòng 7 bảng, chưa có _bak_20261211, ba khoá flow rảnh, cạnh mẫu, cạnh mới chưa có.
# Kết quả: copy toàn bộ output vào evidence/results/p01_p03_d13_baseline.txt. Chỉ số đếm, mã danh mục, schema; không có dữ liệu cá nhân.
import json
from pyspark.sql import functions as F

S, G, C = "lh_vv_silver.dbo", "lh_vv_gold.dbo", "lh_vv_ctrl.dbo"
DICT = f"{S}.slv_ref_dictionary_amenities"
TABLES = [
    f"{S}.slv_poi_amenity",
    f"{G}.gld_srv_poi_info", f"{G}.gld_init_srv_poi_info",
    f"{G}.gld_srv_poi_multi_lang", f"{G}.gld_init_srv_poi_multi_lang",
    f"{G}.gld_srv_poi_amenity", f"{G}.gld_init_srv_poi_amenity",
]
BAK = "_bak_20261211"
FLOWS = ["PL_VV_TRANS_SLV_TO_ENR_15M", "PL_VV_TRANS_SLV_TO_GLD_30M", "PL_VV_TRANS_SLV_TO_GLD_1H"]

d = spark.table(DICT).where("deleted_at IS NULL")

print("===== P01. Xung đột category_group (is_category = false) =====")
p01 = (d.where(~F.col("is_category"))
        .groupBy("business_sector_code", "enum_group_code", "enum_code", "lang")
        .agg(F.countDistinct(F.struct("category_group_code", "category_group")).alias("cg_n"))
        .where("cg_n > 1"))
# GATE-002: distinct null-safe (struct) và đếm dòng thiếu category_group*; cả hai phải = 0.
p01_null = d.where(~F.col("is_category") & (F.col("category_group_code").isNull() | F.col("category_group").isNull()))
print(json.dumps({"p01_conflict_n": p01.count(), "p01_null_n": p01_null.count()}))
p01.orderBy(F.desc("cg_n"), "business_sector_code", "enum_group_code", "enum_code", "lang").show(20, False)

print("===== P02. lang không có trong từ điển; độ phủ nhãn en =====")
dict_lang = d.select("lang").distinct()
ml_lang = spark.table(f"{S}.slv_enr_poi_info_multi_lang").groupBy("lang").count()
print("lang của slv_enr_poi_info_multi_lang không có trong từ điển:")
ml_lang.join(dict_lang, "lang", "left_anti").orderBy("lang").show(50, False)
i18n = f"{S}.slv_pn_business_service_i18ns"
if spark.catalog.tableExists(i18n):
    cols = spark.table(i18n).columns
    lang_col = "locale" if "locale" in cols else ("lang" if "lang" in cols else None)
    if lang_col:
        print(f"{lang_col} của {i18n} không có trong từ điển:")
        (spark.table(i18n).groupBy(F.col(lang_col).alias("lang")).count()
             .join(dict_lang, "lang", "left_anti").orderBy("lang").show(50, False))
ent = spark.table(f"{S}.slv_poi_entity_non_enrich").where("deleted_at IS NULL")
sec_en = d.where("lang = 'en'").select(F.col("business_sector_code").alias("business_sector")).distinct()
cat_en = (d.where("lang = 'en' AND is_category")
           .select(F.col("business_sector_code").alias("business_sector"),
                   F.col("enum_code").alias("business_category_code")).distinct())
print(json.dumps({
    "entity_live_n": ent.count(),
    "sector_null_n": ent.where("business_sector IS NULL").count(),
    "sector_other_n": ent.where("business_sector = 'other'").count(),
    "sector_no_en_label_n": ent.where("business_sector IS NOT NULL AND business_sector <> 'other'")
                               .join(sec_en, "business_sector", "left_anti").count(),
    "category_fallback_n": ent.where("business_category_code = business_sector").count(),
    "category_no_en_cat_label_n": ent.where("business_category_code IS NOT NULL "
                                            "AND business_category_code <> business_sector")
                                     .join(cat_en, ["business_sector", "business_category_code"], "left_anti").count(),
}))

print("===== P03. Schema, số dòng, backup, khoá, cạnh =====")
for fq in TABLES:
    if not spark.catalog.tableExists(fq):
        print(json.dumps({"fq": fq, "exists": False}))
        continue
    t = spark.table(fq)
    cols = [(f.name, f.dataType.simpleString().upper() + ("" if f.nullable else " NOT NULL")) for f in t.schema.fields]
    ver = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()["version"]
    live = t.where("deleted_at IS NULL").count() if "deleted_at" in t.columns else None
    print(json.dumps({"fq": fq, "exists": True, "version": ver, "n": t.count(), "live_n": live,
                      "bak_exists": spark.catalog.tableExists(fq + BAK), "cols": cols}, ensure_ascii=False))
wm = spark.table(f"{C}.ctrl_mng_watermark")
(wm.where(F.col("watermark_id").isin([f"wm_flow__{p}" for p in FLOWS]))
   .select("watermark_id", "status", "lock_exec_id", "lock_at").show(10, False))
cfg = spark.table(f"{C}.ctrl_mng_pipeline_config")
print("Cạnh vào gld_srv_poi_multi_lang (cạnh mới dictionary chưa có trước d13py):")
edge_cols = ["id", "pl_name", "src_schema", "src_tbl", "trg_tbl", "is_active", "load_mode"]
(cfg.where(F.col("trg_tbl") == "gld_srv_poi_multi_lang").select(*edge_cols)
    .orderBy("pl_name", "src_tbl").show(20, False))
