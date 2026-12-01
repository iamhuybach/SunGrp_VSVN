# Probe: p2_rewrite_path
# Environment: Fabric DEV Spark, NEW session (do not run any other notebook first).
# Read-only. noop discards rows. Aggregates only. No payload, name or price is printed.
# Never set spark.sql.legacy.timeParserPolicy here.
# Pass: every section prints OK or the exception class and text.
POLICY = spark.conf.get("spark.sql.legacy.timeParserPolicy")
print("policy=" + POLICY + " spark=" + spark.version)
if POLICY.upper() != "EXCEPTION":
    raise RuntimeError("session policy is not EXCEPTION; start a new session")
def conf_or_unset(key):
    """Spark từ chối default không đúng kiểu. ansi.enabled nhận '<unset>' thì ném IllegalArgumentException."""
    try:
        return spark.conf.get(key)
    except Exception:
        return "<unset>"


for key in ("spark.native.enabled", "spark.databricks.delta.stats.skipping", "spark.sql.ansi.enabled"):
    print(key + "=" + conf_or_unset(key))

S = "lh_vv_silver.dbo."
BASE = ["src_created_at", "src_updated_at", "created_at", "updated_at"]
TABLES = {
    S + "slv_pn_products": BASE,
    S + "slv_pn_product_posts": BASE + ["validity_from", "validity_to"],
    S + "slv_pn_product_variants": BASE,
}


def run(label, fn):
    print("\n== " + label)
    try:
        fn()
        print("OK")
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc)[:400])


# B. Table features
def features(fq):
    row = spark.sql("DESCRIBE DETAIL " + fq).first().asDict()
    for key in ("numFiles", "partitionColumns", "minReaderVersion", "minWriterVersion", "tableFeatures"):
        print(key, row.get(key))
    props = row.get("properties") or {}
    print({k: v for k, v in props.items() if k.startswith("delta.")})
    spark.sql("DESCRIBE HISTORY " + fq + " LIMIT 5").select("version", "operation").show(5, False)


for fq in TABLES:
    run("B features " + fq, lambda fq=fq: features(fq))


# C. Statistics as TEXT, time keys only. No timestamp parse.
LOG_SCHEMA = ("add struct<path:string,stats:string,deletionVector:struct<storageType:string>>, "
              "remove struct<path:string>")


def stats(fq, cols):
    loc = spark.sql("DESCRIBE DETAIL " + fq).first()["location"].rstrip("/")
    log = spark.read.schema(LOG_SCHEMA).json(loc + "/_delta_log/*.json")
    gone = log.where("remove IS NOT NULL").selectExpr("remove.path AS path")
    live = (log.where("add IS NOT NULL")
            .selectExpr("add.path AS path", "add.stats AS stats", "add.deletionVector IS NOT NULL AS dv")
            .join(gone, "path", "left_anti").dropDuplicates(["path"]))
    aggs = ["count(*) AS active_files", "sum(CASE WHEN dv THEN 1 ELSE 0 END) AS dv_files",
            "sum(CASE WHEN stats IS NULL THEN 1 ELSE 0 END) AS no_stats"]
    for c in cols:
        hi = "get_json_object(stats, '$.maxValues." + c + "')"
        aggs.append("sum(CASE WHEN " + hi + " RLIKE '^[+]?[0-9]{5}-' THEN 1 ELSE 0 END) AS bad_" + c)
        aggs.append("max(" + hi + ") AS max_" + c)
    live.selectExpr(*aggs).show(1, False, True)


for fq, cols in TABLES.items():
    run("C stats " + fq, lambda fq=fq, cols=cols: stats(fq, cols))


# D. Read paths. Each one reads every column, then measures values as BIGINT.
def measure(df, cols):
    df.write.format("noop").mode("overwrite").save()
    aggs = ["count(*) AS n", "sum(CASE WHEN deleted THEN 1 ELSE 0 END) AS deleted_n"]
    for c in cols:
        u = "unix_seconds(`" + c + "`)"
        aggs += [
            "sum(CASE WHEN " + u + " > 9999999999 THEN 1 ELSE 0 END) AS bad_" + c,
            "sum(CASE WHEN " + u + " > 9999999999 AND deleted THEN 1 ELSE 0 END) AS bad_deleted_" + c,
            "sum(CASE WHEN " + u + " > 9999999999 AND " + u
            + " NOT BETWEEN 1000000000000 AND 9999999999999 THEN 1 ELSE 0 END) AS odd_" + c,
            "sum(CASE WHEN " + u + " < 0 THEN 1 ELSE 0 END) AS neg_" + c,
            "min(" + u + ") AS min_" + c, "max(" + u + ") AS max_" + c]
    df.selectExpr(*aggs).show(1, False, True)


def d3(fq, cols):
    key = "spark.databricks.delta.stats.skipping"
    old = None if conf_or_unset(key) == "<unset>" else spark.conf.get(key)
    spark.conf.set(key, "false")
    try:
        measure(spark.table(fq), cols)
    finally:
        spark.conf.unset(key) if old is None else spark.conf.set(key, old)


def d4(fq, cols):
    base = spark.table(fq)
    measure(spark.read.schema(base.schema).parquet(*base.inputFiles()), cols)


PRED = "coalesce(length(CAST(src_created_at AS STRING)), 0) >= 0"
for fq, cols in TABLES.items():
    run("D1 plain " + fq, lambda fq=fq, cols=cols: measure(spark.table(fq), cols))
    run("D2 predicate " + fq, lambda fq=fq, cols=cols: measure(spark.table(fq).where(PRED), cols))
    run("D3 skipping off " + fq, lambda fq=fq, cols=cols: d3(fq, cols))
    run("D4 direct parquet " + fq, lambda fq=fq, cols=cols: d4(fq, cols))
print("policy_end=" + spark.conf.get("spark.sql.legacy.timeParserPolicy"))

# E. Bronze token lengths. One full scan.
FIELDS = ["created_at", "updated_at", "validity_from", "validity_to", "valid_from", "valid_to"]
PAIRS = ", ".join("'" + f + "', get_json_object(p, '$." + f + "')" for f in FIELDS)
BRONZE = """
SELECT source_table, field, is_delete, digit_len, COUNT(*) AS n
FROM (
  SELECT source_table, field, is_delete,
         CASE WHEN tok RLIKE '^-?[0-9]+$' THEN length(tok) ELSE 0 END AS digit_len
  FROM (
    SELECT source_table, is_delete, stack(6, """ + PAIRS + """) AS (field, tok)
    FROM (
      SELECT get_json_object(source, '$.table') AS source_table, op = 'd' AS is_delete,
             CASE WHEN op = 'd' THEN before ELSE after END AS p
      FROM lh_vv_bronze.dbo.partner_raw_data
    ) WHERE source_table LIKE 'product%' OR source_table LIKE 'hotel%'
  ) WHERE tok IS NOT NULL
)
GROUP BY source_table, field, is_delete, digit_len
ORDER BY source_table, field, is_delete, digit_len
"""
run("E bronze token lengths", lambda: spark.sql(BRONZE).show(300, False))
