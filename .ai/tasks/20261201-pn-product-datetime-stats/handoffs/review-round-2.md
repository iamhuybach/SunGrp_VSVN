# Codex review handoff: 20261201-pn-product-datetime-stats, round 2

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

- `GATE-001` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:389` — Repair không kiểm tra gold-flow lock, nên gold pipeline có thể đọc hỗn hợp snapshot trong chuỗi CRTAS. Fix: fail closed khi gold-flow lock khác `NULL`, rồi kiểm tra lại sau khi lấy partner lock và trước write đầu tiên.
- `GATE-002` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:247` — Nhánh `DONE` chạy trước kiểm tra history và pinned-content equality, nên có thể chấp nhận foreign commit sai dữ liệu. Fix: trước `DONE`, xác minh repair-chain ownership, key uniqueness và `exceptAll` hai chiều với pinned expected frame.
- `GATE-003` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:389` — `acquire_lock()` nằm ngoài `try/finally`, nên lỗi ownership read sau UPDATE có thể để lại lock mắc kẹt. Fix: đưa acquisition vào cleanup scope và release theo chính `exec_id`.
- `GATE-004` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:169` — `SELECT * ... collect()` materialize toàn bộ bảng trên driver, có nguy cơ OOM khi plan hoặc post-check. Fix: dùng distributed full-row decoding action nhưng chỉ trả kết quả giới hạn về driver.
- `GATE-005` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:299` — `coalesce(1)` ép mọi CRTAS thành single-partition write, gây bottleneck hoặc OOM trên F16. Fix: giữ source parallelism hoặc chọn partition count có giới hạn dựa trên evidence.
- `GATE-006` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:376` — Registry gate chỉ kiểm tra tổng 18 dòng, nên một key thiếu và một key trùng vẫn có thể pass. Fix: so sánh chính xác multiset chín bảng × hai cột và từ chối duplicate/missing key.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Repair kiểm tra mọi khoá `wm_flow__%` trước khi nhận khoá, sau khi nhận và trước mỗi bảng ghi; khoá khác NULL thì dừng. | |
| GATE-002 | P1 | fixed | `DONE` cần chuỗi commit trên version mong đợi toàn tag của bảng, khoá duy nhất, `exceptAll` hai chiều với khung mong đợi từ version ghim, sidecar sạch, canary đọc được. | |
| GATE-003 | P1 | fixed | `acquire_lock` nằm trong `try`; `finally` nhả theo `exec_id` của chính phiên. | |
| GATE-004 | P1 | fixed | Canary `SELECT *` dùng `toLocalIterator()` thay `collect()` cả bảng. | |
| GATE-005 | P1 | fixed | Bỏ `coalesce(1)`; giữ song song của nguồn. | |
| GATE-006 | P1 | fixed | Registry gate so khớp chính xác tập chín bảng x hai cột, mỗi khoá một dòng. | |

### Files changed since round 1

- notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb | modified
- tests/test_pn_product_ts_contract.py | modified
