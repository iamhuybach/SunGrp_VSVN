# Hướng dẫn kiểm chứng runtime

Trạng thái: `CHỜ CHẠY`.

## Phạm vi và môi trường

- Task: `20261201-pn-product-datetime-stats`. Review vòng 3: `PASS` (`reviews/round-3.md`).
- Môi trường: **chỉ Fabric DEV**. Người dùng chạy mọi bước. Agent không chạy Fabric và không push git.
- Workspace ghi trong JSON của FL_00: `68c81db2-fa14-4fee-91f3-a9f31b1ca2c8`.
- Cột được sửa: `src_created_at`, `src_updated_at` của chín bảng `lh_vv_silver.dbo` dưới đây.

| Thứ tự apply | Bảng | Head mong đợi trước repair | Version nguồn | Head sau repair (một lần rebuild) |
|---|---|---|---|---|
| 1 | `slv_pn_product_posts` | 8 | 8 | 9 |
| 2 | `slv_pn_products` | 8 | 7 | 9 |
| 3 | `slv_pn_product_variants` | 7 | 7 | 8 |
| 4 | `slv_pn_product_business_service_relation` | 7 | 7 | 8 |
| 5 (pilot, chạy trước ở bước 5) | `slv_pn_product_attributes` | 7 | 7 | 8 |
| 6 | `slv_pn_product_attribute_values` | 7 | 7 | 8 |
| 7 | `slv_pn_product_translations` | 7 | 7 | 8 |
| 8 | `slv_pn_product_attribute_translations` | 7 | 7 | 8 |
| 9 | `slv_pn_product_variant_translations` | 7 | 7 | 8 |

Quyết định D-5: U1 khôi phục products từ v7; U2 duyệt CRTAS trên chín bảng; U3 chuyển git sang `EPOCH_AUTO_TS`.

**Điều cấm trong toàn bộ runbook**

- Không đặt `spark.sql.legacy.timeParserPolicy`.
- Không VACUUM, không DROP, không xoá `_stats`, không tắt `delta.stats.extended.inject`. Không `RESTORE` theo mặc định.
- Không chạy `NB_CREATE_DDL` và không chạy cell seed registry trên DEV.
- Không sửa `NB_SLV_PN_PRODUCT_SALE`, `NB_LIB_TRANSFORM_SLV_GLD`, `NB_GLD_SRV_PRODUCT_OFFER` hoặc pipeline.
- Không mở hai phiên apply. Apply không reentrant.

**Quy ước lưu kết quả.** Mọi file nằm trong `.ai/tasks/20261201-pn-product-datetime-stats/evidence/results/`. Chép nguyên văn output của cell, kể cả khi FAIL. Không chép giá trị dòng, tên, giá hoặc dữ liệu cá nhân. Mẫu kết quả tối đa 50 dòng.

| Bước | File | Dòng đạt |
|---|---|---|
| 3 | `e7_rule_agreement.txt` | `E7_PASS` |
| 4 | `pn_ts_plan.txt` | Chín dòng `status=PLANNED`, dòng cuối `PN_TS_DONE` |
| 5 | `pn_ts_apply_pilot.txt` | `status=REBUILT` cho pilot, dòng cuối `PN_TS_DONE` |
| 5 | `e6_pilot.txt` | `E6_PASS` |
| 6 | `pn_ts_apply_all.txt` | Tám `REBUILT`, pilot `DONE`, dòng cuối `PN_TS_DONE` |
| 7 | `e6_after_repair.txt` | `E6_PASS` |
| 8 | `pn_ts_apply_rerun.txt` | Chín `DONE`, dòng cuối `PN_TS_DONE` |
| 9 | `e6_after_extract.txt` | `E6_PASS` |

## Điều kiện tiên quyết

**Bước 1. Schedule và git.** Làm đúng thứ tự:

1. Xác nhận schedule của `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` và `PL_VV_TRANS_SLV_TO_GLD_30M` đang **tắt**. Giữ tắt đến bước 11.
2. Xác nhận không có run extract, run `NB_00_ORCHES_SLV_TO_GLD` hoặc phiên repair nào đang chạy. Các luồng khác có dòng `wm_flow__%` (`PL_VV_TRANS_SLV_TO_GLD_30P`, `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_1H`) cũng không được chạy trong lúc apply: repair dừng khi bất kỳ khoá luồng nào khác NULL. Trạng thái schedule ba luồng này: `<CẦN NGƯỜI DÙNG CUNG CẤP: bật hay tắt>`. Nếu đang bật, chọn khung giờ chúng không chạy; không xoá khoá của chúng.
3. Người dùng tự commit và push git. Ghi commit: `<CẦN NGƯỜI DÙNG CUNG CẤP: SHA commit mới>`.
4. **Không** Fabric git sync từ HEAD cũ `09babe3`. Lib ở commit đó chưa có `EPOCH_AUTO_TS`, trong khi registry DEV đã dùng rule này; extract sẽ ném `ConfigError`.
5. Xác nhận notebook id `2baecfc9-a8a3-4905-965f-f16eb6244fee` mà activity `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV_BK` gọi là notebook extract partner đang dùng, có `%run NB_LIB_EXTRACT_RAWDATA` trỏ tới lib sẽ deploy ở bước 2: `<CẦN NGƯỜI DÙNG CUNG CẤP: xác nhận đúng hoặc sai>`. Nếu sai thì dừng.

Điều kiện phiên: dùng phiên Spark chuẩn, không gắn vào phiên high concurrency dùng chung. "Phiên mới" nghĩa là dừng phiên cũ rồi mở notebook khác hoặc khởi động lại phiên. Không chạy `NB_GLD_SRV_PRODUCT_OFFER` trong bất kỳ phiên repair hoặc e6 nào, vì notebook đó đặt policy `LEGACY`.

## Baseline trước khi chạy

Chạy trong notebook tạm, gắn `lh_vv_silver`, chỉ đọc. Ghi kết quả vào bảng ở section cuối. Không SELECT dữ liệu chín bảng ở bước này.

B1. Khoá và watermark:

```sql
SELECT watermark_id, status, lock_exec_id, lock_at, last_src_version, last_success_at, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id = 'wm_transform_partner_raw_data' OR watermark_id LIKE 'wm_flow__%'
ORDER BY watermark_id
LIMIT 50;
```

Kỳ vọng: mọi `lock_exec_id` là NULL. Tại e3, dòng partner là `SUCCESS`, `last_src_version = 29318`, `last_success_at = 2026-11-19 09:28:57`. Nếu khác, dừng và tìm hiểu ai đã chạy.

B2. Registry:

```sql
SELECT trg_tbl, trg_column, convert_rule
FROM lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
WHERE convert_rule = 'EPOCH_AUTO_TS' AND is_active = true
ORDER BY trg_tbl, trg_column
LIMIT 50;
```

Kỳ vọng: 18 dòng, đúng chín bảng nhân hai cột.

B3. Head và tag commit. Dùng lại ô này ở bước 8 (cùng nội dung):

```python
TABLES = [
    "slv_pn_product_posts", "slv_pn_products", "slv_pn_product_variants",
    "slv_pn_product_business_service_relation", "slv_pn_product_attributes",
    "slv_pn_product_attribute_values", "slv_pn_product_translations",
    "slv_pn_product_attribute_translations", "slv_pn_product_variant_translations",
]
for t in TABLES:
    r = spark.sql(f"DESCRIBE HISTORY lh_vv_silver.dbo.{t} LIMIT 1").first()
    print(t, r["version"], r["operation"], r["userMetadata"], r["timestamp"])
```

Kỳ vọng: posts và products ở version 8, bảy bảng còn lại ở version 7. Khác thì dừng và báo Architect.

## Các bước thực hiện

### Bước 2. Deploy

Deploy từ commit mới, chỉ hai notebook:

1. `NB_LIB_EXTRACT_RAWDATA`
2. `NB_SETUP_PN_PRODUCT_TS`

Không chạy `NB_CREATE_DDL`, không chạy cell seed. Nếu dùng Fabric git sync, SHA đích phải là commit mới ở bước 1. Không kéo HEAD `09babe3`.

### Bước 3. Probe e7 (điểm dừng)

1. Mở notebook tạm, phiên mới, gắn `lh_vv_silver`.
2. Cell 1, chạy riêng: `%run NB_LIB_EXTRACT_RAWDATA`
3. Cell 2: dán nguyên `evidence/probes/e7_rule_agreement.py` rồi chạy.
4. Lưu output vào `evidence/results/e7_rule_agreement.txt`.

Đạt: `AUTO_SQL_EQUALS_LOCAL_TEST True`, `EPOCH_FN keys ['EPOCH_MS_TS', 'EPOCH_S_TS', 'EPOCH_US_TS']`, `REGISTRY_COUNTS` gồm `EPOCH_AUTO_TS` 18, `EPOCH_MS_TS` 11, `EPOCH_S_TS` 22, `AUTO_ROWS 18`, dòng cuối `E7_PASS`.

Nếu không có `E7_PASS`, kể cả khi cell ném lỗi: **dừng**, không sửa registry.

### Bước 4. Plan chín bảng (điểm dừng)

1. Mở `NB_SETUP_PN_PRODUCT_TS`, phiên mới. Cell tham số:

```python
p_apply = "false"
p_tables = ""
```

2. Chạy cell tham số rồi cell code. Lưu output vào `evidence/results/pn_ts_plan.txt`.

Đạt, kiểm tra đủ:

- Dòng đầu có `apply=False tables=9 policy=EXCEPTION`.
- `flow_locks_held=[]`.
- Chín dòng `status=PLANNED`, `head` bằng `exp_head`, `src_odd=0`, đúng `src_v` theo bảng ở đầu file.
- Dòng cuối `PN_TS_DONE` với `"apply": false`.

Lưu ý: chế độ plan vẫn in `PN_TS_DONE` khi có bảng `BLOCKED`. Phải đọc từng `status`. `pre_canary=FAIL ...` là thông tin, có thể xuất hiện trên bảng đang hỏng hoặc products, không phải lý do dừng. Plan không khoá và không ghi.

Có bất kỳ `BLOCKED` nào, gồm cả thiếu file products v7: **dừng và trả về Architect**. Có `PLANNED_RETRY` hoặc `DONE` ở lần plan đầu: cũng dừng, vì đã có lần ghi ngoài kế hoạch.

**Hạn chót:** hoàn tất bước 5 đến 8 trước extract ở bước 9. Checkpoint ở version 10 có thể kéo theo việc dọn log JSON cũ; khi đó repair không còn dựng lại được version nguồn.

### Bước 5. Pilot (điểm dừng)

1. Trước khi ghi, chạy lại B1: mọi `lock_exec_id` phải NULL.
2. `NB_SETUP_PN_PRODUCT_TS`, phiên mới:

```python
p_apply = "true"
p_tables = "slv_pn_product_attributes"
```

3. Ghi lại `exec_id` ở dòng đầu ngay khi nó xuất hiện; cần khi phải nhả khoá. Lưu output vào `evidence/results/pn_ts_apply_pilot.txt`.

Đạt: `table=slv_pn_product_attributes status=REBUILT v_before=7 source_v=7 after_v=8 rows=16`, `post_canary=OK`, `lock_released_by_me=True owner_now=None`, dòng cuối `PN_TS_DONE`. Số 16 dòng là số pilot trong kiến trúc; nó cũng phải bằng `src_rows` ở bước 4.

4. Dừng phiên repair. Mở notebook tạm **phiên mới**, gắn `lh_vv_silver`, dán `evidence/probes/e6_canary_nine_tables.py`, chỉ đổi dòng:

```python
NAMES = ["slv_pn_product_attributes"]
```

5. Lưu output vào `evidence/results/e6_pilot.txt`.

Đạt: `policy=EXCEPTION`, `canary=OK`, `over_limit=0`, `sidecar_clean=True`, `sidecar_dv` ít nhất là 8, dòng cuối `E6_PASS`. Nếu `E6_FAIL`: **dừng mọi bảng**, chạy e4, trả về Architect.

### Bước 6. Apply chín bảng

1. Xác nhận phiên pilot đã dừng và không có phiên apply khác. Chạy lại B1: mọi khoá NULL.
2. `NB_SETUP_PN_PRODUCT_TS`, phiên mới:

```python
p_apply = "true"
p_tables = ""
```

3. Ghi lại `exec_id`. Lưu output vào `evidence/results/pn_ts_apply_all.txt`.

Đạt:

- Thứ tự xử lý: posts, products, rồi các bảng còn lại. `slv_pn_product_attributes` là `DONE`, không ghi lại.
- Tám dòng `status=REBUILT`: posts `v_before=8 source_v=8 after_v=9`; products `v_before=8 source_v=7 after_v=9`; sáu bảng khác `v_before=7 source_v=7 after_v=8`.
- Mọi dòng `REBUILT` có `post_canary=OK`.
- `lock_released_by_me=True owner_now=None`, dòng cuối `PN_TS_DONE`.

Cell ném lỗi hoặc không có `PN_TS_DONE`: dừng, đi tới bảng ở section Rollback. Không bấm chạy lại trước khi xác định loại lỗi.

### Bước 7. e6 trên chín bảng (điểm dừng)

1. Phiên mới. Không chạy `NB_GLD_SRV_PRODUCT_OFFER` trong phiên này.
2. Chạy e6 với `NAMES = []`.
3. Lưu output vào `evidence/results/e6_after_repair.txt`.

Đạt: chín dòng `canary=OK`, `over_limit=0`, `sidecar_clean=True`; `sidecar_dv` ít nhất là 9 với posts và products, ít nhất là 8 với bảy bảng còn lại; dòng cuối `E6_PASS`. Thiếu `E6_PASS`: dừng, chạy e4, trả về Architect.

### Bước 8. Apply lần hai

Thực hiện theo section `Chạy lại để kiểm tra idempotency` **ngay tại đây, trước bước 9**.

### Bước 9. Một lần extract FL_00 (điểm dừng)

Chỉ làm sau khi bước 5 đến 8 đều đạt. Giữ hai schedule tắt.

1. Chạy B1, ghi `last_src_version` trước run.
2. Chạy tay **một lần** `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` với:

| Tham số pipeline | Giá trị |
|---|---|
| `p_pipeline_code` | `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` (mặc định) |
| `nb_extract_3p_id` | `<CẦN NGƯỜI DÙNG CUNG CẤP: id notebook extract 3P trên DEV>` |
| `nb_extract_cms_id` | `<CẦN NGƯỜI DÙNG CUNG CẤP: id notebook extract CMS trên DEV>` |
| `nb_extract_enr_id` | `<CẦN NGƯỜI DÙNG CUNG CẤP: id notebook extract enrichment trên DEV>` |
| `workspace_id` | `<CẦN NGƯỜI DÙNG CUNG CẤP: workspace id gán cho tham số pipeline>` |

Pipeline này chạy cả bốn nguồn, không chỉ partner. Activity partner đã gán cố định trong JSON, không sửa: `table_filter=""`, `full_reload=false`, `dry_run=false`, `allow_full_scan=false`, `cast_null_policy="FAIL"`, `max_parallel=12`, `max_retries=1`, `stop_on_failure=false`, `running_timeout_minutes=60`.

3. Ghi pipeline run id, kết quả activity `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV_BK` và kết quả L1 ở section log.
4. Nếu precheck partner bỏ qua notebook (`v_msg_skip` có `NO_NEW_COMMITS`), hoặc log là `NO_DATA`, ghi rõ **`NO_DATA`** kèm trường hợp nào. Không ép chạy để tạo dữ liệu. Hành vi MERGE trên bảng vừa dựng lại khi đó được theo dõi ở ba run đầu của bước 11.
5. Chạy e6 trong phiên mới với `NAMES = []`, kể cả khi `NO_DATA`. Lưu vào `evidence/results/e6_after_extract.txt`. Phải có `E6_PASS`.

Partner FAILED hoặc e6 không đạt: dừng, không chạy bước 10. Nếu nguồn khác FAILED (`Fail_Extract_Waves`), ghi lại và báo người phụ trách trước khi tiếp tục; kết quả partner lấy từ log của nó, không từ trạng thái chung của pipeline.

### Bước 10. Một lần 30M (runtime gate, dừng)

1. Chạy B1: mọi khoá NULL.
2. Chạy tay **một lần** `PL_VV_TRANS_SLV_TO_GLD_30M` với:

| Tham số pipeline | Giá trị |
|---|---|
| `nb_orches_id` | `<CẦN NGƯỜI DÙNG CUNG CẤP: id notebook NB_00_ORCHES_SLV_TO_GLD trên DEV>` |
| `workspace_id` | `<CẦN NGƯỜI DÙNG CUNG CẤP: workspace id gán cho tham số pipeline>` |
| `p_force_run` | `false` (mặc định) |
| `p_max_idle_min` | `0` (mặc định) |

Activity `NB_00_ORCHES_SLV_TO_GLD_30M` đã gán cố định: `p_mode=RUN`, `p_max_parallel=3`, `p_node_timeout_min=20`, `p_dag_timeout_min=45`, `p_lock_timeout_min=90`, `p_force_nodes=""`, `p_history_limit=1000`, `p_non_data_ops=""`.

3. Ghi pipeline run id, chạy L3 và L4.

Đạt: node `NB_SLV_PN_PRODUCT_SALE` (bảng `slv_pn_product_sale`) là **`SUCCESS`** trong run này. Offer SUCCESS **không** phải bằng chứng. `NO_DATA`, `SKIPPED` hoặc `NOT_RUN` của node sale cũng không đạt.

Nếu pipeline SKIP với `reason=NO_DATA` (cổng precheck, notebook không chạy): chưa có bằng chứng. Dừng và báo lại; chỉ chạy thêm với `p_force_run = true` khi người dùng quyết định.

**Dừng ở runtime gate.** Gửi toàn bộ kết quả để người dùng nghiệm thu.

### Bước 11. Bật lại schedule, chỉ sau nghiệm thu

Thứ tự khôi phục đã hoàn tất trước bước này: lib git có `EPOCH_AUTO_TS`, registry DEV đủ 18 dòng, e7 đạt, chín bảng đạt e6, sale SUCCESS.

1. Người dùng ghi quyết định nghiệm thu ở section cuối.
2. Bật schedule `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`.
3. Sau đó bật schedule `PL_VV_TRANS_SLV_TO_GLD_30M`.
4. Sau mỗi run trong **ba run theo lịch đầu tiên**, chạy `evidence/probes/e4_nine_tables_sidecar.py` trong notebook tạm. Kỳ vọng `E4_DONE`, và sidecar có `deltaVersion` lớn nhất của từng bảng không có năm 5 chữ số ở hai cột. Ghi kết quả vào section cuối; không ghi đè file `e4_nine_tables_sidecar.txt` cũ.
5. Thấy năm 5 chữ số hoặc `NO_SIDECAR`: tắt cả hai schedule và trả về Architect.

Không VACUUM chín bảng trước nghiệm thu.

## Kiểm tra kết quả

| Tiêu chí | Bằng chứng | Đạt khi |
|---|---|---|
| AC1: đọc được dưới `EXCEPTION` | `e6_after_repair.txt`, `e6_after_extract.txt`, phiên mới, chưa từng chạy offer | Cả hai kết thúc bằng `E6_PASS` |
| AC2: sale chạy được | Pipeline run id bước 10, L4 | `slv_pn_product_sale` là `SUCCESS`; git diff không có sửa đổi ở notebook sale và transform lib |
| AC3: git và DEV cùng rule | `e7_rule_agreement.txt` | `E7_PASS`; thứ tự khôi phục hoàn tất trước bước 11 |
| AC4: xử lý posts và products có chủ đích | `pn_ts_apply_all.txt`, `pn_ts_apply_rerun.txt` | posts nguồn 8 và products nguồn 7 đều `REBUILT`; rerun chín `DONE`, không commit mới |

Kiểm tra git ở máy local (chỉ đọc), không có output nào là đạt:

```
git diff 09babe3 HEAD --name-only -- notebooks/NB_SLV_PN_PRODUCT_SALE.ipynb notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb notebooks/NB_GLD_SRV_PRODUCT_OFFER.ipynb pipelines
```

Repair tự kiểm tra trong cell sau mỗi bảng: đúng một commit có tag `PN_TS_REBUILD:<exec_id>:<table>`, `exceptAll` hai chiều rỗng, khoá `id` duy nhất, không còn giá trị vượt ngưỡng, schema và property không đổi, sidecar sạch, canary đọc được. Cell dừng ở lỗi đầu tiên.

## Chạy lại để kiểm tra idempotency

Đây là **bước 8**, chạy sau bước 7 và trước bước 9.

1. Chạy ô B3, ghi chín version và `userMetadata`.
2. Xác nhận không có phiên apply nào đang chạy, chạy B1: mọi khoá NULL.
3. `NB_SETUP_PN_PRODUCT_TS`, phiên mới:

```python
p_apply = "true"
p_tables = ""
```

4. Lưu output vào `evidence/results/pn_ts_apply_rerun.txt`.
5. Chạy lại ô B3 và so với lần đầu.

Đạt: chín bảng `DONE`, không có dòng `REBUILT`, `lock_released_by_me=True owner_now=None`, dòng cuối `PN_TS_DONE`; kết quả B3 hai lần **giống hệt nhau**, posts và products ở 9, bảy bảng còn lại ở 8 (nếu đã có retry hợp lệ thì so với version ghi ở bước 7).

Có `REBUILT` hoặc version tăng: dừng, trả về Architect, không chạy bước 9.

Sau lượt này đặt cell tham số về `p_apply = "false"`, `p_tables = ""`. Không chạy lại apply sau bước 9 để "kiểm tra": commit MERGE của extract không có tag repair, nên bảng có commit mới sẽ là `BLOCKED` theo thiết kế.

## Kiểm tra log và watermark

Repair không ghi `ctrl_log_run` hoặc `ctrl_log_table_run`. Dấu vết của nó là output cell và tag commit. Các truy vấn dưới đây chỉ đọc.

L1. Run extract partner (bước 9). `run_id` được truyền rỗng nên tìm theo nguồn và thời gian, không theo pipeline run id:

```sql
SELECT exec_id, run_id, pl_name, nb_name, run_mode, read_mode, status, src_version_from, src_version_to,
       read_rows, rejected_rows, tbl_success_count, tbl_failed_count, tbl_no_data_count, started_at, ended_at, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE pl_name = 'PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00' AND src_tbl = 'partner_raw_data'
ORDER BY started_at DESC
LIMIT 5;
```

L2. Chín bảng trong run extract. Thay bằng `exec_id` ở L1:

```sql
SELECT trg_tbl, status, attempt_no, input_rows, inserted_rows, updated_rows, cast_null_rows, rejected_rows, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '<CẦN NGƯỜI DÙNG CUNG CẤP: exec_id từ L1>'
  AND trg_tbl IN ('slv_pn_product_posts', 'slv_pn_products', 'slv_pn_product_variants',
                  'slv_pn_product_business_service_relation', 'slv_pn_product_attributes',
                  'slv_pn_product_attribute_values', 'slv_pn_product_translations',
                  'slv_pn_product_attribute_translations', 'slv_pn_product_variant_translations')
ORDER BY trg_tbl
LIMIT 50;
```

Kỳ vọng: `SUCCESS` hoặc `NO_DATA`, không có `FAILED`. Không có dòng L1 mới và precheck báo `NO_NEW_COMMITS` là trường hợp `NO_DATA` ở bước 9. Không được lấy dòng run cũ làm kết quả: đối chiếu `started_at` với thời điểm chạy pipeline.

L3. Run 30M (bước 10):

```sql
SELECT exec_id, run_id, run_mode, status, tbl_total_count, tbl_success_count, tbl_failed_count,
       tbl_no_data_count, started_at, ended_at, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M'
  AND run_id = '<CẦN NGƯỜI DÙNG CUNG CẤP: pipeline run id bước 10>'
LIMIT 5;
```

L4. Node trong run 30M:

```sql
SELECT trg_tbl, status, entity_rows, inserted_rows, updated_rows, deactivated_rows, trg_version, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M'
  AND run_id = '<CẦN NGƯỜI DÙNG CUNG CẤP: pipeline run id bước 10>'
ORDER BY trg_tbl
LIMIT 50;
```

Kỳ vọng: `slv_pn_product_sale` là `SUCCESS`, `error_message` không có `PARSE_DATETIME_BY_NEW_PARSER`.

L5. Watermark: chạy lại B1 theo bảng sau.

| Thời điểm | Dòng `wm_transform_partner_raw_data` | Dòng `wm_flow__%` |
|---|---|---|
| Sau bước 4 (plan) | Không đổi | Không đổi |
| Sau bước 5, 6, 8 | Chỉ `updated_at` đổi; `lock_exec_id` và `lock_at` NULL; `last_src_version`, `last_success_at`, `status` không đổi | Không đổi bởi repair |
| Sau bước 9, extract SUCCESS hoặc NO_DATA có chạy notebook | `last_src_version` không lùi, khoá NULL | Không đổi bởi extract |
| Sau bước 9, precheck SKIP | Không đổi | Không đổi bởi extract |
| Sau bước 9, extract FAILED | `last_src_version` giữ nguyên | Không đổi bởi extract |
| Sau bước 10 | Không đổi bởi 30M | Khoá của `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M` là NULL, `status` theo run |

L6. Cạnh của node sale sau bước 10:

```sql
SELECT watermark_id, status, last_src_version, watermark_value, updated_at, error_message
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE trg_tbl = 'slv_pn_product_sale'
ORDER BY watermark_id
LIMIT 50;
```

Kỳ vọng: cạnh không `FAILED`. CRTAS làm cạnh bẩn với lý do `DATA_CHANGED` hoặc `TABLE_RECREATED`; cả hai đều bình thường.

## Rollback và forward recovery

Mặc định là forward recovery: chạy lại repair với nguồn đã ghim, **chỉ ở những dòng bảng dưới cho phép**. Giữ hai schedule tắt trong mọi trường hợp.

| Tình huống | Dấu hiệu | Trạng thái để lại | Hành động |
|---|---|---|---|
| Cổng plan không đạt | `status=BLOCKED`, registry không đúng, policy sai, có khoá luồng | Không ghi gì | Sửa nguyên nhân phiên hoặc chờ luồng kết thúc; `BLOCKED` thì trả về Architect |
| CRTAS ném lỗi trước commit | Cell lỗi ở `CREATE OR REPLACE`, B3 không đổi | Bảng không đổi | Kiểm tra khoá đã nhả, chạy lại cùng tham số; bảng là `PLANNED` |
| Phiên chết sau commit, trước kiểm tra | B3 có commit tag của bảng | Bảng đã dựng lại, chưa kiểm tra | Xử lý khoá nếu còn giữ, chạy lại; bảng là `DONE` hoặc `PLANNED_RETRY` |
| Post-check nội dung không đạt | `nội dung sau ghi khác nội dung mong đợi`, `khoá id không duy nhất sau ghi`, `còn giá trị vượt ngưỡng sau ghi`, `schema hoặc property đổi sau ghi`, `commit sau ghi không đúng` | Một bảng nghi vấn, bảng sau chưa ghi | Dừng. Không chạy lại, không bật schedule, trả về Architect |
| Nội dung đạt, canary hoặc sidecar không đạt | `canary sau ghi: FAIL ...`, `sidecar chưa sạch ...`, hoặc `E6_FAIL` | Dữ liệu đúng, bảng không đọc được | Dừng mọi bảng, chạy e4, trả về Architect. Không lặp CRTAS |
| Khoá còn giữ sau khi phiên bị kill | B1 có `lock_exec_id` bằng `exec_id` đã in | Khoá còn | Theo mục "Nhả khoá" dưới đây |
| Khoá do exec khác giữ | `không nhận được khoá, chủ hiện tại: ...` | Không ghi gì | Chờ chủ khoá kết thúc, không cướp khoá kể cả khi quá hạn |
| Commit lạ trên bảng chờ | `BLOCKED`, `có commit lạ trên version mong đợi`, hoặc `head đổi giữa lúc lập kế hoạch và ghi` | Bảng chưa bị repair ghi ở lượt này | Trả về Architect |
| Extract lỗi `CastNullError` | L1, L2 `FAILED`, `cast_null` | Trước MERGE, watermark giữ nguyên | Có token 11, 12 hoặc từ 14 chữ số. Điều tra; không đổi sang `WARN` khi chưa có quyết định |
| Extract lỗi rule không hỗ trợ | `ConfigError` nêu `EPOCH_AUTO_TS` | Không MERGE gì | Deploy sai lib. Deploy lại lib từ commit git mới, chạy lại e7. Không sửa registry |

**Chạy e4 khi canary hỏng.** Dán `evidence/probes/e4_nine_tables_sidecar.py` vào notebook tạm, phiên mới. Nó chỉ đọc log, không SELECT bảng silver. Gửi output tới `E4_DONE` cho Architect, kèm output của lần chạy lỗi.

**Nhả khoá.** Chỉ sau khi xác nhận trên Fabric Monitor rằng không có phiên repair hoặc run extract nào đang chạy, và B1 cho thấy `lock_exec_id` đúng bằng `exec_id` đã in:

```sql
UPDATE lh_vv_ctrl.dbo.ctrl_mng_watermark
SET lock_exec_id = NULL, lock_at = NULL
WHERE watermark_id = 'wm_transform_partner_raw_data'
  AND lock_exec_id = '<exec printed>';
```

Thay `<exec printed>` bằng `exec_id` ở dòng đầu output: `<CẦN NGƯỜI DÙNG CUNG CẤP: exec_id của phiên bị kill>`. Không bỏ điều kiện `lock_exec_id`. Không dùng lệnh này cho dòng `wm_flow__%`. Chạy lại B1 để xác nhận.

**Rollback lib hoặc registry.** Chỉ khi có quyết định của người dùng, hai schedule tắt. Thứ tự bắt buộc: registry trước, lib sau. `EPOCH_S_TS` làm năm 58774 quay lại ở event 13 chữ số kế tiếp.

1. Registry về `EPOCH_S_TS`, có điều kiện giá trị hiện tại. Chạy lại B2 trước; phải là 18 dòng.

```sql
UPDATE lh_vv_ctrl.dbo.ctrl_cfg_schema_registry
SET convert_rule = 'EPOCH_S_TS'
WHERE src_tbl = 'partner_raw_data'
  AND trg_schema = 'lh_vv_silver.dbo'
  AND trg_column IN ('src_created_at', 'src_updated_at')
  AND trg_tbl IN ('slv_pn_product_posts', 'slv_pn_products', 'slv_pn_product_variants',
                  'slv_pn_product_business_service_relation', 'slv_pn_product_attributes',
                  'slv_pn_product_attribute_values', 'slv_pn_product_translations',
                  'slv_pn_product_attribute_translations', 'slv_pn_product_variant_translations')
  AND is_active = true
  AND convert_rule = 'EPOCH_AUTO_TS';
```

2. Số dòng cập nhật phải là 18, B2 sau đó trả 0 dòng. Khác thì dừng, chưa đổi lib.
3. Chỉ sau đó deploy lib cũ: `<CẦN NGƯỜI DÙNG CUNG CẤP: SHA của lib được duyệt để quay về>`.
4. Không bật schedule trong trạng thái này.

**Rollback bảng.** `RESTORE` **không** phải mặc định, vì nó đưa bảng về trạng thái không đọc được (posts và bảy bảng) hoặc về mốc 9999 (products). Chỉ được xét khi post-check **nội dung** không đạt, chỉ cho đúng một bảng đó, chỉ về đúng `v_before` và chỉ sau khi Architect xác nhận. Khi cell lỗi ở post-check, dòng `REBUILT` không được in; lấy `v_before` từ `head` ở dòng plan của lượt đó. Runbook này không cung cấp câu lệnh `RESTORE`. Sau `RESTORE`, commit mới không có tag nên repair sẽ báo `BLOCKED`; bước tiếp theo do Architect quyết định.

**Khi file nguồn đã ghim bị mất.** Nguồn còn lại là bronze CDC qua extract `full_reload`. Việc này ghi lại mọi cột và cần thiết kế riêng; không tự chạy.

## Kết quả người dùng ghi nhận

| Bước | Thời điểm | Kết quả (PASS / FAIL / NO_DATA) | Exec id hoặc run id | File hoặc ghi chú |
|---|---|---|---|---|
| 1. Schedule tắt, commit và push, xác nhận binding | | | SHA: | |
| Baseline B1, B2, B3 | | | | |
| 2. Deploy lib và notebook repair | | | | |
| 3. e7 | | | | `e7_rule_agreement.txt` |
| 4. Plan | | | exec_id: | `pn_ts_plan.txt` |
| 5. Apply pilot | | | exec_id: | `pn_ts_apply_pilot.txt` |
| 5. e6 pilot | | | | `e6_pilot.txt` |
| 6. Apply chín bảng | | | exec_id: | `pn_ts_apply_all.txt` |
| 7. e6 chín bảng | | | | `e6_after_repair.txt` |
| 8. Apply lần hai | | | exec_id: | `pn_ts_apply_rerun.txt` |
| 9. FL_00 chạy tay | | | pipeline run id: ; exec_id partner: | |
| 9. e6 sau extract | | | | `e6_after_extract.txt` |
| 10. 30M chạy tay, node sale | | | pipeline run id: | Trạng thái `slv_pn_product_sale`: |
| L1 đến L6 | | | | |
| Nghiệm thu của người dùng | | | | |
| 11. Bật FL_00 | | | | |
| 11. Bật 30M | | | | |
| 11. e4 sau run theo lịch 1 | | | | |
| 11. e4 sau run theo lịch 2 | | | | |
| 11. e4 sau run theo lịch 3 | | | | |

Kết luận runtime gate: `<CẦN NGƯỜI DÙNG CUNG CẤP: PASS hoặc FAIL, ngày giờ, sự cố nếu có>`
