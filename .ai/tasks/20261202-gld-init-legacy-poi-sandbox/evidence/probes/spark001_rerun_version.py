# Probe SPARK-001. Fabric DEV. Read only.
# Decision: a second NB_SETUP_GLD_INIT_LEGACY_POI RUN with the same pins must not
# create a Delta version and must not change updated_at on the five serving tables.
# Pass: the JSON after the second RUN equals the JSON after the first RUN, and the
# notebook summary has inserted=0 on every slot.
# Fail: any version or checksum differs. Stop and return both JSON files. Do not edit the notebook.
# Environment: the open DEV workspace. p_target_ws is that workspace name, not sgr_visitvn_prd_batch.
# Prerequisite: INIT apply=true has created the six gld_init_* tables, and one map RUN has committed.
# Output: one JSON object, six rows. No names, addresses, or review text. Save under evidence/results/.
# Run once after the first RUN (spark001_after_first_run.json) and once after the second RUN
# (spark001_after_second_run.json).

p_target_ws = ""  # same value as the notebook parameter

import json
import re

if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", p_target_ws or ""):
    raise RuntimeError("p_target_ws phải là tên workspace DEV")
if p_target_ws == "sgr_visitvn_prd_batch":
    raise RuntimeError("không chạy probe trên workspace gold cũ")

GOLD = p_target_ws + ".lh_vv_gold.dbo"
TABLES = (
    ("gld_init_poi_legacy_id_map", ("legacy_poi_id",)),
    ("gld_init_srv_poi_info", ("poi_id", "updated_at")),
    ("gld_init_srv_poi_multi_lang", ("poi_id", "lang", "updated_at")),
    ("gld_init_srv_poi_review", ("review_id", "updated_at")),
    ("gld_init_srv_poi_amenity", ("poi_id", "business_sector", "amenity_group", "amenity_raw", "updated_at")),
    ("gld_init_srv_poi_media_gallery", ("media_id", "poi_id", "updated_at")),
)


def _quote(name):
    return "`" + name.replace("`", "") + "`"


rows = []
for table, cols in TABLES:
    fq = GOLD + "." + table
    version = spark.sql("DESCRIBE HISTORY " + fq).selectExpr("max(version) AS version").first()["version"]
    expr = "concat_ws('\\u001f', " + ", ".join("coalesce(cast(" + _quote(col) + " as string), '')" for col in cols) + ")"
    agg = spark.sql(
        "SELECT count(*) AS n, sum(cast(crc32(" + expr + ") AS BIGINT)) AS checksum FROM " + fq
    ).first()
    rows.append({"table": table, "version": int(version), "n": int(agg["n"]), "checksum": int(agg["checksum"] or 0)})

print(json.dumps(rows, ensure_ascii=False))
