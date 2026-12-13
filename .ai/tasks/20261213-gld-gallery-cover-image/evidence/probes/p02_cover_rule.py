# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark gắn lh_vv_gold. Chỉ đọc, chỉ tạo temp view, chỉ in số đếm.
# BEFORE: dự đoán kết quả của quy tắc mới trên silver P0. AFTER: kiểm bảng thật. ROLLBACK: so với V_BEFORE.
import json
G = "lh_vv_gold.dbo.gld_srv_poi_media_gallery"
S = "lh_vv_silver.dbo.slv_poi_media_info"
PHASE, P0, V_BEFORE, V_AFTER = "BEFORE", None, None, None   # điền số version; V_AFTER chỉ dùng cho AFTER và ROLLBACK
assert PHASE in ("BEFORE", "AFTER", "ROLLBACK") and P0 is not None and V_BEFORE is not None
assert PHASE == "BEFORE" or V_AFTER is not None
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

if PHASE == "BEFORE":
    # SQL-001: node cũng chặn pk_null, pk_duplicate trước khi ghi; đếm ở đây để biết sớm.
    out["source"] = one("""SELECT count(*) AS row_n, count_if(media_id IS NULL OR poi_id IS NULL) AS null_key_n,
    count_if(NOT coalesce(is_active, true)) AS inactive_n,
    (SELECT count(*) FROM (SELECT 1 FROM cr_src GROUP BY media_id, poi_id HAVING count(*) > 1)) AS duplicate_key_group_n FROM cr_src""")
    spark.sql(f"""SELECT s.poi_id IS NOT NULL AS s_in, t.poi_id IS NOT NULL AS t_in, t.load_origin IS NOT NULL AS own,
    t.deleted_at IS NOT NULL AS del, s.old_cover, s.new_cover, t.is_cover AS t_cover, s.img AS s_img, t.img AS t_img,
    {diff('s', 't')} AS biz FROM cr_src s FULL OUTER JOIN cr_old t
    ON s.media_id = t.media_id AND s.poi_id = t.poi_id""").createOrReplaceTempView("cr_j")
    node = "s_in AND t_in AND NOT own AND NOT del"
    out["plan"] = one(f"""SELECT count_if(s_in AND NOT t_in) AS inserted_n,
    count_if(t_in AND NOT s_in AND NOT own AND NOT del) AS deactivated_n,
    count_if(s_in AND t_in AND NOT own AND del) AS revived_n,
    count_if({node} AND biz) AS content_drift_n,
    count_if({node} AND NOT (t_cover <=> old_cover)) AS old_cover_drift_n,
    count_if(s_in AND t_in AND own) AS takeover_n,
    count_if(s_in AND t_in AND own AND NOT del AND t_img AND NOT s_img) AS takeover_image_lost_n,
    count_if(s_in AND t_in AND own AND del) AS takeover_revived_n,
    count_if(s_in AND t_in AND own AND biz) AS takeover_content_drift_n,
    count_if(s_in AND t_in AND own AND NOT (t_cover <=> old_cover)) AS takeover_cover_drift_n,
    count_if(s_in AND t_in AND own AND NOT (t_cover <=> new_cover)) AS takeover_flip_n,
    count_if({node} AND t_cover AND NOT new_cover) AS flip_off_n,
    count_if({node} AND NOT coalesce(t_cover, false) AND new_cover) AS flip_on_n,
    count_if(s_in AND t_in AND (own OR del OR biz OR NOT (t_cover <=> new_cover))) AS updated_n FROM cr_j""")
    final = f"""SELECT poi_id, media_id, display_order, new_cover AS cov, img, false AS leg FROM cr_src
    WHERE coalesce(is_active, true)
    UNION ALL SELECT t.poi_id, t.media_id, t.display_order, coalesce(t.is_cover, false), t.img, true
    FROM cr_old t LEFT ANTI JOIN cr_src s ON s.media_id = t.media_id AND s.poi_id = t.poi_id
    WHERE t.load_origin = 'LEGACY_INIT' AND t.deleted_at IS NULL AND coalesce(t.is_active, true)"""
else:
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
print(json.dumps(out, ensure_ascii=False, indent=1))
