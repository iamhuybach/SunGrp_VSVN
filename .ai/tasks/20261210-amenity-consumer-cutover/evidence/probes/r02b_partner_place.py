# Môi trường: Fabric DEV, một cell PySpark. Chỉ đọc. Chạy sau ENR exec 981d5d3f… (không cần dừng gì thêm).
# Mục đích: soi lại R2 (place type partner) — đối soát số, phân rã fallback theo ngành và nguyên nhân.
# Kết quả: copy toàn bộ output vào evidence/results/r02b_partner_place.txt.
# Chỉ số đếm, mã ngành, tên khoá JSON và nhãn từ điển; không in tên, địa chỉ, điện thoại, email hay id POI.
import json

from pyspark.sql import functions as F

ENT = "lh_vv_silver.dbo.slv_poi_entity_non_enrich"
DICT = "lh_vv_silver.dbo.slv_ref_dictionary_amenities"
SVC = "lh_vv_silver.dbo.slv_pn_business_services"
I18N = "lh_vv_silver.dbo.slv_pn_business_service_i18ns"


def show(title, df, n=50):
    print(f"\n===== {title} =====")
    for r in df.limit(n).collect():
        print(json.dumps(r.asDict(), ensure_ascii=False, default=str))


# (A) Đối soát entity partner: metric node (518 = matched 93 + fallback 326 + sector_null 99) với R2b (414 dòng).
e = spark.table(ENT).where("source_name = 'partner'")
show("A1. Entity partner: tổng, đã xoá mềm, theo trạng thái", e.agg(
    F.count(F.lit(1)).alias("rows"),
    F.count(F.when(F.col("deleted_at").isNotNull(), 1)).alias("deleted_n"),
    F.count(F.when(F.col("business_sector").isNull(), 1)).alias("sector_null"),
    F.count(F.when(F.col("business_sector") == "", 1)).alias("sector_empty"),
    F.count(F.when(F.col("business_category_code").eqNullSafe(F.col("business_sector")), 1)).alias("code_eq_sector"),
    F.count(F.when(F.col("business_sector").isNotNull() & ~F.col("business_category_code").eqNullSafe(F.col("business_sector")), 1)).alias("matched"),
    F.count(F.when(F.col("business_category").isNull(), 1)).alias("label_null"),
))
show("A2. Entity partner theo ngành: matched / fallback / primary_type có giá trị", e.where("deleted_at IS NULL")
     .groupBy("business_sector").agg(
         F.count(F.lit(1)).alias("rows"),
         F.count(F.when(~F.col("business_category_code").eqNullSafe(F.col("business_sector")), 1)).alias("matched"),
         F.count(F.when(F.col("business_category_code").eqNullSafe(F.col("business_sector")), 1)).alias("fallback"),
         F.count("primary_type").alias("with_primary_type"))
     .orderBy(F.desc("rows")))

# (B) Từ điển: đường dẫn place type partner mỗi ngành và số giá trị.
d = spark.table(DICT).where("deleted_at IS NULL AND is_category AND lang = 'en' AND source_name = 'partner' AND map_type = 'enum'")
paths = (d.groupBy(F.col("business_sector_code").alias("business_sector"), "category_group_code", "enum_group_code")
         .agg(F.countDistinct("enum_map_value").alias("values_n")).orderBy("business_sector"))
show("B. Từ điển: đường dẫn place type partner theo ngành", paths)

# Dựng lại khối amentities đúng như node (i18n vi live dẫn, svc live left join, i18n khác NULL thì dùng i18n).
vi = (spark.table(I18N).where("NOT coalesce(deleted, false) AND locale = 'vi'")
      .select(F.col("business_service_id").alias("id"), F.col("amentities").alias("_vi_am")))
svc_all = spark.table(SVC).select("id", F.coalesce(F.col("deleted"), F.lit(False)).alias("_del"),
                                  F.col("amentities").alias("_svc_am"), "business_sector")
svc = svc_all.where("NOT _del").drop("_del")
base = (vi.join(svc, "id", "left").withColumn("_am", F.coalesce("_vi_am", "_svc_am"))
        .withColumn("_am_from", F.when(F.col("_vi_am").isNotNull(), "i18n").when(F.col("_svc_am").isNotNull(), "svc")
                    .otherwise("none")))

# (C) 99 dòng không có svc live: svc bị xoá hay không tồn tại.
no_svc = vi.join(svc, "id", "left_anti").join(svc_all.select("id", "_del"), "id", "left")
show("C. i18n vi live không có svc live: svc đã xoá (true) / không có svc (null)", no_svc.groupBy("_del").count())

# (D) Dòng có ngành: khối JSON có nhóm của đường dẫn không, có khoá con nào (chỉ tên khoá).
p = paths.select("business_sector", "category_group_code", "enum_group_code")
j = (base.where(F.col("business_sector").isNotNull()).join(p, "business_sector", "left")
     .withColumn("_grp", F.expr("get_json_object(_am, concat('$.', category_group_code))"))
     .withColumn("_val", F.coalesce(
         F.expr("get_json_object(_am, concat('$.', category_group_code, '.', enum_group_code))"),
         F.expr("get_json_object(_am, concat('$.', category_group_code, '.classification.', enum_group_code))"))))
show("D1. Có ngành: theo ngành × có đường dẫn × có nhóm × có giá trị × nguồn khối", j.groupBy(
    "business_sector", F.col("category_group_code").isNotNull().alias("has_path"), F.col("_grp").isNotNull().alias("has_group"),
    F.col("_val").isNotNull().alias("has_value"), "_am_from").count().orderBy("business_sector", F.desc("count")), 100)
show("D2. Khoá cấp 1 của amentities ở dòng có ngành nhưng không có giá trị (top 50)",
     j.where(F.col("_val").isNull() & F.col("_am").isNotNull())
     .select("business_sector", F.explode(F.map_keys(F.from_json("_am", "map<string,string>"))).alias("key"))
     .groupBy("business_sector", "key").count().orderBy(F.desc("count")))
show("D3. Khoá con trong nhóm của đường dẫn ở dòng có nhóm nhưng không có giá trị (top 50)",
     j.where(F.col("_grp").isNotNull() & F.col("_val").isNull())
     .select("business_sector", "category_group_code", "enum_group_code",
             F.explode(F.map_keys(F.from_json("_grp", "map<string,string>"))).alias("sub_key"))
     .groupBy("business_sector", "category_group_code", "enum_group_code", "sub_key").count().orderBy(F.desc("count")))

# (E) Giá trị có ở đường dẫn nhưng không có trong từ điển, cạnh danh sách giá trị từ điển của ngành đó.
show("E1. Entity partner: primary_type có giá trị nhưng rơi fallback",
     e.where("deleted_at IS NULL AND primary_type IS NOT NULL AND business_category_code <=> business_sector")
     .groupBy("business_sector", "primary_type").count())
miss_sectors = [r["business_sector"] for r in e.where(
    "deleted_at IS NULL AND primary_type IS NOT NULL AND business_category_code <=> business_sector")
    .select("business_sector").distinct().collect()]
show("E2. Giá trị từ điển (enum_map_value) của các ngành ở E1",
     d.where(F.col("business_sector_code").isin(miss_sectors))
     .select(F.col("business_sector_code").alias("business_sector"), "enum_map_value", "enum_code").distinct()
     .orderBy("business_sector", "enum_map_value"), 200)

# (F) partner_key_outside_sector = 30: ngành của POI × ngành của đường dẫn có giá trị.
o = (base.select("id", F.col("business_sector").alias("own_sector"), "_am").crossJoin(F.broadcast(p))
     .where(~F.col("business_sector").eqNullSafe(F.col("own_sector")))
     .where(F.coalesce(
         F.expr("get_json_object(_am, concat('$.', category_group_code, '.', enum_group_code))"),
         F.expr("get_json_object(_am, concat('$.', category_group_code, '.classification.', enum_group_code))")).isNotNull()))
show("F. Có giá trị ở đường dẫn ngành khác: ngành POI × ngành đường dẫn (số POI)",
     o.groupBy("own_sector", F.col("business_sector").alias("path_sector"), "category_group_code", "enum_group_code")
     .agg(F.countDistinct("id").alias("poi_n")).orderBy(F.desc("poi_n")))
