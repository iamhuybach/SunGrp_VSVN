-- p06 (GATE-201 residual, round 3): trước RUN D-12 đầu tiên, đếm dòng media LEGACY_INIT đang xoá mềm.
-- Dòng này có thể là dòng pipeline đã xoá mềm bị bản notebook cũ claim; guard hồi sinh D-12 sẽ làm nó sống lại.
-- Kỳ vọng 0 ở cả hai bảng. Khác 0: dừng, Main hỏi người dùng. Chạy trên SQL endpoint lh_vv_gold (T-SQL), không thêm %%sql.
SELECT 'gld_srv_poi_media_gallery' AS tbl, COUNT(*) AS legacy_deleted_n
FROM dbo.gld_srv_poi_media_gallery
WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NOT NULL
UNION ALL
SELECT 'gld_init_srv_poi_media_gallery', COUNT(*)
FROM dbo.gld_init_srv_poi_media_gallery
WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NOT NULL;
