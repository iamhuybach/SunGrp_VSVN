# Probe p01_copy_sink_contract
# Environment: Fabric DEV. Lakehouses lh_vv_bronze and lh_vv_silver. Use the existing portal PostgreSQL connection. Do not put credentials in the pipeline or this file.
# Decision: D-74 Copy types for text, boolean, timestamptz, integer. amenity_design.md section 11 V1 V2 V3 V4.
# Scratch tables: lh_vv_bronze.dbo.brz_pm_copy_probe and lh_vv_silver.dbo.slv_pm_copy_probe. Do not drop them. PHASE=before records the silver id when Copy_L1 already created it.
# Bronze has no CREATE TABLE. Copy append creates it. Do not set destination column types on the Mapping tab.
# Silver DDL is SILVER_DDL below. PHASE=before runs it after bronze exists: CREATE TABLE silver AS SELECT * FROM bronze WHERE 1=0.
# Step 1 and 3 are the pipeline evidence/probes/p01_pl_copy_sink_contract.json. Sink type is Lakehouse, rootFolder Tables, table name only. SqlError 2715 and 24574 mean the sink was the SQL analytics endpoint.
# Step 2 Spark, both lakehouses. PHASE=before. Paste SHOW_CREATE bronze, SPARK_FIELDS, TABLE_ID_BEFORE. Run ENDPOINT_SQL_BRONZE on the bronze SQL endpoint.
# Step 3 Copy overwrite. Source: Lakehouse table brz_pm_copy_probe, Use query = Table, not a T-SQL query, no schema property. Sink: existing slv_pm_copy_probe, no schema property, action Overwrite.
# Step 4 PHASE=after. Run ENDPOINT_SQL_SILVER on the silver SQL endpoint. Paste Spark output, both endpoint results, the Copy source type, and the pipeline run id.
# Pass V1: table id unchanged and HISTORY adds one version. Pass V2: c_timestamptz is 2026-12-08 02:30:00.123456 UTC on Spark and on the silver endpoint. Pass V3: source type is Lakehouse table and the silver row matches bronze. Pass V4: the three extra columns exist and hold the values from step 1.
# Paste to evidence/results/p01_copy_sink_contract.txt. One source row. No personal data. No secrets.

SOURCE_SQL = """
SELECT
  'probe-text'::text AS c_text,
  NULL::text AS c_text_null,
  TRUE::boolean AS c_boolean,
  TIMESTAMPTZ '2026-12-08 09:30:00.123456+07' AS c_timestamptz,
  7::integer AS c_integer
"""

SILVER_DDL = """
CREATE TABLE lh_vv_silver.dbo.slv_pm_copy_probe
USING DELTA
AS
SELECT *
FROM lh_vv_bronze.dbo.brz_pm_copy_probe
WHERE 1 = 0
"""

ENDPOINT_SQL_BRONZE = """
SELECT c.column_id, c.name,
       TYPE_NAME(c.user_type_id) AS type_name,
       c.precision, c.scale, c.is_nullable
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID(N'dbo.brz_pm_copy_probe')
ORDER BY c.column_id;

SELECT TOP (5)
  c_text, c_text_null, c_boolean, c_integer,
  CAST(c_timestamptz AS varchar(40)) AS c_timestamptz_text,
  CONVERT(varchar(40), c_timestamptz, 127) AS c_timestamptz_127,
  CAST(_loaded_at AS varchar(40)) AS loaded_at_text,
  _pipeline_run_id,
  CAST(_watermark_from AS varchar(40)) AS watermark_from_text
FROM dbo.brz_pm_copy_probe;
"""

ENDPOINT_SQL_SILVER = """
SELECT c.column_id, c.name,
       TYPE_NAME(c.user_type_id) AS type_name,
       c.precision, c.scale, c.is_nullable
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID(N'dbo.slv_pm_copy_probe')
ORDER BY c.column_id;

SELECT TOP (5)
  c_text, c_text_null, c_boolean, c_integer,
  CAST(c_timestamptz AS varchar(40)) AS c_timestamptz_text,
  CONVERT(varchar(40), c_timestamptz, 127) AS c_timestamptz_127,
  CAST(_loaded_at AS varchar(40)) AS loaded_at_text,
  _pipeline_run_id,
  CAST(_watermark_from AS varchar(40)) AS watermark_from_text
FROM dbo.slv_pm_copy_probe;
"""

PHASE = "before"  # step 2: "before"; step 4: "after"

BRONZE = "lh_vv_bronze.dbo.brz_pm_copy_probe"
SILVER = "lh_vv_silver.dbo.slv_pm_copy_probe"


def _table_exists(qualified_name: str) -> bool:
    lakehouse, schema, table = qualified_name.split(".")
    rows = spark.sql(f"SHOW TABLES IN {lakehouse}.{schema}").collect()
    return any(row.tableName == table for row in rows)


def _print_fields(qualified_name: str) -> None:
    print(f"SPARK_FIELDS {qualified_name}")
    for field in spark.table(qualified_name).schema.fields:
        print(f"{field.name} {field.dataType.simpleString()} nullable={field.nullable}")


def _show_create(qualified_name: str) -> None:
    print(f"SHOW_CREATE {qualified_name}")
    try:
        row = spark.sql(f"SHOW CREATE TABLE {qualified_name}").collect()[0]
        print(row[0])
    except Exception as exc:
        print(f"SHOW_CREATE_FAILED {type(exc).__name__}: {exc}")


if PHASE not in {"before", "after"}:
    raise SystemExit("PHASE must be before or after")

if not _table_exists(BRONZE):
    raise SystemExit("STOP bronze scratch is missing. Run the Copy append first. Do not CREATE TABLE it by hand.")

print("SOURCE_SQL")
print(SOURCE_SQL.strip())
print("BRONZE_ROW")
spark.table(BRONZE).show(5, truncate=False)
_print_fields(BRONZE)
_show_create(BRONZE)

if PHASE == "before":
    print("TABLE_ID_BEFORE")
    if not _table_exists(SILVER):
        print("SILVER_DDL")
        print(SILVER_DDL.strip())
        spark.sql(SILVER_DDL)
    spark.sql(f"DESCRIBE DETAIL {SILVER}").select("id", "format", "numFiles").show(truncate=False)
    _show_create(SILVER)
    print("ENDPOINT_SQL_BRONZE")
    print(ENDPOINT_SQL_BRONZE.strip())
else:
    if not _table_exists(SILVER):
        raise SystemExit("STOP silver scratch is missing. Run PHASE=before first.")
    print("TABLE_ID_AFTER")
    spark.sql(f"DESCRIBE DETAIL {SILVER}").select("id", "format", "numFiles").show(truncate=False)
    print("HISTORY")
    (spark.sql(f"DESCRIBE HISTORY {SILVER}")
        .select("version", "timestamp", "operation")
        .show(10, truncate=False))
    print("SILVER_ROW")
    spark.table(SILVER).show(5, truncate=False)
    _print_fields(SILVER)
    _show_create(SILVER)
    print("ENDPOINT_SQL_SILVER")
    print(ENDPOINT_SQL_SILVER.strip())
