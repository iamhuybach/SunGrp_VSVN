-- Môi trường: Fabric DEV, SQL endpoint của lh_vv_ctrl. Chỉ đọc, chạy lại được.
-- Mục đích: V5 (amenity_design.md §11). Sau cutover, slv_ref_dictionary_amenities là node cha của
--   slv_poi_entity_non_enrich và slv_poi_amenity. Cần biết trên Fabric thật: khi một node FAILED trong một exec của NB_00,
--   node con (cạnh RECOMPUTE cùng pl_name) có dòng SKIPPED (lib bước 3) hay không có dòng nào (runMultiple không khởi động,
--   collect_outcomes ghi NOT_RUN), và run cuối ở trạng thái nào.
-- Quyết định: Architect dựa vào đây để chốt hành vi khi node từ điển lỗi (consumer không được chạy trên từ điển cũ/nửa vời)
--   và bước kiểm tra của runbook.
-- Đầu ra: ba khối (a), (b), (c). Dán nguyên kết quả. error_message đã cắt 200 ký tự; nếu có dữ liệu cá nhân thì thay bằng <redacted>.

-- (a) Phân bố trạng thái node 90 ngày gần nhất của hai luồng tính lại.
SELECT pl_name, status, COUNT(*) AS n, MAX(started_at) AS last_at
FROM dbo.ctrl_log_table_run
WHERE pl_name IN ('PL_VV_TRANS_SLV_TO_ENR_15M', 'PL_VV_TRANS_SLV_TO_GLD_30M')
  AND started_at >= DATEADD(day, -90, SYSUTCDATETIME())
GROUP BY pl_name, status
ORDER BY pl_name, status;

-- (b) 20 node FAILED gần nhất, mỗi node con trực tiếp (cạnh RECOMPUTE cùng pl_name, kể cả cạnh nay inactive)
--     và trạng thái của node con trong cùng exec. child_status NULL = không có dòng trong exec đó.
WITH f AS (
    SELECT TOP 20 exec_id, pl_name, trg_tbl AS failed_tbl, started_at,
           LEFT(error_message, 200) AS failed_err
    FROM dbo.ctrl_log_table_run
    WHERE status = 'FAILED'
      AND pl_name IN ('PL_VV_TRANS_SLV_TO_ENR_15M', 'PL_VV_TRANS_SLV_TO_GLD_30M')
      AND started_at >= DATEADD(day, -90, SYSUTCDATETIME())
    ORDER BY started_at DESC
),
kids AS (
    SELECT DISTINCT pl_name, src_tbl, trg_tbl
    FROM dbo.ctrl_mng_pipeline_config
    WHERE load_mode = 'RECOMPUTE'
)
SELECT f.exec_id, f.pl_name, f.failed_tbl, f.started_at, f.failed_err,
       k.trg_tbl AS child_tbl,
       ch.status AS child_status,
       LEFT(ch.error_message, 200) AS child_err,
       lr.status AS run_status
FROM f
LEFT JOIN kids AS k
    ON k.pl_name = f.pl_name AND k.src_tbl = f.failed_tbl
LEFT JOIN dbo.ctrl_log_table_run AS ch
    ON ch.exec_id = f.exec_id AND ch.trg_tbl = k.trg_tbl
LEFT JOIN dbo.ctrl_log_run AS lr
    ON lr.exec_id = f.exec_id
ORDER BY f.started_at DESC, k.trg_tbl;

-- (c) Lần chạy kế tiếp sau mỗi exec ở (b): node FAILED và node con có chạy lại không (cạnh không tiến -> tự chạy lại).
--     Mỗi exec FAILED lấy exec RUN kế tiếp của cùng pl_name.
WITH f AS (
    SELECT TOP 20 exec_id, pl_name, trg_tbl AS failed_tbl, started_at
    FROM dbo.ctrl_log_table_run
    WHERE status = 'FAILED'
      AND pl_name IN ('PL_VV_TRANS_SLV_TO_ENR_15M', 'PL_VV_TRANS_SLV_TO_GLD_30M')
      AND started_at >= DATEADD(day, -90, SYSUTCDATETIME())
    ORDER BY started_at DESC
),
nxt AS (
    SELECT f.exec_id AS failed_exec, f.pl_name, f.failed_tbl,
           (SELECT TOP 1 r.exec_id FROM dbo.ctrl_log_run AS r
            WHERE r.pl_name = f.pl_name AND r.run_mode = 'RUN' AND r.started_at > f.started_at
            ORDER BY r.started_at) AS next_exec
    FROM f
)
SELECT n.failed_exec, n.pl_name, n.failed_tbl, n.next_exec, t.trg_tbl, t.status
FROM nxt AS n
LEFT JOIN dbo.ctrl_log_table_run AS t
    ON t.exec_id = n.next_exec
ORDER BY n.failed_exec, t.trg_tbl;
