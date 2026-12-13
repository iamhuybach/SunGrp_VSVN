# Probe B-1b: watermark Copy Job, dòng bị bỏ qua, lịch sử chạy

Quyết định cần giải: B-1 câu 10 (nạp lại đầy đủ sau khi đổi mapping/khoá) và trạng thái dừng thật của `CJ_SYNC_DATA_TO_SERVING_DB`.
Lý do: `b1_copy_job.json` cho thấy `jobMode = CDC`, `readMethod = SnapshotPlusIncremental`, cột watermark `created_at`, `updated_at`, `nullWatermarkBehavior = Skip`, và `.schedules` `enabled: true`, `interval: 15`.
Chỉ đọc. Không bật, tắt, reset hay chạy Copy Job. Kết quả lưu `evidence/results/b1b_watermark_and_runs.md` (chỉ số đếm, thời điểm; không host, không tài khoản).

## A. Lịch sử chạy (Fabric DEV, Monitoring hub hoặc trang Copy Job)

| # | Câu hỏi | Kết quả |
|---|---|---|
| A1 | Lịch của `CJ_SYNC_DATA_TO_SERVING_DB` hiện bật hay tắt (Schedule trên UI). Copy Job được "tạm dừng" từ 2026-12-10 bằng cách nào? | |
| A2 | Các lần chạy từ 2026-12-10 00:00 tới nay: số lần, trạng thái (Succeeded/Failed), thời điểm lần cuối. Với lần Failed: activity nào lỗi và thông điệp lỗi (bỏ host/tài khoản) | |
| A3 | Lần Succeeded cuối của từng activity `srv_poi_info`, `srv_poi_multi_lang`, `srv_poi_amenity`: thời điểm và số dòng đọc/ghi | |
| A4 | Trên UI Copy Job có tuỳ chọn reset trạng thái incremental / chạy lại snapshot đầy đủ cho một bảng không? Ghi đúng tên tuỳ chọn. Có nếu đổi mapping hoặc key upsert thì Copy Job tự chạy lại snapshot không (thông báo trên UI khi sửa, không lưu)? | |

## B. Gold (Fabric DEV, SQL analytics endpoint của `lh_vv_gold`, cùng nguồn Copy Job đọc)

```sql
SELECT 'info' t, COUNT(*) n, SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END) live,
       SUM(CASE WHEN created_at IS NULL THEN 1 ELSE 0 END) created_null,
       SUM(CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END) updated_null,
       MIN(updated_at) min_upd, MAX(updated_at) max_upd FROM dbo.gld_srv_poi_info
UNION ALL
SELECT 'multi_lang', COUNT(*), SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END),
       SUM(CASE WHEN created_at IS NULL THEN 1 ELSE 0 END), SUM(CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END),
       MIN(updated_at), MAX(updated_at) FROM dbo.gld_srv_poi_multi_lang
UNION ALL
SELECT 'amenity', COUNT(*), SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END),
       SUM(CASE WHEN created_at IS NULL THEN 1 ELSE 0 END), SUM(CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END),
       MIN(updated_at), MAX(updated_at) FROM dbo.gld_srv_poi_amenity;
```

## C. PostgreSQL DEV (`psql -X`, `BEGIN READ ONLY` … `ROLLBACK`)

```sql
BEGIN READ ONLY;
SELECT 'info' t, count(*) n, max(updated_at) max_upd, max(ingestion_ts) max_ing FROM apps.srv_poi_info
UNION ALL SELECT 'multi_lang', count(*), max(updated_at), max(ingestion_ts) FROM apps.srv_poi_multi_lang
UNION ALL SELECT 'amenity', count(*), max(updated_at), max(ingestion_ts) FROM apps.srv_poi_amenity;
-- info: business_category đang là nhãn hay mã? (đếm giá trị khác nhau, không in dữ liệu)
SELECT count(DISTINCT business_category) n_distinct,
       count(*) FILTER (WHERE business_category ~ '^[a-z0-9_]+$') looks_like_code_n,
       count(*) FILTER (WHERE business_category IS NOT NULL) not_null_n
FROM apps.srv_poi_info;
ROLLBACK;
```

## Tiêu chí

- A1/A2 xác định Copy Job có chạy sau 2026-12-10 không. Nếu có lần chạy Succeeded sau khi D-13 migrate gold (2026-12-11) thì watermark đã vượt qua các dòng được ghi lại ở bước 6 của D-13: chu kỳ đầu sau Phase B **bắt buộc** snapshot lại đầy đủ (A4), không thể dựa vào upsert theo `updated_at`.
- `updated_null` và `created_null` = 0 ở cả ba bảng; khác 0 thì các dòng đó không bao giờ được chép (`nullWatermarkBehavior = Skip`).
- `max(ingestion_ts)` ở C cho biết lần ghi cuối thật vào `apps`.
