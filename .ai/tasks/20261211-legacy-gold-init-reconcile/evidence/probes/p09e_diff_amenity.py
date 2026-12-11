# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold và lh_vv_silver. Chỉ đọc.
# Mục đích: so chi tiết poi_detail.amenities_json (gold cũ, MỌI lang) với gld_init_srv_poi_amenity:
#   phân loại từng POI (không có dòng vi / ngành rỗng / JSON không có giá trị / không giá trị nào khớp từ điển /
#   khớp một phần / khớp hết), giá trị chỉ có ở dòng en/ko (notebook chỉ đọc dòng vi), top giá trị không khớp từ điển,
#   và so tập khoá kỳ vọng với bảng mới. Cách khớp giống NB_SETUP_LEGACY_GOLD_POI (mã thô / nhãn en-vi / cờ true theo
#   khoá lá). display() chỉ để xem trên Fabric. Chỉ chép JSON số đếm in cuối cell vào evidence/results/p09e_diff_amenity.json.
import json
from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, StringType

SAMPLE = 20
G = "lh_vv_gold.dbo"
PINS = {"poi_detail": 799, "poi_master": 1598}
DICT_FQ, DICT_PIN = "lh_vv_silver.dbo.slv_ref_dictionary_amenities", 1


def old(t):
    return spark.sql(f"SELECT * FROM {G}.{t} VERSION AS OF {PINS[t]}")


def show(title, df, n=SAMPLE):
    print(f"\n### {title}")
    display(df.limit(n))


def dist(df, col):
    return {str(r[0]): int(r[1]) for r in df.groupBy(col).count().collect()}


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
MAP = spark.table(f"{G}.gld_init_poi_legacy_id_map").select("legacy_poi_id", "lang", "poi_id", "source_name")
pm = old("poi_master").select(F.col("poi_id").alias("legacy_poi_id"), "business_sector")
det = (old("poi_detail").select(F.col("poi_id").alias("legacy_poi_id"), "amenities_json")
       .join(MAP, "legacy_poi_id", "inner").join(pm, "legacy_poi_id", "left"))
tok = (det.select("poi_id", "lang", "source_name", "business_sector", F.explode_outer(enum_udf("amenities_json")).alias("_pair"))
       .select("poi_id", "lang", "source_name", F.lower(F.trim("business_sector")).alias("_sector"),
               F.lower(F.trim(F.split("_pair", "\u001f").getItem(0))).alias("_token"),
               F.lower(F.trim(F.split("_pair", "\u001f").getItem(1))).alias("_path")))
D = spark.sql(f"SELECT * FROM {DICT_FQ} VERSION AS OF {DICT_PIN}").where("deleted_at IS NULL AND NOT is_category")
d = D.select("source_name", "map_type", "enum_group_code", "enum_code", "lang",
             F.lower(F.trim("business_sector_code")).alias("_dsector"), F.lower(F.trim("enum_map_value")).alias("_raw"),
             F.lower(F.trim("enum_label")).alias("_label"))
t, dd = tok.where("_token IS NOT NULL").alias("t"), d.alias("d")
raw = (F.col("t._token") != "true") & (F.col("d.map_type") != "gg_bool") & (F.col("t._token") == F.col("d._raw"))
lab = (F.col("t._token") != "true") & F.col("d.lang").isin("en", "vi") & (F.col("t._token") == F.col("d._label"))
flag = (F.col("t._token") == "true") & (F.col("d.map_type") == "gg_bool") & (
    F.element_at(F.split(F.col("t._path"), "\\."), -1) == F.col("d._raw"))
hit = t.join(dd, (F.col("t.source_name") == F.col("d.source_name")) & (F.col("t._sector") == F.col("d._dsector"))
             & (raw | lab | flag), "left")
tm = hit.select(F.col("t.poi_id").alias("poi_id"), F.col("t.lang").alias("lang"), F.col("t.source_name").alias("source_name"),
                F.col("t._sector").alias("_sector"), F.col("t._token").alias("_token"), F.col("t._path").alias("_path"),
                F.col("d.enum_group_code").alias("eg"), F.col("d.enum_code").alias("ec"))
tok_status = tm.groupBy("poi_id", "lang", "source_name", "_sector", "_token", "_path").agg(
    F.max(F.col("ec").isNotNull().cast("int")).alias("_matched"))

# Phân loại POI theo dòng vi (dòng notebook dùng)
vi = tok.where("lang = 'vi'")
poi_vi = vi.groupBy("poi_id").agg(F.first("_sector", True).alias("_sector"), F.count("_token").alias("tok_n"))
poi_m = tok_status.where("lang = 'vi'").groupBy("poi_id").agg(F.sum("_matched").alias("m_n"), F.count("*").alias("t_n"))
pois = MAP.select("poi_id").distinct().join(poi_vi, "poi_id", "left").join(poi_m, "poi_id", "left")
new = spark.table(f"{G}.gld_init_srv_poi_amenity")
new_poi = new.select("poi_id").distinct().withColumn("_in_new", F.lit(1))
pois = pois.join(new_poi, "poi_id", "left").withColumn("_case",
    F.when(F.col("tok_n").isNull(), "NO_VI_ROW")
     .when(F.col("_sector").isNull() | (F.col("_sector") == ""), "SECTOR_BLANK")
     .when(F.col("tok_n") == 0, "JSON_NO_VALUES")
     .when(F.coalesce(F.col("m_n"), F.lit(0)) == 0, "NO_VALUE_MATCHES_DICTIONARY")
     .when(F.col("m_n") < F.col("t_n"), "PARTIAL_MATCH")
     .otherwise("ALL_MATCH"))
out = {"reasons": {
    "NO_VI_ROW": "POI không có dòng vi -> notebook không đọc amenity",
    "SECTOR_BLANK": "dòng vi có business_sector rỗng -> bỏ",
    "JSON_NO_VALUES": "amenities_json rỗng / không có enum / cờ true",
    "NO_VALUE_MATCHES_DICTIONARY": "có giá trị nhưng không giá trị nào khớp từ điển cùng source_name + ngành",
    "PARTIAL_MATCH": "một phần giá trị không khớp từ điển (phần không khớp không tạo dòng)",
    "non_vi_only_values": "giá trị chỉ có ở dòng en/ko -> không được đọc",
}}
out["poi_case"] = dist(pois, "_case")
out["poi_case_in_new"] = {f"{r['_case']}|{'in_new' if r['_in_new'] else 'not_in_new'}": int(r["count"])
                          for r in pois.groupBy("_case", "_in_new").count().collect()}
out["poi_case_by_source_sector"] = {f"{r['source_name']}|{r['_sector']}|{r['_case']}": int(r["count"]) for r in
                                    pois.join(MAP.select("poi_id", "source_name").distinct(), "poi_id", "left")
                                        .groupBy("source_name", "_sector", "_case").count().collect()}
for cs in ("JSON_NO_VALUES", "NO_VALUE_MATCHES_DICTIONARY", "SECTOR_BLANK", "NO_VI_ROW"):
    show(f"POI case {cs}", pois.where(F.col("_case") == cs).select("poi_id", "_sector", "tok_n", "m_n"))

# Giá trị không khớp từ điển (dòng vi)
um = tok_status.where("lang = 'vi' AND _matched = 0").withColumn("_leaf", F.element_at(F.split("_path", "\\."), -1))
top = um.groupBy("source_name", "_sector", "_token", "_leaf").agg(F.countDistinct("poi_id").alias("poi_n")).orderBy(F.desc("poi_n"))
out["unmatched_value_n"] = um.count()
out["unmatched_distinct_values_n"] = top.count()
out["unmatched_top20"] = [r.asDict() for r in top.limit(20).collect()]
show("Top giá trị không khớp từ điển (source, ngành, giá trị, khoá lá, số POI)", top, 50)
show("Ngành của POI không có trong từ điển amenity", pois.select("_sector").distinct()
     .join(d.select(F.col("_dsector").alias("_sector")).distinct(), "_sector", "left_anti"), 50)

# Giá trị chỉ có ở dòng en/ko
vi_set = tok.where("lang = 'vi' AND _token IS NOT NULL").select("poi_id", "_token", "_path").distinct()
non_vi = tok.where("lang <> 'vi' AND _token IS NOT NULL").select("poi_id", "_token", "_path").distinct()
nv_only = non_vi.join(vi_set, ["poi_id", "_token", "_path"], "left_anti")
out["non_vi_only_values"] = {"value_n": nv_only.count(), "poi_n": nv_only.select("poi_id").distinct().count()}
show("Giá trị amenity chỉ có ở dòng en/ko (không được đọc)", nv_only)

# Khoá kỳ vọng (dòng vi khớp từ điển, mở ra mọi lang của từ điển) so với bảng mới
exp = (tm.where("lang = 'vi' AND ec IS NOT NULL").select("poi_id", "_sector", "eg", "ec").distinct()
       .join(D.select(F.lower(F.trim("business_sector_code")).alias("_sector"), F.col("enum_group_code").alias("eg"),
                      F.col("enum_code").alias("ec"), "lang").distinct(), ["_sector", "eg", "ec"])
       .select("poi_id", F.col("eg").alias("amenity_group"), F.col("ec").alias("amenity"), "lang").distinct())
gcol, acol = ("amenity_group", "amenity") if "amenity" in new.columns else ("enum_group_code", "enum_code")
nk = new.select("poi_id", F.col(gcol).alias("amenity_group"), F.col(acol).alias("amenity"), "lang")
full = exp.withColumn("_e", F.lit(1)).join(nk.withColumn("_n", F.lit(1)), ["poi_id", "amenity_group", "amenity", "lang"], "full_outer")
out["keys"] = {"expected_n": exp.count(), "new_n": nk.count(), "expected_only": full.where("_n IS NULL").count(),
               "new_only": full.where("_e IS NULL").count()}
show("Khoá kỳ vọng thiếu ở mới (label_drop hoặc khác biệt)", full.where("_n IS NULL"))
show("Khoá ở mới không có trong kỳ vọng", full.where("_e IS NULL"))
for c in ("category_group", "category_group_label"):
    if c in new.columns:
        out[f"{c}_null_n"] = new.where(F.col(c).isNull()).count()

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
