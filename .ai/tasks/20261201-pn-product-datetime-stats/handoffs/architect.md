# Architect handoff: 20261201-pn-product-datetime-stats

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261201-pn-product-datetime-stats --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261201-pn-product-datetime-stats/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261201-pn-product-datetime-stats | phase=triage

## STATE

id: 20261201-pn-product-datetime-stats
title: Silver pn product src_created_at/src_updated_at: stats Delta năm 58774 làm NB_SLV_PN_PRODUCT_SALE fail dưới EXCEPTION
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: data_evidence_required, runtime_proof_required, stateful_logic, partial_failure, cross_state_impact
gates: evidence=pass, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: state-correctness-reviewer, spark-runtime-reviewer, sql-data-reviewer
open findings: none
exceptions: EX-MAIN main claude-sonnet-5-5 medium 2026-12-01
scope.files:

## VALIDATION

PASS

## RESUME

# Resume

## Status

`waiting_evidence`. Task `20261201-pn-product-datetime-stats`. Main = claude-sonnet-5-5 / medium (EX-MAIN). Complexity high, risk high.

## Done this session

- e1, e2, e3 results saved under `evidence/results/`; interpretation in `evidence/plan.md` (Results observed).
- Correction of an earlier reading: sidecar file index is not table version; `_latest_v1` file 5 = deltaVersion 8 (`_last_stats` = 5).
- Facts: sidecar of posts at v8 has `src_created_at`/`src_updated_at` max `58774-09-10 07:16:40`, accumulated across versions (numRecords 36/72/108 vs 36 rows). Other timestamp columns clean.
- DEV: registry 18 rows = `EPOCH_AUTO_TS`; DEV lib still holds `EPOCH_AUTO_TS` (12), `EPOCH_S_TS` (6); git HEAD is `EPOCH_S_TS`. No lock held (`lock_exec_id` NULL). Posts v8, products v8, other seven at v7 (2026-10-30).
- Wrote e4 (sidecar of all nine tables, read-only) and e5 (scratch tables `zz_e5_a/b/c`: overwrite vs CREATE OR REPLACE vs DROP+CREATE, dropped at end).
- No code edited, no commit.

## Next action

User runs e4 and e5 on Fabric DEV, saves to `results/e4_nine_tables_sidecar.txt` and `results/e5_scratch_stats_experiment.txt`. Then Main: interpret, set `gates.evidence=pass`, `transition waiting_architecture`, `run-gate`. Architect must also resolve: target rule (AUTO vs S_TS in git/DEV) and restore order; needs user decision on marker 9999 vs rebuild.

## Read next

- `evidence/plan.md` (Results observed), `request.md` §Constraints
- `.ai/tasks/20261201-product-sale-datetime-parse/handoffs/cancel.md`

## Waiting on

e4, e5 output (user, Fabric DEV).

## REQUEST

# Request

Source handoff: `.ai/tasks/20261201-product-sale-datetime-parse/handoffs/cancel.md` (read in place; not copied).

## User outcome

`PL_VV_TRANS_SLV_TO_GLD_30M`, through `NB_00_ORCHES_SLV_TO_GLD`, passes node `NB_SLV_PN_PRODUCT_SALE` (`lh_vv_silver.dbo.slv_pn_product_sale`) so `NB_GLD_SRV_PRODUCT_OFFER` refreshes gold product offer. Session policy is `EXCEPTION`; `spark.sql.legacy.timeParserPolicy` is never set.

Failure (Fabric DEV, exec `4a3d81dd-083c-45ce-be78-03a35307dda8`): `SparkUpgradeException INCONSISTENT_BEHAVIOR_CROSS_VERSION.PARSE_DATETIME_BY_NEW_PARSER`, `Fail to parse '58774-09-09 16:50:00.000000'` (also `58774-09-10 07:16:40.000000`). Business reason: the 30-minute silver-to-gold job cannot get past product sale, so gold product offer is stale.

Both schedules `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` and `PL_VV_TRANS_SLV_TO_GLD_30M` are off and stay off until the runbook fixes the registry and lib order.

## Scope

### In scope

`lh_vv_silver.dbo`, columns `src_created_at` and `src_updated_at` only:
`slv_pn_product_posts`, `slv_pn_products`, `slv_pn_product_variants`, `slv_pn_product_business_service_relation`, `slv_pn_product_attributes`, `slv_pn_product_attribute_values`, `slv_pn_product_translations`, `slv_pn_product_attribute_translations`, `slv_pn_product_variant_translations`.
Domains: lib extract, lib transform/gold, ctrl, pipeline.

### Out of scope

hotel, `validity_from`, `validity_to`, `product_post_translations`, `product_attribute_value_translations`. Token `hotel_rate_plans.valid_to = 253402214400` is a valid `9999-12-31 00:00:00 UTC`: no clamp, no divide by 1000.

## Acceptance criteria

1. One session under policy `EXCEPTION` reads the nine silver tables with `SELECT *`, `MIN/MAX` on `src_created_at` and `src_updated_at`, and `limit(1).count()` without `PARSE_DATETIME_BY_NEW_PARSER`.
2. `NB_SLV_PN_PRODUCT_SALE` ends SUCCESS in `PL_VV_TRANS_SLV_TO_GLD_30M` with no `timeParserPolicy` change and no swallowed parse error.
3. Git and Fabric DEV carry the same `convert_rule` for the 18 `ctrl_cfg_schema_registry` rows of the nine tables. DEV extract lib matches that rule. The restore order is in `runtime-runbook.md` before schedules are re-enabled.
4. State of posts (written to version 8) and products (marker `253402300799` written, post-check stopped) is handled deliberately. The seven unwritten tables are not overwritten outside an approved design.

## Constraints

- Proven, not re-investigated: `EPOCH_S_TS` calls `timestamp_seconds` on 13-digit tokens, milliseconds become year ~58774 and enter Delta stats. Direct Parquet read works; `SELECT *`, `MIN/MAX`, `limit(1).count()` throw. `NodeContext.is_empty` uses `limit(1).count()`. Rewriting data and json stats clean does not remove the 58774 string while `delta.stats.extended.collect` and `delta.stats.extended.inject` are both true. Sidecar `_delta_log/_stats` not yet read byte-wise.
- No `timeParserPolicy` LEGACY/CORRECTED. No edit to `NB_SLV_PN_PRODUCT_SALE` or `NB_LIB_TRANSFORM_SLV_GLD` to swallow parse errors. No VACUUM of the nine tables. No RESTORE of products merely because post-check said bad. No Run all `NB_CREATE_DDL`. No delete of `_stats`, no disabling extended inject without a new decision. No whole-column `EPOCH_MS_TS`; no millisecond rule in `EPOCH_FN`. Do not re-enable the two schedules.
- `NB_GLD_SRV_PRODUCT_OFFER` SUCCESS is not proof silver is readable under `EXCEPTION`. `spark.conf.get(key, None)` may throw `SQL_CONF_NOT_FOUND`. `DESCRIBE HISTORY` must not `collect()` the full history. Check `lock_exec_id` of `wm_transform_partner_raw_data` before any write.
- Git HEAD (`09babe3`) rule is `EPOCH_S_TS`. DEV drift: 18 registry rows (`partner_raw_data` to silver) use `EPOCH_AUTO_TS`; DEV lib may still be the pre-revert deploy. Syncing the old lib while registry is `EPOCH_AUTO_TS` would break extract.
- Old decision D-4 (marker 9999) is not a decision of this task until the user re-confirms it.
- Model: Main is `claude-sonnet-5-5` / medium under exception `EX-MAIN` (user approved 2026-12-01).

## Classification rationale

- Complexity: high. Signals `data_evidence_required`, `runtime_proof_required`, `stateful_logic`, `partial_failure`, `cross_state_impact`, taken from the handoff. `data_model_change` not set: no table, column, grain, or key change is proposed. No `model-design.md` needed; revisit if architecture changes that.
- Risk: high. Partially rewritten Delta tables (2 of 9), ctrl registry drift between git and DEV, lib/registry ordering, runtime-only proof. Fast lane does not apply.
- Architecture: required. Registry/lib restore order, commit order across nine tables, handling of two already-written tables, watermark/lock behavior, stats sidecar strategy.
- Evidence: required. Sidecar `_delta_log/_stats` content is unread; current DEV registry/lib state and table states must be measured, not inferred.
- Runtime proof: required (Fabric DEV, pipeline run under `EXCEPTION`).
- Reviewer routing: `state-correctness-reviewer` (partial-failure, lock, restore order), `spark-runtime-reviewer` (Delta stats, notebook behavior), `sql-data-reviewer` (rule SQL, registry rows, MERGE/rewrite statements), plus `risk-gate` (high risk). `fabric-pipeline-reviewer` is not routed unless architecture edits pipeline JSON.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-1 | Model của Main (EX-MAIN) | Main của task này là `claude-sonnet-5-5`, effort `medium`, runtime `cursor`. Người dùng duyệt vì hết token Grok 4.7. `models.main.expected` giữ `grok-4.7`, `models.main.actual` = `claude-sonnet-5-5`. Architect, author, review giữ nguyên lane mặc định. Người dùng xác nhận giá trị effort `5` của phiên tương đương `medium`. | `task-state.yaml` → `exceptions[EX-MAIN]` | 2026-12-01 |
| D-2 | Nguồn handoff và D-4 cũ | Nguồn: `.ai/tasks/20261201-product-sale-datetime-parse/handoffs/cancel.md`. Mốc 9999 (D-4 của task cũ) không phải quyết định của task này cho đến khi người dùng chốt lại. | `request.md` §Constraints | 2026-12-01 |
| D-4 | Evidence cho kiến trúc | Evidence đủ để vào kiến trúc: sidecar `_stats` giữ năm 5 chữ số (e1, e2, e4); `INSERT OVERWRITE` không xoá, `CREATE OR REPLACE TABLE AS SELECT` và `DROP`+`CREATE` xoá (thí nghiệm scratch e5). DEV: registry và lib cùng `EPOCH_AUTO_TS`, git là `EPOCH_S_TS`, lock trống (e3). | `evidence/plan.md` §Results observed | 2026-12-01 |
| D-3 | Phân loại | complexity `high`, risk `high`, cần evidence, architecture, runtime. Không fast lane. `data_model_change` không đặt. Reviewer: state-correctness, spark-runtime, sql-data, cộng risk-gate. | `request.md` §Classification rationale | 2026-12-01 |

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
- decision.md | 2698 bytes
- evidence/plan.md | 6042 bytes
- evidence/probes/e1_posts_stats_sidecar.py | 3091 bytes
- evidence/probes/e2_posts_sidecar_columnstats.py | 2304 bytes
- evidence/probes/e3_dev_state_snapshot.py | 3347 bytes
- evidence/probes/e4_nine_tables_sidecar.py | 1938 bytes
- evidence/probes/e5_scratch_stats_experiment.py | 3664 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/e1_posts_stats_sidecar.txt | 1797 bytes
- evidence/results/e2_posts_sidecar_columnstats.txt | 1148 bytes
- evidence/results/e3_dev_state_snapshot.txt | 1741 bytes
- evidence/results/e4_nine_tables_sidecar.txt | 1670 bytes
- evidence/results/e5_scratch_stats_experiment.txt | 883 bytes
- request.md | 5353 bytes
- resume.md | 1624 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 1767 bytes

## NEXT

python scripts/vv.py run-gate 20261201-pn-product-datetime-stats
