# Architect handoff: 20261130-enr-ml-poi-name-review-summary

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261130-enr-ml-poi-name-review-summary --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261130-enr-ml-poi-name-review-summary/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261130-enr-ml-poi-name-review-summary | phase=triage

## STATE

id: 20261130-enr-ml-poi-name-review-summary
title: Add poi_name and review_summary on silver and gold multi-lang
status/owner: waiting_architecture/architect
complexity/risk: medium/medium
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: data_model_change, data_evidence_required, runtime_proof_required
gates: evidence=pass, architecture=evidence_required, local_verification=pending, specialist_review=pending, risk_gate=not_required, runtime=pending
rounds: verification=0, review=0, architecture=1, runtime_failure=0
reviewers: sql-data-reviewer, spark-runtime-reviewer, state-correctness-reviewer
open findings: none
exceptions: none
scope.files:
- notebooks/NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.ipynb
- notebooks/NB_GLD_SRV_POI_MULTI_LANG.ipynb
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb
- notebooks/NB_CREATE_DDL.ipynb
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- tests/test_enr_poi_contract.py
- tests/test_srv_poi_serving_contract.py
- tests/test_initial_ddl_contract.py
- tests/test_gld_srv_poi_contract.py
- tests/test_legacy_gold_poi_init_contract.py
- tests/test_enr_extract_contract.py
- docs/context/mapping_gld_srv_poi_multi_lang.md
- docs/context/mapping_legacy_gold_to_gld_srv.md
- docs/context/NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.md
- docs/context/03_OPERATOR_GUIDE.md
- docs/context/01_DATA_MODEL.md
- docs/context/CTRL_TABLES_CONTEXT.md

## VALIDATION

PASS

## RESUME

Status: waiting_evidence

Done this session:
- Recorded D-07. U-1 accepted: init fills `review_summary` only on keys from `poi_enrichment_display` joined to `gld_poi_legacy_id_map`, after the `gld_srv_poi_info` parent filter. `ai_enriched_poi` does not add keys.
- P2 is explained and not recorded. Recommendation: write null, because that row has no `slv_enr_poi_info_multi_lang` source. The 3 partner `LEGACY_INIT` keys have no nonempty summary today.

Next action: After the user chooses P2, open a new chat. Main records it, reruns `run-author --kind model`, then `run-gate`. Stop until architecture PASS. Do not edit notebooks before that.

Read next:
- `.ai/tasks/20261130-enr-ml-poi-name-review-summary/decision.md` section `Quyết định hiện hành` D-05 and D-07
- `docs/context/mapping_gld_srv_poi_multi_lang.md` section 1.1, the P2 bullets

Waiting on: P2 choice. Null, or keep the current gold `review_summary` when the pipeline updates a P2 row.

## REQUEST

# Request

## User outcome

`lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` carries `poi_name` and `review_summary` from the locked bronze paths, and `lh_vv_gold.dbo.gld_srv_poi_multi_lang` writes those two columns with the google and partner rules below. `review_summary` stays on gold only. The legacy init can carry `review_summary`, and the operator guide matches the locked rules.

## Scope

One task for silver, gold, legacy init, and the context docs. Do not split it.

### In scope

- `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang`, grain unchanged `(poi_id, lang)`.
  - Add `poi_name` STRING from `brz_enrichment_result.data.poi_name`.
  - Add `review_summary` STRING from `brz_enrichment_result.data.review_summary`.
  - Writer: `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV`, `event_type` LANG.
  - Current DDL and an idempotent patch live in the DDL notebook already used for this table (`NB_CREATE_DDL`, `NB_SETUP_INITIAL_DDL`).
- `lh_vv_gold.dbo.gld_srv_poi_multi_lang`, notebook `NB_GLD_SRV_POI_MULTI_LANG`. Match the source with `lower(trim(source_name))`, the same partner test the notebook already uses.
  - `poi_name` when `source_name` is google: `slv_enr_poi_info_multi_lang.poi_name`.
  - `poi_name` when `source_name` is partner: `slv_pn_business_service_i18ns.name` when trim still leaves a value. When that name is null, empty, or there is no i18n row for the same `(poi_id, lang)`, use `slv_enr_poi_info_multi_lang.poi_name`. On P2, no silver row for that key means the fallback is null.
  - `review_summary` when `source_name` is google: `slv_enr_poi_info_multi_lang.review_summary`.
  - `review_summary` when `source_name` is partner, including P2: null. Do not read silver `review_summary`.
  - `source_name` null or any value other than google and partner: stop with `USER_DECISION`. Do not apply the google rule.
- `review_summary` exists only on gold. Do not add it to `sql/postgres/gld_srv_serve.pg.sql`, entities, DTOs, or the API. If a contract test requires every gold column to be copied to PostgreSQL, keep `review_summary` in the gold-only column group.
- `load_init`:
  - `review_summary` is part of the `LEGACY_INIT` load in `NB_SETUP_LEGACY_GOLD_POI` and of `docs/context/mapping_legacy_gold_to_gld_srv.md`, section `gld_srv_poi_multi_lang`.
  - The runbook records a Fabric DEV rerun of that init. Insert only new keys and update only rows with `load_origin = LEGACY_INIT`. Do not modify pipeline rows. The agent does not run Fabric.
  - D-01, user 2026-11-30: `review_summary` comes from `ai_enriched_poi.ref_review_summary`. That column name is not in the repository. Do not invent its type, nullability, or grain. The probe `probe_legacy_ref_review_summary.py` must land before model design uses it.
- Context docs, updated in this task before review: every context file that describes columns or rules of `slv_enr_poi_info_multi_lang`, `gld_srv_poi_multi_lang`, or the `LEGACY_INIT` load of this gold table. Required: `mapping_gld_srv_poi_multi_lang.md`, `mapping_legacy_gold_to_gld_srv.md`, `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.md`, and the matching sections of `03_OPERATOR_GUIDE.md`. Also `01_DATA_MODEL.md` where these tables appear, and `CTRL_TABLES_CONTEXT.md` where it states the enrichment registry column count and paths.

### Out of scope

- `services/data-serving-service`.
- `docs/poi-serving-api/`.
- Notebook or DDL edits before the evidence, model, and architecture gates this request requires.
- A second task for silver, gold, init, or docs.
- Invented columns, keys, grain, or legacy fields.

## Acceptance criteria

- Silver has both columns, and the LANG writer reads the two locked paths.
- Gold `poi_name` and `review_summary` follow the four google/partner rules above, including P2 and a missing i18n row.
- PostgreSQL and the API stay unchanged because of `review_summary`.
- `LEGACY_INIT` can carry `review_summary`, and the runbook has the init rerun step.
- The context docs listed above match the locked rules.
- `python scripts/vv.py verify 20261130-enr-ml-poi-name-review-summary` is PASS before review.

## Constraints

- Business reason: gold multi-lang currently writes `poi_name = NULL`. The per-language name and review summary come from enrichment. A partner name prefers the i18n translation.
- JSON paths `data.poi_name` and `data.review_summary` are locked.
- Do not invent a type, nullability, key, grain, or legacy source field.
- Fast lane does not apply: this changes behavior and columns across more than two files.

## Classification rationale

- Complexity: `medium`. The change adds columns and replaces the gold `poi_name` null write across the enrichment extract, the gold recompute, the legacy init, DDL, tests, and context docs. Signals: `data_model_change`, `data_evidence_required`, `runtime_proof_required`.
- Risk: `medium`. The behavior change is bounded. The existing LANG event-order predicate and the existing `LEGACY_INIT` insert/update predicate stay in place. New values are nullable strings. Rollback is the notebook and DDL revert. This is not fast lane (`complexity=low`, `risk_level=low`, no behavior change, at most two files).
- Architecture: required. The value crosses bronze JSON, silver, and gold, and the scoped source set is more than eight files. `data_model_change` also requires `model-design.md` before the Architect. Grain stays `(poi_id, lang)`.
- Evidence: required. `payload-shape.md` of `20261116-enr-lang-destination-from-bronze` lists `poi_name` and `review_summary` as keys only and says it does not assert types or nullability. No result file in that task counts either path. Type and null stay unresolved until the probe in this task.
- Runtime proof: required for the Fabric DEV `LEGACY_INIT` rerun. The agent does not run that step.
- Reviewer routing: `sql-data-reviewer` (Spark SQL and Delta MERGE, joins, types, grain), `spark-runtime-reviewer` (Fabric notebook and Delta write), `state-correctness-reviewer` (CDC MERGE durability and the rule that init does not update pipeline rows). Not `fabric-pipeline-reviewer` (no pipeline JSON). Not `api-contract-reviewer`, `app-security-reviewer`, or `jpa-performance-reviewer` (no API, entity, DTO, or PostgreSQL change). Not `risk-gate` (`risk_level` is `medium`).


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | LEGACY_INIT review_summary | review_summary lấy từ ai_enriched_poi.ref_review_summary. | Người dùng, 2026-11-30 | 2026-11-30 |
| D-02 | Vị trí cột U-5 | Silver: `poi_name` và `review_summary` ngay sau `translated_at`. Gold: `review_summary` ngay sau `local_tips`. | Người dùng, U-5, 2026-11-30 | 2026-11-30 |
| D-03 | LEGACY_INIT nhiều giá trị U-2 | Nhiều `ref_review_summary` nonempty khác nhau trên một khóa thì NULL. Nonempty đi với null hoặc chuỗi rỗng thì giữ nonempty. Chỉ chuỗi rỗng, chỉ null, hoặc cả null và chuỗi rỗng thì NULL. | Người dùng, U-2, 2026-11-30 | 2026-11-30 |
| D-04 | Silver chuỗi rỗng | Writer LANG của `slv_enr_poi_info_multi_lang` giữ chuỗi rỗng `""`. Không đổi `""` thành null. | Người dùng, U-2, 2026-11-30 | 2026-11-30 |
| D-05 | Gold partner review_summary | Silver ghi `review_summary` cho partner như mọi nguồn. Gold P1 lấy `slv_enr_poi_info_multi_lang.review_summary`. P2 ghi null. | Người dùng, U-3 và P2, 2026-11-30 | 2026-11-30 |
| D-06 | Nguồn lạ U-4 | P1 có `source_name` null hoặc khác google và partner: giữ dòng, `poi_name` và `review_summary` là null, đếm cảnh báo, không dừng node. | Người dùng, U-4 phương án B, 2026-11-30 | 2026-11-30 |
| D-07 | Khóa init U-1 | `review_summary` chỉ điền vào khóa do `poi_enrichment_display` nối `gld_poi_legacy_id_map` tạo ra, sau lọc `poi_id` có trong `gld_srv_poi_info`. `ai_enriched_poi` không thêm khóa. | Người dùng, U-1, 2026-11-30 | 2026-11-30 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## ARCHITECTURE

RESULT: EVIDENCE_REQUIRED
size: 38864 bytes

## FILES

- architecture.md | 38864 bytes | large: use toc/show
- decision.md | 4891 bytes
- evidence/plan.md | 5003 bytes
- evidence/probes/probe_gold_ml_no_entity.py | 3451 bytes
- evidence/probes/probe_gold_ml_source_class.py | 1847 bytes
- evidence/probes/probe_lang_poi_name_review_summary_types.py | 4276 bytes
- evidence/probes/probe_legacy_ref_review_summary.py | 2455 bytes
- evidence/probes/probe_legacy_review_conflict.py | 3053 bytes
- evidence/probes/probe_silver_ml_backfill.py | 3015 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/probe_gold_ml_no_entity.txt | 326 bytes
- evidence/results/probe_gold_ml_source_class.txt | 100 bytes
- evidence/results/probe_lang_poi_name_review_summary_types.txt | 281 bytes
- evidence/results/probe_legacy_ref_review_summary.txt | 195 bytes
- evidence/results/probe_legacy_review_conflict.txt | 285 bytes
- evidence/results/probe_silver_ml_backfill.txt | 693 bytes
- handoffs/architect.md | 35169 bytes | large: use toc/show
- handoffs/author-input.md | 2237 bytes
- model-design.md | 11070 bytes
- request.md | 6305 bytes
- resume.md | 976 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 2153 bytes

## NEXT

python scripts/vv.py run-gate 20261130-enr-ml-poi-name-review-summary

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### notebooks/NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.ipynb (65524 bytes)

[0] markdown id=enr00 json=3-10 lines=14 | NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV | defs: none
[1] code id=enr01 json=11-28 lines=16 | pl_name                 = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00"   # @pipeline | defs: none
[2] code id=enr02 json=29-43 lines=1 | %run NB_LIB_EXTRACT_RAWDATA | defs: none
[3] markdown id=enr03 json=44-61 lines=11 | Hằng số nguồn `cms_raw_data` | defs: none
[4] code id=enr04 json=62-108 lines=33 | import uuid | defs: none
[5] markdown id=enr05 json=109-139 lines=24 | A. Đọc raw, phân loại và dựng tài liệu | defs: none
[6] code id=enr06 json=140-154 lines=261 | def event_is_newer(candidate, applied): | defs: event_is_newer, path_value, block_col, doc_value, spec_paths, is_scoped, top_fields, doc_columns, read_raw, classify_docs, blank, presence, bad_shape, profile_docs, reject_frame, doc_source_payload, doc_reject_rows
[7] markdown id=enr07 json=155-186 lines=25 | B. Xử lý 1 bảng: tách dòng → chuyển kiểu, khoá → lọc theo state → bản mới nhất → | defs: none
[8] code id=enr08 json=187-559 lines=359 | def expand_rows(spec: TableSpec, docs: DataFrame) -> DataFrame: | defs: expand_rows, part_value, build_table_rows, typed, table_stats, as_int, resolve_latest, build_merge_sql, merge_into_target, doc_state_latest, element_reject_rows, _run_table, process_table
[9] markdown id=enr09 json=560-571 lines=5 | C. Commit | defs: none
[10] code id=enr10 json=572-597 lines=12 | def commit(classified: DataFrame, profile: Profile, results: list, ctx: RunConte | defs: commit
[11] markdown id=enr11 json=598-609 lines=5 | Main | defs: none
[12] code id=enr12 json=610-755 lines=129 | def build_context() -> RunContext: | defs: build_context, check_config, process_run, run_extract
[13] code id=enr13 json=756-777 lines=8 | _summary_json = json.dumps(RUN_SUMMARY, ensure_ascii=False, default=str) | defs: none
[14] markdown id=enr14 json=778-790 lines=6 | Vận hành | defs: none

### notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb (59860 bytes)

[0] markdown id=lgpmd json=3-14 lines=5 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=15-31 lines=3 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=32-46 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=47-76 lines=16 | import re | defs: none
[4] code id=lgphours json=77-189 lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=190-330 lines=127 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, single_payload, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=lgpmain json=331-957 lines=613 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j

### notebooks/NB_CREATE_DDL.ipynb (472612 bytes)

[0] markdown id=b0b1203a-7c40-48bf-bfc9-7b29d7064bdc json=3-25 lines=6 | NB_CREATE_DDL — 7 bảng control `lh_vv_ctrl.dbo` | defs: none
[1] markdown id=b7e4c1a0-6f28-4d3e-9a15-2c8d0e4f6a91 json=26-36 lines=4 | Ghi chú migration 08/10 | defs: none
[2] markdown id=d20a367e-98da-4b91-9237-dd2b2cebfeae json=37-54 lines=1 | Tạo bảng ctrl_mng_pipeline_config | defs: none
[3] code id=80154b61-ea1a-415b-834c-3c07d689d036 json=55-177 lines=108 | %%sql | defs: none
[4] markdown id=<none> json=178-188 lines=5 | Reset silver (DROP/DELETE) không nằm trong luồng tạo bảng. | defs: none
[5] code id=502cd242 json=189-242 lines=40 | %%sql | defs: none
[6] markdown id=a0c11600-5f15-4ec4-ab3b-cd590b5ce6a8 json=243-260 lines=1 | Tạo bảng ctrl_mng_watermark | defs: none
[7] markdown id=e80b9799-8de0-4319-8c62-be8096d373c8 json=261-288 lines=11 | **[SỬA 03/10] Bỏ cell MERGE watermark từ `lh_vv_bronze.partner.brz_watermark`**  | defs: none
[8] code id=3ea73e14-6a1f-42a5-b960-34123b0a3fc4 json=289-304 lines=51 | %%sql | defs: none
[9] markdown id=ed3d2dc0-d9f4-4cd7-b5aa-5e65afb7aca0 json=305-322 lines=1 | Tạo bảng ctrl_cfg_schema_registry | defs: none
[10] code id=d06c9671-6b88-4afa-97a8-d028f6b9e936 json=323-366 lines=30 | CONFIG_TABLE = "lh_vv_ctrl.dbo.ctrl_cfg_schema_registry" | defs: none
[11] code id=28e2be98-7f9a-41d5-b7f8-b4d4a5baf5ff json=367-915 lines=535 | TABLE_CONFIGS = [ | defs: none
[12] code id=0f228dc1-7bc8-4ed2-a10f-e6125a806e83 json=916-1116 lines=186 | from pyspark.sql.types import ( | defs: resolve_type, flatten_table_configs, validate_rows, seed_registry, show_registry
[13] markdown id=7517dd85-f292-4361-9d9d-6bad3f2e4f34 json=1117-1137 lines=4 | **[THÊM 03/10 - 3P] Seed registry nguồn 3rd-party `brz_3rd_crawler_poi_stream`** | defs: none
[14] code id=e9c137c5-c9fc-4f8f-a925-bc511cfd71a7 json=1138-1335 lines=184 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _off
[15] code id=0271d481-4188-43ab-8cb4-03acd3452550 json=1336-1355 lines=5 | seed_registry(TABLE_CONFIGS_3P, "lh_vv_bronze.dbo", "brz_3rd_crawler_poi_stream" | defs: none
[16] markdown id=5c2996a4-3ddc-4924-8645-c0cc545cdd63 json=1356-1373 lines=1 | Tạo các bảng log & debug | defs: none
[17] code id=7dad05d9-20f0-4ab4-af1e-dec1dfe5d8cb json=1374-1515 lines=127 | %%sql | defs: none
[18] code id=ea524452-c135-4ef4-b4a8-3a076fa67ee7 json=1516-1551 lines=22 | GOLD_LOG_COLUMNS = ( | defs: none
[19] markdown id=de14c4c2-7925-4582-b080-8b0a660fb99c json=1552-1569 lines=1 | Kiểm tra cấu hình | defs: none
[20] code id=6e95fc60-2ef9-47af-a250-95844179c188 json=1570-1655 lines=71 | %%sql | defs: none
[21] code id=5784a286-d45c-4be8-8223-5a43800b6e2b json=1656-1690 lines=17 | %%sql | defs: none
[22] markdown id=enrddlmd json=1691-1700 lines=3 | [THÊM 13/10] Gold enr và cạnh PL_VV_TRANS_SLV_TO_ENR_15P | defs: none
[23] code id=enrddlpy json=1701-1844 lines=130 | PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCo | defs: _ddl, _expected_type
[24] markdown id=nonenrmd json=1845-1857 lines=1 | [THÊM 19/10] 20261019-poi-entity-non-enrich | defs: none
[25] code id=nonenrpy json=1858-1935 lines=64 | import re | defs: category_group, with_category_group
[26] markdown id=dictseedmd json=1936-1943 lines=1 | [THÊM 20/10] 20261020-dictionary-seed-from-mapping | defs: none
[27] code id=dictseedpy json=1944-1994 lines=37 | AM_FQ = "lh_vv_silver.dbo.ref_dictionary_amenities" | defs: none
[28] markdown id=entwebmd json=1995-2002 lines=1 | [THÊM 20/10] 20261020-entity-drop-op-cols-add-website | defs: none
[29] code id=entwebpy json=2003-2118 lines=102 | CFG = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config" | defs: lock_is_free
[30] markdown id=amenpnmd json=2119-2132 lines=7 | [THÊM 18/11] 20261118-amenity-poi-id-align | defs: none
[31] code id=amenpnpy json=2133-2281 lines=140 | import uuid | defs: _refresh_lock, _edges
[32] markdown id=enrinfomd json=2282-2289 lines=1 | [THÊM 21/10] 20261021-refresh-gld-enr-poi-info | defs: none
[33] code id=enrinfopy json=2290-2516 lines=213 | import uuid | defs: _schema, _create
[34] markdown id=mvpoimd json=2517-2524 lines=1 | [THÊM 21/10] 20261021-move-poi-nodes-enr-15p-cleanup | defs: none
[35] code id=mvpoipy json=2525-2758 lines=220 | import uuid | defs: _names, _n, _node_edges, _info_edges
[36] markdown id=enrflagmd json=2759-2766 lines=1 | [THÊM 22/10] 20261022-enr-landing-and-gld-flags | defs: none
[37] code id=enrflagpy json=2767-3033 lines=253 | import uuid | defs: _want, _schema, _create_sql, _missing_flags, _add_flags, _edge_rows
[38] markdown id=ohpassmd json=3034-3041 lines=1 | [THÊM 23/10] 20261023-entity-opening-hours-passthrough | defs: none
[39] code id=ohpasspy json=3042-3245 lines=190 | import uuid | defs: _rows, _active, _refresh_lock, _column
[40] markdown id=peholmd json=3246-3253 lines=1 | [THÊM 23/10] 20261023-entity-phone-email-holiday | defs: none
[41] code id=peholpy json=3254-3317 lines=50 | ENTITY_FQ = "lh_vv_silver.dbo.slv_poi_entity_non_enrich" | defs: _fields, _issues
[42] markdown id=srvpoimd json=3318-3329 lines=5 | [THÊM 24/10] 20261024-gld-srv-poi-from-mapping | defs: none
[43] code id=srvpoipy json=3330-3548 lines=205 | import uuid | defs: _want, _schema, _create_sql, _edge_rows, _refresh_lock
[44] markdown id=srvratemd json=3549-3560 lines=5 | [THÊM 26/10] 20261025-gld-srv-poi-info-rating-review | defs: none
[45] code id=srvratepy json=3561-3741 lines=167 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[46] markdown id=mediaddlmd json=3742-3751 lines=3 | [THÊM 26/10] 20261025-poi-media-and-srv-amenity | defs: none
[47] code id=mediaddlpy json=3752-3951 lines=186 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock, _create_sql
[48] markdown id=amenddlmd json=3952-3963 lines=5 | [THÊM 26/10] 20261025-poi-media-and-srv-amenity | defs: none
[49] code id=amenddlpy json=3964-4155 lines=178 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock, _create_sql
[50] markdown id=plcadmd json=4156-4166 lines=4 | [THÊM 26/10] 20261026-pl-name-cadence-suffix | defs: none
[51] code id=plcadpy json=4167-4420 lines=240 | import uuid | defs: _n, _lock_rows, _refresh_lock, _issues
[52] markdown id=mlexpmd json=4421-4429 lines=2 | [THÊM 26/10] 20261026-add-poi-multi-lang-experience | defs: none
[53] code id=mlexppy json=4430-4581 lines=138 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[54] markdown id=srvrevmd json=4582-4591 lines=3 | [THÊM 27/10] 20261026-gld-srv-poi-review | defs: none
[55] code id=srvrevpy json=4592-4800 lines=195 | import uuid | defs: _want, _schema, _edge_rows, _create_sql, _refresh_lock
[56] markdown id=rvi18nenrmd json=4801-4810 lines=3 | [THÊM 04/11] 20261104-poi-review-src-and-partner-i18n (1/2) | defs: none
[57] code id=rvi18nenrpy json=4811-4973 lines=149 | import uuid | defs: _want, _schema, _edges, _refresh_lock
[58] markdown id=rvi18ngldmd json=4974-4983 lines=3 | [THÊM 04/11] 20261104-poi-review-src-and-partner-i18n (2/2) | defs: none
[59] code id=rvi18ngldpy json=4984-5136 lines=139 | import uuid | defs: _want, _schema, _edges, _refresh_lock
[60] markdown id=mlsrcmd json=5137-5146 lines=3 | [THÊM 04/11] 20261104-gld-srv-multi-lang-i18n-without-enr | defs: none
[61] code id=mlsrcpy json=5147-5265 lines=105 | import uuid | defs: _want, _schema, _refresh_lock
[62] markdown id=cmscfgmd json=5266-5275 lines=3 | [THÊM 08/11] 20261104-extract-cms-raw-data | defs: none
[63] code id=cmscfgpy json=5276-5385 lines=96 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _cms_ts, _cms
[64] markdown id=srvcovermd json=5386-5396 lines=4 | [THÊM 08/11] 20261108-gld-srv-poi-info-cover | defs: none
[65] code id=srvcoverpy json=5397-5588 lines=178 | import uuid | defs: _want, _schema, _edge_rows, _refresh_lock
[66] markdown id=poidestmd json=5589-5599 lines=4 | [THÊM 12/11] 20261112-poi-destination-name-api | defs: none
[67] code id=poidestpy json=5600-5765 lines=152 | import uuid | defs: _want, _schema, _accepted, _anchor, _refresh_lock
[68] markdown id=enrmergemd json=5766-5773 lines=1 | [THÊM 12/11] 20261112-enr-poi-append-to-merge | defs: none
[69] code id=enrmergepy json=5774-5950 lines=163 | import uuid | defs: _release_lock, _refresh_lock, _types, _modes, _run
[70] markdown id=srvactivemd json=5951-5961 lines=4 | [THÊM 16/11] 20261116-srv-poi-info-is-active | defs: none
[71] code id=srvactivepy json=5962-6089 lines=114 | import uuid | defs: _want, _schema, _refresh_lock
[72] markdown id=enrbrzcfgmd json=6090-6101 lines=5 | B3 — cell `enrbrzcfgpy` | defs: none
[73] code id=enrbrzcfgpy json=6102-6213 lines=98 | def _enr(path, typ="string", rule=None): | defs: _enr
[74] markdown id=enrbrzmd json=6214-6225 lines=5 | B2 — cell `enrbrzpy` | defs: none
[75] code id=enrbrzpy json=6226-6240 lines=269 | def plan_rewrite(current, target, renames, drops): | defs: plan_rewrite, should_auto_restore, _touch_locks, _head, _fence, _confirm_skip, rewrite_table, _norm, _take
[76] markdown id=enrgldmd json=6241-6252 lines=5 | B5 — cell `enrgldpy` | defs: none
[77] code id=enrgldpy json=6253-6267 lines=257 | def plan_rewrite(current, target, renames, drops): | defs: plan_rewrite, should_auto_restore, _touch_locks, _head, _fence, _confirm_skip, rewrite_table, _norm
[78] markdown id=legacyidmd json=6268-6282 lines=3 | [THÊM 19/11] 20261119-legacy-gold-poi-init | defs: none
[79] code id=legacyidpy json=6283-6418 lines=122 | import uuid | defs: _want, _schema, _exists, _refresh_lock
[80] markdown id=lgpnamemd json=6419-6426 lines=1 | [THÊM 25/11] 20261125-legacy-init-destination-and-poi-name — thêm `poi_name` STR | defs: none
[81] code id=lgpnamepy json=6427-6532 lines=97 | import uuid | defs: _fields, _exists, _refresh_lock
[82] markdown id=oldpricemd json=6533-6543 lines=4 | [THÊM 26/11] 20261126-gld-srv-old-address-price-story | defs: none
[83] code id=oldpricepy json=6544-6778 lines=221 | import uuid | defs: _want, _fields, _names, _edge_rows, _refresh_lock
[84] markdown id=destportalmd json=6779-6788 lines=3 | [THÊM 26/11] 20261126-legacy-init-enriched-cols-and-dest-portal | defs: none
[85] code id=destportalpy json=6789-7007 lines=205 | import uuid | defs: _proj, _schema, _shape, _plan, _counts, _head, _take, _touch_lock
[86] markdown id=pnl2edgemd json=7008-7017 lines=3 | [THÊM 27/11] 20261127-slv-pn-product-l2-transform | defs: none
[87] code id=pnl2edgepy json=7018-7192 lines=161 | import uuid | defs: _target_edges, _refresh_lock
[88] markdown id=gldprdddlmd json=7193-7202 lines=3 | gld_srv_product_offer | defs: none
[89] code id=gldprdddlpy json=7203-7402 lines=186 | import uuid | defs: _want, _schema, _edge_rows, _gia_han_khoa

### notebooks/NB_SETUP_INITIAL_DDL.ipynb (234478 bytes)

[0] markdown id=init_md json=3-10 lines=7 | NB_SETUP_INITIAL_DDL | defs: none
[1] code id=init_param json=11-28 lines=1 | p_apply = "false" | defs: none
[2] code id=init_run json=29-43 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=init_tables json=44-599 lines=576 | PROPS = "'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCo | defs: _q, create_sql, schema_diff
[4] code id=init_cfg_partner json=600-614 lines=535 | TABLE_CONFIGS = [ | defs: none
[5] code id=init_cfg_3p json=615-812 lines=184 | _S = "lh_vv_silver.dbo" | defs: _str, _bool, _off
[6] code id=init_cfg_cms json=813-870 lines=44 | def _cms_ts(path): | defs: _cms_ts, _cms
[7] code id=init_cfg_enr json=871-931 lines=47 | def _enr(path, typ="string", rule=None): | defs: _enr
[8] code id=init_registry_pure json=932-946 lines=139 | import re | defs: resolve_type, flatten_table_configs, validate_rows
[9] code id=init_seed_ctrl json=947-1093 lines=133 | _FL00, _ENR = "PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00", "PL_VV_TRANS_SLV_TO_ENR_ | defs: none
[10] code id=init_seed_place_type json=1094-1562 lines=455 | import re | defs: validate_seed
[11] code id=init_seed_amenity json=1563-1867 lines=291 | import re | defs: amenity_keys, amenity_code, amenity_seed_rows, validate_seed
[12] code id=init_plan json=1868-1882 lines=148 | import json | defs: _missing, _dup_keys, _target_dup_keys
[13] code id=init_ddl json=1883-1897 lines=20 | def _create_enr_schema(): | defs: _create_enr_schema, _create
[14] code id=init_seed_write json=1898-2091 lines=180 | PC_FQ = "lh_vv_ctrl.dbo.ctrl_mng_pipeline_config" | defs: _merge_pipeline_config, _merge_watermark, _merge_registry, _merge_place_type, _merge_amenities, _apply_seed
[15] code id=init_verify json=2092-2106 lines=30 | verify_errors = [] | defs: none
[16] code id=init_exit json=2107-2121 lines=7 | summary = { | defs: none

### docs/context/03_OPERATOR_GUIDE.md (82633 bytes)

# Hướng dẫn vận hành nền tảng | L1-L889
## 1. Bảng ctrl | L5-L232
### 1.1 `ctrl_mng_pipeline_config` | L9-L43
### 1.2 `ctrl_mng_watermark` | L44-L75
### 1.3 `ctrl_cfg_schema_registry` | L76-L120
### 1.4 `ctrl_log_run` | L121-L156
### 1.5 `ctrl_log_table_run` | L157-L185
### 1.6 `ctrl_cdc_state` | L186-L202
### 1.7 `ctrl_cdc_reject` | L203-L232
## 2. Data lineage | L233-L576
### 2.1 `gld_enr_poi_info` | L237-L268
### 2.2 `gld_enr_poi_review` | L269-L286
### 2.3 `gld_srv_poi_multi_lang` | L287-L302
### 2.4 `gld_srv_poi_info` | L303-L326
### 2.5 `gld_srv_poi_media_gallery` | L327-L338
### 2.6 `gld_srv_poi_amenity` | L339-L350
### 2.7 `gld_srv_poi_review` | L351-L366
### 2.8 Bảng gold và silver đang ghi | L367-L397
### 2.9 `slv_poi_entity_non_enrich` | L398-L423
### 2.10 `slv_poi_amenity` | L424-L439
### 2.11 `slv_poi_media_info` | L440-L455
### 2.12 Silver L1 | L456-L576
#### 2.12.1 Partner | L460-L515
#### 2.12.2 3rd-party | L516-L543
#### 2.12.3 CMS | L544-L561
#### 2.12.4 Enrichment | L562-L576
## 3. Thêm một field bronze sang silver | L577-L663
### Step 1. Ghi một dòng vào `ctrl_cfg_schema_registry` | L581-L622
### Step 2. Giá trị phải qua được kiểm tra của extract | L623-L638
### Step 3. Chạy notebook extract để thêm cột vật lý | L639-L652
### Step 4. Nạp dữ liệu cũ của cột mới | L653-L663
## 4. Thêm một bảng bronze sang silver | L664-L772
### Step 1. Ghi một dòng `ctrl_mng_pipeline_config` | L668-L701
### Step 2. Ghi mọi cột, kể cả khoá, vào registry | L702-L705
### Step 3. Watermark chỉ khi đây là raw mới | L706-L737
### Step 4. Kiểm tra trước lần ghi dữ liệu | L738-L741
### Step 5. Chạy extract lần đầu | L742-L760
### Step 6. Tắt bảng | L761-L772
## 5. Tham số notebook | L773-L889
### 5.1 `NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV` | L777-L801
### 5.2 `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV` | L802-L824
### 5.3 `NB_00_ORCHES_SLV_TO_ENR` | L825-L832
### 5.4 `NB_00_ORCHES_SLV_TO_GLD` | L833-L889

### docs/context/01_DATA_MODEL.md (36889 bytes)

# 01 — Data Model mới của Visit Vietnam (POI) trên Microsoft Fabric | L1-L406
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
## 11. Hướng sắp tới (chưa làm) | L395-L406

### docs/context/CTRL_TABLES_CONTEXT.md (49723 bytes)

# CTRL_TABLES_CONTEXT — 7 bảng control `lh_vv_ctrl.dbo` | L1-L607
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
## 10. Lịch sử thay đổi (tóm tắt) | L578-L597
## 11. Việc còn lại liên quan ctrl | L598-L607
