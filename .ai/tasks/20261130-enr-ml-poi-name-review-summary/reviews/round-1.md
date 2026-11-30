## Model và reviewer manifest

- Model: `gpt-5.6-sol`, reasoning `medium` — khớp yêu cầu.
- Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer`.
- Risk gate: không chạy; task state ghi `not_required`.

## Gate verdict

`FIX_REQUIRED`

## P0/P1 findings

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| SQL-001 | P1 | `notebooks/NB_CREATE_DDL.ipynb:7475` | `_no_tuple` chỉ kiểm tra `_src_version`, nên row thiếu `_event_processed_at` hoặc `_event_id` vẫn có thể được backfill bằng null-safe match, trái invariant “Null-tuple rows are never backfilled”. | Định nghĩa `_no_tuple` là OR của `isNull()` trên cả `_src_version`, `_event_processed_at`, `_event_id`, đồng thời giữ guard trước mọi write. |
| SQL-002 | P1 | `notebooks/NB_CREATE_DDL.ipynb:7490` | `countDistinct("poi_id", "lang")` bỏ qua row có `lang IS NULL`, khiến uniqueness guard dừng nhầm trên grain nullable `(poi_id, lang)`. | Dùng `countDistinct(struct("poi_id", "lang"))` hoặc đếm `select("poi_id", "lang").distinct()`; nếu giữ code hiện tại thì phải chứng minh `lang` không null. |

P2/P3: 3/0.

Probe: `SELECT COUNT(*) AS null_lang_n FROM lh_vv_silver.dbo.slv_enr_poi_info_multi_lang WHERE lang IS NULL;` — yêu cầu `null_lang_n = 0` nếu chưa sửa SQL-002.
