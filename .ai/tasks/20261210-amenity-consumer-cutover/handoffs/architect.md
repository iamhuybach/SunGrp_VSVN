# Architect handoff: 20261210-amenity-consumer-cutover

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261210-amenity-consumer-cutover --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261210-amenity-consumer-cutover/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

The first non-blank line is `RESULT: PASS` or `RESULT: EVIDENCE_REQUIRED`. Cover: scope, non-goals, invariants, state ownership, grain and keys, ordering, transaction and commit boundaries, idempotency, concurrency, retry and recovery, partial failure, observability, security, rollout, rollback and forward recovery, implementation plan, and verification. Compare material alternatives and explain the selected trade-off. Write a section that does not apply as one line: `Not applicable: <reason>`.

Size: for `low` or `medium` risk, keep the document under 25 KB, excluding `FILE:` blocks. For `high` or `critical` risk, use the space the failure analysis needs, without repeating the request or the evidence.

Files that Main must save verbatim go in blocks: a line `FILE: <repo-relative path>`, the exact content, then a line `END_FILE`. Every path must be in `scope.files`.

## Main brief contract

Return a separate Main brief, at most 14,000 characters, in English. It is the only part Main reads by default. Use `###` headings only, in this order:

1. `Decision`: at most 5 lines.
2. `Invariants Main must preserve`: at most 10 testable bullets.
3. `Edit list`: table `# | file | anchor (cell id, function, or heading) | change | done-when`, one row per anchor.
4. `Order and stop points`: numbered; mark each stop for evidence or a user decision.
5. `Tests and verification`: exact test names and commands.
6. `Read only if needed`: full-document headings mapped to the edit rows they justify.

Do not restate the request or the evidence in the brief. Code longer than 15 lines goes in the full document under a heading the edit list references.

If evidence is missing, list exact probes and the decisions each one blocks. Do not implement code, update task state, or fill gaps with assumptions.

## Generated context pack

`vv.py` generated this block. Do not re-read the task state, request, decision ledger, or task file list it covers.

# Context 20261210-amenity-consumer-cutover | phase=triage

## STATE

id: 20261210-amenity-consumer-cutover
title: Amenity consumer cutover, steps 5-8
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: stateful_logic, retry_recovery, partial_failure, transaction_boundaries, event_ordering, idempotency, cross_system, cross_state_impact, design_tradeoffs, data_model_change, runtime_proof_required, data_evidence_required
gates: evidence=pass, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: state-correctness-reviewer, spark-runtime-reviewer, sql-data-reviewer, fabric-pipeline-reviewer, api-contract-reviewer, jpa-performance-reviewer
open findings: none
exceptions: EX-MAIN main claude-opus-5-5 medium 2026-12-09
scope.files:
- notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb
- notebooks/NB_SLV_POI_AMENITY.ipynb
- notebooks/NB_GLD_SRV_POI_AMENITY.ipynb
- notebooks/NB_ENR_POI_INFO.ipynb
- notebooks/NB_GLD_SRV_POI_INFO.ipynb
- notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb
- notebooks/NB_SETUP_GLD_INIT_DDL.ipynb
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- notebooks/NB_CREATE_DDL.ipynb
- notebooks/NB_SETUP_POI_ENTITY.ipynb
- notebooks/NB_SETUP_POI_AMENITY.ipynb
- sql/postgres/gld_srv_serve.pg.sql
- tests/test_srv_poi_serving_contract.py
- tests/test_enr_poi_contract.py
- tests/test_gld_init_legacy_poi_sandbox_contract.py
- tests/test_initial_ddl_contract.py
- tests/test_legacy_gold_poi_init_contract.py
- tests/test_pm_master_ingest_contract.py
- tests/test_poi_amenity_contract.py
- tests/test_poi_entity_contract.py
- tests/test_poi_media_amenity_contract.py
- docs/context/mapping_gld_srv_poi_amenity.md
- docs/context/mapping_gld_srv_poi_info.md

## VALIDATION

PASS

## RESUME

# Resume

## Status
`waiting_evidence`. Main under EX-MAIN (Claude Code, `claude-opus-5-5`, `medium`).

## Done this session
- Created task, EX-MAIN, classification D-02; probes P01-P03.
- Saved results: `evidence/results/p01_v5.txt` (V5 PASS), `p02_v7.txt` (V7 open: only (B)), `p03_state.txt` (PASS except `enr.gld_enr_poi_info` columns).
- Ledger rows EV-V5, EV-V7, EV-P03 in `decision.md`. Added P04.
- `vv.py validate` not rerun after these edits (Bash hook blocked by working-directory change); run it first next turn.

## Next action
- Evidence done: P04 saved, D-04 defers P02 (A), (C) to T3, `gates.evidence: pass`, signal `data_model_change` added, `handoffs/author-input.md` written.
- From repo root (never `cd` into the task folder: the git_guard hook path is relative):
  `python scripts/vv.py validate 20261210-amenity-consumer-cutover`
  `python scripts/vv.py run-author 20261210-amenity-consumer-cutover --kind model`
  `python scripts/vv.py transition 20261210-amenity-consumer-cutover waiting_architecture`
  `python scripts/vv.py run-gate 20261210-amenity-consumer-cutover`

## Read next
- `evidence/plan.md` (Required probes, Status)
- `decision.md` ledger EV-*
- `docs/context/master-data-amentity/amenity_design.md` §7-§11

## Waiting on
- Main: run-author model, then Architect gate. T3 owns P02 (A), (C).

## REQUEST

# Request

Task `20261210-amenity-consumer-cutover` (T2). Source: user chat, 2026-12-10.

## User outcome

Cutover steps 5-8 of `docs/context/master-data-amentity/amenity_design.md` §11: every consumer listed in §9 "Consumer phải sửa" reads `lh_vv_silver.dbo.slv_ref_dictionary_amenities` (filtered by `is_category`) instead of `ref_dictionary_amenities` and `ref_dictionary_place_type`; the amenity tables move to the new key and columns; `business_category_code` appears on the POI info chain; the two inactive T1 edges are activated; the two legacy init notebooks are rerun; the two old dictionaries are removed last.

## Scope

### In scope

- Consumers (§9): `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, `NB_GLD_SRV_POI_AMENITY`, `NB_ENR_POI_INFO` (cell `36415d3b`), `NB_GLD_SRV_POI_INFO`, `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI`, `NB_SETUP_GLD_INIT_DDL`, `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_POI_ENTITY`, `NB_SETUP_POI_AMENITY`, and the notebook/pipeline tests that pin DDL, seed, edges, or `"dict"`.
- Key and column change: `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`, `gld_init_srv_poi_amenity` to key (`poi_id`, `enum_group_code`, `enum_code`, `lang`) and the §9 column set.
- Add `business_category_code` to `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`, `apps.srv_poi_info` (and the init table of `gld_srv_poi_info`).
- Activate the two inactive edges from T1 (`slv_ref_dictionary_amenities` -> `slv_poi_entity_non_enrich`, -> `slv_poi_amenity`); deactivate the old `ref_dictionary_*` edges.
- Delete `wm_e__` rows of every recreated table; rerun `NB_SETUP_GLD_INIT_LEGACY_POI` and `NB_SETUP_LEGACY_GOLD_POI`; remove `ref_dictionary_amenities` and `ref_dictionary_place_type` last.
- `sql/postgres/gld_srv_serve.pg.sql`, `tests/test_srv_poi_serving_contract.py`.
- `docs/context/mapping_gld_srv_poi_amenity.md`, `docs/context/mapping_gld_srv_poi_info.md` (updated before review).
- `runtime-runbook.md` with rollback and forward recovery for every recreated or removed table.

### Out of scope

- `services/data-serving-service/` (task `poi-amenity-api-enum-fields`, T3).
- Dictionary node, master pipeline, portal (T1, `20261208-amenity-policy-master-ingest`, closed).
- Portal map additions for D-87 backlog (97 fallback POI).

## Acceptance criteria

- Each consumer reads the correct `is_category` condition; sector label follows D-97; unmatched POI get the D-92 fallback.
- New key (`poi_id`, `enum_group_code`, `enum_code`, `lang`); `wm_e__` rows of recreated tables are deleted.
- `runtime-runbook.md` has rollback and forward recovery for every recreated or removed table (`AGENTS.md` §8).
- `docs/context/mapping_gld_srv_poi_amenity.md` and `mapping_gld_srv_poi_info.md` are updated before review.
- `apps.srv_poi_amenity` changes in the same release as the API of task `poi-amenity-api-enum-fields` (T3).
- Runtime results match the T1 S9 reconciliation (`20261208-amenity-policy-master-ingest/evidence/results/r04_step4_compare.md` h5: 97 POI move to fallback, 534 POI move from `other` to a new match).

## Constraints

- No parallel run of old and new dictionaries (D-52).
- Do not edit `services/data-serving-service` (T3).
- V5 and V7 (`amenity_design.md` §11 `[VERIFY]`) must have results before the Architect gate.
- Settled sources, read only: `amenity_design.md`; `.ai/tasks/20261204-amenity-place-type-design-lock/decision.md`; `.ai/tasks/20261208-amenity-policy-master-ingest/decision.md`, `evidence/results/r04_step4_compare.md`, `architecture.md` §5.5.
- Main lane runs under exception `EX-MAIN` (Claude Code, `claude-opus-5-5`, `medium`), see `decision.md`.

## Classification rationale

- Complexity: high. Key and grain change on three amenity tables plus PostgreSQL, column change on four info tables, edge switch in `ctrl_mng_pipeline_config`, `wm_e__` reset, cross-pipeline order (ENR 15M -> GLD 30M -> Copy Job -> API release).
- Risk: high. Stateful recompute and watermark state, cross-system (Fabric, PostgreSQL `apps`, API release coupling), runtime-only proof. Not critical: every recreated table is derived and rebuildable by `RECOMPUTE` from silver; the old dictionaries are removed only after a backup step in the runbook.
- Architecture: required. Table key and grain change; PostgreSQL sync shape changes; edge/orchestration change; cutover order and rollback.
- Evidence: required. V5 (NB_00 behavior for children of a failed node) and V7 (gold -> `apps` transfer carries `deleted_at` and supports the new key) cannot be established from the repository; the transfer job is outside the repo (D-11 of `20261116-enr-lang-destination-from-bronze`). Current runtime schemas, `wm_e__` rows, and active `ref_dictionary_*` edges are needed for the runbook.
- Runtime proof: required (cutover steps 5-8, S9 reconciliation).
- Reviewer routing: `state-correctness-reviewer` (edges, `wm_e__`, cutover order, recovery), `spark-runtime-reviewer` (notebooks, Delta recreate), `sql-data-reviewer` (MERGE keys, joins, grain, PostgreSQL DDL), `fabric-pipeline-reviewer` (edge config, NB_00 DAG), `api-contract-reviewer` (diff touches `sql/postgres/gld_srv_serve.pg.sql`), `jpa-performance-reviewer` (primary key = index change on `apps.srv_poi_amenity`), `risk-gate` (risk high).


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`, vì Grok 4.7 hết quota. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. `models.main.actual` = `claude-opus-5-5`. Ghi ở `task-state.yaml` `exceptions`. | Người dùng duyệt 2026-12-09 (chat 2026-12-10) | 2026-12-10 |
| D-01 | Phạm vi | Cutover bước 5–8 của `amenity_design.md` §11 cho mọi consumer ở §9 "Consumer phải sửa", trừ `services/data-serving-service` (task T3 `poi-amenity-api-enum-fields`). Không chạy song song từ điển cũ và mới (D-52). | `request.md` Scope, Constraints | 2026-12-10 |
| D-02 | Phân loại | complexity `high`, risk `high`, cần architecture, evidence, runtime. Reviewer: state-correctness, spark-runtime, sql-data, fabric-pipeline, api-contract (diff chạm `sql/postgres/gld_srv_serve.pg.sql`), jpa-performance (đổi khóa chính `apps.srv_poi_amenity`), cộng `risk-gate`. Signal `data_model_change` thêm sau khi đủ evidence, trước `run-author --kind model`. | `request.md` Classification rationale; `WORKFLOW.md` §5, §7 | 2026-12-10 |
| D-03 | Evidence trước Architect | Cần P01 (V5), P02 (V7), P03 (trạng thái cạnh, `wm_e__`, cột runtime). Tiêu chí ở `evidence/plan.md`. | `request.md` Constraints; `evidence/plan.md` | 2026-12-10 |
| EV-V5 | V5: node con của node lỗi | ĐẠT. Trên Fabric, node con trực tiếp của node FAILED trong cùng exec không có dòng `ctrl_log_table_run` (runMultiple không khởi động notebook con, NB_00 ghi `NOT_RUN`); không có dòng `SKIPPED` nào trong 90 ngày. Run kết thúc `PARTIAL_FAILED`. Lần RUN kế tiếp chạy lại node lỗi và node con (ENR: 5a752ea7 -> 50f67abb, `slv_poi_amenity` -> `gld_enr_poi_info`). Chưa quan sát node có hai con cùng tầng, và con ở pipeline khác (ghim `last_output_versions`). | `evidence/results/p01_v5.txt` | 2026-12-10 |
| EV-V7 | V7: gold -> `apps` | ĐẠT một phần, theo D-04. (B): theo người dùng, `apps` cùng `n` và `deleted_n` với gold (amenity 122848 / 3; info 60136 / 0), tức Copy Job mang dòng xóa mềm và `deleted_at`. (A) chế độ ghi, cột khóa, ánh xạ cột của Copy Job và (C) index, view, FK, grant, cột thực tế của `apps` chuyển sang task T3. | `evidence/results/p02_v7.txt`; D-04 | 2026-12-10 |
| EV-P03 | Trạng thái trước cutover | ĐẠT (P03 + P04). Cạnh tắt: 63, 66; bật: 130, 131. `gld_srv_poi_amenity` thuộc `PL_VV_TRANS_SLV_TO_GLD_1H`, `gld_srv_poi_info` thuộc `GLD_30M`, `gld_enr_poi_info` thuộc `ENR_15M` ở `lh_vv_gold.enr`: bước 5 phải dừng ba lịch và chờ ba khóa `wm_flow__`. Bảng gold serving chứa dòng legacy (`load_origin`). Cột runtime của bảy bảng đã ghi. | `evidence/results/p03_state.txt` | 2026-12-10 |
| D-04 | V7 (A), (C) | Người dùng: cấu hình Copy Job và đối tượng phụ thuộc trên PostgreSQL (P02 A, C) cung cấp trong task API T3. Task này coi việc đổi `apps.srv_poi_amenity` / `apps.srv_poi_info` và Copy Job là bước gắn với bản phát hành T3 (§11 bước 6); Architect không được giả định chế độ ghi hay cột khóa của Copy Job, phải nêu chúng là điều kiện chặn của bước đó. | Người dùng, chat 2026-12-10 | 2026-12-10 |
| D-05 | Trả lời model-design câu 16 | `live_n` = NULL của `gld_init_srv_poi_amenity`, `gld_init_srv_poi_info` (và hai từ điển cũ) ở P03 (2b)/(3b) là do probe ghi hằng `NULL`, không lọc `deleted_at`; không phải giá trị đo. Không dùng làm số kiểm tra cutover. | `evidence/probes/p03_cutover_state.sql` | 2026-12-10 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## ARCHITECTURE

RESULT: missing
size: 483 bytes

## FILES

- architecture.md | 483 bytes | placeholder
- decision.md | 5837 bytes
- evidence/plan.md | 3056 bytes
- evidence/probes/p01_v5_failed_node_children.sql | 3571 bytes
- evidence/probes/p02_v7_gold_to_apps.md | 4392 bytes
- evidence/probes/p03_cutover_state.sql | 3886 bytes
- evidence/probes/p04_enr_info_columns.sql | 442 bytes
- evidence/probes/README.md | 856 bytes
- evidence/results/p01_v5.txt | 6299 bytes
- evidence/results/p02_v7.txt | 1628 bytes
- evidence/results/p03_state.txt | 13709 bytes
- handoffs/author-input.md | 4141 bytes
- model-design.md | 27100 bytes | large: use toc/show
- request.md | 5313 bytes
- resume.md | 1332 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 2945 bytes

## NEXT

python scripts/vv.py run-gate 20261210-amenity-consumer-cutover

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb (28837 bytes)

[0] markdown id=b1entitymd json=unknown lines=7 | NB_SLV_POI_ENTITY_NON_ENRICH | defs: none
[1] code id=b1entityparam json=unknown lines=8 | p_exec_id = "" | defs: none
[2] code id=b1entityrun json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=b1entityjson json=unknown lines=83 | import json | defs: _first_text, first_child_value, top_level_text
[4] code id=b1entitybuild json=unknown lines=229 | GOOGLE = "google" | defs: _live, _google, pick, _partner, build
[5] code id=b1entityres json=unknown lines=1 | RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_n | defs: none
[6] code id=b1entityexit json=unknown lines=1 | notebookutils.notebook.exit(finish_node(RES)) | defs: none

### notebooks/NB_SLV_POI_AMENITY.ipynb (28533 bytes)

[0] markdown id=d1amenmd json=47-57 lines=4 | NB_SLV_POI_AMENITY | defs: none
[1] code id=d1amenparam json=58-82 lines=8 | p_exec_id = "" | defs: none
[2] code id=d1amenrun json=83-92 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=d1amenmatch json=93-241 lines=140 | import re | defs: resolve_condition, is_legacy_form, match_conditions, legacy_blocks_write, match_coverage, partner_multi_match
[4] code id=d1amenbuild json=242-395 lines=145 | GOOGLE = "google" | defs: _live, _partner_rows, build
[5] code id=d1amenres json=396-405 lines=1 | RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_n | defs: none
[6] code id=d1amenexit json=406-415 lines=1 | notebookutils.notebook.exit(finish_node(RES)) | defs: none

### notebooks/NB_GLD_SRV_POI_INFO.ipynb (28132 bytes)

[0] markdown id=srvinfomd json=unknown lines=12 | NB_GLD_SRV_POI_INFO | defs: none
[1] code id=srvinfoparam json=unknown lines=8 | p_exec_id = "" | defs: none
[2] code id=srvinforun json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=srvinfohours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[4] code id=srvinfobuild json=unknown lines=214 | ENT_COLS = ("poi_id", "poi_name", "source_name", "business_sector", "business_ca | defs: _require, _destination, _rating, _reviews, _cover, _price, build, _text_or_null
[5] code id=srvinfores json=unknown lines=1 | RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_n | defs: none
[6] code id=srvinfoexit json=unknown lines=1 | notebookutils.notebook.exit(finish_node(RES)) | defs: none

### notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb (60054 bytes)

[0] markdown id=gilmd json=3-15 lines=6 | NB_SETUP_GLD_INIT_LEGACY_POI | defs: none
[1] code id=gilparams json=16-32 lines=3 | p_mode = "PLAN" | defs: none
[2] code id=gillib json=33-47 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=gilconst json=48-80 lines=19 | import re | defs: none
[4] code id=gilhours json=81-193 lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=gilpure json=194-329 lines=122 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=gilmain json=330-958 lines=615 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, _legacy_change_predicate, write_insert_only, _j

### notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb (63126 bytes)

[0] markdown id=lgpmd json=unknown lines=5 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=unknown lines=3 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=unknown lines=16 | import re | defs: none
[4] code id=lgphours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=unknown lines=122 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=lgpmain json=unknown lines=615 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j

### notebooks/NB_SETUP_INITIAL_DDL.ipynb (244884 bytes)

[0] markdown id=init_md json=3-10 lines=7 | NB_SETUP_INITIAL_DDL | defs: none
[1] code id=init_param json=11-28 lines=1 | p_apply = "false" | defs: none
[2] code id=init_run json=29-43 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=init_tables json=44-775 lines=718 | PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCo | defs: _q, create_sql, schema_diff
[4] code id=init_cfg_partner json=776-790 lines=535 | TABLE_CONFIGS = [ | defs: none
[5] code id=init_cfg_3p json=791-988 lines=184 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _off
[6] code id=init_cfg_cms json=989-1046 lines=44 | def _cms_ts(path): | defs: _cms_ts, _cms
[7] code id=init_cfg_enr json=1047-1109 lines=48 | def _enr(path, typ="string", rule=None): | defs: _enr
[8] code id=init_registry_pure json=1110-1124 lines=139 | import re | defs: resolve_type, flatten_table_configs, validate_rows
[9] code id=init_seed_ctrl json=1125-1279 lines=141 | _FL00, _ENR = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00", "PL_VV_TRANS_SLV_TO_ENR_ | defs: none
[10] code id=init_seed_place_type json=1280-1748 lines=455 | import re | defs: validate_seed
[11] code id=init_seed_amenity json=1749-2053 lines=291 | import re | defs: amenity_keys, amenity_code, amenity_seed_rows, validate_seed
[12] code id=init_plan json=2054-2215 lines=148 | import json | defs: _missing, _dup_keys, _target_dup_keys
[13] code id=init_ddl json=2216-2230 lines=20 | def _create_enr_schema(): | defs: _create_enr_schema, _create
[14] code id=init_seed_write json=2231-2424 lines=180 | PC_FQ = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config" | defs: _merge_pipeline_config, _merge_watermark, _merge_registry, _merge_place_type, _merge_amenities, _apply_seed
[15] code id=init_verify json=2425-2439 lines=30 | verify_errors = [] | defs: none
[16] code id=init_exit json=2440-2454 lines=7 | summary = { | defs: none

### notebooks/NB_CREATE_DDL.ipynb (546665 bytes)

[0] markdown id=b0b1203a-7c40-48bf-bfc9-7b29d7064bdc json=unknown lines=6 | NB_CREATE_DDL — 7 bảng control `lh_vv_ctrl.dbo` | defs: none
[1] markdown id=b7e4c1a0-6f28-4d3e-9a15-2c8d0e4f6a91 json=unknown lines=4 | Ghi chú migration 08/10 | defs: none
[2] markdown id=d20a367e-98da-4b91-9237-dd2b2cebfeae json=unknown lines=1 | Tạo bảng ctrl_mng_pipeline_config | defs: none
[3] code id=80154b61-ea1a-415b-834c-3c07d689d036 json=unknown lines=108 | %%sql | defs: none
[4] markdown id=<none> json=unknown lines=5 | Reset silver (DROP/DELETE) không nằm trong luồng tạo bảng. | defs: none
[5] code id=502cd242 json=unknown lines=40 | %%sql | defs: none
[6] markdown id=a0c11600-5f15-4ec4-ab3b-cd590b5ce6a8 json=unknown lines=1 | Tạo bảng ctrl_mng_watermark | defs: none
[7] markdown id=e80b9799-8de0-4319-8c62-be8096d373c8 json=unknown lines=11 | **[SỬA 03/10] Bỏ cell MERGE watermark từ `lh_vv_bronze.partner.brz_watermark`**  | defs: none
[8] code id=3ea73e14-6a1f-42a5-b960-34123b0a3fc4 json=unknown lines=51 | %%sql | defs: none
[9] markdown id=ed3d2dc0-d9f4-4cd7-b5aa-5e65afb7aca0 json=unknown lines=1 | Tạo bảng ctrl_cfg_schema_registry | defs: none
[10] code id=d06c9671-6b88-4afa-97a8-d028f6b9e936 json=unknown lines=30 | CONFIG_TABLE = "lh_vv_ctrl.dbo.ctrl_cfg_schema_registry" | defs: none
[11] code id=28e2be98-7f9a-41d5-b7f8-b4d4a5baf5ff json=unknown lines=535 | TABLE_CONFIGS = [ | defs: none
[12] code id=0f228dc1-7bc8-4ed2-a10f-e6125a806e83 json=unknown lines=186 | from pyspark.sql.types import ( | defs: resolve_type, flatten_table_configs, validate_rows, seed_registry, show_registry
[13] markdown id=7517dd85-f292-4361-9d9d-6bad3f2e4f34 json=unknown lines=4 | **[THÊM 03/10 - 3P] Seed registry nguồn 3rd-party `brz_3rd_crawler_poi_stream`** | defs: none
[14] code id=e9c137c5-c9fc-4f8f-a925-bc511cfd71a7 json=unknown lines=184 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _off
[15] code id=0271d481-4188-43ab-8cb4-03acd3452550 json=unknown lines=5 | seed_registry(TABLE_CONFIGS_3P, "lh_vv_bronze.dbo", "brz_3rd_crawler_poi_stream" | defs: none
[16] markdown id=5c2996a4-3ddc-4924-8645-c0cc545cdd63 json=unknown lines=1 | Tạo các bảng log & debug | defs: none
[17] code id=7dad05d9-20f0-4ab4-af1e-dec1dfe5d8cb json=unknown lines=127 | %%sql | defs: none
[18] code id=ea524452-c135-4ef4-b4a8-3a076fa67ee7 json=unknown lines=22 | GOLD_LOG_COLUMNS = ( | defs: none
[19] markdown id=de14c4c2-7925-4582-b080-8b0a660fb99c json=unknown lines=1 | Kiểm tra cấu hình | defs: none
[20] code id=6e95fc60-2ef9-47af-a250-95844179c188 json=unknown lines=71 | %%sql | defs: none
[21] code id=5784a286-d45c-4be8-8223-5a43800b6e2b json=unknown lines=17 | %%sql | defs: none
[22] markdown id=enrddlmd json=unknown lines=3 | [THÊM 13/10] Gold enr và cạnh PL_VV_TRANS_SLV_TO_ENR_15P | defs: none
[23] code id=enrddlpy json=unknown lines=130 | PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCo | defs: _ddl, _expected_type
[24] markdown id=nonenrmd json=unknown lines=1 | [THÊM 19/10] 20261019-poi-entity-non-enrich | defs: none
[25] code id=nonenrpy json=unknown lines=64 | import re | defs: category_group, with_category_group
[26] markdown id=dictseedmd json=unknown lines=1 | [THÊM 20/10] 20261020-dictionary-seed-from-mapping | defs: none
[27] code id=dictseedpy json=unknown lines=37 | AM_FQ = "lh_vv_silver.dbo.ref_dictionary_amenities" | defs: none
[28] markdown id=entwebmd json=unknown lines=1 | [THÊM 20/10] 20261020-entity-drop-op-cols-add-website | defs: none
[29] code id=entwebpy json=unknown lines=102 | CFG = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config" | defs: lock_is_free
[30] markdown id=amenpnmd json=unknown lines=7 | [THÊM 18/11] 20261118-amenity-poi-id-align | defs: none
[31] code id=amenpnpy json=unknown lines=140 | import uuid | defs: _refresh_lock, _edges
[32] markdown id=enrinfomd json=unknown lines=1 | [THÊM 21/10] 20261021-refresh-gld-enr-poi-info | defs: none
[33] code id=enrinfopy json=unknown lines=213 | import uuid | defs: _schema, _create
[34] markdown id=mvpoimd json=unknown lines=1 | [THÊM 21/10] 20261021-move-poi-nodes-enr-15p-cleanup | defs: none
[35] code id=mvpoipy json=unknown lines=220 | import uuid | defs: _names, _n, _node_edges, _info_edges
[36] markdown id=enrflagmd json=unknown lines=1 | [THÊM 22/10] 20261022-enr-landing-and-gld-flags | defs: none
[37] code id=enrflagpy json=unknown lines=253 | import uuid | defs: _want, _schema, _create_sql, _missing_flags, _add_flags, _edge_rows
[38] markdown id=ohpassmd json=unknown lines=1 | [THÊM 23/10] 20261023-entity-opening-hours-passthrough | defs: none
[39] code id=ohpasspy json=unknown lines=190 | import uuid | defs: _rows, _active, _refresh_lock, _column
[40] markdown id=peholmd json=unknown lines=1 | [THÊM 23/10] 20261023-entity-phone-email-holiday | defs: none
[41] code id=peholpy json=unknown lines=50 | ENTITY_FQ = "lh_vv_silver.dbo.slv_poi_entity_non_enrich" | defs: _fields, _issues
[42] markdown id=srvpoimd json=unknown lines=5 | [THÊM 24/10] 20261024-gld-srv-poi-from-mapping | defs: none
[43] code id=srvpoipy json=unknown lines=205 | import uuid | defs: _want, _schema, _create_sql, _edge_rows, _refresh_lock
[44] markdown id=srvratemd json=unknown lines=5 | [THÊM 26/10] 20261025-gld-srv-poi-info-rating-review | defs: none
[45] code id=srvratepy json=unknown lines=167 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[46] markdown id=mediaddlmd json=unknown lines=3 | [THÊM 26/10] 20261025-poi-media-and-srv-amenity | defs: none
[47] code id=mediaddlpy json=unknown lines=186 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock, _create_sql
[48] markdown id=amenddlmd json=unknown lines=5 | [THÊM 26/10] 20261025-poi-media-and-srv-amenity | defs: none
[49] code id=amenddlpy json=unknown lines=178 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock, _create_sql
[50] markdown id=plcadmd json=unknown lines=4 | [THÊM 26/10] 20261026-pl-name-cadence-suffix | defs: none
[51] code id=plcadpy json=unknown lines=240 | import uuid | defs: _n, _lock_rows, _refresh_lock, _issues
[52] markdown id=mlexpmd json=unknown lines=2 | [THÊM 26/10] 20261026-add-poi-multi-lang-experience | defs: none
[53] code id=mlexppy json=unknown lines=138 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[54] markdown id=srvrevmd json=unknown lines=3 | [THÊM 27/10] 20261026-gld-srv-poi-review | defs: none
[55] code id=srvrevpy json=unknown lines=195 | import uuid | defs: _want, _schema, _edge_rows, _create_sql, _refresh_lock
[56] markdown id=rvi18nenrmd json=unknown lines=3 | [THÊM 04/11] 20261104-poi-review-src-and-partner-i18n (1/2) | defs: none
[57] code id=rvi18nenrpy json=unknown lines=149 | import uuid | defs: _want, _schema, _edges, _refresh_lock
[58] markdown id=rvi18ngldmd json=unknown lines=3 | [THÊM 04/11] 20261104-poi-review-src-and-partner-i18n (2/2) | defs: none
[59] code id=rvi18ngldpy json=unknown lines=139 | import uuid | defs: _want, _schema, _edges, _refresh_lock
[60] markdown id=mlsrcmd json=unknown lines=3 | [THÊM 04/11] 20261104-gld-srv-multi-lang-i18n-without-enr | defs: none
[61] code id=mlsrcpy json=unknown lines=105 | import uuid | defs: _want, _schema, _refresh_lock
[62] markdown id=cmscfgmd json=unknown lines=3 | [THÊM 08/11] 20261104-extract-cms-raw-data | defs: none
[63] code id=cmscfgpy json=unknown lines=96 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _cms_ts, _cms
[64] markdown id=srvcovermd json=unknown lines=4 | [THÊM 08/11] 20261108-gld-srv-poi-info-cover | defs: none
[65] code id=srvcoverpy json=unknown lines=178 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[66] markdown id=poidestmd json=unknown lines=4 | [THÊM 12/11] 20261112-poi-destination-name-api | defs: none
[67] code id=poidestpy json=unknown lines=152 | import uuid | defs: _want, _schema, _accepted, _anchor, _refresh_lock
[68] markdown id=enrmergemd json=unknown lines=1 | [THÊM 12/11] 20261112-enr-poi-append-to-merge | defs: none
[69] code id=enrmergepy json=unknown lines=163 | import uuid | defs: _release_lock, _refresh_lock, _types, _modes, _run
[70] markdown id=srvactivemd json=unknown lines=4 | [THÊM 16/11] 20261116-srv-poi-info-is-active | defs: none
[71] code id=srvactivepy json=unknown lines=114 | import uuid | defs: _want, _schema, _refresh_lock
[72] markdown id=enrbrzcfgmd json=unknown lines=5 | B3 — cell `enrbrzcfgpy` | defs: none
[73] code id=enrbrzcfgpy json=unknown lines=99 | def _enr(path, typ="string", rule=None): | defs: _enr
[74] markdown id=enrbrzmd json=unknown lines=5 | B2 — cell `enrbrzpy` | defs: none
[75] code id=enrbrzpy json=unknown lines=269 | def plan_rewrite(current, target, renames, drops): | defs: plan_rewrite, should_auto_restore, _touch_locks, _head, _fence, _confirm_skip, rewrite_table, _norm, _take
[76] markdown id=enrgldmd json=unknown lines=5 | B5 — cell `enrgldpy` | defs: none
[77] code id=enrgldpy json=unknown lines=257 | def plan_rewrite(current, target, renames, drops): | defs: plan_rewrite, should_auto_restore, _touch_locks, _head, _fence, _confirm_skip, rewrite_table, _norm
[78] markdown id=legacyidmd json=unknown lines=3 | [THÊM 19/11] 20261119-legacy-gold-poi-init | defs: none
[79] code id=legacyidpy json=unknown lines=122 | import uuid | defs: _want, _schema, _exists, _refresh_lock
[80] markdown id=lgpnamemd json=unknown lines=1 | [THÊM 25/11] 20261125-legacy-init-destination-and-poi-name — thêm `poi_name` STR | defs: none
[81] code id=lgpnamepy json=unknown lines=97 | import uuid | defs: _fields, _exists, _refresh_lock
[82] markdown id=oldpricemd json=unknown lines=4 | [THÊM 26/11] 20261126-gld-srv-old-address-price-story | defs: none
[83] code id=oldpricepy json=unknown lines=221 | import uuid | defs: _want, _fields, _names, _edge_rows, _refresh_lock
[84] markdown id=destportalmd json=unknown lines=3 | [THÊM 26/11] 20261126-legacy-init-enriched-cols-and-dest-portal | defs: none
[85] code id=destportalpy json=unknown lines=205 | import uuid | defs: _proj, _schema, _shape, _plan, _counts, _head, _take, _touch_lock
[86] markdown id=pnl2edgemd json=unknown lines=3 | [THÊM 27/11] 20261127-slv-pn-product-l2-transform | defs: none
[87] code id=pnl2edgepy json=unknown lines=161 | import uuid | defs: _target_edges, _refresh_lock
[88] markdown id=gldprdddlmd json=unknown lines=3 | gld_srv_product_offer | defs: none
[89] code id=gldprdddlpy json=unknown lines=186 | import uuid | defs: _want, _schema, _edge_rows, _gia_han_khoa
[90] markdown id=enrmlnamemd json=unknown lines=3 | [THÊM 30/11] 20261130-enr-ml-poi-name-review-summary | defs: none
[91] code id=enrmlnamepy json=unknown lines=204 | import uuid | defs: _live, _plan, _counts, n, _head, _touch_lock, _guard
[92] markdown id=srvmlrevmd json=unknown lines=3 | [THÊM 30/11] 20261130-enr-ml-poi-name-review-summary | defs: none
[93] code id=srvmlrevpy json=unknown lines=126 | import uuid | defs: _want, _fields, _names, _refresh_lock
[94] code id=pmddlpy json=unknown lines=127 | AMENITY_COLS = [ | defs: _want, _schema, _create_sql
[95] markdown id=pmedgemd json=unknown lines=3 | Cạnh portal master | defs: none
[96] code id=pmedgepy json=unknown lines=195 | import uuid | defs: _want, _schema, _nb_sql, _pair_rows, _gia_han_khoa

### notebooks/NB_SETUP_POI_ENTITY.ipynb (81268 bytes)

[0] markdown id=a1setupmd json=47-58 lines=5 | NB_SETUP_POI_ENTITY | defs: none
[1] code id=a1setupparam json=59-76 lines=1 | p_apply = "false" | defs: none
[2] code id=a1setuprun json=77-91 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=a1setupseed json=92-557 lines=452 | import re | defs: validate_seed
[4] code id=a1setupplan json=558-628 lines=57 | import json | defs: none
[5] code id=a1setupddl json=629-679 lines=37 | spark.sql(""" | defs: none
[6] code id=a1setupmerge json=680-753 lines=60 | def _seed_merge(): | defs: _seed_merge
[7] code id=a1setupedges json=754-956 lines=189 | import uuid | defs: setup_edge_issues, _write_edges
[8] code id=a1setupexit json=957-981 lines=11 | import json | defs: none

### notebooks/NB_SETUP_POI_AMENITY.ipynb (60381 bytes)

[0] markdown id=c1setupmd json=47-56 lines=3 | NB_SETUP_POI_AMENITY | defs: none
[1] code id=c1setupparam json=57-66 lines=1 | p_apply = "false" | defs: none
[2] code id=c1setuprun json=67-76 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=c1setupseed json=77-374 lines=289 | import re | defs: amenity_keys, amenity_code, amenity_seed_rows, validate_seed
[4] code id=c1setupplan json=375-449 lines=66 | import json | defs: _has_col
[5] code id=c1setupddl json=450-534 lines=76 | def _cols(fq): | defs: _cols
[6] code id=c1setupmerge json=535-611 lines=68 | def _seed_merge(): | defs: _seed_merge
[7] code id=c1setupedges json=612-797 lines=177 | import uuid | defs: setup_edge_issues, _write_edges
[8] code id=c1setupexit json=798-818 lines=12 | import json | defs: none

### docs/context/mapping_gld_srv_poi_info.md (22261 bytes)

# Mapping GLD Service POI | L3-L351
## 1. Table: `gld_srv_poi_info` | L5-L351
### 1.1. Xử lý | L9-L31
### 1.6 Grain và địa chỉ đã chốt — 20261116-enr-lang-destination-from-bronze | L32-L41
### 1.2. Field Mapping | L42-L86
### 1.3. Operating Hours Transform | L87-L135
### 1.4. Operating Hours Examples | L136-L325
#### Case 1 | L138-L262
#### Case 2 | L263-L325
### 1.5. Operating Hours Transform — partner | L326-L351
