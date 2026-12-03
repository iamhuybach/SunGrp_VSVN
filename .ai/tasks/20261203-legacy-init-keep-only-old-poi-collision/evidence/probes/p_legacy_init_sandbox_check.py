# Check gld_init_* after NB_SETUP_GLD_INIT_LEGACY_POI. Read-only.
# Fabric DEV. Pins are the RUN pins. Paste the RESULT line into
# evidence/results/p_legacy_init_sandbox_check.txt.
# Counts only. No names, review text, or URLs.

import json

from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, StringType
from pyspark.sql.window import Window

WS = "sgr_visitvn_dev"
OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo"
GOLD = WS + ".lh_vv_gold.dbo"
DICT_FQ = WS + ".lh_vv_silver.dbo.ref_dictionary_amenities"
PINS = {
    "poi_master": 1597,
    "poi_detail": 799,
    "poi_review": 145,
    "poi_rating": 134,
}
INFO = GOLD + ".gld_init_srv_poi_info"
ML = GOLD + ".gld_init_srv_poi_multi_lang"
REV = GOLD + ".gld_init_srv_poi_review"
MEDIA = GOLD + ".gld_init_srv_poi_media_gallery"
AMENITY = GOLD + ".gld_init_srv_poi_amenity"
MAP = GOLD + ".gld_init_poi_legacy_id_map"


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


def live(fq):
    return spark.table(fq).where(F.col("deleted_at").isNull())


def dup_n(df, keys):
    return df.groupBy(*keys).count().where("count > 1").count()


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
ok_id = F.col("source_id").isNotNull() & (F.trim(F.col("source_id")) != F.lit(""))
mapped = (
    pm.withColumn(
        "source_name",
        F.when(F.col("ingestion_source") == F.lit("google"), F.lit("google"))
        .when(F.col("ingestion_source") == F.lit("partner_portal"), F.lit("partner")),
    )
    .withColumn(
        "poi_id_new",
        F.when(ok_id & (F.col("source_name") == F.lit("google")), uuid_md5(F.lit("google"), F.col("source_id")))
        .when(ok_id & (F.col("source_name") == F.lit("partner")), uuid_md5(F.col("source_id"), F.lit("partner"))),
    )
    .where(F.col("poi_id_new").isNotNull())
    .select(
        F.col("poi_id").alias("legacy_poi_id"),
        "lang",
        "created_at",
        "business_sector",
        "poi_name",
        "district",
        "source_name",
        F.col("poi_id_new").alias("poi_id"),
    )
)
vi = mapped.where(F.col("lang") == F.lit("vi"))
vi_order = Window.partitionBy("poi_id").orderBy(
    F.col("created_at").desc_nulls_last(), F.col("legacy_poi_id").desc()
)
ranked_vi = vi.withColumn("_rn", F.row_number().over(vi_order))
winners = ranked_vi.where(F.col("_rn") == 1).select(
    "legacy_poi_id",
    "poi_id",
    "source_name",
    F.col("business_sector").alias("win_sector"),
    F.col("poi_name").alias("win_name"),
    F.col("district").alias("win_district"),
)
losers = ranked_vi.where(F.col("_rn") > 1).select("legacy_poi_id")
kept = mapped.join(losers, "legacy_poi_id", "left_anti")
info = live(INFO)
info_mismatch_n = (
    info.join(winners, "poi_id", "inner")
    .where(
        ~F.col("business_sector").eqNullSafe(F.col("win_sector"))
        | ~F.col("poi_name").eqNullSafe(F.col("win_name"))
        | ~F.col("district").eqNullSafe(F.col("win_district"))
    )
    .count()
)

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
        F.col("rt.rating_overall").alias("rating_overall"),
        F.col("rt.rating_count").alias("rating_count"),
    )
    .dropDuplicates()
)
rev_order = Window.partitionBy("review_id").orderBy(
    F.col("rating_count").desc_nulls_last(), F.col("rating_overall").desc_nulls_last()
)
picked = (
    rev.withColumn("_rk", F.rank().over(rev_order))
    .where(F.col("_rk") == 1)
    .drop("_rk")
    .groupBy("review_id")
    .agg(F.max("rating_count").alias("picked_count"))
)
stored_review = live(REV).where(F.col("load_origin") == F.lit("LEGACY_INIT")).alias("s")
review_rating_mismatch_n = (
    stored_review.join(picked.alias("p"), F.col("s.review_id") == F.col("p.review_id"), "inner")
    .where(~F.col("s.rating_count").eqNullSafe(F.col("p.picked_count")))
    .count()
)

detail = pinned("poi_detail").select(F.col("poi_id").alias("legacy_poi_id"), "poi_media_json")
media_schema = (
    "STRUCT<cover:STRUCT<media_id:STRING,blob_url:STRING>,"
    "gallery:ARRAY<STRUCT<media_id:STRING,blob_url:STRING>>>"
)
parsed = (
    detail.join(winners, detail["legacy_poi_id"] == winners["legacy_poi_id"], "inner")
    .select(winners["poi_id"].alias("poi_id"), F.from_json("poi_media_json", media_schema).alias("parsed"))
)
cover_ids = parsed.select(
    "poi_id", F.col("parsed.cover.media_id").alias("media_id")
).where(F.col("media_id").isNotNull())
gallery_ids = parsed.select(
    "poi_id", F.explode_outer("parsed.gallery").alias("g")
).select("poi_id", F.col("g.media_id").alias("media_id")).where(F.col("media_id").isNotNull())
both = cover_ids.intersect(gallery_ids)
stored_media = live(MEDIA)
media_bad_n = (
    both.join(stored_media, ["poi_id", "media_id"], "left")
    .where(F.col("is_cover").isNull() | (F.col("is_cover") != F.lit(True)))
    .select("poi_id", "media_id")
    .dropDuplicates()
    .count()
)

enum_udf = F.udf(amenity_enum_values, ArrayType(StringType()))
sector = pm.where(F.col("lang") == F.lit("vi")).select(
    F.col("poi_id").alias("legacy_poi_id"), "business_sector"
)
winners_src = winners.select("legacy_poi_id", "poi_id", "source_name")
enums = (
    pinned("poi_detail").select(F.col("poi_id").alias("legacy_poi_id"), "amenities_json")
    .join(winners_src, "legacy_poi_id", "inner")
    .join(sector, "legacy_poi_id", "left")
    .select(
        "poi_id",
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
dropped = (
    hit.withColumn(
        "_labels_n",
        F.size(F.collect_set(F.struct("amenity", "amenity_en", "amenity_vi")).over(am_w)),
    )
    .where(F.col("_labels_n") > 1)
    .select(*am_key)
    .dropDuplicates()
)
amenity_dropped_present_n = dropped.join(live(AMENITY), am_key, "inner").count()

checks = {
    "dup_map_n": dup_n(spark.table(MAP), ["legacy_poi_id"]),
    "dup_info_n": dup_n(info, ["poi_id"]),
    "dup_ml_n": dup_n(live(ML), ["poi_id", "lang"]),
    "dup_review_n": dup_n(live(REV), ["review_id"]),
    "dup_media_n": dup_n(stored_media, ["poi_id", "media_id"]),
    "dup_amenity_n": dup_n(live(AMENITY), am_key),
    "info_live_n": info.count(),
    "ml_live_n": live(ML).count(),
    "info_vi_mismatch_n": info_mismatch_n,
    "review_rating_mismatch_n": review_rating_mismatch_n,
    "media_cover_gallery_bad_n": media_bad_n,
    "amenity_dropped_present_n": amenity_dropped_present_n,
}
expect_zero = [
    "dup_map_n", "dup_info_n", "dup_ml_n", "dup_review_n", "dup_media_n", "dup_amenity_n",
    "info_vi_mismatch_n", "review_rating_mismatch_n", "media_cover_gallery_bad_n",
    "amenity_dropped_present_n",
]
fail = [name for name in expect_zero if checks[name] != 0]
fail += [name for name, expected in (("info_live_n", 26799), ("ml_live_n", 70332)) if checks[name] != expected]
print("RESULT " + json.dumps({"checks": checks, "fail": fail}, sort_keys=True))
