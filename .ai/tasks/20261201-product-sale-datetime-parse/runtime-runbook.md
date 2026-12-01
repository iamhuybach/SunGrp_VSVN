# Runtime runbook

Task `20261201-product-sale-datetime-parse`. Môi trường Fabric DEV. Không chạy production.

## Phạm vi và môi trường

Sửa rule extract và giá trị năm 58774 trên `src_created_at`, `src_updated_at` của chín bảng silver product. Không đổi `timeParserPolicy`. Không đổi hotel, `validity_*`, `product_post_translations`.

Notebook: `NB_LIB_EXTRACT_RAWDATA`, cell `pnepochpy` trong `NB_CREATE_DDL`. Tham số `p_apply` mặc định `"false"`.

## Điều kiện tiên quyết

1. Tạm dừng lịch `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` và `PL_VV_TRANS_SLV_TO_GLD_30M`.
2. Deploy `NB_LIB_EXTRACT_RAWDATA` trước. Chưa chạy cell ghi, chưa sửa registry bằng tay.
3. Mở session mới. Policy phải là `EXCEPTION`. Cell tự dừng nếu không phải. Không đặt policy.

## Baseline trước khi chạy

Job `PL_VV_TRANS_SLV_TO_GLD_30M` đang PARTIAL_FAILED. `NB_SLV_PN_PRODUCT_SALE` ném `PARSE_DATETIME_BY_NEW_PARSER` trên năm 58774. p2 đo bad `src_created_at` / `src_updated_at`: products 21/21, product_posts 17/17, product_variants 134/122. Sáu bảng còn lại chưa đo trên silver. Lần `p_apply = "false"` là cửa đo của cả chín bảng.

## Các bước thực hiện

1. Trong session của lib đã deploy, chạy `assert_utc_format()`. Kết quả phải in PASS. Nếu không PASS: deploy lại lib cũ, không đụng registry, dừng và dán lỗi.
2. Chạy cell `pnepochpy` với `p_apply = "false"`. Kỳ vọng chín dòng JSON, không `issues`, và dòng `registry_old=18`. Posts, products, variants có số bad khớp p2 hoặc lệch vì extract đến sau. Không ghi bảng, không lấy khoá.
3. Chỉ sau khi chấp nhận chín dòng đó, đặt `p_apply = "true"` và chạy lại cell trong cùng điều kiện. Thứ tự ghi: registry, rồi posts, products, variants, rồi sáu bảng còn lại. Có `issues` ở bất kỳ bảng nào thì dừng. Không rút danh sách bảng.
4. Apply in `XONG`. Mỗi bảng `PLANNED` thành `REWRITTEN`, `canary_after` là `OK`.
5. Session mới, policy `EXCEPTION`. Chạy mục A của probe p1 cho ba bảng gốc: mỗi câu OK. Chạy mục C và D1 của p2: bad = 0. Chạy lại cell với `p_apply = "false"`: mỗi bảng `SKIP` hoặc `EMPTY`, canary `OK`.
6. Bật lại và chạy một lần `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`. Run SUCCESS. `cast_null_rows` = 0 trên chín bảng. Lặp bước 5. Nếu một bảng không có event mới, ghi rõ; bước 1 vẫn là bằng chứng của rule.
7. Chạy một lần `PL_VV_TRANS_SLV_TO_GLD_30M`. `slv_pn_product_sale` SUCCESS. `gld_srv_product_offer` được chạy và SUCCESS. Bằng chứng L1 là bước 5. Gold không chứng minh L1 vì `NB_GLD_SRV_PRODUCT_OFFER` đặt policy `LEGACY`.

Không VACUUM chín bảng trước khi chấp nhận runtime. Production là một lần duyệt riêng và cần plan riêng.

## Kiểm tra kết quả

- `assert_utc_format()` in PASS.
- Plan: chín JSON, `registry_old=18`, không issue.
- Apply: `XONG`, `canary_after` = `OK`.
- Session mới: p1 A OK, p2 C và D1 bad = 0, plan `SKIP` hoặc `EMPTY`.
- FL_00: `cast_null_rows` = 0, rồi các kiểm tra trên vẫn đúng.
- GLD_30M: sale SUCCESS, product offer SUCCESS.

Nếu dữ liệu đúng mà canary vẫn ném lỗi parse: giữ GLD_30M tắt. FL_00 được bật lại vì rule mới đúng. Không chạy overwrite lần nữa. Session mới, lấy stack Java của `SELECT COUNT(*) FROM (SELECT * FROM lh_vv_silver.dbo.slv_pn_product_posts LIMIT 1)`, mọi property bắt đầu bằng `delta.`, và tên thư mục trong `_delta_log`. Đem về architecture.

Nếu FL_00 ném `CastNullError`: không có MERGE, vị trí extract giữ nguyên. Không chuyển log sang `WARN`. Lấy độ dài token bị loại.

## Chạy lại để kiểm tra idempotency

Chạy apply lần hai với `p_apply = "true"`. Không thêm version bảng silver và không thêm version registry. Khoá watermark được trả lại. Bảng đã sạch ở trạng thái `SKIP` hoặc `EMPTY`.

## Kiểm tra log và watermark

`ctrl_log_table_run.cast_null_rows` = 0 trên chín bảng sau FL_00. `ctrl_mng_watermark` của `wm_transform_partner_raw_data` không còn `lock_exec_id` của lần chạy. Không dán giá trị nghiệp vụ. Chỉ dán count, version và khoảng số.

## Rollback và forward recovery

- Rule: đưa 18 dòng registry về `EPOCH_S_TS`. Giữ lib mới. Trả lib cũ trước sẽ làm registry lệch.
- Dữ liệu: `RESTORE TABLE ... TO VERSION AS OF v0` chỉ khi người dùng duyệt và chưa có commit extract sau commit sửa. Restore đưa lại file đang lỗi, nên giữ được dữ liệu nhưng chưa hết lỗi đọc.
- Cách ưu tiên: sửa cell và ghi lại từ `v0`.
- Không VACUUM chín bảng trước khi chấp nhận runtime.
- Nếu post-check dữ liệu fail: giữ cả hai lịch tắt và dùng mục này. Nếu chỉ còn lỗi thống kê: làm mục kiểm tra canary, không ghi đè lại.

## Kết quả người dùng ghi nhận

Task đã hủy. Code git về `HEAD`. Fabric không hoàn nguyên. Chi tiết `handoffs/cancel.md`.

Plan đạt. Apply dừng sau `product_posts`. Session mới vẫn parse `58774-09-10 07:16:40.000000`.

- `assert_utc_format`: chưa dán. Plan chạy được nên lib đã deploy.
- Plan (`registry_old`, issues, bad của ba bảng gốc): `registry_old=18`. Chín bảng `issues=[]`, `PLANNED`, `stats_files=1`, `stats_bad=1`, `odd=0`, khoá = số dòng. Posts 17/17 trên 36 dòng, products 21/21 trên 41, variants 134/122 trên 212. Khớp p2. Sáu bảng còn lại cũng chỉ bad ở hai cột nguồn. Canary trước khi ghi vẫn là lỗi parse năm 5 chữ số. Chi tiết `evidence/results/pnepoch_plan.txt`.
- Apply (`XONG`, status từng bảng, `canary_after`): posts version 8, dòng sạch, canary vẫn năm 58774. Products đã ghi; post-check cũ đếm mốc năm 9999 là bad. Bảy bảng sau products chưa ghi. Lần tiếp theo posts và products là `SKIP` nếu `bad_src_*` = 0, bảy bảng còn lại `REWRITTEN`. Chưa có kết quả lần này.
- Session mới (p1 A, p2 C, p2 D1, plan lần hai): p5 vẫn `COUNT_FAIL`. Chuỗi lỗi là `58774-09-10 07:16:40.000000`, đúng mốc p1 của `product_posts`. `_stats` có `_latest_v1` và `_raw_v1`. `_commits` không có file con. Extended stats inject đang bật. Stats trong json log thì sạch.
- FL_00 (`cast_null_rows`, bảng không có event mới):
- GLD_30M (sale, product offer):
- Apply lần hai (version bảng và registry có tăng không):
