# Architect handoff: 20261213-gld-gallery-cover-image

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261213-gld-gallery-cover-image --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261213-gld-gallery-cover-image/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261213-gld-gallery-cover-image | phase=triage

## STATE

id: 20261213-gld-gallery-cover-image
title: One cover with an image per POI in gld_srv_poi_media_gallery
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=False, runtime_required=True
signals: stateful_logic, idempotency, partial_failure, transaction_boundaries, cross_state_impact, design_tradeoffs, runtime_proof_required
gates: evidence=not_required, architecture=pass, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=1, runtime_failure=0
reviewers: state-correctness-reviewer, spark-runtime-reviewer, sql-data-reviewer
open findings: none
exceptions: EX-MAIN-COVER main claude-opus-5-5 medium 2026-12-13
scope.files:
- notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb
- tests/test_poi_media_amenity_contract.py
- docs/context/mapping_poi_media_info.md
- docs/context/03_OPERATOR_GUIDE.md

## VALIDATION

PASS

## RESUME

# Resume

## Status
`implementing`. Architecture PASS (2026-12-13). No code changed.

## Done this session
- Task created, Architect gate run. Design: one atomic MERGE with a new optional `NodeSpec.keep_owner_flag` in the shared library. It replaces the node-plus-UPDATE design the user agreed to, because a write after `run_node` can fail after the node is logged `SUCCESS` and is then never retried.

## Next action
1. User decides on the shared library change (`NB_LIB_TRANSFORM_SLV_GLD`), which is outside the scope they approved.
2. On yes: edit list rows 1-21 of the Main brief, in order. Stop if an existing golden SQL test needs editing.
3. User can run `evidence/probes/p01_cover_candidates.py` (read-only) -> `evidence/results/r01_cover_before.json`. Required before the first write.

## Read next
- `architecture.md` `## Main brief`, `## 8. Alternatives`, `## 10. Library contract: keep_owner_flag`.

## Waiting on
- User: library change; `p01` result; runtime window (not between the steps of the is_active runbook).

## REQUEST

# Request

Source: D-26 and D-27 in `.ai/tasks/20261211-d13-label-code-contract/decision.md`; design notes in `.ai/tasks/20261211-d13-label-code-contract/handoffs/cover-fix-request.md` (named for reading). User opened this task on 2026-12-13 ("Đồng ý, mở task").

## User outcome

The serving API returns a cover that has an image whenever the gallery can supply one. The gallery node never marks a row without an image as cover, and its cover is the node image when the node has one; otherwise the legacy cover is the only cover left.

Changed by the user on 2026-12-13 ("Chỉ cần API đúng ảnh"): the table does not have to hold exactly one cover per POI, and the shared library is not changed. A POI with images on both sides may keep two covers (node and `LEGACY_INIT`). The earlier design is kept in `handoffs/architecture-round-1-one-cover.md` for reference only; do not extend it.

## Scope

### In scope

1. `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb`: choose the node cover among silver images with `blob_url`, at most one per POI. `LEGACY_INIT` rows are not read or written.
2. Correct the existing rows once, through a forced node run if the design allows it.
3. Tests in `tests/test_poi_media_amenity_contract.py` (it pins the gallery as a 1-1 copy: `test_node_specs`, `test_gold_copy_one_to_one`).
4. `docs/context/mapping_poi_media_info.md` §2 and `docs/context/03_OPERATOR_GUIDE.md` §2.5.
5. Vietnamese runbook: baseline, deploy, forced run, checks, rerun, rollback.

### Out of scope

- `cover_id` and `cover_blob_url` of `gld_srv_poi_info`; `NB_GLD_SRV_POI_INFO`; `NB_CREATE_DDL`; `docs/context/mapping_gld_srv_poi_info.md` (owned by task `20261212-gld-info-is-active-retention`, uncommitted).
- `NB_LIB_TRANSFORM_SLV_GLD`; any write to `LEGACY_INIT` rows; `NB_SLV_POI_MEDIA_INFO`, silver tables, DDL, pipeline edges, `NB_SETUP_LEGACY_GOLD_POI`, `gld_init_*`.
- `services/data-serving-service` and PostgreSQL. The API requirement (compact and feature take the gallery cover when info has no `cover_blob_url`) goes to T3 through D-13.

## Acceptance criteria

- Node rows (`load_origin` NULL), live: at most one cover per POI; no cover without an image; every POI with a node image has a node cover. "Has an image": `blob_url` not NULL and not blank.
- The cover that practical-info picks (`display_order` NULL last, then `media_id`, over all live covers) has an image for every POI whose node rows have an image or whose legacy cover has one.
- Residual cases that this scope cannot fix are counted, not hidden: legacy cover without an image while another legacy image exists; a legacy cover that wins over a node cover because the node `display_order` is NULL.
- A second forced run changes 0 rows and leaves the same result.
- `LEGACY_INIT` rows that silver does not emit are unchanged in every column. Node rows without `blob_url` stay in the gallery. `gld_srv_poi_info` is unchanged by this task.
- Rollback restores the covers as they were before the first run.
- `vv.py verify` PASS; no P0/P1 review finding.

## Constraints

- Ownership (D-13 I-9): node MERGE never soft-deletes `LEGACY_INIT` rows; legacy writes never change pipeline rows.
- Gold reads no other gold table. A node may read its own target (`NodeContext.current_target`, `NodeSpec.reads_self`).
- `NB_LIB_TRANSFORM_SLV_GLD` is shared by every node. The user chose not to change it (2026-12-13).
- Schedules and Copy Job are paused; D-13 proposes them only after this task and the is_active task pass (D-27). Agents never run Fabric.
- Runtime steps must not interleave with the pinned steps of the is_active runbook. Both use the flow lock of `PL_VV_TRANS_SLV_TO_GLD_30M`.

## Facts already established

- `with_cover` of `NB_SLV_POI_MEDIA_INFO` picks the first row by `display_order` (NULL last), `_pos`, `media_id` and ignores `blob_url`. The gallery node copies silver 1-1. `_pos` is not a silver column.
- `sql_merge_target`: MATCHED updates every `build` column and sets `load_origin` to NULL; unmatched `LEGACY_INIT` rows are untouched; unmatched rows with `load_origin` NULL are soft-deleted. So a legacy row that the node emits once and later stops emitting is lost.
- `legacy_upsert_sql` (media: `claim_null`, `soft_delete`): a legacy RUN rewrites a `LEGACY_INIT` row whose content differs from the source, so it resets a demoted `is_cover`. It takes a NULL-owner row only when `row_hash` is equal.
- Legacy rows carry `media_id`, `poi_id`, `source_name`, `blob_url`, `is_cover`, `is_active`; the other business columns are NULL.
- API: practical-info reads live covers of the gallery ordered by `display_order` NULL last, `media_id`. With two covers it picks the node row today.
- Measured 2026-12-13, gallery v23 (`.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/results/r09b_explain_gld.json`): 55041 POIs with a cover; 21798 with two, always one legacy and one node; in 20505 the node cover has no `blob_url`. At most 1293 POIs can have an image on both sides.
- Not measured: POIs with no image at all; legacy covers without an image; POIs with several legacy images. `evidence/probes/p01_cover_candidates.py` measures them (read-only, not run yet). The design must be correct for any of these counts.

## Proposed design (for the Architect to challenge)

`build` stays a pure function of `slv_poi_media_info`: it recomputes `is_cover` in one window per `poi_id`. Rows with an image come first, then the silver cover (silver used `_pos`, which gold does not have), then `display_order` NULL last, then `media_id`. `is_cover` is true only for the first row and only when it has an image. Other columns stay 1-1. No self-read, no second write.

## Questions the design must answer

1. Whether the API order picks a cover with an image in every case listed in the acceptance criteria, and which cases remain.
2. Quality checks to add to `SPEC` (one node cover per POI, no cover without an image).
3. Effect of a later legacy RUN, and of a node image that disappears.
4. Rollback.
5. Deploy and run order relative to the is_active runbook.

## Classification rationale

- Complexity and risk stay `high` from the first round, so the review plan is unchanged; the change itself is now one stateless node.
- Architecture: required again because the approved design was replaced.
- Evidence: not required up front; the rule must hold for any distribution. p01 is the runtime baseline.
- Runtime proof: required (Fabric DEV).
- Reviewer routing: state-correctness, spark-runtime, sql-data, risk-gate (risk high).


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN-COVER | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. Các lane khác mặc định. Người dùng: "Đồng ý, mở task", trả lời câu hỏi có nêu Claude Code (Opus 5.5, medium) làm Main. | `task-state.yaml` `exceptions` | 2026-12-13 |
| D-01 | Quy tắc cover | Mục tiêu là API trả cover có ảnh. Node chỉ chọn cover trong các ảnh có `blob_url`, tối đa một cover node mỗi POI; node không có ảnh thì không có cover node, còn lại cover legacy. Bảng **không** bắt buộc mỗi POI một cover: POI có ảnh ở cả hai bên có thể còn hai cover. (Thay phần "mỗi POI một cover" của D-14.) | Người dùng 2026-12-13 "Chỉ cần API đúng ảnh"; D-14 của task `20261211-legacy-gold-init-reconcile` | 2026-12-13 |
| D-02 | Phạm vi | Chỉ `gld_srv_poi_media_gallery`. Không sửa `cover_id`, `cover_blob_url` của info, silver, DDL hay API. API compact và feature lấy cover từ info nếu có, không thì từ gallery: việc của T3, chuyển qua D-13. | Người dùng 2026-12-13; `request.md` Scope | 2026-12-13 |
| D-04 | Không sửa thư viện dùng chung | Không thêm `keep_owner_flag` vào `NB_LIB_TRANSFORM_SLV_GLD`, không ghi lên dòng `LEGACY_INIT`. Thiết kế vòng 1 (một cover trong bảng) giữ ở `handoffs/architecture-round-1-one-cover.md`, chỉ để tham khảo. | Người dùng 2026-12-13 "Chỉ cần API đúng ảnh" | 2026-12-13 |
| D-03 | Phân loại | complexity `high`, risk `high`; cần architecture và runtime; chưa cần evidence trước Architect. Reviewer: state-correctness, spark-runtime, sql-data, risk-gate. | `request.md` Classification rationale | 2026-12-13 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## ARCHITECTURE

RESULT: PASS
size: 35528 bytes

## FILES

- architecture.md | 35528 bytes | large: use toc/show
- decision.md | 3297 bytes
- evidence/plan.md | 383 bytes | placeholder
- evidence/probes/p01_cover_candidates.py | 5538 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- handoffs/architect.md | 16446 bytes
- handoffs/architecture-round-1-one-cover.md | 35528 bytes | large: use toc/show
- request.md | 6533 bytes
- resume.md | 1029 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 1897 bytes

## NEXT

python scripts/vv.py run-gate 20261213-gld-gallery-cover-image

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### docs/context/03_OPERATOR_GUIDE.md (87837 bytes)

# Hướng dẫn vận hành nền tảng | L1-L914
## 1. Bảng ctrl | L5-L233
### 1.1 `ctrl_mng_pipeline_config` | L9-L43
### 1.2 `ctrl_mng_watermark` | L44-L75
### 1.3 `ctrl_cfg_schema_registry` | L76-L121
### 1.4 `ctrl_log_run` | L122-L157
### 1.5 `ctrl_log_table_run` | L158-L186
### 1.6 `ctrl_cdc_state` | L187-L203
### 1.7 `ctrl_cdc_reject` | L204-L233
## 2. Data lineage | L234-L599
### 2.1 `gld_enr_poi_info` | L238-L269
### 2.2 `gld_enr_poi_review` | L270-L287
### 2.3 `gld_srv_poi_multi_lang` | L288-L305
### 2.4 `gld_srv_poi_info` | L306-L329
### 2.5 `gld_srv_poi_media_gallery` | L330-L341
### 2.6 `gld_srv_poi_amenity` | L342-L353
### 2.7 `gld_srv_poi_review` | L354-L371
### 2.8 Bảng gold và silver đang ghi | L372-L402
### 2.9 `slv_poi_entity_non_enrich` | L403-L428
### 2.10 `slv_poi_amenity` | L429-L444
### 2.11 `slv_poi_media_info` | L445-L462
### 2.12 Silver L1 | L463-L599
#### 2.12.1 Partner | L467-L522
#### 2.12.2 3rd-party | L523-L565
##### Quy tắc xoá / tạo lại bảng 3rd-party | L551-L565
#### 2.12.3 CMS | L566-L583
#### 2.12.4 Enrichment | L584-L599
## 3. Thêm một field bronze sang silver | L600-L688
### Step 1. Ghi một dòng vào `ctrl_cfg_schema_registry` | L604-L645
### Step 2. Giá trị phải qua được kiểm tra của extract | L646-L661
### Step 3. Chạy notebook extract để thêm cột vật lý | L662-L675
### Step 4. Nạp dữ liệu cũ của cột mới | L676-L688
## 4. Thêm một bảng bronze sang silver | L689-L797
### Step 1. Ghi một dòng `ctrl_mng_pipeline_config` | L693-L726
### Step 2. Ghi mọi cột, kể cả khoá, vào registry | L727-L730
### Step 3. Watermark chỉ khi đây là raw mới | L731-L762
### Step 4. Kiểm tra trước lần ghi dữ liệu | L763-L766
### Step 5. Chạy extract lần đầu | L767-L785
### Step 6. Tắt bảng | L786-L797
## 5. Tham số notebook | L798-L914
### 5.1 `NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV` | L802-L826
### 5.2 `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV` | L827-L849
### 5.3 `NB_00_ORCHES_SLV_TO_ENR` | L850-L857
### 5.4 `NB_00_ORCHES_SLV_TO_GLD` | L858-L914
