# Architect handoff: 20261211-d13-label-code-contract

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261211-d13-label-code-contract --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261211-d13-label-code-contract/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261211-d13-label-code-contract | phase=triage

## STATE

id: 20261211-d13-label-code-contract
title: D-13 label/code column contract for gld_srv_poi info, multi_lang, amenity
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=False, runtime_required=True
signals: data_model_change, cross_system, cross_state_impact, transaction_boundaries, idempotency, design_tradeoffs, runtime_proof_required
gates: evidence=not_required, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: none
open findings: none
exceptions: EX-MAIN-D13 main claude-opus-5-5 medium 2026-12-11
scope.files:
- notebooks/NB_CREATE_DDL.ipynb
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- notebooks/NB_SETUP_GLD_INIT_DDL.ipynb
- notebooks/NB_SLV_POI_AMENITY.ipynb
- notebooks/NB_GLD_SRV_POI_INFO.ipynb
- notebooks/NB_GLD_SRV_POI_AMENITY.ipynb
- notebooks/NB_GLD_SRV_POI_MULTI_LANG.ipynb
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb
- sql/postgres/gld_srv_serve.pg.sql
- tests/test_srv_poi_serving_contract.py
- tests/test_gld_srv_poi_contract.py
- tests/test_initial_ddl_contract.py
- tests/test_legacy_gold_poi_init_contract.py
- tests/test_gld_init_legacy_poi_sandbox_contract.py
- tests/test_poi_amenity_contract.py
- docs/context/mapping_gld_srv_poi_amenity.md
- docs/context/mapping_gld_srv_poi_info.md

## VALIDATION

PASS

## RESUME

# Resume

## Status
triage; model design running (`run-author --kind model`). Main = Claude Code under EX-MAIN-D13.

## Done this session
- Task created; `task-state.yaml` classified (high/high, architecture + runtime), EX-MAIN-D13 recorded.
- `request.md`, `decision.md` (EX-MAIN-D13, D-01, D-02), `handoffs/author-input.md`.

## Next action
- Review `model-design.md`; answer its questions with the user if they are user decisions; transition to `waiting_architecture`; `python scripts/vv.py run-gate 20261211-d13-label-code-contract`.

## Read next
- `model-design.md` `## Conflicts and questions`
- `request.md` `## Acceptance criteria`

## Waiting on
- Author CLI run.
- Phase B: T3 inputs (Copy Job mapping/key, `apps` dependants, API build); no T3 task folder yet.

## REQUEST

# Request

Source: `.ai/tasks/20261210-amenity-consumer-cutover/decision.md` D-13, D-14 (user approved 2026-12-11).

## User outcome

Gold serving tables (and their `gld_init_*` copies and PostgreSQL `apps.srv_poi_*`) expose codes in the base columns and language-dependent labels in `*_label` columns, as below. Rerunning the notebooks (main flow, DDL installers, legacy/init notebook) produces the new schema directly: the change is in the notebooks, not only a one-off data migration.

1. `gld_srv_poi_multi_lang`, `gld_init_srv_poi_multi_lang`: add `business_sector_label`, `business_category_label` (label for the row's `lang`, from `slv_ref_dictionary_amenities`).
2. `gld_srv_poi_info`, `gld_init_srv_poi_info`: drop `business_category_code`; `business_category` holds the code (today's `business_category_code` value); `business_sector` holds the code.
3. `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`: `category_group_code` -> `category_group`, `category_group` -> `category_group_label`, `enum_group_code` -> `amenity_group`, `amenity_group` -> `amenity_group_label`, `enum_code` -> `amenity`, `enum_label` -> `amenity_label`; key (`poi_id`, `amenity_group`, `amenity`, `lang`).

User quotes (2026-12-11): "Chạy RUN 10.2 trước. Có thể migrate cột nhưng notebook phải sửa để lần sau chạy lại ra được đúng result mong muốn chứ không chỉ migrate mỗi data"; semantics of info (sector/category are codes, labels per `lang` in multi_lang): "Đúng"; "nếu mở task mới phải chạy đủ workflow".

## Scope

### In scope

- Gold DDL: `NB_CREATE_DDL` (migration cell for existing Fabric tables), `NB_SETUP_INITIAL_DDL`, `NB_SETUP_GLD_INIT_DDL`.
- Gold nodes: `NB_GLD_SRV_POI_INFO`, `NB_GLD_SRV_POI_AMENITY`, `NB_GLD_SRV_POI_MULTI_LANG`.
- `NB_SETUP_LEGACY_GOLD_POI`, both `p_scope` values (`gld_init`, `gld`).
- `sql/postgres/gld_srv_serve.pg.sql` (`apps.srv_poi_info`, `apps.srv_poi_multi_lang`, `apps.srv_poi_amenity`) and its migration note.
- Tests and docs mapping (`docs/context/mapping_gld_srv_poi_*.md`).
- Runtime steps moved from the cutover task (D-14): runbook step 12 (re-enable pipeline schedules and Copy Job, D-08) and step 13 (S5 Phase B on PostgreSQL, with T3). PostgreSQL migrates once, straight to the final schema. Possibly S6 `amdictdroppy` after Phase B (ask the user).

### Out of scope

- `services/data-serving-service` (T3 `poi-amenity-api-enum-fields`): the API maps the old amenity columns. Record it as a T3 dependency; do not change it.
- Silver tables (`slv_poi_amenity`, `slv_poi_entity_non_enrich`, `slv_ref_dictionary_amenities`) unless the model design shows that silver must carry a shared value (AGENTS.md §7); any silver change needs a recorded decision.
- Design-lock decisions D-01..D-97 and T1 decisions.

## Acceptance criteria

- Repo DDL (all installers), NodeSpec `OUT_COLS`/`pk`, legacy notebook output, and PostgreSQL DDL agree on the new column names, order, types and keys; contract tests enforce it.
- `gld_srv_poi_info.business_sector` and `business_category` hold dictionary codes (fallback rules D-92, D-97, D-11 `other` kept); no `business_category_code` column remains.
- multi_lang labels resolve per `lang` from `slv_ref_dictionary_amenities`; missing label behavior is defined by the model design.
- Amenity grain stays one row per (`poi_id`, `amenity_group`, `amenity`, `lang`); no duplicate keys after rename.
- Fabric DEV: existing tables migrated, nodes rerun, legacy notebook PLAN/RUN for both scopes, checks pass; rerun is idempotent.
- PostgreSQL Phase B done once to the final schema; Copy Job and schedules re-enabled; runtime gate pass.

## Constraints

- `poi_id` never includes language. Gold does not read other gold. Shared rules belong in silver.
- Schedules and Copy Job stay paused (D-08) until this task's runtime completes; only manual runs meanwhile.
- Phase B needs T3 inputs (cutover task B-1..B-3: Copy Job mapping/key, `apps` dependants, API build). No T3 task folder exists yet.
- No Fabric table delete/rename without rollback and forward recovery in `runtime-runbook.md`.

## Classification rationale

- Complexity: high. Key and column changes on six gold tables and three `apps` tables; legacy notebook with two scopes.
- Risk: high. Cross-system (Fabric gold -> Copy Job -> PostgreSQL -> API), table recreate on key change, runtime-only proof.
- Architecture: required (key change, cross-system sync, migration ordering).
- Evidence: not required up front; existing evidence of the cutover task covers runtime columns and edges. Architect may return `EVIDENCE_REQUIRED`.
- Runtime proof: required (Fabric DEV, PostgreSQL DEV).
- Reviewer routing: state-correctness, spark-runtime, sql-data, api-contract (diff touches `sql/postgres/gld_srv_serve.pg.sql`), jpa-performance (PK change on `apps.srv_poi_amenity`), risk-gate (risk high).


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN-D13 | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. Các lane khác mặc định (Author/Architect qua `run-author`/`run-gate`, review Codex `gpt-5.6-sol`). `models.main.actual` = `claude-opus-5-5`. Người dùng: "Duyệt exception claude code model Opus 5.5 effort medium" (qua phiên cutover), xác nhận lại trong phiên này: "Yes, approve". | `task-state.yaml` `exceptions` | 2026-12-11 |
| D-01 | Phạm vi | Thực hiện D-13 của task `20261210-amenity-consumer-cutover`: đổi hợp đồng cột mã/nhãn ở `gld_srv_poi_info`, `gld_srv_poi_multi_lang`, `gld_srv_poi_amenity`, bản `gld_init_*` và `apps.srv_poi_*`; sửa notebook để chạy lại ra đúng schema mới. Nhận bước 12, 13 của runbook task cutover (D-14); S6 `amdictdroppy` hỏi người dùng. Không sửa `services/data-serving-service` (T3). | `request.md` Scope | 2026-12-11 |
| D-02 | Phân loại | complexity `high`, risk `high`, cần architecture và runtime; evidence chưa cần (Architect có thể yêu cầu). Signal `data_model_change` nên cần `model-design.md` trước Architect. Reviewer dự kiến: state-correctness, spark-runtime, sql-data, api-contract, jpa-performance, risk-gate. | `request.md` Classification rationale | 2026-12-11 |
| D-03 | MD câu 4: nguồn `category_group` của amenity | Phương án S: `NB_SLV_POI_AMENITY` mang thêm `category_group_code`, `category_group` (nhãn theo `lang`) từ dòng từ điển đã khớp (`is_category = false`) vào `slv_poi_amenity`; gold `gld_srv_poi_amenity` đổi tên 1-1. Đây là thay đổi silver (ngoại lệ của `request.md` Out of scope), thêm `NB_SLV_POI_AMENITY` vào scope. Quy tắc xung đột theo khoá và nullability: Architect quyết. | `model-design.md` câu 4; người dùng 2026-12-11 "Add to silver (Recommended)" | 2026-12-11 |
| D-04 | MD câu 5: `business_sector` của amenity | Giữ là mã, không thêm nhãn. Nhãn theo `lang` nằm ở `gld_srv_poi_multi_lang.business_sector_label`. | `model-design.md` câu 5; người dùng "Keep code only (Recommended)" | 2026-12-11 |
| D-05 | MD câu 11: thiếu nhãn | `business_sector_label` / `business_category_label`: không có nhãn cho `lang` của dòng thì lấy nhãn `en` của cùng mã; mã `other` (ngành fallback, không có trong từ điển) ghi đúng chữ `'other'` (giống entity hiện tại). Mã NULL thì nhãn NULL. | `model-design.md` câu 11; người dùng "Ghi chữ 'other'" | 2026-12-11 |
| D-06 | MD câu 3: nhãn cũ của POI legacy ngành `other` (D-11 task cutover) | Dòng multi_lang của POI legacy mà từ điển không có nhãn (gồm mã `other`): `business_category_label` = nhãn `business_category` cũ theo `lang` từ `poi_master` nguồn; ưu tiên hơn quy tắc D-05. Không có nhãn cũ cho `lang` đó thì theo D-05. | `model-design.md` câu 3; người dùng "Đưa nhãn cũ vào multi_lang (Khuyến nghị)" | 2026-12-11 |
| D-07 | MD câu 7: `business_sector` của entity | Đã là mã: `b1entitybuild` của `NB_SLV_POI_ENTITY_NON_ENRICH` ghi `business_sector` = `business_sector_code` của từ điển (hoặc `other`), nhãn chỉ dùng cho `business_category`. Câu trong `handoffs/author-input.md` ("entity carries only label") sai. Node info không cần tra mã ngành. | `notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb` `b1entitybuild` | 2026-12-11 |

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
- decision.md | 4964 bytes
- evidence/plan.md | 383 bytes | placeholder
- evidence/probes/README.md | 175 bytes | placeholder
- handoffs/author-input.md | 4634 bytes
- model-design.md | 26720 bytes | large: use toc/show
- request.md | 4877 bytes
- resume.md | 772 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 2414 bytes

## NEXT

python scripts/vv.py run-gate 20261211-d13-label-code-contract

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### notebooks/NB_CREATE_DDL.ipynb (582464 bytes)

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
[95] markdown id=amcutmd json=unknown lines=11 | [THÊM 10/12] 20261210-amenity-consumer-cutover — cutover consumer amenity | defs: none
[96] code id=amcutpy json=unknown lines=406 | import hashlib | defs: _create_sql, _exists, _names, _count, _state, _schema_hash, _version, _bak_info, _bak_issue, _backup, _require_bak, _acquire, _release, _refresh, _edges, _edge_rows, _wm_rows, _snapshot
[97] markdown id=amdictdropmd json=unknown lines=3 | [THÊM 10/12] 20261210-amenity-consumer-cutover — bỏ hai từ điển cũ (bước 8) | defs: none
[98] code id=amdictdroppy json=unknown lines=175 | import hashlib | defs: _exists, _count, _schema_hash, _version, _bak_issue, _refresh, _release, _post_cutover_runs

### notebooks/NB_SETUP_INITIAL_DDL.ipynb (143452 bytes)

[0] markdown id=init_md json=3-18 lines=9 | NB_SETUP_INITIAL_DDL | defs: none
[1] code id=init_param json=19-36 lines=1 | p_apply = "false" | defs: none
[2] code id=init_run json=37-51 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=init_tables json=52-742 lines=677 | PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCo | defs: _q, create_sql, schema_diff
[4] code id=init_cfg_partner json=743-757 lines=535 | TABLE_CONFIGS = [ | defs: none
[5] code id=init_cfg_3p json=758-955 lines=184 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _off
[6] code id=init_cfg_cms json=956-1013 lines=44 | def _cms_ts(path): | defs: _cms_ts, _cms
[7] code id=init_cfg_enr json=1014-1076 lines=48 | def _enr(path, typ="string", rule=None): | defs: _enr
[8] code id=init_registry_pure json=1077-1091 lines=139 | import re | defs: resolve_type, flatten_table_configs, validate_rows
[9] code id=init_seed_ctrl json=1092-1244 lines=139 | _FL00, _ENR = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00", "PL_VV_TRANS_SLV_TO_ENR_ | defs: none
[10] code id=init_plan json=1245-1390 lines=132 | import json | defs: _missing, _dup_keys, _target_dup_keys
[11] code id=init_ddl json=1391-1405 lines=20 | def _create_enr_schema(): | defs: _create_enr_schema, _create
[12] code id=init_seed_write json=1406-1541 lines=122 | PC_FQ = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config" | defs: _merge_pipeline_config, _merge_watermark, _merge_registry, _apply_seed
[13] code id=init_verify json=1542-1556 lines=30 | verify_errors = [] | defs: none
[14] code id=init_exit json=1557-1571 lines=7 | summary = { | defs: none

### notebooks/NB_GLD_SRV_POI_INFO.ipynb (28306 bytes)

[0] markdown id=srvinfomd json=unknown lines=14 | NB_GLD_SRV_POI_INFO | defs: none
[1] code id=srvinfoparam json=unknown lines=8 | p_exec_id = "" | defs: none
[2] code id=srvinforun json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=srvinfohours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[4] code id=srvinfobuild json=unknown lines=213 | ENT_COLS = ("poi_id", "poi_name", "source_name", "business_sector", "business_ca | defs: _require, _destination, _rating, _reviews, _cover, _price, build, _text_or_null
[5] code id=srvinfores json=unknown lines=1 | RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_n | defs: none
[6] code id=srvinfoexit json=unknown lines=1 | notebookutils.notebook.exit(finish_node(RES)) | defs: none

### notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb (81114 bytes)

[0] markdown id=lgpmd json=unknown lines=9 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=unknown lines=4 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=unknown lines=38 | import re | defs: ddl_hint
[4] code id=lgphours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=unknown lines=150 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, legacy_upsert_sql, map_sync_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=lgpmain json=unknown lines=754 | import inspect | defs: _workspace_name, _history_version, _src, old, stale_count, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j

### docs/context/mapping_gld_srv_poi_info.md (23831 bytes)

# Mapping GLD Service POI | L3-L355
## 1. Table: `gld_srv_poi_info` | L5-L355
### 1.1. Xử lý | L9-L34
### 1.6 Grain và địa chỉ đã chốt — 20261116-enr-lang-destination-from-bronze | L35-L44
### 1.2. Field Mapping | L45-L90
### 1.3. Operating Hours Transform | L91-L139
### 1.4. Operating Hours Examples | L140-L329
#### Case 1 | L142-L266
#### Case 2 | L267-L329
### 1.5. Operating Hours Transform — partner | L330-L355
