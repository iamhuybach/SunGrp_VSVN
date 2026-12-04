# Hướng dẫn kiểm chứng runtime — 20261204-3p-orphan-child-cleanup

Trạng thái: `CHỜ CHẠY`

Tài liệu này chỉ là hướng dẫn. Chưa có bước nào ở đây đã được chạy. Người dùng chạy từng bước trong Fabric DEV và ghi kết quả vào mục `Kết quả người dùng ghi nhận`. Chỉ sau đó mới đặt `gates.runtime`.

## Phạm vi và môi trường

- Môi trường: chỉ Fabric DEV. Workspace: `<CẦN NGƯỜI DÙNG CUNG CẤP: tên workspace Fabric DEV>`. Không chạy ở UAT/PROD. Không commit, không push.
- Nguồn: `architecture.md` §9, §12, §13, §15, §16, §18; `decision.md` D-01..D-05; evidence ngày 2026-12-04 trong `evidence/results/` (`p_orphan_child_counts.md`, `p_orphan_event_bronze.md`, `p_downstream_leak.md`).
- Việc làm trong lần chạy này, theo thứ tự D-05 (R0 → R11):
  1. R0: ghi mốc downstream (chỉ đọc).
  2. R1: tắt lịch các pipeline.
  3. R2: publish hai notebook có cổng cha, chèn 2 dòng config, chạy `PL_VV_TRANS_SLV_TO_GLD_30M` ở `PLAN`, `DRY_RUN` rồi `RUN`.
  4. R3: kiểm tra cổng cha.
  5. R4: chạy baseline ENR_15M → GLD_30M → GLD_1H.
  6. R5: kiểm tra trước khi xoá và ghi version (mốc backup).
  7. R6: xoá dòng mồ côi bằng anti-join. Chỉ xoá ở 7 bảng con có mồ côi, rồi xoá `ctrl_cdc_state` của đúng các khoá đó.
  8. R7: kiểm tra sau khi xoá.
  9. R8: RECOMPUTE downstream.
  10. R9: kiểm tra downstream.
  11. R10: bật lại lịch.
  12. R11: kiểm tra phía PostgreSQL.
- Ngoài phạm vi: quy tắc "xoá cả 9 bảng `slv_3p_poi*`" trong tài liệu extract §10 **không** áp dụng cho lần chạy này. Không `DELETE FROM` toàn bảng. Không đụng `slv_3p_poi`, `slv_3p_poi_address`, dòng `load_origin = 'LEGACY_INIT'`, nhánh partner, `apps.srv_poi_*` (chỉ đọc), `NB_CREATE_DDL`.
- Tập mồ côi luôn được tính lúc chạy bằng anti-join với `lh_vv_silver.dbo.slv_3p_poi` và đối chiếu với evidence. Không gõ cứng danh sách `poi_id` vào câu xoá.
- "Live" nghĩa là `deleted_at IS NULL`, theo evidence `p_downstream_leak.md`.
- Mẫu kết quả tối đa 50 dòng (`LIMIT 50`). Chỉ ghi `poi_id` / `review_id` dạng UUID. Không ghi tên tác giả, nội dung review hay dữ liệu cá nhân.
- SQL Spark chạy trong một notebook Fabric DEV (cell `%%sql`), **cùng một Spark session** cho R5–R6 và cho rollback, vì temp view `orphan_state_keys` chỉ tồn tại trong session đó. SQL PostgreSQL chạy bằng `<CẦN NGƯỜI DÙNG CUNG CẤP: công cụ / kết nối PostgreSQL DEV>`.

Tên pipeline và notebook lấy từ file:

| Viết tắt | Pipeline (`pl_name`) | Notebook điều phối | Nguồn |
|---|---|---|---|
| FL_00 | `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` | (extract) | `03_OPERATOR_GUIDE.md` §1.1, seed `NB_SETUP_INITIAL_DDL` |
| ENR_15M | `PL_VV_TRANS_SLV_TO_ENR_15M` | `NB_00_ORCHES_SLV_TO_ENR` | cell tham số của notebook |
| GLD_30M | `PL_VV_TRANS_SLV_TO_GLD_30M` | `NB_00_ORCHES_SLV_TO_GLD` | `pipelines/PL_VV_TRANS_SLV_TO_GLD_30M/PL_VV_TRANS_SLV_TO_GLD_30M.json` |
| GLD_1H | `PL_VV_TRANS_SLV_TO_GLD_1H` | `NB_00_ORCHES_SLV_TO_GLD` | seed `NB_SETUP_INITIAL_DDL` |

Lưu ý: cell tham số của `NB_00_ORCHES_SLV_TO_GLD` có mặc định `p_pl_name = "PL_VV_TRANSFORM_SLV_TO_GLD_1H"`. Tên này khác tên trong seed (`PL_VV_TRANS_SLV_TO_GLD_1H`). Khi chạy tay luôn ghi đè `p_pl_name` bằng giá trị trong bảng dưới. Không dùng mặc định.

Tham số khi chạy tay (lấy từ cell tham số; GLD_30M khớp tham số trong pipeline JSON):

| Lần chạy | Notebook | `p_pl_name` | `p_run_id` | `p_mode` | `p_max_parallel` | `p_node_timeout_min` | `p_dag_timeout_min` | `p_lock_timeout_min` | `p_force_nodes` | `p_history_limit` | `p_non_data_ops` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ENR_15M | `NB_00_ORCHES_SLV_TO_ENR` | `PL_VV_TRANS_SLV_TO_ENR_15M` | `""` | theo bước | `"2"` | `"15"` | `"25"` | `"35"` | `""` | `"1000"` | `""` |
| GLD_30M | `NB_00_ORCHES_SLV_TO_GLD` | `PL_VV_TRANS_SLV_TO_GLD_30M` | `""` | theo bước | `"3"` | `"20"` | `"45"` | `"90"` | `""` | `"1000"` | `""` |
| GLD_1H | `NB_00_ORCHES_SLV_TO_GLD` | `PL_VV_TRANS_SLV_TO_GLD_1H` | `""` | theo bước | `"3"` | `"20"` | `"45"` | `"90"` | `""` | `"1000"` | `""` |

Hai notebook node không chạy trực tiếp. NB_00 truyền tham số cho chúng. Cell `srvrvparam` (`NB_GLD_SRV_POI_REVIEW`) và `slvmediaparam` (`NB_SLV_POI_MEDIA_INFO`) có cùng mặc định: `p_exec_id = ""`, `p_run_id = ""`, `p_pl_name = ""`, `p_trg_fq = ""`, `p_pinned_json = ""`, `p_mode = "RUN"`, `p_force = "false"`, `p_history_limit = "1000"`. Không sửa các giá trị này.

`p_run_id = ""` thì `run_id` bằng `exec_id`. Ghi `exec_id` in ra từ `RUN_SUMMARY` sau mỗi lần chạy NB_00.

## Điều kiện tiên quyết

1. Local verification, review và risk gate đã PASS (`task-state.yaml`: `local_verification`, `specialist_review`, `risk_gate` = `pass`). `open_findings` rỗng.
2. Bản notebook `NB_GLD_SRV_POI_REVIEW` và `NB_SLV_POI_MEDIA_INFO` trong repo có cổng cha:
   - `gate_parent` dùng `left_semi`.
   - `SPEC.inputs` có `"poi": "slv_3p_poi"`.
   - `required_inputs` là `("review", "poi")` với review và `("media_3p", "i18n", "poi")` với media.
   - Cách publish lên DEV: `<CẦN NGƯỜI DÙNG CUNG CẤP: cách publish notebook lên workspace Fabric DEV>`.
3. Người chạy có quyền tắt/bật lịch của 4 pipeline FL_00, ENR_15M, GLD_30M, GLD_1H. Người chạy có quyền ghi `lh_vv_silver.dbo`, `lh_vv_ctrl.dbo` và quyền đọc `lh_vv_gold.dbo` và PostgreSQL `apps`.
4. Biết thời điểm sync PostgreSQL chạy sau khi gold thay đổi: `<CẦN NGƯỜI DÙNG CUNG CẤP: lịch / cách kích hoạt sync gold → apps.srv_poi_* ở DEV>`.
5. R6 là bước phá huỷ. Chỉ chạy khi người dùng nói rõ "đồng ý xoá" sau khi R5 khớp evidence.

### Kiểm tra lịch và khoá (dùng lại trước R2-config-insert, trước R6 và trước mọi bước rollback ghi dữ liệu)

Lịch của 4 pipeline phải đang tắt trên Fabric (kiểm bằng mắt trên giao diện). Không còn run nào đang chạy, queued, pending hay submitted. Sau đó chạy:

```sql
-- K1: khoá luồng và khoá extract 3P. Kỳ vọng: mọi dòng có lock_exec_id NULL và status <> 'RUNNING'.
-- Dòng không tồn tại thì coi là không có khoá; ghi nhận dòng nào không có.
SELECT watermark_id, status, lock_exec_id, lock_at, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id IN ('wm_flow__PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00',
                       'wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M',
                       'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M',
                       'wm_flow__PL_VV_TRANS_SLV_TO_GLD_1H',
                       'wm_transform_brz_3rd_crawler_poi_stream')
ORDER BY watermark_id;
```

```sql
-- K2: không còn run RUNNING. Kỳ vọng: 0 dòng.
SELECT exec_id, pl_name, src_tbl, status, started_at
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE status = 'RUNNING'
  AND (pl_name IN ('PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00', 'PL_VV_TRANS_SLV_TO_ENR_15M',
                   'PL_VV_TRANS_SLV_TO_GLD_30M', 'PL_VV_TRANS_SLV_TO_GLD_1H')
       OR src_tbl = 'brz_3rd_crawler_poi_stream')
ORDER BY started_at DESC
LIMIT 50;
```

Nếu K1 hoặc K2 không đạt thì DỪNG. Không ghi gì.

## Baseline trước khi chạy

### R0 — Ghi mốc (chỉ đọc, trước mọi thay đổi)

Ghi mốc một lần. Không ghi đè khi chạy lại.

```sql
-- R0.1: số dòng live LEGACY_INIT. Ghi lại; R3 và R9 phải bằng đúng số này. (Evidence không báo số dòng.)
SELECT 'gld_srv_poi_info' AS tbl, COUNT(*) AS live_legacy_rows, COUNT(DISTINCT poi_id) AS live_legacy_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
UNION ALL
SELECT 'gld_srv_poi_review', COUNT(*), COUNT(DISTINCT poi_id)
FROM lh_vv_gold.dbo.gld_srv_poi_review WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL;
```

```sql
-- R0.2: poi_id LEGACY_INIT live trong gld_srv_poi_info mà không có trong slv_3p_poi. Kỳ vọng (evidence): 4 dòng.
SELECT DISTINCT i.poi_id
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
ORDER BY 1
LIMIT 50;
```

```sql
-- R0.3: review live không phải LEGACY_INIT có poi_id không có trong slv_3p_poi.
-- Kỳ vọng (evidence): 1 dòng, poi_id = 55b1a432-428e-a792-b9c2-f85147b7fa72, live_rows = 5, load_origin NULL.
SELECT r.poi_id, r.load_origin, COUNT(*) AS live_rows
FROM lh_vv_gold.dbo.gld_srv_poi_review r
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON r.poi_id = p.poi_id
WHERE r.deleted_at IS NULL AND COALESCE(r.load_origin, '') <> 'LEGACY_INIT'
GROUP BY r.poi_id, r.load_origin
ORDER BY r.poi_id
LIMIT 50;
```

```sql
-- R0.4: slv_poi_media_info live mồ côi, tách theo source_name.
-- Evidence: 1 poi_id mồ côi, không tách nguồn. Chỉ 'google' tính cho I1. poi_id partner không bao giờ có trong slv_3p_poi.
SELECT m.source_name, COUNT(DISTINCT m.poi_id) AS orphan_poi, COUNT(*) AS live_rows
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL
GROUP BY m.source_name
ORDER BY m.source_name;

-- R0.5: danh sách poi_id google mồ côi (UUID). Ghi lại để dùng ở R9 và R11.
SELECT DISTINCT m.poi_id
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL AND m.source_name = 'google'
ORDER BY 1
LIMIT 50;
```

```sql
-- R0.6: dòng live của gld_srv_poi_media_gallery cho các poi_id google mồ côi, tách theo load_origin. Ghi lại.
WITH g AS (
  SELECT DISTINCT m.poi_id
  FROM lh_vv_silver.dbo.slv_poi_media_info m
  LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
  WHERE m.deleted_at IS NULL AND m.source_name = 'google'
)
SELECT COALESCE(gg.load_origin, '(null)') AS load_origin, COUNT(*) AS live_rows, COUNT(DISTINCT gg.poi_id) AS poi
FROM lh_vv_gold.dbo.gld_srv_poi_media_gallery gg
LEFT SEMI JOIN g ON gg.poi_id = g.poi_id
WHERE gg.deleted_at IS NULL
GROUP BY 1;
```

```sql
-- R0.7: review live LEGACY_INIT của 4 poi_id ở R0.2, theo poi_id. Ghi lại.
SELECT r.poi_id, COUNT(*) AS live_legacy_rows
FROM lh_vv_gold.dbo.gld_srv_poi_review r
WHERE r.load_origin = 'LEGACY_INIT' AND r.deleted_at IS NULL
  AND r.poi_id IN (<4 poi_id ghi ở R0.2>)
GROUP BY r.poi_id
ORDER BY r.poi_id;
```

R0.8 — mốc PostgreSQL (chỉ đọc):

```sql
-- PostgreSQL DEV
SELECT COUNT(*) AS live_review_leak
FROM apps.srv_poi_review
WHERE poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72' AND deleted_at IS NULL;

SELECT poi_id, COUNT(*) AS live_gallery
FROM apps.srv_poi_media_gallery
WHERE poi_id IN (<poi_id google mồ côi ghi ở R0.5>) AND is_active AND deleted_at IS NULL
GROUP BY poi_id ORDER BY poi_id;

SELECT poi_id, COUNT(*) AS live_review
FROM apps.srv_poi_review
WHERE poi_id IN (<4 poi_id ghi ở R0.2>) AND deleted_at IS NULL
GROUP BY poi_id ORDER BY poi_id;

SELECT COUNT(*) AS live_info
FROM apps.srv_poi_info
WHERE poi_id IN (<4 poi_id ghi ở R0.2>) AND deleted_at IS NULL;
```

### Bảng số kỳ vọng (chỉ từ evidence 2026-12-04)

| Mục | Kỳ vọng |
|---|---|
| `poi_id` mồ côi trong `slv_3p_poi_address` | 0 |
| `slv_3p_poi_contact`, `_price`, `_opening_hours`, `_rating`, `_amenity` | 271 mỗi bảng; hợp của năm bảng cũng 271 `poi_id` phân biệt (cùng 271) |
| `slv_3p_poi_review` | 1 |
| `slv_3p_poi_media` | 1 |
| `ctrl_cdc_state` khớp tập mồ côi với `trg_tbl = 'slv_3p_poi'`, `src_tbl = 'brz_3rd_crawler_poi_stream'` | 0 |
| POI LEGACY_INIT live mồ côi trong `gld_srv_poi_info` | 4 |
| Review live không LEGACY mồ côi | 5 dòng, 1 POI `55b1a432-428e-a792-b9c2-f85147b7fa72`, `load_origin` NULL |
| `slv_poi_media_info` live mồ côi | 1 POI (không tách nguồn) |
| Số dòng mồ côi từng bảng, số dòng `slv_3p_poi`, số dòng LEGACY review, số dòng state khác | Không có trong evidence → ghi nhận lúc chạy |

## Các bước thực hiện

### R1 — Tắt lịch

Tắt lịch (trigger) của `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H` trước khi chờ run. Huỷ hoặc chờ mọi run đang chạy kết thúc. Chạy K1, K2: phải đạt. Giữ lịch tắt đến R10, hoặc đến khi rollback xong.

### R2 — Deploy cổng cha và chèn config

1. Chạy K1, K2: phải đạt. `PL_VV_TRANS_SLV_TO_GLD_30M` đang tắt lịch và `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M` có `lock_exec_id` NULL.
2. Xem cạnh hiện có của hai node:

```sql
SELECT trg_tbl, pl_name, src_schema, src_tbl, is_active, priority, load_mode, nb_name
FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
WHERE trg_tbl IN ('gld_srv_poi_review', 'slv_poi_media_info')
ORDER BY trg_tbl, src_tbl;
```

   Kỳ vọng:
   - Mọi cạnh active có `pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M'`. Nếu không thì DỪNG.
   - Active của `gld_srv_poi_review`: `slv_3p_poi_review`, `slv_3p_poi_rating`.
   - Active của `slv_poi_media_info`: `slv_3p_poi_media`, `slv_pn_business_service_i18ns`, `slv_pn_business_services`.
   - Chưa có dòng `src_tbl = 'slv_3p_poi'`.

3. Publish `NB_GLD_SRV_POI_REVIEW` và `NB_SLV_POI_MEDIA_INFO` bản có cổng cha lên DEV. Làm cùng cửa sổ với bước 4. Nếu một nửa xong mà nửa kia chưa xong, hai node raise `ConfigError` trước khi ghi (fail-closed).
4. Chèn 2 dòng config (§18.1):

```sql
INSERT INTO lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
  (id, pl_name, src_schema, src_tbl, trg_schema, trg_tbl, is_active, priority, load_mode, align_path, dedup_order, nb_name)
SELECT COALESCE((SELECT MAX(id) FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config), 0) + t.seq,
       'PL_VV_TRANS_SLV_TO_GLD_30M', 'lh_vv_silver.dbo', 'slv_3p_poi', t.trg_schema, t.trg_tbl,
       1, 1, 'RECOMPUTE', CAST(NULL AS STRING), CAST(NULL AS STRING), t.nb_name
FROM VALUES
  (1, 'lh_vv_gold.dbo', 'gld_srv_poi_review', 'NB_GLD_SRV_POI_REVIEW'),
  (2, 'lh_vv_silver.dbo', 'slv_poi_media_info', 'NB_SLV_POI_MEDIA_INFO')
  AS t(seq, trg_schema, trg_tbl, nb_name)
WHERE NOT EXISTS (
  SELECT 1 FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config c
  WHERE c.pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M' AND c.src_schema = 'lh_vv_silver.dbo'
    AND c.src_tbl = 'slv_3p_poi' AND c.trg_schema = t.trg_schema AND c.trg_tbl = t.trg_tbl);
```

   Kỳ vọng `num_inserted_rows = 2` ở lần đầu. Chạy lại câu truy vấn ở bước 2. Cạnh active của mỗi node phải bằng đúng giá trị `SPEC.inputs`:
   - review: `{slv_3p_poi_review, slv_3p_poi_rating, slv_3p_poi}`.
   - media: `{slv_3p_poi_media, slv_pn_business_service_i18ns, slv_pn_business_services, slv_3p_poi}`.
   - Hai dòng mới có `is_active = 1`, `priority = 1`, `load_mode = 'RECOMPUTE'`.

5. Chạy `NB_00_ORCHES_SLV_TO_GLD` với tham số GLD_30M, lần lượt `p_mode = "PLAN"`, `"DRY_RUN"`, `"RUN"`.
   - `PLAN`: không khoá, không ghi. Kế hoạch phải có `gld_srv_poi_review` và `slv_poi_media_info` (cạnh mới chưa có watermark nên bẩn).
   - `DRY_RUN`: ghi `exec_id`. Chạy L1 (mục `Kiểm tra log và watermark`). Kỳ vọng:
     - `gld_srv_poi_review`: `deactivated_rows = 5`, `qg_json` có `orphan_poi_dropped = 1`.
     - `slv_poi_media_info`: `qg_json` có `orphan_poi_dropped = 1`; `deactivated_rows` ghi nhận.
     - Ghi nhận diff của các node khác.
   - `RUN`: ghi `exec_id`. Kỳ vọng `ctrl_log_run.status = 'SUCCESS'`. Số dòng giống `DRY_RUN`.

### R3 — Kiểm tra cổng cha

- Chạy lại R0.3: kỳ vọng 0 dòng.
- Chạy lại R0.4 với `source_name = 'google'`: kỳ vọng `orphan_poi = 0`.
- R0.1: kỳ vọng bằng đúng số R0.
- R0.2: kỳ vọng vẫn 4 dòng, cùng 4 `poi_id`.

Lệch thì DỪNG.

### R4 — Baseline sạch

Chạy `p_mode = "RUN"` lần lượt ENR_15M, GLD_30M, GLD_1H, với tham số ở bảng `Phạm vi và môi trường`. Kỳ vọng mỗi run có `status` là `SUCCESS` hoặc `NO_DATA`. Ghi `exec_id` của từng run.

### R5 — Kiểm tra trước khi xoá và ghi version (mốc backup)

1. Chạy K1, K2: phải đạt.
2. Ghi version mới nhất (cột `version`) của từng bảng. Ghi một lần, không ghi đè khi chạy lại.

```sql
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi LIMIT 1;                -- v_P
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_address LIMIT 1;        -- v_address
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_contact LIMIT 1;        -- v_contact
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_price LIMIT 1;          -- v_price
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_opening_hours LIMIT 1;  -- v_oh
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_rating LIMIT 1;         -- v_rating
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_amenity LIMIT 1;        -- v_amenity
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_review LIMIT 1;         -- v_review
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_media LIMIT 1;          -- v_media
DESCRIBE HISTORY lh_vv_ctrl.dbo.ctrl_cdc_state LIMIT 1;              -- v_S
```

   Trong mọi câu bên dưới, thay `<v_…>` bằng đúng số đã ghi ở bước này.

3. Thời hạn giữ file (cửa sổ rollback):

```sql
SHOW TBLPROPERTIES lh_vv_silver.dbo.slv_3p_poi_contact;  -- lặp cho _price, _opening_hours, _rating, _amenity, _review, _media
SHOW TBLPROPERTIES lh_vv_ctrl.dbo.ctrl_cdc_state;
```

   Ghi `delta.deletedFileRetentionDuration` và `delta.logRetentionDuration`. Nếu không đặt: `<CẦN NGƯỜI DÙNG CUNG CẤP: retention mặc định và lịch VACUUM ở DEV>`. Rollback phải xong trước khi `VACUUM` xoá file.

4. Số dòng và mồ côi tại version đã ghi:

```sql
SELECT 'slv_3p_poi' AS tbl, COUNT(*) AS total_rows FROM lh_vv_silver.dbo.slv_3p_poi VERSION AS OF <v_P>;  -- n_P, ghi lại

WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi VERSION AS OF <v_P>)
SELECT 'slv_3p_poi_address' AS trg_tbl,
       (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_address VERSION AS OF <v_address>) AS total_rows,
       COUNT(*) AS orphan_rows, COUNT(DISTINCT c.poi_id) AS orphan_poi,
       COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) AS null_poi_id
FROM lh_vv_silver.dbo.slv_3p_poi_address VERSION AS OF <v_address> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_contact', (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_contact VERSION AS OF <v_contact>),
       COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_contact VERSION AS OF <v_contact> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_price VERSION AS OF <v_price>),
       COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_price VERSION AS OF <v_price> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours VERSION AS OF <v_oh>),
       COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours VERSION AS OF <v_oh> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_rating VERSION AS OF <v_rating>),
       COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_rating VERSION AS OF <v_rating> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_amenity VERSION AS OF <v_amenity>),
       COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_amenity VERSION AS OF <v_amenity> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_review VERSION AS OF <v_review>),
       COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_review VERSION AS OF <v_review> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', (SELECT COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_media VERSION AS OF <v_media>),
       COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_media VERSION AS OF <v_media> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id;
```

   Kỳ vọng `orphan_poi`: address 0; contact, price, opening_hours, rating, amenity 271 mỗi bảng; review 1; media 1. Kỳ vọng `null_poi_id` = 0 ở mọi bảng (extract từ chối khoá doc NULL, architecture §8.1). `null_poi_id` > 0 thì DỪNG: MERGE theo `poi_id` không xoá được dòng NULL. Ghi `total_rows` và `orphan_rows` của từng bảng: `orphan_rows` là số `numTargetRowsDeleted` phải đạt ở R6.

```sql
-- Hợp 5 bảng 271 có đúng 271 poi_id phân biệt (cùng một tập). Kỳ vọng: 271.
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi VERSION AS OF <v_P>),
u AS (
  SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_contact VERSION AS OF <v_contact>
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_price VERSION AS OF <v_price>
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours VERSION AS OF <v_oh>
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_rating VERSION AS OF <v_rating>
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_amenity VERSION AS OF <v_amenity>
)
SELECT COUNT(*) AS distinct_orphan_poi_5 FROM u LEFT ANTI JOIN p ON u.poi_id = p.poi_id;
```

```sql
-- poi_id mồ côi của review và media (UUID). Kỳ vọng mỗi bảng 1 dòng. Ghi lại.
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi VERSION AS OF <v_P>)
SELECT DISTINCT 'slv_3p_poi_review' AS trg_tbl, c.poi_id
FROM lh_vv_silver.dbo.slv_3p_poi_review VERSION AS OF <v_review> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL
SELECT DISTINCT 'slv_3p_poi_media', c.poi_id
FROM lh_vv_silver.dbo.slv_3p_poi_media VERSION AS OF <v_media> c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
LIMIT 50;
```

5. Tạo `orphan_state_keys` (§18.3), đếm tập mồ côi toàn cục, đếm dòng state khớp:

```sql
CREATE OR REPLACE TEMP VIEW orphan_state_keys AS
WITH o AS (
  SELECT poi_id, CAST(NULL AS STRING) AS row_key, CAST(NULL AS STRING) AS trg_tbl FROM lh_vv_silver.dbo.slv_3p_poi_contact VERSION AS OF <v_contact>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_price VERSION AS OF <v_price>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours VERSION AS OF <v_oh>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_rating VERSION AS OF <v_rating>
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_amenity VERSION AS OF <v_amenity>
  UNION ALL SELECT poi_id, review_id, 'slv_3p_poi_review' FROM lh_vv_silver.dbo.slv_3p_poi_review VERSION AS OF <v_review>
  UNION ALL SELECT poi_id, media_dedup_key, 'slv_3p_poi_media' FROM lh_vv_silver.dbo.slv_3p_poi_media VERSION AS OF <v_media>
), orphan AS (
  SELECT o.* FROM o LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON o.poi_id = p.poi_id
)
SELECT DISTINCT poi_id AS entity_key, CAST(NULL AS STRING) AS trg_tbl FROM orphan
UNION
SELECT DISTINCT row_key, trg_tbl FROM orphan WHERE row_key IS NOT NULL;

-- Kích thước tập mồ côi toàn cục (poi_id). Ghi lại.
SELECT COUNT(*) AS global_orphan_poi FROM orphan_state_keys WHERE trg_tbl IS NULL;

-- Dòng state khớp, theo trg_tbl và loại khoá, tại v_S. Ghi lại.
-- Kỳ vọng: không có dòng trg_tbl = 'slv_3p_poi' (evidence: 0).
SELECT t.trg_tbl, CASE WHEN s.trg_tbl IS NULL THEN 'poi_id' ELSE 'row_key' END AS key_kind, COUNT(*) AS state_rows
FROM lh_vv_ctrl.dbo.ctrl_cdc_state VERSION AS OF <v_S> t
JOIN orphan_state_keys s
  ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
GROUP BY 1, 2
ORDER BY 1, 2;
```

   Ghi tổng `state_rows` là `n_S_orphan`.

**STOP R5.** Nếu một số đếm khác evidence thì DỪNG, không xoá. Người dùng quyết định và có thể cần probe mới. Các số cần khớp: 271 ×5, hợp 271, review 1, media 1, address 0, state `slv_3p_poi` 0.

### R6 — Xoá (phá huỷ; cần người dùng nói rõ "đồng ý xoá")

1. Chạy K1, K2: phải đạt. `PL_VV_TRANS_SLV_TO_GLD_30M` tắt lịch, khoá luồng trống.
2. Trước **mỗi** câu MERGE: `DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi LIMIT 1` phải trả `version = <v_P>`. Khác thì DỪNG.
3. Xoá con (§18.2). Chạy 7 lần, mỗi lần thay `<T>` / `<v_T>` bằng: (`slv_3p_poi_contact`, `<v_contact>`), (`slv_3p_poi_price`, `<v_price>`), (`slv_3p_poi_opening_hours`, `<v_oh>`), (`slv_3p_poi_rating`, `<v_rating>`), (`slv_3p_poi_amenity`, `<v_amenity>`), (`slv_3p_poi_review`, `<v_review>`), (`slv_3p_poi_media`, `<v_media>`). **Bỏ qua `slv_3p_poi_address`** (0 mồ côi, không tạo commit rỗng).

```sql
MERGE INTO lh_vv_silver.dbo.<T> AS t
USING (
  SELECT DISTINCT c.poi_id
  FROM lh_vv_silver.dbo.<T> VERSION AS OF <v_T> c
  LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON c.poi_id = p.poi_id
) AS s
ON t.poi_id = s.poi_id
WHEN MATCHED THEN DELETE;
```

   Sau mỗi bảng chạy `DESCRIBE HISTORY lh_vv_silver.dbo.<T> LIMIT 1`. Kỳ vọng `operation = 'MERGE'` và `operationMetrics.numTargetRowsDeleted` = `orphan_rows` của bảng đó ở R5. Ghi `version` mới là `v_T_after`. Lệch thì DỪNG.

4. Xoá `ctrl_cdc_state` (§18.3), sau cùng. Chạy trong cùng session đã tạo `orphan_state_keys` ở R5; nếu session đã mất, tạo lại view bằng đúng câu ở R5 với các version đã ghi, không ghi version mới. Trước khi xoá, đếm lại trên bảng hiện tại:

```sql
SELECT COUNT(*) AS state_rows_now
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN orphan_state_keys s
  ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl);
-- Kỳ vọng = n_S_orphan (R5). Lệch thì DỪNG.

MERGE INTO lh_vv_ctrl.dbo.ctrl_cdc_state AS t
USING orphan_state_keys AS s
ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
   AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
WHEN MATCHED THEN DELETE;
```

   `DESCRIBE HISTORY lh_vv_ctrl.dbo.ctrl_cdc_state LIMIT 1`: kỳ vọng `numTargetRowsDeleted = n_S_orphan`. Nếu MERGE báo lỗi multiple-match (một row key trùng một `poi_id`) thì DỪNG. Đây là fail-closed.

   Nếu `n_S_orphan = 0`, MERGE vẫn an toàn và kỳ vọng xoá 0 dòng.

### R7 — Kiểm tra sau khi xoá

Xem mục `Kiểm tra kết quả`, phần R7.

### R8 — RECOMPUTE downstream

Chạy `p_mode = "RUN"` lần lượt ENR_15M, GLD_30M, GLD_1H, với tham số ở bảng `Phạm vi và môi trường`. Ghi `exec_id` từng run.

### R9 — Kiểm tra downstream

Xem mục `Kiểm tra kết quả`, phần R9.

### R10 — Bật lại lịch

Chỉ bật lại khi R7 và R9 đều đạt (hoặc khi rollback đã xong và đạt). Bật lại lịch của `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H`.

### R11 — PostgreSQL

Sau lần sync kế tiếp (thời điểm: `<CẦN NGƯỜI DÙNG CUNG CẤP: lịch sync>`), xem mục `Kiểm tra kết quả`, phần R11.

## Kiểm tra kết quả

### R7 — Silver và state sau khi xoá

```sql
-- R7.1: câu mồ côi. Kỳ vọng: 8 dòng, mọi orphan_rows = 0 và mọi null_poi_id = 0
-- (7 bảng đã xoá + address vốn 0).
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_address' AS trg_tbl, COUNT(*) AS orphan_rows, COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) AS null_poi_id FROM lh_vv_silver.dbo.slv_3p_poi_address c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_contact', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id;
```

```sql
-- R7.2: slv_3p_poi không đổi. Kỳ vọng: COUNT(*) = n_P và version mới nhất = v_P.
SELECT COUNT(*) AS total_rows FROM lh_vv_silver.dbo.slv_3p_poi;
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi LIMIT 1;

-- R7.3: mỗi bảng đã xoá: COUNT(*) hiện tại = total_rows (R5) − orphan_rows (R5).
SELECT COUNT(*) FROM lh_vv_silver.dbo.<T>;   -- lặp cho 7 bảng
-- slv_3p_poi_address: COUNT(*) = total_rows (R5), version vẫn = v_address.

-- R7.4: state của tập mồ côi. Kỳ vọng: 0.
SELECT COUNT(*) AS state_rows_left
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN orphan_state_keys s
  ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl);
```

### R9 — Downstream sau RECOMPUTE

- **I8:** chạy L1 cho từng `exec_id` của R8. Kỳ vọng mọi node của ENR_15M, GLD_30M, GLD_1H có `inserted_rows = 0`, `updated_rows = 0`, `deactivated_rows = 0`. `qg_json` của `gld_srv_poi_review` và `slv_poi_media_info` có `orphan_poi_dropped = 0`. Số khác 0 thì DỪNG, so diff node trong `ctrl_log_table_run`. Nếu do việc xoá gây ra thì rollback silver.
- **Review:** chạy lại R0.3. Kỳ vọng 0 dòng: không còn review live không phải `LEGACY_INIT` của POI mồ côi, kể cả `55b1a432-428e-a792-b9c2-f85147b7fa72`.
- **Media:** chạy lại R0.4. Kỳ vọng `source_name = 'google'`: `orphan_poi = 0`.
- **Gallery:** chạy câu dưới. Kỳ vọng không có dòng `load_origin` khác `LEGACY_INIT`. Dòng `LEGACY_INIT` (nếu có) bằng số R0.6.

```sql
SELECT COALESCE(gg.load_origin, '(null)') AS load_origin, COUNT(*) AS live_rows
FROM lh_vv_gold.dbo.gld_srv_poi_media_gallery gg
WHERE gg.deleted_at IS NULL AND gg.poi_id IN (<poi_id google mồ côi ghi ở R0.5>)
GROUP BY 1;
```

- **LEGACY_INIT:** R0.1 bằng đúng R0. R0.2 vẫn 4 `poi_id` như R0. R0.7 từng `poi_id` bằng R0.

### R11 — Hiệu lực phía PostgreSQL (sau sync)

Chạy lại các câu R0.8. Kỳ vọng:
- `live_review_leak = 0`.
- `apps.srv_poi_media_gallery`: 0 dòng live cho `poi_id` google mồ côi. Ngoại lệ: nếu R0.6 có dòng `LEGACY_INIT`, số dòng phải bằng số đó.
- Review và info của 4 POI LEGACY bằng đúng số R0.8.

Nếu sync chưa chạy thì ghi "chưa sync" và kiểm lại sau. Không bịa kết quả.

## Chạy lại để kiểm tra idempotency

Làm sau R9 và trước R10, khi lịch vẫn tắt. Chạy K1, K2 trước mỗi bước ghi.

1. **Config insert:** chạy lại câu R2 bước 4. Kỳ vọng `num_inserted_rows = 0`. Mỗi node vẫn chỉ có một dòng `src_tbl = 'slv_3p_poi'`.
2. **Xoá con:** chạy lại câu R6 bước 3 cho một bảng, ví dụ `slv_3p_poi_review`, với **đúng** `<v_review>` đã ghi. Không ghi version mới. Kỳ vọng source khớp 0 dòng. Nếu Delta tạo commit mới thì `numTargetRowsDeleted = 0`. Ghi nhận có tạo commit hay không. Nếu có commit mới, commit mới nhất không còn là commit xoá R6. Khi đó chỉ dùng được rollback bằng re-insert, không dùng `RESTORE` cho bảng đó.
3. **Xoá state:** chạy lại MERGE ở R6 bước 4. Kỳ vọng 0 dòng bị xoá. R7.4 vẫn = 0.
4. **NB_00:** chạy lại GLD_30M `p_mode = "RUN"`. Kỳ vọng `NO_DATA`, hoặc mọi node 0/0/0. `trg_version` của `gld_srv_poi_review` và `slv_poi_media_info` không đổi.
5. Chạy lại R7.1 và R7.2: kết quả giống lần đầu.

## Kiểm tra log và watermark

```sql
-- L1: kết quả node của một lần NB_00.
SELECT trg_tbl, status, inserted_rows, updated_rows, deactivated_rows, trg_version, qg_json, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '<exec_id ghi ở bước tương ứng>'
ORDER BY trg_tbl
LIMIT 50;

-- L2: dòng run.
SELECT exec_id, pl_name, run_mode, status, tbl_total_count, tbl_success_count, tbl_failed_count, tbl_no_data_count, started_at, ended_at, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE exec_id = '<exec_id>';
```

```sql
-- L3: hộp thư hai cạnh mới. Sau R2 RUN và sau R8: status = 'SUCCESS', last_src_version = version hiện tại của slv_3p_poi (= v_P sau R6).
SELECT watermark_id, status, last_src_version, watermark_value, last_run_id, error_message, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id IN ('wm_e__gld_srv_poi_review__slv_3p_poi', 'wm_e__slv_poi_media_info__slv_3p_poi');
```

- Sau mỗi lần NB_00 và trước R10, chạy lại K1. Kỳ vọng khoá `wm_flow__` của các pipeline đã chạy có `lock_exec_id` NULL và `status` không phải `RUNNING`.
- `wm_transform_brz_3rd_crawler_poi_stream`: không có extract nào chạy trong lần này. Kỳ vọng `last_src_version`, `watermark_value` và `updated_at` giống lúc R5. Ghi giá trị lúc R5 bằng K1 mở rộng thêm cột `last_src_version`, `watermark_value`.
- Không có bước nào sửa tay `ctrl_mng_watermark`.
- `ctrl_cdc_state` chỉ đổi ở R6 bước 4. Kiểm trùng khoá theo `CTRL_TABLES_CONTEXT.md` §8, kỳ vọng 0 dòng:

```sql
SELECT trg_tbl, entity_key, COUNT(*)
FROM lh_vv_ctrl.dbo.ctrl_cdc_state
WHERE src_tbl = 'brz_3rd_crawler_poi_stream'
GROUP BY 1, 2 HAVING COUNT(*) > 1
LIMIT 50;
```

## Rollback và forward recovery

Mọi bước rollback ghi dữ liệu cần: 4 lịch đang tắt và K1, K2 đạt, đặc biệt `PL_VV_TRANS_SLV_TO_GLD_30M` tắt lịch và `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M` có `lock_exec_id` NULL. Rollback phải xong trong thời hạn giữ file ghi ở R5. Dùng đúng các version đã ghi ở R5. Không ghi version mới.

### Forward recovery (ưu tiên)

| Điểm lỗi | Cách xử lý |
|---|---|
| R2: config đã chèn mà notebook chưa publish (hoặc ngược lại) | Hai node raise `ConfigError` trước khi ghi. Làm nốt nửa còn thiếu, hoặc rollback nửa kia. Dữ liệu không đổi. |
| R2 RUN lỗi ở một node | MERGE của node chưa commit và cạnh chưa tiến. Sửa rồi chạy lại NB_00 GLD_30M. |
| Cổng cha soft-delete nhầm dòng gold | Sửa code rồi chạy lại. MERGE hồi sinh dòng (`deleted_at IS NOT NULL` tính là đổi) khi dòng nguồn có lại. |
| R4/R5 lệch số | Chưa ghi gì. DỪNG cho người dùng quyết định; có thể cần probe mới. |
| R6 lỗi sau k/7 bảng | k bảng đã sạch, state chưa xoá. Chạy lại R6 với version đã ghi: bảng sạch khớp 0, các bảng còn lại tiếp tục. |
| R6 xong bảng con, lỗi ở bước state | Dòng state còn lại vô hại. Chạy lại R6 bước 4. `ConcurrentModificationException` thì chạy lại (idempotent). |
| R8 một node lỗi | Node đó không commit. Sửa rồi chạy lại NB_00. |
| R9 có thay đổi dòng khác 0 | DỪNG. So diff trong `ctrl_log_table_run`. Nếu do việc xoá gây ra thì rollback silver như dưới. |

### Rollback cổng cha và config

Trong cửa sổ tắt lịch, tắt 2 dòng config (không xoá dòng; seed giữ lịch sử):

```sql
UPDATE lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
SET is_active = 0
WHERE pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M' AND src_schema = 'lh_vv_silver.dbo' AND src_tbl = 'slv_3p_poi'
  AND trg_tbl IN ('gld_srv_poi_review', 'slv_poi_media_info');
```

Cùng cửa sổ đó, publish lại bản notebook trước thay đổi của `NB_GLD_SRV_POI_REVIEW` và `NB_SLV_POI_MEDIA_INFO` (bản ở HEAD `cd39e3a`). Dòng gold đã soft-delete chỉ quay lại khi dòng nguồn còn tồn tại.

### Rollback silver

Chạy cho từng bảng đã xoá ở R6. Khoá `<K>`:
- `poi_id` với contact, price, opening_hours, rating, amenity.
- `review_id` với review.
- `media_dedup_key` với media.

```sql
INSERT INTO lh_vv_silver.dbo.<T>
SELECT b.* FROM lh_vv_silver.dbo.<T> VERSION AS OF <v_T> b
LEFT ANTI JOIN lh_vv_silver.dbo.<T> c ON b.<K> = c.<K>
WHERE b.poi_id NOT IN (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi VERSION AS OF <v_P>);
```

Kiểm tra sau khi chèn:
- `COUNT(*)` của bảng = `total_rows` ở R5.
- Câu mồ côi R5 bước 4 chạy trên bảng hiện tại trả lại đúng `orphan_rows` / `orphan_poi` của R5.

Chỉ được dùng `RESTORE TABLE lh_vv_silver.dbo.<T> TO VERSION AS OF <v_T>` khi `DESCRIBE HISTORY lh_vv_silver.dbo.<T> LIMIT 1` cho thấy commit mới nhất chính là commit xoá R6 (`version = v_T_after`, `operation = 'MERGE'`). Ngược lại thì dùng re-insert.

Dòng mồ côi chèn lại không rò xuống downstream vì cổng cha vẫn giữ. Nếu chạy lại R8, `orphan_poi_dropped` > 0 trở lại là bình thường.

### Rollback `ctrl_cdc_state` (không bao giờ `RESTORE`; partner dùng chung bảng)

1. Tạo lại `orphan_state_keys` bằng đúng câu ở R5 với các version đã ghi.
2. Chỉ xoá dòng `src_tbl = 'brz_3rd_crawler_poi_stream'` của tập khoá mồ côi. Bước này dọn cả dòng mới do lần chạy lỗi ghi ra:

```sql
MERGE INTO lh_vv_ctrl.dbo.ctrl_cdc_state AS t
USING orphan_state_keys AS s
ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
   AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
WHEN MATCHED THEN DELETE;
```

   Sau đó chạy lại R7.4: kỳ vọng 0.

3. Chèn lại từ version đã ghi (§18.4):

```sql
INSERT INTO lh_vv_ctrl.dbo.ctrl_cdc_state
SELECT b.* FROM lh_vv_ctrl.dbo.ctrl_cdc_state VERSION AS OF <v_S> b
JOIN orphan_state_keys s
  ON b.src_tbl = 'brz_3rd_crawler_poi_stream' AND b.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR b.trg_tbl = s.trg_tbl)
LEFT ANTI JOIN lh_vv_ctrl.dbo.ctrl_cdc_state c
  ON c.src_tbl = b.src_tbl AND c.trg_tbl <=> b.trg_tbl AND c.entity_key = b.entity_key;
```

   Nếu danh sách cột đã đổi từ `v_S`, `b.*` sẽ lỗi (fail-closed). Khi đó liệt kê cột tường minh theo DDL ở `CTRL_TABLES_CONTEXT.md` §8: `trg_schema`, `trg_tbl`, `entity_key`, `src_schema`, `src_tbl`, `src_object`, `cdc_op`, `cdc_ts_ms`, `cdc_lsn`, `raw_ingested_at`, `is_deleted`, `src_version`, `last_run_id`, `updated_at`.

4. Đối chiếu:
   - Số dòng khớp tập khoá (câu `state_rows_now` ở R6 bước 4) phải bằng `n_S_orphan`.
   - So cả dòng, gồm cột NULL, bằng `EXCEPT ALL` hai chiều trên mọi cột. Cả hai chiều phải ra 0 dòng.

```sql
SELECT t.* FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
LEFT SEMI JOIN orphan_state_keys s
  ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
EXCEPT ALL
SELECT b.* FROM lh_vv_ctrl.dbo.ctrl_cdc_state VERSION AS OF <v_S> b
LEFT SEMI JOIN orphan_state_keys s
  ON b.src_tbl = 'brz_3rd_crawler_poi_stream' AND b.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR b.trg_tbl = s.trg_tbl)
LIMIT 50;
-- Chiều kia: đảo hai vế (VERSION AS OF <v_S> EXCEPT ALL bảng hiện tại). Cả hai phải 0 dòng.
```

   Lệch thì DỪNG và không bật lịch.

5. Sau rollback: chạy K1, K2 rồi mới làm R10.

## Kết quả người dùng ghi nhận

Người dùng điền sau khi chạy ở Fabric DEV. Chỉ ghi UUID và số đếm. Đến khi điền xong, trạng thái vẫn là `CHỜ CHẠY`.

- Ngày chạy: `<điền>`
- Người chạy: `<điền>`
- Workspace DEV: `<điền>`

| Bước | Mục | Kỳ vọng | Thực tế | Đạt? |
|---|---|---|---|---|
| R0.1 | LEGACY live `gld_srv_poi_info` / `gld_srv_poi_review` (dòng, POI) | ghi nhận | info 37776/37776; review 847209/52822 | đạt (mốc) |
| R0.2 | POI LEGACY mồ côi trong info | 4 | 36853 | lệch evidence; D-06 |
| R0.3 | Review live không LEGACY mồ côi | 1 POI `55b1a432-428e-a792-b9c2-f85147b7fa72`, 5 dòng | đúng 1 poi, 5 dòng, load_origin NULL | đạt |
| R0.4/R0.5 | `slv_poi_media_info` mồ côi theo `source_name`; `poi_id` google | ghi nhận (evidence 1 POI tổng) | google 1 poi / 10 dòng, cùng poi rò review; partner 246 poi / 1050 dòng | đạt cho google |
| R0.6 | Gallery live của POI google mồ côi theo `load_origin` | ghi nhận | load_origin null, 10 dòng, 1 poi | đạt (mốc) |
| R0.7 | Review LEGACY của 4 POI | ghi nhận | | |
| R0.8 | PostgreSQL mốc | ghi nhận | | |
| R1 | Lịch tắt; K1, K2 | khoá NULL, 0 run RUNNING | | |
| R2 | Cạnh trước khi chèn | đúng như R2 bước 2 | | |
| R2 | `num_inserted_rows` | 2 | version 39, numOutputRows 2 | đạt |
| R2 | Cạnh active = `SPEC.inputs` | đúng | cả hai node có `slv_3p_poi` active | đạt |
| R2 | DRY_RUN `exec_id`; review `deactivated_rows`; `orphan_poi_dropped` review / media | 5; 1 / 1 | `1b84c64f-4865-4063-9834-079166abe4ff`; review 5 và 1; media `deactivated_rows` 10 và 1 | đạt |
| R2 | RUN `exec_id`; status | SUCCESS | `ca07b58f-1628-40ee-abbe-b9ac91cda2a0`; SUCCESS. Review 5, media 10, gallery 10. Info +223/+4/0 vì entity `DATA_CHANGED` | đạt cổng cha |
| R3 | R0.3 / google R0.4 / R0.1 / R0.2 | 0 / 0 / = R0 / = R0 | 0 / 0 / 37776 và 847209 giữ nguyên / 36853 | đạt |
| R4 | `exec_id` + status ENR_15M, GLD_30M, GLD_1H | SUCCESS hoặc NO_DATA | ENR `ca5ac8ff-994a-4b12-b741-dddf15911401` NO_DATA; GLD_30M `4f2bae18-9a5a-43b0-93e9-5bd998361267` NO_DATA; GLD_1H `e200d889-6232-44d7-ab59-673178aebff0` SUCCESS, amenity +4/0/−3 | đạt |
| R5 | `v_P`, `v_address`, `v_contact`, `v_price`, `v_oh`, `v_rating`, `v_amenity`, `v_review`, `v_media`, `v_S` | ghi nhận | 5, 5, 9, 8, 8, 8, 8, 8, 9, 68 | đạt (mốc) |
| R5 | Retention | ghi nhận | chưa chạy | chưa |
| R5 | `n_P` | ghi nhận | chưa chạy | chưa |
| R5 | `orphan_poi` address / contact / price / opening_hours / rating / amenity / review / media | 0 / 271 / 271 / 271 / 271 / 271 / 1 / 1 | đúng các số đó | đạt |
| R5 | `null_poi_id` mọi bảng | 0 | 0 | đạt |
| R5 | `total_rows`, `orphan_rows` từng bảng | ghi nhận | review 5 dòng, media 10 dòng; năm bảng 271 dòng | đạt |
| R5 | Hợp 5 bảng | 271 | 271 | đạt |
| R5 | `poi_id` mồ côi review / media | ghi nhận (UUID) | cả hai là `55b1a432-428e-a792-b9c2-f85147b7fa72` | đạt |
| R5 | `global_orphan_poi` | ghi nhận | chưa tách riêng | chưa |
| R5 | State khớp theo `trg_tbl`, loại khoá; `n_S_orphan` | `slv_3p_poi` = 0; còn lại ghi nhận | `slv_3p_poi` = 271 | lệch; dừng trước xoá |
| R6 | Người dùng đồng ý xoá | có | đồng ý, 2026-12-04, gồm 271 dòng state `slv_3p_poi` | đạt |
| R6 | `numTargetRowsDeleted` từng bảng; `v_T_after` | = `orphan_rows` R5 | 271, 271, 271, 271, 271, 5, 10. Version sau: contact 10, price 9, hours 9, rating 9, amenity 9, review 9, media 10. `slv_3p_poi` vẫn 5, count 22765 | đạt |
| R6 | `numTargetRowsDeleted` state | = `n_S_orphan` | version 69, xoá 1899 (271×7 + review 1 + media 1). Còn 0 | đạt |
| R7.1 | Câu mồ côi 8 dòng | mọi `orphan_rows` = 0, `null_poi_id` = 0 | 8 bảng `orphan_rows` = 0. `null_poi_id` chưa chọn lại | đạt phần orphan_rows |
| R7.2 | `slv_3p_poi` count / version | = `n_P` / = `v_P` | 22765 / version 5 | đạt |
| R7.3 | Count từng bảng | `total_rows` − `orphan_rows`; address không đổi | | |
| R7.4 | State còn lại | 0 | 0 cho 271 khoá | đạt |
| R8 | `exec_id` ENR_15M, GLD_30M, GLD_1H | ghi nhận | `40428c1c-9804-4955-b7eb-2e4783f56d5a` SUCCESS; `9a2c657c-23ce-42fd-bd86-a86b6b37a90d` SUCCESS; `a370d646-ccd9-402d-af01-fbe4c2c53a8f` NO_DATA | đạt |
| R9 | Mọi node 0/0/0; `orphan_poi_dropped` | 0/0/0; 0 | không node nào đổi dòng | đạt |
| R9 | Review / media google / gallery không LEGACY mồ côi | 0 / 0 / 0 | 0 / 0 / 0 dòng live của poi rò | đạt |
| R9 | LEGACY R0.1, R0.2, R0.7 | = R0 | 37776/37776, 847209/52822, info mồ côi 36853 | đạt |
| Idempotency | Config / xoá con / xoá state / NB_00 | 0 / 0 / 0 / NO_DATA hoặc 0/0/0 | | |
| Log | L3 hai cạnh; K1 khoá; `wm_transform_brz_3rd_crawler_poi_stream` không đổi; state không trùng khoá | SUCCESS; NULL; không đổi; 0 | | |
| R10 | Lịch bật lại | có | người dùng xác nhận bốn lịch đã bật, 2026-12-04 | đạt |
| R11 | `live_review_leak` / gallery google mồ côi | 0 / 0 | người dùng xác nhận đã đạt kỳ vọng | đạt |
| Rollback | Có dùng không; bước nào; kết quả `EXCEPT ALL` hai chiều | ghi nhận | | |

Kết luận của người dùng: PASS, 2026-12-04. Bốn lịch đã bật. PostgreSQL `live_review_leak` và gallery của poi rò đạt 0.
