# Codex review handoff: 20261211-d13-label-code-contract, round 4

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

## Round 3 carry-over

`vv.py` generated this block. Use it instead of opening past review files. Re-check each round-3 P0/P1 against its disposition, then review only the changed files below for regressions caused by the fixes.

### Round 3 P0/P1 findings

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| API-001 | P1 | `sql/postgres/gld_srv_serve.pg.sql:40` | Nếu deploy API sau một chu kỳ Copy Job chỉ hoàn tất một phần, serving có thể trộn label cũ với code mới hoặc thiếu amenity. | Giữ API bị chặn cho tới khi ba cặp gold/`apps` có row count và ordered MD5 giống nhau trên khoá, toàn bộ cột code/label D-13 và `row_hash`; lệch thì full reload hoặc rollback rồi kiểm tra lại. |
| SPARK-001 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9731` | Fabric Delta chưa có bằng chứng hỗ trợ cả `ALTER COLUMN … SET NOT NULL` và rollback `DROP NOT NULL`, nên migration có thể dừng sau khi đã ghi ownership property. | Chạy probe scratch-table trong Fabric DEV; nếu không hỗ trợ, thay bằng schema rewrite có recovery rồi review lại. |
| SQL-001 | P1 | `notebooks/NB_CREATE_DDL.ipynb:9702` | Chưa có bằng chứng bốn cột khoá D-22 đều không chứa `NULL`; nếu có, migration sẽ dừng và schema không hội tụ. | Trước `d20nnpy`, đếm `NULL` cho hai cột silver và `poi_id`/`lang` của gold multi-lang; chỉ chạy khi cả bốn bằng 0. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| API-001 | P1 | (mở, chờ evidence runtime) | Review vòng 2 (`EVIDENCE_REQUIRED`): GATE-001..005 resolved, không còn P0/P1 trong code. Còn thiếu bằng chứng runtime: trước deploy API, ba cặp gold/`apps` (info, multi_lang, amenity) trùng `n` và md5 có thứ tự trên khoá + mọi cột mã/nhãn D-13 + `row_hash`. Runbook bước 10.5 R11-D13 đã mở rộng md5 amenity đủ cột; lệch thì full reload hoặc khôi phục `_bak_20261211`. Đóng khi `r05_phase_b.txt` đạt. | |
| SPARK-001 | P1 | `fixed` | Vòng 3. p08 xác nhận finding: Fabric Delta từ chối `SET NOT NULL` (protocol bảng thật 1/2, `appendOnly`, `invariants`). D-22 đổi sang sửa spec theo bảng; cell `d20nnpy`/`d20rbpy` bỏ, không còn ALTER nullability. | |
| SQL-001 | P1 | `rejected-false-positive` | Vòng 3. Bằng chứng NULL = 0 đã có (`r02_installers.json` `initial_ddl.null_counts`), và sau D-22 mới không còn migration NOT NULL nên điều kiện hội tụ không còn áp dụng. | |

### Files changed since round 3

- notebooks/NB_CREATE_DDL.ipynb | modified
- notebooks/NB_SETUP_GLD_INIT_DDL.ipynb | entered the diff after round 3
- notebooks/NB_SETUP_INITIAL_DDL.ipynb | modified
- tests/test_enr_extract_contract.py | entered the diff after round 3
- tests/test_enr_poi_contract.py | entered the diff after round 3
- tests/test_gld_init_legacy_poi_sandbox_contract.py | modified
- tests/test_gld_srv_poi_contract.py | modified
- tests/test_initial_ddl_contract.py | modified
