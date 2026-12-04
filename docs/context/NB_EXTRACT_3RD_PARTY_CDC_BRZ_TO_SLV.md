# NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV — Extract tài liệu crawl 3rd-party → `slv_3p_poi_*`

> Cập nhật: 08/10/2026. Bản code: `notebooks/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.ipynb`. Thiết kế + kết quả đối chiếu payload: `claude/POI_3P_EXTRACT_REDESIGN.md` §5.
> Hàm dùng chung: `NB_LIB_EXTRACT_RAWDATA.md`. Tên có "CDC" để cùng mẫu với partner, thực chất nguồn là **snapshot** (mỗi event = 1 tài liệu đầy đủ).

## 1. Mô tả

[SỬA 10/10] Đọc payload raw từ `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream`, tách mỗi tài liệu ra 9 bảng active `lh_vv_silver.dbo.slv_3p_poi_*` (`DOC` / `DOC_ARRAY`). Extract 1:1 và cast kiểu, sinh khoá MERGE. Không lọc ngôn ngữ, không dựng object bản địa hoá.

| | |
|---|---|
| Gọi bởi | Không có trong `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`. Chạy tay hoặc pipeline khác. Chuỗi `NB_00_POI_PIPELINE_ORCHESTRATOR` cũ vẫn chạy song song tới cutover |
| Đọc | `ctrl_mng_pipeline_config` (`load_mode`, `align_path`, `dedup_order`), `ctrl_cfg_schema_registry`, `ctrl_mng_watermark`, `ctrl_cdc_state`; raw theo version / FULL |
| Ghi | `slv_3p_poi_*` (MERGE, **không xoá**), `ctrl_cdc_state`, `ctrl_cdc_reject`, `ctrl_log_run`, `ctrl_log_table_run`, `ctrl_mng_watermark` |
| Song song | 9 bảng active cùng priority 1 → 1 wave, `max_parallel` luồng |
| Chạy lại | State (`poi_id`) bỏ tài liệu đã áp dụng; MERGE chỉ ghi đè khi (`_crawled_at`, `_event_id`) mới ≥ đang lưu; watermark chỉ tiến khi mọi bảng thành công |
| Chạy chồng | Khoá trên dòng `wm_transform_brz_3rd_crawler_poi_stream`. Song song với partner: MERGE state / reject chỉ đọc partition `src_tbl` của mình |

## 2. Ý nghĩa

Thay phần extract của chuỗi cũ NB_00 → NB_30 (3P):

| Cũ | Mới |
|---|---|
| Watermark `MAX(crawled_at)` không overlap → tài liệu commit trễ bị bỏ sót vĩnh viễn | Đọc theo version Delta |
| Cell 0 NB_00 `DELETE` dòng `brz_watermark` rồi tạo lại mốc 18/09 → nguy cơ đọc lại từ 18/09 mỗi run | Watermark ctrl, chỉ tiến, có khoá |
| Tài liệu thiếu 1 trong vi / en / ko bị loại cả tài liệu, chỉ `print` | Nhận mọi ngôn ngữ có trong tài liệu; thiếu → đếm ở exit JSON, quyết định ở silver L2 |
| Khoá có lang → address, contact… ghi 3 lần | Khoá theo `poi_id`; chỉ bảng theo ngôn ngữ có `lang` trong khoá |
| Tên 4 phần `sgr_visitvn_stg.*` viết cứng | Tên đọc từ ctrl |
| Silver phụ thuộc gold (`poi_master.is_enrichable`, `destination_ward_mapping`) | Extract không đọc gold |
| Thiếu khối: lúc ghi NULL đè, lúc giữ cũ | Thống nhất: khối vắng → bảng không nhận tài liệu đó, giữ dữ liệu cũ |
| Không reject / table log / chống chạy chồng | Như partner |

## 3. Khác partner

| | Partner (CDC) | 3rd-party (snapshot) |
|---|---|---|
| 1 event | 1 thay đổi dòng của 1 bảng Postgres | 1 tài liệu đầy đủ của 1 địa điểm lúc crawl |
| Bảng nhận event | Đúng 1 (`source.table`) | Mọi bảng có khối tương ứng trong tài liệu |
| Thứ tự | (`ts_ms`, `lsn`, ingest) | `crawled_at`; trùng thì `event_id` |
| State | Theo khoá bảng | Theo `poi_id` cho mọi bảng (`state_key = "doc"`); `"row"` = theo khoá bảng |
| Khối / trường vắng | TOAST | Khối vắng → không nhận, giữ cũ |
| Xoá | `op = d` → `deleted` | Không có; bảng con chỉ upsert, `_last_seen_at` cho biết lần cuối thấy |
| Khoá | Có sẵn trong payload | Suy ra: `poi_id` (md5), `review_id` (sha256), `media_dedup_key` (sha256 pipe) |

## 4. Tham số

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `pl_name`, `run_id`, `src_schema`, `src_tbl` | FL_00, "", `lh_vv_bronze.dbo`, `brz_3rd_crawler_poi_stream` | |
| `allow_full_scan`, `max_retries`, `table_filter`, `full_reload`, `dry_run`, `stop_on_failure`, `cast_null_policy`, `running_timeout_minutes` | như partner | `dry_run` không raise `CastNullError` (để xem đủ mọi bảng) |
| `max_parallel` | 12 | [SỬA 10/10] 9 bảng active cùng một wave |
| `sources` | `google,sgm` | `source_name` được xử lý (CSV, không phân biệt hoa thường); ngoài danh sách → IGNORED `OUT_OF_SCOPE`; rỗng = mọi nguồn. `sgm` đi cùng luồng google |
| `doc_key_column` | `poi_id` | Cột định danh tài liệu, phải có trong registry của **mọi** bảng |
| `state_key` | `doc` | `doc`: `entity_key` = `poi_id` (mọi bảng; tài liệu cũ đến trễ bị bỏ qua ở mọi bảng). `row`: khoá bảng (bảng con nhận phần tử chỉ có ở tài liệu cũ đến trễ; state ~3 lần nhiều dòng hơn). Đổi không cần reset state |

## 5. Hằng số nguồn

| Hằng số | Giá trị |
|---|---|
| `RAW_PAYLOAD` | `normalized_payload` (raw-shaped document đã sửa, có `photos[].blob_url`) |
| `RAW_EVENT_ID` | `event_id` |
| `RAW_DOC_ID` | (`source_name`, `source_id`) — bắt buộc; cột đầu lọc theo `sources` |
| `RAW_LANG` | `language_code` (ngôn ngữ gốc của tài liệu) |
| `IGNORE_REASONS` | `OUT_OF_SCOPE`, `GOOGLE_PRIORITY` |
| `ARRAY_MODES` | `DOC_ARRAY` |

Cột thứ tự = `watermark_column` của dòng watermark (`crawled_at`), không viết cứng. Cột raw khác khai báo trong registry dạng `_doc.<cột>`.

`photographer` dùng rule tổng quát `ARRAY_AT` trên `authorAttributions`.
`blob_url` đọc trực tiếp field `blob_url` của ảnh. Task này không thêm
`is_visible`; soft delete để task khác. MERGE không xóa vật lý dòng review.

## 6. Luồng

```
run_extract()
  build_context()           kiểm tra tham số riêng (đường dẫn lang, doc_key_column, state_key)
  load_table_specs(ctx, SNAPSHOT_MODES) → 14 cấu hình, 13 active
  check_config(ctx, specs)  mọi bảng có doc_key_column; mọi cột raw cần đọc có trong bảng raw
  load_watermark(ctx)
  run_controlled(ctx, process_run)
    process_run:
      classify_docs(read_raw(doc_columns), top_fields) → persist
      profile_docs → (Profile, số tài liệu có khối / bảng, độ phủ ngôn ngữ, khối sai dạng)  → out.extra
      load_state → persist
      run_tables(specs, docs_by_table, process_table)   bảng 0 tài liệu có khối → NO_DATA
        _run_table: ensure_target → build_table_rows (expand_rows → part_value → convert / derived → key → stale)
                    → table_stats → cast null? → element_reject_rows → resolve_latest → merge_into_target
                    → state_rows(doc_state_latest)
      decide_status → commit: commit_state → merge_rejects (tài liệu lỗi + phần tử lỗi) → table log
```

## 7. Chi tiết hàm

### A. Đọc, phân loại, dựng tài liệu

| Hàm | Mô tả |
|---|---|
| `path_value(parsed, path)` | `a.b.c`: trường đầu từ struct đã parse, phần sau bằng `get_json_object` |
| `block_col(field)` / `doc_value(path)` | Sau phân loại, mỗi trường cấp 1 của payload là 1 cột `_b__<trường>` → mỗi bảng chỉ đọc khối mình cần, không giải mã cả payload; `doc_value` lấy đường dẫn tính từ gốc |
| `spec_paths(spec)` | Mọi đường dẫn của các cột (cột suy ra tách nhiều phần) |
| `is_scoped(path)` | `$` hoặc có tiền tố đặc biệt |
| `top_fields(specs)` | Trường cấp 1 cần parse (1 lần cho mọi bảng): khối nguồn, `_root.*`, `align_path`, trường bảng DOC `$` |
| `doc_columns(specs)` | Cột raw cần đọc: 5 cột cố định + mọi `_doc.<cột>` |
| `read_raw(ctx, doc_cols)` | `read_incremental(ctx, doc_cols, "_crawled_at")` |
| `classify_docs(raw, fields)` | Parse payload 1 lần; luật phân loại dưới; dựng cột event theo hợp đồng lib §13 (`_cdc_ts_ms = unix_millis(crawled_at)`, `_cdc_lsn` NULL, `_raw_ingested_at = crawled_at`, `_is_delete = 0`, `_op` NULL); tách `_p` thành `_b__*` (chỉ VALID); payload gốc chỉ giữ cho REJECTED |
| `presence(spec)` | Tài liệu có khối của bảng: DOC `$` luôn có; DOC: khối khác NULL; DOC_ARRAY: mảng ≥ 1 phần tử |
| `bad_shape(spec)` | Khối DOC_ARRAY có giá trị nhưng không phải mảng JSON → đếm, WARN (không reject vì tài liệu đúng với bảng khác) |
| `profile_docs(classified, specs)` | Profile (`ignored_detail` theo `source_name`, `watermark_to = max(crawled_at)`); `{trg_tbl: số tài liệu có khối}`; `bad_shape` |
| `reject_frame(...)` | Dòng `ctrl_cdc_reject` của 3P: `src_db = source_name`, `cdc_op` NULL, `before_payload` NULL, `after_payload` = payload / phần tử lỗi, `source_payload` = JSON định danh |
| `doc_source_payload(extra)` | JSON `{event_id, source_name, source_id, language_code, crawled_at [, lang, pos]}` |
| `doc_reject_rows(df, ctx)` | Tài liệu lỗi; `event_hash = sha256(event_id, source_name, source_id, crawled_at, payload)`; `entity_key = source_name\|source_id` |

Luật phân loại tài liệu (luật đầu tiên khớp quyết định):

| # | Điều kiện | Trạng thái | Lý do |
|---|---|---|---|
| 1 | `source_name` / `source_id` NULL hoặc rỗng | REJECTED | `MISSING_ENTITY_KEY` |
| 2 | `source_name` ngoài `sources` | IGNORED | `OUT_OF_SCOPE` |
| 2b | `sgm` trên `poi_id` đang thuộc `google` | IGNORED | `GOOGLE_PRIORITY` |
| 3 | Payload NULL / rỗng / không phải JSON object | REJECTED | `INVALID_PAYLOAD` |
| 4 | `crawled_at` NULL | REJECTED | `MISSING_EVENT_ORDER` |

### B. Xử lý 1 bảng

| Hàm | Mô tả |
|---|---|
| `expand_rows(spec, docs)` | Tách dòng theo `load_mode`: DOC `$` → 1 dòng / tài liệu (`_elem` NULL); DOC → khối khác NULL; DOC_ARRAY → `posexplode` (`_pos`, `_elem`). Mode khác `DOC` / `DOC_ARRAY` thì `ConfigError`. `align_path`: parse 1 lần / tài liệu trước khi nổ, `_align` chỉ có khi 2 mảng cùng số phần tử |
| `part_value(path)` | Chuỗi gốc của 1 đường dẫn theo tiền tố (`$`, `_lang`, `_pos`, `_doc.`, `_root.`, `_align.`, còn lại = trường của phần tử từ struct `_e`) |
| `build_table_rows(spec, docs, state_df)` | `_e` = struct trường phần tử (DOC `$`: từ `_b__*`; khác: `parse_json_strings(_elem)`; `_parse_failed` khi bảng cần trường mà phần tử không phải object) → `_raw__*` → chuyển kiểu (`convert_sql` / `derived_sql`) → `_cn__*` → `_key_null` (khoá bảng hoặc `doc_key_column` thiếu) → `_entity_key` (theo `state_key`), `_row_key` → `_is_stale`, `_applicable`. `_elem` / `_align` chỉ giữ cho dòng reject |
| `table_stats(spec, rows)` | `input_rows` = số dòng sau khi tách; `entity_rows` = số khoá bảng; `upsert_event_rows = applicable_rows`; `delete_event_rows = 0` |
| `resolve_latest(spec, rows)` | 1 dòng / khoá bảng: tài liệu mới nhất (`crawled_at`, `event_id`) → `dedup_order` (NULL cuối) → `_pos`; `_first_seen_at` / `_last_seen_at` = min / max `crawled_at` của khoá trong lần chạy |
| `build_merge_sql(spec, target, view, merge_clock)` | Khớp **và** (`s._crawled_at > t._crawled_at` hoặc bằng và `s._event_id ≥ t._event_id`) → UPDATE cột + `_crawled_at`, `_event_id`, `_first_seen_at = least`, `_last_seen_at = greatest`, `updated_at = merge_clock`; không khớp → INSERT gồm `created_at` và `updated_at`. Guard sai thì không đổi cột nào. Không có nhánh xoá. `_crawled_at` vẫn TIMESTAMP |
| `merge_into_target(spec, latest, ctx)` | `run_merge` |
| `doc_state_latest(rows)` | 1 dòng / `_entity_key` (tài liệu mới nhất) cho `state_rows` |
| `element_reject_rows(spec, rows, ctx)` | Phần tử thiếu khoá / không phải object → reject; `event_hash = sha256(bảng, source_name, source_id, lang, phần tử, phần tử align)` → crawl lại cùng phần tử lỗi chỉ tăng `reject_count`; ghi chú "align_path khác số phần tử?" khi có align |
| `_run_table(res, docs, state_df, ctx)` / `process_table(...)` | Như partner; `dry_run` chỉ cảnh báo cast null |

### C. Commit + Main

| Hàm | Mô tả |
|---|---|
| `commit(classified, profile, results, ctx)` | `commit_state(results, src_tbl)` → `merge_rejects([phần tử lỗi bảng SUCCESS, tài liệu lỗi], src_tbl)` → append table log |
| `build_context()` | Kiểm tra `cast_null_policy`, `lang_object_path`, `lang_map_path` (dạng `a.b`), `lang_field`, `doc_key_column` (identifier), `state_key` ∈ {doc, row}; gom lỗi → `ConfigError` |
| `check_config(ctx, specs)` | Trước khi nhận khoá: mọi bảng có `doc_key_column`; cột raw cần đọc có trong bảng raw |
| `process_run(ctx, specs, out)` | Phần riêng bên trong `run_controlled`; ghi `out.extra`: `docs_by_table`, `bad_shape` |
| `run_extract()` | Luồng chính |

## 8. Bảng đích

| Bảng | load_mode | src_object | Khoá | Bảng cũ tương ứng |
|---|---|---|---|---|
| `slv_3p_poi` | DOC | `$` | poi_id | `poi_source_map` / `poi_entity` (danh tính nguồn) |
| `slv_3p_poi_address` | DOC | `poi_address` | poi_id | `poi_address` |
| `slv_3p_poi_contact` | DOC | `poi_contact` | poi_id | `poi_contact` |
| `slv_3p_poi_price` | DOC | `poi_price` | poi_id | `poi_price` |
| `slv_3p_poi_opening_hours` | DOC | `poi_opening_hours` | poi_id | `poi_opening_hours` |
| `slv_3p_poi_policy` | DOC | `policies` | poi_id | `poi_policy` — **tắt** (khối luôn null) |
| `slv_3p_poi_rating` | DOC | `poi_rating` | poi_id | `poi_rating` |
| `slv_3p_poi_amenity` | DOC | `poi_amenity` | poi_id | `poi_amenity_source` |
| `slv_3p_poi_review` | DOC_ARRAY | `poi_review` | review_id | `poi_review` (bản gốc) |
| `slv_3p_poi_media` | DOC_ARRAY | `poi_media` | media_dedup_key | `poi_media` |

[SỬA 10/10] Đã xóa khỏi registry và pipeline config: `slv_3p_poi_raw_data`, `slv_3p_poi_content`, `slv_3p_poi_enrichment`, `slv_3p_poi_review_i18n`. `slv_3p_poi_price` được thêm lại.

Cột JSON giữ nguyên khối: `amenity_schema_json`, `ext_attributes_json`, `facilities_json`, `secondary_hours_json`. Mảng 1 tầng để cột JSON: `periods_json`, `types_json`, `weekday_text_json`. [SỬA 19/10] `subcategory_tags_json` không còn trong registry.

## 9. Ghi chú migration — số liệu đo trên raw 3P cũ trước 08/10

| Lần | Kết quả |
|---|---|
| FULL đầu 04/10 (exec `43cae547`) | 21.168 event, tất cả VALID, 19.046 địa điểm; 13 bảng SUCCESS (registry lúc đó), `policy` NO_DATA; `cast_null` = 0; 224 s; version 1043, watermark 2026-09-16 11:01:11 |
| Số dòng sau tách (PREVIEW 04/10) | poi 21.168 · price 9.726 · opening_hours 17.829 · raw_data 8.199 · content 1.179 · review 102.401 · media 102.643 · enrichment 38.195 · review_i18n 181.687 |
| Rerun FULL 04/10 (exec `88ea49e7`) | 213 s: cấu hình 44 s, khoá 26 s (1 lần retry xung đột ghi watermark với partner), mở log + chốt 13 s, đọc + phân loại 29 s (raw ~1 partition → 1 task), wave 64 s, commit 18 s, watermark + log + nhả khoá 17 s. Điều khiển + commit 118 s (55%) |
| Đối chiếu | Q11: bản dịch review khớp thứ tự 100% (52.690 cặp). Q13: 0 địa điểm có > 1 `language_code`. 125 `event_id` trùng (cùng payload) — raw ghi lặp, vô hại. V7: 8.317 dòng raw không có enrichment; lỗi dịch en 616, ko 373 |

## 10. Vận hành

| Việc | Cách |
|---|---|
| Pipeline | Chưa có activity trong FL_00. JSON hiện tại chỉ gọi notebook partner |
| Lần đầu | `dry_run = True, allow_full_scan = True, max_parallel = 12` (xem `cast_null`) rồi chạy thật `allow_full_scan = True, max_parallel = 12, max_retries = 1` |
| Thêm cột | INSERT 1 dòng registry; dữ liệu cũ: `full_reload` bảng đó |
| Ngôn ngữ | Do L2 (`ref_lang_policy`) quyết định. Extract không lọc ngôn ngữ |
| Thêm nguồn crawl | Tham số `sources`; kiểm tra payload cùng cấu trúc; tài liệu cũ đã IGNORED → 1 lần `full_reload = True` |
| Exit có `bad_shape` | Payload khác cấu trúc cấu hình: xem mẫu raw, sửa cấu hình hoặc báo collector |
| `CastNullError`, `VersionGapError`, `SKIPPED_CONCURRENT` | Như partner |
| Tạo lại / xoá dữ liệu một bảng `slv_3p_poi*` | Không làm riêng một bảng. MERGE extract không xoá, nên bảng con giữ `poi_id` mà cha mới không còn. Làm cả 9 bảng active (`slv_3p_poi`, `_address`, `_contact`, `_price`, `_opening_hours`, `_rating`, `_amenity`, `_review`, `_media`) cùng mọi dòng `ctrl_cdc_state` có `src_tbl = 'brz_3rd_crawler_poi_stream'`, trong một cửa sổ. |
| Thứ tự | Làm đủ mục `Kiểm tra trước và sau khi xoá cả 9 bảng` bên dưới. Không mở trigger khi một mục chưa đạt. Câu mồ côi = 0 không đủ nếu `slv_3p_poi` cũng bằng 0. |
| Cảnh báo `orphan_poi_dropped` > 0 | `gld_srv_poi_review` / `slv_poi_media_info` đã bỏ dòng con không có cha trong `slv_3p_poi`. Chạy câu kiểm tra mồ côi. |

```sql
SELECT trg_tbl, reject_reason, reject_detail, COUNT(*) AS so_dong, SUM(reject_count) AS so_lan
FROM lh_vv_ctrl.dbo.ctrl_cdc_reject WHERE src_tbl = 'brz_3rd_crawler_poi_stream' AND NOT is_resolved
GROUP BY 1, 2, 3 ORDER BY so_dong DESC;
```

```sql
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

### Kiểm tra trước và sau khi xoá cả 9 bảng

Câu mồ côi trả 0 cả khi chín bảng đều trống, và `COUNT(DISTINCT poi_id)` bỏ qua `poi_id` NULL. Câu ở trên dùng `COUNT(*)` (`orphan_rows`) và `COUNT` của `poi_id` NULL (`null_poi_id`). Cả hai phải bằng 0 trên cả 8 bảng con. Không mở trigger chỉ vì câu đó bằng 0.

Tắt lịch chạy của `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H` trước khi chờ run. Run đang chạy thì huỷ hoặc chờ đến khi kết thúc (không `RUNNING`, không queued, không pending, không submitted). Trước khi ghi mốc và ngay trước `DELETE` đầu tiên: bốn lịch vẫn tắt, không còn run chưa kết thúc, và trên `lh_vv_ctrl.dbo.ctrl_mng_watermark` các dòng `wm_flow__` của bốn pipeline cùng `wm_transform_brz_3rd_crawler_poi_stream` có `lock_exec_id` NULL và `status` khác `RUNNING`. Giữ lịch tắt và các khoá này trống đến khi bước 10 đạt hoặc rollback xong. Ghi mốc một lần, không ghi đè khi chạy lại.

1. `COUNT(*)` của `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream`. Bằng 0 thì dừng: không có raw để nạp lại.
2. Với từng bảng trong 9 bảng: version Delta mới nhất và `COUNT(*)`.
3. Với `lh_vv_ctrl.dbo.ctrl_cdc_state`: version Delta mới nhất, `COUNT(*)` của `src_tbl = 'brz_3rd_crawler_poi_stream'`, và tập `trg_tbl` + `entity_key` của đúng `src_tbl` đó.

Xoá từng bảng, không `DROP` và không `CREATE OR REPLACE`:

4. `DELETE FROM` một bảng, rồi `COUNT(*)` của bảng đó phải bằng 0. Lỗi hoặc count khác 0: dừng. Không xoá bảng còn lại và không chạy extract. `RESTORE TABLE` từng bảng đã xoá về version đã ghi. Không `RESTORE` `ctrl_cdc_state` vì partner dùng chung bảng đó.
5. Chỉ khi cả 9 bảng đều 0 mới `DELETE FROM lh_vv_ctrl.dbo.ctrl_cdc_state WHERE src_tbl = 'brz_3rd_crawler_poi_stream'`, rồi đếm lại bằng 0. Lỗi ở bước state: không chạy extract. Rollback state theo mục dưới.

Nạp lại và chỉ mở trigger khi mọi dòng dưới đây đạt:

6. Extract `full_reload = True`. Exit thành công và lần chạy `src_tbl = brz_3rd_crawler_poi_stream` có `tbl_failed_count = 0`. Fail thì không mở trigger. Sửa rồi chạy lại `full_reload`. Nếu silver đã trống và không nạp lại được: `RESTORE` 9 bảng về version đã ghi, rồi rollback state theo mục dưới.
7. `COUNT(*)` của `slv_3p_poi` > 0.
8. Câu mồ côi: 8 dòng, mỗi `orphan_rows` = 0 và mỗi `null_poi_id` = 0.
9. `COUNT(*)` từng bảng trong 9 bảng khớp số dòng notebook in cho bảng đó ở lần `full_reload`. Lệch thì dừng, chạy lại `full_reload`, vẫn không mở trigger.
10. `ctrl_cdc_state` với `src_tbl = 'brz_3rd_crawler_poi_stream'` và `trg_tbl = 'slv_3p_poi'` có ít nhất 1 dòng. Bằng 0 trong khi `slv_3p_poi` > 0 thì dừng.

Mở trigger chỉ sau bước 6–10. Xoá dở một phần bảng thì `RESTORE` đúng các bảng đã đổi version; bảng chưa xoá giữ nguyên.

Rollback `ctrl_cdc_state` (không `RESTORE` cả bảng):

1. `DELETE FROM lh_vv_ctrl.dbo.ctrl_cdc_state WHERE src_tbl = 'brz_3rd_crawler_poi_stream'`. Bước này xoá cả dòng cũ còn sót và dòng mới do `full_reload` lỗi ghi ra. Đếm lại đúng `src_tbl` này phải bằng 0 trước khi chèn.
2. `INSERT` lại các dòng của `src_tbl` này từ `VERSION AS OF` version đã ghi ở bước 3.
3. `COUNT(*)` sau khi chèn phải bằng count đã ghi. So cả dòng, gồm cột NULL, bằng `EXCEPT ALL` hai chiều trên mọi cột của `ctrl_cdc_state` (lọc `src_tbl = 'brz_3rd_crawler_poi_stream'`). Cả hai chiều phải ra 0 dòng. Lệch thì dừng, không mở trigger.

```sql
SELECT * FROM lh_vv_ctrl.dbo.ctrl_cdc_state WHERE src_tbl = 'brz_3rd_crawler_poi_stream'
EXCEPT ALL
SELECT * FROM lh_vv_ctrl.dbo.ctrl_cdc_state VERSION AS OF <version> WHERE src_tbl = 'brz_3rd_crawler_poi_stream';
-- Chiều kia đảo hai vế. Cả hai phải 0 dòng.
```

## 11. Vấn đề đã biết

| # | Nội dung |
|---|---|
| Dữ liệu | Raw 3P không nhận dữ liệu từ 16/09 (collector / Eventstream) |
| Dữ liệu | `business_sector` vừa `accommodation` vừa `accomodation` (250); category lộn xộn (`Café` / `Cafe`) — chuẩn hoá ở silver L2 qua `ref_business_category` |
| Dữ liệu | 21 object enrichment có `poiId` là UUID khác nhau theo ngôn ngữ; `enrichmentId` đổi mỗi event → không dùng làm khoá |
| M7 | `bad_shape` chỉ đếm `DOC_ARRAY`. Khối sai dạng của mode khác không được đếm ở đó |
| Hiệu năng | FULL: raw đọc thành ~1 partition → parse 1 task (cân nhắc `repartition`); `max_parallel` < 13 → lượt 2 |
| Thiết kế | Bảng con chỉ upsert: phần tử không còn trong tài liệu mới vẫn giữ (dùng `_last_seen_at` để lọc ở L2 nếu cần). Bảng con có thể giữ `poi_id` không còn ở cha khi cha bị tạo lại; L2 `gld_srv_poi_review` và nhánh google `slv_poi_media_info` lọc theo `slv_3p_poi` [20261204]. |
