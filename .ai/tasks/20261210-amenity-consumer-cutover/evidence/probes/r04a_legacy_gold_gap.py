# r04a (D-12): bằng chứng trước khi gộp NB_SETUP_GLD_INIT_LEGACY_POI vào NB_SETUP_LEGACY_GOLD_POI với 2 nguồn.
# Yêu cầu D-12: gld_init_* (dev) đọc gold cũ dev; gld_* (dev) đọc gold cũ dev + prd_batch; prd chỉ prd -> prd;
# dòng LEGACY_INIT lệch nguồn -> xoá mềm.
# Chỉ đọc, chỉ số đếm (không in poi_id, tên POI). Chạy trong notebook PySpark ở workspace sgr_visitvn_dev.
# Lưu output vào evidence/results/r04a_legacy_gold_gap.txt.
# S1 kích thước, version từng bảng nguồn ở 2 workspace.
# S2 poi_master: trùng legacy poi_id giữa dev và prd; lệch định danh / nội dung; trùng poi_id mới.
# S3 5 bảng nguồn còn lại: trùng theo legacy poi_id (và review_id).
# S4 map vận hành dev: dòng đã ghi thuộc nguồn nào, drift so với từng nguồn.
# S5 gld_srv_* dev (LEGACY_INIT) và S6 gld_init_* dev: poi_id thuộc nguồn nào (neither = sẽ xoá mềm).
from pyspark.sql import functions as F

SRC = {"dev": "sgr_visitvn_dev.lh_vv_gold.dbo", "prd": "sgr_visitvn_prd_batch.lh_vv_gold.dbo"}
GLD = "sgr_visitvn_dev.lh_vv_gold.dbo"
TABLES = ("poi_master", "poi_enrichment_display", "poi_detail", "poi_review", "poi_rating", "ai_enriched_poi")
ID_COLS = ["legacy_poi_id", "lang", "legacy_ingestion_source", "source_id", "source_name", "poi_id", "poi_id_status"]
CMP = ["business_sector", "business_category", "subcategory_tags", "operating_status", "is_verified", "is_bookable",
       "rating_overall", "rating_count", "destination_ids", "is_active"]
TARGETS = ("srv_poi_info", "srv_poi_multi_lang", "srv_poi_review", "srv_poi_amenity", "srv_poi_media_gallery")


def show(tag, df, n=50):
    print(f"## {tag}")
    print("\t".join(df.columns))
    for r in df.limit(n).collect():
        print("\t".join("" if v is None else str(v) for v in r))


def uuid_md5(a, b):
    h = F.md5(F.concat(a, b))
    return F.concat_ws("-", h.substr(1, 8), h.substr(9, 4), h.substr(13, 4), h.substr(17, 4), h.substr(21, 12))


def id_map(pm):
    sn = F.when(F.col("legacy_ingestion_source") == "google", F.lit("google")).when(
        F.col("legacy_ingestion_source") == "partner_portal", F.lit("partner"))
    ok = F.col("source_id").isNotNull() & (F.trim("source_id") != "")
    return (pm.select(F.col("poi_id").alias("legacy_poi_id"), "lang",
                      F.col("ingestion_source").alias("legacy_ingestion_source"), "source_id")
            .withColumn("source_name", sn)
            .withColumn("poi_id", F.when(ok & (F.col("source_name") == "google"), uuid_md5(F.lit("google"), F.col("source_id")))
                        .when(ok & (F.col("source_name") == "partner"), uuid_md5(F.col("source_id"), F.lit("partner"))))
            .withColumn("poi_id_status", F.when(F.col("poi_id").isNotNull(), "OK").otherwise("MISSING_EVIDENCE")))


# S1
rows = []
for env, db in SRC.items():
    for t in TABLES:
        df = spark.table(f"{db}.{t}")
        v = spark.sql(f"DESCRIBE HISTORY {db}.{t} LIMIT 1").first()["version"]
        a = df.agg(F.count("*").alias("n"), F.countDistinct("poi_id").alias("poi_d")).first()
        rows.append((env, t, int(v), int(a["n"]), int(a["poi_d"])))
show("S1 env table version rows distinct_legacy_poi_id", spark.createDataFrame(rows, "env string, tbl string, version long, n long, poi_d long"))

pm = {e: spark.table(f"{db}.poi_master") for e, db in SRC.items()}
mp = {e: id_map(pm[e]) for e in SRC}
show("S1b poi_master by env, ingestion_source, lang",
     pm["dev"].withColumn("env", F.lit("dev")).unionByName(pm["prd"].withColumn("env", F.lit("prd")), allowMissingColumns=True)
     .groupBy("env", "ingestion_source", "lang").count().orderBy("env", "ingestion_source", "lang"))

# S2
d = pm["dev"].select("poi_id", *[F.col(c).alias(f"d_{c}") for c in ["lang", "ingestion_source", "source_id", *CMP] if c in pm["dev"].columns or c in ("lang", "ingestion_source", "source_id")])
p = pm["prd"].select("poi_id", *[F.col(c).alias(f"p_{c}") for c in ["lang", "ingestion_source", "source_id", *CMP] if c in pm["prd"].columns or c in ("lang", "ingestion_source", "source_id")])
j = d.join(p, "poi_id", "full_outer")
cmp_cols = [c for c in CMP if f"d_{c}" in j.columns and f"p_{c}" in j.columns]
both = F.col("d_lang").isNotNull() & F.col("p_lang").isNotNull()
ident_diff = ~(F.col("d_lang").eqNullSafe(F.col("p_lang")) & F.col("d_ingestion_source").eqNullSafe(F.col("p_ingestion_source"))
               & F.col("d_source_id").eqNullSafe(F.col("p_source_id")))
agg = [F.sum((F.col("d_lang").isNotNull() & F.col("p_lang").isNull()).cast("int")).alias("dev_only"),
       F.sum((F.col("d_lang").isNull() & F.col("p_lang").isNotNull()).cast("int")).alias("prd_only"),
       F.sum(both.cast("int")).alias("both"),
       F.sum((both & ident_diff).cast("int")).alias("both_ident_diff")]
for c in cmp_cols:
    agg.append(F.sum((both & ~ident_diff & ~F.col(f"d_{c}").eqNullSafe(F.col(f"p_{c}"))).cast("int")).alias(f"diff_{c}"))
show("S2 poi_master legacy poi_id overlap dev vs prd", j.agg(*agg))

nd = mp["dev"].where("poi_id_status='OK'").select("poi_id", "legacy_poi_id", "lang").withColumn("e", F.lit("dev"))
npd = mp["prd"].where("poi_id_status='OK'").select("poi_id", "legacy_poi_id", "lang").withColumn("e", F.lit("prd"))
u = nd.unionByName(npd)
per = u.groupBy("poi_id").agg(F.collect_set("e").alias("envs"),
                              F.countDistinct("legacy_poi_id").alias("legacy_d"),
                              F.countDistinct(F.when(F.col("e") == "dev", F.col("legacy_poi_id"))).alias("dev_legacy_d"),
                              F.countDistinct(F.when(F.col("e") == "prd", F.col("legacy_poi_id"))).alias("prd_legacy_d"))
show("S2b new poi_id: envs, same legacy ids across envs?, rows",
     per.withColumn("envs", F.concat_ws("+", F.array_sort("envs")))
     .withColumn("same_legacy_set", F.col("legacy_d") == F.greatest("dev_legacy_d", "prd_legacy_d"))
     .groupBy("envs", "same_legacy_set").count().orderBy("envs", "same_legacy_set"))
show("S2c poi_id_status by env", mp["dev"].withColumn("env", F.lit("dev")).unionByName(mp["prd"].withColumn("env", F.lit("prd")))
     .groupBy("env", "poi_id_status").count().orderBy("env", "poi_id_status"))

# S3
rows = []
for t in TABLES[1:]:
    a = spark.table(f"{SRC['dev']}.{t}").select("poi_id").distinct()
    b = spark.table(f"{SRC['prd']}.{t}").select("poi_id").distinct()
    rows.append((t, a.count(), b.count(), a.join(b, "poi_id").count()))
show("S3 table dev_poi_d prd_poi_d both_poi_d", spark.createDataFrame(rows, "tbl string, dev_poi_d long, prd_poi_d long, both_poi_d long"))
rd = spark.table(f"{SRC['dev']}.poi_review").select("review_id", F.col("poi_id").alias("dp"))
rp = spark.table(f"{SRC['prd']}.poi_review").select("review_id", F.col("poi_id").alias("pp"))
show("S3b poi_review review_id overlap, same review_id different legacy poi_id",
     rd.join(rp, "review_id").agg(F.count("*").alias("both_n"), F.sum((~F.col("dp").eqNullSafe(F.col("pp"))).cast("int")).alias("poi_diff_n")))

# S4
st = spark.table(f"{GLD}.gld_poi_legacy_id_map").select(*ID_COLS)
for e in SRC:
    st = st.join(mp[e].select(*[F.col(c).alias(f"{e}_{c}") for c in ID_COLS]), F.col("legacy_poi_id") == F.col(f"{e}_legacy_poi_id"), "left")
in_d, in_p = F.col("dev_legacy_poi_id").isNotNull(), F.col("prd_legacy_poi_id").isNotNull()


def same(e):
    x = None
    for c in ID_COLS[1:]:
        t = F.col(c).eqNullSafe(F.col(f"{e}_{c}"))
        x = t if x is None else x & t
    return x


show("S4 ops map stored rows: in_dev in_prd same_as_dev same_as_prd rows",
     st.groupBy(in_d.alias("in_dev"), in_p.alias("in_prd"),
                F.when(in_d, same("dev")).alias("same_as_dev"), F.when(in_p, same("prd")).alias("same_as_prd"))
     .count().orderBy(F.desc("count")))

# S5 / S6
dev_ids = mp["dev"].where("poi_id_status='OK'").select("poi_id").distinct().withColumn("_d", F.lit(1))
prd_ids = mp["prd"].where("poi_id_status='OK'").select("poi_id").distinct().withColumn("_p", F.lit(1))
rows = []
for prefix, only_legacy in (("gld_", True), ("gld_init_", False)):
    for t in TARGETS:
        df = spark.table(f"{GLD}.{prefix}{t}")
        if "load_origin" in df.columns and only_legacy:
            df = df.where("load_origin = 'LEGACY_INIT'")
        df = df.select("poi_id", "deleted_at").join(dev_ids, "poi_id", "left").join(prd_ids, "poi_id", "left")
        for r in (df.groupBy(F.coalesce("_d", F.lit(0)).alias("d"), F.coalesce("_p", F.lit(0)).alias("p"),
                             F.col("deleted_at").isNotNull().alias("deleted")).count().collect()):
            rows.append((prefix + t, int(r["d"]), int(r["p"]), bool(r["deleted"]), int(r["count"])))
show("S5/S6 target in_dev_src in_prd_src deleted rows (gld_ = LEGACY_INIT only)",
     spark.createDataFrame(rows, "tbl string, in_dev_src int, in_prd_src int, deleted boolean, n long")
     .orderBy("tbl", "in_dev_src", "in_prd_src", "deleted"), 200)
