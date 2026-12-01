# Architect handoff: 20261201-product-sale-datetime-parse

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261201-product-sale-datetime-parse --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261201-product-sale-datetime-parse/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261201-product-sale-datetime-parse | phase=triage

## STATE

id: 20261201-product-sale-datetime-parse
title: Product sale datetime parse year 58774
status/owner: waiting_architecture/architect
complexity/risk: medium/medium
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: data_evidence_required, runtime_proof_required
gates: evidence=pass, architecture=pending, local_verification=pending, specialist_review=not_required, risk_gate=not_required, runtime=pending
rounds: verification=0, review=0, architecture=1, runtime_failure=0
reviewers: none
open findings: none
exceptions: none
scope.files:
- notebooks/NB_SLV_PN_PRODUCT_SALE.ipynb
- notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb
- notebooks/NB_LIB_EXTRACT_RAWDATA.ipynb
- notebooks/NB_CREATE_DDL.ipynb
- notebooks/NB_SETUP_INITIAL_DDL.ipynb
- tests/test_l1_ts_contract.py
- tests/test_enr_poi_contract.py
- docs/context/02_NAMING_CONVENTION.md
- docs/context/03_OPERATOR_GUIDE.md
- docs/context/NB_LIB_EXTRACT_RAWDATA.md
- docs/context/mapping_slv_pn_product.md
- docs/context/mapping_slv_pn_product_l2.md

## VALIDATION

PASS

## RESUME

# Resume

## Status
user_decision. evidence=pass. architecture=pending, round 1 was EVIDENCE_REQUIRED. p2 is interpreted. Architect round 2 is not started.

## Done this session
Saved `evidence/results/p2_rewrite_path.txt`. D1 reads all three tables. Approved columns for those tables are `src_created_at` and `src_updated_at`. `validity_from` and `validity_to` stay unchanged. Bad values are inside 1e12 to 9999999999999. Active stats hold the five-digit year. Audit timestamps are clean. Section E also shows 13-digit tokens on seven other product tables and 133 twelve-digit tokens on `hotel_rate_plans.valid_to`.

## Next action
Wait for the user scope and threshold choice. Then set D-1, extend `scope.files` if the wide option is chosen, and run `python scripts/vv.py run-gate 20261201-product-sale-datetime-parse`.

## Read next
`.ai/tasks/20261201-product-sale-datetime-parse/evidence/results/p2_rewrite_path.txt` (whole file). `architecture.md` heading `Interpretation` (L195) and `Repair cell`.

## Waiting on
User chooses narrow or wide scope, and whether length 12 stays out of the millisecond bucket.

## REQUEST

# Request

## User outcome

`PL_VV_TRANS_SLV_TO_GLD_30M` completes `NB_SLV_PN_PRODUCT_SALE` and then runs `NB_GLD_SRV_PRODUCT_OFFER`. The Spark job no longer fails with `PARSE_DATETIME_BY_NEW_PARSER` on `58774-09-09 16:50:00.000000`.

## Scope

### In scope

- The failure of `lh_vv_silver.dbo.slv_pn_product_sale` in `NB_SLV_PN_PRODUCT_SALE`.
- `src_created_at` and `src_updated_at` on the nine partner tables whose bronze `created_at` or `updated_at` has 13-digit tokens: `products`, `product_posts`, `product_variants`, `product_attribute_translations`, `product_attribute_values`, `product_attributes`, `product_business_service_relation`, `product_translations`, `product_variant_translations`.
- The extract conversion and the silver rewrite for those columns.

### Out of scope

- Setting `spark.sql.legacy.timeParserPolicy` to `LEGACY` or `CORRECTED` as the fix.
- `hotel_rate_plans.valid_to` and other hotel timestamp columns.
- Partner tables whose bronze `created_at` and `updated_at` have no 13-digit token.
- `validity_from` and `validity_to` on `product_posts`.

## Acceptance criteria

- A Fabric DEV probe names the column and shows whether the raw bronze token is a 10-digit second, a 13-digit millisecond, a longer integer, or a datetime string.
- The pipeline run of this node does not raise `PARSE_DATETIME_BY_NEW_PARSER` for `58774-09-09 16:50:00.000000`.

## Constraints

- Do not infer the epoch unit from the formatted year alone. `docs/context/mapping_slv_pn_product_l2.md` §3 still says the `EPOCH_S_TS` unit on the running data is not concluded.
- Samples at most 50 rows. No personal data, secrets, or production extracts.

## Classification rationale

- Complexity: medium. One bronze `created_at` column mixes 10-digit and 13-digit integers. `EPOCH_S_TS` sends both through `timestamp_seconds`.
- Risk: medium. The repair rewrites timestamp values on the three L1 tables. Rollback is a reload with the previous conversion. Watermark ownership is not decided here.
- Architecture: required. The conversion change and the silver rewrite have more than one viable shape.
- Evidence: satisfied by `evidence/results/p1_product_sale_datetime.txt`.
- Runtime proof: required. Only a Fabric DEV rewrite can show the three tables scan without `PARSE_DATETIME_BY_NEW_PARSER`.
- Reviewer routing: after implementation, `spark-runtime-reviewer` and `sql-data-reviewer`.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-1 | Cột và đường đọc | D1 đọc được ba bảng. Cột sửa là `src_created_at` và `src_updated_at`. `validity_from` và `validity_to` không đổi. Giá trị bad nằm trong 1000000000000 đến 9999999999999. Stats của file đang sống chứa năm 5 chữ số. Audit `created_at` và `updated_at` không bad. Không đặt `timeParserPolicy`. | `evidence/results/p2_rewrite_path.txt` | 2026-12-01 |
| D-2 | Phạm vi bảng | Thêm bảy bảng product có token 13 chữ số: `product_attribute_translations`, `product_attribute_values`, `product_attributes`, `product_business_service_relation`, `product_translations`, `product_variant_translations`, cùng `products`, `product_posts`, `product_variants`. Mỗi bảng chỉ `src_created_at` và `src_updated_at`. Hotel và `valid_to` ở ngoài. | Câu trả lời người dùng `scope=wide` | 2026-12-01 |
| D-3 | Ngưỡng chữ số | Đúng 13 chữ số là mili-giây. Tối đa 10 chữ số là giây. 11, 12 và từ 14 chữ số thành NULL và tính cast-null. Token `0` thành NULL và không tính cast-null. | Câu trả lời người dùng `Cho khuyến nghị` | 2026-12-01 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## ARCHITECTURE

RESULT: EVIDENCE_REQUIRED
size: 30649 bytes

## FILES

- architecture.md | 30649 bytes | large: use toc/show
- decision.md | 4080 bytes
- evidence/plan.md | 2167 bytes
- evidence/probes/p1_product_sale_datetime.py | 5473 bytes
- evidence/probes/p2_rewrite_path.py | 6047 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/p1_product_sale_datetime.txt | 1898 bytes
- evidence/results/p2_rewrite_path.txt | 2512 bytes
- handoffs/architect.md | 29257 bytes | large: use toc/show
- request.md | 2428 bytes
- resume.md | 1130 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 1735 bytes

## NEXT

python scripts/vv.py run-gate 20261201-product-sale-datetime-parse

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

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

### notebooks/NB_LIB_EXTRACT_RAWDATA.ipynb (197211 bytes)

[0] markdown id=a988badc json=unknown lines=43 | NB_LIB_EXTRACT_RAWDATA — Thư viện hàm dùng chung cho các notebook extract raw →  | defs: none
[1] markdown id=7a7cdb73 json=unknown lines=36 | 1. constants — Hằng số dùng chung | defs: none
[2] code id=b756d39b json=unknown lines=53 | import json | defs: none
[3] markdown id=6e25dd3b json=unknown lines=8 | 2. common_utils — Tiện ích chung | defs: none
[4] code id=146e9a83 json=unknown lines=54 | def utc_now() -> datetime: | defs: utc_now, utc_ts_text, to_bool, split_csv, short_error
[5] markdown id=35cdd6a5 json=unknown lines=5 | 3. log_utils — Ghi log | defs: none
[6] code id=d261413d json=unknown lines=19 | _LOG_LOCK = threading.Lock() | defs: log
[7] markdown id=13d334ea json=unknown lines=10 | 4. validation_utils — Kiểm tra tên và kiểu dữ liệu | defs: none
[8] code id=db06dad6 json=unknown lines=54 | _TYPE_CACHE: dict = {} | defs: is_identifier, is_fq_name, quote_name, canonical_type
[9] markdown id=46a8935d json=unknown lines=10 | 5. retry_utils — Thử lại khi lỗi tạm thời | defs: none
[10] code id=e7b1fa18 json=unknown lines=42 | TRANSIENT_MARKERS = ( | defs: is_transient, with_retry
[11] markdown id=6c534aea json=unknown lines=20 | 6. convert_utils — Chuyển kiểu dữ liệu theo `convert_rule` | defs: none
[12] code id=2b674d7f json=unknown lines=560 | CAST_FN = "TRY_CAST" if spark.conf.get("spark.sql.ansi.enabled", "false").lower( | defs: decimal_base64_sql, utc_ts_sql, time_rule_sql, unset_raw_sql, assert_utc_format, derived_sql, _index, _need_object, _tokens, _path, _ident, _int32, parse_convert_arg, json_pick_keys, array_pick_sql, array_pick_cn_sql, array_at_sql, enum_map_sql, array_project_sql, array_project_cn_sql, pos_1based_sql, coalesce_raw_sql, _json_piece, json_pick_sql, json_pick_bad_sql, convert_sql, cast_null_sql, compose_raw_sql, pick_bad_sql, assert_rule_sql
[13] markdown id=14e1047a json=unknown lines=10 | 7. json_utils — Parse chuỗi JSON | defs: none
[14] code id=b1fa6f87 json=unknown lines=37 | JSON_OPTIONS = {"allowUnquotedControlChars": "true", "allowSingleQuotes": "true" | defs: parse_json_strings, is_json_corrupt
[15] markdown id=7701f6f4 json=unknown lines=12 | 8. data_models — Cấu trúc dữ liệu | defs: none
[16] code id=f7f9b4ba json=unknown lines=241 | class ConfigError(Exception): | defs: ConfigError, CastNullError, ColumnSpec, raw_col, is_derived, is_multi_part, paths, part_cols, is_time, can_cast_null, TableSpec, fq_name, is_snapshot, tech_columns, key_cols, toast_cols, src_ref, matches, RunContext, raw_fq, updates_watermark, Profile, events_for, TableResult, duration_ms, release, RunOutcome
[17] markdown id=14b5c866 json=unknown lines=18 | 9. config_utils — Nạp và kiểm tra cấu hình | defs: none
[18] code id=c07e92e4 json=unknown lines=299 | def table_has(table: str, *cols: str) -> bool: | defs: table_has, snapshot_path_error, parse_dedup_order, build_table_specs, load_table_specs
[19] markdown id=5115885c json=unknown lines=12 | 10. delta_utils — Thao tác bảng Delta | defs: none
[20] code id=199f08eb json=unknown lines=237 | def current_version(table: str) -> int: | defs: current_version, target_ddl, ensure_target, run_merge, append_rows, DeltaReadUnsupported, VersionGapError, table_detail, delta_added_files, read_delta_files
[21] markdown id=225aecf5 json=unknown lines=19 | 11. run_control_utils — Điều khiển lần chạy qua bảng control | defs: none
[22] code id=6c9f44c8 json=unknown lines=465 | def load_watermark(ctx: RunContext) -> None: | defs: load_watermark, pin_snapshot, version_gap_reason, _gap, choose_read_mode, read_incremental, project, watermark_has, _abandon_stale_runs, claim_run, update_watermark, _lock_expired_sql, read_lock, acquire_lock, release_lock, finalize_watermark, run_log_row, write_run_log, table_log_row, decide_status, build_summary
[23] markdown id=7c88672c json=unknown lines=8 | 12. parallel_utils — Chạy song song theo wave | defs: none
[24] code id=a26aa5fe json=unknown lines=38 | def run_in_waves(items_by_priority: dict, worker: Callable, max_parallel: int, r | defs: run_in_waves
[25] markdown id=34abdb02 json=unknown lines=23 | 13. state_reject_utils — State theo entity và bảng reject | defs: none
[26] code id=86d1585b json=unknown lines=147 | STATE_COLUMNS = ["trg_schema", "trg_tbl", "entity_key", "src_schema", "src_tbl", | defs: event_order, load_state, state_rows, state_order_sql, src_partition_cond, commit_state, merge_rejects
[27] markdown id=af754784 json=unknown lines=13 | 14. table_flow_utils — Khung chạy dùng chung | defs: none
[28] code id=b8ace127 json=unknown lines=145 | def process_with_retry(spec: TableSpec, wave: int, ctx: RunContext, body: Callab | defs: process_with_retry, run_tables, skipped, run_controlled

### notebooks/NB_CREATE_DDL.ipynb (529021 bytes)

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

### notebooks/NB_SETUP_INITIAL_DDL.ipynb (243670 bytes)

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

### docs/context/03_OPERATOR_GUIDE.md (83589 bytes)

# Hướng dẫn vận hành nền tảng | L1-L894
## 1. Bảng ctrl | L5-L232
### 1.1 `ctrl_mng_pipeline_config` | L9-L43
### 1.2 `ctrl_mng_watermark` | L44-L75
### 1.3 `ctrl_cfg_schema_registry` | L76-L120
### 1.4 `ctrl_log_run` | L121-L156
### 1.5 `ctrl_log_table_run` | L157-L185
### 1.6 `ctrl_cdc_state` | L186-L202
### 1.7 `ctrl_cdc_reject` | L203-L232
## 2. Data lineage | L233-L579
### 2.1 `gld_enr_poi_info` | L237-L268
### 2.2 `gld_enr_poi_review` | L269-L286
### 2.3 `gld_srv_poi_multi_lang` | L287-L304
### 2.4 `gld_srv_poi_info` | L305-L328
### 2.5 `gld_srv_poi_media_gallery` | L329-L340
### 2.6 `gld_srv_poi_amenity` | L341-L352
### 2.7 `gld_srv_poi_review` | L353-L368
### 2.8 Bảng gold và silver đang ghi | L369-L399
### 2.9 `slv_poi_entity_non_enrich` | L400-L425
### 2.10 `slv_poi_amenity` | L426-L441
### 2.11 `slv_poi_media_info` | L442-L457
### 2.12 Silver L1 | L458-L579
#### 2.12.1 Partner | L462-L517
#### 2.12.2 3rd-party | L518-L545
#### 2.12.3 CMS | L546-L563
#### 2.12.4 Enrichment | L564-L579
## 3. Thêm một field bronze sang silver | L580-L668
### Step 1. Ghi một dòng vào `ctrl_cfg_schema_registry` | L584-L625
### Step 2. Giá trị phải qua được kiểm tra của extract | L626-L641
### Step 3. Chạy notebook extract để thêm cột vật lý | L642-L655
### Step 4. Nạp dữ liệu cũ của cột mới | L656-L668
## 4. Thêm một bảng bronze sang silver | L669-L777
### Step 1. Ghi một dòng `ctrl_mng_pipeline_config` | L673-L706
### Step 2. Ghi mọi cột, kể cả khoá, vào registry | L707-L710
### Step 3. Watermark chỉ khi đây là raw mới | L711-L742
### Step 4. Kiểm tra trước lần ghi dữ liệu | L743-L746
### Step 5. Chạy extract lần đầu | L747-L765
### Step 6. Tắt bảng | L766-L777
## 5. Tham số notebook | L778-L894
### 5.1 `NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV` | L782-L806
### 5.2 `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV` | L807-L829
### 5.3 `NB_00_ORCHES_SLV_TO_ENR` | L830-L837
### 5.4 `NB_00_ORCHES_SLV_TO_GLD` | L838-L894

### docs/context/NB_LIB_EXTRACT_RAWDATA.md (24271 bytes)

# NB_LIB_EXTRACT_RAWDATA — Thư viện dùng chung cho extract raw → silver L1 | L1-L262
## 1. Mô tả | L6-L19
## 2. Ý nghĩa | L20-L31
## 3. Cấu trúc | L32-L50
## 4. Luồng điều khiển 1 lần chạy (`run_controlled`) | L51-L68
## 5. Chi tiết hàm | L69-L235
### §1 constants | L71-L90
### §2 common_utils | L91-L99
### §3 log_utils | L100-L105
### §4 validation_utils | L106-L114
### §5 retry_utils | L115-L122
### §6 convert_utils | L123-L133
### §7 json_utils | L134-L142
### §8 data_models | L143-L156
### §9 config_utils | L157-L167
### §10 delta_utils | L168-L182
### §11 run_control_utils | L183-L206
### §12 parallel_utils | L207-L212
### §13 state_reject_utils | L213-L227
### §14 table_flow_utils | L228-L235
## 6. Tham số dùng chung (notebook truyền vào `RunContext`) | L236-L249
## 7. Vấn đề đã biết / việc còn mở | L250-L262

### docs/context/mapping_slv_pn_product.md (23982 bytes)

# Mapping SLV Partner Product | L1-L404
## Quyết định đã chốt | L11-L21
## Câu hỏi cần chốt | L22-L28
## 1. Table: `slv_pn_products` | L29-L59
### 1.1. Xử lý | L33-L36
### 1.2. Field Mapping | L37-L55
### 1.3. `metadata` | L56-L59
## 2. Table: `slv_pn_product_translations` | L60-L83
### 2.1. Xử lý | L64-L67
### 2.2. Field Mapping | L68-L83
## 3. Table: `slv_pn_product_attributes` | L84-L108
### 3.1. Xử lý | L88-L91
### 3.2. Field Mapping | L92-L108
## 4. Table: `slv_pn_product_attribute_translations` | L109-L131
### 4.1. Xử lý | L113-L116
### 4.2. Field Mapping | L117-L131
## 5. Table: `slv_pn_product_attribute_values` | L132-L155
### 5.1. Xử lý | L136-L139
### 5.2. Field Mapping | L140-L155
## 6. Table: `slv_pn_product_attribute_value_translations` | L156-L176
### 6.1. Xử lý | L160-L163
### 6.2. Field Mapping | L164-L176
## 7. Table: `slv_pn_product_variants` | L177-L206
### 7.1. Xử lý | L181-L184
### 7.2. Field Mapping | L185-L202
### 7.3. `attributes` | L203-L206
## 8. Table: `slv_pn_product_variant_translations` | L207-L229
### 8.1. Xử lý | L211-L214
### 8.2. Field Mapping | L215-L229
## 9. Table: `slv_pn_product_business_service_relation` | L230-L251
### 9.1. Xử lý | L234-L237
### 9.2. Field Mapping | L238-L251
## 10. Table: `slv_pn_product_posts` | L252-L291
### 10.1. Xử lý | L256-L259
### 10.2. Field Mapping | L260-L287
### 10.3. `raw_sync_data` | L288-L291
## 11. Table: `slv_pn_product_post_translations` | L292-L323
### 11.1. Xử lý | L296-L299
### 11.2. Field Mapping | L300-L323
## 12. Table: `slv_pn_hotel_room_types` | L324-L365
### 12.1. Xử lý | L328-L331
### 12.2. Field Mapping | L332-L365
## 13. Table: `slv_pn_hotel_rate_plans` | L366-L404
### 13.1. Xử lý | L370-L373
### 13.2. Field Mapping | L374-L401
### 13.3. `meal_plan` | L402-L404
