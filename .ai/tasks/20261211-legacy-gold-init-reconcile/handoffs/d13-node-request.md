# Yêu cầu cho phiên D-13: giữ `is_active` và `is_recommended` = false ở node `NB_GLD_SRV_POI_INFO`

Từ task `20261211-legacy-gold-init-reconcile` (D-04, D-06 U6), ngày 2026-12-12. Người dùng duyệt chuyển phần node sang D-13; task này chỉ sửa `NB_SETUP_LEGACY_GOLD_POI`.

## Quy tắc người dùng đã chốt

1. `is_active` (D-04): POI cũ inactive (bất kỳ dòng lang nào false) -> `false` ở `gld_init_srv_poi_info` và dòng `LEGACY_INIT` của `gld_srv_poi_info`. Giữ `false` cả khi node ghi đè cùng `poi_id`. Chỉ bật lại khi nguồn mới báo active.
2. `is_recommended` (U6): legacy = cờ cũ của dòng `vi_key`, cờ cũ NULL -> `source_name = partner`. Chỉ `false` là bền: luồng chính không đổi `false` thành `true`; `true` được đổi. Chỉ đổi khi có sự kiện hoặc field khác.

## Hiện trạng node (đã đọc code, chưa sửa)

- `NB_GLD_SRV_POI_INFO` ghi hằng `is_active = true` (D-1 trong `mapping_gld_srv_poi_info.md`) và `is_recommended = (source_name = partner)`.
- Node ghi đè dòng `LEGACY_INIT` cùng `poi_id` và đặt `load_origin` NULL, nên mất dấu vết nguồn legacy.
- Serving API chỉ lọc `is_active` ở media, không lọc ở info (`SrvPoiMediaGalleryRepository`).

## Lưu ý: giữ giá trị hiện tại là chưa đủ

Luồng legacy chỉ UPDATE dòng `load_origin = LEGACY_INIT`. POI cũ inactive mà node đã ghi đè (`load_origin` NULL) đang là `true` và không được RUN 7.2 sửa. Ở scope `gld` có 3983 POI cũ inactive; đo 2026-12-12 trước RUN 7.2 (`evidence/results/r02b_media_soft_delete.json`): 1374 đã thuộc node và cả 1374 đang `is_active = true`, trái quy tắc 1. Node cần đọc cờ cũ (ví dụ từ gold cũ qua map) hoặc có một lần backfill, ngoài quy tắc giữ `false`. `is_recommended` gặp cùng vấn đề.

## Người dùng giao D-13 (2026-12-12, D-12 của task này)

Làm cả hai, đúng thứ tự, trước khi bật lại lịch:

1. Sửa `NB_GLD_SRV_POI_INFO`: không ghi hằng `is_active = true`; giữ `false` theo quy tắc 1.
2. Backfill một lần các POI cũ inactive do node sở hữu (1374, đo trước RUN 7.2) về `is_active = false`. Chỉ sửa cờ (cùng `row_hash`, `updated_at` nếu contract cần), không đụng cột nội dung. Đếm lại bằng `info.node_old_inactive_still_true_n` của `evidence/probes/p11_post_run_checks.py` sau RUN 7.3.

Chỉ backfill thì node có thể bật lại `true`; chỉ giữ `false` thì 1374 dòng vẫn sai. Cách làm, review và runbook do D-13 quyết. Phần `is_recommended` của dòng node chưa đo và chưa được giao backfill.

## D-13 cần quyết

- Cách giữ `false` bền sau khi node ghi đè: đọc giá trị hiện tại của đích trong MERGE (giữ `false`), hoặc thêm cột/ctrl đánh dấu (đổi DDL gold + `apps`).
- Tín hiệu "nguồn mới báo active" và "sự kiện / field khác" cho `is_recommended`: silver hiện chưa có cột tương ứng.
- Thứ tự triển khai: legacy RUN 7.1/7.2 của task này ghi `false` trước; node phải có quy tắc giữ `false` trước khi bật lịch (D-13 bước 11), nếu không lần chạy node đầu sẽ bật lại.

## Số liệu (dev, pin PLAN 7.1)

- `is_active`: 3768 POI cũ inactive, mọi lang đều false (`evidence/results/p09a_diff_info.json`).
- `is_recommended`: 18418 POI cờ cũ NULL, 9 POI cờ cũ khác quy tắc partner.
