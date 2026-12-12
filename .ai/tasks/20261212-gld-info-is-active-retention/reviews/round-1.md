## Manifest

Model: `gpt-5.6-sol`, reasoning `medium` — matched. Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`; `risk-gate` completed.

## Gate verdict: `FIX_REQUIRED`

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-001 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9621,9755` | Một source key có nhiều `poi_id` hợp lệ có thể fan-out và đặt `is_active=false` cho POI không liên quan. | Thêm guard G3 fail-closed bảo đảm đúng một `poi_id` phân biệt cho mỗi `(source_id, legacy_ingestion_source)` và test duplicate-map. |
| GATE-002 | P1 | `notebooks/NB_GLD_SRV_POI_INFO.ipynb:279,334`; `notebooks/NB_CREATE_DDL.ipynb:9824` | Self-scan/join định kỳ và `FULL OUTER JOIN` hai version chưa có bằng chứng chịu tải F16, có thể vượt cadence 30 phút hoặc lease 90 phút. | Cung cấp runtime proof có giới hạn; nếu không đạt, materialize/broadcast tập inactive nhỏ và giới hạn version comparison theo candidate keys. |

P2/P3: `0/0`.

Probe: map-cardinality query phải trả 0 dòng; pinned forced `DRY_RUN` và APPLY phải cho node `<30m`, APPLY + post-check `<90m`, không spill/OOM/fetch failure/capacity throttling.
