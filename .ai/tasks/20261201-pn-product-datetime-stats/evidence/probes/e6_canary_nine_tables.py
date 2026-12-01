# Probe e6 (chỉ đọc). Fabric DEV, notebook MỚI (session mới), gắn lh_vv_silver.
# KHÔNG chạy NB_GLD_SRV_PRODUCT_OFFER trong session này: notebook đó tự đặt policy LEGACY.
# Câu hỏi: chín bảng đọc được dưới policy EXCEPTION (SELECT *, limit(1).count(), MIN/MAX) và sidecar _stats sạch không.
# Không ghi, không đặt timeParserPolicy. Lưu output vào evidence/results/ (tên file theo runbook).
import re

NAMES = []  # rỗng = cả chín bảng; hoặc liệt kê, vd ["slv_pn_product_attributes"]
ALL = [
    "slv_pn_product_posts", "slv_pn_products", "slv_pn_product_variants",
    "slv_pn_product_business_service_relation", "slv_pn_product_attributes",
    "slv_pn_product_attribute_values", "slv_pn_product_translations",
    "slv_pn_product_attribute_translations", "slv_pn_product_variant_translations",
]
COLS = ("src_created_at", "src_updated_at")
LIMIT_S = 9999999999
names = NAMES or ALL
assert set(names) <= set(ALL), "tên ngoài tập chín bảng"

policy = spark.conf.get("spark.sql.legacy.timeParserPolicy")
print("policy=" + policy)
assert policy == "EXCEPTION", "session phải là EXCEPTION (mở notebook mới)"

ok_all = True
for t in names:
    fq = f"lh_vv_silver.dbo.{t}"
    line = {"table": t}
    try:
        line["rows"] = int(spark.sql(f"SELECT * FROM {fq}").rdd.mapPartitions(lambda it: [sum(1 for _ in it)]).sum())
        spark.sql(f"SELECT COUNT(*) FROM (SELECT * FROM {fq} LIMIT 1)").collect()
        spark.table(fq).limit(1).count()
        for c in COLS:
            r = spark.sql(f"SELECT CAST(MIN(`{c}`) AS STRING), CAST(MAX(`{c}`) AS STRING) FROM {fq}").first()
            line[c] = f"{r[0]}..{r[1]}"
        over = spark.sql(
            f"SELECT sum(CASE WHEN unix_seconds(src_created_at) > {LIMIT_S} OR unix_seconds(src_updated_at) > {LIMIT_S} THEN 1 ELSE 0 END) FROM {fq}"
        ).first()[0]
        line["over_limit"] = int(over or 0)
        line["canary"] = "OK"
    except Exception as exc:
        line["canary"] = "FAIL " + str(exc).split("\n")[0][:140]
        line["over_limit"] = "n/a"
    loc = spark.sql(f"DESCRIBE DETAIL {fq}").first()["location"].rstrip("/")
    latest = loc + "/_delta_log/_stats/_latest_v1"
    try:
        files = sorted(i.path for i in notebookutils.fs.ls(latest) if i.name.endswith(".parquet"))
        from pyspark.sql import functions as F
        best = spark.read.parquet(*files).orderBy(F.col("deltaVersion").desc()).limit(1)
        rows = (best.select("deltaVersion", F.explode("columnStats").alias("c"))
                .select("deltaVersion", "c.name", "c.minValue", "c.maxValue")
                .where(F.col("name").isin(*COLS)).collect())
        line["sidecar_dv"] = int(rows[0]["deltaVersion"])
        side_ok = len(rows) == 2 and all(
            v is not None and re.match(r"^[0-9]{4}-", v) and not v.startswith("9999")
            for r in rows for v in (r["minValue"], r["maxValue"]))
        for r in rows:
            line["sc_" + r["name"]] = f"{r['minValue']}..{r['maxValue']}"
    except Exception as exc:
        side_ok = False
        line["sidecar"] = "FAIL " + type(exc).__name__
    line["sidecar_clean"] = bool(side_ok)
    ok = line["canary"] == "OK" and line["over_limit"] == 0 and side_ok
    ok_all = ok_all and ok
    print(" | ".join(f"{k}={v}" for k, v in line.items()))

print("E6_PASS" if ok_all else "E6_FAIL")
