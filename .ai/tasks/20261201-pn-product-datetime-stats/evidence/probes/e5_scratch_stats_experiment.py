# Probe e5 (thí nghiệm trên bảng SCRATCH, không đụng chín bảng thật). Fabric DEV, notebook tạm gắn lh_vv_silver.
# Câu hỏi: cách ghi nào làm sidecar _stats hết giữ năm 5 chữ số, khi policy là EXCEPTION:
#   A = overwrite bằng dữ liệu sạch, B = CREATE OR REPLACE TABLE AS SELECT sạch, C = DROP rồi tạo bảng mới.
# Chỉ tạo/ghi/xoá các bảng tên lh_vv_silver.dbo.zz_e5_a, zz_e5_b, zz_e5_c. Không có tên nào khác bị ghi hay xoá.
# Không đặt timeParserPolicy. Properties delta.* được sao từ slv_pn_product_posts (chỉ đọc).
# Lưu output vào evidence/results/e5_scratch_stats_experiment.txt. Ở cuối, bảng scratch bị DROP.

from pyspark.sql import functions as F

SRC = "lh_vv_silver.dbo.slv_pn_product_posts"
NAMES = ["zz_e5_a", "zz_e5_b", "zz_e5_c"]
assert all(n.startswith("zz_e5_") for n in NAMES)

props = {r[0]: r[1] for r in spark.sql(f"SHOW TBLPROPERTIES {SRC}").collect() if str(r[0]).startswith("delta.")}
print("copied_props", props)
prop_sql = ", ".join(f"'{k}' = '{v}'" for k, v in props.items())

BAD = "SELECT 1 AS id, timestamp_seconds(1784900000000) AS ts UNION ALL SELECT 2, timestamp_seconds(1784900000)"
CLEAN = "SELECT 1 AS id, timestamp_millis(1784900000000) AS ts UNION ALL SELECT 2, timestamp_seconds(1784900000)"


def create(name, select_sql):
    spark.sql(f"DROP TABLE IF EXISTS lh_vv_silver.dbo.{name}")
    spark.sql(f"CREATE TABLE lh_vv_silver.dbo.{name} USING DELTA TBLPROPERTIES ({prop_sql}) AS {select_sql}")


def sidecar(name):
    loc = spark.sql(f"DESCRIBE DETAIL lh_vv_silver.dbo.{name}").first()["location"].rstrip("/")
    latest = loc + "/_delta_log/_stats/_latest_v1"
    try:
        files = sorted(i.path for i in mssparkutils.fs.ls(latest) if i.name.endswith(".parquet"))
        df = spark.read.parquet(files[-1])
        h = df.select("deltaVersion", "numRecords").first()
        ex = df.select(F.explode("columnStats").alias("c")).select("c.*").where("name = 'ts'").first()
        return f"sidecar_files={len(files)} deltaVersion={h['deltaVersion']} numRecords={h['numRecords']} min={ex['minValue']} max={ex['maxValue']}"
    except Exception as exc:
        return "NO_SIDECAR " + type(exc).__name__


def read_test(name):
    try:
        n = spark.sql(f"SELECT COUNT(*) FROM (SELECT * FROM lh_vv_silver.dbo.{name} LIMIT 1)").collect()[0][0]
        mm = spark.sql(f"SELECT MIN(ts), MAX(ts) FROM lh_vv_silver.dbo.{name}").collect()[0]
        return f"READ_OK n={n} min={mm[0]} max={mm[1]}"
    except Exception as exc:
        return "READ_FAIL " + str(exc).split("\n")[0][:160]


try:
    # Tái hiện: bảng có giá trị năm 58774.
    create("zz_e5_a", BAD)
    print("A0 bad_created", sidecar("zz_e5_a"), "|", read_test("zz_e5_a"))
    # A: overwrite bằng dữ liệu sạch.
    spark.sql(f"INSERT OVERWRITE lh_vv_silver.dbo.zz_e5_a {CLEAN}")
    print("A1 after_overwrite", sidecar("zz_e5_a"), "|", read_test("zz_e5_a"))

    create("zz_e5_b", BAD)
    print("B0 bad_created", sidecar("zz_e5_b"), "|", read_test("zz_e5_b"))
    spark.sql(f"CREATE OR REPLACE TABLE lh_vv_silver.dbo.zz_e5_b USING DELTA TBLPROPERTIES ({prop_sql}) AS {CLEAN}")
    print("B1 after_create_or_replace", sidecar("zz_e5_b"), "|", read_test("zz_e5_b"))

    create("zz_e5_c", BAD)
    print("C0 bad_created", sidecar("zz_e5_c"), "|", read_test("zz_e5_c"))
    create("zz_e5_c", CLEAN)  # DROP + CREATE mới
    print("C1 after_drop_create", sidecar("zz_e5_c"), "|", read_test("zz_e5_c"))
finally:
    for n in NAMES:
        spark.sql(f"DROP TABLE IF EXISTS lh_vv_silver.dbo.{n}")
    print("scratch dropped:", NAMES)
print("E5_DONE")
