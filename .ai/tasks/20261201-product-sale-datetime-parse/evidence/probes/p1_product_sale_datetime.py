# Probe: p1_product_sale_datetime
# Environment: Fabric DEV. Paste into a Spark notebook attached to lh_vv_silver and lh_vv_bronze.
# Do not run this on the SQL analytics endpoint. Do not change spark.sql.legacy.timeParserPolicy.
# Decision: which column yields 58774-09-09 16:50:00.000000, and the bronze token digit length.
# Pass: section A names that column or its exception; section B prints digit-length counts.
# Output: copy the printed text to evidence/results/p1_product_sale_datetime.txt.
# Limits: aggregates plus at most 50 sample rows. No payload bodies, names, or prices.

TABLES = (
    "lh_vv_silver.dbo.slv_pn_products",
    "lh_vv_silver.dbo.slv_pn_product_posts",
    "lh_vv_silver.dbo.slv_pn_product_variants",
)
TIME_COLS = {
    "lh_vv_silver.dbo.slv_pn_products": ("src_created_at", "src_updated_at"),
    "lh_vv_silver.dbo.slv_pn_product_posts": (
        "src_created_at", "src_updated_at", "validity_from", "validity_to"),
    "lh_vv_silver.dbo.slv_pn_product_variants": ("src_created_at", "src_updated_at"),
}
BUSINESS_COLS = {
    "lh_vv_silver.dbo.slv_pn_products": ("id", "metadata", "deleted"),
    "lh_vv_silver.dbo.slv_pn_product_posts": (
        "id", "external_id", "original_price", "marketing_price", "markup_percent", "deleted"),
    "lh_vv_silver.dbo.slv_pn_product_variants": ("product_id", "status", "deleted"),
}


def run(label, sql):
    print("\n== " + label)
    try:
        spark.sql(sql).show(50, truncate=False)
        print("OK")
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc)[:800])


print("policy=" + spark.conf.get("spark.sql.legacy.timeParserPolicy"))

for table in TABLES:
    run("describe " + table, "DESCRIBE TABLE " + table)

for table, cols in BUSINESS_COLS.items():
    listed = ", ".join("`" + col + "`" for col in cols)
    run(
        "business columns only " + table,
        "SELECT COUNT(*) AS n FROM (SELECT " + listed + " FROM " + table + " LIMIT 1)",
    )

for table, cols in TIME_COLS.items():
    for col in cols:
        run(
            "timestamp string range " + table + "." + col,
            "SELECT '" + table + "' AS tbl, '" + col + "' AS col, COUNT(*) AS n, "
            "SUM(CASE WHEN CAST(`" + col + "` AS STRING) RLIKE '^[0-9]{5}-' THEN 1 ELSE 0 END) AS year_5digit, "
            "MIN(CAST(`" + col + "` AS STRING)) AS min_s, MAX(CAST(`" + col + "` AS STRING)) AS max_s "
            "FROM " + table,
        )
        run(
            "timestamp sample " + table + "." + col,
            "SELECT CAST(`" + col + "` AS STRING) AS as_string, "
            "CAST(unix_seconds(`" + col + "`) AS STRING) AS unix_seconds_txt, "
            "CAST(unix_millis(`" + col + "`) AS STRING) AS unix_millis_txt "
            "FROM " + table + " WHERE CAST(`" + col + "` AS STRING) RLIKE '^[0-9]{5}-' LIMIT 20",
        )

for table in TABLES:
    run(
        "source deleted_at string " + table,
        "SELECT '" + table + "' AS tbl, COUNT(*) AS n, "
        "SUM(CASE WHEN `deleted_at` RLIKE '^[0-9]{5}-' THEN 1 ELSE 0 END) AS year_5digit, "
        "SUM(CASE WHEN `deleted_at` RLIKE '^[0-9]+$' THEN 1 ELSE 0 END) AS all_digits "
        "FROM " + table,
    )

# Section B. Full scan of partner_raw_data. Run it after section A. Aggregate only.
run(
    "bronze created_at digit length",
    """
    SELECT source_table, created_at_digit_len, COUNT(*) AS n
    FROM (
        SELECT get_json_object(source, '$.table') AS source_table,
               CASE
                 WHEN get_json_object(after, '$.created_at') RLIKE '^[0-9]+$'
                   THEN length(get_json_object(after, '$.created_at'))
                 WHEN get_json_object(after, '$.created_at') IS NULL THEN -1
                 ELSE 0
               END AS created_at_digit_len
        FROM lh_vv_bronze.dbo.partner_raw_data
        WHERE get_json_object(source, '$.table') IN ('products', 'product_posts', 'product_variants')
    )
    GROUP BY source_table, created_at_digit_len
    ORDER BY source_table, created_at_digit_len
    """,
)
run(
    "bronze validity_from digit length",
    """
    SELECT validity_from_digit_len, COUNT(*) AS n
    FROM (
        SELECT CASE
                 WHEN get_json_object(after, '$.validity_from') RLIKE '^[0-9]+$'
                   THEN length(get_json_object(after, '$.validity_from'))
                 WHEN get_json_object(after, '$.validity_from') IS NULL THEN -1
                 ELSE 0
               END AS validity_from_digit_len
        FROM lh_vv_bronze.dbo.partner_raw_data
        WHERE get_json_object(source, '$.table') = 'product_posts'
    )
    GROUP BY validity_from_digit_len
    ORDER BY validity_from_digit_len
    """,
)
run(
    "bronze non-numeric sample",
    """
    SELECT get_json_object(source, '$.table') AS source_table,
           substr(get_json_object(after, '$.created_at'), 1, 40) AS created_at_raw,
           substr(get_json_object(after, '$.validity_from'), 1, 40) AS validity_from_raw,
           substr(get_json_object(after, '$.deleted_at'), 1, 40) AS deleted_at_raw
    FROM lh_vv_bronze.dbo.partner_raw_data
    WHERE get_json_object(source, '$.table') IN ('products', 'product_posts', 'product_variants')
      AND (
        coalesce(get_json_object(after, '$.created_at'), '') RLIKE '^[0-9]{5}-'
        OR coalesce(get_json_object(after, '$.validity_from'), '') RLIKE '^[0-9]{5}-'
        OR coalesce(get_json_object(after, '$.deleted_at'), '') RLIKE '^[0-9]{5}-'
      )
    LIMIT 50
    """,
)
