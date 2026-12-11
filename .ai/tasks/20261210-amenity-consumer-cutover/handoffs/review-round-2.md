# Codex review handoff: 20261210-amenity-consumer-cutover, round 2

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

- **GATE-001 — P0 — `notebooks/NB_CREATE_DDL.ipynb:8365`**: Fixed-name backups accepted by row count can restore a stale preimage on retry, causing silent data loss. Fix: use an immutable per-attempt manifest and backup identity containing the source Delta table/version and schema hash.
- **GATE-002 — P1 — `notebooks/NB_CREATE_DDL.ipynb:8285`**: Cancellation, kernel death, or release failure can strand committed flow locks permanently. Fix: implement owner-fenced lease expiry/reclaim, attempt every release independently, verify cleanup, and document tested operator recovery.
- **GATE-003 — P1 — `notebooks/NB_CREATE_DDL.ipynb:8359`**: Missing required info/init tables can be skipped, allowing success without the required schema or a recoverable preimage. Fix: fail closed for `gld_srv_poi_info`, require an attempt-specific backup for missing `DROP_ONLY` tables, and explicitly prove any optional init-table state.
- **GATE-004 — P1 — `notebooks/NB_SETUP_POI_ENTITY.ipynb:209`**: Setup MERGEs omit active `SPEC.inputs`—opening hours for entity and both partner service inputs for amenity—causing setup failure or stale outputs. Fix: add every input edge and test exact equality between setup edges and each `NodeSpec`.
- **GATE-005 — P1 — `notebooks/NB_CREATE_DDL.ipynb:8524`**: Dictionary-drop gating selects the latest success nondeterministically when `ended_at` ties. Fix: add a unique monotonic tie-breaker and verify the selected execution started after cutover and pinned the approved dictionary version.
- **GATE-006 — P1 — `sql/postgres/gld_srv_serve.pg.sql:94`**: The new PostgreSQL amenity schema/key is incompatible with the current API entity while `T3_PENDING` disables contract checks. Fix: keep Phase B blocked, integrate T3 atomically, remove the exemption, and restore strict DDL/entity/key/Copy Job assertions.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P0 | `fixed` | D-10 (1): backup `VERSION AS OF` + manifest `vv.bak.*`; kiểm manifest, version, schema trước mọi DROP/ALTER; backup lệch thì dừng. `amcutpy`, `amdictdroppy`; test `test_amcut_backup_manifest`, `test_amdictdrop_cell_contract`; runbook bước 4. | |
| GATE-002 | P1 | `fixed` | D-10 (2): lấy khoá khi NULL hoặc quá hạn 90 phút (quy tắc lib); nhả từng khoá độc lập, kiểm còn khoá; runbook "Gỡ khoá thủ công". Test `test_amcut_lock_release_and_init_tables`. | |
| GATE-003 | P1 | `fixed` | D-10 (3): thiếu `gld_srv_poi_info` thì dừng; bộ init chỉ được vắng trọn vẹn (`init_absent`); bỏ nhánh "bỏ qua ADD COLUMN". | |
| GATE-004 | P1 | `fixed` | D-10 (4): thêm 3 cạnh UPSERT vào `NB_SETUP_POI_ENTITY`, 2 vào `NB_SETUP_POI_AMENITY`; `entity_edges_ok` = 7. Test `test_setup_edges_equal_node_inputs` (bằng đúng `SPEC.inputs`). | |
| GATE-005 | P1 | `fixed` | D-10 (5): xét mọi SUCCESS sau version 0 của bảng consumer mới; không còn `ORDER BY ended_at`. Test `test_amdictdrop_checks_every_post_cutover_success`. | |
| GATE-006 | P1 | `rejected-false-positive` | Theo D-04: `apps` và Copy Job thuộc T3; Phase B chỉ chạy sau S5 (P02 A, C; B-1..B-3), nên DDL PG mới không bao giờ áp dụng khi API cũ còn chạy. `T3_PENDING` tự hết hạn: assert fail ngay khi T3 đổi Java (`architecture.md` §5.10, §15 #26). Người dùng chốt 2026-12-10. | Probe query plan amenity API (`EXPLAIN (ANALYZE, BUFFERS, VERBOSE)`, 100 `poi_id`) chuyển T3. |

### Files changed since round 1

- notebooks/NB_CREATE_DDL.ipynb | modified
- notebooks/NB_SETUP_POI_AMENITY.ipynb | modified
- notebooks/NB_SETUP_POI_ENTITY.ipynb | modified
- tests/test_initial_ddl_contract.py | modified
- tests/test_poi_amenity_contract.py | modified
