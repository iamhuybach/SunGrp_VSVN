# MỘT CELL GOM MỌI KIỂM TRA CHỈ ĐỌC CÒN THIẾU (2026-12-13). Môi trường: Fabric DEV (sgr_visitvn_dev), cell PySpark gắn lh_vv_gold.
# Chỉ đọc, chỉ tạo temp view. Không ghi bảng, không lấy khoá. Chỉ in số đếm, version, tên host, mã ngành: không in URL, poi_id, media_id.
# Không cần sửa tham số. Một phần lỗi thì các phần khác vẫn chạy. Chép nguyên khối JSON giữa BEGIN và END gửi Main.
# Phần cover: bước 1 (p03), 2, 3 (p02 BEFORE) của task 20261213-gld-gallery-cover-image.
# Phần is_active: K-HIST, K-DUR, khoá của task 20261212-gld-info-is-active-retention.
# Phần d13: R-D13-3..6 (dòng do node ghi, theo D-24) của task 20261211-d13-label-code-contract.
import json
import time

GOLD, SLV, CTRL = "lh_vv_gold.dbo", "lh_vv_silver.dbo", "lh_vv_ctrl.dbo"
G = f"{GOLD}.gld_srv_poi_media_gallery"
S = f"{SLV}.slv_poi_media_info"
RES, SEC = {}, {}


def many(sql):
    return [r.asDict() for r in spark.sql(sql).collect()]


def head(fq):
    return int(spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()["version"])


def attempt(fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        return f"LỖI {type(e).__name__}: {str(e)[:200]}"


def history(fq, n):
    return [{"version": int(r["version"]), "ts": str(r["timestamp"]), "operation": r["operation"], "meta": r["userMetadata"]}
            for r in spark.sql(f"DESCRIBE HISTORY {fq} LIMIT {n}").collect()]


def section(name, fn):
    t0 = time.time()
    try:
        RES[name] = fn()
    except Exception as e:  # noqa: BLE001 - một phần lỗi không chặn phần khác
        RES[name] = {"error": f"{type(e).__name__}: {str(e)[:600]}"}
    SEC[name] = round(time.time() - t0, 1)
    print(f"{name}: {'LỖI' if isinstance(RES[name], dict) and 'error' in RES[name] else 'xong'} ({SEC[name]} s)")


def versions():
    # Sau RUN legacy 7.3: map 6, info 4, multi_lang 36, review 21, media 23, amenity 4. Trùng thì r09_checks_gld.json (p11) còn đúng.
    names = ("gld_poi_legacy_id_map", "gld_srv_poi_info", "gld_srv_poi_multi_lang", "gld_srv_poi_review",
             "gld_srv_poi_media_gallery", "gld_srv_poi_amenity")
    return {n: attempt(lambda n=n: head(f"{GOLD}.{n}")) for n in names} | {"slv_poi_media_info": attempt(lambda: head(S))}


def lock():
    return many(f"""SELECT watermark_id, status, lock_exec_id, CAST(lock_at AS STRING) AS lock_at, CAST(updated_at AS STRING) AS updated_at
    FROM {CTRL}.ctrl_mng_watermark WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M'""")


def node_runs(table, n):
    return many(f"""SELECT exec_id, status, get_json_object(qg_json, '$.mode') AS mode, get_json_object(qg_json, '$.force') AS forced,
    entity_rows, inserted_rows, updated_rows, deactivated_rows, duration_ms, trg_version, CAST(started_at AS STRING) AS started_at
    FROM {CTRL}.ctrl_log_table_run WHERE trg_tbl = '{table}' ORDER BY started_at DESC LIMIT {n}""")


def cover_baseline():
    last = many(f"""SELECT exec_id, trg_version, src_versions_json FROM {CTRL}.ctrl_log_table_run
    WHERE trg_tbl = 'gld_srv_poi_media_gallery' AND status = 'SUCCESS' AND get_json_object(qg_json, '$.mode') = 'RUN'
    ORDER BY started_at DESC LIMIT 1""")
    found = [int(v["v"]) for fq, v in json.loads(last[0]["src_versions_json"] or "{}").items()
             if fq.lower().endswith("slv_poi_media_info")] if last else []
    if len(found) != 1:
        raise RuntimeError(f"không xác định được P0 từ log: {found}")
    p0, silver = found[0], head(S)
    out = {"p0": p0, "p0_exec_id": last[0]["exec_id"], "p0_trg_version": last[0]["trg_version"], "silver_head": silver,
           "v_before": head(G), "info_version": head(f"{GOLD}.gld_srv_poi_info"),
           "edge": many(f"""SELECT watermark_id, last_src_version, status, CAST(updated_at AS STRING) AS updated_at
           FROM {CTRL}.ctrl_mng_watermark WHERE watermark_id = 'wm_e__gld_srv_poi_media_gallery__slv_poi_media_info'"""),
           "gallery_history": history(G, 6), "runs": node_runs("gld_srv_poi_media_gallery", 8)}
    out["silver_after_p0"] = [h for h in history(S, 20) if h["version"] > p0]
    out["p0_rows"] = many(f"SELECT count(*) AS n FROM {S} VERSION AS OF {p0}")[0]["n"]
    return out


def cover_hosts():
    return many(f"""SELECT CASE WHEN load_origin = 'LEGACY_INIT' THEN 'LEGACY_INIT' ELSE 'NODE' END AS owner, source_name,
    coalesce(parse_url(trim(blob_url), 'HOST'), '(key, không phải URL)') AS host,
    count(*) AS img_n, count(DISTINCT CASE WHEN is_cover THEN poi_id END) AS cover_poi_n,
    count_if(lower(blob_url) LIKE '%sig=%' OR lower(blob_url) LIKE '%signature=%') AS signed_n
    FROM {G} WHERE deleted_at IS NULL AND coalesce(is_active, true) AND coalesce(trim(blob_url), '') <> ''
    GROUP BY 1, 2, 3 ORDER BY 1, 2, 4 DESC LIMIT 50""")


def cover_rule_before():
    # Nội dung chép từ p02_cover_rule.py, nhánh BEFORE. P0 và V_BEFORE lấy từ cover_baseline.
    base = RES.get("cover_baseline") or {}
    if "p0" not in base:
        raise RuntimeError("thiếu P0 (cover_baseline lỗi)")
    PHASE, P0, V_BEFORE = "BEFORE", base["p0"], base["v_before"]
    IMG = "coalesce(trim(blob_url), '') <> ''"
    ELIG = f"coalesce(is_active, true) AND {IMG}"
    COVER = (f"{ELIG} AND row_number() OVER (PARTITION BY poi_id ORDER BY CASE WHEN {ELIG} THEN 0 ELSE 1 END, "
             "is_cover DESC NULLS LAST, display_order ASC NULLS LAST, media_id ASC) = 1")
    BIZ = ("source_name", "photo_api_uri", "display_order", "width_px", "height_px", "photographer", "blob_url",
           "thumbnail_url", "is_active")


    def one(sql):
        return {k: int(v or 0) for k, v in spark.sql(sql).first().asDict().items()}


    def diff(a, b):
        return "(" + " OR ".join(f"NOT ({a}.{c} <=> {b}.{c})" for c in BIZ) + ")"


    spark.sql(f"""SELECT media_id, poi_id, {', '.join(BIZ)}, is_cover AS old_cover, ({COVER}) AS new_cover, {IMG} AS img
    FROM {S} VERSION AS OF {int(P0)} WHERE deleted_at IS NULL""").createOrReplaceTempView("cr_src")
    spark.sql(f"SELECT *, {IMG} AS img FROM {G} VERSION AS OF {int(V_BEFORE)}").createOrReplaceTempView("cr_old")
    out = {"phase": PHASE, "p0": P0, "v_before": V_BEFORE}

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
        final = """SELECT poi_id, media_id, display_order, new_cover AS cov, img, false AS leg FROM cr_src
        WHERE coalesce(is_active, true)
        UNION ALL SELECT t.poi_id, t.media_id, t.display_order, coalesce(t.is_cover, false), t.img, true
        FROM cr_old t LEFT ANTI JOIN cr_src s ON s.media_id = t.media_id AND s.poi_id = t.poi_id
        WHERE t.load_origin = 'LEGACY_INIT' AND t.deleted_at IS NULL AND coalesce(t.is_active, true)"""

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
    return out


def active_hist():
    fq = f"{GOLD}.gld_srv_poi_info"
    return {"history": history(fq, 10), "runs": node_runs("gld_srv_poi_info", 20), "flags": many(f"""
    SELECT coalesce(load_origin, 'NODE') AS owner, is_active, deleted_at IS NOT NULL AS soft_deleted, count(*) AS n
    FROM {fq} GROUP BY 1, 2, 3 ORDER BY 1, 2, 3 LIMIT 50""")}


def d13_info():
    return {"mismatch": many(f"""WITH i AS (SELECT poi_id, business_sector, business_category FROM {GOLD}.gld_srv_poi_info
    WHERE deleted_at IS NULL AND coalesce(load_origin, '') <> 'LEGACY_INIT'),
    e AS (SELECT DISTINCT poi_id, business_sector, business_category_code FROM {SLV}.slv_poi_entity_non_enrich WHERE deleted_at IS NULL)
    SELECT (SELECT count(*) FROM i) AS node_row_n, count(*) AS mismatch_n FROM i LEFT ANTI JOIN e
    ON e.poi_id = i.poi_id AND e.business_sector <=> i.business_sector AND e.business_category_code <=> i.business_category"""),
    "sector_not_in_dict": many(f"""SELECT i.business_sector, coalesce(i.load_origin, 'NODE') AS owner, count(*) AS n FROM {GOLD}.gld_srv_poi_info i
    LEFT ANTI JOIN (SELECT DISTINCT business_sector_code FROM {SLV}.slv_ref_dictionary_amenities WHERE deleted_at IS NULL) d
    ON d.business_sector_code = i.business_sector
    WHERE i.deleted_at IS NULL AND i.business_sector IS NOT NULL AND i.business_sector <> 'other' GROUP BY 1, 2 ORDER BY n DESC LIMIT 50""")}


def d13_multi_lang():
    src = f"""FROM {GOLD}.gld_srv_poi_multi_lang m JOIN {GOLD}.gld_srv_poi_info i ON i.poi_id = m.poi_id"""
    return {"label_null": many(f"""SELECT * FROM (SELECT i.business_sector, i.business_category,
    count_if(m.business_sector_label IS NULL) AS sector_label_null_n, count_if(m.business_category_label IS NULL) AS category_label_null_n
    {src} WHERE m.deleted_at IS NULL AND i.business_sector IS NOT NULL AND coalesce(m.load_origin, '') <> 'LEGACY_INIT' GROUP BY 1, 2) x
    WHERE sector_label_null_n > 0 OR category_label_null_n > 0 ORDER BY 1, 2 LIMIT 50"""),
    "sector_label_mismatch": many(f"""SELECT m.lang, count(*) AS checked_n, count_if(NOT (m.business_sector_label <=> sec.lbl)) AS mismatch_n
    {src} JOIN (SELECT business_sector_code, lang, min(business_sector) AS lbl FROM {SLV}.slv_ref_dictionary_amenities
    WHERE deleted_at IS NULL GROUP BY 1, 2) sec ON sec.business_sector_code = i.business_sector AND sec.lang = m.lang
    WHERE m.deleted_at IS NULL AND coalesce(m.load_origin, '') <> 'LEGACY_INIT' GROUP BY 1 ORDER BY 1""")}


def d13_amenity():
    return {"gold": many(f"""SELECT coalesce(load_origin, 'NODE') AS owner, count_if(deleted_at IS NULL) AS live_n,
    count_if(deleted_at IS NULL AND category_group IS NULL) AS cg_null_n FROM {GOLD}.gld_srv_poi_amenity GROUP BY 1 ORDER BY 1"""),
    "gold_dup_key": many(f"""SELECT count(*) AS dup_key_n FROM (SELECT poi_id, amenity_group, amenity, lang
    FROM {GOLD}.gld_srv_poi_amenity GROUP BY 1, 2, 3, 4 HAVING count(*) > 1) x"""),
    "backup": attempt(lambda: many(f"SELECT count_if(deleted_at IS NULL) AS bak_live_n FROM {GOLD}.gld_srv_poi_amenity_bak_20261211")),
    "silver": many(f"""SELECT count_if(deleted_at IS NULL) AS live_n, count_if(deleted_at IS NULL AND category_group_code IS NULL) AS cgc_null_n,
    count_if(deleted_at IS NULL AND category_group IS NULL) AS cg_null_n FROM {SLV}.slv_poi_amenity""")}


for _name, _fn in (("versions", versions), ("lock", lock), ("cover_baseline", cover_baseline), ("cover_hosts", cover_hosts),
                   ("cover_rule_before", cover_rule_before), ("active_hist", active_hist), ("d13_info", d13_info),
                   ("d13_multi_lang", d13_multi_lang), ("d13_amenity", d13_amenity), ("versions_end", versions)):
    section(_name, _fn)
RES["elapsed_s"] = SEC
print("===== BEGIN VSVN_CHECK =====")
print(json.dumps(RES, ensure_ascii=False, indent=1, default=str))
print("===== END VSVN_CHECK =====")
