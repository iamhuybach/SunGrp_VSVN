# Hướng dẫn kiểm chứng runtime

## Phạm vi và môi trường

Fabric DEV. Chạy tay hai notebook, không gắn pipeline. Sandbox `NB_SETUP_GLD_INIT_LEGACY_POI` ghi sáu bảng `gld_init_*`. Notebook gốc `NB_SETUP_LEGACY_GOLD_POI` ghi `gld_poi_legacy_id_map` và các bảng `gld_srv_*`. Nguồn legacy là `sgr_visitvn_prd_batch.lh_vv_gold.dbo` tại đúng version dưới đây. Agent không chạy notebook.

## Điều kiện tiên quyết

- `p_target_ws` = `sgr_visitvn_dev`. Đây là workspace trong `docs/context/mapping_legacy_gold_to_gld_srv.md` mục amenity cho `ref_dictionary_amenities`. Notebook dựng cả gold đích và từ điển từ tham số này.
- `p_pin_json` = `{"poi_master":1597,"poi_enrichment_display":837,"poi_detail":799,"poi_review":145,"poi_rating":134,"ai_enriched_poi":2709}`
- Sáu bảng đích của notebook đang chạy đã có, kể cả `load_origin`.
- Notebook gốc nhận khoá `PL_VV_TRANS_SLV_TO_GLD_30M`. Chạy khi khoá đang rảnh.

## Baseline trước khi chạy

Với từng bảng đích của notebook sắp chạy, ghi `version` từ `DESCRIBE HISTORY <bảng> LIMIT 1` vào mục kết quả. Không chép dữ liệu dòng.

## Các bước thực hiện

1. Mở `NB_SETUP_GLD_INIT_LEGACY_POI`. Đặt `p_mode = "PLAN"`, `p_target_ws` và `p_pin_json` như trên. Chạy notebook.
2. Dừng R1 khi một `dup_key_n` khác 0, hoặc số ở mục kiểm tra không khớp. Nếu `info.no_vi_n > 0` và `info.dup_key_n > 0`, không RUN. Đó là quyết định của người dùng.
3. Đặt `p_mode = "RUN"` và chạy ngay sau PLAN, cùng pin.
4. Chạy RUN lần nữa, cùng pin.
5. Lặp bước 1–4 với `NB_SETUP_LEGACY_GOLD_POI`.
6. Nếu `review.lost_present_n > 0`, ghi số đó. Việc dọn dòng cũ thuộc task khác và không chặn kết quả RUN.

## Kiểm tra kết quả

Mỗi lần PLAN hoặc RUN in JSON. Đạt khi mọi `dup_key_n` bằng 0 và:

- `review.candidates` = 358565, `review.picked_n` = 565
- `media.candidates` = 139646, `media.cover_and_gallery_n` = 26278
- `amenity.label_drop_n` = 127, `amenity.candidates` = 33987
- `multi_lang.candidates` ≤ 70332

`amenity.candidates` còn phụ thuộc từ điển silver hiện tại. RUN không được có commit `UNKNOWN`.

## Chạy lại để kiểm tra idempotency

RUN lần hai của từng notebook, cùng pin. Mọi `inserted` bằng 0. Sandbox không có commit update vì `gilmain` chỉ cập nhật khi cột nghiệp vụ đổi.

## Kiểm tra log và watermark

Hai notebook không đẩy watermark. Notebook gốc nhận và nhả khoá `PL_VV_TRANS_SLV_TO_GLD_30M`. JSON thành công không có `unlock_error`.

## Rollback và forward recovery

Sửa code bằng `git revert` cả hai notebook và test cùng lúc. Dòng do lần chạy ghi có `load_origin = LEGACY_INIT`. Cách ưu tiên là sửa quy tắc rồi chạy lại: upsert sửa dòng `LEGACY_INIT`. Lần chạy lại không xóa khoá đã chèn thừa. Xóa chúng cần `RESTORE` về `v_pre` hoặc xóa có chủ đích, và chỉ sau khi người dùng đồng ý, sau `DESCRIBE HISTORY`. Trên `gld_srv_*`, restore còn bỏ commit pipeline sau `v_pre`. Bảng `gld_init_*` không có consumer, nhưng restore vẫn cần người dùng đồng ý.

## Kết quả người dùng ghi nhận

- 2026-12-03, `NB_SETUP_GLD_INIT_LEGACY_POI`, `p_mode = PLAN`, `p_target_ws = sgr_visitvn_dev`.
- Lần `p_pin_json` rỗng, exec `gil-242e7ed5084e4353baf628018075b662`, notebook tự lấy đúng pin 1597/837/799/145/134/2709.
- Lần pin tường minh, exec `gil-368889a0da7c4433805f9040cbf8726b`. Các số kiểm tra trùng lần đầu.
- Mọi `dup_key_n` = 0. `info.no_vi_n` = 2 và `info.dup_key_n` = 0, nên R1 không chặn RUN.
- `review.candidates` = 358565, `review.picked_n` = 565, `review.lost_present_n` = 0.
- `media.candidates` = 139646, `media.cover_and_gallery_n` = 26278.
- `amenity.candidates` = 33987, `amenity.label_drop_n` = 127.
- `multi_lang.candidates` = 70332.
- 2026-12-03, RUN đầu, exec `gil-e3f912fa56ee4c10b806ca0df62b75bb`. Không có commit `UNKNOWN`.
- `review` COMMITTED, inserted 565, version 1 sang 2. `info` COMMITTED, inserted 4708, version 1 sang 2. `multi_lang` COMMITTED, inserted 13610, version 1 sang 2.
- `map`, `media`, `amenity` NOT_COMMITTED, inserted 0, version giữ 1.
- 2026-12-03, RUN lần hai, exec `gil-ba4435c75a1b48fb9c06c10e84e3a7d7`. Mọi `inserted` = 0. Mọi commit là `NOT_COMMITTED`. Version không đổi: review, info, multi_lang giữ 2; map, media, amenity giữ 1.
- R2 của sandbox đạt.
- 2026-12-03, `p_legacy_init_sandbox_check`: `fail` rỗng. `info_live_n` = 26799. `ml_live_n` = 70332. Mọi số lệch và số khoá trùng bằng 0.
- 2026-12-03, `NB_SETUP_LEGACY_GOLD_POI` PLAN, exec `lgp-6a739134360a4fdebee6724b450930df`. Pin hiện tại: poi_master 9686, poi_enrichment_display 7744, poi_detail 8221, poi_review 69, poi_rating 63, ai_enriched_poi 12474. Khác pin sandbox 1597/837/799/145/134/2709.
- Mọi `dup_key_n` = 0. `info.no_vi_n` = 0. `review.lost_present_n` = 0. `vi_key_lost_n` = 1. `map.drift_n` = 25345. `info.destination_changed_n` = 8150.
- 2026-12-03, RUN đầu notebook gốc, exec `lgp-96fe5070fa64464ba73ed9b5dee83d0f`. Không có commit `UNKNOWN`, không có `unlock_error`.
- inserted: map 165, info 65, multi_lang 9077, media 393, amenity 851, review 0. Review vẫn `COMMITTED`, version 16 sang 17.
- 2026-12-03, RUN lần hai, exec `lgp-9fae2678bc184d6f864f8867ff83d9f6`. Mọi `inserted` = 0. Không có commit `UNKNOWN`. `review.lost_present_n` = 0.
- Map `NOT_COMMITTED`, version giữ 4. Info, multi_lang, review, media, amenity vẫn `COMMITTED` và version tăng 1. Không có dòng mới. Notebook gốc cập nhật dòng `LEGACY_INIT` mỗi lần RUN.
