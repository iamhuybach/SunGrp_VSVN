## Model và reviewer manifest

- Model: `gpt-5.6-sol`, reasoning: `medium` — khớp yêu cầu.
- Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`, `api-contract-reviewer`, `jpa-performance-reviewer`.
- `risk-gate`: completed.

## Gate verdict

`EVIDENCE_REQUIRED`

GATE-001/002/004/005 và phần implementation của GATE-003 đã được xác nhận resolved; chưa còn lỗi P0/P1 trong code. Runtime proof cho cutover PostgreSQL/API vẫn thiếu.

## P0/P1

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| API-001 | P1 | `sql/postgres/gld_srv_serve.pg.sql:40` | Nếu API mới deploy khi Copy Job mới ghi lại một phần dữ liệu, serving có thể trộn label cũ với code mới hoặc thiếu amenity. | Trước khi deploy API, bắt buộc ba cặp gold/apps có `row_count` và ordered `md5` giống hệt; nếu lệch, full reload bảng lệch hoặc khôi phục `_bak_20261211`, rồi kiểm tra lại. |

P2/P3: `0`.

Probe: `R11-D13` so sánh chính xác `row_count` và ordered `md5` trên keys + toàn bộ cột code/label D-13 + `row_hash` cho gold/apps `info`, `multi_lang`, `amenity`; cả ba cặp phải khớp trước khi deploy API.
