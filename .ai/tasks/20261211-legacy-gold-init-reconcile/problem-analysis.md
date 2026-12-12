# Phân tích vấn đề: 20261211-legacy-gold-init-reconcile

## Phạm vi

Task gốc: `20261211-legacy-gold-init-reconcile`, nhận chuyển giao phần legacy của task D-13 (`decision.md` D-01).

Câu hỏi phân tích: điều gì trong `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` gây ra bốn hiện tượng sau?

1. Mất `is_active = false` của POI cũ.
2. Mất cờ `is_recommended` cũ.
3. Mất media chỉ có ở dòng en/ko.
4. Thời gian chạy dài.

Trong phạm vi: notebook này, hai file test của nó (`tests/test_legacy_gold_poi_init_contract.py`, `tests/test_gld_init_legacy_poi_sandbox_contract.py`) và tài liệu mapping.

Ngoài phạm vi:

- Dòng do node sở hữu trong `gld_srv_poi_info`, node `NB_GLD_SRV_POI_INFO` và tín hiệu bật lại cờ từ nguồn mới. Phần này thuộc phiên D-13 (`decision.md` D-06; `handoffs/d13-node-request.md`).
- Bổ sung từ điển amenity (U3), làm ở task khác (`decision.md` D-06).
- `services/data-serving-service` (`decision.md` D-01).

Tài liệu này chỉ mô tả vấn đề, không đề xuất giải pháp và không ước tính.

## Bài toán

Lời người dùng, giữ nguyên văn:

- **R1**: "POI cũ có is_active = false thì sang bảng mới (gld_init_* và gld_*) bắt buộc vẫn là false. [...] Kể cả khi có update mới, POI vẫn giữ false."
- **R2**: "Job NB_SETUP_LEGACY_GOLD_POI chạy quá lâu. [...] Kết quả, guard, pin, idempotency, soft delete và thứ tự commit phải giữ nguyên." và "Không hy sinh logic để đạt con số."
- **Mục tiêu R2**: ban đầu "10 giây cho run", sau đó "Chốt mục tiêu này": RUN `gld_init` tối đa 6 phút, `gld` tối đa 15 phút, không tính khởi động Spark session (`decision.md` D-07).
- **U6**: "Giữ cờ cũ. Tương tự như is_active, khi nào có sự kiện hoặc field khác ghi mới thay đổi. Luồng chính không được thay đổi field này nếu is_recommended đang là false"; sau đó "Đồng ý khuyến nghị."
- **U2**: "Sao không lấy đúng review_summary của dòng. Nếu review_summary là null thì để null"
- **U1, U4, U5**: "Còn lại theo khuyến nghị".

Cách hiểu đã ghi trong ledger:

| Mục | Quy tắc đã chốt | Nguồn |
|---|---|---|
| R1 | POI mới là `false` khi bất kỳ dòng ngôn ngữ cũ nào có `is_active = false`. Chỉ áp dụng cho info, không đổi `is_active` của media. | D-04; mục 2026-12-12 |
| U1 | Gộp media của mọi lang, cover ưu tiên dòng vi. | D-06, D-08 |
| U2 | Lấy `review_summary` đúng (`poi_id` cũ, `lang`), không có thì NULL, không lấy chéo lang. | D-06 |
| U4, U5 | Giữ hành vi hiện tại. | D-06 |
| U6 | Lấy cờ cũ của dòng `vi_key`. Cờ cũ NULL thì dùng quy tắc partner. Chỉ `false` là bền. | D-06 |

## Hiện trạng

Cell `lgpmain` được dẫn theo biến `stage` trong code. Số liệu p09 lấy ở dev và scope `gld_init`. Số liệu p10 lấy từ PLAN.

### Luồng ghi chung

- **H1.** Có sáu bảng đích và sáu lời gọi `write_insert_only`, theo thứ tự map, info, multi_lang, review, media, amenity (`lgpmain`; `p10_plan_summary_before.json` `targets`).
- **H2.** MERGE của năm bảng `srv` chỉ UPDATE và xoá mềm dòng `load_origin = 'LEGACY_INIT'`. Mọi cột ngoài khoá, `created_at`, `deleted_at`, `load_origin` và `keep_cols` đều được ghi lại khi khác nguồn (`lgppure`, `legacy_upsert_sql`).
- **H3.** Lần ghi info chỉ truyền `keep_cols=("destination_id",)` (`lgpmain`, stage info). `is_active` và `is_recommended` vì vậy là cột được ghi lại.
- **H4.** Riêng media gọi với `claim_null` bật: dòng có `load_origin` NULL, còn sống và trùng `row_hash` được nhận lại thành `LEGACY_INIT` (`lgpmain`, stage media; `legacy_upsert_sql`).

### `is_active`

- **H5.** Stage info đọc `poi_master.is_active` thành `_old_active`, rồi tính `_inactive` = 1 khi có bất kỳ dòng ngôn ngữ nào là `false`.
- **H6.** Cùng stage đó gán `is_active` bằng hằng `F.lit(True)`. `_inactive` chỉ dùng cho metric `old_inactive_n` và bị bỏ trước `to_target`.
- **H7.** Có 3768 POI cũ inactive, và `new_inactive_n` = 0 ở bảng mới. Số POI có `is_active` lệch giữa các lang là 0 (`p09a_diff_info.json` `old_inactive`, `columns.is_active`, `cross_lang_diff_poi_n`).
- **H8.** PLAN cho `old_inactive_n` = 3768 ở `gld_init` và 3983 ở `gld` (`p10_plan_summary_before.json`).
- **H9.** Mapping ghi đúng hành vi của code: "Hằng `true`. Không lấy `poi_master.is_active`" (`mapping_legacy_gold_to_gld_srv.md` §1 dòng 26).
- **H10.** Node cũng ghi hằng `is_active = true`, ghi đè dòng `LEGACY_INIT` cùng `poi_id` và đặt `load_origin` NULL (`handoffs/d13-node-request.md`, Hiện trạng node).

### `is_recommended`

- **H11.** Stage info lấy `poi_master.is_recommended` của dòng `vi_key` qua `master_one` rồi join vào `info_src`.
- **H12.** Sau đó, cùng stage gọi `.withColumn("is_recommended", is_p)`, với `is_p` đúng khi `source_name` là `partner`. Giá trị cũ bị thay ở mọi dòng.
- **H13.** So với cờ cũ: 8372 POI giống, 18418 POI có cờ cũ NULL nhưng bảng mới có giá trị, 9 POI khác nhau (`p09a_diff_info.json` `columns.is_recommended`).
- **H14.** `test_init_rating_review_recommended` đòi chuỗi `.withColumn("is_recommended", is_p)` có trong code.
- **H15.** Mapping ghi nguồn là `poi_master.is_recommended`, "Dòng `lang = vi`" (§1 dòng 24). Tài liệu không nhắc quy tắc partner.

### Media

- **H16.** `det` là `poi_detail` inner join `vi_key`, và `vi_key` chỉ gồm dòng `lang = 'vi'` được chọn (`lgpmain`, stage map và info). Stage media tách `cover` và `gallery` từ `det`.
- **H17.** Dữ liệu cũ có 140463 khoá media, bảng mới có 139646. Phần thiếu gồm 811 khoá chỉ ở dòng không phải vi và 6 khoá của POI không có dòng vi (`p09d_diff_media.json` `rows`).
- **H18.** `poi_with_lost_media_n` = 144. Có 390 POI có tập media khác nhau giữa các lang. Không khoá nào có `blob_url` khác nhau giữa các lang. `blob_url` và `is_cover` của 139646 khoá chung đều khớp (`p09d_diff_media.json`).
- **H19.** `media_src` gộp theo (`poi_id`, `media_id`, `blob_url`, `source_name`). `test_init_media_one_row_is_cover` khoá cách gộp này và metric `cover_and_gallery_n`.
- **H20.** Mapping §5 ghi nguồn chỉ là dòng `lang = vi`. `cover_id` và `cover_blob_url` của info cũng lấy từ `det` (`lgpmain`, stage info).
- **H21.** PLAN `gld` có `media.soft_delete_n` = 226, còn `gld_init` là 0 (`p10_plan_summary_before.json`).

### Thời gian chạy

| Chỉ số PLAN (`p10_stage_timing.json`) | `gld_init` | `gld` |
|---|---|---|
| Tổng, không tính session | 674.7 s | 2615.3 s |
| Stage info | 328.9 s | 1470.3 s |
| Stage multi_lang | 123.8 s | 633.3 s |
| Tỷ trọng info + multi_lang | 67% | 80% |
| 27 `count()` của info | 265.3 s | 1238.9 s |
| 16 `count()` của multi_lang | 87.7 s | 372.9 s |
| `setup` | 59.4 s | 120.1 s |
| `first` lâu nhất của multi_lang | 18.6 s | 129.5 s |

- **H22.** RUN do người dùng báo: khoảng 20 phút ở `gld_init`, hơn 1 giờ ở `gld`. Mốc khởi động session của các lần RUN này không có (`p10_run_history.json`).
- **H23.** `info_src` không được persist. Trong 27 `count()` của stage info, 21 cái chạy trên `info_src` hoặc DataFrame dẫn xuất từ nó. Sáu cái còn lại chạy trên `rows`, `agg`, `raw_rating` và `review_cnt` (`lgpmain`, stage info).
- **H24.** `info_src` được nối dần với đích, `poi_detail`, `poi_master`, `ai_enriched_poi`, `poi_rating`, `poi_review` và từ điển. Các action nằm xen giữa các bước nối này (`lgpmain`, stage info).
- **H25.** multi_lang dùng lại `info_src` để dựng `parents` và `codes`. `mp`, `pm`, `vi_key`, `det` và `enr_one` cũng không persist, dù được nhiều bước dùng lại (`lgpmain`).
- **H26.** Các DataFrame được giữ lại là `DICT`, `LOSE`, `WIN`, `ALL_MASTER` và `lab`. Trong stage multi_lang, `count()` trên `ml_src`, `enr_one`, `rs_one` và `old_cat` chạy trước khi `lab` được persist (`lgpmain`).
- **H27.** Ở scope `gld` có hai nguồn. Mỗi lần gọi `old()` dựng lại phép join với `WIN` và `ALL_MASTER` cho từng nguồn (`lgpmain`, `old`; `p10_plan_summary_before.json` `sources`).
- **H28.** Có ba UDF Python: `destination_ids_shape`, `legacy_hours`, `amenity_enum_values`. Hai UDF đầu nằm trong lineage của `info_src` (`lgpmain`).
- **H29.** Mỗi lần ghi ở RUN chạy thêm một `count()` khoá trùng, đọc history trước ghi, MERGE và đọc history sau ghi (`lgpmain`, `write_insert_only`). PLAN không chạy phần này.
- **H30.** Cấu hình đo: `spark.sql.shuffle.partitions` = 200, adaptive và coalesce bật, native tắt (`p10_stage_timing.json` `conf`).
- **H31.** `test_d13_gate004_multi_lang_label_dag_materialized_once` đòi stage multi_lang có đúng một `.persist(`, một `lab.agg(`, và `lab.unpersist()` sau lần ghi.

### Phần đã đúng yêu cầu hoặc lệch tài liệu

- **H32.** `review_summary` đã join theo (`poi_id`, `lang`) và chuỗi rỗng thành NULL (`lgpmain`, stage multi_lang). Hành vi này khớp U2.
- **H33.** Mapping §4 ghi `ref_dictionary_amenities`, điều kiện `is_active` và khoá (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`). Code dùng `slv_ref_dictionary_amenities`, `deleted_at` NULL, `is_category` false và khoá (`poi_id`, `amenity_group`, `amenity`, `lang`) (`lgpmain`, stage amenity).

## Khoảng trống hoặc nguyên nhân

**1. Mất `is_active = false`**

- Nguyên nhân trực tiếp là hằng `true` ở stage info (H6). Notebook đã đọc và tính trạng thái inactive (H5) nhưng chỉ đếm, không ghi. Kết quả là 3768 POI lệch ở `gld_init` (H7).
- Đây là hành vi được ghi trong mapping (H9), nên tài liệu cũng trái R1.
- `is_active` không nằm trong `keep_cols` (H3). Mỗi RUN vì vậy đưa dòng `LEGACY_INIT` về giá trị notebook tính ra, kể cả khi giá trị ở đích đã được sửa khác đi (H2).
- Sửa riêng notebook này không đủ cho toàn bộ R1 ở `gld_srv_poi_info`. Luồng legacy không cập nhật dòng do node sở hữu (H2), và node ghi `true` (H10).

**2. Mất `is_recommended` cũ**

- Cờ cũ được đọc đúng từ dòng `vi_key` (H11), sau đó bị ghi đè bằng quy tắc partner (H12).
- So với U6, 9 POI đang sai. Với 18418 POI có cờ cũ NULL, quy tắc partner trùng với quy tắc đã chốt (H13).
- Test giữ chặt hành vi hiện tại (H14). Mapping mô tả một quy tắc khác với code và chưa có nhánh cờ cũ NULL (H15).
- Tính bền của `false` sau khi node ghi đè nằm ngoài notebook này (H10).

**3. Mất media chỉ ở en/ko**

- Nguồn media bị giới hạn ở dòng `vi_key` ngay từ phép join tạo `det` (H16). Media chỉ có ở en/ko không bao giờ vào `media_src`, gồm cả POI không có dòng vi (H17).
- Nguyên nhân không phải bước gộp khoá hay lệch `blob_url`: các khoá chung đều khớp và không có `blob_url` lệch giữa các lang ở dev (H18).
- `det` dùng chung cho info và media (H16, H20). Cùng một giới hạn lang đang quyết định cả `cover_id` của info, là cột D-08 yêu cầu giữ nguyên.
- Mapping §5 ghi đúng giới hạn cũ nên trái U1 (H20).

**4. Thời gian chạy**

- Nguyên nhân chính thấy được trong PLAN là nhiều action tính lại cùng một lineage chưa persist. Chuỗi `info_src` dài dần (H24) và bị 21 `count()` gọi lại (H23). Riêng `count()` chiếm khoảng 81% thời gian stage info ở `gld_init` và 84% ở `gld`.
- multi_lang chịu cùng vấn đề ở phần trước khi `lab` được persist, và kéo lại lineage của `info_src` (H25, H26). Bước persist của GATE-004 chỉ bao phủ phần sau `lab`.
- Scope `gld` nặng hơn vì lượng dữ liệu lớn hơn và `old()` dựng lại phép join hai nguồn ở mỗi lần gọi (H27).
- UDF Python trong lineage của `info_src` có thể bị chạy lại theo từng action (H28). Đây là suy luận từ code; chi phí riêng chưa đo.
- RUN có thêm chi phí ghi mà PLAN không thấy (H29). PLAN hiện đã vượt mục tiêu của RUN ở cả hai scope: 674.7 s so với 360 s, và 2615.3 s so với 900 s.
- Ràng buộc "giữ nguyên" của R2 gắn với các guard, metric và thứ tự commit đang nằm xen trong chuỗi action (H1, H24, H29), cùng hình dạng code mà test GATE-004 kiểm (H31).

**Không phải khoảng trống của code**

- U2 đã đúng hành vi yêu cầu (H32). U4 và U5 giữ nguyên theo D-06.
- §4 của mapping lệch code (H33): đây là lỗi tài liệu, không phải lỗi dữ liệu.

## Đối tượng bị ảnh hưởng

| Nhóm | Đối tượng | Ảnh hưởng |
|---|---|---|
| Bảng `gld_init` | `gld_init_srv_poi_info` | `is_active`: 3768 POI. `is_recommended`: 9 POI |
| Bảng `gld_init` | `gld_init_srv_poi_media_gallery` | Thiếu 811 + 6 khoá |
| Bảng `gld` | `gld_srv_poi_info` | `old_inactive_n` 3983, chưa tách dòng `LEGACY_INIT` và dòng node |
| Bảng `gld` | `gld_srv_poi_media_gallery` | Cùng code nên cùng giới hạn lang; số khoá thiếu chưa đo |
| Bảng chỉ chịu ảnh hưởng thời gian chạy | Map, multi_lang, review, amenity của cả hai scope | Kết quả phải giữ nguyên theo R2 |
| Notebook | `NB_SETUP_LEGACY_GOLD_POI`, cell `lgpmain`; `lgppure` chứa quy tắc MERGE | Nơi phát sinh cả bốn vấn đề |
| Notebook ngoài phạm vi | `NB_GLD_SRV_POI_INFO` | Ghi đè cờ của cùng `poi_id` (D-13) |
| Cấu hình | `p_mode`, `p_scope`, `p_pin_json`; cấu hình Spark ở H30 | RUN bắt buộc đủ pin của PLAN |
| Test | `test_legacy_gold_poi_init_contract.py` | Khoá hành vi `is_recommended`, cách gộp media và hình dạng persist của multi_lang |
| Test | `test_gld_init_legacy_poi_sandbox_contract.py` | Trong phạm vi, nội dung chưa được đọc ở bước này |
| Tài liệu | `mapping_legacy_gold_to_gld_srv.md` §1 dòng 24 và 26, §4, §5 | Trái quyết định đã chốt hoặc trái code |
| Consumer | Serving API | Lọc `is_active` ở media, không lọc ở info (`handoffs/d13-node-request.md`). `false` ở info vì vậy chưa tự ẩn POI qua API |

## Câu hỏi

1. Trong 3983 POI cũ inactive ở scope `gld`, bao nhiêu POI đang thuộc dòng node (`load_origin` NULL) nên không được luồng legacy sửa?
2. Nếu một POI được bật tay thành `true` ở dòng `LEGACY_INIT` trong khi nguồn cũ vẫn `false`, lần RUN legacy sau có được đưa nó về `false` không?
3. Với 9 POI lệch `is_recommended`, bao nhiêu POI có cờ cũ `false` và bao nhiêu có cờ cũ `true`?
4. Ở scope `gld`, số POI có cờ `is_recommended` cũ NULL và số POI lệch quy tắc partner là bao nhiêu?
5. Ở nguồn prd, có bao nhiêu khoá media chỉ nằm ở dòng en/ko?
6. Ở nguồn prd, có khoá media nào có `blob_url` khác nhau giữa các lang không? Mapping §5 quy định trường hợp này dừng trước MERGE.
7. 144 POI ở `poi_with_lost_media_n` đã gồm các POI không có dòng vi (6 khoá) chưa?
8. Nguyên nhân của `media.soft_delete_n` = 226 ở PLAN `gld` là gì, và 226 dòng này có được phép xoá mềm ở RUN không?
9. Mỗi MERGE trong sáu MERGE tốn bao lâu ở RUN, theo từng bảng đích và từng scope?
10. Thời lượng RUN người dùng báo (khoảng 20 phút và hơn 1 giờ) có gồm khởi động Spark session không?
11. Trong stage multi_lang của `gld`, khoảng 119 s nằm ngoài các action đo được (633.3 s so với 514.3 s). Phần này là gì?
12. Ba UDF Python chiếm bao nhiêu thời gian trong các stage dùng chúng?
13. `spark.sql.shuffle.partitions` = 200 và số executor lúc đo ảnh hưởng bao nhiêu tới thời gian chạy?
14. `info_src`, `parents` và `node_codes` đọc `INFO_FQ` theo kiểu lazy. Ở RUN, các bước multi_lang sau MERGE info thấy trạng thái trước hay sau ghi, và kết quả hiện tại có phụ thuộc điều đó không?
15. `test_gld_init_legacy_poi_sandbox_contract.py` có khoá hành vi nào về `is_active`, `is_recommended`, media hoặc số action không?