# Session mới. Chỉ đọc. Không chạy pnepochpy, không VACUUM, không đặt timeParserPolicy.

fq = "lh_vv_silver.dbo.slv_pn_product_posts"
detail = spark.sql(f"DESCRIBE DETAIL {fq}").first()
log = detail["location"].rstrip("/") + "/_delta_log"
for sub in ("_stats", "_commits"):
    print("---", sub)
    try:
        for item in mssparkutils.fs.ls(log + "/" + sub):
            kind = "dir" if item.isDir else "file"
            print(kind, item.name, item.size)
    except Exception as exc:
        print("LIST_FAIL", str(exc)[:500])

print("--- count message")
try:
    print(spark.sql(f"SELECT COUNT(*) AS n FROM (SELECT * FROM {fq} LIMIT 1)").collect())
    print("COUNT_OK")
except Exception as exc:
    print("COUNT_FAIL", type(exc).__name__)
    print(str(exc)[:8000])
