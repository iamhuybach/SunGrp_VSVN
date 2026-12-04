-- PostgreSQL DEV, schema apps. Chạy sau lần sync gold → Postgres kế tiếp.
-- Chỉ một poi_id. Không có tên hay nội dung review.

SELECT COUNT(*) AS live_review_leak
FROM apps.srv_poi_review
WHERE poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72' AND deleted_at IS NULL;

SELECT COUNT(*) AS live_gallery
FROM apps.srv_poi_media_gallery
WHERE poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72'
  AND is_active AND deleted_at IS NULL;
