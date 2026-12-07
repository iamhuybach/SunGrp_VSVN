# Probe P-01: dạng giá trị raw của google và partner dùng để map vào amenity master.
# Task: 20261204-amenity-place-type-design-lock. Quyết định liên quan: Q1 (amenity_map_value), Q13.
# Chạy trong một notebook Fabric DEV gắn lakehouse lh_vv_silver. Chỉ đọc, không ghi bảng nào.
# Kết quả chỉ là mã/nhãn phân loại kèm số POI, không có dữ liệu cá nhân. Mỗi khối trả <= 50 dòng.
# Lưu output (copy text) vào evidence/results/raw_amenity_place_type_forms.md.

from pyspark.sql import functions as F

SLV = "lh_vv_silver.dbo"
GOOGLE_SOURCES = ("google", "sgm")


def agg_values(df, group_cols, value_col, top=400):
    """Gom giá trị phân biệt thành một chuỗi 'giá_trị:số_poi' theo nhóm, sắp theo số POI giảm dần."""
    cnt = df.groupBy(*group_cols, value_col).agg(F.countDistinct("poi_id").alias("n"))
    return (cnt.groupBy(*group_cols)
               .agg(F.count("*").alias("distinct_values"),
                    F.slice(F.sort_array(F.collect_list(F.struct((-F.col("n")).alias("k"), F.col(value_col).alias("v"),
                                                                 F.col("n").alias("n")))), 1, top).alias("_top"))
               .withColumn("values", F.concat_ws(" | ", F.transform("_top", lambda s: F.concat_ws(":", s.v, s.n.cast("string")))))
               .drop("_top"))


# ---------- P-01a. Google: các key cờ trong slv_3p_poi_amenity.source_flags_json ----------
# Dạng đang dùng: {"flags": {"servesBeer": true, ...}, "parkingOptions": {"freeStreetParking": true, ...}, ...}
# Trả một dòng cho mỗi key cấp 1 (flags, parkingOptions, ...): danh sách "key_con=giá_trị:số_poi".
src = spark.table(f"{SLV}.slv_3p_poi_amenity").select("poi_id", "source_flags_json")
top = (src.select("poi_id", F.explode(F.from_json("source_flags_json", "map<string,string>")).alias("top_key", "obj"))
          .where(F.col("obj").isNotNull()))
leaf = (top.select("poi_id", "top_key", F.explode(F.from_json("obj", "map<string,string>")).alias("leaf_key", "val"))
           .withColumn("leaf_val", F.concat_ws("=", "leaf_key", F.coalesce("val", F.lit("NULL")))))
# key cấp 1 không phải object (giá trị vô hướng) thì from_json trả NULL: đếm riêng.
scalar_top = top.where(F.from_json("obj", "map<string,string>").isNull()).withColumn("leaf_val", F.concat_ws("=", F.lit("<scalar>"), "obj"))
p01a = agg_values(leaf.select("poi_id", "top_key", "leaf_val").unionByName(scalar_top.select("poi_id", "top_key", "leaf_val")),
                  ["top_key"], "leaf_val")
print("P-01a google source_flags_json")
p01a.orderBy("top_key").show(50, truncate=False)

# ---------- P-01b. Google: primary_type và phần tử types_json trong slv_3p_poi ----------
poi = (spark.table(f"{SLV}.slv_3p_poi")
            .where(F.lower(F.trim("source_name")).isin(*GOOGLE_SOURCES))
            .select("poi_id", F.lower(F.trim("source_name")).alias("source_name"), "primary_type", "types_json"))
p01b_primary = agg_values(poi.select("poi_id", "source_name", F.lower(F.trim("primary_type")).alias("v")), ["source_name"], "v")
p01b_types = agg_values(poi.select("poi_id", "source_name", F.explode(F.from_json("types_json", "array<string>")).alias("v")),
                        ["source_name"], "v")
print("P-01b google primary_type")
p01b_primary.show(50, truncate=False)
print("P-01b google types_json")
p01b_types.show(50, truncate=False)

# ---------- P-01c. Partner: main_category và specialty_tags trong amentities (i18n locale = 'vi') ----------
# Câu hỏi: payload partner lưu mã enum (vd 'Swimming Pool') hay nhãn dịch (vd 'Hồ bơi')?
# Đọc dạng text thô của khối facilities.* để không giả định cấu trúc (chuỗi, mảng hay object).
i18n = (spark.table(f"{SLV}.slv_pn_business_service_i18ns")
             .where((F.col("locale") == "vi") & ~F.coalesce(F.col("deleted"), F.lit(False)))
             .select(F.col("business_service_id").alias("poi_id"), "amentities"))
svc = (spark.table(f"{SLV}.slv_pn_business_services")
            .where(~F.coalesce(F.col("deleted"), F.lit(False)))
            .select(F.col("id").alias("poi_id"), "business_sector"))
pn = i18n.join(svc, "poi_id", "left")
p01c_main = agg_values(pn.select("poi_id", "business_sector",
                                 F.get_json_object("amentities", "$.facilities.main_category").alias("v")).where("v IS NOT NULL"),
                       ["business_sector"], "v")
tags = pn.select("poi_id", "business_sector",
                 F.explode(F.from_json(F.get_json_object("amentities", "$.facilities.specialty_tags"), "array<string>")).alias("v"))
p01c_tags = agg_values(tags.where("v IS NOT NULL"), ["business_sector"], "v")
# Key cấp 2 thật của amentities theo ngành (facilities, store_profile, center_profile, ...).
keys = pn.select("poi_id", "business_sector", F.explode(F.map_keys(F.from_json("amentities", "map<string,string>"))).alias("v"))
p01c_keys = agg_values(keys, ["business_sector"], "v")
print("P-01c partner amentities top-level keys")
p01c_keys.orderBy("business_sector").show(50, truncate=False)
print("P-01c partner facilities.main_category")
p01c_main.orderBy("business_sector").show(50, truncate=False)
print("P-01c partner facilities.specialty_tags")
p01c_tags.orderBy("business_sector").show(50, truncate=False)

# ---------- P-01d. Partner: key nhóm business category (D-35) nằm ở đâu trong amentities (O-27, model Q15) ----------
# Câu hỏi: với mỗi business_sector, POI partner có những key nào trong 7 key D-35, ở đường dẫn nào, giá trị dạng gì.
# Không giả định độ sâu: tìm tên key trong chuỗi JSON thô; đường dẫn lấy thử ở cấp facilities.* và cấp facilities.classification.*.
GROUP_KEYS = ("main_category", "core_competency", "main_cuisine", "business_category",
              "business_model", "vehicle_types", "business_type")
TOP_KEYS = ("facilities", "organizer_profile", "store_profile", "center_profile",
            "operator_profile", "fleet_profile", "logistics")
rows = []
for k in GROUP_KEYS:
    hit = pn.where(F.col("amentities").contains(f'"{k}"'))
    paths = [F.when(F.get_json_object("amentities", f"$.{t}.{k}").isNotNull(), F.lit(f"{t}.{k}")) for t in TOP_KEYS]
    paths += [F.when(F.get_json_object("amentities", f"$.{t}.classification.{k}").isNotNull(), F.lit(f"{t}.classification.{k}"))
              for t in TOP_KEYS]
    vals = [F.get_json_object("amentities", f"$.{t}.{k}") for t in TOP_KEYS]
    vals += [F.get_json_object("amentities", f"$.{t}.classification.{k}") for t in TOP_KEYS]
    rows.append(hit.select("poi_id", "business_sector", F.lit(k).alias("group_key"),
                           F.coalesce(*paths, F.lit("other_path")).alias("path"),
                           F.substring(F.coalesce(*vals), 1, 120).alias("sample_value")))
p01d = rows[0]
for r in rows[1:]:
    p01d = p01d.unionByName(r)
print("P-01d partner D-35 group keys per business_sector")
(p01d.groupBy("business_sector", "group_key", "path")
     .agg(F.countDistinct("poi_id").alias("poi_count"), F.first("sample_value", ignorenulls=True).alias("sample_value"))
     .orderBy("business_sector", "group_key", "path").show(100, truncate=False))
