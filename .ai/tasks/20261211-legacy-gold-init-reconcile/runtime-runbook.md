# Hướng dẫn kiểm chứng runtime: 20261211-legacy-gold-init-reconcile

Trạng thái: `CHỜ CHẠY`.

## Phạm vi và môi trường

Người dùng chạy mọi probe và notebook trên Fabric DEV, rồi gửi JSON cho Main. Agent không chạy Fabric. Main phân tích từng summary trước khi cho RUN. Trước khi lưu summary vào `evidence/results/`, đổi `destination.raw_samples` thành `[]` vì trường này có thể chứa ID POI; giữ `raw_kept_n`.

| Mục | Giá trị |
|---|---|
| Workspace | `sgr_visitvn_dev` (notebook phải mở ở đúng workspace này) |
| Notebook | `NB_SETUP_LEGACY_GOLD_POI`, cell tham số: `p_mode`, `p_scope`, `p_pin_json`, `p_target_ws` |
| Lakehouse | `lh_vv_gold` (đích, gold cũ), `lh_vv_silver` (từ điển), `lh_vv_ctrl` (khoá) |
| Nguồn scope `gld_init` | `sgr_visitvn_dev` |
| Nguồn scope `gld` | `sgr_visitvn_prd_batch`, rồi `sgr_visitvn_dev`; nguồn đầu thắng khi trùng POI |
| Khoá | `gld_init`: không. `gld` RUN: `PL_VV_TRANS_SLV_TO_GLD_30M`. PLAN không lấy khoá |

Sáu bảng đích mỗi scope, trong `lh_vv_gold.dbo`, theo thứ tự commit:

| Thứ tự | Slot trong summary | `gld_init` | `gld` |
|---|---|---|---|
| 1 | `map` | `gld_init_poi_legacy_id_map` | `gld_poi_legacy_id_map` |
| 2 | `info` | `gld_init_srv_poi_info` | `gld_srv_poi_info` |
| 3 | `multi_lang` | `gld_init_srv_poi_multi_lang` | `gld_srv_poi_multi_lang` |
| 4 | `review` | `gld_init_srv_poi_review` | `gld_srv_poi_review` |
| 5 | `media` | `gld_init_srv_poi_media_gallery` | `gld_srv_poi_media_gallery` |
| 6 | `amenity` | `gld_init_srv_poi_amenity` | `gld_srv_poi_amenity` |

Mục tiêu thời gian (D-07), không tính khởi động Spark session: RUN `gld_init` tối đa 6 phút (360 s), RUN `gld` tối đa 15 phút (900 s). Số dùng để so là `timing.total_s`.

**Giới hạn dữ liệu.** File lưu trong repo chỉ có số đếm, version và tham số. Không lưu tên, ID POI hay dữ liệu cá nhân. Trước khi gửi hoặc lưu summary, nếu `destination.raw_samples` khác `[]` thì thay bằng `[]` và giữ `raw_kept_n`. Các `display()` của probe chỉ xem trên Fabric, không chép ra.

## Điều kiện tiên quyết

**Bước 0.** Làm đủ các mục sau trước bước 1.

1. Dừng lịch `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H` và Copy Job `<CẦN NGƯỜI DÙNG CUNG CẤP: tên Copy Job>`. Giữ dừng qua hết bước 7.3. Sau 7.3 cũng chưa bật: D-13 quyết định, vì node hiện ghi hằng `is_active = true` và sẽ bật lại POI inactive.
2. Deploy bản mới của `NB_SETUP_LEGACY_GOLD_POI` lên `sgr_visitvn_dev`. Kiểm trên Fabric: cell chính có `mark("media_preflight")`, `detail_dup_id_n` và `"timing": TIMING`. Thiếu một mục thì chưa phải bản mới.
3. Không có run nào khác đang đọc hoặc ghi 12 bảng đích, gồm notebook chạy tay. Không dùng bản copy `NB_TMP_P10_TIMING`.
4. Không chạy `VACUUM` trên 12 bảng đích và các bảng gold cũ cho tới khi xong task: rollback và pin cần các version cũ.
5. Kiểm khoá luồng:

```sql
SELECT watermark_id, status, lock_exec_id, lock_at, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id IN ('wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M',
                       'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M',
                       'wm_flow__PL_VV_TRANS_SLV_TO_GLD_1H');
```

Kỳ vọng: có dòng `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M`, và `lock_exec_id` là NULL ở mọi dòng trả về.

**Dừng khi:** lịch còn bật, notebook chưa phải bản mới, thiếu dòng khoá 30M, hoặc còn `lock_exec_id`.

## Baseline trước khi chạy

Baseline đã có trong repo, không cần chạy lại:

- `evidence/results/p10_plan_summary_before.json`: summary PLAN cũ của hai scope, gồm `pins`.
- `evidence/results/p10_stage_timing.json`: PLAN cũ mất 674.69 s (`gld_init`) và 2615.31 s (`gld`), không tính session.
- `evidence/results/p10_run_history.json`: RUN cũ khoảng 20 phút (`gld_init`) và hơn 1 giờ (`gld`).
- `evidence/results/p09_pre_versions.json`: version đích `gld_init`.

Chạy cell **K-VER** cho từng scope trước bước 1. Cell chỉ đọc, dùng lại ở bước 3, 5 và 6.

```python
# K-VER. Version hiện tại của sáu bảng đích.
import json
SCOPE = "gld_init"   # hoặc "gld"
PFX = "gld_init_" if SCOPE == "gld_init" else "gld_"
TABLES = ["poi_legacy_id_map", "srv_poi_info", "srv_poi_multi_lang",
          "srv_poi_review", "srv_poi_media_gallery", "srv_poi_amenity"]
out = {"scope": SCOPE, "versions": {}}
for t in TABLES:
    r = spark.sql(f"DESCRIBE HISTORY lh_vv_gold.dbo.{PFX}{t} LIMIT 1").first()
    out["versions"][PFX + t] = {"version": int(r["version"]), "operation": r["operation"], "ts": str(r["timestamp"])}
print(json.dumps(out, ensure_ascii=False, indent=1))
```

Kỳ vọng `gld_init`: map 1, info 2, multi_lang 3, review 2, media_gallery 1, amenity 2. Với `gld`: chưa biết, gửi Main.

**Dừng khi** version `gld_init` khác kỳ vọng. Đích đã đổi thì các key phụ thuộc đích (`present_live`, `to_insert`, `soft_delete_n`, …) không còn so được với summary cũ.

## Các bước thực hiện

### Pin dùng cho PLAN so sánh

`p_pin_json` là một chuỗi JSON. Hai giá trị dưới đây chép từ `p10_plan_summary_before.json`.

Pin `gld_init`:

```python
p_pin_json = '{"sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1}'
```

Pin `gld`:

```python
p_pin_json = '{"sgr_visitvn_prd_batch": {"poi_master": 11232, "poi_enrichment_display": 8776, "poi_detail": 9514, "poi_review": 71, "poi_rating": 63, "ai_enriched_poi": 14278}, "sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1}'
```

Nếu PLAN lỗi vì version cũ không còn đọc được, dừng và báo Main. Khi đó không chứng minh được "cùng pin, cùng count". Không tự đổi pin.

### Quy tắc chọn pin cho RUN

- Pin của RUN luôn là **nguyên object `pins`** trong summary của PLAN đã được Main duyệt cho đúng scope đó. RUN từ chối pin thiếu khoá.
- Nếu PLAN so sánh đạt, pin cũ còn đọc được và không cần dữ liệu nguồn mới hơn: RUN dùng pin của PLAN so sánh.
- Nếu pin cũ không đọc được, hoặc muốn lấy dữ liệu nguồn hay từ điển mới hơn: chạy PLAN mới với `p_pin_json = ""`, gửi Main duyệt, rồi RUN bằng `pins` của PLAN mới. Các số kỳ vọng theo pin cũ không áp dụng; Main đặt lại kỳ vọng từ PLAN mới.
- Ghi `exec_id` của PLAN được chọn vào mục Kết quả.

### Bước 1. PLAN `gld_init` (so sánh)

| Tham số | Giá trị |
|---|---|
| `p_mode` | `"PLAN"` |
| `p_scope` | `"gld_init"` |
| `p_target_ws` | `"sgr_visitvn_dev"` |
| `p_pin_json` | pin `gld_init` ở trên |

Gửi JSON cho Main và lưu `evidence/results/r01_plan_gld_init.json`. Main so với object `gld_init` của `p10_plan_summary_before.json`.

| Key | Kỳ vọng |
|---|---|
| Mọi key đã có trong summary cũ | Giống hệt, trừ `exec_id`, `media.candidates`, `media.cover_and_gallery_n` |
| `info.old_inactive_n`, `info.new_inactive_n` | 3768 và 3768 |
| `info.recommended_from_old_n` | 8381 (chấp nhận lệch tối đa 2) |
| `info.lost_row_inactive_n` | 0 |
| `media.candidates` | 140463 (cũ 139646) |
| `media.non_vi_only_n` | 817 |
| `media.blob_conflict_n`, `media.detail_dup_id_n` | 0 và 0 |
| `media.soft_delete_n` | 0 |
| `media.cover_and_gallery_n`, `media.cover_from_non_vi_n` | Chưa biết, gửi Main |
| `timing.stage_s`, `timing.dup_check_s`, `timing.merge_s`, `timing.total_s` | Có mặt. `merge_s` và `dup_check_s` rỗng vì PLAN không ghi |

Trong lúc chạy, xem Spark UI mục Storage và cột spill của stage (GATE-004). Ghi dung lượng cache lớn nhất và có spill hay không.

**DỪNG, chờ Main.** Không đi tiếp nếu có key lệch ngoài bảng trên. `blob_conflict_n`, `detail_dup_id_n` hoặc `lost_row_inactive_n` khác 0 thì không RUN, hỏi người dùng. Main cũng xem `timing.total_s` có còn chỗ cho sáu MERGE trong 360 s không; nếu không, người dùng quyết phase 2 (`architecture.md` §16.7).

### Bước 2. PLAN `gld` (so sánh)

| Tham số | Giá trị |
|---|---|
| `p_mode` | `"PLAN"` |
| `p_scope` | `"gld"` |
| `p_target_ws` | `"sgr_visitvn_dev"` |
| `p_pin_json` | pin `gld` ở trên |

Gửi JSON cho Main và lưu `evidence/results/r02_plan_gld.json`.

| Key | Kỳ vọng |
|---|---|
| Mọi key đã có trong summary cũ | Giống hệt, trừ `exec_id`, `media.candidates`, `media.cover_and_gallery_n`, `media.soft_delete_n` |
| `info.old_inactive_n`, `info.new_inactive_n` | 3983 và 3983 |
| `media.blob_conflict_n`, `media.detail_dup_id_n` | Phải là 0. Chưa từng đo trên prd |
| `info.lost_row_inactive_n` | Phải là 0. Chưa từng đo; `vi_key_lost_n` cũ là 1 |
| `media.soft_delete_n` | Cũ là 226; nay có thể đổi. Phải giải thích ở bước 2b |
| `media.candidates` (cũ 287545), `media.non_vi_only_n`, `media.cover_from_non_vi_n`, `info.recommended_from_old_n` | Chưa biết, gửi Main |

Kiểm hạn khoá (GATE-006): cộng `timing.stage_s` của `map`, `vi_key`, `destination`, `enriched`, `media_preflight`. Tổng phải dưới hạn khoá 90 phút (5400 s), vì khoá chỉ được gia hạn ở lần ghi đầu. Xem storage và spill như bước 1.

**DỪNG, chờ Main.**
- `blob_conflict_n` khác 0: RUN sẽ tự dừng trước mọi ghi. Hỏi người dùng.
- `detail_dup_id_n` hoặc `lost_row_inactive_n` khác 0: RUN **không** tự dừng vì hai số này, nên phải chặn ở đây. Không RUN, hỏi người dùng.
- `timing.total_s` không còn chỗ cho sáu MERGE trong 900 s: người dùng quyết phase 2.

### Bước 2b. Giải thích `media.soft_delete_n`

Bản điền sẵn pin, thêm kiểm `lost_row_inactive_n`: `evidence/probes/p12_pre_run_gld.py`. Chạy cell **K0** rồi cell **K1** trong một notebook gắn `lh_vv_gold`. Hai cell chỉ đọc; K0 chỉ tạo temp view trong session. K0 dùng lại ở phần Kiểm tra kết quả.

```python
# K0. View kiểm tra. Đặt SCOPE và PINS đúng theo summary đang xét.
import json
SCOPE = "gld"   # hoặc "gld_init"
PINS = json.loads('''<CẦN NGƯỜI DÙNG CUNG CẤP: object pins của summary đang xét>''')
PRD, DEV = "sgr_visitvn_prd_batch", "sgr_visitvn_dev"
SOURCES = [DEV] if SCOPE == "gld_init" else [PRD, DEV]
G = "lh_vv_gold.dbo"
PFX = "gld_init_" if SCOPE == "gld_init" else "gld_"
T = {k: f"{G}.{PFX}{v}" for k, v in {
    "map": "poi_legacy_id_map", "info": "srv_poi_info", "ml": "srv_poi_multi_lang",
    "review": "srv_poi_review", "media": "srv_poi_media_gallery", "amenity": "srv_poi_amenity"}.items()}
MS = ("STRUCT<cover:STRUCT<media_id:STRING,blob_url:STRING>,"
      "gallery:ARRAY<STRUCT<media_id:STRING,blob_url:STRING>>>")

def pinned(table, cols):
    return " UNION ALL ".join(
        f"SELECT {i} AS pr, {cols} FROM {ws}.lh_vv_gold.dbo.{table} VERSION AS OF {int(PINS[ws][table])}"
        for i, ws in enumerate(SOURCES, start=1))

spark.sql(pinned("poi_master", "poi_id AS legacy_poi_id, lang, ingestion_source, source_id, created_at, is_active, is_recommended")
          ).createOrReplaceTempView("chk_pm")
spark.sql(pinned("poi_detail", "poi_id AS legacy_poi_id, poi_media_json")).createOrReplaceTempView("chk_det")

# Mỗi dòng cũ: USED (được dùng), LOST_SOURCE (thua nguồn ưu tiên), LOST_VI (thua vi_key).
spark.sql(f"""
WITH ids AS (SELECT DISTINCT source_id, legacy_ingestion_source, source_name, poi_id
             FROM {T['map']} WHERE poi_id_status = 'OK'),
m AS (SELECT p.*, i.source_name, i.poi_id FROM chk_pm p
      JOIN ids i ON p.source_id = i.source_id AND p.ingestion_source = i.legacy_ingestion_source),
hl AS (SELECT DISTINCT legacy_poi_id AS h_legacy FROM chk_pm WHERE pr = 1),
hn AS (SELECT DISTINCT poi_id AS h_new FROM m WHERE pr = 1),
w AS (SELECT m.*, (m.pr = 1 OR (hl.h_legacy IS NULL AND hn.h_new IS NULL)) AS win
      FROM m LEFT JOIN hl ON m.legacy_poi_id = hl.h_legacy LEFT JOIN hn ON m.poi_id = hn.h_new),
r AS (SELECT w.*, row_number() OVER (PARTITION BY poi_id, win, lang
                                     ORDER BY created_at DESC NULLS LAST, legacy_poi_id DESC) AS rn FROM w)
SELECT pr, legacy_poi_id, poi_id, source_name, lang, is_active, is_recommended,
       CASE WHEN NOT win THEN 'LOST_SOURCE' WHEN lang = 'vi' AND rn > 1 THEN 'LOST_VI' ELSE 'USED' END AS row_status
FROM r
""").createOrReplaceTempView("chk_row")

def media_view(name, det_view):
    spark.sql(f"""
    SELECT poi_id, lang, row_status, media_id FROM (
      SELECT r.poi_id, r.lang, r.row_status,
             explode(concat(array(d.j.cover.media_id),
                            coalesce(transform(d.j.gallery, g -> g.media_id), CAST(array() AS ARRAY<STRING>)))) AS media_id
      FROM (SELECT pr, legacy_poi_id, from_json(poi_media_json, '{MS}') AS j FROM {det_view}) d
      JOIN chk_row r ON r.pr = d.pr AND r.legacy_poi_id = d.legacy_poi_id)
    WHERE media_id IS NOT NULL
    """).createOrReplaceTempView(name)

media_view("chk_media", "chk_det")
```

```python
# K1. Phân nhóm các dòng media sẽ bị xoá mềm. Chỉ đếm. Chạy TRƯỚC RUN.
spark.sql(f"""
WITH used AS (SELECT DISTINCT poi_id, media_id FROM chk_media WHERE row_status = 'USED')
SELECT t.poi_id, t.media_id, t.is_cover, t.source_name FROM {T['media']} t
LEFT ANTI JOIN used u ON u.poi_id = t.poi_id AND u.media_id = t.media_id
WHERE t.load_origin = 'LEGACY_INIT' AND t.deleted_at IS NULL
""").createOrReplaceTempView("chk_stale")

rows = spark.sql("""
WITH poi AS (SELECT r.poi_id, max(r.row_status = 'USED') AS has_used,
                    max(r.row_status = 'USED' AND d.legacy_poi_id IS NOT NULL) AS has_detail
             FROM chk_row r LEFT JOIN chk_det d ON d.pr = r.pr AND d.legacy_poi_id = r.legacy_poi_id GROUP BY r.poi_id),
k AS (SELECT poi_id, media_id, max(row_status = 'LOST_SOURCE') AS in_lost_source,
             max(row_status = 'LOST_VI') AS in_lost_vi FROM chk_media GROUP BY poi_id, media_id),
pm AS (SELECT DISTINCT poi_id AS pm_poi FROM chk_media WHERE row_status = 'USED'),
om AS (SELECT DISTINCT media_id AS om_media FROM chk_media WHERE row_status = 'USED')
SELECT CASE WHEN poi.poi_id IS NULL THEN '1_POI_NOT_IN_SOURCE'
            WHEN NOT poi.has_used THEN '2_POI_NO_USED_ROW'
            WHEN k.in_lost_source THEN '3_ONLY_IN_LOSING_SOURCE'
            WHEN k.in_lost_vi THEN '4_ONLY_IN_LOSING_VI_ROW'
            WHEN NOT poi.has_detail THEN '5_POI_NO_DETAIL'
            WHEN pm.pm_poi IS NULL THEN '6_POI_HAS_NO_MEDIA'
            WHEN om.om_media IS NOT NULL THEN '7_MEDIA_NOW_ON_OTHER_POI'
            ELSE '8_MEDIA_REMOVED_FROM_POI' END AS cause,
       s.source_name, s.is_cover, count(*) AS row_n, count(DISTINCT s.poi_id) AS poi_n
FROM chk_stale s
LEFT JOIN poi ON poi.poi_id = s.poi_id
LEFT JOIN k ON k.poi_id = s.poi_id AND k.media_id = s.media_id
LEFT JOIN pm ON pm.pm_poi = s.poi_id
LEFT JOIN om ON om.om_media = s.media_id
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3 LIMIT 50
""").collect()
print(json.dumps({"scope": SCOPE, "pins": PINS, "stale_n": spark.table("chk_stale").count(),
                  "causes": [r.asDict() for r in rows]}, ensure_ascii=False, indent=1, default=str))
```

Lưu `evidence/results/r02b_media_soft_delete.json`. `stale_n` và tổng `row_n` phải bằng `media.soft_delete_n` của bước 2. Lệch thì phân nhóm chưa dùng được, gửi Main.

Cách đọc:
- Nhóm 3: POI nay thuộc prd, media chỉ có ở nguồn dev đã thua (D-12).
- Nhóm 4: media chỉ có ở dòng vi bị loại.
- Nhóm 1, 2, 5, 6, 7, 8: nguồn tại pin không còn media đó cho POI. Đây là mô tả tình trạng, chưa chứng minh nguyên nhân.

Nếu nhóm 8 (hoặc 6) lớn, xác nhận nguồn prd đã đổi từ RUN 10.2 bằng version cũ của `poi_detail`:

```python
# K1b. Bao nhiêu khoá sắp xoá từng có ở poi_detail prd tại pin của RUN 10.2.
V_OLD = 9401   # pin prd của RUN 10.2 (lgp-1b6316bd), task cutover decision.md
spark.sql(f"SELECT 1 AS pr, poi_id AS legacy_poi_id, poi_media_json FROM {PRD}.lh_vv_gold.dbo.poi_detail VERSION AS OF {V_OLD}"
          ).createOrReplaceTempView("chk_det_old")
media_view("chk_media_old", "chk_det_old")
print(spark.sql("""SELECT count(*) AS found_in_old_pin_n FROM chk_stale s
LEFT SEMI JOIN chk_media_old o ON o.poi_id = s.poi_id AND o.media_id = s.media_id""").first())
```

**DỪNG cho tới khi người dùng chấp nhận nguyên nhân.** Ghi câu trả lời vào mục Kết quả. Nếu sau đó chạy PLAN mới với pin khác, chạy lại K0 và K1 với pin đó.

### Bước 3. Ghi version trước RUN `gld_init`

Chạy K-VER với `SCOPE = "gld_init"`. Lưu `evidence/results/r03_pre_versions_gld_init.json`. Đây là mốc rollback của 7.1.

**Dừng khi** thiếu version của bất kỳ bảng nào, hoặc version khác lần chạy ở mục Baseline.

### Bước 4. RUN 7.1 `gld_init`

Chỉ chạy khi Main đã cho phép RUN.

| Tham số | Giá trị |
|---|---|
| `p_mode` | `"RUN"` |
| `p_scope` | `"gld_init"` |
| `p_target_ws` | `"sgr_visitvn_dev"` |
| `p_pin_json` | Nguyên object `pins` của PLAN `gld_init` đã duyệt. Nếu là PLAN bước 1: pin `gld_init` ở đầu mục này |

Gửi JSON và lưu `evidence/results/r04_run_gld_init.json`. Kỳ vọng:

- Run thành công, không có `failed_stage`.
- Mỗi slot có `commit` là `COMMITTED` hoặc `NOT_COMMITTED`, không có `UNKNOWN`. `v_pre` bằng version đã lưu ở bước 3.
- `media.inserted` = 817 (với pin cũ). `info.inserted`, `multi_lang.inserted`, `amenity.inserted` = 0. Số `updated`: chưa biết, gửi Main.
- Mọi `dup_key_n` = 0; `info.new_inactive_n` = 3768 (với pin cũ).
- `timing.total_s` tối đa 360.

Chạy ngay các kiểm tra của scope `gld_init` ở mục Kiểm tra kết quả.

**Dừng khi** RUN lỗi, có `UNKNOWN`, hoặc kiểm tra dữ liệu không đạt. Xem mục Rollback. Nếu chỉ vượt 360 s: kết quả vẫn hợp lệ, không rollback; Main quyết phase 2 trước khi sang 7.2.

### Bước 5. Ghi version và RUN 7.2 `gld`

1. Chạy lại truy vấn khoá của bước 0. `lock_exec_id` phải là NULL.
2. Chạy K-VER với `SCOPE = "gld"`. Lưu `evidence/results/r05_pre_versions_gld.json`. Version phải bằng lần chạy ở mục Baseline; khác thì có người đã ghi sau PLAN, dừng và báo Main.
3. Khi Main cho phép, RUN:

| Tham số | Giá trị |
|---|---|
| `p_mode` | `"RUN"` |
| `p_scope` | `"gld"` |
| `p_target_ws` | `"sgr_visitvn_dev"` |
| `p_pin_json` | Nguyên object `pins` của PLAN `gld` đã duyệt. Nếu là PLAN bước 2: pin `gld` ở đầu mục này |

Gửi JSON và lưu `evidence/results/r06_run_gld.json`. Kỳ vọng:

- Run thành công; `commit` không có `UNKNOWN`; không có `unlock_error`. `v_pre` bằng version vừa lưu.
- Mọi `dup_key_n` = 0; `blob_conflict_n` = 0; `detail_dup_id_n` = 0.
- Với pin cũ: `info.inserted` = 3, `multi_lang.inserted` = 6 (theo `to_insert` của PLAN cũ). `media.soft_delete_n` bằng PLAN đã duyệt. Số `updated`: chưa biết, gửi Main.
- `timing.total_s` tối đa 900.

**Dừng khi** RUN lỗi, có `UNKNOWN`, hoặc `dup_key_n` khác 0. Lỗi `Không nhận khoá PL_VV_TRANS_SLV_TO_GLD_30M`: chưa ghi gì, tìm run đang giữ khoá. Chỉ vượt 900 s: kết quả vẫn hợp lệ, Main quyết phase 2.

### Bước 6. RUN 7.3 và kiểm tra `gld`

Làm theo mục Chạy lại để kiểm tra idempotency, rồi chạy kiểm tra scope `gld` ở mục Kiểm tra kết quả.

### Bước 7. Đóng kết quả

Lưu đủ các file dưới đây trong `evidence/results/`, chỉ gồm số đếm và version. Sau đó Main viết note cho D-13.

| File | Nội dung |
|---|---|
| `r01_plan_gld_init.json`, `r02_plan_gld.json` | Summary PLAN so sánh |
| `r01b_plan_gld_init_new.json`, `r02c_plan_gld_new.json` | Summary PLAN mới (chỉ khi dùng pin mới) |
| `r02b_media_soft_delete.json` | K1, và K1b nếu chạy |
| `r03_pre_versions_gld_init.json`, `r05_pre_versions_gld.json` | Version trước RUN |
| `r04_run_gld_init.json`, `r06_run_gld.json`, `r07_rerun_gld.json` | Summary 7.1, 7.2, 7.3 |
| `r04b_p09a_after.json` | JSON của `p09a` sau 7.1 |
| `r08_checks_gld_init.json`, `r09_checks_gld.json` | JSON của K2 |
| `r10_rollback.json` | Chỉ khi rollback |

Note cho D-13 phải có:
- Node cần quy tắc giữ `false` trước khi bật lịch.
- Số POI cũ inactive do node sở hữu còn `is_active = true` trên `gld`.
- Sửa tay hai cờ trên dòng `LEGACY_INIT` bị đặt lại ở lần RUN legacy sau, khi nguồn cũ vẫn `false`.
- GATE-011: Serving API không lọc `srv_poi_info.is_active`, nên POI inactive vẫn được trả về.
- GATE-012: trên `gld`, cover legacy en/ko có thể nằm cạnh cover của node. Kèm `cover_from_non_vi_n`; các POI này có `info.cover_id` không lấy từ en/ko (D-08).

## Kiểm tra kết quả

Chạy scope `gld_init` ngay sau 7.1, và scope `gld` sau 7.3. Lịch vẫn dừng.

**1. `p09a_diff_info.py` (chỉ `gld_init`).** Chạy nguyên văn file trong `evidence/probes/`. Pin trong file là `poi_master` 1598, `poi_detail` 799, `poi_review` 145, `poi_rating` 134. Nếu RUN 7.1 dùng pin khác, sửa `PINS` trong cell trên Fabric cho khớp trước khi chạy. Chỉ chép JSON cuối cell.

| Key | Kỳ vọng (pin cũ) |
|---|---|
| `columns.is_active.different` | Không có, hoặc 0 |
| `old_inactive.new_inactive_n` | 3768 |
| `columns.is_recommended.different` | Không có, hoặc 0 (trước là 9) |
| `columns.is_recommended.old_null_new_value` | 18418, đúng thiết kế |

Phần `reasons` trong JSON của probe còn mô tả quy tắc cũ; bỏ qua.

**2. Không dùng `p09d_diff_media.py` để nghiệm thu U1.** `architecture.md` yêu cầu `lost_only_on_non_vi_rows` = 0 và `lost_poi_without_vi_row` = 0. Nhưng probe xếp mọi khoá không có ở dòng vi vào hai nhóm này mà không kiểm khoá đã có ở bảng mới, nên sau RUN đúng nó vẫn báo 811 và 6. K2 dưới đây thay thế bằng `media.missing_n` và `media.non_vi_missing_n`.

**3. K0 rồi K2.** Bản điền sẵn pin, thêm so cột trước/sau RUN: `evidence/probes/p11_post_run_checks.py`. Đặt `SCOPE` và `PINS` của K0 theo summary RUN của scope đang kiểm, chạy lại K0, rồi chạy K2.

```python
# K2. R1, U6, U1, R-D13-5 và R-D13-4(c) phần legacy. Chỉ đếm.
def one(sql):
    return spark.sql(sql).first().asDict()

out = {"scope": SCOPE, "pins": PINS}

# R1 và U6: cờ kỳ vọng tính từ nguồn pin. load_origin NULL = dòng node sở hữu.
out["info"] = one(f"""
WITH e AS (SELECT poi_id, NOT max(coalesce(is_active = false, false)) AS exp_active,
                  coalesce(max(CASE WHEN lang = 'vi' THEN is_recommended END), max(source_name) = 'partner') AS exp_rec
           FROM chk_row WHERE row_status = 'USED' GROUP BY poi_id)
SELECT count(e.poi_id) AS source_poi_n, count_if(NOT e.exp_active) AS source_inactive_n,
       count_if(i.load_origin = 'LEGACY_INIT') AS legacy_live_n,
       count_if(i.load_origin = 'LEGACY_INIT' AND i.is_active = false) AS legacy_inactive_n,
       count_if(i.load_origin = 'LEGACY_INIT' AND NOT (i.is_active <=> e.exp_active)) AS r1_mismatch_n,
       count_if(i.load_origin = 'LEGACY_INIT' AND NOT (i.is_recommended <=> e.exp_rec)) AS u6_mismatch_n,
       count_if(i.poi_id IS NOT NULL AND i.load_origin IS NULL AND NOT e.exp_active) AS node_old_inactive_n,
       count_if(i.load_origin IS NULL AND i.is_active = true AND NOT e.exp_active) AS node_old_inactive_still_true_n,
       count_if(i.poi_id IS NULL) AS source_poi_not_live_n
FROM e LEFT JOIN {T['info']} i ON i.poi_id = e.poi_id AND i.deleted_at IS NULL
""")

# U1: khoá media của mọi lang so với đích.
out["media"] = one(f"""
WITH s AS (SELECT poi_id, media_id, max(coalesce(lang = 'vi', false)) AS on_vi
           FROM chk_media WHERE row_status = 'USED' GROUP BY poi_id, media_id),
t AS (SELECT DISTINCT poi_id AS t_poi, media_id AS t_media FROM {T['media']} WHERE deleted_at IS NULL)
SELECT count(*) AS source_key_n, count_if(NOT on_vi) AS non_vi_key_n,
       count_if(t_poi IS NULL) AS missing_n, count_if(t_poi IS NULL AND NOT on_vi) AS non_vi_missing_n
FROM s LEFT JOIN t ON t_poi = s.poi_id AND t_media = s.media_id
""")
out["media"].update(one(f"""
SELECT count(*) AS legacy_extra_n FROM {T['media']} t
LEFT ANTI JOIN (SELECT DISTINCT poi_id, media_id FROM chk_media WHERE row_status = 'USED') s
  ON s.poi_id = t.poi_id AND s.media_id = t.media_id
WHERE t.load_origin = 'LEGACY_INIT' AND t.deleted_at IS NULL"""))
out["media"].update(one(f"""
SELECT count_if(legacy_cover_n > 1) AS poi_multi_legacy_cover_n, count_if(cover_n > 1) AS poi_multi_cover_any_owner_n FROM (
  SELECT poi_id, count_if(is_cover AND load_origin = 'LEGACY_INIT') AS legacy_cover_n, count_if(is_cover) AS cover_n
  FROM {T['media']} WHERE deleted_at IS NULL GROUP BY poi_id)"""))
out["media"].update(one(f"""
SELECT count(*) AS dup_key_n FROM (SELECT media_id, poi_id FROM {T['media']} GROUP BY 1, 2 HAVING count(*) > 1)"""))

# R-D13-5 phần legacy.
out["amenity"] = one(f"""
SELECT count_if(deleted_at IS NULL) AS live_n,
       count_if(deleted_at IS NULL AND load_origin = 'LEGACY_INIT') AS legacy_live_n,
       count_if(deleted_at IS NULL AND load_origin = 'LEGACY_INIT' AND category_group IS NULL) AS legacy_cg_null_n,
       (SELECT count_if(deleted_at IS NULL) FROM {T['amenity']}_bak_20261211) AS bak_live_n
FROM {T['amenity']}""")
out["amenity"].update(one(f"""
SELECT count(*) AS dup_key_n FROM (SELECT poi_id, amenity_group, amenity, lang FROM {T['amenity']}
  GROUP BY 1, 2, 3, 4 HAVING count(*) > 1)"""))

# R-D13-4 (c): nhãn loại của dòng LEGACY_INIT có mã loại 'other'.
out["label_other"] = {r["kind"]: int(r["n"]) for r in spark.sql(f"""
SELECT CASE WHEN m.business_category_label IS NULL THEN 'null'
            WHEN m.business_category_label = 'other' THEN 'other' ELSE 'legacy_label' END AS kind, count(*) AS n
FROM {T['ml']} m JOIN {T['info']} i USING (poi_id)
WHERE m.deleted_at IS NULL AND m.load_origin = 'LEGACY_INIT' AND i.business_category = 'other'
GROUP BY 1""").collect()}
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
```

Kỳ vọng (các số cụ thể theo pin cũ):

| Key | `gld_init` | `gld` |
|---|---|---|
| `info.source_poi_n` | 26799 | 58848 |
| `info.source_inactive_n` | 3768 | 3983 |
| `info.legacy_inactive_n` | 3768 | Chưa biết, gửi Main |
| `info.r1_mismatch_n`, `info.u6_mismatch_n` | 0 và 0 | 0 và 0 |
| `info.node_old_inactive_n`, `info.node_old_inactive_still_true_n` | 0 và 0 | Chưa biết. Chỉ ghi nhận cho D-13, **không** phải lỗi |
| `info.source_poi_not_live_n` | 0 | Chưa biết, gửi Main |
| `media.source_key_n` | 140463 | Bằng `media.candidates` của RUN |
| `media.non_vi_key_n` | 817 | Bằng `media.non_vi_only_n` của RUN |
| `media.missing_n`, `media.non_vi_missing_n` | 0 và 0 | Chưa biết; khác 0 có thể do dòng node đã xoá mềm. Gửi Main |
| `media.legacy_extra_n`, `media.poi_multi_legacy_cover_n`, `media.dup_key_n` | 0 | 0 |
| `media.poi_multi_cover_any_owner_n` | 0 | Chưa biết, ghi cho GATE-012 |
| `amenity.dup_key_n`, `amenity.legacy_cg_null_n` | 0 và 0 | 0 và 0 |
| `amenity.live_n` so với `bak_live_n` | Chênh 0, hoặc giải thích được | Chênh phải giải thích được, gồm cả ghi của node sau backup |
| `label_other.legacy_label` | Đối chiếu `multi_lang.label.category_from_legacy_n` (PLAN cũ 2401) | Đối chiếu cùng key (PLAN cũ 5299) |

Trên `gld`, `legacy_inactive_n` cộng `node_old_inactive_n` phải bằng `source_inactive_n` trừ số POI inactive không còn dòng live.

**Dừng khi** `r1_mismatch_n`, `u6_mismatch_n`, `legacy_extra_n`, `poi_multi_legacy_cover_n`, `legacy_cg_null_n` hoặc một `dup_key_n` khác 0, hoặc lệch số `gld_init` ở bảng trên. Gửi Main trước khi đi tiếp. `label_other` lệch: gửi Main giải thích, chưa kết luận là lỗi.

## Chạy lại để kiểm tra idempotency

**RUN 7.3** (phần legacy của R-D13-7), khi 7.2 đã thành công và lịch vẫn dừng.

1. Chạy K-VER với `SCOPE = "gld"`. Version phải bằng `v_post` của 7.2 ở từng slot. **Không ghi đè** `r05_pre_versions_gld.json`.
2. RUN lại với đúng tham số của 7.2: `p_mode = "RUN"`, `p_scope = "gld"`, `p_target_ws = "sgr_visitvn_dev"`, `p_pin_json` giống hệt 7.2.
3. Lưu `evidence/results/r07_rerun_gld.json`.

Kỳ vọng: cả sáu slot `map`, `info`, `multi_lang`, `review`, `media`, `amenity` có `commit` = `NOT_COMMITTED`, `inserted` = 0, `v_post` = `v_pre`. Mọi `dup_key_n` và `soft_delete_n` = 0.

**Dừng khi** có slot `COMMITTED` hoặc `UNKNOWN`. Gửi Main kèm `inserted`, `updated`, `deleted` của slot đó. Không chạy thêm lần nữa.

## Kiểm tra log và watermark

`NB_SETUP_LEGACY_GOLD_POI` không ghi `ctrl_log_run` hay `ctrl_log_table_run`, và không tiến watermark cạnh `wm_e__*`. Bằng chứng là summary JSON và lịch sử Delta.

**Khoá luồng**, sau 7.2 và sau 7.3:

```sql
SELECT watermark_id, status, lock_exec_id, lock_at, last_run_id, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M';
```

Kỳ vọng: `lock_exec_id` và `lock_at` là NULL, `status` = `SUCCESS`, `last_run_id` = `exec_id` của RUN vừa xong. Nếu phiên bị kill mà khoá còn giữ: chắc chắn không còn run nào, chờ quá hạn 90 phút rồi RUN lại. Notebook tự lấy khoá quá hạn; không sửa tay dòng khoá.

**Commit**, sau mỗi RUN, cho từng bảng của scope (thay tên bảng theo mục Phạm vi):

```sql
SELECT version, timestamp, operation, userMetadata, operationMetrics
FROM (DESCRIBE HISTORY lh_vv_gold.dbo.gld_srv_poi_info) ORDER BY version DESC LIMIT 5;
```

Nếu runtime không nhận `DESCRIBE HISTORY` trong truy vấn con, dùng `DESCRIBE HISTORY lh_vv_gold.dbo.gld_srv_poi_info LIMIT 5`. Commit của RUN có `userMetadata` = `LEGACY_INIT:<exec_id>`. Không được có commit lạ nằm giữa version đã lưu và `v_post`.

**Thời gian**, từ summary: ghi `timing.total_s`, `timing.merge_s` theo sáu slot, `timing.dup_check_s`, và ba stage dài nhất trong `timing.stage_s`. Nếu tổng `merge_s` đã vượt mục tiêu thì các cách ở phase 2 không giúp được; báo người dùng.

## Rollback và forward recovery

**Ưu tiên forward recovery.** Sáu bảng commit độc lập, không có transaction chung.

| Tình huống | Trạng thái | Cách xử lý |
|---|---|---|
| Lỗi trước lần ghi map (guard media, kiểu cờ, khoá) | Chưa ghi gì | Sửa nguyên nhân, PLAN lại, Main duyệt |
| Lỗi sau khi vài bảng đã commit | Bảng đã commit ở trạng thái mới, bảng còn lại ở trạng thái cũ | RUN lại cùng `p_mode`, `p_scope`, `p_target_ws`, `p_pin_json`. Bảng đã xong báo `NOT_COMMITTED` |
| `commit` = `UNKNOWN` | Chưa rõ | Dừng, xem lịch sử Delta theo `userMetadata`, gửi Main |
| `unlock_error` | Dữ liệu có thể đã xong | Kiểm khoá như mục trên |
| Dữ liệu sai do notebook | Đã commit | Sửa notebook, test và review, PLAN, rồi RUN lại. Nếu không chờ được thì rollback |

Khi chạy lại sau lỗi giữa chừng, giữ nguyên file version trước RUN **đầu tiên** làm mốc rollback. Không thay bằng version chụp sau lỗi.

**Không dùng rollback khi** (scope `gld`) node đã ghi bất kỳ bảng nào sau RUN: `RESTORE` sẽ xoá kết quả của node. Dấu hiệu là có version mới hơn version đã lưu mà `userMetadata` không phải `LEGACY_INIT:<exec_id>` của RUN cần huỷ. Khi đó chỉ dùng forward recovery. Cũng không rollback chỉ vì vượt mục tiêu thời gian.

**Rollback cần người dùng duyệt từng lần.** Trước khi chạy: lịch và Copy Job còn dừng, khoá 30M là NULL, không có run nào, đã chạy K-VER và xem lịch sử sáu bảng.

Khôi phục cả sáu bảng của scope trong cùng một lượt. Map có xoá cứng, nên chỉ khôi phục một phần sẽ làm các bảng lệch nhau. Đi ngược thứ tự commit. Bảng đang ở đúng version đã lưu thì bỏ qua.

Scope `gld_init` (version từ `r03_pre_versions_gld_init.json`):

```sql
RESTORE TABLE lh_vv_gold.dbo.gld_init_srv_poi_amenity TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_init_srv_poi_media_gallery TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_init_srv_poi_review TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_init_srv_poi_multi_lang TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_init_srv_poi_info TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_init_poi_legacy_id_map TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
```

Scope `gld` (version từ `r05_pre_versions_gld.json`):

```sql
RESTORE TABLE lh_vv_gold.dbo.gld_srv_poi_amenity TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_srv_poi_media_gallery TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_srv_poi_review TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_srv_poi_multi_lang TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_srv_poi_info TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
RESTORE TABLE lh_vv_gold.dbo.gld_poi_legacy_id_map TO VERSION AS OF <CẦN NGƯỜI DÙNG CUNG CẤP: version đã lưu>;
```

Nếu một lệnh `RESTORE` lỗi, dừng và báo Main; chưa bật lịch khi sáu bảng chưa cùng mốc. Sau khi xong, chạy K-VER (mỗi bảng đã khôi phục có `operation` = `RESTORE`) và lưu vào `r10_rollback.json` cùng version nguồn của từng bảng. Muốn RUN lại thì bắt đầu từ PLAN.

Revert notebook về bản cũ rồi RUN không phải là rollback trung tính: nó đưa `is_active` về `true` trên dòng `LEGACY_INIT` và xoá mềm các khoá media chỉ có ở en/ko (817 trên `gld_init`).

## Kết quả người dùng ghi nhận

Chỉ ghi số đếm, version, `exec_id` và quyết định.

| Bước | File evidence | Kết quả (PASS / FAIL) | Ghi chú, người và ngày |
|---|---|---|---|
| 0. Lịch và Copy Job dừng, notebook mới đã deploy, khoá trống | — | PASS | Người dùng xác nhận mục 1-3, 2026-12-12 (chưa có tên Copy Job). Ba khoá luồng NULL, `SUCCESS` |
| Baseline version hai scope | `r00_baseline_versions.json` | PASS | `gld_init` đúng kỳ vọng 1/2/3/2/1/2; `gld` (thứ tự commit) 5/3/35/20/22/3, 2026-12-12 |
| 1. PLAN `gld_init`, cùng pin | `r01_plan_gld_init.json` | PASS (số liệu) | `gil-c6256a6a00c840928da12a7eca8235ac`, `total_s` 355.74 (cũ 674.69). 125 key cũ chỉ lệch `exec_id`, `media.candidates`. `recommended_from_old_n` 8379 (trong dung sai), `cover_from_non_vi_n` 3. Spill và cache đỉnh: chưa kết luận (Storage đọc sau khi job xong; trang danh sách stage không có cột spill). 2026-12-12 |
| 1. Main duyệt PLAN `gld_init` cho RUN | — | PASS | PLAN cấp pin (`exec_id`): `gil-c6256a6a00c840928da12a7eca8235ac`. Số liệu đạt; còn 4.26 s cho sáu MERGE trong 360 s, người dùng chấp nhận vượt và cho RUN 7.1 (D-11), 2026-12-12 |
| 2. PLAN `gld`, cùng pin | `r02_plan_gld.json` | DỪNG | `lgp-25e1dac14de547fc8e15076af89bf3cc`. Key cũ giống hệt ngoài các key cho phép. `lost_row_inactive_n` = 1 (kỳ vọng 0); `total_s` 3355.41 (cũ 2615.31, mục tiêu RUN 900): `info` 1168.19, `multi_lang` 1785.31 (cũ 633.33). `blob_conflict_n` 0, `detail_dup_id_n` 0, `soft_delete_n` 226. Từ `map` tới `media_preflight` 164.46 s, dưới hạn khoá. Nguyên nhân chậm chưa biết. 2026-12-12 |
| 2b. Nguyên nhân `media.soft_delete_n` được người dùng chấp nhận | `r02b_media_soft_delete.json` | PASS (D-13) | 226/226 thuộc nhóm 8, nguồn partner, đều có ở `poi_detail` prd v9401 (pin RUN 10.2) và không còn ở v9514: nguồn prd đã bỏ media. `lost_row_inactive_n` = 1: dòng thắng cũng inactive nên cờ POI không đổi; POI do node sở hữu. `owner`: 1374 POI node đang `true` mà nguồn cũ inactive (cho D-13). Probe dùng map đã lưu nên chưa thấy 3 POI mới. 2026-12-12 |
| 2. Main duyệt PLAN `gld` cho RUN | — | PASS | `lost_row_inactive_n` = 1 không đổi cờ POI nào (bước 2b); 226 dòng và thời gian vượt mục tiêu: D-13. 2026-12-12 |
| 3. Version trước 7.1 | `r03_pre_versions_gld_init.json` | PASS | Trùng baseline, 2026-12-12 |
| 4. RUN 7.1 `gld_init` (tối đa 360 s) | `r04_run_gld_init.json` | PASS (số liệu); vượt 2.62 s (D-11) | `gil-0ca65eae20b74227b7db0fb8a80c0c46`, `total_s` 362.62, sáu MERGE 84.83 s, kiểm trùng 11.46 s. Version sau RUN (thứ tự commit) 1/3/4/2/2/3; map và review `NOT_COMMITTED`. updated: info 26799, multi_lang 70331, media 0, amenity 94002; media inserted 817. 2026-12-12 |
| Kiểm tra `gld_init`: p09a, K2 | `r04b_p09a_after.json`, `r08_checks_gld_init.json` | PASS | R1, U6, U1 lệch 0; cột đổi đúng dự kiến (`is_active` 3768, `is_recommended` 9, `business_sector` 1, nhãn và `category_group*`). `label_other` 552 + 1849 = 2401 = `category_from_legacy_n`. `row_hash` đổi mọi dòng, coi là do D-13 đổi cột (suy luận); 7.3 kiểm tính ổn định. Chạy probe trong notebook riêng: `NB_SETUP_LEGACY_GOLD_POI` gán đè biến `display`. 2026-12-12 |
| 5. Version trước 7.2 | `r05_pre_versions_gld.json` | PASS | Trùng baseline 5/3/35/20/22/3, ba khoá luồng trống, 2026-12-12 |
| 5. RUN 7.2 `gld` (tối đa 900 s) | `r06_run_gld.json` | PASS (số liệu); vượt mục tiêu thời gian (D-13) | `lgp-70f89277224f44ccb4173a29d154e823`, `total_s` 3867.66 (`info` 1302.72, `multi_lang` 2056.4), sáu MERGE 395.03 s, kiểm trùng 237.61 s. Mọi số đếm dữ liệu trùng PLAN. Version sau RUN (thứ tự commit) 6/4/36/21/23/4, cả sáu `COMMITTED`. inserted: map 9, info 3, multi_lang 6, media 3375, amenity 81. updated: info 37856 (= 35248 + 2608 dòng `LEGACY_INIT`), multi_lang 110953, review 114, media 226 (= `soft_delete_n`), amenity 166584. `review` 114 và `amenity` 81: PLAN không báo trước hai số này; K3 của p11 cho biết cột `review` nào đổi. 2026-12-12 |
| 6. RUN 7.3, sáu slot `NOT_COMMITTED` | `r07_rerun_gld.json`, `r07_pre_versions_gld.json` | PASS | `lgp-7b6f0613154c446097ab0d31e2d39f98`. Version trước RUN 6/4/36/21/23/4, khoá trống, `last_run_id` = `exec_id` của 7.2. Sáu slot `NOT_COMMITTED`, `v_post` = `v_pre`, `inserted`, `to_insert`, `soft_delete_n`, `dup_key_n` = 0; số đếm nguồn trùng 7.2. `row_hash` ổn định. `total_s` 5373.01 (7.2: 3867.66) dù không ghi gì: `multi_lang` 3526.59, riêng MERGE của nó 616.73; nguyên nhân chưa biết. Phase 2 cần quyết. 2026-12-13 |
| Kiểm tra `gld`: K2 | `r09_checks_gld.json`, `r09b_explain_gld.json` | PASS | `legacy_inactive_n` 2609, `node_old_inactive_still_true_n` 1374 (tổng 3983). R1, U6 lệch 0; media thiếu 0, thừa 0; mọi `dup_key_n` 0. `amenity` chênh backup 81 = số insert của 7.2. `p13_explain_gld.py`: 21798 POI hai cover (một legacy, một node) có sẵn từ v22, RUN 7.2 không tăng; API chọn cover node, 20505 POI trong đó cover node có `blob_url` NULL (giao D-13). `label_other` 3245 dòng legacy + 2054 dòng node = 5299 = `category_from_legacy_n`. 114 review chuyển từ 24 POI sang 24 POI khác; mọi POI cũ và mới đều sống và có trong nguồn, 7.3 không đổi thêm. 2026-12-13 |
| Khoá luồng đã nhả | `r09_checks_gld.json` (`lock_after_73`) | PASS | `SUCCESS`, khoá NULL, `last_run_id` = `exec_id` của 7.3. 2026-12-13 |
| Phase 2 hiệu năng (nếu vượt mục tiêu) | — | KHÔNG LÀM | Quyết định: người dùng chấp nhận vượt mục tiêu (D-15), 2026-12-13 |
| Rollback (nếu có) | `r10_rollback.json` | | |
| Main viết note kết quả cho D-13 | `handoffs/d13-result-note.md` | PASS | 2026-12-13 |
