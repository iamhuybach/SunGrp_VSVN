## Model và reviewer manifest

- Model: `gpt-5.6-sol`, reasoning `medium` — khớp yêu cầu.
- Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`, `api-contract-reviewer`, `jpa-performance-reviewer`.
- Risk gate: completed.

## Gate verdict: `FIX_REQUIRED`

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-001 | P0 | `notebooks/NB_CREATE_DDL.ipynb:9095` | Rerun coi mọi bảng schema mới không rỗng là `NEW`, nên có thể bỏ qua count/key mismatch sau một lần fill lỗi và giữ trạng thái mất/trùng dữ liệu. | Chỉ trả `NEW` khi count bằng backup và distinct-key bằng count; mismatch phải thành `DRIFT`/invalid và hậu kiểm cuối phải xác nhận lại. |
| GATE-002 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9175`; `notebooks/NB_SLV_POI_AMENITY.ipynb:241` | Multi-column `countDistinct` bỏ tuple chứa NULL, có thể che giấu dữ liệu `category_group*` thiếu hoặc ghép code-label không tồn tại. | Chặn NULL trước khi ghi và dùng distinct null-safe trên `struct(VALUE_COLS)`. |
| GATE-003 | P1 | `sql/postgres/gld_srv_serve.pg.sql:31` | Phase B drop `business_category_code` nhưng có thể để `business_category` cũ chứa label, khiến API mới đọc label như code vô thời hạn nếu Copy Job không full-refresh dòng cũ. | Chuyển dữ liệu trong cùng transaction hoặc full reload nguyên tử trước publish, kèm backup, rollback và forward recovery. |
| GATE-004 | P1 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb:1051` | Label DAG không materialize bị tính lại qua nhiều action và MERGE, tạo rủi ro vượt cadence/SLA trên shared F16. | Persist/materialize một lần, gom metrics, unpersist sau consumer cuối và đo runtime DEV. |
| GATE-005 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9027` | CTAS/count có thể vượt lease nhưng manifest vẫn được ghi mà không kiểm lại lock, cho phép hai migration writer đồng thời. | Gọi `_refresh()` ngay trước manifest `ALTER TABLE` và dừng nếu mất lease. |

P2/P3: **0**.

Probe thiếu evidence: `SELECT count(*) AS bad_n FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities WHERE deleted_at IS NULL AND is_category = false AND (category_group_code IS NULL OR category_group IS NULL);` — yêu cầu `bad_n = 0`.
