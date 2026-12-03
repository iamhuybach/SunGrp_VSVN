# Probe: p_legacy_init_same_key_payload
# Task: 20261203-legacy-init-keep-only-old-poi-collision
# Decision: D-06 and the media half of D-07.
# Environment: one Fabric DEV PySpark notebook cell. Read-only.
# Sources: sgr_visitvn_prd_batch.lh_vv_gold.dbo at the pinned versions below,
# and sgr_visitvn_dev.lh_vv_silver.dbo.ref_dictionary_amenities
# (docs/context/mapping_legacy_gold_to_gld_srv.md section 4).
# Paste the printed text into
# .ai/tasks/20261203-legacy-init-keep-only-old-poi-collision/evidence/results/p_legacy_init_same_key_payload.txt
# Limits: counts, pin versions, and at most 50 identifier keys. No names,
# addresses, review text, URLs, secrets, or a production extract.

import json

from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, StringType
from pyspark.sql.window import Window

OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo"
DICT_FQ = "sgr_visitvn_dev.lh_vv_silver.dbo.ref_dictionary_amenities"
TABLES = (
    "poi_master",
    "poi_enrichment_display",
    "poi_detail",
    "poi_review",
    "poi_rating",
    "ai_enriched_poi",
)


def quote_name(fq_name):
    return ".".join("`" + part + "`" for part in fq_name.split("."))


def uuid_md5(*cols):
    parts = [F.col(c) if isinstance(c, str) else c for c in cols]
    return F.regexp_replace(
        F.md5(F.concat(*parts)),
        r"^(.{8})(.{4})(.{4})(.{4})(.{12})$",
        "$1-$2-$3-$4-$5",
    )


def pin_version(table):
    row = spark.sql("DESCRIBE HISTORY " + quote_name(OLD + "." + table) + " LIMIT 1").first()
    return int(row["version"])


def pinned(table, version):
    return spark.sql(
        "SELECT * FROM " + quote_name(OLD + "." + table) + " VERSION AS OF " + str(int(version))
    )


def payload_hash(cols):
    pieces = [F.coalesce(F.col(name).cast("string"), F.lit("\u0000")) for name in cols]
    return F.sha2(F.concat_ws("\u001f", *pieces), 256)


def multi_keys(df, keys, cols):
    grouped = df.groupBy(*keys).agg(F.countDistinct(payload_hash(cols)).alias("n"))
    return grouped.where(F.col("n") > 1)


PINS = {
    "ai_enriched_poi": 2709,
    "poi_detail": 799,
    "poi_enrichment_display": 837,
    "poi_master": 1597,
    "poi_rating": 134,
    "poi_review": 145,
}
print("PINS " + json.dumps(PINS, sort_keys=True))

pm = pinned("poi_master", PINS["poi_master"])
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
        "poi_name",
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
    F.col("legacy_poi_id"), F.col("_new").alias("poi_id"), "source_name"
)
losers = ranked.where(F.col("_rn") > 1).select("legacy_poi_id")
kept = mapped.join(losers, "legacy_poi_id", "left_anti")

detail = pinned("poi_detail", PINS["poi_detail"]).select(
    F.col("poi_id").alias("legacy_poi_id"),
    "poi_address_json",
    "poi_contact_json",
    "poi_opening_hours_json",
    "poi_media_json",
    "amenities_json",
)
detail_cols = [
    "full_address", "street", "ward", "city", "country_code", "postal_code", "lat", "lng",
    "phone", "email", "website_url", "periods_json", "is_24_7", "holiday_exceptions",
    "cover_id", "cover_blob_url",
]


def j(col, path):
    return F.get_json_object(F.col(col), path)


detail_rows = (
    detail.join(winners, "legacy_poi_id", "inner")
    .select(
        "poi_id",
        j("poi_address_json", "$.full_address").alias("full_address"),
        j("poi_address_json", "$.address_line1").alias("street"),
        j("poi_address_json", "$.ward").alias("ward"),
        j("poi_address_json", "$.city").alias("city"),
        j("poi_address_json", "$.country_code").alias("country_code"),
        j("poi_address_json", "$.postal_code").alias("postal_code"),
        j("poi_address_json", "$.lat").alias("lat"),
        j("poi_address_json", "$.lng").alias("lng"),
        j("poi_contact_json", "$.phone").alias("phone"),
        j("poi_contact_json", "$.email").alias("email"),
        j("poi_contact_json", "$.website_url").alias("website_url"),
        j("poi_opening_hours_json", "$.periods_json").alias("periods_json"),
        j("poi_opening_hours_json", "$.is_24_7").alias("is_24_7"),
        F.when(
            F.col("source_name") == F.lit("partner"),
            j("poi_opening_hours_json", "$.holiday_exceptions_json"),
        ).alias("holiday_exceptions"),
        j("poi_media_json", "$.cover.media_id").alias("cover_id"),
        j("poi_media_json", "$.cover.blob_url").alias("cover_blob_url"),
    )
)
rating_rows = (
    pinned("poi_rating", PINS["poi_rating"])
    .select(F.col("poi_id").alias("legacy_poi_id"), F.col("total_reviews").cast("string").alias("total_reviews"))
    .join(winners, "legacy_poi_id", "inner")
    .select("poi_id", "total_reviews")
)

display = pinned("poi_enrichment_display", PINS["poi_enrichment_display"])
ml_rows = (
    display.join(kept, display["poi_id"] == kept["legacy_poi_id"], "inner")
    .where(kept["lang"].isNotNull())
    .select(
        kept["poi_id"].alias("poi_id"),
        kept["lang"].alias("lang"),
        kept["source_name"].alias("source_name"),
        kept["poi_name"].alias("poi_name"),
        display["description"].alias("description"),
        display["time_to_spend"].alias("time_to_spend"),
        display["best_time"].alias("best_time"),
        display["cost"].alias("cost"),
        display["experiences"].alias("experience"),
    )
)
ai = pinned("ai_enriched_poi", PINS["ai_enriched_poi"]).select(
    F.col("poi_id").alias("legacy_poi_id"),
    F.col("lang").alias("ai_lang"),
    "story",
    F.col("local_tips_or_neighborhood").alias("local_tips"),
    F.col("ref_review_summary").alias("review_summary"),
)
ml_rows = ml_rows.join(
    ai.join(kept, "legacy_poi_id", "inner")
    .where(F.col("ai_lang") == kept["lang"])
    .select(kept["poi_id"].alias("poi_id"), kept["lang"].alias("lang"), "story", "local_tips", "review_summary"),
    ["poi_id", "lang"],
    "left",
)

rating = pinned("poi_rating", PINS["poi_rating"]).select(
    F.col("poi_id").alias("legacy_poi_id"),
    F.col("overall").cast("string").alias("rating_overall"),
    F.col("total_reviews").cast("string").alias("rating_count"),
)
reviews = (
    pinned("poi_review", PINS["poi_review"]).alias("rv")
    .join(kept.alias("m"), F.col("rv.poi_id") == F.col("m.legacy_poi_id"), "inner")
    .join(rating.alias("rt"), F.col("rv.poi_id") == F.col("rt.legacy_poi_id"), "left")
    .select(
        F.col("rv.review_id").alias("review_id"),
        F.col("m.poi_id").alias("poi_id"),
        F.col("rt.rating_overall").alias("rating_overall"),
        F.col("rt.rating_count").alias("rating_count"),
        F.col("rv.title").alias("title"),
        F.col("rv.review_text").alias("review_text"),
        F.col("rv.rating").cast("string").alias("rating"),
        F.col("rv.review_date").cast("string").alias("review_date"),
        F.col("rv.reviewer_name").alias("author_name"),
        F.coalesce(F.col("rv.source"), F.col("m.source_name")).alias("source_name"),
    )
)

media_schema = (
    "STRUCT<cover:STRUCT<media_id:STRING,blob_url:STRING>,"
    "gallery:ARRAY<STRUCT<media_id:STRING,blob_url:STRING>>>"
)
parsed = detail.join(winners, "legacy_poi_id", "inner").select(
    "poi_id", "source_name", F.from_json("poi_media_json", media_schema).alias("parsed")
)
cover = parsed.select(
    "poi_id",
    "source_name",
    F.col("parsed.cover.media_id").alias("media_id"),
    F.col("parsed.cover.blob_url").alias("blob_url"),
    F.lit(True).alias("is_cover"),
).where(F.col("media_id").isNotNull())
gallery = parsed.select("poi_id", "source_name", F.explode_outer("parsed.gallery").alias("g")).select(
    "poi_id",
    "source_name",
    F.col("g.media_id").alias("media_id"),
    F.col("g.blob_url").alias("blob_url"),
    F.lit(False).alias("is_cover"),
).where(F.col("media_id").isNotNull())
media_rows = cover.unionByName(gallery)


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


enum_udf = F.udf(amenity_enum_values, ArrayType(StringType()))
sector = (
    pm.where(F.col("lang") == F.lit("vi"))
    .select(F.col("poi_id").alias("legacy_poi_id"), "business_sector")
)
enums = (
    detail.select("legacy_poi_id", "amenities_json")
    .join(winners, "legacy_poi_id", "inner")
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
        "source_name",
        "business_sector",
        "amenity_group",
        "amenity_raw",
        "amenity",
        "amenity_en",
        "amenity_vi",
        "service_flags",
        F.lower(F.trim("business_sector")).alias("_sector"),
        F.lower(F.trim("amenity_raw")).alias("_raw"),
    )
)
label = (F.col("e._token") != F.lit("true")) & (
    (F.col("e._token") == F.col("d._raw"))
    | (F.col("e._token") == F.lower(F.trim(F.col("d.amenity_en"))))
    | (F.col("e._token") == F.lower(F.trim(F.col("d.amenity_vi"))))
)
flag = (F.col("e._token") == F.lit("true")) & (F.col("e._path") == F.col("d._raw"))
amenity_rows = (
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
        F.col("d.service_flags").alias("service_flags"),
    )
)

checks = [
    ("detail_vi_winner", detail_rows, ["poi_id"], detail_cols),
    ("rating_vi_winner", rating_rows, ["poi_id"], ["total_reviews"]),
    (
        "multi_lang",
        ml_rows,
        ["poi_id", "lang"],
        [
            "source_name", "poi_name", "description", "time_to_spend", "best_time",
            "cost", "experience", "story", "local_tips", "review_summary",
        ],
    ),
    (
        "review",
        reviews,
        ["review_id"],
        [
            "poi_id", "rating_overall", "rating_count", "title", "review_text",
            "rating", "review_date", "author_name", "source_name",
        ],
    ),
    (
        "amenity",
        amenity_rows,
        ["poi_id", "business_sector", "amenity_group", "amenity_raw"],
        ["amenity", "amenity_en", "amenity_vi", "service_flags"],
    ),
    ("media", media_rows, ["poi_id", "media_id"], ["blob_url", "source_name", "is_cover"]),
]

rows = []
samples = []
for name, frame, keys, cols in checks:
    bad = multi_keys(frame, keys, cols)
    rows.append((name, int(frame.select(*keys).distinct().count()), int(bad.count())))
    id_cols = [F.col(key).cast("string").alias(key) for key in keys]
    picked = bad.select(*id_cols, F.col("n").alias("payload_n")).orderBy(*keys).limit(50)
    for item in picked.collect():
        samples.append((name, json.dumps({key: item[key] for key in keys}, ensure_ascii=True), int(item["payload_n"])))

result = spark.createDataFrame(rows, ["metric", "keys_n", "multi_payload_n"])
result.show(20, truncate=False)
print("RESULT " + json.dumps(
    [{"metric": metric, "keys_n": keys_n, "multi_payload_n": multi} for metric, keys_n, multi in rows],
    sort_keys=True,
))
print("SAMPLES " + json.dumps(
    [{"metric": metric, "key": key, "payload_n": payload_n} for metric, key, payload_n in samples],
    ensure_ascii=True,
))


def diff_signatures(df, keys, cols):
    distincts = [
        F.countDistinct(F.coalesce(F.col(name).cast("string"), F.lit("\u0000"))).alias("_d_" + name)
        for name in cols
    ]
    grouped = df.groupBy(*keys).agg(*distincts)
    changed = None
    for name in cols:
        term = F.col("_d_" + name) > 1
        changed = term if changed is None else changed | term
    label = F.concat_ws(
        "+",
        *[F.when(F.col("_d_" + name) > 1, F.lit(name)) for name in cols],
    )
    return (
        grouped.where(changed)
        .groupBy(label.alias("diff_columns"))
        .agg(F.count(F.lit(1)).alias("key_n"))
        .orderBy(F.col("key_n").desc(), F.col("diff_columns"))
    )


for name, frame, keys, cols in checks:
    if name not in ("review", "amenity", "media"):
        continue
    signature = [
        {"diff_columns": row["diff_columns"], "key_n": int(row["key_n"])}
        for row in diff_signatures(frame, keys, cols).collect()
    ]
    print("DIFF " + name + " " + json.dumps(signature, ensure_ascii=True))
