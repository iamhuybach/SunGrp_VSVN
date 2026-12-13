# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold và lh_vv_silver. Chỉ đọc.
# Mục đích (D-15): bảng cho đầu nghiệp vụ bổ sung từ điển amenity. Liệt kê giá trị amenity của POI cũ (gold legacy
#   poi_detail.amenities_json, mọi lang, nguồn prd + dev như scope gld) KHÔNG khớp từ điển slv_ref_dictionary_amenities
#   bản mới nhất, và POI cũ bị ảnh hưởng, kèm nguồn (google / partner).
#   Cách khớp giống NB_SETUP_LEGACY_GOLD_POI (mã thô / nhãn en-vi / cờ true theo khoá lá, cùng source_name + ngành).
# Lưu ý dữ liệu: bảng T1..T4 chỉ để xem và tải CSV trên Fabric (nút Download của display) gửi nghiệp vụ.
#   KHÔNG lưu các bảng này (tên/ID POI) vào repo. Chỉ chép JSON số đếm in cuối cell vào evidence/results/p14_amenity_unmapped.json.
import json
from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, StringType

LANGS = ("vi",)  # dòng legacy notebook thực sự đọc amenity (vi_key; U4 task legacy: giữ). Đặt ("vi", "en", "ko") để xem mọi lang
TOP = 1000  # số dòng tối đa mỗi bảng display (nghiệp vụ tải CSV); đặt lớn hơn nếu cần đủ
SOURCES = {"prd": "sgr_visitvn_prd_batch.lh_vv_gold.dbo", "dev": "lh_vv_gold.dbo"}  # prd ưu tiên như D-12
MAP_FQ = "lh_vv_gold.dbo.gld_poi_legacy_id_map"
DICT_FQ = "lh_vv_silver.dbo.slv_ref_dictionary_amenities"
SRV_AM = "lh_vv_gold.dbo.gld_srv_poi_amenity"


def amenity_enum_values(raw):  # = lgppure.amenity_enum_values
    import json as _json
    if raw is None:
        return []
    text = str(raw).strip()
    if not text:
        return []
    try:
        node = _json.loads(text)
    except (TypeError, ValueError):
        return []
    found = []
    meta = {"enum", "item_type", "required", "type", "multiple_lang"}

    def add(token, path):
        if isinstance(token, bool):
            token = "true" if token else ""
        if not isinstance(token, str) or not token.strip():
            return
        found.append(token.strip() + "\x1f" + path)

    def walk(value, path):
        if isinstance(value, dict):
            enum = value.get("enum")
            if isinstance(enum, list):
                for item in enum:
                    add(item, path)
            for key, child in value.items():
                if key in meta:
                    continue
                child_path = f"{path}.{key}" if path else key
                if child is True:
                    add("true", child_path)
                else:
                    walk(child, child_path)
        elif isinstance(value, list):
            for child in value:
                walk(child, path)

    walk(node, "")
    return list(dict.fromkeys(found))


enum_udf = F.udf(amenity_enum_values, ArrayType(StringType()))
out = {"sources": {}}

# 1. Nguồn legacy: poi_detail + poi_master của prd và dev (bản mới nhất). prd lỗi quyền thì bỏ qua và ghi lại.
parts = []
for ws, base in SOURCES.items():
    try:
        det = spark.table(f"{base}.poi_detail").select(F.col("poi_id").alias("legacy_poi_id"), "amenities_json")
        pm = spark.table(f"{base}.poi_master").select(F.col("poi_id").alias("legacy_poi_id"), "lang", "poi_name",
                                                       "business_sector", "is_active")
        parts.append(det.join(pm, "legacy_poi_id", "inner").withColumn("legacy_ws", F.lit(ws)))
        out["sources"][ws] = "ok"
    except Exception as exc:  # noqa: BLE001
        out["sources"][ws] = f"không đọc được: {type(exc).__name__}"
src = parts[0]
for p in parts[1:]:
    src = src.unionByName(p)

MAP = spark.table(MAP_FQ).select("legacy_poi_id", "poi_id", "source_name", "source_id")
rows = src.join(MAP, "legacy_poi_id", "inner")
tok = (rows.select("poi_id", "source_name", "source_id", "legacy_ws", "lang", "poi_name", "is_active",
                   F.lower(F.trim("business_sector")).alias("sector"),
                   F.explode(enum_udf("amenities_json")).alias("_pair"))
       .select("*", F.trim(F.split("_pair", "\u001f").getItem(0)).alias("value"),
               F.lower(F.trim(F.split("_pair", "\u001f").getItem(1))).alias("amenity_path"))
       .withColumn("_token", F.lower("value"))
       .withColumn("amenity_key", F.element_at(F.split("amenity_path", "\\."), -1))
       .drop("_pair"))

# 2. Khớp từ điển bản mới nhất (không pin: nghiệp vụ cần thấy khoảng trống hiện tại).
D = spark.table(DICT_FQ).where("deleted_at IS NULL AND NOT is_category")
d = D.select("source_name", "map_type", "enum_code", "lang",
             F.lower(F.trim("business_sector_code")).alias("_dsector"), F.lower(F.trim("enum_map_value")).alias("_raw"),
             F.lower(F.trim("enum_label")).alias("_label"))
t, dd = tok.alias("t"), d.alias("d")
raw = (F.col("t._token") != "true") & (F.col("d.map_type") != "gg_bool") & (F.col("t._token") == F.col("d._raw"))
lab = (F.col("t._token") != "true") & F.col("d.lang").isin("en", "vi") & (F.col("t._token") == F.col("d._label"))
flag = (F.col("t._token") == "true") & (F.col("d.map_type") == "gg_bool") & (F.col("t.amenity_key") == F.col("d._raw"))
hit = t.join(dd, (F.col("t.source_name") == F.col("d.source_name")) & (F.col("t.sector") == F.col("d._dsector"))
             & (raw | lab | flag), "left")
keys = ["poi_id", "source_name", "source_id", "legacy_ws", "lang", "poi_name", "is_active", "sector",
        "value", "amenity_path", "amenity_key"]
st_all = (hit.groupBy(*[F.col(f"t.{k}").alias(k) for k in keys])
          .agg(F.max(F.col("d.enum_code").isNotNull().cast("int")).alias("matched"))).cache()
# Lần chạy 1 (mọi lang) cho 96% POI bị ảnh hưởng; nghi do nhãn ko/en của dòng không phải vi không khớp từ điển (chỉ khớp mã thô
# hoặc nhãn en/vi), dù cùng amenity đã khớp ở dòng vi. Bảng nghiệp vụ chỉ lấy LANGS; JSON giữ phân rã theo lang.
st = st_all.where(F.col("lang").isin(*LANGS))
dict_sectors = d.select(F.col("source_name"), F.col("_dsector").alias("sector")).distinct().withColumn("_sector_in_dict", F.lit(1))
um = (st.where("matched = 0").join(dict_sectors, ["source_name", "sector"], "left")
      .withColumn("reason", F.when(F.col("sector").isNull() | (F.col("sector") == ""), "SECTOR_BLANK")
                  .when(F.col("_sector_in_dict").isNull(), "SECTOR_NOT_IN_DICTIONARY")
                  .when(F.col("value") == "true", "FLAG_KEY_NOT_IN_DICTIONARY")
                  .otherwise("VALUE_NOT_IN_DICTIONARY"))).cache()

# T1. Giá trị amenity chưa map, gom theo nguồn + ngành + khoá + giá trị (bảng chính gửi nghiệp vụ).
t1 = (um.groupBy("source_name", "sector", "amenity_key", "amenity_path", "value", "reason")
      .agg(F.countDistinct("poi_id").alias("poi_n"), F.count("*").alias("occurrence_n"),
           F.array_sort(F.collect_set("lang")).alias("langs"),
           F.array_sort(F.collect_set("legacy_ws")).alias("legacy_ws"))
      .orderBy(F.desc("poi_n"), "source_name", "sector", "value"))
print("\n### T1. Giá trị amenity chưa map (nguồn, ngành, khoá, giá trị, lý do, số POI)")
display(t1.limit(TOP))

# T2. POI cũ bị ảnh hưởng: một dòng mỗi POI mới, kèm danh sách giá trị chưa map.
srv = (spark.table(SRV_AM).where("deleted_at IS NULL").groupBy("poi_id")
       .agg(F.count("*").alias("serving_amenity_rows")))
per_poi = (st.groupBy("poi_id", "source_name", "source_id").agg(
    F.first(F.when(F.col("lang") == "vi", F.col("poi_name")), True).alias("poi_name_vi"),
    F.first("sector", True).alias("sector"),
    F.max(F.col("is_active").cast("int")).alias("legacy_is_active"),
    F.array_sort(F.collect_set("legacy_ws")).alias("legacy_ws"),
    F.countDistinct(F.when(F.col("matched") == 1, F.concat_ws("=", "amenity_key", F.lower("value")))).alias("matched_value_n"),
    F.countDistinct(F.when(F.col("matched") == 0, F.concat_ws("=", "amenity_key", F.lower("value")))).alias("unmapped_value_n"),
    F.array_sort(F.collect_set(F.when(F.col("matched") == 0, F.concat_ws("=", "amenity_key", "value")))).alias("unmapped_values"))
    .where("unmapped_value_n > 0")
    .withColumn("poi_case", F.when(F.col("matched_value_n") == 0, "NO_VALUE_MAPPED").otherwise("PARTIAL"))
    .join(srv, "poi_id", "left").fillna({"serving_amenity_rows": 0}))
print("\n### T2. POI cũ bị ảnh hưởng (nguồn, ngành, số giá trị đã/chưa map, giá trị chưa map, số dòng amenity đang phục vụ)")
display(per_poi.orderBy(F.desc("unmapped_value_n")).limit(TOP))

# T3. Tổng hợp theo nguồn + ngành (nhìn nhanh mức độ thiếu của từng ngành).
t3 = (per_poi.groupBy("source_name", "sector", "poi_case").count()
      .groupBy("source_name", "sector").pivot("poi_case", ["NO_VALUE_MAPPED", "PARTIAL"]).sum("count").fillna(0)
      .orderBy("source_name", "sector"))
print("\n### T3. Số POI bị ảnh hưởng theo nguồn và ngành")
display(t3)

# T4. Ngành của POI cũ không có trong từ điển amenity (mọi giá trị của ngành này đều không map được).
t4 = (st.select("source_name", "sector", "poi_id").distinct().join(dict_sectors, ["source_name", "sector"], "left")
      .where("_sector_in_dict IS NULL").groupBy("source_name", "sector").agg(F.countDistinct("poi_id").alias("poi_n")))
print("\n### T4. Ngành không có trong từ điển amenity")
display(t4.orderBy(F.desc("poi_n")))

# JSON số đếm (không có tên/ID POI): chép phần này vào evidence/results/p14_amenity_unmapped.json.
out["langs_in_tables"] = list(LANGS)
out["all_lang"] = {
    "poi_with_values_by_lang": {r["lang"]: int(r["n"]) for r in st_all.groupBy("lang").agg(F.countDistinct("poi_id").alias("n")).collect()},
    "unmapped_occurrence_by_lang": {r["lang"]: int(r["count"]) for r in st_all.where("matched = 0").groupBy("lang").count().collect()},
    "affected_poi_by_lang": {r["lang"]: int(r["n"]) for r in st_all.where("matched = 0").groupBy("lang").agg(F.countDistinct("poi_id").alias("n")).collect()},
}
out["dictionary_version_latest"] = int(spark.sql(f"DESCRIBE HISTORY {DICT_FQ} LIMIT 1").collect()[0]["version"])
out["poi_with_values_n"] = st.select("poi_id").distinct().count()
out["affected_poi_n"] = per_poi.count()
out["affected_by_case"] = {r["poi_case"]: int(r["count"]) for r in per_poi.groupBy("poi_case").count().collect()}
out["affected_by_source"] = {r["source_name"]: int(r["count"]) for r in per_poi.groupBy("source_name").count().collect()}
out["affected_inactive_n"] = per_poi.where("legacy_is_active = 0").count()
out["unmapped_distinct_values_n"] = t1.count()
out["unmapped_occurrence_n"] = um.count()
out["unmapped_by_reason"] = {r["reason"]: int(r["count"]) for r in um.groupBy("reason").count().collect()}
out["unmapped_values_by_source"] = {r["source_name"]: int(r["count"]) for r in t1.groupBy("source_name").count().collect()}
out["sector_not_in_dictionary_n"] = t4.count()
out["sector_not_in_dictionary"] = {f"{r['source_name']}|{r['sector']}": int(r["poi_n"]) for r in t4.collect()}
st_all.unpersist()
um.unpersist()
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
