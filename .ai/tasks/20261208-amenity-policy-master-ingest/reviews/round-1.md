## Manifest

Model: `gpt-5.6-sol`, reasoning `medium`. Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`, `fabric-pipeline-reviewer`. Risk gate: completed.

## Gate verdict: `USER_DECISION`

- `GATE-001` — P1 — `pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json:58`: thiếu dấu phẩy giữa CTE `up` và `pm`, khiến SQL gate lỗi cú pháp và chặn toàn bộ ENR. Thêm `),` trước `pm AS` và test parse/compile SQL.
- `GATE-002` — P1 — `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json:107`; `notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb:116`; `pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json:58`: scalar `MAX(_loaded_at)` có thể bỏ sót commit thứ hai cùng `TriggerTime` khi dictionary chạy xen giữa. Dùng token theo từng input hoặc atomic completion token, kèm test interleaving.
- `GATE-003` — P1 — `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json:128`; `sql/portal/init/portal_master_ddl.pg.sql:41`: CDC dựa vào `updated_at` nhưng DDL không bảo đảm cột này đổi khi Portal cập nhật, nên thay đổi có thể bị bỏ sót vô hạn. Người dùng phải chọn trigger DB, contract BE atomic có bằng chứng, hoặc snapshot/content-aware; giữ D-101 cần chấp nhận rủi ro P1 rõ ràng.
- `GATE-004` — P1 — `notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb:61`: dedup không fail khi `version_conflict > 0` và thiếu tie-break cuối, nên retry có thể chọn nội dung khác nhau. Fail bằng `QualityGateError` hoặc thêm content-hash tie-break với semantics và test deterministic rerun.
- `GATE-005` — P1 — `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json:289`: `translator` nằm trong `sink`, có thể bị Fabric từ chối hoặc bỏ qua mapping. Chuyển nó thành sibling của `source`/`sink` dưới Copy `typeProperties` và sửa contract test.

P2/P3: `2/0`.

Probe: Deploy corrected PM pipeline; run `p_full_reload=true`; capture `Copy_BRZ` output and the three bronze schemas proving `_loaded_at`, `_pipeline_run_id`, and `_watermark_from` map to the intended target columns.
