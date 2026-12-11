# Codex review handoff: 20261210-amenity-consumer-cutover, round 3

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

## Round 2 carry-over

`vv.py` generated this block. Use it instead of opening past review files. Re-check each round-2 P0/P1 against its disposition, then review only the changed files below for regressions caused by the fixes.

### Round 2 P0/P1 findings

| Round-1 ID | Status | Basis |
|---|---|---|
| GATE-005 (P1) | Resolved in logic, blocked by GATE-101 | Every SUCCESS after the version-0 cut-off is checked and at least one is required (`:8659-8667`), but the cut-off query itself is the GATE-101 defect. |
| ID | Sev | file:line | Failure | Fix |
|---|---|---|---|---|
| GATE-101 (= SPARK-001) | P1 | `notebooks/NB_CREATE_DDL.ipynb:8626` | `SELECT timestamp FROM (DESCRIBE HISTORY …) WHERE version = 0` puts a Delta command in a subquery, which is expected to raise `ParseException` on Fabric, so `amdictdroppy` would stop in its precheck every time (fail-closed, nothing written) and step 8 could never complete. | Use the DataFrame form already at `:8584` (`spark.sql("DESCRIBE HISTORY …").where("version = 0")`), compare `started_at` against that column instead of `TIMESTAMP '{python datetime}'` (`:8630`), and make `test_amdictdrop_checks_every_post_cutover_success` forbid the subquery form. |
- GATE-101, only if the fix is disputed: in Fabric DEV run `spark.sql("SELECT timestamp FROM (DESCRIBE HISTORY lh_vv_silver.dbo.slv_poi_amenity) WHERE version = 0").show()`. A `ParseException` confirms the finding; a returned row downgrades it to P3.
- `risk-gate` ran after the specialists: FIX_REQUIRED, with a user decision needed inside GATE-102.
| GATE-006 (P1) | Stays rejected for runtime (user decision, D-04) | `T3_PENDING` is narrow and self-expiring (`tests/test_srv_poi_serving_contract.py:146-179`); the new PK keeps leading `poi_id`. The disposition's premise is false for the build/test lane: see GATE-102. |
| GATE-102 (= API-001) | P1 | `sql/postgres/gld_srv_serve.pg.sql:94-108`; `services/data-serving-service/pom.xml:101-106`; `services/data-serving-service/src/test/java/vn/visitvietnam/dataserving/TestcontainersConfiguration.java:19-20` | The service's Testcontainers database loads the canonical PG file, so the new amenity table (no `amenity_raw`/`amenity`) meets the unchanged entity and integration tests, and `mvnw test` is expected to go red on main until T3 merges. | User decides: (a) keep the pre-cutover amenity block in the canonical file and stage the new block in a Phase B file that T3 swaps in, or (b) record in `decision.md` that the Maven lane stays red until T3, with T3 as a merge-order prerequisite; either way correct the GATE-006 disposition text. |
- GATE-102, to confirm the static deduction: `cd services/data-serving-service && mvnw.cmd -q -B test` on the working tree, with Docker up.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-101 | P1 | `fixed` | Vòng 2: `amdictdroppy` `_post_cutover_runs` đọc `spark.sql("DESCRIBE HISTORY …")` dạng DataFrame, mốc = version sớm nhất còn trong log, lọc `ctrl_log_table_run` bằng `F.col("started_at") > F.lit(ts)`; bỏ subquery và TIMESTAMP literal. Test `test_amdictdrop_checks_every_post_cutover_success` cấm `FROM (DESCRIBE` và `TIMESTAMP '`. | |
| GATE-102 | P1 | `accepted-risk` | Người dùng chọn (b) 2026-12-10: file canonical `sql/postgres/gld_srv_serve.pg.sql` mang DDL amenity mới; Testcontainers của `services/data-serving-service` nạp file này nên `mvnw test` dự kiến đỏ tới khi T3 sửa entity/test. Điều kiện: T3 (`poi-amenity-api-enum-fields`) phải merge **trước hoặc cùng** task này lên main; không merge task này một mình. Chưa chạy Maven để xác nhận (suy luận của reviewer). `vv.py verify` chỉ bật lane Maven khi diff chạm `services/`, nên không bắt được lỗi này. | Ràng buộc thứ tự merge với T3; cân nhắc backlog: `vv.py verify` bật Maven khi diff chạm `sql/postgres/`. |
| GATE-006 | P1 | `rejected-false-positive` | Theo D-04: `apps` và Copy Job thuộc T3; Phase B chỉ chạy sau S5 (P02 A, C; B-1..B-3), nên DDL PG mới không bao giờ áp dụng khi API cũ còn chạy. Phạm vi: runtime (`apps`, Copy Job). Lane build/test Maven xem GATE-102. `T3_PENDING` tự hết hạn: assert fail ngay khi T3 đổi Java (`architecture.md` §5.10, §15 #26). Người dùng chốt 2026-12-10. | Probe query plan amenity API (`EXPLAIN (ANALYZE, BUFFERS, VERBOSE)`, 100 `poi_id`) chuyển T3. |

### Files changed since round 2

- docs/context/mapping_gld_srv_poi_amenity.md | modified
- notebooks/NB_CREATE_DDL.ipynb | modified
- notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb | deleted
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb | modified
- tests/test_gld_init_legacy_poi_sandbox_contract.py | modified
- tests/test_initial_ddl_contract.py | modified
- tests/test_legacy_gold_poi_init_contract.py | modified
- tests/test_srv_poi_serving_contract.py | modified
