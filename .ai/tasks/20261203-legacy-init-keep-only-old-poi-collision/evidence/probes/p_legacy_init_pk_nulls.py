# Probe: p_legacy_init_pk_nulls
# Task: 20261203-legacy-init-keep-only-old-poi-collision
# Finding: SQL-001. Read-only Fabric DEV cell.
# Pins match evidence/results/p_legacy_init_same_key_payload.txt.
# Dictionary: sgr_visitvn_dev.lh_vv_silver.dbo.ref_dictionary_amenities, current table.
# Paste stdout into evidence/results/p_legacy_init_pk_nulls.txt.
# Counts only. No review text, names, or URLs.

import json

from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, StringType
from pyspark.sql.window import Window

OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo"
DICT_FQ = "sgr_visitvn_dev.lh_vv_silver.dbo.ref_dictionary_amenities"
PINS = {
    "poi_master": 1597,
    "poi_detail": 799,
    "poi_enrichment_display": 837,
    "poi_review": 145,
    "poi_rating": 134,
    "ai_enriched_poi": 2709,
}


def quote_name(fq_name):
    return ".".join("`" + part + "`" for part in fq_name.split("."))


def uuid_md5(*cols):
    parts = [F.col(c) if isinstance(c, str) else c for c in cols]
    return F.regexp_replace(
        F.md5(F.concat(*parts)),
        r"^(.{8})(.{4})(.{4})(.{4})(.{12})$",
        "$1-$2-$3-$4-$5",
    )


def pinned(table):
    return spark.sql(
        "SELECT * FROM " + quote_name(OLD + "." + table) + " VERSION AS OF " + str(PINS[table])
    )


def amenity_enum_values(raw):
    if raw is None:
        return []
    text = str(raw).strip()
    if not text:
        return []
    try:
        node = json.loads(text)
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
                child_path = path + "." + key if path else key
                if child is True:
                    add("true", child_path)
                else:
                    walk(child, child_path)
        elif isinstance(value, list):
            for child in value:
                walk(child, path)

    walk(node, "")
    return list(dict.fromkeys(found))


pm = pinned("poi_master")
source_name = (
    F.when(F.col("legacy_ingestion_source") == F.lit("google"), F.lit("google"))
    .when(F.col("legacy_ingestion_source") == F.lit("partner_portal"), F.lit("partner"))
)
source_id = F.col("source_id")
ok = source_id.isNotNull() & (F.trim(source_id) != F.lit(""))
new_id = (
    F.when(ok & (source_name == F.lit("google")), uuid_md5(F.lit("google"), source_id))
    .when(ok & (source_name == F.lit("partner")), uuid_md5(source_id, F.lit("partner")))
)
mapped = (
    pm.select(
        F.col("poi_id").alias("legacy_poi_id"),
        "lang",
        F.col("ingestion_source").alias("legacy_ingestion_source"),
        "source_id",
        "created_at",
    )
    .withColumn("source_name", source_name)
    .withColumn("poi_id", new_id)
    .where(F.col("poi_id").isNotNull())
)
vi = mapped.where(F.col("lang") == F.lit("vi")).select(
    "legacy_poi_id", F.col("poi_id").alias("_new"), "source_name", "created_at"
)
vi_order = Window.partitionBy("_new").orderBy(
    F.col("created_at").desc_nulls_last(), F.col("legacy_poi_id").desc()
)
ranked = vi.withColumn("_rn", F.row_number().over(vi_order))
winners = ranked.where(F.col("_rn") == 1).select(
    F.col("legacy_poi_id").alias("poi_id"), F.col("_new"), "source_name"
)
losers = ranked.where(F.col("_rn") > 1).select(F.col("legacy_poi_id"))
kept = mapped.join(losers, "legacy_poi_id", "left_anti")

rating = pinned("poi_rating").select(
    F.col("poi_id").alias("legacy_poi_id"),
    F.col("overall").cast("decimal(4,2)").alias("rating_overall"),
    F.col("total_reviews").cast("bigint").alias("rating_count"),
)
rev = (
    pinned("poi_review").alias("rv")
    .join(kept.alias("m"), F.col("rv.poi_id") == F.col("m.legacy_poi_id"), "inner")
    .join(rating.alias("rt"), F.col("rv.poi_id") == F.col("rt.legacy_poi_id"), "left")
    .select(
        F.col("rv.review_id").alias("review_id"),
        F.col("m.poi_id").alias("poi_id"),
        F.col("rt.rating_overall").alias("rating_overall"),
        F.col("rt.rating_count").alias("rating_count"),
    )
    .dropDuplicates()
)
rev_order = Window.partitionBy("review_id").orderBy(
    F.col("rating_count").desc_nulls_last(), F.col("rating_overall").desc_nulls_last()
)
rev_src = rev.withColumn("_rk", F.rank().over(rev_order)).where(F.col("_rk") == 1).drop("_rk")
review_id_null_n = rev_src.where(F.col("review_id").isNull()).count()

enum_udf = F.udf(amenity_enum_values, ArrayType(StringType()))
detail = pinned("poi_detail").select(F.col("poi_id").alias("legacy_poi_id"), "amenities_json")
sector = pm.where(F.col("lang") == F.lit("vi")).select(
    F.col("poi_id").alias("legacy_poi_id"), "business_sector"
)
enums = (
    detail.join(winners, detail["legacy_poi_id"] == winners["poi_id"], "inner")
    .join(sector, "legacy_poi_id", "left")
    .select(
        F.col("_new").alias("poi_id"),
        "source_name",
        "business_sector",
        F.explode(enum_udf("amenities_json")).alias("_pair"),
    )
    .where(
        F.col("source_name").isNotNull()
        & F.col("business_sector").isNotNull()
        & (F.trim("business_sector") != F.lit(""))
    )
    .select(
        "poi_id",
        "source_name",
        "business_sector",
        F.lower(F.trim(F.split(F.col("_pair"), "\u001f").getItem(0))).alias("_token"),
        F.lower(F.trim(F.split(F.col("_pair"), "\u001f").getItem(1))).alias("_path"),
    )
)
dictionary = (
    spark.table(DICT_FQ)
    .where(F.col("is_active").cast("string").isin("true", "1"))
    .select(
        "source_name", "business_sector", "amenity_group", "amenity_raw",
        "amenity", "amenity_en", "amenity_vi",
        F.lower(F.trim("business_sector")).alias("_sector"),
        F.lower(F.trim("amenity_raw")).alias("_raw"),
        F.lower(F.trim("amenity_en")).alias("_en"),
        F.lower(F.trim("amenity_vi")).alias("_vi"),
    )
)
label = (F.col("e._token") != F.lit("true")) & (
    (F.col("e._token") == F.col("d._raw"))
    | (F.col("e._token") == F.col("d._en"))
    | (F.col("e._token") == F.col("d._vi"))
)
flag = (F.col("e._token") == F.lit("true")) & (F.col("e._path") == F.col("d._raw"))
hit = (
    enums.alias("e")
    .join(
        dictionary.alias("d"),
        (F.col("e.source_name") == F.col("d.source_name"))
        & (F.lower(F.trim(F.col("e.business_sector"))) == F.col("d._sector"))
        & (label | flag),
        "inner",
    )
    .select(
        F.col("e.poi_id").alias("poi_id"),
        F.col("d.business_sector").alias("business_sector"),
        F.col("d.amenity_group").alias("amenity_group"),
        F.col("d.amenity_raw").alias("amenity_raw"),
        F.col("d.amenity").alias("amenity"),
        F.col("d.amenity_en").alias("amenity_en"),
        F.col("d.amenity_vi").alias("amenity_vi"),
    )
)
am_key = ["poi_id", "business_sector", "amenity_group", "amenity_raw"]
am_w = Window.partitionBy(*am_key)
hit = hit.withColumn(
    "_labels_n", F.size(F.collect_set(F.struct("amenity", "amenity_en", "amenity_vi")).over(am_w))
)
am_src = hit.where(F.col("_labels_n") == 1).drop("_labels_n").dropDuplicates()
amenity_nulls = {name: am_src.where(F.col(name).isNull()).count() for name in am_key}
amenity_pk_null_n = am_src.where(
    F.col("poi_id").isNull()
    | F.col("business_sector").isNull()
    | F.col("amenity_group").isNull()
    | F.col("amenity_raw").isNull()
).count()
print("RESULT " + json.dumps({
    "review_id_null_n": review_id_null_n,
    "amenity_pk_null_n": amenity_pk_null_n,
    "amenity_nulls": amenity_nulls,
}, sort_keys=True))
