# Architect handoff: 20261208-amenity-policy-master-ingest

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261208-amenity-policy-master-ingest --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261208-amenity-policy-master-ingest/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261208-amenity-policy-master-ingest | phase=triage

## STATE

id: 20261208-amenity-policy-master-ingest
title: Portal master amenity and policy ingest, cutover steps 1-4
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: stateful_logic, concurrency, retry_recovery, partial_failure, transaction_boundaries, event_ordering, idempotency, distributed_behavior, cross_system, data_model_change, runtime_proof_required, data_evidence_required
gates: evidence=pass, architecture=pass, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=1, runtime_failure=0
reviewers: state-correctness-reviewer, spark-runtime-reviewer, sql-data-reviewer, fabric-pipeline-reviewer
open findings: none
exceptions: none
scope.files:
- docs/context/02_NAMING_CONVENTION.md
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- notebooks/NB_CREATE_DDL.ipynb
- notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb
- notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb
- pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json
- pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json
- tests/test_initial_ddl_contract.py
- scripts/portal_master_seed/gen_portal_master_seed.py
- sql/postgres/portal_master_seed.pg.sql
- tests/test_pm_master_ingest_contract.py
- tests/test_portal_master_seed.py
- sql/postgres/portal_master_ddl.pg.sql
- docs/context/master-data-amentity/amenity_design.md
- docs/context/master-data-amentity/policy_design.md

## VALIDATION

PASS

## RESUME

# Resume

## Status
implementing. S0 accepted. Evidence pass. Architecture pass.

## Done this session
Added the four seed and test paths to scope.files. Updated naming §1 and §5.2. Added 7 TABLE_SPECS and 4 RECOMPUTE edges in NB_SETUP_INITIAL_DDL. Added pmddlpy CREATE statements in NB_CREATE_DDL. Recorded AD-1..AD-5. Inventory tests for 30 tables and 105 config rows pass.

## Next action
Continue local rows: pmedgepy, NB_SLV_REF_DICTIONARY_AMENITIES, PL_VV_TRANSFORM_PM_TO_SILVER_FL_00, the ENR gate SQL, contract tests, and runtime-runbook.md. Stop at S1 before treating the portal seed SQL as final: portal schema name and hash mode are still unknown (P05).

## Read next
.ai/tasks/20261208-amenity-policy-master-ingest/architecture.md §5.1
.ai/tasks/20261208-amenity-policy-master-ingest/architecture.md §5.3

## Waiting on
Nothing for the local rows above. S1 later: portal DDL for schema name, columns, and whether amenity_hash and policy_hash are generated.

## REQUEST

# Request

## User outcome

Operators change amenity, place type, and policy values on the Web Portal. Those changes reach Fabric bronze and silver L1, and the silver dictionary, without a hand edit in Fabric, without a notebook edit, and without dropping a table.

## Scope

### In scope

Cutover steps 1–4 of `docs/context/master-data-amentity/amenity_design.md` §11:

- Portal seed script D-23 for `amenity`, `amenity_map_source`, and `policy`, including the §13 checks. Policy row shape follows `policy_design.md` §3–§4. The seed is one transaction.
- One Fabric DEV Copy that records Lakehouse types before any `brz_pm_*` or `slv_pm_*` DDL (D-74; §6 and §11 V1–V4).
- DDL for `lh_vv_bronze.dbo.brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy`, `lh_vv_silver.dbo.slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy`, and `slv_ref_dictionary_amenities`, in `notebooks/NB_SETUP_INITIAL_DDL.ipynb` and `notebooks/NB_CREATE_DDL.ipynb`.
- Pipeline `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` for those three portal tables (§6; `policy_design.md` §6). Watermark stays derived from `max(updated_at)` on L1. No `ctrl_mng_watermark` row and no `ctrl_cfg_schema_registry` row.
- Node `NB_SLV_REF_DICTIONARY_AMENITIES` in `PL_VV_TRANS_SLV_TO_ENR_15M` (§7, §10), with `qg_json` metrics including `sector_label_conflicts`. The RECOMPUTE contract and the full-gate hook (V6) are `docs/context/NB_LIB_TRANSFORM_SLV_GLD.md` §4–§5.
- Four new `ctrl_mng_pipeline_config` edges. The two edges from `slv_ref_dictionary_amenities` to `slv_poi_entity_non_enrich` and `slv_poi_amenity` are inactive.
- Step 4 comparison of the new dictionary with the old place-type and amenity dictionaries, left for the user to approve.
- `docs/context/02_NAMING_CONVENTION.md` §1 (`pm` = portal master, D-90) and §5.2 (the three bronze technical columns marked `[PROPOSED]`, D-74).

### Out of scope

- Cutover steps 5–8, including consumer notebooks, gold tables, `apps.srv_poi_*`, and API release (D-17).
- Inactivating edges of `ref_dictionary_amenities` and `ref_dictionary_place_type`.
- `gld_srv_poi_policy` (D-26) and any reader of `slv_pm_policy`.
- Changing D-01..D-97 in `.ai/tasks/20261204-amenity-place-type-design-lock/decision.md`.
- `DROP` of any table.
- Credentials in the pipeline JSON, notebooks, or this repository.
- The `[PROPOSED]` `NB_EXTRACT_POIMGMT_CDC_BRZ_TO_SLV` row in naming §2. D-90 assigns that POI-management proposal a code other than `pm`.

## Acceptance criteria

- The seed script runs the §13 checks in the same transaction. Counts are amenity 1,008, amenity_map_source 812, and policy 504.
- `slv_ref_dictionary_amenities` has 2,436 rows (1,134 with `is_category = true` and 1,302 with `is_category = false`). `qg_json` contains the §10 metrics, including `sector_label_conflicts`.
- V1–V4 and V6 of §11 have results. V2 passes before the first incremental load.
- Consumers are unchanged. The two new consumer edges are inactive. The step 4 comparison is ready for the user to approve.

## Constraints

- Design-lock decisions D-01..D-97 stay as written. A contradiction stops this task at `user_decision`.
- Do not edit consumer notebooks. That work is a later task.
- Credentials stay in the Fabric connection.
- Copy Lakehouse types for `text`, `boolean`, `timestamptz`, and `integer` are unknown until the DEV Copy result is stored. Do not write `brz_pm_*` or `slv_pm_*` DDL before that result.
- Portal PostgreSQL is a different database from the partner source. Do not use the `slv_pn_` prefix (D-05).

## Classification rationale

- Complexity: `high`. The master pipeline owns a derived watermark, a 10-minute overlap, an idle-skip guard, and per-table commit boundaries (§6). The dictionary node orders versions, applies a full gate, quarantines rows, and MERGEs place type and amenity together (§7, §10).
- Risk: `high`. The change is stateful, retried, idempotent only inside the documented boundaries, and crosses the portal and Fabric. It is not `critical`: each boundary reruns, and a lost bronze or L1 copy is recovered with `p_full_reload = true` without touching the dictionary.
- Architecture: required. New table grain and keys, a new pipeline, new orchestration edges, and the dictionary commit boundary.
- Evidence: required. D-74 says the implement task records Copy sink types before DDL. V1–V4 are Copy behaviors. Neither is in the repository, and local checks cannot establish them.
- Runtime proof: required. Acceptance needs the seed counts, the dictionary count, V1–V4, and V6 on Fabric DEV. The literal Copy probe below does not replace the later V2 comparison of portal `max(updated_at)` with L1.
- Reviewer routing: `state-correctness-reviewer` (watermark, partial failure, ordering, idempotency), `spark-runtime-reviewer` (dictionary notebook and V6 hook), `sql-data-reviewer` (DDL, MERGE, grain), `fabric-pipeline-reviewer` (master pipeline and the 15-minute flow). Risk is `high`, so the risk gate is required. No API, security, or JPA reviewer: consumers and `services/data-serving-service` stay unchanged.
- Signal `data_model_change` applies because the task adds tables and columns. `run-author --kind model` waits until the Copy evidence is in `evidence/results/`.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-74 | Kiểu Lakehouse do Copy ghi | Kiểu Lakehouse mà Copy Data Activity ghi ra cho `text`, `boolean`, `timestamptz`, `integer`: task implement chạy một lần copy ở DEV và ghi schema trước khi viết DDL. | `docs/context/master-data-amentity/amenity_design.md` §6 | 2026-12-08 |
| OBS-COPY-1 | Kiểu đã thấy trên `brz_pm_copy_probe` | Spark: `text` → `string`, `boolean` → `boolean`, `timestamptz` → `timestamp`, `integer` → `int`. Ba cột thêm là `string`. SQL endpoint: `varchar`, `bit`, `datetime2` scale 6, `int`, và `varchar` cho ba cột thêm. Mọi cột nullable. Giá trị `c_timestamptz` trên Spark và SQL endpoint là `2026-12-08 02:30:00.123456`. | `evidence/results/p01_copy_sink_contract.txt` | 2026-12-08 |
| OBS-V1 | Overwrite không giữ table id | `Copy_L1` với `tableActionOption` `OverwriteSchema`, source và sink đều Lakehouse, 2 dòng. Id silver trước overwrite `da8eb7c8-47a9-4a47-b695-bb372bb066d9` (0 file). Id sau overwrite `10852ade-9928-4273-b1b8-f136f074fb9e` (2 file). V1 không đạt. | `evidence/results/p01_copy_sink_contract.txt` | 2026-12-08 |
| V1-ACCEPT | Chấp nhận table id mới | Chấp nhận. Mỗi lần Copy overwrite L1 có thể đổi table id. Pipeline vẫn ghi đè theo tên bảng. Người đọc không ghim id cũ qua lần nạp sau. | Người dùng, 2026-12-08 | 2026-12-08 |
| AD-1 | Cột thêm là string | `_loaded_at` và `_watermark_from` giữ `string` theo OBS-COPY-1. `_loaded_at` luôn là `formatDateTime(pipeline().TriggerTime, 'yyyy-MM-ddTHH:mm:ss.ffffffZ')`. `_watermark_from` là literal `lower` hoặc NULL. Chỉ `_pipeline_run_id` dùng additionalColumns. | `architecture.md` §3 câu 1 | 2026-12-08 |
| AD-2 | NOT NULL của từ điển | DDL từ điển `NOT NULL` trên 6 cột khóa, `is_category` và các cột nghiệp vụ còn lại. Cột kỹ thuật nullable. Dòng L1 có PK portal hoặc `updated_at` NULL là lỗi cấu trúc, `QualityGateError`. | `architecture.md` §3 câu 2 | 2026-12-08 |
| AD-3 | DDL pm khớp Copy | DDL `brz_pm_*` và `slv_pm_*` khớp OBS-COPY-1: mọi cột nullable, không `TBLPROPERTIES`, hai tầng cùng danh sách cột. | `architecture.md` §3 câu 4 | 2026-12-08 |
| AD-4 | Khóa đếm quarantine | `qg_json.metrics.quarantined_rows` là object `map_multi_value`, `gg_type_multi_category`, `partner_value_multi_code`. Mỗi số là số dòng output, map × `lang`. | `architecture.md` §3 câu 7 | 2026-12-08 |
| AD-5 | Cổng ENR và metric nạp | Lý do cổng `PM_MASTER_CHANGED`. Metric thêm `l1_max_loaded_at`. | `architecture.md` §3, Main brief | 2026-12-08 |
| SCOPE | Phạm vi cutover | Triển khai bước 1–4 của mục 11. Consumer không đổi. Hai edge mới sang consumer ở trạng thái inactive. S0: bốn path seed và test nằm trong `scope.files` (tách lại vì YAML trước đó dính thành một chuỗi). Thêm `sql/postgres/portal_master_ddl.pg.sql` (vị trí tạm; Architect chốt; không dùng `sql/postgres/gld_srv_serve.pg.sql`), `docs/context/master-data-amentity/amenity_design.md`, `docs/context/master-data-amentity/policy_design.md`. | `amenity_design.md` §11; request; người dùng 2026-12-08 | 2026-12-08 |
| D-98 | Chủ sở hữu DDL portal | Team Data (người dùng) sở hữu thiết kế, DDL và dữ liệu khởi tạo của ba bảng portal PostgreSQL amenity, amenity_map_source, policy. Team Portal quản lý và xử lý dữ liệu sau khi seed (FE/BE sửa dòng); đổi schema phải qua team Data. Quyết định này thay câu "Portal DDL belongs to the Portal team" trong architecture.md, cột chủ sở hữu ở amenity_design.md §1 và phần D-83 nói team Portal quyết cách tính hash. | Người dùng, 2026-12-08 | 2026-12-08 |
| D-99 | Schema portal | `<public \| tên khác>` | Người dùng, 2026-12-08 | 2026-12-08 |
| D-100 | Hash portal | `<generated (GENERATED ALWAYS AS … STORED) \| explicit (seed ghi; Portal BE tự tính khi sửa)>` | Người dùng, 2026-12-08 | 2026-12-08 |
| D-101 | `updated_at` portal | `<trigger BEFORE UPDATE gán now() \| Portal BE gán>` | Người dùng, 2026-12-08 | 2026-12-08 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## ARCHITECTURE

RESULT: PASS
size: 51230 bytes

## FILES

- architecture.md | 51230 bytes | large: use toc/show
- decision.md | 6959 bytes
- evidence/plan.md | 1870 bytes
- evidence/probes/p01_copy_sink_contract.py | 5698 bytes
- evidence/probes/p01_pl_copy_sink_contract.json | 6841 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/p01_copy_brz_activity.json | 367 bytes
- evidence/results/p01_copy_sink_contract.txt | 2286 bytes
- handoffs/architect.md | 31675 bytes | large: use toc/show
- handoffs/author-input.md | 2772 bytes
- model-design.md | 34060 bytes | large: use toc/show
- request.md | 5318 bytes
- resume.md | 990 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 2335 bytes

## NEXT

python scripts/vv.py run-gate 20261208-amenity-policy-master-ingest

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### docs/context/02_NAMING_CONVENTION.md (21357 bytes)

# 02 — Quy ước đặt tên và convention theo Data Model mới | L1-L197
## 1. Lakehouse, schema, tiền tố bảng | L7-L31
## 2. Notebook | L32-L68
### 2.1 Hai notebook DDL: dựng môi trường trống và patch | L51-L68
## 3. Pipeline | L69-L79
## 4. Định danh dòng ctrl | L80-L95
## 5. Tên cột | L96-L145
### 5.1 Hậu tố / tiền tố có nghĩa cố định | L98-L113
### 5.2 Cột kỹ thuật theo tầng | L114-L124
### 5.3 Cột nội bộ trong notebook (không ghi ra bảng) | L125-L145
## 6. Giá trị enum | L146-L170
## 7. Tham số notebook | L171-L180
## 8. Convention code | L181-L197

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

### notebooks/NB_CREATE_DDL.ipynb (534416 bytes)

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
[94] markdown id=pmddlmd json=unknown lines=3 | [THÊM 08/12] 20261208-amenity-policy-master-ingest | defs: none
[95] code id=pmddlpy json=unknown lines=15 | PM_DDL = [ | defs: none

### notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb (137350 bytes)

[0] markdown id=026c3072 json=3-56 lines=47 | NB_LIB_TRANSFORM_SLV_GLD — Thư viện dùng chung cho luồng silver → silver L2 → go | defs: none
[1] code id=9ff87eee json=57-145 lines=75 | import json | defs: none
[2] markdown id=bf3d6ad5 json=146-153 lines=1 | 2. common — thời gian, tham số, log, retry, tên bảng, append | defs: none
[3] code id=649c6944 json=154-305 lines=138 | _LOG_LOCK = threading.Lock() | defs: ConfigError, QualityGateError, utc_now, to_bool, split_csv, short_error, log, is_transient, with_retry, is_identifier, is_fq_name, quote_name, table_exists, table_columns, append_rows, json_dumps, current_notebook_name, cadence_minutes, edge_wm_id, flow_lock_id, require_ctrl_columns
[4] markdown id=10ad924b json=306-321 lines=9 | 3. delta — trạng thái bảng, history, commit đổi dữ liệu, đọc theo version | defs: none
[5] code id=5217686f json=322-426 lines=91 | def table_state(fq: str) -> Optional[dict]: | defs: table_state, table_history, is_data_change, HistoryCache, __init__, changes, read_at, read_current
[6] markdown id=4accd2b3 json=427-440 lines=7 | 4. config / DAG | defs: none
[7] code id=b3673b19 json=441-633 lines=179 | @dataclass(frozen=True) | defs: Edge, src_fq, trg_fq, wm_id, Dag, descendants, node_by_name, load_config_rows, node_owner, build_dag
[8] markdown id=176b794b json=634-650 lines=10 | 5. ctrl — hộp thư cạnh, khoá luồng, run log, table log | defs: none
[9] code id=5cd650fc json=651-934 lines=270 | WM_EDGE_SCHEMA = T.StructType([ | defs: load_edge_wm, edge_status, sql_merge_edge_wm, merge_edge_wm, sql_ensure_lock_row, ensure_lock_row, _lock_expired_sql, read_flow_lock, _update_lock_row, acquire_flow_lock, release_flow_lock, refresh_flow_lock, close_stale_runs, write_run_log, update_run_log, write_node_log, node_logs, last_output_versions
[10] markdown id=191e1851 json=935-966 lines=25 | 6. node — `NodeSpec`, `NodeContext`, QG, MERGE row_hash, `run_node` | defs: none
[11] code id=926a3f9c json=967-1834 lines=854 | @dataclass | defs: NodeSpec, NodeContext, __init__, input, is_empty, current_target, warn, _input_at, changed, _hash_expr, add_row_hash, quality_gate, diff_counts, _diff_counts_flag, target_ddl, ensure_target, _flag_name_ok, reject_deleted_flag, sql_merge_target, persist_schema, merge_target, _write, _resolve_node, choose_append_baseline, append_history_stops, parse_append_marker, _version_unavailable, _align_snapshot, find_append_marker, check_append_schema, _reject_append_build, append_target, _once, execute_append, run_node, finish_node
[12] markdown id=3650f3b1 json=1835-1854 lines=13 | 7. orchestrator — `plan_run`, DAG runMultiple, gom kết quả, tiến cạnh, `orchestr | defs: none
[13] code id=294534d1 json=1855-2138 lines=270 | @dataclass | defs: Plan, plan_run, plan_summary, print_plan, build_run_multiple_dag, collect_outcomes, advance_edges, _validate_orch_params, orchestrate
[14] markdown id=46eb3baf json=2139-2158 lines=13 | 8. build helpers — chuẩn hoá chữ, bỏ dấu, slug, uuid md5, epoch, JSON | defs: none
[15] code id=4938ec32 json=2159-2268 lines=96 | TOAST_SENTINEL = "__debezium_unavailable_value" | defs: _build_unaccent_map, clean_str, norm_text, norm_admin, unaccent, slugify, uuid_md5, epoch_to_ts, json_scalar, json_array_at, json_sorted_array, iso_utc_ts

### docs/context/master-data-amentity/amenity_design.md (72428 bytes)

# Thiết kế master data amenity và place type | L1-L623
## 1. Mô hình | L14-L48
## 2. Phạm vi lấy từ file | L49-L89
## 3. Bảng `amenity` | L90-L116
## 4. Bảng `amenity_map_source` | L117-L156
## 5. Quy tắc `enum_code` | L157-L183
## 6. Luồng nạp Fabric | L184-L224
## 7. Bảng từ điển | L225-L300
## 8. Rule tra cứu | L301-L322
## 9. Bảng hạ nguồn và consumer | L323-L368
## 10. Vận hành | L369-L397
## 11. Cutover và rollback | L398-L422
## 12. Sample | L423-L591
### Giá trị theo nhóm | L425-L461
### Nhãn `business_sector` | L462-L477
### Nhãn `category_group` | L478-L493
### Nhãn `amenity_group` | L494-L511
### `enum_code` và `enum_label` | L512-L529
### Ví dụ dòng đầy đủ của `amenity` | L530-L546
### 18 amenity mới từ key google (D-68 a, D-79, D-81) | L547-L573
### `amenity_map_source`: một ví dụ mỗi `map_type` | L574-L591
## 13. Lưu ý | L592-L623

### docs/context/master-data-amentity/policy_design.md (34775 bytes)

# Thiết kế master data policy | L1-L366
## 1. Mô hình | L9-L30
## 2. Phạm vi lấy từ file | L31-L74
## 3. Bảng `policy` | L75-L101
## 4. Quy tắc `policy_code` | L102-L121
## 5. Sample bảng `policy` | L122-L341
### Field theo nhóm: toàn bộ 108 field | L124-L165
### Field có enum: toàn bộ 21 field | L166-L193
### Nhãn `business_sector` | L194-L209
### Nhãn `category_group` | L210-L225
### Nhãn `policy_group` | L226-L265
### Nhãn `group_policy` | L266-L293
### Nhãn `policy` của giá trị enum | L294-L321
### Ví dụ dòng đầy đủ: `f_n_b` và `accommodation` | L322-L341
## 6. Luồng nạp Fabric | L342-L353
## 7. Lưu ý | L354-L366
