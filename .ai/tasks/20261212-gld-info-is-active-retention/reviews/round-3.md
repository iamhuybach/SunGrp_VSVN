## Manifest

- Model: `gpt-5.6-sol`, reasoning `medium` — đúng yêu cầu.
- Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`.
- Risk gate: hoàn tất.

## Gate verdict

`EVIDENCE_REQUIRED`

## P0/P1

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-002 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9837-9842` | Hậu kiểm APPLY đọc hai Delta versions rồi quét target lần nữa; broadcast 1.374 keys chưa chứng minh thời gian `<90m`, spill và peak memory trên Fabric F16, nên có thể lỗi sau khi MERGE đã commit. | Chạy probe read-only đúng query shape trên F16; nếu không đạt ngưỡng thì giảm các snapshot/target scan lặp và đo lại. |

`GATE-001` đã được xác nhận fixed: guard bắt cả mapping NULL-only và `{P1, NULL}`; test tương ứng PASS.

## P2/P3

`0/0`

## Probe

Sau PLAN trong cùng Fabric DEV session, chạy các query read-only tại `9832-9842` với `actkeep_src` và hai version kề nhau `HEAD-1`/`HEAD`; ghi `elapsed_s`, input bytes, shuffle read/write, spill, peak executor memory, failed tasks/stages, OOM, FetchFailed và throttling; pass khi tổng thời gian `<90m`, không lỗi/throttling và không material spill.
