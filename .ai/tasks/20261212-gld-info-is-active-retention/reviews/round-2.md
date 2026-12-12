## Model and reviewer manifest

- Model: `gpt-5.6-sol`, reasoning `medium` — confirmed.
- Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`.
- `risk-gate`: completed.

## Gate verdict

`FIX_REQUIRED`

## P0/P1 findings

- `GATE-001` — P1 — `notebooks/NB_CREATE_DDL.ipynb:9640`; `tests/test_gld_srv_poi_contract.py:1357`: G3 dùng `count(DISTINCT poi_id) > 1`, nên bỏ qua NULL và không fail-closed với mapping `OK` dạng NULL-only hoặc `{P1, NULL}`. Fix: từ chối mọi `poi_id IS NULL`, yêu cầu đúng một `poi_id` non-NULL phân biệt cho mỗi source key, và thêm hai ca NULL vào test.
- `GATE-002` — P1 — `notebooks/NB_GLD_SRV_POI_INFO.ipynb:275,333-335`; `notebooks/NB_CREATE_DDL.ipynb:9837-9838`: broadcast/candidate scoping đã loại thiết kế cũ nhưng hiệu năng F16, repeated scans và two-version reads vẫn chưa được chứng minh trong giới hạn cadence/lease. Fix: cung cấp runtime proof theo probe; chỉ materialize/reuse key set hoặc tối ưu version scans nếu metrics vượt ngưỡng.

## P2/P3

`1 / 0`

## Probe

Chạy pinned DEV forced `DRY_RUN` với Spark UI metrics và thời gian `<30 phút`; chạy authorized `APPLY` với scan metrics, không mất lease và `<90 phút`; lần `APPLY` thứ hai phải cập nhật 0 dòng và không tạo Delta version.
