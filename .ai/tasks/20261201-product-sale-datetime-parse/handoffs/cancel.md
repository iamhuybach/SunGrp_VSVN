# Handoff hủy task `20261201-product-sale-datetime-parse`

Ngày: 2026-12-01. Người dùng hủy task, coi là fail, và yêu cầu hoàn nguyên code git. Task mới phải đọc file này trước khi sửa notebook hoặc đụng Fabric DEV.

Code git đã về `HEAD` `09babe3`. Không còn `EPOCH_AUTO_TS`, không còn cell `pnepochpy`. Evidence và quyết định nằm trong thư mục task này. Không copy file evidence sang task mới. Không chạy lại `run-gate` kiến trúc trên task id này: vòng kiến trúc và review đều đã dùng hết 2 lượt.

## Việc task mới phải giải quyết

`PL_VV_TRANS_SLV_TO_GLD_30M` dừng ở `NB_SLV_PN_PRODUCT_SALE` với `SparkUpgradeException` `INCONSISTENT_BEHAVIOR_CROSS_VERSION.PARSE_DATETIME_BY_NEW_PARSER`. Chuỗi parser không đọc được có dạng `58774-09-09 16:50:00.000000` và `58774-09-10 07:16:40.000000`. `NB_GLD_SRV_PRODUCT_OFFER` không chạy. Policy session là `EXCEPTION`. Không đặt `timeParserPolicy`.

Nguyên nhân dữ liệu đã chứng minh: rule `EPOCH_S_TS` gọi `timestamp_seconds` trên token 13 chữ số. Giá trị mili-giây bị lưu thành giây, ra năm khoảng 58774, rồi lọt vào thống kê Delta. Đọc thẳng file Parquet thì được. `SELECT *`, `MIN`/`MAX`, và `SELECT COUNT(*) FROM (SELECT * FROM ... LIMIT 1)` thì ném lỗi. `NodeContext.is_empty` trong `NB_LIB_TRANSFORM_SLV_GLD` dùng đúng dạng `limit(1).count()`, nên notebook sale không cần sửa logic nghiệp vụ.

## Pain point

1. Dòng sạch không có nghĩa là bảng đọc được. `slv_pn_product_posts` đã ghi hai lần. Version 7 đổi mili-giây-bị-đọc-thành-giây về instant thật bằng `timestamp_millis(unix_seconds(...))`. Version 8 ghi đè y nguyên để làm mới thống kê. Sau version 8: 36 dòng, `bad_src_*` = 0, stats trong `_delta_log/*.json` sạch (`stats_bad_after` = 0). Canary session mới vẫn parse `58774-09-10 07:16:40.000000`. Ghi đè lần nữa không xoá chuỗi đó.

2. Chỗ còn nghi là thống kê mở rộng, chưa được mở nội dung. Property `delta.stats.extended.collect` và `delta.stats.extended.inject` đều `true`. `_delta_log/_stats` có `_latest_v1` và `_raw_v1`. `_commits` không có file con. Probe chỉ liệt kê tên, chưa đọc byte và chưa tìm chuỗi `58774` trong sidecar. Không xoá `_stats`, không tắt inject, không `VACUUM` khi chưa có quyết định mới.

3. Mốc năm 9999 làm hỏng điều kiện "bad" cũ. Người dùng chọn: datetime không parse được, như năm 58774, ghi thành thời điểm lớn nhất parser mới còn đọc. Mốc đã tính là `9999-12-31 23:59:59 UTC` = `timestamp_seconds(253402300799)`. Ngưỡng bad cũ là `unix_seconds > 9999999999`. Mốc 9999 lớn hơn ngưỡng đó, nên post-check đếm chính giá trị vừa ghi là `bad` và `odd`. `slv_pn_products` đã commit xong rồi cell mới dừng. Digest sau ghi khớp khung đã kẹp. Bảy bảng phía sau products chưa được ghi.

4. Git và Fabric DEV đang lệch. Git đã về rule `EPOCH_S_TS`. Trên DEV, 18 dòng `ctrl_cfg_schema_registry` đã thành `EPOCH_AUTO_TS`. Lib `NB_LIB_EXTRACT_RAWDATA` trên DEV có thể vẫn còn rule đó vì đã deploy trước khi hoàn nguyên git. Đồng bộ lib cũ trong khi registry còn `EPOCH_AUTO_TS` sẽ làm extract gãy. Không bật lại lịch trước khi task mới chốt thứ tự hoàn registry và lib.

5. Hai bảng đã đổi dữ liệu, bảy bảng chưa. Không `RESTORE` và không `VACUUM` trong lúc hủy. Version cũ còn trong log cho đến khi có `VACUUM`.

6. Vòng kiến trúc và review của task này đã hết. Task mới là chỗ thiết kế bước thống kê. Đừng nối thêm vào task id này.

## Trạng thái Fabric DEV lúc hủy

Hai lịch vẫn phải tắt: `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, `PL_VV_TRANS_SLV_TO_GLD_30M`.

| Bảng | Version đã thấy | Dòng | Việc đã xảy ra |
|---|---|---|---|
| `slv_pn_product_posts` | 8 | 36 | v6 là dữ liệu năm 58774. v7 đổi sang instant mili-giây thật. v8 ghi đè, json stats sạch, canary vẫn năm 58774. `bad_src_*` = 0. |
| `slv_pn_products` | 8, từ v0 = 7 | 41 | Đã ghi mốc `253402300799` cho giá trị vượt mốc. Trước ghi: bad 21/21. Post-check dừng vì đếm mốc 9999 là bad. `canary_after` chưa in. |
| `slv_pn_product_variants` | 7 | 212 | Chưa ghi. Bad created/updated 134/122. |
| `slv_pn_product_business_service_relation` | 7 | 41 | Chưa ghi. Bad 21/21. |
| `slv_pn_product_attributes` | 7 | 16 | Chưa ghi. Bad 9/9. Canary năm 58366. |
| `slv_pn_product_attribute_values` | 7 | 58 | Chưa ghi. Bad 35/35. Canary năm 58645. |
| `slv_pn_product_translations` | 7 | 94 | Chưa ghi. Bad 51/45. |
| `slv_pn_product_attribute_translations` | 7 | 40 | Chưa ghi. Bad 27/22. Canary năm 58664. |
| `slv_pn_product_variant_translations` | 7 | 450 | Chưa ghi. Bad 307/255. |

Chỉ hai cột `src_created_at` và `src_updated_at`. `validity_*` trên posts bad = 0. Audit `created_at` và `updated_at` không bad. `odd` = 0 trước khi kẹp, nghĩa là giá trị năm 58774 từng là mili-giây nguyên. Khoá watermark `wm_transform_partner_raw_data` được `finally` thả. Task mới vẫn phải kiểm tra `lock_exec_id` trước khi ghi.

Registry DEV: 18 dòng của chín bảng trên, `partner_raw_data` sang silver, hai cột nguồn, `convert_rule = EPOCH_AUTO_TS`. Rule đó định nghĩa: đúng 13 chữ số là mili-giây, tối đa 10 chữ số là giây, 11/12/từ 14 chữ số thành NULL và tính cast-null, token `0` thành NULL và không tính cast-null. Không đưa cả cột sang `EPOCH_MS_TS`. Không thêm rule này vào `EPOCH_FN`.

## Phạm vi đã chốt và việc để ngoài

Trong phạm vi: chín bảng ở bảng trên. Ngoài phạm vi: hotel, `validity_from`, `validity_to`, `product_post_translations`, `product_attribute_value_translations`.

`hotel_rate_plans.valid_to` có token `253402214400`, 135 dòng ở p3. Đó là đúng `9999-12-31 00:00:00 UTC`, không phải mili-giây. Không kẹp và không chia cho 1000.

Bronze có nhiều token 13 chữ số hơn snapshot silver hiện tại, vì bronze giữ lịch sử CDC. Trên chín cột silver lúc p3, ngoài NULL chỉ có độ dài 10 và 13.

## Việc không làm lại

- Không đặt `spark.sql.legacy.timeParserPolicy` sang `LEGACY` hoặc `CORRECTED`.
- Không `VACUUM` chín bảng. Version 6 của posts còn instant cũ nếu cần đối chiếu.
- Không `RESTORE` products chỉ vì post-check báo bad. Dữ liệu products đã là mốc 9999. `RESTORE` đưa file năm 58774 trở lại.
- Không bấm Run all `NB_CREATE_DDL`. Notebook đó gieo lại DDL.
- Không sửa `NB_SLV_PN_PRODUCT_SALE` hoặc `NB_LIB_TRANSFORM_SLV_GLD` để nuốt lỗi parse.
- Gold `NB_GLD_SRV_PRODUCT_OFFER` tự đặt policy `LEGACY`. Node offer SUCCESS không chứng minh silver đọc được dưới `EXCEPTION`.
- `spark.conf.get(key, None)` có thể ném `SQL_CONF_NOT_FOUND`. `DESCRIBE HISTORY` không `collect()` cả lịch sử.

## Evidence

- `evidence/results/p1_product_sale_datetime.txt`: policy `EXCEPTION`, ba bảng, đọc cột nghiệp vụ và min/max ném năm 58774.
- `evidence/results/p2_rewrite_path.txt`: đọc thẳng Parquet được, stats json có năm 5 chữ số, bad nằm trong 1e12 đến 9999999999999.
- `evidence/results/p3_other_digit_lengths.txt`: chín cột chỉ còn 10 và 13 chữ số. Hotel token `0` và `253402214400`.
- `evidence/results/pnepoch_plan.txt`: plan chín bảng, `registry_old=18`.
- `evidence/results/pnepoch_apply.txt`: posts v6 sang v7, dừng vì canary.
- `evidence/results/p4_posts_canary_stack.txt` và `p5_posts_error_text.txt`: session mới, `_stats`, chuỗi `58774-09-10 07:16:40.000000`.
- `evidence/results/pnepoch_apply_d4.txt`: posts v7 sang v8, dòng sạch, canary còn lỗi.
- `evidence/results/pnepoch_apply_d4b.txt`: posts SKIP, products ghi rồi post-check dừng.

Quyết định D-1 đến D-4 nằm trong `decision.md`. D-4 là lựa chọn của người dùng về mốc năm 9999. Lựa chọn đó không còn trong code git.
