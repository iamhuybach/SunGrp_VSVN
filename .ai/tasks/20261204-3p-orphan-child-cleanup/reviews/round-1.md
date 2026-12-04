## Model và reviewer manifest

- Model: `gpt-5.6-sol`, reasoning: `medium`
- Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer`, `fabric-pipeline-reviewer`
- Risk gate: completed

## Gate verdict

`FIX_REQUIRED`

## P0/P1 findings

- `GATE-001` — P1 — `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:189`, `docs/context/03_OPERATOR_GUIDE.md:551`: Quy trình xoá tuần tự 9 bảng Delta và `ctrl_cdc_state` có thể thất bại một phần hoặc reload rỗng nhưng orphan check vẫn trả 0, khiến operator mở trigger và lan truyền dữ liệu thiếu xuống gold/PostgreSQL. Bổ sung capture version/count trước xoá, tiêu chí completeness định lượng, post-check theo từng bảng/key, xử lý partial failure, rollback/forward recovery và chỉ mở trigger sau khi mọi kiểm tra đạt.

## Lower severity

P2: 1; P3: 0.
