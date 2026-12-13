-- Probe G01 (b1b mục B): dòng gold mà Copy Job sẽ bỏ qua (watermark NULL, nullWatermarkBehavior = Skip).
-- Môi trường: Fabric DEV, SQL analytics endpoint của lh_vv_gold (cùng nguồn Copy Job đọc). Chỉ đọc, chỉ đếm.
-- Chạy: mở SQL analytics endpoint lh_vv_gold -> New SQL query -> dán -> Run. Gửi lại bảng kết quả (3 dòng).
SELECT 'info' AS t, COUNT(*) AS n, SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END) AS live,
       SUM(CASE WHEN created_at IS NULL THEN 1 ELSE 0 END) AS created_null,
       SUM(CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END) AS updated_null,
       MIN(updated_at) AS min_upd, MAX(updated_at) AS max_upd
FROM dbo.gld_srv_poi_info
UNION ALL
SELECT 'multi_lang', COUNT(*), SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END),
       SUM(CASE WHEN created_at IS NULL THEN 1 ELSE 0 END), SUM(CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END),
       MIN(updated_at), MAX(updated_at)
FROM dbo.gld_srv_poi_multi_lang
UNION ALL
SELECT 'amenity', COUNT(*), SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END),
       SUM(CASE WHEN created_at IS NULL THEN 1 ELSE 0 END), SUM(CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END),
       MIN(updated_at), MAX(updated_at)
FROM dbo.gld_srv_poi_amenity;
