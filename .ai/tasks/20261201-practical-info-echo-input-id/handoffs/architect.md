# Architect handoff: 20261201-practical-info-echo-input-id

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261201-practical-info-echo-input-id --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261201-practical-info-echo-input-id/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261201-practical-info-echo-input-id | phase=triage

## STATE

id: 20261201-practical-info-echo-input-id
title: Practical info echoes input id and adds poi_id
status/owner: waiting_architecture/architect
complexity/risk: medium/medium
required: architecture_required=True, evidence_required=True, runtime_required=False
signals: data_model_change
gates: evidence=pass, architecture=evidence_required, local_verification=pending, specialist_review=pending, risk_gate=not_required, runtime=not_required
rounds: verification=0, review=0, architecture=1, runtime_failure=0
reviewers: api-contract-reviewer, jpa-performance-reviewer
open findings: none
exceptions: none
scope.files:
- sql/postgres/gld_srv_serve.pg.sql
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/domain/entity/SrvPoiLegacyIdMap.java
- tests/test_srv_poi_serving_contract.py
- services/data-serving-service/AGENTS.md
- docs/context/01_DATA_MODEL.md
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/domain/repository/SrvPoiLegacyIdMapRepositoryCustom.java
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/domain/repository/SrvPoiLegacyIdMapRepositoryImpl.java
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/service/PoiService.java
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/api/dto/PoiPracticalInfoResponse.java
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/api/dto/PracticalInfoProjection.java
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/service/PracticalInfoQuery.java
- services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/api/PoiController.java
- services/data-serving-service/src/test/java/vn/visitvietnam/dataserving/domain/repository/PoiRepositoryIntegrationTest.java
- services/data-serving-service/src/test/java/vn/visitvietnam/dataserving/service/PoiServiceTest.java
- services/data-serving-service/src/test/java/vn/visitvietnam/dataserving/service/LegacyAndPracticalInfoIntegrationTest.java
- services/data-serving-service/src/test/java/vn/visitvietnam/dataserving/api/PoiControllerIntegrationTest.java
- services/data-serving-service/src/test/java/vn/visitvietnam/dataserving/api/dto/PracticalInfoProjectionTest.java
- docs/context/api-mapping/practical_info.md
- docs/context/api-mapping/practical_info_list.md

## VALIDATION

PASS

## RESUME

# Resume

## Status
waiting_evidence. Task `20261201-practical-info-echo-input-id`. Architecture round 1: EVIDENCE_REQUIRED. `model-design.md` is written. Do not implement.

## Done this session
- User DDL recorded. `lang` is the language of `legacy_poi_id`. D-G2 option A. Signal `data_model_change`.
- Repo projection updated: `gld_srv_serve.pg.sql`, `SrvPoiLegacyIdMap`, contract test, service `AGENTS.md`, one row in `01_DATA_MODEL.md`. Contract test `test_legacy_id_map_matches_gold_map_cols` passed.
- Probe: `evidence/probes/01_apps_legacy_lang.sql` (P1-P3).

## Next action
User runs that probe on apps DEV PostgreSQL and pastes aggregates into `evidence/results/`. Then a new chat re-runs `python scripts/vv.py run-gate 20261201-practical-info-echo-input-id` only after those results exist. Implement only after `RESULT: PASS`.

## Read next
architecture.md `Main brief` and `Blocking gaps` G3; model-design.md `Conflicts and questions`; decision.md D-LANG-SRC, D-G2

## Waiting on
User probe results for null rate and format of `apps.srv_poi_legacy_id_map.lang`.

## REQUEST

# Request

## User outcome

Practical info response echoes the client input id in `data.id` and adds `data.poi_id` (the resolved `apps.srv_poi_info.poi_id` that `data.id` returns today). Applies to `GET /api/v1/pois/{id}/practical_info` and `POST /api/v1/pois/practical_info`. No other endpoint changes.

## Scope

### In scope

- `PoiPracticalInfoResponse`, `PracticalInfoProjection`, `PracticalInfoQuery`, `PoiService` (getPracticalInfo, searchPracticalInfo, assemble, buildPracticalInfo), `SrvPoiLegacyIdMapRepositoryImpl` (HIT_CTE, ID_SET, findPracticalInfoPage).
- `docs/context/api-mapping/practical_info.md`, `practical_info_list.md`.

### Out of scope

- New columns, tables, keys in apps or gold; schemas other than apps; notebooks; `timeParserPolicy`; resolve rule OK / NOT EXISTS; other endpoints.
- Guessing lang by splitting `legacy_poi_id`.

## Agreed behavior

1. Several input ids resolving to one POI return one element per distinct input id. Each legacy input id takes `apps.srv_poi_multi_lang` fields (description, time_to_spend, cost, best_time) by that legacy id's own lang. A new `poi_id` in the list takes the request lang (query `lang`, then Accept-Language, then `vi`). Missing lang row keeps the existing `vi` fallback.
2. `poi_name` only (no ids): no input id; `id` = `poi_id` = found poi_id; one element per poi_id; multi_lang by request lang.
3. `ids` + `poi_name`: union. Name-only row whose id is not in ids -> item 2. Row matching an input id -> item 1, no extra name element.
4. Unresolved id, deleted POI, or source-filtered POI: drop the element. An input id that is already `srv_poi_info.poi_id` is never mapped. Duplicate input ids count once. `required_fields` gains key `poi_id`. `sort_field=id` sorts by new poi_id, ties by input id ascending. `page`/`size` count response elements.

## Acceptance criteria

- legacy-1 and legacy-2 -> poi-new with different langs: two elements, ids legacy-1/legacy-2, poi_id poi-new, four multi_lang fields by each legacy's lang.
- List with legacy (vi) and poi-new: two elements; legacy by its lang, poi-new by request lang.
- POST poi_name only: id and poi_id equal the found poi_id.
- POST ids + poi_name: id-matched per item 1, name-only per item 2.
- GET single id: id = path id, poi_id = resolved id; legacy path id -> multi_lang by that legacy's lang.
- Existing API tests valid under new contract; maven lane PASS with Docker running.

## Constraints

- API follows gold. Do not invent a column, table, or key. `lang`, `legacy_ingestion_source`, `source_id`, and `source_name` already exist on `apps.srv_poi_legacy_id_map` (user DDL 2026-12-01 and gold `MAP_COLS`). Nothing outside schema apps.

## Classification rationale

- Complexity: medium. DTO contract, service assemble and paging SQL grain change.
- Risk: medium. HTTP contract meaning of `data.id` changes.
- Architecture: required (HTTP contract change); fast lane not applicable.
- Evidence: none yet; blocked earlier by missing lang source (see decision.md).
- Runtime proof: user runs docker compose per runtime-runbook.md after implementation.
- Reviewer routing: api-contract-reviewer (dto, mapping); jpa-performance-reviewer (practical info page SQL grain); app-security-reviewer only if diff touches common/web, config, yml, pom, Docker.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-LANG-SRC | Nguồn lang của legacy id | `apps.srv_poi_legacy_id_map.lang` là ngôn ngữ của `legacy_poi_id` (poi_id model cũ), không phải của `poi_id` mới. Cột đã có trong gold `MAP_COLS` (NB_CREATE_DDL cell legacyidpy) và trong DDL serving người dùng đưa. | DDL người dùng 2026-12-01; MAP_COLS | 2026-12-01 |
| D-G2 | Cột serving so với ràng buộc "không thêm cột" | Phương án A. Bốn cột `lang`, `legacy_ingestion_source`, `source_id`, `source_name` đã có trong DDL apps người dùng đưa và trong gold `MAP_COLS`. Task chiếu DDL repo cho khớp, không bịa cột. Signal `data_model_change` bật vì repo đổi danh sách cột. Khoá vẫn `legacy_poi_id`. | architecture.md G2; user DDL | 2026-12-01 |
| D-NULL-LANG | Map lang trống | Không kích hoạt. P2 chỉ có `OK` / `vi` 54167, `en` 54108, `ko` 53833, `blank_lang` false, `non_canonical` false. Nhánh phòng thủ `vi` giữ nguyên. | architecture.md G3; evidence/results/01_apps_legacy_lang.txt | 2026-12-01 |
| D-LANG-FORMAT | Chuẩn hoá lang | Không kích hoạt. P3 `only_normalized_match` = 0 cho vi, en, ko. API so khớp đúng chữ, không trim, không lowercase. | architecture.md G3; evidence/results/01_apps_legacy_lang.txt | 2026-12-01 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## ARCHITECTURE

RESULT: EVIDENCE_REQUIRED
size: 32268 bytes

## API

service: services/data-serving-service (rules: services/data-serving-service/AGENTS.md)
test: cd services/data-serving-service && mvnw.cmd -q -B test  (JDK 26, Docker)
jdk: 26 | docker: down
runtime: user-run docker compose per runtime-runbook.md (D-12)

## FILES

- architecture.md | 32268 bytes | large: use toc/show
- decision.md | 2935 bytes
- evidence/plan.md | 383 bytes | placeholder
- evidence/probes/01_apps_legacy_lang.sql | 1726 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/01_apps_legacy_lang.txt | 661 bytes
- handoffs/architect.md | 10422 bytes
- handoffs/author-input.md | 1460 bytes
- model-design.md | 8000 bytes
- request.md | 3334 bytes
- resume.md | 1091 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 3053 bytes

## NEXT

python scripts/vv.py run-gate 20261201-practical-info-echo-input-id

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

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
