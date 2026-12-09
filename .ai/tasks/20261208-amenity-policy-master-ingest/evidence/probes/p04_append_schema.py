# Probe p04_append_schema
# Environment: Fabric DEV, lakehouse lh_vv_bronze. Portal PostgreSQL connection stays in the pipeline.
# Decision: architecture.md section 16 stop S3. Copy Append into a Spark-created table must leave the schema unchanged.
# This blocks running pmddlpy on the real brz_pm_* and slv_pm_* names.
# Step 1: PHASE=before. Creates lh_vv_bronze.dbo.brz_pm_ddl_probe when it is missing. Does not DROP.
# Step 2: run evidence/probes/p04_pl_append_schema.json once. Sink tableActionOption is Append. Do not set column types on the Mapping tab.
# Step 3: PHASE=after. Paste both SPARK_FIELDS blocks, ROW_COUNT, the activity status, and the pipeline run id.
# Pass: activity Succeeded, and the after field lines equal the before field lines.
# Paste to evidence/results/p04_append_schema.txt. At most 50 lines. Do not paste policy column values. No secrets.

PHASE = "before"  # step 1: "before"; step 3: "after"

TABLE = "lh_vv_bronze.dbo.brz_pm_ddl_probe"

CREATE_DDL = """
CREATE TABLE IF NOT EXISTS lh_vv_bronze.dbo.brz_pm_ddl_probe (
    policy_id STRING,
    lang STRING,
    business_sector_code STRING,
    business_sector STRING,
    category_group_code STRING,
    category_group STRING,
    policy_group_code STRING,
    policy_group STRING,
    group_policy_code STRING,
    group_policy STRING,
    policy_code STRING,
    policy STRING,
    enum STRING,
    sort_order INT,
    policy_hash STRING,
    is_active BOOLEAN,
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    _loaded_at STRING,
    _pipeline_run_id STRING,
    _watermark_from STRING
) USING DELTA
"""

EXPECTED = [
    "policy_id string nullable=True",
    "lang string nullable=True",
    "business_sector_code string nullable=True",
    "business_sector string nullable=True",
    "category_group_code string nullable=True",
    "category_group string nullable=True",
    "policy_group_code string nullable=True",
    "policy_group string nullable=True",
    "group_policy_code string nullable=True",
    "group_policy string nullable=True",
    "policy_code string nullable=True",
    "policy string nullable=True",
    "enum string nullable=True",
    "sort_order int nullable=True",
    "policy_hash string nullable=True",
    "is_active boolean nullable=True",
    "created_at timestamp nullable=True",
    "updated_at timestamp nullable=True",
    "_loaded_at string nullable=True",
    "_pipeline_run_id string nullable=True",
    "_watermark_from string nullable=True",
]


def _table_exists(qualified_name: str) -> bool:
    lakehouse, schema, table = qualified_name.split(".")
    rows = spark.sql(f"SHOW TABLES IN {lakehouse}.{schema}").collect()
    return any(row.tableName == table for row in rows)


def _field_lines(qualified_name: str) -> list:
    lines = []
    for field in spark.table(qualified_name).schema.fields:
        lines.append(f"{field.name} {field.dataType.simpleString()} nullable={field.nullable}")
    return lines


def _print_fields(qualified_name: str) -> list:
    print(f"SPARK_FIELDS {qualified_name}")
    lines = _field_lines(qualified_name)
    for line in lines:
        print(line)
    return lines


if PHASE not in {"before", "after"}:
    raise SystemExit("PHASE must be before or after")

if PHASE == "before":
    if not _table_exists(TABLE):
        spark.sql(CREATE_DDL)
    lines = _print_fields(TABLE)
    print("ROW_COUNT")
    print(spark.table(TABLE).count())
    print("TABLE_ID")
    spark.sql(f"DESCRIBE DETAIL {TABLE}").select("id", "format", "numFiles").show(truncate=False)
    if lines != EXPECTED:
        raise SystemExit("STOP schema is not the Spark DDL contract. Do not run the Copy. Do not DROP.")
    print("RUN_COPY_NOW")
else:
    if not _table_exists(TABLE):
        raise SystemExit("STOP table is missing. Run PHASE=before first.")
    lines = _print_fields(TABLE)
    print("ROW_COUNT")
    print(spark.table(TABLE).count())
    print("TABLE_ID")
    spark.sql(f"DESCRIBE DETAIL {TABLE}").select("id", "format", "numFiles").show(truncate=False)
    if lines != EXPECTED:
        print("SCHEMA_RESULT FAIL")
    else:
        print("SCHEMA_RESULT PASS")
