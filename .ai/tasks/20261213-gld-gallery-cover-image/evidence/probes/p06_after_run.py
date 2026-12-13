# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark gắn lh_vv_gold. Chỉ đọc, chỉ tạo temp view, chỉ in số đếm.
# Chạy sau MỖI lần RUN của node gallery (bước 7-8 và bước 9 của runbook). Không cần sửa tham số.
# In: dòng log RUN mới nhất, version, khoá, và p02 phase AFTER so V_BEFORE = 23 với version hiện tại. Chép JSON gửi Main.
import json
G = "lh_vv_gold.dbo.gld_srv_poi_media_gallery"
S = "lh_vv_silver.dbo.slv_poi_media_info"
PHASE, P0, V_BEFORE = "AFTER", 7, 23


def head(fq):
    return int(spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()["version"])


r = spark.sql("""SELECT * FROM lh_vv_ctrl.dbo.ctrl_log_table_run WHERE trg_tbl = 'gld_srv_poi_media_gallery'
AND get_json_object(qg_json, '$.mode') = 'RUN' ORDER BY started_at DESC LIMIT 1""").first().asDict()
qg = json.loads(r["qg_json"] or "{}")
V_AFTER = head(G)
res = {"run": {k: r[k] for k in ("exec_id", "status", "entity_rows", "inserted_rows", "updated_rows", "deactivated_rows",
                                  "trg_version", "duration_ms", "started_at", "error_message")}
       | {"force": qg.get("force"), "blocks": qg.get("blocks"), "warns": qg.get("warns"),
          "src": {k: v.get("v") for k, v in json.loads(r["src_versions_json"] or "{}").items()}},
       "versions": {"gallery": V_AFTER, "info": head("lh_vv_gold.dbo.gld_srv_poi_info"), "silver_media": head(S)},
       "history": [{"version": int(h["version"]), "operation": h["operation"], "meta": h["userMetadata"]}
                   for h in spark.sql(f"DESCRIBE HISTORY {G} LIMIT 3").collect()],
       "lock": [x.asDict() for x in spark.sql("""SELECT status, lock_exec_id, CAST(lock_at AS STRING) AS lock_at
       FROM lh_vv_ctrl.dbo.ctrl_mng_watermark WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M'""").collect()]}
if V_AFTER > V_BEFORE:
    # Nội dung chép từ p02_cover_rule.py, nhánh AFTER.
    IMG = "coalesce(trim(blob_url), '') <> ''"
    ELIG = f"coalesce(is_active, true) AND {IMG}"
    COVER = (f"{ELIG} AND row_number() OVER (PARTITION BY poi_id ORDER BY CASE WHEN {ELIG} THEN 0 ELSE 1 END, "
             "is_cover DESC NULLS LAST, display_order ASC NULLS LAST, media_id ASC) = 1")
    BIZ = ("source_name", "photo_api_uri", "display_order", "width_px", "height_px", "photographer", "blob_url",
           "thumbnail_url", "is_active")
    LIVE = "deleted_at IS NULL AND coalesce(is_active, true)"


    def one(sql):
        return {k: int(v or 0) for k, v in spark.sql(sql).first().asDict().items()}


    def diff(a, b):
        return "(" + " OR ".join(f"NOT ({a}.{c} <=> {b}.{c})" for c in BIZ) + ")"


    spark.sql(f"""SELECT media_id, poi_id, {', '.join(BIZ)}, is_cover AS old_cover, ({COVER}) AS new_cover, {IMG} AS img
    FROM {S} VERSION AS OF {int(P0)} WHERE deleted_at IS NULL""").createOrReplaceTempView("cr_src")
    spark.sql(f"SELECT *, {IMG} AS img FROM {G} VERSION AS OF {int(V_BEFORE)}").createOrReplaceTempView("cr_old")
    out = {"phase": PHASE, "p0": P0, "v_before": V_BEFORE, "v_after": V_AFTER}

    spark.sql(f"SELECT *, {IMG} AS img FROM {G} VERSION AS OF {int(V_AFTER)}").createOrReplaceTempView("cr_new")
    final = f"""SELECT poi_id, media_id, display_order, coalesce(is_cover, false) AS cov, img,
    load_origin IS NOT NULL AS leg FROM cr_new WHERE {LIVE}"""
    keep = """t LEFT ANTI JOIN cr_src s ON s.media_id = t.media_id AND s.poi_id = t.poi_id
    WHERE t.load_origin = 'LEGACY_INIT'"""
    out["isolation"] = one(f"""SELECT
    (SELECT count(*) FROM (SELECT t.* FROM cr_old {keep} EXCEPT ALL SELECT t.* FROM cr_new {keep})) AS legacy_lost_n,
    (SELECT count(*) FROM (SELECT t.* FROM cr_new {keep} EXCEPT ALL SELECT t.* FROM cr_old {keep})) AS legacy_gained_n""")
    out["isolation"] |= one(f"""SELECT count_if(b.poi_id IS NULL OR b.deleted_at IS NOT NULL OR b.load_origin IS NOT NULL
    OR {diff('a', 'b')}) AS node_other_changed_n, count_if(NOT (a.is_cover <=> b.is_cover)) AS node_cover_changed_n,
    count_if(NOT a.img) AS node_blank_before_n, count_if(NOT b.img AND b.deleted_at IS NULL) AS node_blank_after_n
    FROM cr_old a LEFT JOIN cr_new b ON a.media_id = b.media_id AND a.poi_id = b.poi_id
    WHERE a.load_origin IS NULL AND a.deleted_at IS NULL""")
    # STATE-001: dòng LEGACY_INIT mà silver cũng phát (node nhận dòng). ROLLBACK phải trả đúng cover và nội dung cũ.
    out["isolation"] |= one(f"""SELECT count(*) AS takeover_n,
    count_if(b.poi_id IS NULL OR NOT ((a.deleted_at IS NULL) <=> (b.deleted_at IS NULL)) OR {diff('a', 'b')}) AS takeover_content_changed_n,
    count_if(NOT (a.is_cover <=> b.is_cover)) AS takeover_cover_changed_n
    FROM cr_old a LEFT SEMI JOIN cr_src s ON a.media_id = s.media_id AND a.poi_id = s.poi_id
    LEFT JOIN cr_new b ON a.media_id = b.media_id AND a.poi_id = b.poi_id WHERE a.load_origin IS NOT NULL""")


    spark.sql(final).createOrReplaceTempView("cr_final")
    BIG = "coalesce(CAST(display_order AS BIGINT), 9223372036854775807)"
    out["rule"] = one(f"""WITH r AS (SELECT *, row_number() OVER (PARTITION BY poi_id, cov
    ORDER BY display_order ASC NULLS LAST, media_id) AS rn FROM cr_final),
    p AS (SELECT poi_id, count_if(cov AND NOT leg) AS nc, count_if(cov AND NOT leg AND img) AS nci, count_if(NOT leg AND img) AS ni,
    count_if(cov AND leg) AS lc, count_if(cov AND leg AND img) AS lci, count_if(leg AND img) AS li,
    count_if(cov AND rn = 1 AND img) AS pick_img, count_if(cov AND rn = 1 AND leg) AS pick_leg,
    min(CASE WHEN cov AND img THEN {BIG} END) AS o_img, min(CASE WHEN cov AND NOT img THEN {BIG} END) AS o_blank
    FROM r GROUP BY poi_id)
    SELECT count(*) AS poi_n, count_if(nc > 1) AS node_multi_cover_n, count_if(nc > nci) AS node_cover_blank_n,
    count_if(ni > 0 AND nci = 0) AS node_img_no_cover_n,
    count_if((ni > 0 OR lci > 0) AND pick_img = 0) AS pick_blank_avoidable_n,
    count_if(o_blank <= o_img) AS pick_order_risk_n,
    count_if(ni = 0 AND lc > 0 AND lci = 0 AND li > 0) AS legacy_cover_blank_other_img_n,
    count_if(ni = 0 AND nc + lc = 0 AND li > 0) AS no_cover_legacy_img_n,
    count_if(nc > 0 AND pick_leg = 1) AS legacy_beats_node_n, count_if(nc + lc > 1) AS two_cover_n,
    count_if(ni + li = 0) AS no_image_n, count_if(pick_img = 1) AS api_cover_with_image_n FROM p""")
    res["rule_after"] = out
print("===== BEGIN VSVN_AFTER =====")
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
print("===== END VSVN_AFTER =====")
