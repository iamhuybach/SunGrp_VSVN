# Architect handoff: 20261202-portal-master-amenity-place-type

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261202-portal-master-amenity-place-type --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261202-portal-master-amenity-place-type/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261202-portal-master-amenity-place-type | phase=triage

## STATE

id: 20261202-portal-master-amenity-place-type
title: Portal-owned amenity and place-type master data
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=False, runtime_required=True
signals: stateful_logic, retry_recovery, partial_failure, transaction_boundaries, idempotency, distributed_behavior, cross_system, design_tradeoffs, cross_state_impact, runtime_proof_required, data_model_change, deep_reasoning_required
gates: evidence=not_required, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: state-correctness-reviewer, sql-data-reviewer, spark-runtime-reviewer, fabric-pipeline-reviewer, api-contract-reviewer
open findings: none
exceptions: EX-ARCH architect claude-fable-5-2 medium 2026-12-02, EX-AUTHOR author claude-fable-5-2 medium 2026-12-02, EX-PROPOSAL author_proposal claude-fable-5-2 medium 2026-12-02, EX-MAIN main claude-opus-5-5 high 2026-12-02, EX-REVIEW review claude-fable-5-2 medium 2026-12-02
scope.files:
- docs/context/master-data-amentity/amenity_design.md
- docs/context/master-data-amentity/policy_design.md
- docs/context/01_DATA_MODEL.md
- docs/context/03_OPERATOR_GUIDE.md
- docs/context/CTRL_TABLES_CONTEXT.md
- docs/context/mapping_legacy_gold_to_gld_srv.md
- docs/context/mapping_gld_srv_poi_amenity.md
- docs/context/3p-google/mapping_place_type.md
- docs/context/3p-google/mapping_amenities.md
- docs/diagram/VSVN_SLV_GLD_DATA_MODEL.drawio
- notebooks/NB_CREATE_DDL.ipynb
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb
- notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb
- notebooks/NB_SLV_POI_AMENITY.ipynb
- notebooks/NB_SETUP_POI_AMENITY.ipynb
- notebooks/NB_SETUP_POI_ENTITY.ipynb
- local/once/legacy-init-sgr-visitvn-dev.ipynb
- tests/test_enr_poi_contract.py
- tests/test_legacy_gold_poi_init_contract.py
- tests/test_initial_ddl_contract.py
- tests/test_poi_entity_contract.py
- tests/test_poi_amenity_contract.py
- tests/test_poi_media_amenity_contract.py

## VALIDATION

PASS

## REQUEST

# Request

## User outcome

An operator can add or change amenity and place-type master data without editing `ref_dictionary_amenities` or `ref_dictionary_place_type` by hand in Fabric. Master data lives in the Web Portal PostgreSQL database. The portal administration UI is out of scope. This task owns the data model, the path that carries that data into Fabric, and how current Fabric flows keep running after the two dictionary tables change or are replaced.

## Scope

### In scope

- PostgreSQL model for master data on the Web Portal database.
- Fabric landing and transform after portal data arrives.
- A source-to-master map for place type and for amenity raw. The name `amenity_raw` may change when the new name matches the grain and the role. Sources that must remain mappable: partner, google, and any other source that actually participates.
- Change or replacement of `ref_dictionary_amenities` and `ref_dictionary_place_type`, and every affected consumer.
- Silver, gold, seeds, setup notebooks, and serving only as far as current flows must stay correct.

### Out of scope

- Web Portal UI and portal application behavior.
- Source edits during analysis, proposal, model design, and architecture: notebooks, DDL, pipeline JSON, SQL, and schemas.
- Changing the agent system so review `run-gate` runs Claude. `run_review` calls Codex. At the review phase, stop if `run-gate` cannot run `claude-fable-5-2` effort `medium` on the recorded runtime. Do not fall back to `gpt-5.6-sol` and do not edit `scripts/` to bypass that.

## Acceptance criteria

- `problem-analysis.md` states the problem, the cited current state, the gaps, the affected objects, and the open questions.
- `proposal.md` selects one direction, states why the user's draft direction is kept or replaced, and states how flows that use the two dictionary tables are handled.
- `model-design.md` has entities, grain, keys, columns, and lineage from portal PostgreSQL to Fabric tables and to consumers.
- `architecture.md` has a Main brief the implement phase can follow: invariants, state owners, order, idempotency, retry, partial failure, observability, rollback, and required evidence.
- Decisions that are closed sit in `decision.md` → `Quyết định hiện hành`. A decision the user has not accepted stays pending and is not written as closed.
- Implementation starts only after the user accepts the proposal in `decision.md`, and is done by Claude Code `claude-opus-5-5` effort `high` under `EX-MAIN`. This Grok session does not edit source.

## Constraints

- Challenge the user's draft in full. The draft is not accepted.
- Draft files, spelling of the directory `amentity` kept as-is:
  - `docs/context/master-data-amentity/amenity_design.md`
  - `docs/context/master-data-amentity/policy_design.md`
  - `docs/context/master-data-amentity/amentity/*.json`
- The user leans toward: master tables designed and created on Web Portal PostgreSQL; Fabric integration by Copy Data Activity; landed data processed and used to replace `ref_dictionary_amenities` and `ref_dictionary_place_type`, which may be altered to fit the new model.
- `policy_design.md` mixes non-master concepts, including `data_type`, `item_type`, and keys such as `operating_hours` and `holiday_exceptions`. The policy portion may be redesigned. Keep a concept only when it is master data an operator must administer on the portal.
- The user is undecided between many tables and fewer tables. The proposal must choose one option and justify it by grain, keys, data lifecycle, and the cost of adding a master value.
- Apply `AGENTS.md` §7: bronze, silver, and gold lakehouses; gold does not read gold; `poi_id`; prefixes `slv_pn_`, `slv_3p_`, `gld_`; `NB_SETUP_INITIAL_DDL` and `NB_CREATE_DDL`.
- Do not guess data properties. If runtime evidence is missing, the lane verdict is `EVIDENCE_REQUIRED`, the smallest probe goes under `evidence/probes/`, and the task stops. If several options stay equally material, the verdict is `USER_DECISION` and the task stops for the user to choose.
- Do not copy context files into the task. Read large files with `python scripts/vv.py toc` and `python scripts/vv.py show`.
- Approved model overrides are only in `exceptions`. `models.*.expected` and `models.*.effort` stay at system defaults.

## Classification rationale

- Complexity: `high`. The change replaces reference grain across Portal PostgreSQL and Fabric bronze, silver, and gold, with an open split-versus-merge choice and a policy boundary that is not settled.
- Risk: `high`. Replacing the two dictionaries can break current silver and gold flows. Rollback is required. There is no accepted path to irreversible production loss in this planning phase, so the level is not `critical`.
- Architecture: required. Grain, keys, state ownership, and the portal-to-Fabric commit order change, and more than one implementation is viable.
- Evidence: not required at classification. The draft, the JSON summaries, and the repository consumers are the inspection set. A lane sets `EVIDENCE_REQUIRED` if a data property is not in those files.
- Runtime proof: required before merge. Copy and dictionary replacement cannot be accepted from repository inspection alone. No Fabric DEV step runs in this planning session.
- Reviewer routing: `state-correctness-reviewer`, `sql-data-reviewer`, `spark-runtime-reviewer`, `fabric-pipeline-reviewer`, `api-contract-reviewer`. Risk gate is required because risk is `high`. `app-security-reviewer` and `jpa-performance-reviewer` stay off the plan because portal UI and serving-API code are out of scope unless a later accepted design names them.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-EX-ARCH | Model architect | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: architect lane of this task. `models.architect.expected` và `models.architect.effort` giữ mặc định. | Yêu cầu người dùng, EX-ARCH | 2026-12-02 |
| D-EX-AUTHOR | Model author | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: author lane for analysis, model, and runbook of this task. `models.author.expected` và `models.author.effort` giữ mặc định. | Yêu cầu người dùng, EX-AUTHOR | 2026-12-02 |
| D-EX-PROPOSAL | Model proposal | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: proposal lane of this task. `models.author_proposal.expected` và `models.author_proposal.effort` giữ mặc định. | Yêu cầu người dùng, EX-PROPOSAL | 2026-12-02 |
| D-EX-MAIN | Model Main implement | `claude-opus-5-5`, effort `high`, runtime `claude-code`. Phạm vi: implementation and remediation of this task; Grok 4.7 does not write source. Phiên kế hoạch này ghi `models.main.actual: grok-4.7` và không sửa notebook, DDL, pipeline, SQL, schema. | Yêu cầu người dùng, EX-MAIN | 2026-12-02 |
| D-EX-REVIEW | Model review | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: review lane of this task. `models.review.expected` và `models.review.effort` giữ mặc định. Khi tới review, nếu `run-gate` không chạy được model và effort này trên runtime đã ghi thì dừng; không đổi sang `gpt-5.6-sol` và không sửa `scripts/`. | Yêu cầu người dùng, EX-REVIEW | 2026-12-02 |
| D-DRAFT | Hướng nháp master data | Chưa chấp nhận. Bản nháp tại `docs/context/master-data-amentity/` chỉ là đầu vào để Author và Architect tranh luận, gồm tách hay gom bảng, phạm vi policy, tên `amenity_raw`, và Copy Data Activity. | Yêu cầu người dùng | 2026-12-02 |
| D-PROPOSAL | Phương án C | Chờ người dùng chấp nhận. `proposal.md` chọn phương án C: gom master trên Portal, giữ hai bảng `ref_dictionary_*`, CDC cho dòng `partner`, Copy Data Activity chỉ là phương án lùi. Chưa chốt. | proposal.md ## Giải pháp đề xuất | 2026-12-02 |
| D-MODEL | Model design | Chờ người dùng chấp nhận. `model-design.md` mô tả phương án C và đánh dấu tên mới là `[PROPOSED]`. Chưa chốt. | model-design.md ## Scope | 2026-12-02 |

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
- decision.md | 4767 bytes
- evidence/plan.md | 383 bytes | placeholder
- evidence/probes/README.md | 175 bytes | placeholder
- handoffs/author-input.md | 2149 bytes
- model-design.md | 22690 bytes | large: use toc/show
- problem-analysis.md | 38914 bytes | large: use toc/show
- proposal.md | 29145 bytes | large: use toc/show
- request.md | 5693 bytes
- resume.md | 90 bytes | placeholder
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 3959 bytes

## NEXT

python scripts/vv.py run-gate 20261202-portal-master-amenity-place-type

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### docs/context/master-data-amentity/policy_design.md (47477 bytes)

# Thiết kế bảng policy | L1-L502
## 1. Mô hình | L5-L36
## 2. Phạm vi lấy từ file | L37-L77
## 3. Bảng `policy_field` | L78-L96
## 4. Bảng `policy_field_i18n` | L97-L108
## 5. Bảng `policy_enum` | L109-L119
## 6. Bảng `policy_enum_i18n` | L120-L128
## 7. Quy tắc `policy_code` | L129-L143
## 8. Sample bảng mã | L144-L320
### `policy_field`: toàn bộ 108 field | L146-L260
### `policy_field_id` | L261-L278
### `policy_enum`: toàn bộ 21 field có enum | L279-L304
### `policy_enum_id`, `enum` | L305-L320
## 9. Sample bảng nhãn | L321-L450
### `business_category` | L323-L338
### `category_group` | L339-L354
### `policy_group` | L355-L394
### `policy_field` | L395-L422
### `policy` | L423-L450
## 10. Ví dụ dòng đầy đủ: `f_n_b` và `accomodation` | L451-L490
### `policy_field` | L453-L463
### `policy_field_i18n` | L464-L477
### `policy_enum` và `policy_enum_i18n` | L478-L490
## 11. Lưu ý | L491-L502

### docs/context/01_DATA_MODEL.md (37223 bytes)

# 01 — Data Model mới của Visit Vietnam (POI) trên Microsoft Fabric | L1-L408
## 1. Bối cảnh nền tảng | L7-L18
## 2. Nguyên tắc phân tầng (đã chốt) | L19-L35
## 3. Sơ đồ tổng | L36-L75
## 4. Bronze — bảng raw | L76-L253
### Cấu trúc `normalized_payload` | L86-L253
## 5. Silver L1 — extract (đúng cấu trúc nguồn) | L254-L318
### 5.1 Partner `slv_pn_*` (23 bảng, `load_mode = CDC`) | L256-L289
### 5.2 3rd-party `slv_3p_poi_*` (9 bảng trong registry, 9 active, snapshot) | L290-L318
## 6. Silver L2 — tích hợp POI (7 node) | L319-L348
### 6.1 Bảng ref (rule dạng dữ liệu) | L335-L348
## 7. Gold hiện hành (`lh_vv_gold.enr`) | L349-L361
## 8. Định danh | L362-L374
## 9. Model cũ (vẫn chạy song song) và lý do đổi | L375-L384
## 10. Ý nghĩa của model mới | L385-L394
## 11. Hướng sắp tới (chưa làm) | L395-L408

### docs/context/03_OPERATOR_GUIDE.md (83824 bytes)

# Hướng dẫn vận hành nền tảng | L1-L895
## 1. Bảng ctrl | L5-L233
### 1.1 `ctrl_mng_pipeline_config` | L9-L43
### 1.2 `ctrl_mng_watermark` | L44-L75
### 1.3 `ctrl_cfg_schema_registry` | L76-L121
### 1.4 `ctrl_log_run` | L122-L157
### 1.5 `ctrl_log_table_run` | L158-L186
### 1.6 `ctrl_cdc_state` | L187-L203
### 1.7 `ctrl_cdc_reject` | L204-L233
## 2. Data lineage | L234-L580
### 2.1 `gld_enr_poi_info` | L238-L269
### 2.2 `gld_enr_poi_review` | L270-L287
### 2.3 `gld_srv_poi_multi_lang` | L288-L305
### 2.4 `gld_srv_poi_info` | L306-L329
### 2.5 `gld_srv_poi_media_gallery` | L330-L341
### 2.6 `gld_srv_poi_amenity` | L342-L353
### 2.7 `gld_srv_poi_review` | L354-L369
### 2.8 Bảng gold và silver đang ghi | L370-L400
### 2.9 `slv_poi_entity_non_enrich` | L401-L426
### 2.10 `slv_poi_amenity` | L427-L442
### 2.11 `slv_poi_media_info` | L443-L458
### 2.12 Silver L1 | L459-L580
#### 2.12.1 Partner | L463-L518
#### 2.12.2 3rd-party | L519-L546
#### 2.12.3 CMS | L547-L564
#### 2.12.4 Enrichment | L565-L580
## 3. Thêm một field bronze sang silver | L581-L669
### Step 1. Ghi một dòng vào `ctrl_cfg_schema_registry` | L585-L626
### Step 2. Giá trị phải qua được kiểm tra của extract | L627-L642
### Step 3. Chạy notebook extract để thêm cột vật lý | L643-L656
### Step 4. Nạp dữ liệu cũ của cột mới | L657-L669
## 4. Thêm một bảng bronze sang silver | L670-L778
### Step 1. Ghi một dòng `ctrl_mng_pipeline_config` | L674-L707
### Step 2. Ghi mọi cột, kể cả khoá, vào registry | L708-L711
### Step 3. Watermark chỉ khi đây là raw mới | L712-L743
### Step 4. Kiểm tra trước lần ghi dữ liệu | L744-L747
### Step 5. Chạy extract lần đầu | L748-L766
### Step 6. Tắt bảng | L767-L778
## 5. Tham số notebook | L779-L895
### 5.1 `NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV` | L783-L807
### 5.2 `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV` | L808-L830
### 5.3 `NB_00_ORCHES_SLV_TO_ENR` | L831-L838
### 5.4 `NB_00_ORCHES_SLV_TO_GLD` | L839-L895

### docs/context/CTRL_TABLES_CONTEXT.md (50418 bytes)

# CTRL_TABLES_CONTEXT — 7 bảng control `lh_vv_ctrl.dbo` | L1-L608
## 1. Tổng quan | L7-L24
## 2. Quan hệ | L25-L48
## 3. `ctrl_mng_pipeline_config` | L49-L167
### DDL | L54-L73
### Cột | L74-L89
### Dữ liệu hiện có | L90-L157
### Thao tác thường gặp | L158-L167
## 4. `ctrl_mng_watermark` | L168-L262
### DDL | L178-L202
### Cột theo loại dòng | L203-L227
### Ghi chú migration — số đo watermark trước 08/10 tại `lh_vv_bronze.ctrl` (dòng 3P cũ `wm_transform_poi_raw_event`) | L228-L238
### Thao tác thường gặp | L239-L262
## 5. `ctrl_cfg_schema_registry` | L263-L356
### DDL | L268-L292
### Luật cấu hình (lib kiểm tra, sai → `ConfigError` trước khi ghi) | L293-L303
### Dữ liệu hiện có (seed `NB_CREATE_DDL`, cấu hình chốt 04/10 chiều) | L304-L356
## 6. `ctrl_log_run` — 1 dòng / lần chạy notebook (khoá `exec_id`) | L357-L427
### DDL | L361-L401
### Cột khác nghĩa giữa extract và NB_00 | L402-L416
### Ghi chú migration — log đã thấy trước 08/10 tại vị trí control cũ | L417-L427
## 7. `ctrl_log_table_run` — 1 dòng / bảng đích (hoặc node) / lần chạy | L428-L483
### DDL | L430-L483
## 8. `ctrl_cdc_state` — 1 dòng / entity / bảng đích (chỉ extract) | L484-L523
### DDL | L488-L523
## 9. `ctrl_cdc_reject` — 1 dòng / event (hoặc phần tử) lỗi (chỉ extract) | L524-L577
### DDL | L526-L577
## 10. Lịch sử thay đổi (tóm tắt) | L578-L598
## 11. Việc còn lại liên quan ctrl | L599-L608

### docs/context/3p-google/mapping_place_type.md (57521 bytes)

# **1.1 Accommodation** | L1-L23
# **1.2 F&B** | L24-L55
# **1.3 Spa & Wellness** | L56-L77
# **1.4 Shopping & Retail** | L78-L103
# **1.5 Attraction** | L104-L142
# **1.6 Vehicle Rental** | L143-L154
# **1.7. Public POI & Infrastructure (Không thuộc quản lý của Partner)** | L155-L183
# **1.8. Category Group** | L184-L259
# **1.9. Category Group Estimation** | L260-L344
## 1.9.1 Để tính candidate_time_to_spend_minutes | L263-L285
## 1.9.2 Để tính candidate_best_time_code và candidate_best_time | L286-L317
## 1.9.3 deterministic_cost_vnd | L318-L344

### docs/context/3p-google/mapping_amenities.md (27875 bytes)

#### **2.1 accomodation** | L1-L41
#### **2.2 f_n_b** | L42-L86
#### **2.3 attraction** | L87-L122
#### **2.4 shopping_n_retail** | L123-L141
#### **2.5 Tạo danh sách TRUE Amenity** | L142-L155

### notebooks/NB_CREATE_DDL.ipynb (529113 bytes)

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

### notebooks/NB_SETUP_INITIAL_DDL.ipynb (243762 bytes)

[0] markdown id=init_md json=unknown lines=7 | NB_SETUP_INITIAL_DDL | defs: none
[1] code id=init_param json=unknown lines=1 | p_apply = "false" | defs: none
[2] code id=init_run json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=init_tables json=unknown lines=579 | PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCo | defs: _q, create_sql, schema_diff
[4] code id=init_cfg_partner json=unknown lines=535 | TABLE_CONFIGS = [ | defs: none
[5] code id=init_cfg_3p json=unknown lines=184 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _off
[6] code id=init_cfg_cms json=unknown lines=44 | def _cms_ts(path): | defs: _cms_ts, _cms
[7] code id=init_cfg_enr json=unknown lines=48 | def _enr(path, typ="string", rule=None): | defs: _enr
[8] code id=init_registry_pure json=unknown lines=139 | import re | defs: resolve_type, flatten_table_configs, validate_rows
[9] code id=init_seed_ctrl json=unknown lines=133 | _FL00, _ENR = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00", "PL_VV_TRANS_SLV_TO_ENR_ | defs: none
[10] code id=init_seed_place_type json=unknown lines=455 | import re | defs: validate_seed
[11] code id=init_seed_amenity json=unknown lines=291 | import re | defs: amenity_keys, amenity_code, amenity_seed_rows, validate_seed
[12] code id=init_plan json=unknown lines=148 | import json | defs: _missing, _dup_keys, _target_dup_keys
[13] code id=init_ddl json=unknown lines=20 | def _create_enr_schema(): | defs: _create_enr_schema, _create
[14] code id=init_seed_write json=unknown lines=180 | PC_FQ = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config" | defs: _merge_pipeline_config, _merge_watermark, _merge_registry, _merge_place_type, _merge_amenities, _apply_seed
[15] code id=init_verify json=unknown lines=30 | verify_errors = [] | defs: none
[16] code id=init_exit json=unknown lines=7 | summary = { | defs: none

### notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb (64998 bytes)

[0] markdown id=lgpmd json=unknown lines=5 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=unknown lines=3 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=unknown lines=16 | import re | defs: none
[4] code id=lgphours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=unknown lines=127 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, single_payload, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=lgpmain json=unknown lines=628 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j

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

### local/once/legacy-init-sgr-visitvn-dev.ipynb (53828 bytes)

[0] markdown id=lgpmd json=3-14 lines=5 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=15-31 lines=3 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=32-46 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=47-76 lines=16 | import re | defs: none
[4] code id=lgphours json=77-189 lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=190-330 lines=127 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, single_payload, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=lgpmain json=331-892 lines=548 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j
