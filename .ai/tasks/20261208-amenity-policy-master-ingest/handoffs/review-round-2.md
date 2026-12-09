# Codex review handoff: 20261208-amenity-policy-master-ingest, round 2

You are the VSVN Review Coordinator. Use the project agents in `.codex/agents/`.

Confirm the active model is `gpt-5.6-sol` with `medium` reasoning. Stop and report a model mismatch instead of silently substituting.

Read `architecture.md` when it exists, the open items in `decision.md`, and the implementation diff. Do not read the rest of the repository, past reviews, or evidence files unless one finding depends on a named path.

For round 1, invoke every reviewer named in `review_plan.required_reviewers` independently. Spawn each project custom agent without a full-history fork and without another specialist's findings. For round 2, use the generated round-1 carry-over at the end of this prompt: pass each specialist only the round-1 P0/P1 findings it owns, their dispositions, and the diff of the files listed as changed since round 1 (`git diff -- <path>`, or the file itself when untracked). Invoke `risk-gate` after the specialist results when task state requires it. Risk-gate reads those findings and the diff, not the whole repository.

Specialists are read-only. Do not edit repository files.

Return one short consolidated Markdown report:

1. Model and reviewer manifest.
2. Gate verdict: `PASS`, `FIX_REQUIRED`, `EVIDENCE_REQUIRED`, or `USER_DECISION`.
3. Deduplicated P0/P1 findings: ID, severity, `file:line`, one-sentence failure, one-sentence fix.
4. P2/P3 as a count.
5. One probe line when evidence is missing.

Do not promote style issues to P0/P1. Do not write a repository tour.

## Round 1 carry-over

`vv.py` generated this block. Use it instead of opening past review files. Re-check each round-1 P0/P1 against its disposition, then review only the changed files below for regressions caused by the fixes.

### Round 1 P0/P1 findings

- `GATE-001` — P1 — `pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json:58`: thiếu dấu phẩy giữa CTE `up` và `pm`, khiến SQL gate lỗi cú pháp và chặn toàn bộ ENR. Thêm `),` trước `pm AS` và test parse/compile SQL.
- `GATE-002` — P1 — `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json:107`; `notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb:116`; `pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json:58`: scalar `MAX(_loaded_at)` có thể bỏ sót commit thứ hai cùng `TriggerTime` khi dictionary chạy xen giữa. Dùng token theo từng input hoặc atomic completion token, kèm test interleaving.
- `GATE-003` — P1 — `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json:128`; `sql/portal/init/portal_master_ddl.pg.sql:41`: CDC dựa vào `updated_at` nhưng DDL không bảo đảm cột này đổi khi Portal cập nhật, nên thay đổi có thể bị bỏ sót vô hạn. Người dùng phải chọn trigger DB, contract BE atomic có bằng chứng, hoặc snapshot/content-aware; giữ D-101 cần chấp nhận rủi ro P1 rõ ràng.
- `GATE-004` — P1 — `notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb:61`: dedup không fail khi `version_conflict > 0` và thiếu tie-break cuối, nên retry có thể chọn nội dung khác nhau. Fail bằng `QualityGateError` hoặc thêm content-hash tie-break với semantics và test deterministic rerun.
- `GATE-005` — P1 — `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json:289`: `translator` nằm trong `sink`, có thể bị Fabric từ chối hoặc bỏ qua mapping. Chuyển nó thành sibling của `source`/`sink` dưới Copy `typeProperties` và sửa contract test.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Thiếu dấu phẩy giữa CTE `up` và `pm`. Pipeline Fabric đang chạy là mẫu cú pháp: các CTE nối bằng `),`. Repo giữ khung ARM, `@{pipeline().Pipeline}` và không chép GUID (`test_pipeline_timeouts` cấm `68c81db2-fa14-4fee-91f3-a9f31b1ca2c8`). Thêm `),` trước `pm AS`. Test bắt mẫu CTE dính không có dấu phẩy. | |
| GATE-002 | P1 | fixed | Chọn token theo từng input, không chọn token hoàn tất nguyên tử. `_loaded_at` vẫn là TriggerTime nên hai bảng trong một lần chạy dùng cùng một chuỗi. Metric và cổng ENR nhớ riêng `amenity` và `map`. Test xen: từ điển ghi nhận amenity xong, map commit cùng token, cổng vẫn `PM_MASTER_CHANGED`; so một scalar `MAX` thì không. | |
| GATE-003 | P1 | fixed | D-102. File `sql/portal/patch_pm_updated_at_trigger.pg.sql`. Không sửa `sql/portal/init/portal_master_ddl.pg.sql`. | |
| GATE-004 | P1 | fixed | Tie-break cuối là hash nội dung `_h` DESC. Giữ metric `version_conflict`. Test đảo thứ tự dòng và chạy lại cho cùng một dòng thắng. | |
| GATE-005 | P1 | fixed | `translator` của `Copy_BRZ` là sibling của `source` và `sink` trong `typeProperties`. Contract test sửa theo vị trí đó. | |

### Files changed since round 1

- docs/context/master-data-amentity/amenity_design.md | modified
- docs/context/master-data-amentity/policy_design.md | modified
- docs/context/master-data-amentity/portal_handoff_amenity.md | entered the diff after round 1
- notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb | modified
- pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json | modified
- pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json | modified
- sql/portal/patch_pm_updated_at_trigger.pg.sql | entered the diff after round 1
- tests/test_pm_master_ingest_contract.py | modified
- tests/test_portal_master_seed.py | modified
