# Architect handoff: 20261202-gld-init-legacy-poi-sandbox

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261202-gld-init-legacy-poi-sandbox --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261202-gld-init-legacy-poi-sandbox/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261202-gld-init-legacy-poi-sandbox | phase=triage

## STATE

id: 20261202-gld-init-legacy-poi-sandbox
title: Sandbox INIT and legacy POI map for gld_init tables
status/owner: waiting_architecture/architect
complexity/risk: medium/medium
required: architecture_required=True, evidence_required=False, runtime_required=True
signals: data_model_change, design_tradeoffs, idempotency, runtime_proof_required
gates: evidence=not_required, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=not_required, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: sql-data-reviewer, spark-runtime-reviewer
open findings: none
exceptions: none
scope.files:
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- notebooks/NB_CREATE_DDL.ipynb
- docs/context/mapping_legacy_gold_to_gld_srv.md
- docs/context/02_NAMING_CONVENTION.md

## VALIDATION

PASS

## REQUEST

# Request

## User outcome

Create two hand-run notebooks so partner and third-party (Google) flows can be tested apart from the operating gold tables. The INIT notebook creates six new `gld_init_*` tables in `lh_vv_gold.dbo`. The map notebook writes only those tables. Silver tables the map only reads stay the current silver tables.

Verbatim user request:

```
Tôi cần tạo nhanh notebook INIT và Setup map Legacy POI phục vụ việc test tách riêng 2 luồng partner và 3rd-party (google). Hãy tạo những bảng mới tên gld_init_... Bảng silver mà map đọc thì không tạo; lấy từ silver hiện tại.

Cách làm đã chốt:
- Hai notebook chạy tay, cùng kiểu NB_SETUP_INITIAL_DDL và NB_SETUP_LEGACY_GOLD_POI.
- Notebook INIT tạo bảng mới và seed tối thiểu để bảng dùng được. Mặc định chỉ in (p_apply = false).
- Notebook Setup map Legacy POI giữ logic map của NB_SETUP_LEGACY_GOLD_POI. Nguồn gold cũ vẫn là sgr_visitvn_prd_batch.lh_vv_gold.dbo. Đích ghi là bảng gld_init_*, không ghi gld_srv_poi_* hay gld_poi_legacy_id_map.
- Sáu bảng ghi, schema, grain và khóa giữ nguyên bảng gốc, chỉ đổi tiền tố gld_ thành gld_init_:
  gld_init_poi_legacy_id_map, gld_init_srv_poi_info, gld_init_srv_poi_multi_lang, gld_init_srv_poi_review, gld_init_srv_poi_amenity, gld_init_srv_poi_media_gallery.
- Không tạo slv_init_* cho bảng silver mà map chỉ đọc. ref_dictionary_amenities đọc nguyên lh_vv_silver hiện tại.
- Chỉ đặt tên slv_init_* khi architecture chứng minh có bảng silver mới được ghi. Không nhân bản silver nguồn.
- Không thêm cột nghiệp vụ. Không trỏ pipeline định kỳ sang bảng init. Không sửa dữ liệu bảng slv_* và gld_* đang vận hành.
- Đổi bảng nên bật signal data_model_change. Viết handoffs/author-input.md và chạy python scripts/vv.py run-author <task-id> --kind model trước architecture.
```

## Scope

### In scope

- One new hand-run INIT notebook, same style as `NB_SETUP_INITIAL_DDL`: create the six `gld_init_*` tables and the minimum seed those tables need. Default is print only (`p_apply = false`).
- One new hand-run map notebook, same style as `NB_SETUP_LEGACY_GOLD_POI`: keep that notebook's map logic. Old-gold source stays `sgr_visitvn_prd_batch.lh_vv_gold.dbo`. Writes go to the six `gld_init_*` tables.
- Schema, grain, and keys of each new table match the original table. Only the `gld_` prefix becomes `gld_init_`.
- `ref_dictionary_amenities` is read from the current `lh_vv_silver`.
- `runtime-runbook.md` for the Fabric DEV run the user performs.

### Out of scope

- New `slv_init_*` tables that only copy a silver source the map reads.
- New business columns.
- Renaming or retargeting `gld_srv_poi_*`, `gld_poi_legacy_id_map`, or pipeline JSON.
- Writing operating `slv_*` or `gld_*` data.
- Pointing a scheduled pipeline at the init tables.
- Agent execution of the notebooks on Fabric DEV.

## Acceptance criteria

- Hai notebook mới nằm trong notebooks/. INIT tạo đúng sáu bảng gld_init_* ở lh_vv_gold.dbo.
- Map ghi sáu bảng đó và đọc ref_dictionary_amenities ở silver hiện tại.
- Không có bảng slv_init_* chỉ để copy nguồn đọc.
- Pipeline JSON và bảng đích cũ không đổi tên, không đổi đích ghi.
- Có runtime-runbook.md. Agent không chạy notebook trên Fabric DEV.

## Constraints

- Domain: DDL/registry.
- Do not invent columns. Copy them from the repository DDL named in the context list.
- `docs/context/02_NAMING_CONVENTION.md` §2.1 says a new DDL request updates both `NB_SETUP_INITIAL_DDL` and `NB_CREATE_DDL`. The locked approach uses a new INIT notebook. If the implementation deviates from §2.1, record the choice in `decision.md` before editing code.
- Signal `data_model_change` is set. `handoffs/author-input.md` and `python scripts/vv.py run-author <task-id> --kind model` run before architecture.
- Context: `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (toc, then the destination-constant cell and the write cell); `docs/context/mapping_legacy_gold_to_gld_srv.md`; `docs/context/02_NAMING_CONVENTION.md` §2 and §2.1; `notebooks/NB_SETUP_INITIAL_DDL.ipynb` and `notebooks/NB_CREATE_DDL.ipynb` (grep each original table name, DDL only).

## Classification rationale

- Complexity: medium. New gold tables keep the original grain and keys, and both notebooks must be safe to run again. §2.1 DDL placement is a design tradeoff.
- Risk: medium. With apply/run enabled, the notebooks write new tables in the shared gold lakehouse. They do not modify operating `slv_*` or `gld_*` rows, and rollback is dropping the new tables.
- Architecture: required. The six tables have grain, keys, and a write owner. The §2.1 placement is a material tradeoff. Signal `data_model_change` requires `model-design.md` before the Architect.
- Evidence: not required at triage. Column lists and match keys are in the named notebooks. Open a probe only if the Architect returns `EVIDENCE_REQUIRED`.
- Runtime proof: required. The user runs the two notebooks on Fabric DEV from `runtime-runbook.md`. The agent does not.
- Reviewer routing: `sql-data-reviewer` (DDL and MERGE match keys) and `spark-runtime-reviewer` (Fabric notebook contract, Delta writes, `p_apply`). No pipeline reviewer: pipeline JSON stays unchanged. Risk gate is not required at medium risk.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | Hai notebook chạy tay | Hai notebook chạy tay, cùng kiểu NB_SETUP_INITIAL_DDL và NB_SETUP_LEGACY_GOLD_POI. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-02 | Notebook INIT | Notebook INIT tạo bảng mới và seed tối thiểu để bảng dùng được. Mặc định chỉ in (p_apply = false). | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-03 | Nguồn và đích map | Notebook Setup map Legacy POI giữ logic map của NB_SETUP_LEGACY_GOLD_POI. Nguồn gold cũ vẫn là sgr_visitvn_prd_batch.lh_vv_gold.dbo. Đích ghi là bảng gld_init_*, không ghi gld_srv_poi_* hay gld_poi_legacy_id_map. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-04 | Sáu bảng ghi | Sáu bảng ghi, schema, grain và khóa giữ nguyên bảng gốc, chỉ đổi tiền tố gld_ thành gld_init_: gld_init_poi_legacy_id_map, gld_init_srv_poi_info, gld_init_srv_poi_multi_lang, gld_init_srv_poi_review, gld_init_srv_poi_amenity, gld_init_srv_poi_media_gallery. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-05 | Silver chỉ đọc | Không tạo slv_init_* cho bảng silver mà map chỉ đọc. ref_dictionary_amenities đọc nguyên lh_vv_silver hiện tại. Chỉ đặt tên slv_init_* khi architecture chứng minh có bảng silver mới được ghi. Không nhân bản silver nguồn. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-06 | Không đụng vận hành | Không thêm cột nghiệp vụ. Không trỏ pipeline định kỳ sang bảng init. Không sửa dữ liệu bảng slv_* và gld_* đang vận hành. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |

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
- decision.md | 2873 bytes
- evidence/plan.md | 383 bytes | placeholder
- evidence/probes/README.md | 175 bytes | placeholder
- handoffs/author-input.md | 2505 bytes
- model-design.md | 22183 bytes | large: use toc/show
- request.md | 5516 bytes
- resume.md | 90 bytes | placeholder
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 1554 bytes

## NEXT

python scripts/vv.py run-gate 20261202-gld-init-legacy-poi-sandbox

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb (64998 bytes)

[0] markdown id=lgpmd json=unknown lines=5 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=unknown lines=3 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=unknown lines=16 | import re | defs: none
[4] code id=lgphours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=unknown lines=127 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, single_payload, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=lgpmain json=unknown lines=628 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j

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
