# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-1 | Cột và đường đọc | D1 đọc được ba bảng. Cột sửa là `src_created_at` và `src_updated_at`. `validity_from` và `validity_to` không đổi. Giá trị bad nằm trong 1000000000000 đến 9999999999999. Stats của file đang sống chứa năm 5 chữ số. Audit `created_at` và `updated_at` không bad. Không đặt `timeParserPolicy`. | `evidence/results/p2_rewrite_path.txt` | 2026-12-01 |
| D-2 | Phạm vi bảng | Chín bảng: ba bảng gốc `products`, `product_posts`, `product_variants`, cộng sáu bảng `product_attribute_translations`, `product_attribute_values`, `product_attributes`, `product_business_service_relation`, `product_translations`, `product_variant_translations`. Mỗi bảng chỉ `src_created_at` và `src_updated_at`. Hotel và `valid_to` ở ngoài. | Câu trả lời người dùng `scope=wide` | 2026-12-01 |
| D-3 | Ngưỡng chữ số | Đúng 13 chữ số là mili-giây. Tối đa 10 chữ số là giây. 11, 12 và từ 14 chữ số thành NULL và tính cast-null. Token `0` thành NULL và không tính cast-null. | Câu trả lời người dùng `Cho khuyến nghị` | 2026-12-01 |
| D-4 | Mốc thời gian không parse được | Timestamp đang lưu mà parser mới không đọc, như `58774-09-10 07:16:40`, được ghi thành `9999-12-31 23:59:59 UTC` bằng `timestamp_seconds(253402300799)`. Đó là giây cuối của năm 9999. Event mới vẫn theo `EPOCH_AUTO_TS`. Dòng posts đã đổi sang instant mili-giây ở version 7 không bị kéo về mốc này. | Câu trả lời người dùng 2026-12-01 | 2026-12-01 |
| D-5 | Hủy task | Người dùng hủy task và coi là fail. Code git trở về `HEAD`. D-1 đến D-4 giữ làm sự thật đã đo cho task sau. Fabric DEV không được hoàn nguyên bởi lệnh git. Handoff: `handoffs/cancel.md`. | Câu trả lời người dùng 2026-12-01 | 2026-12-01 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Probe không đọc watermark.
- Token độ dài 1 trên hotel đã đo ở p3: chỉ là `0`. Không còn giả định số 1–9.

## Sai lệch so với kiến trúc

- `p2_rewrite_path.py` dùng `conf_or_unset` vì Spark 3.5 từ chối default `"<unset>"` cho `spark.sql.ansi.enabled`. Câu hỏi B–E không đổi.
- Cell `pnepochpy` không giữ `spark.conf.get(META_KEY, None)` và không `collect()` toàn bộ `DESCRIBE HISTORY`. Hai chỗ này là SPARK-001 và SPARK-002.
- Metadata cell `pnepochpy` lúc thêm bị gắn `language = sparksql` vì copy metadata của cell code đầu notebook. Đã đổi thành `python` trước khi chạy DEV. Nội dung Python không đổi.
- Kiến trúc dừng cả lô khi canary của bảng đầu còn lỗi. Apply D-4 ghi posts version 7 sang 8: dòng đã sạch, json stats sạch, canary vẫn `58774`. Bảng đó không còn giá trị để kẹp, nên cell bỏ qua bảng không còn dòng bad và ghi tiếp tám bảng còn giá trị sai. Không ghi posts lần thứ ba. Không xoá `_stats`.
- Đếm bad dùng `unix_seconds > 9999999999`. Mốc D-4 là `253402300799`, lớn hơn ngưỡng đó, nên products sau khi ghi bị tính bad và odd dù digest khớp khung đã kẹp. Đếm bad và odd chuyển sang `> CAP_SECONDS`. Không `RESTORE` products.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SPARK-001 | P1 | fixed | `spark.conf.get(META_KEY, None)` đổi thành `_previous_meta()`: config chưa đặt trả None, lỗi khác ném tiếp. `finally` vẫn `unset` khi giá trị cũ là None. | |
| SPARK-002 | P1 | fixed | Sau khi ghi chỉ `DESCRIBE HISTORY ... LIMIT {gap}`, với `gap = head - v0` và `1 <= gap <= 20`. Không `collect()` cả lịch sử. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-01: phạm vi `wide`. Ngưỡng giao cho khuyến nghị, ghi ở D-3.

## Lịch sử quyết định

- 2026-12-01 D-1 (trước probe): Không đổi notebook, không đổi `EPOCH_*`, không đặt `timeParserPolicy` cho đến khi probe chỉ cột và dạng token.
- 2026-12-01: Probe p2 bản kiến trúc dừng trước mục B. `spark.conf.get("spark.sql.ansi.enabled", "<unset>")` ném `IllegalArgumentException` vì default không phải boolean. `p2_rewrite_path.py` đọc config bằng `conf_or_unset`. Không đổi câu hỏi B–E.
- 2026-12-01 D-1: Kết quả `p1_product_sale_datetime`. `products` 10 chữ số 86760 dòng, 13 chữ số 2982, null 4598. `product_posts` 10 chữ số 4618, 13 chữ số 2533, null 31893. `product_variants` 10 chữ số 195019, 13 chữ số 133224, null 27830. `validity_from` null 39044, không có token số. `deleted_at` string không có năm 5 chữ số. Đọc cột nghiệp vụ và `MIN`/`MAX` timestamp vẫn ném `58774-09-09 16:50:00.000000` (products, variants) hoặc `58774-09-10 07:16:40.000000` (product_posts).
- 2026-12-01 D-1: p2. D1 đến D4 đều đọc được. `active_files` = `numFiles` = 1. Stats năm 5 chữ số chỉ ở `src_created_at` và `src_updated_at`. Bad unix_seconds nằm trong 1e12 đến 9999999999999, `odd` = 0, `deleted_n` = 0. Audit không bad. `validity_*` không có token. Mục E còn 13 chữ số ở bảy bảng product khác, và 133 token 12 chữ số ở `hotel_rate_plans.valid_to`. Dừng để người dùng chốt phạm vi trước vòng kiến trúc 2.
- 2026-12-01 D-2: Người dùng chọn `wide`.
- 2026-12-01 D-2: Sửa chữ "bảy bảng". Đúng là sáu bảng thêm và ba bảng gốc, tổng chín.
- 2026-12-01 D-3: Người dùng giao ngưỡng cho khuyến nghị. Chọn đúng 13 chữ số là mili-giây vì token 12 chữ số đã xuất hiện và chưa được đo là mili-giây. Trên các cột được sửa, dữ liệu chỉ có 10 và 13 chữ số.
- 2026-12-01: Tạm dừng implement. Người dùng muốn xem token không phải 10 hoặc 13 chữ số. p2 chỉ có độ dài, chưa có nội dung token. Probe `p3_other_digit_lengths.py`.
- 2026-12-01 p3: Chín bảng chỉ còn NULL ngoài 10 và 13 chữ số. Token `0` chỉ ở `hotel_rate_plans` và `hotel_room_types`. Token 12 chữ số duy nhất là `253402214400` trên `hotel_rate_plans.valid_to`, 135 dòng, tức 9999-12-31 00:00:00 UTC. Cột đó ở ngoài D-2. Implement được tiếp.
- 2026-12-01: Tài liệu L2 ghi 135 token của p3, không dùng 133 của p2, vì bronze đã tăng. Câu hỏi đơn vị `valid_to` vẫn mở.
- 2026-12-01: Plan `p_apply=false` đạt. `registry_old=18`, chín bảng `issues` rỗng, `odd` = 0, ba bảng gốc khớp p2. Canary trước ghi vẫn lỗi parse. Được ghi.
- 2026-12-01: Apply dừng sau `slv_pn_product_posts` version 7. `stats_bad_after=0`, kiểm tra dòng sau ghi đạt, `canary_after` vẫn lỗi parse. Tám bảng chưa ghi. Không ghi đè lại. Probe tiếp là `p4_posts_canary_stack.py` ở session mới.
- 2026-12-01 p4: Session mới vẫn `COUNT_FAIL` ở version 7. Python chỉ in `SparkUpgradeException()`. `_delta_log` có `_stats` và `_commits`. `delta.stats.extended.inject=true`. Chưa có nội dung JVM. Probe `p5_posts_error_text.py` in `str(exc)` và tên file trong hai thư mục đó.
- 2026-12-01 p5: Session mới parse đúng `58774-09-10 07:16:40.000000`. `_stats` có `_latest_v1` và `_raw_v1`. `_commits` không có file con. Extended stats inject đang bật. Stats trong json log thì sạch. Vòng kiến trúc đã hết 2 lượt và `exceptions.kind` chỉ nhận `model_override`, nên runner không mở vòng kiến trúc thứ ba.
- 2026-12-01 D-4: Người dùng chọn đưa datetime không parse được về mốc lớn nhất parser mới còn đọc: `9999-12-31 23:59:59 UTC`.
- 2026-12-01 apply D-4: `registry_old=0`. Posts version 7 sang 8, `bad_src_*` = 0, `stats_bad_after` = 0, `canary_after` vẫn `58774-09-`. Tám bảng chưa ghi, vẫn còn dòng bad. Chi tiết `evidence/results/pnepoch_apply_d4.txt`.
- 2026-12-01 apply tiếp: posts version 8 `SKIP`. Products được ghi rồi post-check báo `bad_src_*` và `odd_src_*`. Bảy bảng sau products chưa ghi. Chi tiết `evidence/results/pnepoch_apply_d4b.txt`.
- 2026-12-01 D-5: Người dùng hủy task. `git checkout` trả notebook, test và docs về `HEAD`. Không `RESTORE`, không `VACUUM`, không đồng bộ lib cũ lên DEV.
