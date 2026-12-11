# Môi trường: Fabric DEV, một cell PySpark. Chỉ đọc.
# Mục đích: danh sách bản ghi NGUỒN đang làm place type rơi fallback (R2/r02b), để sửa trên portal / từ điển.
#   Partner: đọc slv_pn_business_services + slv_pn_business_service_i18ns (đúng logic node entity).
#   Google : đọc slv_3p_poi (google + sgm), gộp theo giá trị place type chưa có trong từ điển.
# Kết quả:
#   - display(...) để xem / tải CSV đầy đủ. Danh sách đầy đủ là danh sách công việc: KHÔNG lưu vào repo.
#   - Chỉ lưu phần "TỔNG HỢP" (số đếm) vào evidence/results/r02c_place_type_issues.txt.
#   - Không lấy điện thoại, email, địa chỉ. Có tên doanh nghiệp để tìm trên portal.
from pyspark.sql import functions as F

DICT = "lh_vv_silver.dbo.slv_ref_dictionary_amenities"
SVC = "lh_vv_silver.dbo.slv_pn_business_services"
I18N = "lh_vv_silver.dbo.slv_pn_business_service_i18ns"
POI = "lh_vv_silver.dbo.slv_3p_poi"

d = spark.table(DICT).where("deleted_at IS NULL AND is_category AND lang = 'en'")

# ---------------- Partner ----------------
pn = d.where("source_name = 'partner' AND map_type = 'enum'")
paths = pn.select(F.col("business_sector_code").alias("business_sector"), "category_group_code", "enum_group_code").distinct()
dict_vals = (pn.groupBy(F.col("business_sector_code").alias("business_sector"))
             .agg(F.concat_ws(" | ", F.sort_array(F.collect_set("enum_map_value"))).alias("dict_values")))
pmap = pn.select(F.col("business_sector_code").alias("business_sector"), F.col("enum_map_value").alias("value"),
                 F.lit(True).alias("_in_dict")).distinct()

vi = (spark.table(I18N).where("NOT coalesce(deleted, false) AND locale = 'vi'")
      .select(F.col("business_service_id").alias("id"), F.col("name").alias("_vi_name"), F.col("amentities").alias("_vi_am")))
svc_all = spark.table(SVC).select("id", F.coalesce(F.col("deleted"), F.lit(False)).alias("svc_deleted"),
                                  F.col("name").alias("_svc_name"), F.col("amentities").alias("_svc_am"), "business_sector")
svc = svc_all.where("NOT svc_deleted")
base = (vi.join(svc.drop("svc_deleted"), "id", "left")
        .join(svc_all.select("id", F.col("svc_deleted").alias("_svc_any_deleted")), "id", "left")
        .withColumn("name", F.coalesce("_vi_name", "_svc_name"))
        .withColumn("_am", F.coalesce("_vi_am", "_svc_am"))
        .withColumn("amentities_from", F.when(F.col("_vi_am").isNotNull(), "i18n")
                    .when(F.col("_svc_am").isNotNull(), "svc").otherwise("none")))

j = (base.join(paths, "business_sector", "left")
     .withColumn("path", F.when(F.col("category_group_code").isNotNull(),
                                F.concat_ws(".", "category_group_code", "enum_group_code")))
     .withColumn("_grp", F.expr("get_json_object(_am, concat('$.', category_group_code))"))
     .withColumn("_raw", F.coalesce(
         F.expr("get_json_object(_am, concat('$.', category_group_code, '.', enum_group_code))"),
         F.expr("get_json_object(_am, concat('$.', category_group_code, '.classification.', enum_group_code))")))
     # Mảng lấy phần tử đầu (D-85); chuỗi giữ đúng chữ (D-84).
     .withColumn("value", F.when(F.col("_raw").startswith("["), F.get_json_object("_raw", "$[0]")).otherwise(F.col("_raw")))
     .join(F.broadcast(pmap), ["business_sector", "value"], "left")
     .join(F.broadcast(dict_vals), "business_sector", "left"))

group_keys = F.concat_ws(",", F.sort_array(F.map_keys(F.from_json("_grp", "map<string,string>"))))
issue = (F.when(F.col("_svc_any_deleted").isNull(), "P1_NO_BUSINESS_SERVICE")
         .when(F.col("_svc_any_deleted"), "P1b_BUSINESS_SERVICE_DELETED")
         .when(F.col("business_sector").isNull(), "P2_SECTOR_NULL")
         .when(F.trim(F.col("business_sector")) == "", "P3_SECTOR_EMPTY_STRING")
         .when(F.col("path").isNull(), "P4_SECTOR_HAS_NO_DICT_PATH")
         .when(F.col("_am").isNull(), "P5_AMENTITIES_NULL")
         .when(F.col("_grp").isNull(), "P6_GROUP_MISSING")
         .when(F.col("_raw").isNull(), "P7_VALUE_MISSING")
         .when(F.col("_in_dict").isNull(), "P8_VALUE_NOT_IN_DICT"))
hint = (F.when(F.col("_svc_any_deleted").isNull(), "i18n có business_service_id nhưng không có dòng business_services")
        .when(F.col("path").isNull(), "từ điển chưa có đường dẫn place type cho ngành này")
        .when(F.col("_grp").isNull(), F.concat(F.lit("thiếu nhóm "), F.col("category_group_code")))
        .when(F.col("_raw").isNull(), F.concat(F.lit("nhóm chỉ có khoá: "), group_keys))
        .when(F.col("_in_dict").isNull(), F.concat(F.lit("giá trị từ điển của ngành: "), F.col("dict_values"))))
partner_issues = (j.withColumn("issue", issue).where(F.col("issue").isNotNull())
                  .select(F.lit("partner").alias("source_name"), "issue", F.col("id").alias("business_service_id"),
                          "name", "business_sector", "path", "value", "amentities_from", hint.alias("hint")))

# P9: có giá trị ở đường dẫn của ngành khác (bỏ trường hợp hai ngành dùng chung đúng đường dẫn đó).
own = j.select("id", "name", F.col("business_sector").alias("own_sector"),
               F.col("category_group_code").alias("own_cg"), F.col("enum_group_code").alias("own_eg"), "_am")
outside = (own.crossJoin(F.broadcast(paths))
           .where(~F.col("business_sector").eqNullSafe(F.col("own_sector")))
           .where(~(F.col("category_group_code").eqNullSafe(F.col("own_cg")) & F.col("enum_group_code").eqNullSafe(F.col("own_eg"))))
           .withColumn("_raw", F.coalesce(
               F.expr("get_json_object(_am, concat('$.', category_group_code, '.', enum_group_code))"),
               F.expr("get_json_object(_am, concat('$.', category_group_code, '.classification.', enum_group_code))")))
           .where(F.col("_raw").isNotNull())
           .select(F.lit("partner").alias("source_name"), F.lit("P9_VALUE_IN_OTHER_SECTOR_PATH").alias("issue"),
                   F.col("id").alias("business_service_id"), "name", F.col("own_sector").alias("business_sector"),
                   F.concat_ws(".", "category_group_code", "enum_group_code").alias("path"), F.col("_raw").alias("value"),
                   F.lit(None).cast("string").alias("amentities_from"),
                   F.concat(F.lit("giá trị nằm ở đường dẫn của ngành "), F.col("business_sector")).alias("hint")))

partner_all = partner_issues.unionByName(outside).orderBy("issue", "business_sector", "business_service_id")

# ---------------- Google ----------------
gg = (d.where("source_name = 'google' AND map_type = 'gg_type'")
      .select(F.lower(F.trim("enum_map_value")).alias("_k")).distinct())
gg_keys = F.broadcast(gg.withColumn("_hit", F.lit(True)))
src = (spark.table(POI)
       .withColumn("_src", F.when(F.lower(F.trim("source_name")) == "sgm", "google").otherwise(F.lower(F.trim("source_name"))))
       .where("_src = 'google'").select("poi_id", "primary_type", "types_json"))
hit_primary = src.select("poi_id", F.lower(F.trim("primary_type")).alias("_k")).join(gg_keys, "_k").select("poi_id").distinct()
hit_types = (src.select("poi_id", F.explode(F.from_json("types_json", "array<string>")).alias("_t"))
             .withColumn("_k", F.lower(F.trim("_t"))).join(gg_keys, "_k").select("poi_id").distinct())
g_unmatched = src.join(hit_primary, "poi_id", "left_anti").join(hit_types, "poi_id", "left_anti")
google_by_value = (g_unmatched.groupBy(F.coalesce(F.col("primary_type"), F.lit("<NULL>")).alias("primary_type"))
                   .agg(F.count(F.lit(1)).alias("poi_n"), F.first("types_json").alias("example_types_json"))
                   .orderBy(F.desc("poi_n")))
google_types = (g_unmatched.select(F.explode(F.from_json("types_json", "array<string>")).alias("type"))
                .groupBy("type").count().withColumnRenamed("count", "poi_n").orderBy(F.desc("poi_n")))

# ---------------- TỔNG HỢP (lưu file này) ----------------
print("===== TỔNG HỢP partner theo lỗi =====")
for r in partner_all.groupBy("issue", "business_sector").count().orderBy("issue", F.desc("count")).collect():
    print(r["issue"], "|", r["business_sector"], "|", r["count"])
print("\n===== TỔNG HỢP google =====")
print("google_unmatched_poi =", g_unmatched.count(), "| distinct primary_type =", google_by_value.count())

# ---------------- DANH SÁCH ĐẦY ĐỦ (chỉ xem / tải CSV, không lưu repo) ----------------
display(partner_all)       # partner: từng business_service_id, lỗi, giá trị, gợi ý
display(google_by_value)   # google: giá trị primary_type chưa có trong từ điển, số POI
display(google_types)      # google: phần tử types_json của các POI chưa khớp, số POI
