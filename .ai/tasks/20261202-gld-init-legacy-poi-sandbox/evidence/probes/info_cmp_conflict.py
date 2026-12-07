# Probe info cmp conflicts. Fabric DEV. Read only.
# Decision: which of the nine compared columns differ across langs for the poi_ids dropped from gld_init_srv_poi_info.
# Pass: conflict_poi_n is 4708 and conflict_map_rows is 14109. A different count is still useful; paste it.
# Pin: poi_master version 1597, the RUN pin. Map: sgr_visitvn_dev.lh_vv_gold.dbo.gld_init_poi_legacy_id_map.
# Rating columns are cast only for source_name = google, matching NB_SETUP_GLD_INIT_LEGACY_POI cell gilmain.
# Output: counts by column and by column-set, plus 8 poi_id samples. subcategory_tags is cut to 80 characters.
# No poi names, addresses, or secrets. Save the print to evidence/results/info_cmp_conflict.json.

import json

from pyspark.sql import functions as F

PIN = 1597
MAP = "sgr_visitvn_dev.lh_vv_gold.dbo.gld_init_poi_legacy_id_map"
OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master"
BASE = [
    "business_sector", "business_category", "subcategory_tags",
    "operating_status", "is_verified", "is_bookable",
]
RATING = ["rating_overall", "rating_count"]
COLS = ["source_name", *BASE, *RATING]


def _n(column):
    return F.size(F.collect_set(F.coalesce(F.col(column).cast("string"), F.lit("<NULL>"))))


mp = spark.table(MAP).where("poi_id_status = 'OK'").select(
    "legacy_poi_id", F.col("poi_id").alias("new_poi_id"), "source_name", "lang"
)
pm = spark.sql(
    "SELECT poi_id, lang, "
    + ", ".join(BASE + ["rating_overall", "rating_count"])
    + f" FROM {OLD} VERSION AS OF {PIN}"
)
rows = pm.join(mp, (pm["poi_id"] == mp["legacy_poi_id"]) & (pm["lang"] == mp["lang"])).select(
    mp["new_poi_id"].alias("poi_id"),
    mp["lang"],
    mp["source_name"],
    *[pm[c] for c in BASE],
    F.when(mp["source_name"] == F.lit("google"), pm["rating_overall"].cast("decimal(4,2)")).alias("rating_overall"),
    F.when(mp["source_name"] == F.lit("google"), pm["rating_count"].cast("int")).alias("rating_count"),
)
grouped = rows.groupBy("poi_id").agg(
    F.count("*").alias("n_rows"),
    *[_n(c).alias("n_" + c) for c in COLS],
)
conflict = grouped.where(
    " OR ".join(f"n_{c} > 1" for c in COLS)
).withColumn(
    "diff_cols",
    F.array_join(F.array(*[
        F.when(F.col("n_" + c) > 1, F.lit(c)) for c in COLS
    ]), ","),
)
by_column = [
    {"column": c, "poi_n": int(conflict.where(F.col("n_" + c) > 1).count())}
    for c in COLS
]
by_pattern = []
for row in conflict.groupBy("diff_cols").count().orderBy(F.desc("count")).limit(20).collect():
    item = row.asDict()
    by_pattern.append({"diff_cols": item["diff_cols"], "poi_n": int(item["count"])})
sample_ids = [r["poi_id"] for r in conflict.orderBy("poi_id").select("poi_id").limit(8).collect()]
samples = []
if sample_ids:
    picked = rows.where(F.col("poi_id").isin(sample_ids)).orderBy("poi_id", "lang")
    for poi_id in sample_ids:
        part = picked.where(F.col("poi_id") == poi_id).collect()
        samples.append({
            "poi_id": poi_id,
            "rows": [{
                "lang": r["lang"],
                "source_name": r["source_name"],
                **{c: (None if r[c] is None else str(r[c])[:80]) for c in BASE + RATING},
            } for r in part],
        })

report = {
    "pin": PIN,
    "conflict_poi_n": int(conflict.count()),
    "conflict_map_rows": int(conflict.agg(F.sum("n_rows")).first()[0] or 0),
    "by_column": by_column,
    "by_pattern": by_pattern,
    "samples": samples,
}
print(json.dumps(report, ensure_ascii=False))
