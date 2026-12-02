# Hướng dẫn kiểm chứng runtime

Trạng thái: `CHỜ CHẠY`

## Phạm vi và môi trường

Fabric DEV, workspace đang mở (gọi là `<DEV ws>`). Lakehouse gold `lh_vv_gold`, silver `lh_vv_silver`. Một người chạy một notebook một lúc. Agent không chạy notebook này.

Notebook:

- `notebooks/NB_SETUP_GLD_INIT_DDL.ipynb`
- `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb`

`<DEV ws>` là tên workspace Fabric đang mở notebook. Không điền `sgr_visitvn_prd_batch`. Notebook đối chiếu tên này với workspace hiện tại và dừng nếu lệch.

Sáu bảng đích, schema `lh_vv_gold.dbo`: `gld_init_poi_legacy_id_map`, `gld_init_srv_poi_info`, `gld_init_srv_poi_multi_lang`, `gld_init_srv_poi_review`, `gld_init_srv_poi_amenity`, `gld_init_srv_poi_media_gallery`.

Nguồn gold cũ, chỉ đọc: `sgr_visitvn_prd_batch.lh_vv_gold.dbo`. Từ điển, chỉ đọc: `<DEV ws>.lh_vv_silver.dbo.ref_dictionary_amenities`.

## Điều kiện tiên quyết

- Import hai notebook vào workspace DEV. Chưa gắn pipeline hay lịch.
- `NB_LIB_TRANSFORM_SLV_GLD` có trong cùng workspace (`%run`).
- Sáu bảng `gld_srv_poi_*` và `gld_poi_legacy_id_map` đang vận hành còn nguyên. Notebook init không sửa chúng.
- `ref_dictionary_amenities` đã có ở silver của `<DEV ws>`.
- Không người khác chạy hai notebook này cùng lúc.

Tham số đúng như cell tham số trong repo. Chỉ đổi giá trị khi bước bên dưới nói.

`NB_SETUP_GLD_INIT_DDL`, cell `gidparams`:

- `p_apply = "false"`
- `p_target_ws = ""` — trước khi chạy, điền `<DEV ws>`

`NB_SETUP_GLD_INIT_LEGACY_POI`, cell `gilparams`:

- `p_mode = "PLAN"`
- `p_pin_json = ""`
- `p_target_ws = ""` — điền cùng `<DEV ws>`

## Baseline trước khi chạy

Chạy đọc, ghi `version` của `DESCRIBE HISTORY` và ba cột khoá. Lưu vào `evidence/results/baseline.txt`.

Với mỗi bảng `<DEV ws>.lh_vv_gold.dbo.gld_srv_poi_info`, `gld_srv_poi_multi_lang`, `gld_srv_poi_review`, `gld_srv_poi_amenity`, `gld_srv_poi_media_gallery`, `gld_poi_legacy_id_map`, và `<DEV ws>.lh_vv_silver.dbo.ref_dictionary_amenities`:

```sql
DESCRIBE HISTORY <fq> LIMIT 1
```

```sql
SELECT lock_exec_id, lock_at, updated_at
FROM <DEV ws>.lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M'
```

Đúng một dòng watermark. Giữ nguyên bộ kết quả để so ở bước kiểm tra cuối.

## Các bước thực hiện

1. `NB_SETUP_GLD_INIT_DDL`: `p_apply = "false"`, `p_target_ws = "<DEV ws>"`. Chạy hết cell từ trên xuống.
2. Đổi `p_apply = "true"`, giữ `p_target_ws`. Chạy lại từ cell `gidplan` đến `gidexit`.
3. `NB_SETUP_GLD_INIT_LEGACY_POI`: `p_mode = "PLAN"`, `p_pin_json = ""`, `p_target_ws = "<DEV ws>"`. Chạy hết cell.
4. Nếu `destination.decision` hoặc `enriched.decision` khác `OK`, dừng. Dán summary vào `evidence/results/`. Không chuyển `RUN`.
5. D-12. Câu `RLIKE` trên bản hiện tại không trả dòng. Đếm bằng `startswith` trên version 1596 và trên bản hiện tại. `UPDATE` chỉ chạy khi bản hiện tại có dòng. Version cũ không sửa được. PLAN sau đó để `p_pin_json = ""`.
6. Đổi `p_mode = "RUN"`. Điền `p_pin_json` bằng đúng object `pins` trong summary PLAN sau bước 5. Giữ `p_target_ws`. Chạy lại từ cell `gilconst` đến hết.

## Kiểm tra kết quả

- Bước 1: JSON có `apply=false`, `seed_rows=0`, sáu bảng trong `plan` đều `CREATE`, `blocked` rỗng. Chưa có bảng `gld_init_*`. Ghi `source_drift`; danh sách này không chặn chạy.
- Bước 2: `status=SUCCESS`, `created` đủ sáu tên bảng.
- Bước 3: `inserted` bằng 0 ở mọi slot, sáu bảng vẫn version 0.
- Bước 6: mỗi slot có `commit=COMMITTED`.
- Trên năm bảng `gld_init_srv_*`: `SELECT DISTINCT load_origin` chỉ trả `LEGACY_INIT`.
- `SELECT source_name, count(*) FROM <DEV ws>.lh_vv_gold.dbo.gld_init_srv_poi_info GROUP BY source_name` thấy nhóm `google` và `partner`.
- Mỗi khoá dưới đây: `GROUP BY <khoá> HAVING count(*) > 1` trả 0 dòng.
  - map: `legacy_poi_id`
  - info: `poi_id`
  - multi_lang: `poi_id, lang`
  - review: `review_id`
  - amenity: `poi_id, business_sector, amenity_group, amenity_raw`
  - media: `media_id, poi_id`
- `SHOW TABLES IN <DEV ws>.lh_vv_silver.dbo LIKE 'slv_init*'` không có dòng.
- Lặp baseline: mọi `version` và `lock_exec_id`, `lock_at`, `updated_at` không đổi.

## Chạy lại để kiểm tra idempotency

- Ngay sau bước 2, chạy lại INIT với `p_apply = "true"` và cùng `p_target_ws`. Sáu bảng là `EXISTS_OK`, `created` rỗng, `DESCRIBE HISTORY` của mỗi bảng `gld_init_*` không tăng version.
- Ngay sau bước 5, dán `evidence/probes/spark001_rerun_version.py` vào một cell chỉ đọc. Điền `p_target_ws` cùng giá trị notebook. Lưu JSON vào `evidence/results/spark001_after_first_run.json`.
- Chạy lại map `p_mode = "RUN"` với cùng `p_pin_json` và `p_target_ws`. `inserted=0` ở cả sáu slot.
- Chạy lại đúng probe đó. Lưu `evidence/results/spark001_after_second_run.json`. Hai file JSON phải giống nhau: `version`, `n`, `checksum` của cả sáu bảng không đổi. Checksum phủ khoá và `updated_at` của năm bảng serving.

## Kiểm tra log và watermark

Hai notebook không ghi `ctrl_log_*` và không ghi `ctrl_mng_watermark`. Bằng chứng là câu `SELECT` ở baseline, chạy lại sau bước 5 và sau lần chạy idempotency: `lock_exec_id`, `lock_at`, `updated_at` giữ nguyên. Summary JSON của notebook là log của lần chạy.

## Rollback và forward recovery

Rollback, chạy ngoài hai notebook, chỉ sáu bảng `gld_init_*`:

```sql
DROP TABLE IF EXISTS <DEV ws>.lh_vv_gold.dbo.gld_init_poi_legacy_id_map;
DROP TABLE IF EXISTS <DEV ws>.lh_vv_gold.dbo.gld_init_srv_poi_info;
DROP TABLE IF EXISTS <DEV ws>.lh_vv_gold.dbo.gld_init_srv_poi_multi_lang;
DROP TABLE IF EXISTS <DEV ws>.lh_vv_gold.dbo.gld_init_srv_poi_review;
DROP TABLE IF EXISTS <DEV ws>.lh_vv_gold.dbo.gld_init_srv_poi_amenity;
DROP TABLE IF EXISTS <DEV ws>.lh_vv_gold.dbo.gld_init_srv_poi_media_gallery;
```

Không `DROP` bảng `gld_srv_*`, `gld_poi_legacy_id_map`, hay bảng silver. Bảng đang vận hành không cần rollback.

Forward recovery khi dữ liệu sandbox sai: `RESTORE TABLE <fq gld_init_*> TO VERSION AS OF <v_pre>` với `v_pre` trong summary của slot đó, hoặc `DROP` sáu bảng rồi chạy lại INIT `p_apply=true` và map `RUN` với cùng `pins`.

## Kết quả người dùng ghi nhận

- 2026-12-03, INIT `p_apply=false`, `p_target_ws=sgr_visitvn_dev`: pass. Sáu bảng `CREATE`, `created` rỗng, `seed_rows=0`. File: `evidence/results/init_apply_false.json`.
- 2026-12-03, INIT `p_apply=true`, cùng workspace: pass. `created` đủ sáu bảng, `seed_rows=0`. File: `evidence/results/init_apply_true.json`.
- `source_drift` của `gld_init_srv_poi_multi_lang`: `poi_id` và `lang` trên `gld_srv_poi_multi_lang` đang nullable, DDL repo là NOT NULL. Không chặn CREATE. Bảng `gld_init_*` tạo theo DDL repo.
- Chưa có: INIT chạy lại (`EXISTS_OK`) và probe SPARK-001.
- 2026-12-03, map `PLAN`: `inserted=0` mọi slot. `enriched.decision=OK`. `destination.decision=USER_DECISION` vì `stop_n=1443` (`NOT_JSON`), `conflict_n=0`. File: `evidence/results/map_plan.json`. Không chuyển `RUN`. Pins: `poi_master=1596`, `poi_enrichment_display=837`, `poi_detail=799`, `poi_review=145`, `poi_rating=134`, `ai_enriched_poi=2709`.
- 2026-12-03, đếm `startswith [` trên `poi_master`: `pinned_1596=72588`, `current=72588`. Đây là mọi giá trị Google bắt đầu bằng `[`, gồm cả JSON đúng. Chưa UPDATE.
- 2026-12-03, map `RUN` đầu, `exec_id=gil-282006592d2447faaf35b71596ca6f0e`, pin `poi_master=1597`: sáu slot `commit=COMMITTED`, `v_pre=0`, `v_post=1`. Inserted: map 74070, info 22091, multi_lang 56722, review 358000, media 139646, amenity 33987. File: `evidence/results/map_run_first.json`.
- 2026-12-03, probe SPARK-001 sau RUN đầu: sáu bảng `version=1`, `n` khớp inserted. File: `evidence/results/spark001_after_first_run.json`.
- 2026-12-03: RUN thứ hai `gil-d0898fd9217d451398f62f477ed96219`: sáu slot `inserted=0`, `v_pre=1`, `v_post=1`, `commit=NOT_COMMITTED`. Probe thứ hai trùng `version`, `n`, `checksum`. SPARK-001 đạt. File: `evidence/results/map_run_second.json`, `evidence/results/spark001_after_second_run.json`.

Dán output đã lược vào `.ai/tasks/20261202-gld-init-legacy-poi-sandbox/evidence/results/`. Tối đa 50 dòng mỗi kết quả, không dữ liệu cá nhân, không secret.
