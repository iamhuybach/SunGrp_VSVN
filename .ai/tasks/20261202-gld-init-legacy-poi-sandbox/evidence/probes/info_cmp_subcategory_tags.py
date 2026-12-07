# Probe subcategory_tags conflicts. Fabric DEV. Read only.
# Decision: how the 47 poi_ids differ on subcategory_tags across langs.
# Pass: tag_poi_n is 47. Kinds are NULL_VS_VALUE, ORDER_ONLY, SUBSET, or DIFFERENT.
# Pin 1597. Map is the sandbox gld_init_poi_legacy_id_map. Tags are cut to 160 characters.
# Save the print to evidence/results/info_cmp_subcategory_tags.json.

import json

from pyspark.sql import functions as F

PIN = 1597
MAP = "sgr_visitvn_dev.lh_vv_gold.dbo.gld_init_poi_legacy_id_map"
OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master"
BASE = [
    "business_sector", "business_category", "subcategory_tags",
    "operating_status", "is_verified", "is_bookable",
]


def _n(column):
    return F.size(F.collect_set(F.coalesce(F.col(column).cast("string"), F.lit("<NULL>"))))


mp = spark.table(MAP).where("poi_id_status = 'OK'").select(
    "legacy_poi_id", F.col("poi_id").alias("new_poi_id"), "source_name", "lang"
)
pm = spark.sql(
    "SELECT poi_id, lang, subcategory_tags, "
    + ", ".join(c for c in BASE if c != "subcategory_tags")
    + ", rating_overall, rating_count "
    + f"FROM {OLD} VERSION AS OF {PIN}"
)
rows = pm.join(mp, (pm["poi_id"] == mp["legacy_poi_id"]) & (pm["lang"] == mp["lang"])).select(
    mp["new_poi_id"].alias("poi_id"),
    mp["lang"],
    mp["source_name"],
    pm["subcategory_tags"],
    *[pm[c] for c in BASE if c != "subcategory_tags"],
    F.when(mp["source_name"] == F.lit("google"), pm["rating_overall"].cast("decimal(4,2)")).alias("rating_overall"),
    F.when(mp["source_name"] == F.lit("google"), pm["rating_count"].cast("int")).alias("rating_count"),
)
other = [c for c in ["source_name", *BASE, "rating_overall", "rating_count"] if c != "subcategory_tags"]
grouped = rows.groupBy("poi_id").agg(
    _n("subcategory_tags").alias("n_tags"),
    *[_n(c).alias("n_" + c) for c in other],
)
tag_only = grouped.where("n_tags > 1 AND " + " AND ".join(f"n_{c} = 1" for c in other))
ids = [r["poi_id"] for r in tag_only.select("poi_id").collect()]
picked = rows.where(F.col("poi_id").isin(ids)).select("poi_id", "lang", "subcategory_tags").collect()

by_poi = {}
for row in picked:
    by_poi.setdefault(row["poi_id"], []).append((row["lang"], row["subcategory_tags"]))


def _tokens(text):
    if text is None:
        return None
    try:
        doc = json.loads(text)
    except (TypeError, ValueError):
        return text
    if isinstance(doc, list):
        return [None if item is None else str(item) for item in doc]
    return text


kinds = {}
samples = []
for poi_id in sorted(by_poi):
    langs = sorted(by_poi[poi_id], key=lambda item: item[0] or "")
    parsed = [(lang, _tokens(text)) for lang, text in langs]
    nulls = [lang for lang, tokens in parsed if tokens is None]
    present = [(lang, tokens) for lang, tokens in parsed if isinstance(tokens, list)]
    if nulls and present:
        kind = "NULL_VS_VALUE"
    elif present and all(sorted(tokens) == sorted(present[0][1]) for _lang, tokens in present):
        kind = "ORDER_ONLY" if any(tokens != present[0][1] for _lang, tokens in present) else "SAME_TEXT"
    elif present and all(set(tokens) <= set(present[0][1]) or set(present[0][1]) <= set(tokens) for _lang, tokens in present[1:]):
        kind = "SUBSET"
    else:
        kind = "DIFFERENT"
    kinds[kind] = kinds.get(kind, 0) + 1
    if len(samples) < 12:
        samples.append({
            "poi_id": poi_id,
            "kind": kind,
            "rows": [{"lang": lang, "tags": None if text is None else text[:160]} for lang, text in langs],
        })

report = {"pin": PIN, "tag_poi_n": len(by_poi), "kinds": kinds, "samples": samples}
print(json.dumps(report, ensure_ascii=False))
