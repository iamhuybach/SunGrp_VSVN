-- Môi trường: Fabric DEV. Chỉ đọc, chạy lại được. Ba phần chạy trên ba SQL endpoint khác nhau.
-- Mục đích: đầu vào cho runbook cutover bước 5-8 (amenity_design.md §11) và cho Architect:
--   cạnh nào đang đọc từ điển cũ/mới hoặc ghi vào bảng bị tạo lại; dòng wm_e__ phải xóa; khóa wm_flow__;
--   cột và số dòng thực tế của các bảng bị tạo lại / đổi cột / gỡ.
-- Quyết định: danh sách cạnh cần bật/tắt, danh sách wm_e__ cần xóa, DDL rollback khớp runtime (không suy từ repo).

-- ===== Phần 1: SQL endpoint lh_vv_ctrl =====

-- (1a) Cạnh liên quan: đọc từ điển cũ/mới, hoặc ghi vào bảng bị tạo lại/đổi cột.
SELECT id, pl_name, src_schema, src_tbl, trg_schema, trg_tbl, load_mode, nb_name, priority, is_active
FROM dbo.ctrl_mng_pipeline_config
WHERE src_tbl IN ('ref_dictionary_amenities', 'ref_dictionary_place_type', 'slv_ref_dictionary_amenities')
   OR trg_tbl IN ('slv_poi_amenity', 'gld_srv_poi_amenity', 'slv_poi_entity_non_enrich',
                  'gld_enr_poi_info', 'gld_srv_poi_info', 'gld_init_srv_poi_amenity', 'gld_init_srv_poi_info')
ORDER BY pl_name, trg_tbl, src_tbl;

-- (1b) Dòng cạnh wm_e__ của các bảng đích trên.
SELECT watermark_id, src_tbl, trg_tbl, status, last_src_version, last_src_table_id, last_success_at, updated_at
FROM dbo.ctrl_mng_watermark
WHERE watermark_id LIKE 'wm[_]e[_][_]%'
  AND trg_tbl IN ('slv_poi_amenity', 'gld_srv_poi_amenity', 'slv_poi_entity_non_enrich',
                  'gld_enr_poi_info', 'gld_srv_poi_info', 'gld_init_srv_poi_amenity', 'gld_init_srv_poi_info')
ORDER BY trg_tbl, src_tbl;

-- (1c) Khóa luồng.
SELECT watermark_id, status, lock_exec_id, lock_at, last_run_id, updated_at
FROM dbo.ctrl_mng_watermark
WHERE watermark_id LIKE 'wm[_]flow[_][_]%'
ORDER BY watermark_id;

-- ===== Phần 2: SQL endpoint lh_vv_silver =====

-- (2a) Cột thực tế.
SELECT TABLE_NAME, ORDINAL_POSITION, COLUMN_NAME, DATA_TYPE, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo'
  AND TABLE_NAME IN ('slv_poi_amenity', 'slv_poi_entity_non_enrich', 'ref_dictionary_amenities', 'ref_dictionary_place_type')
ORDER BY TABLE_NAME, ORDINAL_POSITION;

-- (2b) Số dòng.
SELECT 'slv_poi_amenity' AS t, COUNT(*) AS n, SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END) AS live_n FROM dbo.slv_poi_amenity
UNION ALL SELECT 'slv_poi_entity_non_enrich', COUNT(*), SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END) FROM dbo.slv_poi_entity_non_enrich
UNION ALL SELECT 'ref_dictionary_amenities', COUNT(*), NULL FROM dbo.ref_dictionary_amenities
UNION ALL SELECT 'ref_dictionary_place_type', COUNT(*), NULL FROM dbo.ref_dictionary_place_type;

-- ===== Phần 3: SQL endpoint lh_vv_gold =====

-- (3a) Cột thực tế.
SELECT TABLE_NAME, ORDINAL_POSITION, COLUMN_NAME, DATA_TYPE, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo'
  AND TABLE_NAME IN ('gld_srv_poi_amenity', 'gld_init_srv_poi_amenity', 'gld_enr_poi_info',
                     'gld_srv_poi_info', 'gld_init_srv_poi_info')
ORDER BY TABLE_NAME, ORDINAL_POSITION;

-- (3b) Số dòng.
SELECT 'gld_srv_poi_amenity' AS t, COUNT(*) AS n, SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END) AS live_n FROM dbo.gld_srv_poi_amenity
UNION ALL SELECT 'gld_init_srv_poi_amenity', COUNT(*), NULL FROM dbo.gld_init_srv_poi_amenity
UNION ALL SELECT 'gld_enr_poi_info', COUNT(*), SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END) FROM dbo.gld_enr_poi_info
UNION ALL SELECT 'gld_srv_poi_info', COUNT(*), SUM(CASE WHEN deleted_at IS NULL THEN 1 ELSE 0 END) FROM dbo.gld_srv_poi_info
UNION ALL SELECT 'gld_init_srv_poi_info', COUNT(*), NULL FROM dbo.gld_init_srv_poi_info;
-- Nếu một bảng không có cột deleted_at thì báo lỗi; thay dòng đó bằng COUNT(*), NULL và ghi chú.
