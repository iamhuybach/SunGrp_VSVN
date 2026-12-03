# Architect handoff: 20261203-legacy-init-keep-only-old-poi-collision

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261203-legacy-init-keep-only-old-poi-collision --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261203-legacy-init-keep-only-old-poi-collision/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261203-legacy-init-keep-only-old-poi-collision | phase=triage

## STATE

id: 20261203-legacy-init-keep-only-old-poi-collision
title: Keep only the old poi_id collision in legacy gold init
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: idempotency, partial_failure, design_tradeoffs, cross_system, runtime_proof_required, data_evidence_required
gates: evidence=pass, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: sql-data-reviewer, spark-runtime-reviewer, state-correctness-reviewer
open findings: none
exceptions: none
scope.files:
- notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb
- docs/context/mapping_legacy_gold_to_gld_srv.md
- tests/test_gld_init_legacy_poi_sandbox_contract.py
- tests/test_legacy_gold_poi_init_contract.py

## VALIDATION

PASS

## RESUME

# Resume

Status: user_decision

Done this session:
- Saved DIFF counts in evidence/results/p_legacy_init_same_key_payload_diff.txt and recorded D-09.
- review: rating_count differs on all 565 keys. poi_id does not. (review_id, poi_id) does not separate them.
- amenity: amenity, amenity_en, and amenity_vi differ together on all 127 keys. service_flags does not.
- media: is_cover differs on all 26278 keys. blob_url and source_name do not.
- D-10: one media row. If a photo is both cover and gallery, is_cover is true.
- D-11 and D-12 keep one review row and the current amenity key. The choice rule for rating_count and the amenity labels is still open. Notebooks are unchanged.

Next action:
- User states how to choose one rating_count and one amenity label set.
- Main copies those rules into decision.md, updates handoffs/author-input.md, and runs `python scripts/vv.py run-author 20261203-legacy-init-keep-only-old-poi-collision --kind model`.

Read next:
- `.ai/tasks/20261203-legacy-init-keep-only-old-poi-collision/evidence/results/p_legacy_init_same_key_payload_diff.txt`
- `.ai/tasks/20261203-legacy-init-keep-only-old-poi-collision/decision.md` section `Quyết định hiện hành`

Waiting on: the user's rule for choosing one rating_count per review_id, and one amenity label set per raw key. Media is decided in D-10. Not a Fabric DEV probe.

## REQUEST

# Request

## User outcome

Both legacy-init notebooks keep every source row that today's other conflict branches drop or that stops the notebook, while the existing `vi_key` rule still keeps exactly one old `lang = vi` row when several old `poi_id` values compute to the same new `poi_id`.

## Yêu cầu nghiệp vụ

Sửa cả hai notebook init data model cũ: NB_SETUP_GLD_INIT_LEGACY_POI (luồng task 20261202-gld-init-legacy-poi-sandbox) và NB_SETUP_LEGACY_GOLD_POI (notebook gốc). Chỉ giữ xử lý conflict khi hai hoặc nhiều poi_id cũ, lang = vi, sau công thức poi_id mới ra cùng một giá trị. Quy tắc chọn một dòng trong ca đó giữ nguyên như code hiện tại của từng notebook. Các xử lý conflict khác bỏ hết. Phải lấy đủ data từ các bảng model cũ.

Cách làm đã chốt:

- Cùng một thay đổi cho hai notebook. Đích của NB_SETUP_GLD_INIT_LEGACY_POI vẫn là sáu bảng gld_init_*. Đích của NB_SETUP_LEGACY_GOLD_POI vẫn là các bảng gld_srv_* và gld_poi_legacy_id_map mà notebook đó đang ghi.
- Giữ nguyên khối vi_key: cell gilmain của notebook sandbox, cell lgpmain của notebook gốc. Nhiều poi_id cũ lang = vi ra cùng một poi_id mới thì chọn một dòng, created_at mới hơn đứng trước, created_at null xếp sau, cùng created_at thì legacy_poi_id lớn hơn theo thứ tự chữ. Các poi_id cũ còn lại trong nhóm đó không ghi. Không đổi thứ tự, không đổi cột sắp, không biến ca này thành dừng notebook.
- Bỏ mọi xử lý conflict khác ở cả hai notebook. Khóa không bị loại và notebook không dừng vì payload lệch giữa các lang, vì nhiều giá trị vi, vì destination_ids lệch hoặc sai shape, hay vì single_payload thấy nhiều hơn một payload. Dòng nguồn những ca đó vẫn đi vào bảng đích của đúng notebook.
- Một khoá đích không chứa được nhiều payload khác nhau thì đó là đổi grain hoặc khoá. Bật signal data_model_change, viết handoffs/author-input.md và chạy python scripts/vv.py run-author <task-id> --kind model trước architecture. Không bịa cột.
- Nguồn gold cũ và ref_dictionary_amenities trên silver hiện tại giữ như từng notebook đang đọc.
- docs/context/mapping_legacy_gold_to_gld_srv.md mô tả notebook gốc. Cập nhật đúng các dòng conflict bị bỏ, trước review. Không đổi quy tắc chọn một dòng của ca trùng poi_id mới.

## Scope

### In scope

- `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` cells `gilpure` and `gilmain`
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cells `lgppure` and `lgpmain`
- `docs/context/mapping_legacy_gold_to_gld_srv.md`
- `tests/test_gld_init_legacy_poi_sandbox_contract.py`
- `tests/test_legacy_gold_poi_init_contract.py`
- Grain or key changes required so a destination key can hold the payloads those branches currently drop. DDL files enter scope only when `model-design.md` names them.

### Out of scope

- Artifacts under `.ai/tasks/20261202-gld-init-legacy-poi-sandbox/`
- Changing the `vi_key` order, sort columns, or turning that collision into a notebook stop
- Changing which legacy gold tables or `ref_dictionary_amenities` each notebook reads
- Changing the six `gld_init_*` targets or the `gld_srv_*` / `gld_poi_legacy_id_map` targets
- Inventing columns

## Acceptance criteria

- Ở cả hai notebook, ca nhiều poi_id cũ trùng một poi_id mới vẫn chọn đúng một dòng theo quy tắc hiện tại.
- Không còn nhánh loại khóa hoặc dừng notebook vì conflict payload, conflict lang, destination_ids, hay single_payload.
- Dòng nguồn trước đây bị các nhánh đó bỏ nay có mặt ở bảng đích của đúng notebook.
- tests/test_gld_init_legacy_poi_sandbox_contract.py và tests/test_legacy_gold_poi_init_contract.py khớp hành vi mới.
- Có runtime-runbook.md cho cả hai notebook. Agent không chạy notebook trên Fabric DEV.

## Constraints

- Không bịa cột. Lệch quy tắc vi_key đã chốt thì ghi decision.md trước khi sửa. Task 20261202-gld-init-legacy-poi-sandbox chỉ để biết notebook sandbox; không sửa artifact của task đó.
- Domain: DDL/registry.

## Classification rationale

- Complexity: high. Removing the non-`vi_key` conflict branches leaves more than one payload on destination keys that are a single row today, and both notebooks MERGE those keys idempotently.
- Risk: high. `NB_SETUP_LEGACY_GOLD_POI` writes `gld_srv_*`, which is the gold source for PostgreSQL serving. A grain or key change, or a silent dropped payload, reaches that contract. The sandbox notebook writes only `gld_init_*`.
- Architecture: required. Grain or key ownership, what is committed per table, and the failure behavior of the two init notebooks change. `data_model_change` is set because the keys below cannot store the extra payloads.
- Evidence: not required at triage. The key limit is in the notebook MERGE keys, not in an unknown data distribution. A later `EVIDENCE_REQUIRED` result still routes to a probe.
- Runtime proof: required. The operator runs both notebooks on Fabric DEV from `runtime-runbook.md`. Main does not.
- Reviewer routing: `sql-data-reviewer` (MERGE keys, grain, SQL), `spark-runtime-reviewer` (both notebooks), `state-correctness-reviewer` (multi-table commit and the removed early stop). Risk gate is required because risk is high.

## Keys that cannot hold the extra payloads

Cited from `gilmain` (the same branches exist in `lgpmain`). `write_insert_only` raises when the frame has duplicate primary-key rows.

| Write | Primary key | Branch that drops or stops |
|---|---|---|
| info | `poi_id` | `keep` requires one `_cmp` payload and at most one `_vi` payload; `single_payload` on detail, master, enriched info, rating, and `destination_id` |
| multi_lang | `poi_id`, `lang` | `single_payload` on display fields; name, story, local tips, and review summary become NULL when more than one value exists |
| review | `review_id` | `single_payload` |
| amenity | `poi_id`, `business_sector`, `amenity_group`, `amenity_raw` | `single_payload` groups without `amenity_group`. Distinct `amenity_group` values already fit this key. The same full key with different other payload columns does not. |
| info `destination_id` | one string column | shape outside the accepted classes, or more than one normalized value, stops the notebook on `RUN` |

`vi_key` in `gilmain` / `lgpmain` remains the only collapse: `Window.partitionBy("_new").orderBy(created_at desc_nulls_last, poi_id desc)`, keep `row_number = 1`. Losing old `poi_id` values in that group are not written.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | Conflict init legacy | Chỉ giữ xử lý conflict khi hai hoặc nhiều poi_id cũ, lang = vi, sau công thức poi_id mới ra cùng một giá trị. Quy tắc chọn một dòng trong ca đó giữ nguyên như code hiện tại của từng notebook. Các xử lý conflict khác bỏ hết. | request.md ## Yêu cầu nghiệp vụ | 2026-12-03 |
| D-02 | Grain khi một khoá không chứa nhiều payload | Một khoá đích không chứa được nhiều payload khác nhau thì đó là đổi grain hoặc khoá. | request.md ## Yêu cầu nghiệp vụ | 2026-12-03 |
| D-03 | Phạm vi dòng thua vi_key | Mọi bảng đích của đúng notebook. Lang khác không thuộc nhóm này vẫn được ghi. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-04 | Payload info lệch giữa các lang | Giữ một dòng info. Lấy các cột đó từ đúng dòng vi_key đã chốt. Lang khác vẫn vào multi_lang. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-05 | destination_ids sai shape | Ghi nguyên chuỗi destination_ids. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-06 | Cùng khoá đích còn nhiều payload | Viết probe đếm từng loại trên Fabric DEV. Chưa đổi khoá trước khi có số. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-07 | Dừng enriched và max của media | Bỏ cả hai. Nhiều blob_url cho cùng media_id + poi_id sẽ thành câu hỏi grain riêng. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-08 | Khoá không có payload lệch | detail_vi_winner, rating_vi_winner và multi_lang có multi_payload_n = 0. Giữ nguyên khoá detail, rating và multi_lang. | evidence/results/p_legacy_init_same_key_payload.txt | 2026-12-03 |
| D-09 | Cột lệch trên khoá còn trùng | rating_count lệch trên cả 565 review_id. poi_id, title, review_text, rating, review_date, author_name và source_name không lệch. amenity, amenity_en và amenity_vi lệch cùng nhau trên cả 127 khoá amenity. service_flags không lệch. is_cover lệch trên cả 26278 khoá media. blob_url và source_name không lệch. | evidence/results/p_legacy_init_same_key_payload_diff.txt | 2026-12-03 |
| D-10 | Media một dòng | Giữ một dòng. Nếu vừa là cover vừa là gallery thì is_cover = true. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-11 | Review một dòng | Giữ một dòng mỗi review_id như luồng mới. Tôi sẽ nói thêm cách chọn một rating_count. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-12 | Amenity giữ khoá luồng mới | Giữ khoá luồng mới. Tôi sẽ nói thêm cách chọn một bộ nhãn. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-13 | Chọn một rating cho review | Lấy rating_count lớn hơn. Bằng nhau thì lấy rating_overall lớn hơn. Null xếp sau. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-14 | Amenity hai bộ nhãn | Bỏ enum đó, như code hiện tại. Khoá không được ghi. | decision.md ## Quyết định của người dùng | 2026-12-03 |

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
- decision.md | 8598 bytes
- evidence/plan.md | 2043 bytes
- evidence/probes/p_legacy_init_same_key_payload.py | 15353 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/p_legacy_init_same_key_payload.txt | 1350 bytes
- evidence/results/p_legacy_init_same_key_payload_diff.txt | 839 bytes
- handoffs/author-input.md | 2086 bytes
- model-design.md | 14490 bytes
- request.md | 6813 bytes
- resume.md | 1382 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 1659 bytes

## NEXT

python scripts/vv.py run-gate 20261203-legacy-init-keep-only-old-poi-collision

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb (61843 bytes)

[0] markdown id=gilmd json=3-15 lines=6 | NB_SETUP_GLD_INIT_LEGACY_POI | defs: none
[1] code id=gilparams json=16-32 lines=3 | p_mode = "PLAN" | defs: none
[2] code id=gillib json=33-47 lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=gilconst json=48-80 lines=19 | import re | defs: none
[4] code id=gilhours json=81-193 lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=gilpure json=194-334 lines=127 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, single_payload, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=gilmain json=335-976 lines=628 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, _legacy_change_predicate, write_insert_only, _j

### notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb (64998 bytes)

[0] markdown id=lgpmd json=unknown lines=5 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=unknown lines=3 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=unknown lines=16 | import re | defs: none
[4] code id=lgphours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=unknown lines=127 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, single_payload, legacy_upsert_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape
[6] code id=lgpmain json=unknown lines=628 | import inspect | defs: _workspace_name, _history_version, old, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j
