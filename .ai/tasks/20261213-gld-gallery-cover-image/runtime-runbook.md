# Runtime runbook: cover có ảnh ở `gld_srv_poi_media_gallery`

Người dùng chạy trên Fabric DEV. Agent không chạy Fabric, không push. Chưa bước nào được chạy.

## Phạm vi và môi trường

| Mục | Giá trị |
|---|---|
| Workspace | `sgr_visitvn_dev` |
| Bảng được ghi | `lh_vv_gold.dbo.gld_srv_poi_media_gallery`, và log/khoá trong `lh_vv_ctrl.dbo` |
| Notebook deploy | `NB_GLD_SRV_POI_MEDIA_GALLERY` |
| Khoá luồng | `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M`, hạn 90 phút |
| Không đổi | Thư viện dùng chung, silver, `gld_srv_poi_info`, dòng `LEGACY_INIT` mà silver không có, PostgreSQL, API |

Quy tắc mới: node chỉ chọn cover trong các ảnh có `blob_url`, tối đa một cover node mỗi POI. Một POI vẫn có thể có thêm cover legacy (D-01).

Mọi kết quả lưu vào `.ai/tasks/20261213-gld-gallery-cover-image/evidence/results/`, chỉ số đếm và version, không có URL hay `media_id`.

## Điều kiện tiên quyết

1. Lịch `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H` và Copy Job đang dừng. Giữ dừng suốt runbook; chỉ task D-13 đề xuất bật lại.
2. **DỪNG (người dùng chọn thời điểm).** Chạy các bước 4-10 trọn vẹn **trước** bước 2 của runbook `20261212-gld-info-is-active-retention`, hoặc **sau** khi runbook đó có `r13_log_lock.json`. Không xen giữa.
3. Khoá luồng trống:

```sql
SELECT watermark_id, status, lock_exec_id, lock_at, last_run_id, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M';
```

4. Không `VACUUM` `gld_srv_poi_media_gallery` và `slv_poi_media_info` tới khi task này đóng: kiểm tra và rollback cần version cũ.
5. Người dùng đã yêu cầu commit và chọn commit deploy: `<CẦN NGƯỜI DÙNG CUNG CẤP: hash commit mới>`. Hash commit đang giữ cell gallery cũ (để rollback): `<CẦN NGƯỜI DÙNG CUNG CẤP: hash commit đang deploy>`.

## Baseline (chỉ đọc, chạy được ngay)

**Cách nhanh:** chạy một cell `evidence/probes/p04_collect_all.py`, không cần sửa tham số. Cell tự tìm P0 và gom bước 1 (p03), 2, 3, cùng K-HIST, K-DUR của task is_active và R-D13-3..6 của D-13. Lưu khối JSON vào `r02_collect_all.json`; dùng thay `r01b`, `r02_baseline.json`, `r03_rule_before.json`. Hai hash commit vẫn phải ghi riêng khi deploy.

### Bước 1. Probe p01

Chạy `evidence/probes/p01_cover_candidates.py` trong một notebook tạm gắn `lh_vv_gold`. Lưu `r01_cover_before.json`. Kỳ vọng `multi_split_ok` = `true`. **Đã chạy 2026-12-13**, gallery v23: đạt.

Chạy thêm `evidence/probes/p03_legacy_hosts.py` (chỉ đọc), lưu `r01b_legacy_hosts.json`. Đã có trong `r02_collect_all.json`. Không cần mở thử ảnh (D-09).

### Bước 2. Ghi P0 và version hiện tại

P0 là version silver mà lần `RUN` thành công gần nhất của node gallery đã đọc. Dùng P0 để lần chạy đầu chỉ khác ở cover.

```sql
SELECT exec_id, started_at, trg_version, duration_ms, inserted_rows, updated_rows, deactivated_rows, src_versions_json
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl = 'gld_srv_poi_media_gallery' AND status = 'SUCCESS'
  AND get_json_object(qg_json, '$.mode') = 'RUN'
ORDER BY started_at DESC LIMIT 5;

SELECT * FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id = 'wm_e__gld_srv_poi_media_gallery__slv_poi_media_info';
```

```python
# Chỉ đọc. Điền P0 = số "v" của slv_poi_media_info trong src_versions_json của dòng mới nhất.
import json
P0 = None
assert P0 is not None
def head(fq):
    return int(spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()["version"])
print(json.dumps({"p0": P0, "p0_rows": spark.sql(f"SELECT count(*) n FROM lh_vv_silver.dbo.slv_poi_media_info VERSION AS OF {P0}").first()["n"],
    "v_before": head("lh_vv_gold.dbo.gld_srv_poi_media_gallery"), "info_version": head("lh_vv_gold.dbo.gld_srv_poi_info"),
    "silver_head": head("lh_vv_silver.dbo.slv_poi_media_info")}))
```

Lưu tất cả, kèm hai hash commit, vào `r02_baseline.json`. **DỪNG, gửi Main** khi không đọc được P0, hoặc version silver trong watermark của cạnh lớn hơn P0.

### Bước 3. Probe p02 `BEFORE`

Chạy `evidence/probes/p02_cover_rule.py` với `PHASE = "BEFORE"`, `P0`, `V_BEFORE` của bước 2. Lưu `r03_rule_before.json`. Nếu version gallery đã đổi so với `V_BEFORE` thì làm lại bước 2, 3.

| Key | Kỳ vọng | Nếu không đạt |
|---|---|---|
| `plan.inserted_n`, `deactivated_n`, `revived_n`, `content_drift_n`, `old_cover_drift_n` | 0 | **DỪNG**, gửi Main |
| `source.null_key_n`, `duplicate_key_group_n` | 0 (node cũng tự chặn bằng `pk_null`, `pk_duplicate`) | **DỪNG**, gửi Main |
| `source.inactive_n` | 0 | Ghi lại, gửi Main: quy tắc vẫn đúng, nhưng silver không còn như dự kiến |
| `plan.takeover_image_lost_n`, `takeover_revived_n`, `takeover_content_drift_n`, `takeover_cover_drift_n` | 0. Đây là dòng `LEGACY_INIT` mà node sẽ nhận; khác 0 thì rollback không trả lại đúng giá trị cũ | **DỪNG**, gửi Main. Không ghi |
| `plan.updated_n` | Bằng `flip_off_n + flip_on_n + takeover_n` | **DỪNG**, gửi Main |
| `rule.node_multi_cover_n`, `node_cover_blank_n`, `node_img_no_cover_n` | 0 | **DỪNG**, gửi Main |
| `rule.pick_order_risk_n` (R-1) | 0 | **DỪNG, người dùng quyết định**: chấp nhận số POI này hay chờ T3. Main khuyến nghị chấp nhận, vì không POI nào xấu hơn hiện tại |
| `rule.legacy_cover_blank_other_img_n` (R-2), `no_cover_legacy_img_n` (R-3) | 24 và 19 nếu gallery còn ở v23 (theo p01) | Đã chấp nhận (D-08). Số khác 24 và 19: gửi Main xem nguyên nhân |
| Các key `rule` còn lại | Ghi lại | |

## Các bước thực hiện

Ngưỡng cho mỗi lần chạy node: dưới 30 phút, không OOM, không fetch failure, không capacity throttling. Không đạt thì **DỪNG**.

### Bước 4. Deploy

Người dùng chép notebook từ commit đã duyệt lên `sgr_visitvn_dev` bằng tay (Git của repo không nối với workspace). Mở `NB_GLD_SRV_POI_MEDIA_GALLERY`, cell `srvgallerybuild` phải có `COVER_SQL`. Không có thì **DỪNG**.

### Bước 5. Node `DRY_RUN` ép, ghim P0

Sửa cell `srvgalleryparam` **trước**, rồi chạy cả notebook. Mặc định `p_mode = "RUN"` nên quên sửa là ghi thật.

| Tham số | Giá trị |
|---|---|
| `p_mode` | `"DRY_RUN"` |
| `p_force` | `"true"` |
| `p_pinned_json` | `'{"lh_vv_silver.dbo.slv_poi_media_info": <P0>}'` |
| Còn lại | Mặc định |

Lấy `exec_id` từ dòng log `Bắt đầu node …`, rồi:

```sql
SELECT exec_id, status, inserted_rows, updated_rows, deactivated_rows, trg_version, duration_ms, src_versions_json, qg_json, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '<exec_id>' AND trg_tbl = 'gld_srv_poi_media_gallery';
```

Lưu `r04_dryrun.json`. Kỳ vọng: `SUCCESS`; `inserted_rows` = 0; `deactivated_rows` = 0; `updated_rows` = `plan.updated_n` của bước 3; `qg_json` có đủ `pk_null`, `pk_duplicate`, `one_cover_per_poi`, `cover_without_image`, `cover_inactive`, `is_cover_null` (đều 0) và `cover_no_display_order`.

### Bước 6. DỪNG: Main đối chiếu, người dùng duyệt ghi

Không chạy bước 7 khi chưa có cả hai.

### Bước 7. Node `RUN` ép, ghim P0

Như bước 5 nhưng `p_mode = "RUN"`. Lưu `r05_run1.json`. Kỳ vọng: cùng số đếm với bước 5, `trg_version` = `V_BEFORE` + 1. Gọi `trg_version` là `V_AFTER`.

## Kiểm tra kết quả

### Bước 8. Probe p02 `AFTER`

Chạy một cell `evidence/probes/p06_after_run.py` (không cần sửa tham số; đã ghim `P0 = 7`, `V_BEFORE = 23`, `V_AFTER` = version hiện tại). Cell in cả dòng log RUN mới nhất, version, khoá và p02 `AFTER`. Lưu `r05_run1.json` và `r06_rule_after.json` từ cùng một JSON.

| Key | Kỳ vọng |
|---|---|
| `rule.node_multi_cover_n`, `node_cover_blank_n`, `node_img_no_cover_n` | 0 |
| `isolation.legacy_lost_n`, `legacy_gained_n`, `node_other_changed_n` | 0 |
| `isolation.node_cover_changed_n` | Bằng `flip_off_n + flip_on_n` của bước 3 |
| `isolation.takeover_n`, `takeover_content_changed_n`, `takeover_cover_changed_n` | Bằng `plan.takeover_n`; 0; bằng `plan.takeover_flip_n` |
| `isolation.node_blank_before_n`, `node_blank_after_n` | Bằng nhau khi `takeover_n` = 0 |
| Mọi key `rule` khác | Bằng bước 3 |

Lệch bất kỳ key nào: **DỪNG**, gửi Main.

## Chạy lại để kiểm tra idempotency

### Bước 9. `RUN` lần hai, cùng tham số

Lưu `r07_run2.json`. Kỳ vọng: 0 thêm, 0 sửa, 0 xoá mềm, `trg_version` không đổi.

## Kiểm tra log và khoá

### Bước 10

- Chạy lại truy vấn khoá: `lock_exec_id` là NULL.
- `DESCRIBE HISTORY lh_vv_gold.dbo.gld_srv_poi_media_gallery LIMIT 5`: đúng một `MERGE` mới sau `V_BEFORE`.
- Version của `gld_srv_poi_info` bằng `info_version` của bước 2.
- Trả tham số notebook về mặc định: `p_mode = "RUN"`, `p_force = "false"`, `p_pinned_json = ""`.

Lưu `r08_log_lock.json`, gửi Main. Main báo D-13 trước bước 8 (chạy ép), bước 10.4 và bước 11 của runbook D-13.

## Rollback và forward recovery

Ưu tiên tiến: quy tắc mới đúng trên mọi version silver, chạy lại là sửa được.

| Tình huống | Trạng thái | Xử lý |
|---|---|---|
| Lỗi trước MERGE (cấu hình, kiểm tra chất lượng, mất khoá) | Bảng không đổi, log `FAILED` | Sửa nguyên nhân, chạy lại cùng P0 |
| Phiên chết, không rõ đã ghi chưa | Cũ hoặc mới, không lẫn | Xem `DESCRIBE HISTORY`, rồi chạy lại cùng P0 |
| Khoá kẹt | `lock_exec_id` còn giá trị, không còn phiên nào | Xác nhận ở Monitor hub, chờ quá 90 phút từ `lock_at`, chạy lại. Không sửa tay dòng khoá |
| Không đọc được P0 | Dừng trước khi ghi | Gửi Main: có thể dùng version silver hiện tại, nhưng rollback không còn chính xác |
| Notebook cũ chạy sau bản sửa | Cover rỗng của node quay lại | Deploy lại bản mới, chạy ép |
| Chạy RUN legacy về sau | Cover không đổi | Không cần chạy ép gallery |

**Rollback (chỉ khi người dùng quyết định):**

1. Lịch đang dừng, khoá trống.
2. Người dùng chép lại tay cell `srvgallerybuild` và `srvgallerymd` của bản cũ (commit `1f66b74`) lên Fabric.
3. `DRY_RUN` ép, ghim P0: `updated_rows` = `flip_off_n + flip_on_n + takeover_flip_n`, 0 thêm, 0 xoá mềm. Rồi `RUN` ép, ghim P0.
4. p02 với `PHASE = "ROLLBACK"`, `V_AFTER` = version mới: `node_cover_changed_n`, `node_other_changed_n`, `legacy_lost_n`, `legacy_gained_n`, `takeover_content_changed_n`, `takeover_cover_changed_n` đều 0. Các key `rule` hiện lại lỗi cũ, đúng như dự kiến. Lưu `r09_rollback.json`.

Nếu sau bước 7 đã có lần chạy gallery không ghim hoặc qua `NB_00` thì **không ghim P0** khi rollback: chạy ép không ghim. Không dùng Delta `RESTORE`, vì sẽ mất cả các lần ghi legacy về sau.

## Kết quả người dùng ghi nhận

| Bước | Kết quả | Ngày | Ghi chú |
|---|---|---|---|
| 1. p01 | Đạt | 2026-12-13 | 43 POI còn thiếu cover có ảnh sau khi sửa (R-2, R-3) |
| 2. Baseline, P0 | Đạt | 2026-12-13 | P0 = 7 (bằng silver hiện tại và watermark), `V_BEFORE` = 23, info = 4, khoá trống |
| 3. p02 `BEFORE`; quyết định R-1 nếu khác 0 | Đạt, R-1 = 0 | 2026-12-13 | 20505 hạ, 10 đặt mới, `updated_n` = 20515, không dòng legacy nào bị nhận. `r02_collect_all.json` |
| Thời điểm chạy so với runbook `is_active` | | | |
| 4. Deploy | Đạt | 2026-12-13 | Chép tay lên Fabric từ commit `20fc607` (repo `8f60476`); bản cũ để rollback: `1f66b74` |
| 5-6. `DRY_RUN`, duyệt ghi | Đạt; người dùng duyệt ghi ("Duyệt ghi") | 2026-12-13 | `88ac8006-…`, update 20515, 0/0, 6 block = 0, 112 s. `r04_dryrun.json` |
| 7-8. `RUN`, p02 `AFTER` | Đạt | 2026-12-13 | `7769ff0b-…`, update 20515, 0/0, version 24, 85 s. p06 (`r06_rule_after.json`): legacy và cột khác không đổi, 20515 cover đổi, mọi key `rule` bằng bước 3 |
| 9. `RUN` lần hai | Đạt | 2026-12-13 | `5a3c4fd2-…`, 0/0/0 (nguồn 259072 dòng), bỏ qua MERGE, version vẫn 24, 116 s. `r07_run2.json` |
| 10. Log, khoá, version info | Đạt | 2026-12-13 | Tham số đã trả về mặc định. p06: lần RUN mới nhất `5a3c4fd2-…` update 0; history đầu vẫn version 24 `MERGE`; khoá NULL; info 4, silver 7; mọi key `isolation` và `rule` bằng r06. `r08_log_lock.json` |
