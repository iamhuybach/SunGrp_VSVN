# Architect handoff: 20261212-gld-info-is-active-retention

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261212-gld-info-is-active-retention --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261212-gld-info-is-active-retention/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261212-gld-info-is-active-retention | phase=triage

## STATE

id: 20261212-gld-info-is-active-retention
title: Keep is_active = false in gld_srv_poi_info node and backfill old-inactive POIs
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=False, runtime_required=True
signals: stateful_logic, idempotency, event_ordering, cross_state_impact, partial_failure, design_tradeoffs, runtime_proof_required
gates: evidence=not_required, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: state-correctness-reviewer, spark-runtime-reviewer, sql-data-reviewer
open findings: none
exceptions: EX-MAIN-ACTIVE main claude-opus-5-5 medium 2026-12-12
scope.files:
- notebooks/NB_GLD_SRV_POI_INFO.ipynb
- notebooks/NB_CREATE_DDL.ipynb
- tests/test_gld_srv_poi_contract.py
- docs/context/mapping_gld_srv_poi_info.md

## VALIDATION

PASS

## REQUEST

# Request

Source: `.ai/tasks/20261211-legacy-gold-init-reconcile/handoffs/d13-node-request.md`; D-04 and D-12 in that task's `decision.md`; D-25 in `.ai/tasks/20261211-d13-label-code-contract/decision.md`. User opened this as a new task on 2026-12-12 ("Mở task mới").

## User outcome

A POI that was inactive in the old gold stays `is_active = false` in `lh_vv_gold.dbo.gld_srv_poi_info`, including after `NB_GLD_SRV_POI_INFO` takes over its row and sets `load_origin` to NULL. The old-inactive POIs that the node already owns are corrected once.

## Scope

### In scope

1. `notebooks/NB_GLD_SRV_POI_INFO.ipynb` (cells `srvinfobuild`, `srvinfomd`): stop writing the constant `is_active = true`; keep `false`.
2. One-time, rerunnable backfill to `false` of old-inactive POIs owned by the node (`load_origin` NULL). Candidate location: new last cells in `notebooks/NB_CREATE_DDL.ipynb`. Pre-check, post-check and rollback included. Flag and contract-required technical columns only; no content column.
3. Tests (`tests/test_gld_srv_poi_contract.py`; `test_info_is_active_literal_true` pins the constant today) and `docs/context/mapping_gld_srv_poi_info.md`.
4. Vietnamese runbook: deploy node, backfill, forced node run, rerun (0 updated rows), rollback.

### Out of scope

- `is_recommended` (not measured, not assigned).
- `NB_SETUP_LEGACY_GOLD_POI`, files of tasks `20261211-legacy-gold-init-reconcile` and `20261211-d13-label-code-contract`, `services/data-serving-service`.
- A reactivation signal (see Constraints).

## Acceptance criteria

- After RUN 7.3 of the legacy task, node deploy and backfill: `info.node_old_inactive_still_true_n` = 0 (query in `.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/probes/p11_post_run_checks.py`, scope `gld`).
- The forced node run keeps every `false`, including rows it takes over from `LEGACY_INIT`; a second forced run updates 0 rows.
- Backfill rerun changes 0 rows. Rollback restores exactly the rows the backfill changed.
- `vv.py verify` PASS; no P0/P1 review finding.

## Constraints

- User rules (D-04): old-inactive means **any** old language row has `is_active = false` (NULL counts as active). Back to `true` only when a new source reports active.
- User decision 2026-12-12: no such signal exists; keep `false`, document the limit ("Giữ false, ghi giới hạn").
- Old-inactive POIs must be derived with the same source pins and source priority (prd `sgr_visitvn_prd_batch` before dev `sgr_visitvn_dev`) and the same lost-`vi_key` exclusion as `NB_SETUP_LEGACY_GOLD_POI`; view `chk_row` in `p11_post_run_checks.py` is the existing SQL form.
- Runtime hold: no node writing `gld_*` and no backfill until the legacy task reports 7.3 done and the user confirms. After 7.3, no GLD_30M run before the fixed node is deployed. Agents never run Fabric.
- Pipeline schedules and Copy Job are paused; D-13 re-enables them after this task.

## Facts already established

- `sql_merge_target` (`NB_LIB_TRANSFORM_SLV_GLD`) writes every column `build` returns on MATCHED, so retention must be decided inside `build`. `NodeContext.current_target()` returns the current target including soft-deleted rows; `NodeSpec.reads_self` documents this pattern and no node sets it today.
- `row_hash` covers `is_active`. A flag-only backfill makes the next forced run update exactly those rows once, then 0.
- MATCHED also fires when `load_origin` is not NULL, and sets it to NULL.
- Measured before RUN 7.2 (`evidence/results/r02b_media_soft_delete.json`, key `owner`): old-inactive `NODE` 1374, `LEGACY_INIT` 2608, all live, all `true`. Recount after 7.3 is required.
- `p11` counts live rows only. Soft-deleted node-owned rows were 0 at that measurement, but a soft-deleted row with `true` would be revived as `true`.
- The old node, if run after RUN 7.2, sets the flag back to `true`.

## Options for the Architect to challenge (not approved)

- A (Main's preference): `build` left-joins its own target on `poi_id` (soft-deleted rows included); current `false` stays `false`, otherwise `true`. No DDL change. Limits: `false` is permanent until a signal exists; recreating the table without a backup loses the state.
- B: a dedicated flag table in silver. More durable, but adds DDL, an edge and an owner.

## Classification rationale

- Complexity: high. The flag changes from a constant to state carried across runs, with two writers.
- Risk: high. Stateful, idempotency and ordering dependent, runtime-only proof.
- Architecture: required (state ownership changes, viable alternatives).
- Evidence: not required up front; distribution and schemas are captured by the two source tasks. The recount after 7.3 is a runtime precondition.
- Runtime proof: required (Fabric DEV).
- Reviewer routing: state-correctness, spark-runtime, sql-data, risk-gate (risk high).


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN-ACTIVE | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. Các lane khác mặc định. Người dùng chọn: "Duyệt Claude Code làm Main" (mô tả lựa chọn: "Exception riêng cho task này: claude-opus-5-5, effort medium, tới closeout"). | `task-state.yaml` `exceptions` | 2026-12-12 |
| D-01 | Phạm vi | Sửa `NB_GLD_SRV_POI_INFO` để giữ `is_active = false`; backfill một lần các POI cũ inactive do node sở hữu. Không gồm `is_recommended`, `NB_SETUP_LEGACY_GOLD_POI`, file của hai task nguồn, `services/data-serving-service`. | `request.md` Scope | 2026-12-12 |
| D-02 | Phân loại | complexity `high`, risk `high`; cần architecture và runtime; chưa cần evidence trước Architect. Reviewer: state-correctness, spark-runtime, sql-data, risk-gate. | `request.md` Classification rationale | 2026-12-12 |
| D-03 | Tín hiệu bật lại `true` | Chưa có tín hiệu "nguồn mới báo active". Node không tự bật lại: `false` giữ nguyên, ghi rõ giới hạn trong mapping và runbook. Người dùng chọn: "Giữ false, ghi giới hạn". | Người dùng, 2026-12-12 | 2026-12-12 |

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
- decision.md | 2170 bytes
- evidence/plan.md | 383 bytes | placeholder
- evidence/probes/README.md | 175 bytes | placeholder
- request.md | 4816 bytes
- resume.md | 90 bytes | placeholder
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 1891 bytes

## NEXT

python scripts/vv.py run-gate 20261212-gld-info-is-active-retention

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### notebooks/NB_GLD_SRV_POI_INFO.ipynb (29219 bytes)

[0] markdown id=srvinfomd json=unknown lines=14 | NB_GLD_SRV_POI_INFO | defs: none
[1] code id=srvinfoparam json=unknown lines=8 | p_exec_id = "" | defs: none
[2] code id=srvinforun json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=srvinfohours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[4] code id=srvinfobuild json=unknown lines=221 | ENT_COLS = ("poi_id", "poi_name", "source_name", "business_sector", "business_ca | defs: _require, _destination, _rating, _reviews, _cover, _price, build, _text_or_null
[5] code id=srvinfores json=unknown lines=1 | RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_n | defs: none
[6] code id=srvinfoexit json=unknown lines=1 | notebookutils.notebook.exit(finish_node(RES)) | defs: none

### notebooks/NB_CREATE_DDL.ipynb (632386 bytes)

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
[26] markdown id=entwebmd json=unknown lines=1 | [THÊM 20/10] 20261020-entity-drop-op-cols-add-website | defs: none
[27] code id=entwebpy json=unknown lines=102 | CFG = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config" | defs: lock_is_free
[28] markdown id=amenpnmd json=unknown lines=7 | [THÊM 18/11] 20261118-amenity-poi-id-align | defs: none
[29] code id=amenpnpy json=unknown lines=140 | import uuid | defs: _refresh_lock, _edges
[30] markdown id=enrinfomd json=unknown lines=1 | [THÊM 21/10] 20261021-refresh-gld-enr-poi-info | defs: none
[31] code id=enrinfopy json=unknown lines=213 | import uuid | defs: _schema, _create
[32] markdown id=mvpoimd json=unknown lines=1 | [THÊM 21/10] 20261021-move-poi-nodes-enr-15p-cleanup | defs: none
[33] code id=mvpoipy json=unknown lines=220 | import uuid | defs: _names, _n, _node_edges, _info_edges
[34] markdown id=enrflagmd json=unknown lines=1 | [THÊM 22/10] 20261022-enr-landing-and-gld-flags | defs: none
[35] code id=enrflagpy json=unknown lines=253 | import uuid | defs: _want, _schema, _create_sql, _missing_flags, _add_flags, _edge_rows
[36] markdown id=ohpassmd json=unknown lines=1 | [THÊM 23/10] 20261023-entity-opening-hours-passthrough | defs: none
[37] code id=ohpasspy json=unknown lines=190 | import uuid | defs: _rows, _active, _refresh_lock, _column
[38] markdown id=peholmd json=unknown lines=1 | [THÊM 23/10] 20261023-entity-phone-email-holiday | defs: none
[39] code id=peholpy json=unknown lines=50 | ENTITY_FQ = "lh_vv_silver.dbo.slv_poi_entity_non_enrich" | defs: _fields, _issues
[40] markdown id=srvpoimd json=unknown lines=5 | [THÊM 24/10] 20261024-gld-srv-poi-from-mapping | defs: none
[41] code id=srvpoipy json=unknown lines=205 | import uuid | defs: _want, _schema, _create_sql, _edge_rows, _refresh_lock
[42] markdown id=srvratemd json=unknown lines=5 | [THÊM 26/10] 20261025-gld-srv-poi-info-rating-review | defs: none
[43] code id=srvratepy json=unknown lines=167 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[44] markdown id=mediaddlmd json=unknown lines=3 | [THÊM 26/10] 20261025-poi-media-and-srv-amenity | defs: none
[45] code id=mediaddlpy json=unknown lines=186 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock, _create_sql
[46] markdown id=amenddlmd json=unknown lines=5 | [THÊM 26/10] 20261025-poi-media-and-srv-amenity | defs: none
[47] code id=amenddlpy json=unknown lines=178 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock, _create_sql
[48] markdown id=plcadmd json=unknown lines=4 | [THÊM 26/10] 20261026-pl-name-cadence-suffix | defs: none
[49] code id=plcadpy json=unknown lines=240 | import uuid | defs: _n, _lock_rows, _refresh_lock, _issues
[50] markdown id=mlexpmd json=unknown lines=2 | [THÊM 26/10] 20261026-add-poi-multi-lang-experience | defs: none
[51] code id=mlexppy json=unknown lines=138 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[52] markdown id=srvrevmd json=unknown lines=3 | [THÊM 27/10] 20261026-gld-srv-poi-review | defs: none
[53] code id=srvrevpy json=unknown lines=195 | import uuid | defs: _want, _schema, _edge_rows, _create_sql, _refresh_lock
[54] markdown id=rvi18nenrmd json=unknown lines=3 | [THÊM 04/11] 20261104-poi-review-src-and-partner-i18n (1/2) | defs: none
[55] code id=rvi18nenrpy json=unknown lines=149 | import uuid | defs: _want, _schema, _edges, _refresh_lock
[56] markdown id=rvi18ngldmd json=unknown lines=3 | [THÊM 04/11] 20261104-poi-review-src-and-partner-i18n (2/2) | defs: none
[57] code id=rvi18ngldpy json=unknown lines=139 | import uuid | defs: _want, _schema, _edges, _refresh_lock
[58] markdown id=mlsrcmd json=unknown lines=3 | [THÊM 04/11] 20261104-gld-srv-multi-lang-i18n-without-enr | defs: none
[59] code id=mlsrcpy json=unknown lines=105 | import uuid | defs: _want, _schema, _refresh_lock
[60] markdown id=cmscfgmd json=unknown lines=3 | [THÊM 08/11] 20261104-extract-cms-raw-data | defs: none
[61] code id=cmscfgpy json=unknown lines=96 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _cms_ts, _cms
[62] markdown id=srvcovermd json=unknown lines=4 | [THÊM 08/11] 20261108-gld-srv-poi-info-cover | defs: none
[63] code id=srvcoverpy json=unknown lines=178 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[64] markdown id=poidestmd json=unknown lines=4 | [THÊM 12/11] 20261112-poi-destination-name-api | defs: none
[65] code id=poidestpy json=unknown lines=152 | import uuid | defs: _want, _schema, _accepted, _anchor, _refresh_lock
[66] markdown id=enrmergemd json=unknown lines=1 | [THÊM 12/11] 20261112-enr-poi-append-to-merge | defs: none
[67] code id=enrmergepy json=unknown lines=163 | import uuid | defs: _release_lock, _refresh_lock, _types, _modes, _run
[68] markdown id=srvactivemd json=unknown lines=4 | [THÊM 16/11] 20261116-srv-poi-info-is-active | defs: none
[69] code id=srvactivepy json=unknown lines=114 | import uuid | defs: _want, _schema, _refresh_lock
[70] markdown id=enrbrzcfgmd json=unknown lines=5 | B3 — cell `enrbrzcfgpy` | defs: none
[71] code id=enrbrzcfgpy json=unknown lines=99 | def _enr(path, typ="string", rule=None): | defs: _enr
[72] markdown id=enrbrzmd json=unknown lines=5 | B2 — cell `enrbrzpy` | defs: none
[73] code id=enrbrzpy json=unknown lines=269 | def plan_rewrite(current, target, renames, drops): | defs: plan_rewrite, should_auto_restore, _touch_locks, _head, _fence, _confirm_skip, rewrite_table, _norm, _take
[74] markdown id=enrgldmd json=unknown lines=5 | B5 — cell `enrgldpy` | defs: none
[75] code id=enrgldpy json=unknown lines=257 | def plan_rewrite(current, target, renames, drops): | defs: plan_rewrite, should_auto_restore, _touch_locks, _head, _fence, _confirm_skip, rewrite_table, _norm
[76] markdown id=legacyidmd json=unknown lines=3 | [THÊM 19/11] 20261119-legacy-gold-poi-init | defs: none
[77] code id=legacyidpy json=unknown lines=122 | import uuid | defs: _want, _schema, _exists, _refresh_lock
[78] markdown id=lgpnamemd json=unknown lines=1 | [THÊM 25/11] 20261125-legacy-init-destination-and-poi-name — thêm `poi_name` STR | defs: none
[79] code id=lgpnamepy json=unknown lines=97 | import uuid | defs: _fields, _exists, _refresh_lock
[80] markdown id=oldpricemd json=unknown lines=4 | [THÊM 26/11] 20261126-gld-srv-old-address-price-story | defs: none
[81] code id=oldpricepy json=unknown lines=221 | import uuid | defs: _want, _fields, _names, _edge_rows, _refresh_lock
[82] markdown id=destportalmd json=unknown lines=3 | [THÊM 26/11] 20261126-legacy-init-enriched-cols-and-dest-portal | defs: none
[83] code id=destportalpy json=unknown lines=205 | import uuid | defs: _proj, _schema, _shape, _plan, _counts, _head, _take, _touch_lock
[84] markdown id=pnl2edgemd json=unknown lines=3 | [THÊM 27/11] 20261127-slv-pn-product-l2-transform | defs: none
[85] code id=pnl2edgepy json=unknown lines=161 | import uuid | defs: _target_edges, _refresh_lock
[86] markdown id=gldprdddlmd json=unknown lines=3 | gld_srv_product_offer | defs: none
[87] code id=gldprdddlpy json=unknown lines=186 | import uuid | defs: _want, _schema, _edge_rows, _gia_han_khoa
[88] markdown id=enrmlnamemd json=unknown lines=3 | [THÊM 30/11] 20261130-enr-ml-poi-name-review-summary | defs: none
[89] code id=enrmlnamepy json=unknown lines=204 | import uuid | defs: _live, _plan, _counts, n, _head, _touch_lock, _guard
[90] markdown id=srvmlrevmd json=unknown lines=3 | [THÊM 30/11] 20261130-enr-ml-poi-name-review-summary | defs: none
[91] code id=srvmlrevpy json=unknown lines=126 | import uuid | defs: _want, _fields, _names, _refresh_lock
[92] code id=pmddlpy json=unknown lines=127 | AMENITY_COLS = [ | defs: _want, _schema, _create_sql
[93] markdown id=pmedgemd json=unknown lines=3 | Cạnh portal master | defs: none
[94] code id=pmedgepy json=unknown lines=195 | import uuid | defs: _want, _schema, _nb_sql, _pair_rows, _gia_han_khoa
[95] markdown id=amcutmd json=unknown lines=12 | [THÊM 10/12] 20261210-amenity-consumer-cutover — cutover consumer amenity | defs: none
[96] code id=amcutpy json=unknown lines=406 | import hashlib | defs: _create_sql, _exists, _names, _count, _state, _schema_hash, _version, _bak_info, _bak_issue, _backup, _require_bak, _acquire, _release, _refresh, _edges, _edge_rows, _wm_rows, _snapshot
[97] markdown id=amdictdropmd json=unknown lines=3 | [THÊM 10/12] 20261210-amenity-consumer-cutover — bỏ hai từ điển cũ (bước 8) | defs: none
[98] code id=amdictdroppy json=unknown lines=175 | import hashlib | defs: _exists, _count, _schema_hash, _version, _bak_issue, _refresh, _release, _post_cutover_runs
[99] markdown id=d13md json=unknown lines=11 | [THÊM 11/12] 20261211-d13-label-code-contract — migration hợp đồng mã / nhãn (D1 | defs: none
[100] code id=d13constpy json=unknown lines=233 | BAK = "_bak_20261211" | defs: fill_select, fill_mark, new_state, with_added, optional_cols, core_names, cols_for, create_sql
[101] code id=d13py json=unknown lines=381 | import hashlib | defs: _exists, _names, _count, _schema_hash, _version, _props, _mark, _bak_info, _bak_issue, _bak_rows, _backup, _require_bak, _acquire, _release, _refresh, _key_distinct, _rw_state, _mark_fill, _add_state, _edge_rows, _template_rows, _edge_state, _snapshot
[102] markdown id=d13rbmd json=unknown lines=7 | [THÊM 11/12] 20261211-d13-label-code-contract — rollback D13 | defs: none
[103] code id=d13rbpy json=unknown lines=160 | import hashlib | defs: _exists, _names, _count, _schema_hash, _props, _bak_info, _bak_issue, _acquire, _release, _refresh, _snapshot

### docs/context/mapping_gld_srv_poi_info.md (25023 bytes)

# Mapping GLD Service POI | L3-L358
## 1. Table: `gld_srv_poi_info` | L5-L358
### 1.1. Xử lý | L9-L38
### 1.6 Grain và địa chỉ đã chốt — 20261116-enr-lang-destination-from-bronze | L39-L48
### 1.2. Field Mapping | L49-L93
### 1.3. Operating Hours Transform | L94-L142
### 1.4. Operating Hours Examples | L143-L332
#### Case 1 | L145-L269
#### Case 2 | L270-L332
### 1.5. Operating Hours Transform — partner | L333-L358
