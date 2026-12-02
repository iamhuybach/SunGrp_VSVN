# Probe destination NOT_JSON. Fabric DEV. Read only.
# Decision: why 1443 poi_master rows at pin 1596 are NOT_JSON, so the sandbox gate can stay or skip them.
# Pass: not_json_n is 1443 and by_pattern shows one dominant reason. A different count is still useful; paste it.
# Environment: a workspace that can read sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master.
# Pin: poi_master version 1596, from evidence/results/map_plan.json. Do not use the current version.
# Output: counts plus at most 20 prefixes of 40 characters. No further text, no secrets.
# Save the print to evidence/results/destination_not_json.json.

import json

from pyspark.sql import functions as F
from pyspark.sql.types import StringType

PIN = 1596
OLD = "sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master"
SAMPLES = (
    "0041c78d-2958-6ceb-4db6-4994c7a2ec32",
    "007bc512-49a0-8c84-f881-8656ece05da2",
    "0087c320-346a-883f-7bef-1840ba264dcd",
    "008c3f16-72af-b18d-4bba-302600661ec4",
    "0091c1e7-7c5c-f180-bf88-a3ccfce076df",
)


def _shape(text):
    if text is None:
        return "NULL"
    try:
        doc = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return "NOT_JSON"
    if not isinstance(doc, list):
        return "NOT_ARRAY"
    if not doc:
        return "EMPTY"
    if any(item is None for item in doc):
        return "NULL_ELEMENT"
    if not all(isinstance(item, str) for item in doc):
        return "NON_STRING_ELEMENT"
    return "STRINGS"


def _pattern(text):
    if text is None:
        return "NULL"
    if text == "":
        return "EMPTY_STRING"
    stripped = text.strip()
    if stripped == "":
        return "WHITESPACE"
    first = stripped[0]
    if first == "[":
        return "LEADING_BRACKET"
    if first == "{":
        return "LEADING_BRACE"
    if first == '"':
        return "LEADING_DOUBLE_QUOTE"
    if first == "'":
        return "LEADING_SINGLE_QUOTE"
    if first.isdigit() or first == "-":
        return "LEADING_NUMBER"
    return "OTHER"


shape_udf = F.udf(_shape, StringType())
pattern_udf = F.udf(_pattern, StringType())

src = spark.sql(
    "SELECT poi_id, lang, ingestion_source, destination_ids "
    f"FROM {OLD} VERSION AS OF {PIN}"
)
classified = src.withColumn("shape", shape_udf(F.col("destination_ids")))
shape_rows = classified.groupBy("shape").count().collect()
bad = classified.where("shape = 'NOT_JSON'").withColumn(
    "pattern", pattern_udf(F.col("destination_ids"))
).withColumn("length", F.length("destination_ids")).withColumn(
    "prefix", F.substring("destination_ids", 1, 40)
)
pattern_rows = bad.groupBy("ingestion_source", "pattern").count().orderBy(F.desc("count")).collect()
source_rows = bad.groupBy("ingestion_source").count().collect()
preview = bad.orderBy("pattern", "poi_id").select(
    "poi_id", "lang", "ingestion_source", "pattern", "length", "prefix"
).limit(20).collect()
sample_rows = bad.where(F.col("poi_id").isin(*SAMPLES)).select(
    "poi_id", "lang", "ingestion_source", "pattern", "length", "prefix"
).orderBy("poi_id").collect()

def _n(rows, key="count"):
    return [{k: r[k] for k in r.asDict()} for r in rows]

report = {
    "pin": PIN,
    "rows": int(classified.count()),
    "shape": {r["shape"]: int(r["count"]) for r in shape_rows},
    "not_json_n": int(bad.count()),
    "by_source": {r["ingestion_source"]: int(r["count"]) for r in source_rows},
    "by_pattern": [
        {"ingestion_source": r["ingestion_source"], "pattern": r["pattern"], "n": int(r["count"])}
        for r in pattern_rows
    ],
    "stop_samples": _n(sample_rows),
    "preview": _n(preview),
}
print(json.dumps(report, ensure_ascii=False))
