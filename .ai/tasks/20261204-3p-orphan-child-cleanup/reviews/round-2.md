### Model và reviewer manifest

- Model: `gpt-5.6-sol`, reasoning `medium`
- Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer`, `fabric-pipeline-reviewer`
- Risk gate: completed

### Gate verdict: `FIX_REQUIRED`

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:219,224,228`; `docs/context/03_OPERATOR_GUIDE.md:560-563` | Finding cũ phải mở lại vì tài liệu không ghi Delta version của `ctrl_cdc_state`, và rollback chèn snapshot cũ mà không loại bỏ state mới do lần `full_reload` lỗi tạo ra. | Ghi version cùng key/count của state theo `src_tbl`; rollback bằng cách xoá đúng scope, kiểm tra bằng 0, chèn snapshot `AS OF` version đã ghi và đối chiếu chính xác nội dung/count; không `RESTORE` bảng dùng chung. |
| SQL-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:201-208` | `LEFT ANTI JOIN` giữ dòng có `poi_id IS NULL`, nhưng `COUNT(DISTINCT c.poi_id)` bỏ qua NULL nên orphan check có thể trả 0 giả. | Dùng `COUNT(*)` trên kết quả anti join hoặc kiểm tra NULL riêng và yêu cầu cả hai count bằng 0. |
| PIPE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:211`; `docs/context/03_OPERATOR_GUIDE.md:558` | Điều kiện chỉ kiểm tra không còn run `RUNNING`, nên run queued/pending/submitted có thể bắt đầu trong lúc xoá và làm sai snapshot/rollback boundary. | Yêu cầu mọi run liên quan ở trạng thái terminal, huỷ hoặc chờ run chưa terminal và kiểm tra lại quiescence ngay trước mutation đầu tiên. |

P2/P3: `0/0`.
