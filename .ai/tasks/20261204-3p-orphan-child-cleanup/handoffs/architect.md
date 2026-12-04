# Architect handoff: 20261204-3p-orphan-child-cleanup

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261204-3p-orphan-child-cleanup --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261204-3p-orphan-child-cleanup/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261204-3p-orphan-child-cleanup | phase=triage

## STATE

id: 20261204-3p-orphan-child-cleanup
title: Gate 3P child reads and clean silver L1 orphans
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: cross_state_impact, idempotency, design_tradeoffs, runtime_proof_required
gates: evidence=pass, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: sql-data-reviewer, spark-runtime-reviewer, state-correctness-reviewer, fabric-pipeline-reviewer
open findings: none
exceptions: none
scope.files:
- notebooks/NB_GLD_SRV_POI_REVIEW.ipynb
- notebooks/NB_SLV_POI_MEDIA_INFO.ipynb
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md
- docs/context/03_OPERATOR_GUIDE.md
- tests/test_poi_media_amenity_contract.py
- tests/test_gld_srv_poi_contract.py
- tests/test_initial_ddl_contract.py

## VALIDATION

PASS

## REQUEST

# Request

## User outcome

No 3rd-party child row in silver L1 and no live pipeline row in gold/serving belongs to a POI that `lh_vv_silver.dbo.slv_3p_poi` does not hold, and operators have a documented rule that prevents this gap from recurring.

## Background (evidence already collected in Fabric DEV, 2026-12-04)

Probes were run by the user during diagnosis. Main must save them under `evidence/probes/` and their results under `evidence/results/` before triage closes.

- `slv_3p_poi` and `slv_3p_poi_address` were recreated on 2026-10-19 15:30 UTC (Delta version 0 = `CREATE TABLE`). `slv_3p_poi_contact`, `_price`, `_opening_hours`, `_rating`, `_amenity`, `_review`, `_media` kept rows written 2026-10-13 .. 2026-10-19 15:06 UTC.
- Orphan child POIs (child `poi_id` not in `slv_3p_poi`): address 0; contact, price, opening_hours, rating, amenity 271 each (same 271 `poi_id`); review 1; media 1. `_crawled_at` 2026-10-09 06:50 .. 2026-10-15 03:36.
- All 271 orphan `_event_id` values are absent from `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` (bucket `event_not_in_bronze` = 271). No orphan `poi_id` is derivable from current bronze with the current `HASH_MD5_UUID` formula. No orphan has `ctrl_cdc_state` for `slv_3p_poi`. No extract run failed; `slv_3p_poi` history has only MERGE.
- Cause: 3P extract MERGE never deletes (`NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV`, `build_merge_sql`), the parent was recreated without its children, and the old raw was replaced, so the 2026-10-30 full reload could not regenerate those keys.
- Downstream:
  - `gld_srv_poi_info`: 4 orphan `poi_id` live, all `load_origin = LEGACY_INIT` (created 2026-11-26 08:59:36). Expected by decision D-04 of `20261119-legacy-gold-poi-init`. Not a defect.
  - `gld_srv_poi_review`: the same 4 POIs are `LEGACY_INIT` (expected). POI `55b1a432-428e-a792-b9c2-f85147b7fa72` has 5 live reviews with `load_origin` NULL, created 2026-11-04, while it is absent from `slv_3p_poi`, `slv_poi_entity_non_enrich`, and `gld_srv_poi_info`.
  - `slv_poi_media_info`: 1 orphan POI live (created 2026-10-26).
  - `slv_poi_amenity`, `gld_enr_poi_info`, `gld_enr_poi_review`: 0.

## Scope

### In scope

1. **Gate downstream reads (P2).** `NB_GLD_SRV_POI_REVIEW` reads `slv_3p_poi_review` directly; `NB_SLV_POI_MEDIA_INFO` reads `slv_3p_poi_media` directly (google branch). Neither checks the parent POI. Change them so a 3P review or media row reaches the target only when its `poi_id` exists in the live parent set. The Architect chooses the parent (`slv_3p_poi` or `slv_poi_entity_non_enrich`) and the mechanism. Adding a node input requires a matching edge in `ctrl_mng_pipeline_config` (`run_node` rejects a mismatch), so the edge seed in `NB_SETUP_INITIAL_DDL` and any DEV config row are in scope. After the next RECOMPUTE, rows of POI `55b1a432-…` must be soft-deleted by the existing MERGE; rows with `load_origin = LEGACY_INIT` must stay untouched.
2. **Clean silver L1 orphans (P3).** Delete the orphan rows (271 POIs in contact, price, opening_hours, rating, amenity; 1 POI in review and media) from `lh_vv_silver.dbo.slv_3p_poi_*`, with a pre-delete backup via Delta version and a rollback (`RESTORE` or re-insert from the version). The Architect decides whether the matching `ctrl_cdc_state` rows (`src_tbl = brz_3rd_crawler_poi_stream`) are deleted too. The orphan set is computed at run time by anti-join to `slv_3p_poi` and asserted against the expected counts above; it is never hard-coded. Delivered as a runtime runbook step that the user runs in Fabric DEV.
3. **Prevent recurrence (docs).** Add an operator rule to `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md` §10 and the matching section of `docs/context/03_OPERATOR_GUIDE.md`: when any `slv_3p_poi*` table is recreated or wiped, wipe all 9 active `slv_3p_poi*` tables and their `ctrl_cdc_state` rows together, then run the extract with `full_reload = True`. Include the orphan check query as a post-run verification.

### Out of scope

- Changing the 3P extract MERGE to delete, or adding a delete branch to `build_merge_sql`.
- Touching any gold row with `load_origin = LEGACY_INIT`, or the D-04 rule itself.
- Direct DELETE on gold or PostgreSQL `apps.srv_poi_*`. Gold converges through the existing soft-delete MERGE.
- Partner (`slv_pn_*`) tables, `notebooks_lgc/`, and the legacy init tasks.
- Commit, push, or merge.

## Acceptance criteria

- `decision.md` records the chosen parent set and mechanism for item 1, and the `ctrl_cdc_state` decision for item 2.
- Code, edge seed, contract tests (`tests/test_poi_media_amenity_contract.py` and the review contract tests, or a new test), and both context docs match the decision.
- `python scripts/vv.py verify <task-id>` passes.
- `runtime-runbook.md` (Vietnamese) contains: pre-checks with expected counts, backup version capture, the delete, post-checks (orphan query = 0 for all 7 child tables; `slv_3p_poi` count unchanged), the downstream RECOMPUTE, post-checks (live non-`LEGACY_INIT` review and media rows of orphan POIs = 0; `LEGACY_INIT` counts unchanged), the PostgreSQL serving effect, rollback, and forward recovery.
- The user records the Fabric DEV results in the runbook before `gates.runtime` is set.

## Constraints

- One task for all three items. Item 2 is destructive: no DELETE runs without the runbook and the user's explicit step.
- Never infer counts; use the evidence above or a new probe.
- Samples at most 50 rows. `poi_id` / `review_id` UUIDs only, no personal data (no author names or review text).
- Main model Grok 4.7 Medium unless an approved `exceptions` entry says otherwise.

## Classification rationale

- Complexity signals: `cross_state_impact` (silver L1 → silver L2/gold → PostgreSQL sync), `idempotency` (delete and RECOMPUTE reruns), `design_tradeoffs` (parent set and edge choice), `runtime_proof_required`. Not `data_model_change`: no table, column, grain, or key changes.
- Risk: high. Destructive delete on silver plus orchestration edge change; proof is runtime-only. Rollback is bounded by Delta versions.
- Architecture: required, because pipeline edges change and more than one viable gating mechanism exists.
- Evidence: collected (see Background); Main persists it before architecture.
- Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer` (MERGE soft-delete convergence, `ctrl_cdc_state`), `fabric-pipeline-reviewer` (edge/DAG change), then `risk-gate`.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|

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
- decision.md | 721 bytes | placeholder
- evidence/plan.md | 1640 bytes
- evidence/probes/p_downstream_leak.sql | 3378 bytes
- evidence/probes/p_orphan_child_counts.sql | 2868 bytes
- evidence/probes/p_orphan_event_bronze.sql | 4252 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/p_downstream_leak.md | 1059 bytes
- evidence/results/p_orphan_child_counts.md | 1149 bytes
- evidence/results/p_orphan_event_bronze.md | 1121 bytes
- request.md | 6505 bytes
- resume.md | 90 bytes | placeholder
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 1709 bytes

## NEXT

python scripts/vv.py run-gate 20261204-3p-orphan-child-cleanup

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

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
