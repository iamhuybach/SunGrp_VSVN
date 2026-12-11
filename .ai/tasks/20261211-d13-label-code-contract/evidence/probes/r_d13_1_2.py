# Môi trường: Fabric DEV, chạy trong CÙNG phiên NB_CREATE_DDL ngay sau d13constpy (dùng hằng INFO_NEW, AMENITY_NEW,
#   SLV_AM_NEW, ML_NEW, ML_INIT_NEW, BAK, FILL_MARK, optional_cols). Dán thành một cell tạm, KHÔNG lưu vào notebook. Chỉ đọc.
# Mục đích: runtime-runbook.md bước 3, R-D13-1 (schema 7 bảng, manifest backup, marker) và R-D13-2 (count, khoá, tập khoá
#   amenity sau đổi tên = backup). Chạy TRƯỚC mọi lần chạy node.
# Kết quả: copy output JSON vào evidence/results/r03_nodes.json (mục r_d13_1, r_d13_2). Chỉ số đếm, tên cột; không có dữ liệu.
import json

S, G = "lh_vv_silver.dbo", "lh_vv_gold.dbo"
EXPECT = {
    f"{S}.slv_poi_amenity": SLV_AM_NEW,
    f"{G}.gld_srv_poi_info": INFO_NEW,
    f"{G}.gld_init_srv_poi_info": INFO_NEW,
    f"{G}.gld_srv_poi_multi_lang": ML_NEW,
    f"{G}.gld_init_srv_poi_multi_lang": ML_INIT_NEW,
    f"{G}.gld_srv_poi_amenity": AMENITY_NEW,
    f"{G}.gld_init_srv_poi_amenity": AMENITY_NEW,
}
BAK_KEYS_ALL = ("vv.bak.src_fq", "vv.bak.src_version", "vv.bak.schema_hash", "vv.bak.rows", "vv.bak.attempt")


def _props(fq):
    return {r["key"]: r["value"] for r in spark.sql(f"SHOW TBLPROPERTIES {fq}").collect()}


def _norm(t):
    t = t.upper().replace(" NOT NULL", "")
    return {"INT": "INT", "INTEGER": "INT"}.get(t, t)


r1 = {}
for fq, cols in EXPECT.items():
    fields = spark.table(fq).schema.fields
    have = [(f.name.lower(), f.dataType.simpleString().upper(), f.nullable) for f in fields]
    have_names = [n for n, _t, _nl in have]
    want = [(n.lower(), _norm(t), "NOT NULL" not in t.upper()) for n, t in cols
            if n.lower() not in optional_cols(fq) or n.lower() in have_names]
    names_ok = have_names == [n for n, _t, _nl in want]
    type_diff = [n for (n, t, _), (_n2, t2, _2) in zip(have, want) if names_ok and _norm(t) != t2]
    null_diff = [n for (n, _t, nl), (_n2, _t2, nl2) in zip(have, want) if names_ok and nl != nl2]
    props = _props(fq + BAK) if spark.catalog.tableExists(fq + BAK) else {}
    r1[fq] = {
        "names_ok": names_ok,
        "names": None if names_ok else have_names,
        "type_diff": type_diff,
        "nullability_diff": null_diff,  # thông tin: gld_srv_poi_multi_lang poi_id/lang nullable từ trước (P03)
        "bak_manifest_ok": all(k in props for k in BAK_KEYS_ALL),
        "mark": _props(fq).get(FILL_MARK),
    }

r2 = {}
for fq in (f"{G}.gld_srv_poi_info", f"{G}.gld_init_srv_poi_info"):
    row = spark.sql(f"SELECT count(*) n, count(DISTINCT poi_id) k FROM {fq}").first()
    r2[fq] = {"n": row["n"], "k": row["k"], "bak_rows": int(_props(fq + BAK)["vv.bak.rows"])}
for fq in (f"{G}.gld_srv_poi_amenity", f"{G}.gld_init_srv_poi_amenity"):
    row = spark.sql(f"SELECT count(*) n, count(DISTINCT struct(poi_id, amenity_group, amenity, lang)) k FROM {fq}").first()
    live_new = f"SELECT poi_id, amenity_group, amenity, lang FROM {fq} WHERE deleted_at IS NULL"
    live_bak = f"SELECT poi_id, enum_group_code, enum_code, lang FROM {fq}{BAK} WHERE deleted_at IS NULL"
    r2[fq] = {
        "n": row["n"], "k": row["k"], "bak_rows": int(_props(fq + BAK)["vv.bak.rows"]),
        "bak_minus_live": spark.sql(f"SELECT count(*) c FROM ({live_bak} EXCEPT {live_new})").first()["c"],
        "live_minus_bak": spark.sql(f"SELECT count(*) c FROM ({live_new} EXCEPT {live_bak})").first()["c"],
    }
for fq in (f"{S}.slv_poi_amenity", f"{G}.gld_srv_poi_multi_lang", f"{G}.gld_init_srv_poi_multi_lang"):
    r2[fq] = {"n": spark.table(fq).count(), "bak_rows": int(_props(fq + BAK)["vv.bak.rows"])}

ok = (all(v["names_ok"] and not v["type_diff"] and v["bak_manifest_ok"] for v in r1.values())
      and all(v["n"] == v["bak_rows"] and v.get("k", v["n"]) == v["n"] for v in r2.values())
      and all(v.get("bak_minus_live", 0) == 0 and v.get("live_minus_bak", 0) == 0 for v in r2.values()))
print(json.dumps({"r_d13_1": r1, "r_d13_2": r2, "pass": ok}, ensure_ascii=False, indent=1))
