# Runbook runtime — 20261130-enr-ml-poi-name-review-summary

## Phạm vi và môi trường

Fabric DEV. Agent không chạy Fabric. Phạm vi là silver `slv_enr_poi_info_multi_lang`, gold `gld_srv_poi_multi_lang`, registry enrichment, và init `NB_SETUP_LEGACY_GOLD_POI`. PostgreSQL và API không đổi.

## Điều kiện tiên quyết

- Extract thủ công đang không chạy. Ghi version hiện tại của silver multi-lang, gold multi-lang, và registry enrichment.
- Notebook trong repo đã được publish đúng bản có `enrmlnamepy`, `srvmlrevpy`, và rule P1/P2.
- `p_pin_json` của lần RUN init được chấp nhận gần nhất. Pin rỗng lấy version mới nhất của mọi bảng legacy và có thể đổi cột khác. Nếu pin AI không có `ref_review_summary`, preflight dừng. Version đã probe là 11726.

## Baseline trước khi chạy

Đếm dòng và version của `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` và `lh_vv_gold.dbo.gld_srv_poi_multi_lang`. Chụp các dòng `ctrl_cfg_schema_registry` có `src_tbl = partner_raw_data`.

## Các bước thực hiện

1. Dừng extract thủ công. Ghi version silver, gold, registry.
2. Publish `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV`.
3. Chụp registry partner. Chạy các cell định nghĩa mà `enrbrzcfgpy` cần, rồi chạy đúng cell `enrbrzcfgpy`. So lại registry partner. Khác thì dừng, không chạy tiếp.
4. Chạy `enrmlnamepy`. Nếu guard dừng, ghi các count và dừng. Không nới guard.
5. Chạy `enrmlnamepy` lần hai. `updated_n` phải là 0.
6. Chạy `srvmlrevpy`.
7. Publish `NB_GLD_SRV_POI_MULTI_LANG`. Chạy `NB_00_ORCHES_SLV_TO_GLD` với `p_force_nodes = gld_srv_poi_multi_lang`, rồi chạy lại.
8. Publish `NB_SETUP_LEGACY_GOLD_POI`. Chạy `p_mode = PLAN` với đúng `p_pin_json` đã chốt. Dừng để người dùng xác nhận count. Notebook không lọc stage: PLAN/RUN ghi map, info, multi-lang, review, media và amenity. `legacy_upsert` cập nhật mọi dòng `LEGACY_INIT` khớp khóa và đổi `updated_at` cả khi giá trị không đổi.
9. Chạy `p_mode = RUN` với cùng pin. Xác nhận commit init không đổi dòng pipeline (`load_origin` null).

Không chạy lại `enrbrzpy`, `mlexppy`, `mlsrcpy`, `oldpricepy`.

## Kiểm tra kết quả

- Backfill: `old_n + new_n + no_tuple_n = silver_n` trước và sau. Khóa trùng = 0. Lần hai cập nhật 0.
- Ba dòng `poi_id = 00000000-0000-0000-0000-000000000001` giữ `poi_name` và `review_summary` null ở silver và gold.
- P2: số `review_summary` có giá trị = 0. P1 google và partner khớp silver, kể cả null.
- `multi_lang_source_name_other` = 0 và `multi_lang_source_name_null` = 3, trừ khi có dòng mới.
- `review_summary_conflict_n` của PLAN = 0 tại pin 11726. `review_summary` chuỗi rỗng trên dòng `LEGACY_INIT` = 0.

## Chạy lại để kiểm tra idempotency

`enrmlnamepy` lần hai cập nhật 0 dòng. Node gold chạy lại không đổi dòng khi dữ liệu nguồn không đổi. Init RUN lần hai vẫn cập nhật `updated_at` của mọi dòng `LEGACY_INIT` khớp khóa.

## Kiểm tra log và watermark

`enrmlnamepy` nhả khóa `wm_transform_brz_enrichment_result` khi xong. `srvmlrevpy` nhả khóa `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M`. Commit silver backfill có metadata `ENRMLNAME:`. Không đổi watermark value.

## Rollback và forward recovery

Ưu tiên sửa tiếp. Rollback đồng thời notebook và registry, rồi seed lại. Giữ cột nullable. Node cũ đưa `poi_name` gold về null và để `review_summary` ở giá trị cuối trên dòng đã cập nhật. Init cũ ghi `review_summary` NULL cho dòng `LEGACY_INIT` qua `to_target`. `RESTORE` Delta chỉ khi không có commit sau và extract cùng flow đã dừng. Restore riêng silver có thể làm `ctrl_cdc_state` đi trước dữ liệu.

## Kết quả người dùng ghi nhận

2026-11-30, Fabric DEV, người dùng gửi stdout.

`enrbrzcfgpy`: `Seed 34 cột / 2 bảng` vào `lh_vv_ctrl.dbo.ctrl_cfg_schema_registry` cho `lh_vv_bronze.dbo.brz_enrichment_result`. Dòng in `enrbrzcfgpy 2 wm_transform_brz_enrichment_result`.

`enrmlnamepy` lần 1: `silver_n` 66366, `key_n` 66366, `no_tuple_n` 3, `no_tuple_other_n` 0, `no_event_n` 0, `dup_payload_n` 0, `drift_n` 0. Trước ghi `old_n` 66363, `new_n` 0. Sau ghi `updated_n` 66363, `old_n` 0, `new_n` 66363, `v_pre` 15, `v_post` 16.

`srvmlrevpy`: `srvmlrev: +['gld_srv_poi_multi_lang.review_summary']`.

`enrmlnamepy` lần 2: `updated_n` 0, `v_pre` 16, `v_post` 16. `old_n` 0, `new_n` 66363, `silver_n` 66366, `no_tuple_n` 3, mọi guard 0.

`NB_00_ORCHES_SLV_TO_GLD`, `p_pl_name = PL_VV_TRANS_SLV_TO_GLD_30M`, `p_force_nodes = gld_srv_poi_multi_lang`.

- Lần 1, exec `0ccf5644-4b66-40f6-b785-1a76cbb97638`: `gld_srv_poi_multi_lang` SUCCESS, inserted 0, updated 66401, deactivated 0, `trg_version` 28. Pipeline `PARTIAL_FAILED`.
- Lần 2, exec `4a3d81dd-083c-45ce-be78-03a35307dda8`: cùng node SUCCESS, inserted 0, updated 0, `trg_version` 28. Pipeline `PARTIAL_FAILED`.
- Cùng lỗi ngoài scope: `slv_pn_product_sale` không parse `58774-09-09 16:50:00.000000`. `gld_srv_product_offer` không chạy vì node trước lỗi. Lần 1 còn `gld_srv_poi_info` updated 0, hai node hotel offer updated 0.

`probe_gold_ml_name_review`: `CHECK` PASS. `silver_n` 66366, `gold_n` 165664, `p1_n` 66366, `p2_n` 99298. Khóa trùng 0. Ba dòng placeholder null ở silver và gold. `null_source_n` 3, `other_source_n` 0, `p1_review_mismatch_n` 0, `google_poi_name_mismatch_n` 0, `p2_review_filled_n` 0.

PLAN init, exec `lgp-9833c5c4accb4e7f86627b543a01fd2d`, không ghi (`inserted` 0, `v_pre` và `v_post` null). Pin: `poi_master` 9164, `poi_enrichment_display` 7326, `poi_detail` 7794, `poi_review` 69, `poi_rating` 63, `ai_enriched_poi` 11875. `review_summary_conflict_n` 0, `review_summary_filled_n` 128896, `review_summary_unplaced_n` 16, `to_insert` 0, `present_live` 136526. `ai_rows` 136754.

RUN init, exec `lgp-211f8d114fbe4aea9308a4eed5ef0ff8`, cùng pin PLAN. `review_summary_conflict_n` 0, `review_summary_filled_n` 128896, `review_summary_unplaced_n` 16.

Commit: review 15→16, info 35→36, multi-lang 28→29, media 16→17 inserted 206, amenity 15→16. Map 3→3 `NOT_COMMITTED`. Mọi stage đã commit có `inserted` 0, trừ media. JSON không có số dòng updated.

`probe_init_run_commit`: `CHECK` PASS. Commit 29 của `gld_srv_poi_multi_lang` cập nhật 74607 dòng, inserted 0, deleted 0. `pipeline_changed_n` 0. Dòng `LEGACY_INIT` còn 99254, `legacy_filled_n` 74238, `legacy_blank_n` 0. Info cập nhật 29437, review cập nhật 592797, media inserted 206 và cập nhật 245829, amenity cập nhật 72199. Metadata của cả năm commit là `LEGACY_INIT:lgp-211f8d114fbe4aea9308a4eed5ef0ff8`.
