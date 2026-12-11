# Codex review handoff: 20261211-d13-label-code-contract, round 2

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

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-001 | P0 | `notebooks/NB_CREATE_DDL.ipynb:9095` | Rerun coi mọi bảng schema mới không rỗng là `NEW`, nên có thể bỏ qua count/key mismatch sau một lần fill lỗi và giữ trạng thái mất/trùng dữ liệu. | Chỉ trả `NEW` khi count bằng backup và distinct-key bằng count; mismatch phải thành `DRIFT`/invalid và hậu kiểm cuối phải xác nhận lại. |
| GATE-002 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9175`; `notebooks/NB_SLV_POI_AMENITY.ipynb:241` | Multi-column `countDistinct` bỏ tuple chứa NULL, có thể che giấu dữ liệu `category_group*` thiếu hoặc ghép code-label không tồn tại. | Chặn NULL trước khi ghi và dùng distinct null-safe trên `struct(VALUE_COLS)`. |
| GATE-003 | P1 | `sql/postgres/gld_srv_serve.pg.sql:31` | Phase B drop `business_category_code` nhưng có thể để `business_category` cũ chứa label, khiến API mới đọc label như code vô thời hạn nếu Copy Job không full-refresh dòng cũ. | Chuyển dữ liệu trong cùng transaction hoặc full reload nguyên tử trước publish, kèm backup, rollback và forward recovery. |
| GATE-004 | P1 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb:1051` | Label DAG không materialize bị tính lại qua nhiều action và MERGE, tạo rủi ro vượt cadence/SLA trên shared F16. | Persist/materialize một lần, gom metrics, unpersist sau consumer cuối và đo runtime DEV. |
| GATE-005 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9027` | CTAS/count có thể vượt lease nhưng manifest vẫn được ghi mà không kiểm lại lock, cho phép hai migration writer đồng thời. | Gọi `_refresh()` ngay trước manifest `ALTER TABLE` và dừng nếu mất lease. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P0 | `fixed` | Vòng 1. Bỏ sai lệch "`NEW` khi không rỗng": `d13py` ghi TBLPROPERTY đánh dấu fill đã kiểm (count = `vv.bak.rows`, khoá distinct = count) ngay sau fill; `NEW` chỉ khi có dấu khớp manifest backup, không có dấu thì kiểm lại (đạt → ghi dấu; rỗng → `NEW_EMPTY`; lệch → `DRIFT`, dừng); hậu kiểm cuối đòi dấu ở mọi bảng REWRITE. | |
| GATE-002 | P1 | `fixed` | Vòng 1. `countDistinct` nhiều cột bỏ tuple có NULL: silver `d1amenbuild`/`aggregate_conflicts` và pre-check `cg_conflict_n` của `d13py` dùng `countDistinct(F.struct(...))`; `d13py` thêm `cg_null_n` = 0; NULL bị chặn trước khi ghi. Probe P01 thêm `p01_null_n` (đúng probe reviewer yêu cầu, `bad_n = 0`). | |
| GATE-003 | P1 | `fixed` | Vòng 1. DEV `apps` không có cột mã để đổi tại chỗ, nên: backup cả ba bảng `apps.*_bak_20261211`; Copy Job chu kỳ đầu phải ghi lại mọi dòng (full reload hoặc upsert theo khoá sau bước chạy ép đã đổi `row_hash`/`updated_at` mọi dòng); R11-D13 thêm đối chiếu md5 (khoá + mã/nhãn + `row_hash`) gold vs `apps`; API mới chỉ deploy sau khi đạt; không đạt → full reload bảng lệch hoặc RB-3 (RB-3 khôi phục nhãn info từ backup). Sửa header `gld_srv_serve.pg.sql`, runbook bước 10, R11-D13, RB-3, test `test_d13_pg_migration_note_present`. | |
| GATE-004 | P1 | `fixed` | Vòng 1. Legacy multi_lang: persist DataFrame đã gắn nhãn một lần, gom metric vào một aggregate, unpersist sau consumer cuối. Thời gian chạy đo ở runtime DEV (bước 7 runbook). | |
| GATE-005 | P1 | `fixed` | Vòng 1. `d13py`/`d13rbpy` gọi `_refresh()` ngay trước mỗi `SET TBLPROPERTIES` (manifest, dấu fill) và `DROP TABLE`; mất lease thì dừng. | |

### Files changed since round 1

- notebooks/NB_CREATE_DDL.ipynb | modified
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb | modified
- notebooks/NB_SLV_POI_AMENITY.ipynb | modified
- sql/postgres/gld_srv_serve.pg.sql | modified
- tests/test_gld_srv_poi_contract.py | modified
- tests/test_legacy_gold_poi_init_contract.py | modified
- tests/test_poi_amenity_contract.py | modified
- tests/test_srv_poi_serving_contract.py | modified
