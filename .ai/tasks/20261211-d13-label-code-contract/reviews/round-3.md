## Model và reviewer manifest

`gpt-5.6-sol`, reasoning `medium` — đã xác nhận. Đã chạy độc lập: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`; `risk-gate` đã hoàn tất.

## Gate verdict

`EVIDENCE_REQUIRED`

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| API-001 | P1 | `sql/postgres/gld_srv_serve.pg.sql:40` | Nếu deploy API sau một chu kỳ Copy Job chỉ hoàn tất một phần, serving có thể trộn label cũ với code mới hoặc thiếu amenity. | Giữ API bị chặn cho tới khi ba cặp gold/`apps` có row count và ordered MD5 giống nhau trên khoá, toàn bộ cột code/label D-13 và `row_hash`; lệch thì full reload hoặc rollback rồi kiểm tra lại. |
| SPARK-001 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9731` | Fabric Delta chưa có bằng chứng hỗ trợ cả `ALTER COLUMN … SET NOT NULL` và rollback `DROP NOT NULL`, nên migration có thể dừng sau khi đã ghi ownership property. | Chạy probe scratch-table trong Fabric DEV; nếu không hỗ trợ, thay bằng schema rewrite có recovery rồi review lại. |
| SQL-001 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9702` | Chưa có bằng chứng bốn cột khoá D-22 đều không chứa `NULL`; nếu có, migration sẽ dừng và schema không hội tụ. | Trước `d20nnpy`, đếm `NULL` cho hai cột silver và `poi_id`/`lang` của gold multi-lang; chỉ chạy khi cả bốn bằng 0. |

P2: 0. P3: 0.

Probe: `PRE-D20: 4 NULL counts = 0; DEV scratch: SET NOT NULL → nullable=false → NULL insert rejected → DROP NOT NULL → nullable=true; POST-PHASE-B: 3 gold/apps pairs có row count và ordered MD5 bằng nhau, lưu PASS vào r05_phase_b.txt.`
