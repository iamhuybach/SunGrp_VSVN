# Probe: p3_other_digit_lengths
# Environment: Fabric DEV Spark. Reads lh_vv_bronze.dbo.partner_raw_data only. Writes nothing.
# Do not set spark.sql.legacy.timeParserPolicy.
# Question: which bronze tokens are not 10 digits and not 13 digits, and what is the text?
# Pass: section A and B print OK. Token samples are at most 20 per table/field/length.
# Output: evidence/results/p3_other_digit_lengths.txt
# Limits: aggregates plus capped token text. No payload, name, or price.

FIELDS = ["created_at", "updated_at", "validity_from", "validity_to", "valid_from", "valid_to"]
NINE = (
    "products", "product_posts", "product_variants", "product_attributes",
    "product_attribute_values", "product_attribute_translations",
    "product_business_service_relation", "product_translations",
    "product_variant_translations",
)
PAIRS = ", ".join("'" + field + "', get_json_object(p, '$." + field + "')" for field in FIELDS)
NINE_SQL = ", ".join("'" + name + "'" for name in NINE)

BASE = """
SELECT source_table, is_delete, field, tok,
       CASE
         WHEN tok IS NULL THEN -1
         WHEN tok RLIKE '^-?[0-9]+$' THEN length(tok)
         ELSE 0
       END AS digit_len
FROM (
  SELECT source_table, is_delete, stack(""" + str(len(FIELDS)) + ", " + PAIRS + """) AS (field, tok)
  FROM (
    SELECT get_json_object(source, '$.table') AS source_table,
           op = 'd' AS is_delete,
           CASE WHEN op = 'd' THEN before ELSE after END AS p
    FROM lh_vv_bronze.dbo.partner_raw_data
  )
  WHERE source_table LIKE 'product%' OR source_table LIKE 'hotel%'
)
"""


def run(label, sql):
    print("\n== " + label)
    try:
        spark.sql(sql).show(200, False)
        print("OK")
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc)[:800])


print("policy=" + spark.conf.get("spark.sql.legacy.timeParserPolicy"))

run(
    "A nine tables, created_at and updated_at, length other than 10 or 13",
    """
    SELECT source_table, field, is_delete, digit_len, COUNT(*) AS n,
           COUNT(DISTINCT tok) AS distinct_tok,
           SUM(CASE WHEN tok = '0' THEN 1 ELSE 0 END) AS n_zero
    FROM (""" + BASE + """)
    WHERE source_table IN (""" + NINE_SQL + """)
      AND field IN ('created_at', 'updated_at')
      AND digit_len NOT IN (10, 13)
    GROUP BY source_table, field, is_delete, digit_len
    ORDER BY source_table, field, is_delete, digit_len
    """,
)

run(
    "B all product and hotel fields, length other than 10 or 13",
    """
    SELECT source_table, field, is_delete, digit_len, COUNT(*) AS n,
           COUNT(DISTINCT tok) AS distinct_tok,
           SUM(CASE WHEN tok = '0' THEN 1 ELSE 0 END) AS n_zero
    FROM (""" + BASE + """)
    WHERE digit_len NOT IN (10, 13)
    GROUP BY source_table, field, is_delete, digit_len
    ORDER BY source_table, field, is_delete, digit_len
    """,
)

run(
    "C token text, 20 most common per table field and length",
    """
    SELECT source_table, field, is_delete, digit_len, tok_show, n
    FROM (
      SELECT source_table, field, is_delete, digit_len, tok_show, n,
             row_number() OVER (
               PARTITION BY source_table, field, is_delete, digit_len
               ORDER BY n DESC, tok_show
             ) AS rn
      FROM (
        SELECT source_table, field, is_delete, digit_len,
               substr(tok, 1, 40) AS tok_show, COUNT(*) AS n
        FROM (""" + BASE + """)
        WHERE digit_len NOT IN (-1, 10, 13)
        GROUP BY source_table, field, is_delete, digit_len, substr(tok, 1, 40)
      )
    )
    WHERE rn <= 20
    ORDER BY source_table, field, is_delete, digit_len, n DESC
    """,
)
