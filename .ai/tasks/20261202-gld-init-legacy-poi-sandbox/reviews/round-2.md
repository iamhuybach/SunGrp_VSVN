## Review round 2

- Model: `gpt-5.6-sol`, reasoning `medium`
- Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`
- Risk gate: not required
- Verdict: `EVIDENCE_REQUIRED`

### P0/P1

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| SPARK-001 | P1 | `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb:413-440`; `tests/test_gld_init_legacy_poi_sandbox_contract.py:168-190` | Predicate null-safe đã loại `updated_at` và bảo vệ đủ năm serving tables, nhưng test chỉ kiểm tra cấu trúc SQL nên chưa chứng minh no-op `MERGE` trên Fabric không tạo Delta version mới. | Chạy probe DEV với cùng pins hai lần; nếu version vẫn tăng thì short-circuit trước `spark.sql(MERGE)` khi không có insert/change candidate. |

P2/P3: **0**.

Probe: Chụp version và checksum/count `(PK, updated_at)` của cả sáu bảng sau RUN đầu, chạy lại cùng pins, rồi xác nhận mọi version và `updated_at` không đổi, đồng thời `inserted=0`.
