-- Môi trường: Fabric DEV, SQL endpoint lh_vv_gold. Chỉ đọc. Bổ sung P03 (3a): gld_enr_poi_info nằm ở schema enr.
-- Quyết định: DDL rollback và danh sách cột bỏ/thêm của gld_enr_poi_info khớp runtime.
SELECT TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION, COLUMN_NAME, DATA_TYPE, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'enr' AND TABLE_NAME = 'gld_enr_poi_info'
ORDER BY ORDINAL_POSITION;
