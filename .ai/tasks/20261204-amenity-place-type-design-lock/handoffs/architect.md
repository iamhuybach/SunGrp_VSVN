# Architect handoff: 20261204-amenity-place-type-design-lock

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261204-amenity-place-type-design-lock --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261204-amenity-place-type-design-lock/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261204-amenity-place-type-design-lock | phase=triage

## STATE

id: 20261204-amenity-place-type-design-lock
title: Lock amenity and place type master data design and update the two draft design documents
status/owner: waiting_architecture/architect
complexity/risk: high/low
required: architecture_required=True, evidence_required=True, runtime_required=False
signals: data_model_change, cross_system, design_tradeoffs
gates: evidence=pass, architecture=pass, local_verification=pass, specialist_review=fix_required, risk_gate=not_required, runtime=not_required
rounds: verification=0, review=1, architecture=1, runtime_failure=0
reviewers: sql-data-reviewer
open findings: SQL-001 P1, SQL-002 P1
exceptions: EX-AUTHOR author claude-fable-5-2 medium 2026-12-04, EX-PROPOSAL author_proposal claude-fable-5-2 medium 2026-12-04, EX-ARCH architect claude-fable-5-2 medium 2026-12-04, EX-MAIN main claude-opus-5-5 medium 2026-12-04, EX-REVIEW review claude-fable-5-2 medium 2026-12-04
scope.files:
- docs/context/master-data-amentity/amenity_design.md
- docs/context/master-data-amentity/policy_design.md
- docs/context/master-data-amentity/amentity/business_category_gg.json

## VALIDATION

PASS

## RESUME

# Resume

## Status

`reviewing`, owner `review`. `gates.evidence = pass`, `gates.architecture = pass`, `gates.local_verification = pass` (`verification/verify.log`, 2026-12-08 09:41, PASS; set by Main with user permission), `gates.specialist_review = pending`. `rounds.review = 0`. `python scripts/vv.py validate 20261204-amenity-place-type-design-lock` = PASS. Main session: Claude Code `claude-opus-5-5` effort `medium` (EX-MAIN).

## Done this phase (implementing, 2026-12-08)

- `handoffs/author-input.md` rewritten (41 lines). `run-author --kind model`: run 1 FAIL ("changed the repository unexpectedly": Main edited design files during the run); run 2 PASS on `MODEL OVERRIDE EX-AUTHOR: claude-fable-5-2 medium`, lane `models.author`, 330 s. `model-design.new.md` copied over `model-design.md`. Deleting `.new` was blocked by permission: the user deletes it by hand.
- `model-design.md` Q1–Q4 answered by the user: P-01 rerun result saved to `evidence/results/raw_amenity_place_type_forms.md` (F-01..F-11 renumbered to the ledger, P-01d added); D-94 (`classification` fallback path), D-95 (`business_category_vi` dropped, `business_category_code` added through to `apps.srv_poi_info`); D-92 edited (unmatched POI gets sector code and sector label); D-61, D-84 (7 `specialty_tags`) edited.
- `amenity_design.md` §1–§13 (A1–A14) and `policy_design.md` §1–§7 (P1–P7) rewritten; J1 verified (300 `gg_type`, no ` -> `). All brief checks PASS.
- Transitions `implementing → verifying → reviewing`; `vv.py verify` PASS.
- `run-gate` (review): lane printed `MODEL OVERRIDE EX-REVIEW: claude-fable-5-2 medium`, then the runner called the Codex CLI, which failed in 7 s: "The 'claude-fable-5-2' model is not supported when using Codex with a ChatGPT account." AUTOMATED GATE FAIL, no review written. `handoffs/review-round-1.md` was generated. Main stopped as instructed; no switch to `gpt-5.6-sol`, no change to `scripts/`.

## Key facts

- EX-REVIEW in `task-state.yaml` says `runtime: claude-code-extension`, but `run-gate` at `reviewing` routes to Codex. The runner has no Claude review path for this exception.
- `model-design.md` (Author artifact) still lists Q1–Q4 as open and does not show `business_category_code` on `gld_srv_poi_info`; `decision.md` D-92, D-94, D-95 win. A reviewer may raise this.
- D-92 makes `NB_SLV_POI_ENTITY_NON_ENRICH` read `slv_ref_dictionary_amenities` (sector label for `tour_n_activities`), a new edge written in `amenity_design.md` §7, §9.

## Next action

User decides how the review runs (see the options in the chat); then in a new chat:

1. `python scripts/vv.py context 20261204-amenity-place-type-design-lock`; read this file and `decision.md` → `Quyết định hiện hành`, `Xử lý findings`.
2. Run the review the user chose; check the lane before trusting the result.
3. Present RESULT and findings; record the user's dispositions in `decision.md` → `Xử lý findings`.
4. Overwrite this file at phase end.

## Waiting on

- User: decision on the review lane (EX-REVIEW cannot run through Codex with a ChatGPT account).
- User: delete `.ai/tasks/20261204-amenity-place-type-design-lock/model-design.new.md`.

## REQUEST

# Request

## User outcome

The amenity and place type master data design is locked with the user, and the two draft documents are rewritten in place as the standard design:

- `docs/context/master-data-amentity/amenity_design.md`
- `docs/context/master-data-amentity/policy_design.md`

The standard documents are the input to a later implementation task. Business goal: add or change amenities and place types without hand-editing `ref_dictionary_amenities` and `ref_dictionary_place_type` in Fabric.

The task stops at documents. It does not reopen `20261202-portal-master-amenity-place-type` (blocked, cancelled by the user on 2026-12-04) and copies none of its classification or artifacts.

## Scope

### In scope

- Problem analysis, proposal, model design, and architecture for the master data flow, following the drafts:
  - master data designed and created in the Web Portal PostgreSQL;
  - moved to Fabric by Copy Data Activity;
  - integrated data processed to replace `ref_dictionary_amenities` and `ref_dictionary_place_type` (these tables may change to fit the new model; every flow that uses them must be described).
- Points Main must bring to the user:
  1. Keep portal PostgreSQL, Copy Data Activity, and dictionary replacement as drafted. State the boundary: which tables belong to the portal, which land in Fabric, which replace the two dictionary tables.
  2. The mapping layer between raw place type / amenity values of the current sources (partner, google, any other source the repository uses) and the master data. Keep draft names when their role is clear.
  3. Where the drafts split data into several tables, keep the split unless the drafts contradict themselves or the user wants to merge.
  4. Policy: walk `policy_design.md` with the user. For `data_type`, `item_type`, `operating_hours`, `holiday_exceptions`, and other parts the user suspects are not master data, ask whether to keep them in master, move them to operational data outside master, or drop them.
  5. Impact on flows reading the two dictionary tables: which table changes, which consumer must follow, and the replacement behavior.
- Updating the two draft documents in place after architecture is accepted.
- Review of the two design documents and the accepted architecture.

### Out of scope

- Platform implementation: notebooks, DDL, pipelines, SQL, tests, portal database, Fabric objects.
- Web Portal UI and admin functions.
- Opening the implementation task (the user opens it after review).
- Agent-system changes.
- The JSON files under `docs/context/master-data-amentity/amentity/` stay unchanged; they are input material only.
- The folder name `amentity` stays as spelled.

## Acceptance criteria

- The user has locked every open point, or the document states explicitly which part is left to a later task.
- `problem-analysis.md`, `proposal.md`, `model-design.md`, and `architecture.md` match those decisions and follow the drafts.
- `amenity_design.md` and `policy_design.md` form one consistent design: grain, keys, columns, owner, lineage from portal PostgreSQL to Fabric and to the consumers of the two dictionary tables, the Copy Data Activity boundary, and the remaining policy part. Rejected options are not written as parallel designs; history lives in `decision.md`.
- `decision.md` → `Quyết định hiện hành` matches every locked decision.
- Review ran with `claude-fable-5-2` effort `medium`, or stopped because the runner cannot call that model.
- No source change outside the two design files and this task's artifacts.

## Constraints

- Lanes deviate from the drafts only where the drafts contradict themselves, are silent, or are not enough for the implementation task. Each deviation becomes a user question. Undecided points are not recorded as locked and are not written into the design files.
- Platform invariants apply: separate bronze, silver, gold lakehouses; gold never reads gold; `poi_id` rules; prefixes `slv_pn_`, `slv_3p_`, `gld_`.
- Never infer data characteristics. A lane returning `EVIDENCE_REQUIRED` gets a probe for that exact fact only; a user answer from documents or business knowledge is recorded instead when available.
- Context is read by path and section; nothing is copied into the task folder.
- Before each `run-author`, Main overwrites `handoffs/author-input.md` (≤ 60 lines, English, user comments verbatim).
- Model exceptions approved by the user on 2026-12-04 are in `task-state.yaml` → `exceptions` (EX-AUTHOR, EX-PROPOSAL, EX-ARCH, EX-MAIN, EX-REVIEW). If `run-gate` cannot run review on `claude-fable-5-2` effort `medium`, stop and report; do not switch to `gpt-5.6-sol` and do not edit `scripts/`.
- One chat per phase; `resume.md` is overwritten at each phase boundary.

## Classification rationale

- Complexity: high. Signals `data_model_change` (new master tables and changes to the two dictionary tables, on paper), `cross_system` (portal PostgreSQL → Copy Data Activity → Fabric → dictionary consumers), `design_tradeoffs` (table split, mapping layer, policy scope).
- Risk: low. Documents only; no runtime behavior changes in this task.
- Architecture: required. Grain, keys, state ownership, and the PostgreSQL-to-Fabric boundary change in the design.
- Evidence: not required at triage. It is turned on only if a named decision cannot be locked from the drafts, the JSON summaries, the repository, and the user's answers.
- Runtime proof: not required; nothing runs in Fabric DEV.
- Reviewer routing: `sql-data-reviewer` only (grain, keys, PostgreSQL model, Fabric dictionary tables). No API, Spark, or pipeline reviewers, since the diff touches none of those systems.


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | Ngoại lệ model | Người dùng duyệt các exception `model_override` trong `task-state.yaml` → `exceptions`: `EX-AUTHOR` (lane `author`, `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`, phạm vi analysis và model), `EX-PROPOSAL` (lane `author_proposal`, `claude-fable-5-2`, `medium`, `claude-code-extension`, phạm vi proposal), `EX-ARCH` (lane `architect`, `claude-fable-5-2`, `medium`, `claude-code-extension`), `EX-MAIN` (lane `main`, `claude-opus-5-5`, `medium`, runtime `claude-code`; sửa hai tài liệu thiết kế và artifact của task, implement nền tảng là task sau), `EX-REVIEW` (lane `review`, `claude-fable-5-2`, `medium`, `claude-code-extension`). `models.*.expected` và `models.*.effort` giữ mặc định hệ thống. Nếu `run-gate` không chạy được review bằng `claude-fable-5-2` effort `medium` thì dừng và báo người dùng, không đổi sang `gpt-5.6-sol`, không sửa `scripts/`. | `request.md` §Constraints | 2026-12-04 |
| D-02 | Phạm vi task | Task dừng ở tài liệu: cập nhật tại chỗ `docs/context/master-data-amentity/amenity_design.md` và `policy_design.md` thành bản chuẩn. Không implement notebook, DDL, pipeline, SQL, schema, giao diện Web Portal. Không mở lại `20261202-portal-master-amenity-place-type` và không kế thừa phân loại hay artifact của task đó. 11 file JSON gốc trong `amentity/` để nguyên; ngoại lệ duy nhất là file mới `amentity/business_category_gg.json` (D-59). | `request.md` §Scope | 2026-12-04 |
| D-03 | Bảng master ở portal (Q1, Q14, Q18) | Các bảng master amenity và policy là bảng PostgreSQL của Web Portal. Hướng thiết kế: gộp `amenity` và `amenity_i18n` thành một bảng `amenity`, mỗi dòng là một giá trị × một `lang`. Bỏ `enum`, bỏ `ingestion_ts` của cả hai bảng. `amenity_id` là UUID sinh ngẫu nhiên, một `amenity_id` dùng chung cho mọi `lang` của cùng giá trị (O-02). Cột băm khóa nghiệp vụ tên `amenity_hash` (không dùng tên `row_hash`) = `uuid_format(md5(concat_ws('\|', business_sector_code, category_group_code, enum_group_code, enum_code, lang)))` (tên cột theo D-34). Thêm `is_active` (boolean). Place type gộp vào `amenity`, không có bảng place type riêng. Chi tiết do proposal, model design và architecture rà lại. | Người dùng trả lời Q1, Q14, Q18 | 2026-12-05 |
| D-04 | Lớp mapping raw → master (Q8, Q9, Q10, Q13) | Bảng mới `amenity_map_source` ở portal (cần rà thiết kế và kiến trúc): `enum_map_id` (UUID sinh ngẫu nhiên), `enum_code` (rule D-28), `source` (`partner`, `google`, …), `map_type` (`enum`, `gg_type`, `gg_bool`; D-43), `enum_map_value` (tên cột theo D-34). Partner: `enum_map_value` là toàn bộ enum trong 11 file JSON. Google: dạng lưu chốt sau probe P-01; dự kiến chỉ lưu key lá, ví dụ `parkingOptions.freeElectricVehicleParking = true` lưu thành `freeElectricVehicleParking`. Người dùng nhập cấu hình map trên portal, kể cả map google. Fabric làm phần transform (join `amenity` với `amenity_map_source`). Map theo `enum_code`. | Người dùng trả lời Q8–Q10, Q13 | 2026-12-05 |
| D-05 | Database nguồn (Q2) | PostgreSQL chứa master khác database partner. Không dùng tiền tố `slv_pn_`. | Q2 | 2026-12-05 |
| D-06 | Đường nạp vào Fabric (Q3) | Ghi vào `lh_vv_bronze` theo naming rule hiện tại trên Fabric. Công cụ: Copy Data Activity; proposal phải xét thêm phương án Copy Job. | Q3 | 2026-12-05 |
| D-07 | Kiểu nạp (Q4) | Ưu tiên nạp incremental. | Q4 | 2026-12-05 |
| D-08 | Sinh khóa (Q5) | Portal (FE và BE) sinh khóa. Fabric không tự sinh khóa master. | Q5 | 2026-12-05 |
| D-09 | Nạp lần đầu (Q6) | Lần nạp đầu lấy từ 11 file JSON, chạy một lần. Sau đó portal nhập liệu; phần này nằm ngoài phạm vi task. Cách nạp còn mở (O-07). | Q6 | 2026-12-05 |
| D-10 | Hai bảng từ điển (Q7) | `ref_dictionary_amenities` và `ref_dictionary_place_type` được phép đổi cấu trúc để dễ quản lý và tối ưu hơn. Số ngôn ngữ có thể tăng nên thiết kế phải tối ưu theo hướng đó. | Q7 | 2026-12-05 |
| D-11 | Ngành `other` (Q11) | Amenity ngành `other` lấy theo dữ liệu đang có trong `ref_dictionary_amenities`, không lấy `ggmap_amentities` của `other.json`. | Q11 | 2026-12-05 |
| D-12 | Nguồn map (Q12) | Chỉ `google` (gồm `sgm`) và `partner`. | Q12 | 2026-12-05 |
| D-13 | Nhóm bảng (Q15, Q16, Q17) | Amenity và policy là hai nhóm bảng riêng. Policy gộp mã và nhãn theo cùng cách với amenity (D-03), không còn bốn bảng. Q15 được đánh giá lại theo D-03. | Q15–Q17 | 2026-12-05 |
| D-14 | Cột bị bỏ (Q19) | Bỏ `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`, `service_flags`. | Q19 | 2026-12-05 |
| D-15 | Policy (Q20–Q27) | Có bảng gold mới `gld_srv_poi_policy` trên Fabric. Bỏ `data_type`, `item_type`, `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex`. Field boolean biểu diễn theo giá trị, không theo true/false (O-03). Bỏ `operating_hours` và `holiday_exceptions` khỏi policy. Bỏ `f_n_b.menu`. Giá trị policy theo từng POI xử lý trên Fabric ở task khác. Chấp nhận mất hàm validate cấp nhóm và nhãn cấp giữa. Policy không cần `category_group`. | Q20–Q27 | 2026-12-05 |
| D-16 | Thay từ điển (Q29, Q30) | Hai bảng từ điển được nạp lại từ master theo lịch, đi Bronze (tích hợp PostgreSQL) → Silver. Transform Bronze → Silver L1 theo cách tích hợp từ PostgreSQL: nếu full load thì phải phát hiện thay đổi và chỉ cập nhật bản ghi thay đổi; nếu incremental thì thêm một tầng Copy Data chép 1:1, không xử lý nghiệp vụ. Q30 quyết theo cùng hướng này. | Q29, Q30 | 2026-12-05 |
| D-17 | API (Q31) | API `/pois/{poi_id}/amenities` sẽ thay đổi. Output định nghĩa khi người dùng yêu cầu xử lý API đó, ngoài phạm vi task này. | Q31 | 2026-12-05 |
| D-18 | Chính tả (Q32) | Dùng đúng chính tả `accommodation`. | Q32 | 2026-12-05 |
| D-19 | Notebook legacy (Q34) | `NB_SETUP_GLD_INIT_LEGACY_POI` và `NB_SETUP_LEGACY_GOLD_POI` phải chạy lại theo amenity mới (task implement). | Q34 | 2026-12-05 |
| D-20 | Suy `category_group` partner (Q35) | Không giữ quy tắc suy `category_group` của partner qua dòng google cùng `business_category`. | Q35 | 2026-12-05 |
| D-22 | Tham chiếu và khóa (Q37, Q38) | Sửa đường dẫn JSON thành `docs/context/master-data-amentity/amentity/` và sửa ba tham chiếu mục lệch trong `policy_design.md`. Chấp nhận rủi ro trùng khóa khi bỏ cấp trung gian. | O-06 | 2026-12-05 |
| D-23 | Cách nạp lần đầu (Q6) | Một script Python đọc 11 file JSON, sinh một file `.sql` gồm lệnh INSERT (cột ID để default UUID của portal), chạy một lần trên PostgreSQL portal. Script thuộc task implement. | O-07 | 2026-12-05 |
| D-24 | Mã và nhãn policy (Q22, Q28) | Mỗi field policy là một `policy_code` (tương tự `amenity_code`, ví dụ `pet_allowed`, `free_cancellation_hours`); nhãn `policy` lấy từ `field_title.<lang>`. Không lưu giá trị true/false của field boolean. Đơn vị của `free_cancellation_hours` không cần chốt trong master: nhãn giữ đúng `field_title`. | O-03, O-04 | 2026-12-05 |
| D-25 | Nguồn place type (Q18) | Place type trên Fabric lấy theo enum của partner và `gg_type` của google, như luồng hiện hành; map qua `amenity_map_source` (`map_type` = `enum` / `gg_type`). | O-08 | 2026-12-05 |
| D-26 | `gld_srv_poi_policy` (Q20) | Bảng `gld_srv_poi_policy` thiết kế ở task khác; task này chỉ ghi nó là consumer tương lai của master policy. | O-09 | 2026-12-05 |
| D-27 | Portal cho incremental (Q4) | Portal xác nhận luôn cập nhật `updated_at` và không xóa cứng. | O-10 | 2026-12-05 |
| D-28 | Rule `enum_code` (Q1) | `enum_code` (trước là `amenity_code`, D-34) = `business_sector_code` + `-` + snake(enum) (rule R2). Kiểm tra trên 11 file JSON ngày 2026-12-05: 0 mã trùng. Giới hạn: hai field cùng ngành có cùng enum sẽ trùng mã. | O-01 | 2026-12-06 |
| D-29 | Ngành `other` (Q33) | Bỏ dòng `takeout` của ngành `other`; người dùng đã kiểm tra, không có nhãn `takeout`. | O-05 (một phần) | 2026-12-06 |
| D-30 | `category_group` (Q19, Q35) | Bỏ `category_group` của place type, bỏ cả cột này trong `slv_poi_entity_non_enrich`. | O-08 | 2026-12-06 |
| D-31 | Policy có enum thật (Q22) | Với field có enum thật: key ngoài (field, ví dụ `smoking_policy`) là `group_policy_code`, mỗi giá trị enum là một `policy_code` (ví dụ `non_smoking`); nhãn `field_title.<lang>` của field là `group_policy`, nhãn của giá trị enum là `policy`. Field không có enum theo D-24. | O-12 | 2026-12-06 |
| D-32 | `specialty_tags` ngoài JSON (P-01 F-07) | Bỏ 7 giá trị partner `f_n_b` `specialty_tags` không có trong enum JSON (`Casual Dining`, `European style deli`, `Hẹn hò`, `Nghệ thuật thực cảnh`, `Trải nghiệm ẩm thực`, `Ẩm thực Việt quý hiếm`, `Ẩm thực cung đình`): không đưa vào master, không map. | O-13 | 2026-12-06 |
| D-33 | Ngành `other` (Q33) | Bỏ toàn bộ 16 dòng google còn lại của ngành `other` trong `ref_dictionary_amenities` (`curbsidePickup`, `reservable`, `servesBreakfast`, `servesLunch`, `servesDinner`, `servesBeer`, `servesWine`, `servesBrunch`, `servesVegetarianFood`, `menuForChildren`, `servesDessert`, `servesCoffee`, `allowsDogs`, `pureServiceAreaBusiness`, `acceptsDebitCards`, `acceptsNfc`). Cùng D-29, master không có amenity ngành `other` từ dữ liệu cũ; portal thêm khi cần. Hiện các dòng này không nằm trong tập ghim của `NB_SLV_POI_AMENITY` nên không sinh dòng `slv_poi_amenity`. | O-05 | 2026-12-06 |
| D-21 | Số dòng (Q36) | Khi có mâu thuẫn, đếm lại từ 11 file JSON. Main đếm lại ngày 2026-12-05: 412 giá trị amenity (419 nếu tính cả 7 giá trị `attraction.visitor_logistics.supported_languages` mà nháp loại). Số 416 ở `amenity_design.md` §3 là sai. | Q36 | 2026-12-05 |
| D-34 | Đổi tên cột (proposal) | Bảng `amenity`: nhãn ngành `business_category` → `business_sector`; mã ngành `business_sector` → `business_sector_code`; `amenity_group_code` → `enum_group_code`; `amenity_code` → `enum_code`; nhãn giá trị `amenity` → `enum_label`. Bảng `amenity_map_source`: `amenity_map_id` → `enum_map_id`; `amenity_code` → `enum_code`; `amenity_map_value` → `enum_map_value`. Tên bảng `amenity`, `amenity_map_source` và cột `amenity_id`, `amenity_hash`, `category_group_code`, `category_group`, `amenity_group` không đổi (xem O-19). | Người dùng, phase proposal | 2026-12-07 |
| D-35 | Business category (proposal) | Giá trị của `amenity` có `enum_group_code` in (`main_category`, `core_competency`, `main_cuisine`, `business_category`, `business_model`, `vehicle_types`, `business_type`) là business category (place type), không tính là amenity. `guide_languages` là amenity; `tour_n_activities` không có business category (D-61). | Người dùng, phase proposal | 2026-12-07 |
| D-36 | Công cụ nạp (proposal Q1) | Copy Data Activity, trong một Data Pipeline riêng cho master data. Không dùng Copy Job. | proposal Q1 | 2026-12-07 |
| D-37 | Tên bảng bronze (proposal Q2) | Dạng `brz_<nguồn>_<bảng nguồn>` ở `lh_vv_bronze.dbo`, một bảng cho mỗi bảng portal (`amenity`, `amenity_map_source`, `policy`). Mã nguồn `portal` hay `pm` còn mở (O-17). | proposal Q2 | 2026-12-07 |
| D-38 | Tầng chép 1:1 (proposal Q3) | Tầng Copy Data chép 1:1 của D-16 không có transform nghiệp vụ: bronze có gì thì silver L1 có vậy, như Full Load hoặc Delete + Insert. Hệ quả Main ghi lại (Architect xác nhận): L1 giữ mọi phiên bản dòng mà bronze có; bước chọn phiên bản mới nhất theo khóa portal nằm ở bước dựng hai bảng từ điển, không nằm ở L1. | proposal Q3 | 2026-12-07 |
| D-39 | Tiền tố silver L1 (proposal Q4) | `slv_pm_<bảng portal>` ở `lh_vv_silver.dbo`: `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy`. | proposal Q4 | 2026-12-07 |
| D-40 | Tên bảng từ điển (proposal Q5; sửa bởi D-96) | Thay `ref_dictionary_amenities` và `ref_dictionary_place_type` bằng một bảng mới `lh_vv_silver.dbo.slv_ref_dictionary_amenities` (cấu trúc mới, nạp từ L1, gồm cả place type; D-96). Không có `slv_ref_dictionary_place_type`. Mọi `SPEC.inputs`, cạnh ctrl, DDL và test trỏ tên mới. Gỡ hai bảng cũ cần bước rollback và forward-recovery trong `runtime-runbook.md` của task implement (`AGENTS.md` §8). | proposal Q5 | 2026-12-07 |
| D-41 | Đa ngôn ngữ hạ nguồn (proposal Q6) | Hướng 3: thêm `lang` vào grain của `slv_poi_amenity`. Phạm vi ở gold và `apps` còn mở (O-20). | proposal Q6 | 2026-12-07 |
| D-42 | Rule place type trên Fabric (proposal Q7) | Place type (xác định `business_sector` và `business_category` của POI) là các giá trị `enum_map_value` của `amenity_map_source` có `enum_code` thuộc dòng `amenity` với `enum_group_code` trong tập D-35; các dòng này là dòng `is_category = true` của `slv_ref_dictionary_amenities` (D-96). Partner: `source = 'partner'` và `map_type = 'enum'`. Google: `source = 'google'` và `map_type = 'gg_type'`. | proposal Q7 | 2026-12-07 |
| D-43 | `map_type` google (proposal Q8) | Google có hai `map_type`: `gg_type` (phần tử `primary_type` / `types_json`; mỗi phần tử của `JSON_MATCH` và `TYPE_MATCH` hiện hành thành một dòng `gg_type`) và `gg_bool` (cờ boolean của `source_flags_json`, ví dụ `freeStreetParking`, `outdoorSeating`; khớp khi giá trị là `true`). Bỏ ba tập ghim `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` trong `NB_SLV_POI_AMENITY`. | proposal Q8 | 2026-12-07 |
| D-44 | Chuẩn hóa chuỗi (proposal Q10) | Portal lưu nguyên văn enum JSON trong `enum_map_value`; Fabric giữ cách chuẩn hóa hiện hành của từng nhánh (google place type `lower(trim())`, partner place type đúng chữ, partner amenity `trim()`). | proposal Q10 | 2026-12-07 |
| D-45 | Ngừng dùng (proposal Q11) | Bỏ `deleted_at`; chỉ `is_active` là tín hiệu ngừng dùng. Dòng hạ nguồn của giá trị không còn active biến mất ở lần `RECOMPUTE` kế tiếp, không cần DROP bảng. Cơ chế lan xóa tới gold và `apps` do Architect quyết. | proposal Q11 | 2026-12-07 |
| D-46 | Fact portal (proposal Q12) | `updated_at` theo UTC+0, gán khi update thành công. Một lần update chỉ đổi một dòng (`amenity_id`, `lang`). Fabric kết nối PostgreSQL qua Fabric connection; người dùng đã test kết nối thành công. | proposal Q12 | 2026-12-07 |
| D-47 | Bảng policy (proposal Q13) | Bảng portal `policy`, khóa (`policy_id`, `lang`), `policy_id` UUID ngẫu nhiên dùng chung cho mọi `lang`, cột băm `policy_hash` cùng kiểu `amenity_hash`. Nạp sang Fabric ngay trong cùng pipeline tới L1 (`slv_pm_policy`) và dừng ở đó cho tới task `gld_srv_poi_policy` (D-26). | proposal Q13 | 2026-12-07 |
| D-48 | Giá trị raw không có map (proposal Q15) | Không ghi dòng thiếu `enum_code` vào `slv_poi_amenity`; ghi số giá trị không khớp vào log để vận hành biết cần thêm map. | proposal Q15 | 2026-12-07 |
| D-49 | Notebook init legacy (proposal Q16) | `NB_SETUP_GLD_INIT_LEGACY_POI` và `NB_SETUP_LEGACY_GOLD_POI` khớp token với `enum_map_value` và với `enum_label` của `lang` = `en`, `vi` đọc từ `slv_ref_dictionary_amenities` (sửa theo D-77), giữ đủ ba cách khớp hiện hành. | proposal Q16, model Q13 | 2026-12-08 |
| D-50 | Cột bỏ ở hạ nguồn (proposal Q17) | Bỏ `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` và `category_group` xuyên suốt: `slv_poi_entity_non_enrich`, `gld_enr_poi_info` (`NB_ENR_POI_INFO`), `NB_GLD_SRV_POI_INFO` (`ENTITY_OUT_COLS`, `_require`). Bỏ `service_flags` ở `slv_poi_amenity` và `service_flag` ở `gld_enr_poi_info`. Bỏ cả `service_flags` ở `gld_srv_poi_amenity` và `apps.srv_poi_amenity` (D-65). | proposal Q17 | 2026-12-07 |
| D-51 | Phạm vi map partner (proposal Q18) | Map hết: mọi enum trong 11 file JSON hiện tại (chưa tính phần bổ sung của O-18) đều map cho `partner`. Đây là xác nhận nghiệp vụ của người dùng; F-09 (các field partner khác chưa được profile) được chấp nhận. | proposal Q18 | 2026-12-07 |
| D-52 | Map google ban đầu và cutover (proposal Q19) | Main lập bảng đối chiếu "dòng google hiện hành → `enum_code`" để người dùng duyệt, rồi nạp một lần cùng script D-23. Không chạy song song từ điển cũ và mới. Phần place type đã có: `amentity/business_category_gg.json` (D-59 đến D-62). Phần amenity google (`gg_bool` và `gg_type` từ seed `ref_dictionary_amenities` và ba tập ghim của `NB_SLV_POI_AMENITY`) còn phải lập ở phase `--kind model`. | proposal Q19 | 2026-12-07 |
| D-53 | `ctrl_cfg_schema_registry` (proposal Q20) | Không thêm dòng registry; mapping cột khai báo trong pipeline. Architect xác nhận theo `CTRL_TABLES_CONTEXT.md`. | proposal Q20 | 2026-12-07 |
| D-54 | Consumer bổ sung (proposal Q21) | Ngoài `problem-analysis.md` H2 và `proposal.md` §6, consumer phải sửa còn có: `NB_ENR_POI_INFO` (cell `36415d3b`), `NB_GLD_SRV_POI_INFO` (cell `srvinfobuild`), `NB_GLD_SRV_POI_AMENITY`, `NB_SETUP_GLD_INIT_DDL`, `sql/postgres/gld_srv_serve.pg.sql`, `services/data-serving-service` (`PoiAmenityGroupResponse`, `SrvPoiAmenity`, `PoiControllerIntegrationTest`, `PoiServiceTest`). Không chạy lại proposal; danh sách đưa vào input của `--kind model` và Architect. | proposal Q21 | 2026-12-07 |

| D-55 | Policy chi tiết (O-16) | Field policy không có enum: `group_policy_code` = `policy_code`. Bảng `policy` giữ cột `enum` (giá trị gốc, vì policy không có bảng map) và `sort_order` (thứ tự enum trong file). Người dùng kiểm tra lại khi tạo bảng. | O-16 | 2026-12-07 |
| D-56 | Tên bronze (O-17) | `lh_vv_bronze.dbo.brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy` (mã nguồn `pm`, khớp D-39). | O-17 | 2026-12-07 |
| D-57 | Đổi tên tiếp (O-19) | `amenity.amenity_group` giữ tên. Bảng `policy`: nhãn ngành `business_category` → `business_sector`, mã ngành `business_sector` → `business_sector_code`. | O-19 | 2026-12-07 |
| D-58 | Grain gold amenity (O-20) | Phương án (a): `lang` vào grain của cả `gld_srv_poi_amenity` và `apps.srv_poi_amenity`; API `/pois/{poi_id}/amenities` đổi theo (output định nghĩa ở task API, D-17). | O-20 | 2026-12-07 |
| D-59 | File bổ sung business category google (O-18) | Dữ liệu từ `business_cate_gg.txt` của người dùng ghi vào file riêng `docs/context/master-data-amentity/amentity/business_category_gg.json`; 11 file JSON gốc giữ nguyên. File này là bảng đối chiếu google cho place type (D-52) và là input của script D-23: khối `business_category` thêm dòng vào `amenity`, khối `gg_type_map` thêm dòng `source = google`, `map_type = gg_type` vào `amenity_map_source`. Main sinh ngày 2026-12-07: 10 ngành, 64 business category mới, 300 dòng `gg_type` (101 trùng enum JSON, 42 gộp vào enum có sẵn, 157 trỏ tới category mới). | O-18 | 2026-12-07 |
| D-60 | Rule gộp (O-18) | Gộp vào enum JSON có sẵn, `enum_map_value` giữ nguyên google type: `f_n_b` `vietnamese_restaurant`, `chinese_restaurant`, `japanese_restaurant`, `korean_restaurant`, `thai_restaurant`, `french_restaurant`, `italian_restaurant`, `american_restaurant` → `Vietnamese` … `American`; `western_restaurant` → `Western General`; `bar_n_pub_or_nightlife` → `Bar & Pub/ Nightlife`; `shopping_n_retail` `local_or_night_market` → `Local/ Night Market`; `accommodation` `campground` → `Campground/ Glamping`; `spa_n_wellness` `spa` → `Day Spa`. `pakistani_restaurant`, `bangladeshi_restaurant`, `sri_lankan_restaurant` chỉ map vào `international`. Giữ các category trùng tên ngành (`f_n_b`, `shopping_n_retail`, `attraction`, `transport_on_demand`). | O-18 | 2026-12-07 |
| D-61 | Ngành (O-18) | `public_poi` là ngành mới (Main chọn `category_group_code = facilities`, `enum_group_code = main_category`, nhãn nhóm dùng lại của `accommodation`). `tour_n_activities` không có business category; POI của ngành này nhận fallback D-92; `guide_languages` là amenity. Chấp nhận google không phân loại được vào `event`, `tour_n_activities`, `transport_route_base`. | O-18 | 2026-12-07 |
| D-62 | Nhãn business category mới (O-18) | Thứ tự lấy nhãn: enum JSON của ngành → `other.json` `ggmap_amentities` → nhãn `category` của ngành (category trùng tên ngành) → Main tự dịch vi/en/ko. Người dùng không duyệt từng nhãn. Kết quả: 12 `other_json`, 4 `sector_category`, 48 `translated` (cột `label_source` trong file). | O-18 | 2026-12-07 |

| D-63 | Khoảng chồng lấn (O-14, proposal Q9) | Mỗi lần nạp incremental đọc `updated_at >= watermark - 10 phút`; watermark = `max(updated_at)` của dữ liệu đã đọc, không theo giờ Fabric. Dòng đọc trùng được loại ở bước chọn phiên bản mới nhất (D-38). Không full load định kỳ; giữ thao tác reset watermark để nạp lại toàn bộ bằng tay. | O-14 | 2026-12-07 |
| D-64 | Lọc theo ngành (O-15, proposal Q14) | Tra map partner lọc theo ngành của POI: chỉ khớp dòng `amenity_map_source` có `enum_code` thuộc `business_sector_code` của POI. POI ngành NULL không khớp; giá trị không khớp ghi log (D-48). Hệ quả chấp nhận: 3 POI `event` mang tag `f_n_b` (F-08) không nhận tag đó. | O-15 | 2026-12-07 |
| D-65 | `service_flags` ở gold (O-21) | Bỏ `service_flags` ở `gld_srv_poi_amenity` và `apps.srv_poi_amenity`, vì D-58 đã đổi grain và API đổi theo. Thay phần giữ NULL của D-50. | O-21 | 2026-12-07 |
| D-66 | Khóa `amenity_map_source` (model Q1, Q2) | Thêm `enum_group_code` vào `amenity_map_source`. Khóa nghiệp vụ UNIQUE (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`); map theo cặp (`enum_group_code`, `enum_code`), không theo `enum_code` đơn lẻ (sửa cách map của D-04). Lý do: `f_n_b-buffet`, `f_n_b-fine_dining` có ở cả `specialty_tags` và `main_cuisine`. D-28 giữ nguyên, mã trong `business_category_gg.json` không đổi. Cột `is_active`, `created_at`, `updated_at` theo D-27, D-63. | model Q1, Q2 | 2026-12-08 |
| D-67 | Phạm vi nạp `other` (model Q3) | Không nạp 158 giá trị `other.json` và 7 giá trị `supported_languages`. Portal lần đầu: `amenity` 318 giá trị × 3 `lang` = 954 dòng; `amenity_map_source` partner 254 dòng (`model-design.md` §Row counts, case A, chưa tính D-68). | model Q3 | 2026-12-08 |
| D-68 | Crosswalk google amenity (model Q4 a, c, d, e) | (a) 13 flag ghim không có đích (A01–A09, A27, A28, F27, F28) thành giá trị amenity mới của ngành đó; `enum_code` = `business_sector_code-snake_case(key)` theo D-28, ví dụ `accommodation-free_street_parking`; `enum_map_value` giữ key lá gốc (`freeStreetParking`). (c) Nạp T07, T08, S01, S02, S03, F29, F33 và cả A14 với đích ghi trong `model-design.md` §Google amenity crosswalk. (d) Xác nhận đích A13, A29, A30, F26. (e) Mỗi token của `JSON_MATCH` một dòng `gg_type`. Nhóm (b) còn mở (O-23). | model Q4 | 2026-12-08 |
| D-69 | Lọc ngành cho google (model Q5) | Lookup google amenity (`gg_bool` và `gg_type` amenity) lọc theo ngành của POI như D-64. POI ngành NULL không nhận dòng. | model Q5 | 2026-12-08 |
| D-70 | Khóa bảng amenity downstream (model Q6) | `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`: khóa (`poi_id`, `enum_group_code`, `enum_code`, `lang`) theo D-66; bỏ `amenity_raw` khỏi khóa và cột. `business_sector` giữ là mã; cột mã cũ `amenity_group` đổi tên `enum_group_code`, `amenity_group` là nhãn. | model Q6 | 2026-12-08 |
| D-71 | Business category trên entity (model Q7) | Bỏ `business_category_vi` trên `slv_poi_entity_non_enrich` (và các bảng đọc theo `ENTITY_OUT_COLS`). Thêm `business_category_code` = `enum_code` của dòng `amenity` có `enum_group_code` trong tập D-35. Ngôn ngữ của cột `business_category` còn giữ: O-24. | model Q7 | 2026-12-08 |
| D-72 | `policy_group_code` (model Q8) | `policy` giữ `policy_group_code` và nhãn `policy_group`. `policy_hash` = dạng D-03 trên (`business_sector_code`, `category_group_code`, `policy_group_code`, `group_policy_code`, `policy_code`, `lang`). | model Q8 | 2026-12-08 |
| D-73 | ID chung cho 3 `lang` (model Q9) | Script D-23 sinh một UUID ngẫu nhiên mỗi giá trị và ghi tường minh `amenity_id` / `policy_id` cho cả 3 dòng `lang`. Default cột chỉ giữ cho `amenity_map_source.enum_map_id`. Fabric không sinh khóa (D-08). | model Q9 | 2026-12-08 |
| D-74 | Cột kỹ thuật bronze, L1 (model Q10) | `brz_pm_*` thêm `_loaded_at`, `_pipeline_run_id`, `_watermark_from` (ghi `[PROPOSED]` vào `02_NAMING_CONVENTION.md` §5.2 ở task implement). `slv_pm_*` giữ 1:1 các cột này và `created_at` / `updated_at` của portal, không đổi tên `src_`, không thêm cột audit (D-38). Kiểu dữ liệu Copy Data Activity ghi ra: chạy một lần copy ở DEV và ghi schema trước khi viết DDL (task implement). | model Q10 | 2026-12-08 |
| D-75 | Kiểu vật lý portal (model Q11) | ID và hash kiểu `text`; timestamp kiểu `timestamptz` (UTC, D-46). Ai tính hash: O-25. | model Q11 | 2026-12-08 |
| D-76 | Google type có `->` (model Q12) | Lấy phần sau `->`, bỏ phần trước. Main đã sửa `business_category_gg.json`: `nature_preserve` (`attraction-nature_reserve`), `go_karting_venue` (`attraction-indoor_entertainment`). `gg_type_map` vẫn 300 dòng. | model Q12 | 2026-12-08 |
| D-77 | Nhãn cho notebook legacy init (model Q13) | Hai notebook legacy đọc `enum_map_value` và `enum_label` (`lang` in `en`, `vi`) từ `slv_ref_dictionary_amenities`, không đọc L1 (sửa D-49). | model Q13 | 2026-12-08 |
| D-78 | Cột bỏ ở serving info (model Q14b) | Main đã kiểm tra: sáu cột bỏ của D-50 không có trong `DEST_COLS` của `NB_GLD_SRV_POI_INFO` và không có trong `sql/postgres/gld_srv_serve.pg.sql`; chỉ có trong `ENTITY_OUT_COLS`. `gld_srv_poi_info` và `apps.srv_poi_info` không mất cột. | model Q14b | 2026-12-08 |
| D-79 | 25 mục google không ghim (model Q4b, O-23) | F01–F17: không nạp làm amenity; 19 token đã có trong `gg_type_map` làm place type. T05: không thêm dòng, key `goodForChildren` đã nạp qua T07 (`attraction-family_friendly`). T01–T04, T06: nạp như D-68(a), enum mới `attraction-<snake_case(key)>`, `enum_map_value` giữ key lá gốc. | model Q4b, O-23 | 2026-12-08 |
| D-80 | Key place type partner (model Q15, O-27) | Lookup place type partner đọc key của ngành POI, lấy từ `business_category_gg.json` → `sectors` → `enum_group_code` (`main_category`, `main_cuisine`, `core_competency`, `business_category`, `business_model`, `vehicle_types`, `business_type`), không chỉ `main_category` như `NB_SLV_POI_ENTITY_NON_ENRICH` hiện tại. Đường dẫn trong payload và dạng giá trị (chuỗi/mảng) khóa theo kết quả P-01d (O-26). | model Q15, O-27 | 2026-12-08 |
| D-81 | Nhóm và nhãn 18 amenity mới (O-22) | Mỗi giá trị vào ô của dòng seed google: A01–A09 `facilities` / `general_amenities`; A27–A28 `facilities` / `accessibility` (accommodation); F27–F28 `facilities` / `space_and_services` (f_n_b); T01–T04, T06 `facilities` / `facilities_and_services` (attraction). Không trùng `enum_code` nào của 10 file JSON. Nhãn do Main viết (`label_source = translated`, như D-62), en / vi / ko: `accommodation-free_street_parking`: Free street parking / Đỗ xe miễn phí trên đường / 무료 노상 주차; `accommodation-valet_parking`: Valet parking / Dịch vụ đỗ xe hộ / 발레 파킹; `accommodation-free_garage_parking`: Free garage parking / Bãi đỗ xe trong nhà miễn phí / 무료 실내 주차장; `accommodation-paid_garage_parking`: Paid garage parking / Bãi đỗ xe trong nhà có phí / 유료 실내 주차장; `accommodation-outdoor_seating`: Outdoor seating / Chỗ ngồi ngoài trời / 야외 좌석; `accommodation-restroom`: Restroom / Nhà vệ sinh / 화장실; `accommodation-good_for_children`: Good for children / Phù hợp với trẻ em / 어린이에게 적합; `accommodation-good_for_groups`: Good for groups / Phù hợp cho nhóm / 단체에 적합; `accommodation-live_music`: Live music / Nhạc sống / 라이브 음악; `accommodation-wheelchair_accessible_seating`: Wheelchair-accessible seating / Chỗ ngồi cho xe lăn / 휠체어 이용 가능 좌석; `accommodation-wheelchair_accessible_elevator`: Wheelchair-accessible elevator / Thang máy cho xe lăn / 휠체어 이용 가능 엘리베이터; `f_n_b-restroom`: Restroom / Nhà vệ sinh / 화장실; `f_n_b-good_for_children`: Good for children / Phù hợp với trẻ em / 어린이에게 적합; `attraction-wheelchair_accessible_entrance`: Wheelchair-accessible entrance / Lối vào cho xe lăn / 휠체어 이용 가능 입구; `attraction-wheelchair_accessible_parking`: Wheelchair-accessible parking / Chỗ đỗ xe cho xe lăn / 휠체어 이용 가능 주차장; `attraction-wheelchair_accessible_restroom`: Wheelchair-accessible restroom / Nhà vệ sinh cho xe lăn / 휠체어 이용 가능 화장실; `attraction-restroom`: Restroom / Nhà vệ sinh / 화장실; `attraction-live_music`: Live music / Nhạc sống / 라이브 음악. | O-22 | 2026-12-08 |
| D-82 | Ngôn ngữ `business_category` (O-24) | Cột `business_category` còn lại trên `slv_poi_entity_non_enrich` chứa nhãn `en`. Nhãn ngôn ngữ khác tra dictionary bằng `business_category_code` + `lang`. | O-24 | 2026-12-08 |
| D-83 | Ai tính hash ở portal (O-25) | Cách tính `amenity_hash` / `policy_hash` (cột generated hay backend) do team Portal quyết, người dùng trao đổi thêm với Portal. Không ảnh hưởng phía Data: Fabric chỉ đọc giá trị hash đã có. Công thức hash giữ theo D-03, D-72; kiểu `text` theo D-75. | O-25 | 2026-12-08 |
| D-84 | Kết quả probe P-01 chạy lại (O-26) | `evidence/results/raw_amenity_place_type_forms.md` (2026-12-08, F-01..F-11). D-04 giữ: 38 key lá google không trùng giữa các nhóm (F-01). D-80 khóa đường dẫn: `<category_group_code>.[classification.]<enum_group_code>` theo `sectors` (F-08); giá trị là key enum JSON (F-09). Hệ quả chấp nhận theo D-64, D-80: key nằm ngoài ngành của POI và POI ngành NULL không được đọc (F-10); 7 `specialty_tags` tự do của D-32 không khớp, ghi log D-48 (F-11). Dòng map không có POI nào hôm nay vẫn giữ (F-02). | O-26 | 2026-12-08 |
| D-85 | `vehicle_types` dạng mảng (O-28) | Place type của POI `transport_route_base` lấy phần tử đầu tiên của mảng `fleet_profile.vehicle_types`; mảng nhiều hơn một phần tử ghi log (D-48). | O-28 | 2026-12-08 |
| D-86 | `steak_house` cho amenity (O-29) | Thêm dòng `amenity_map_source`: `google` / `gg_type` / `steak_house` → `specialty_tags` / `f_n_b-steakhouse`. Giữ dòng `steakhouse` (F22). | O-29 | 2026-12-08 |
| D-87 | Key và type google chưa map (O-30) | Không thêm trong task này: 18 key lá (F-03) và 196 google type (F-05) không có dòng map; POI chỉ mang các type này không khớp dòng nào trong dictionary, nhận fallback của nhánh theo D-92, ghi log (D-48). Tài liệu thiết kế ghi hai danh sách làm backlog cấu hình cho Portal. | O-30, `architecture.md` §18 Q5 | 2026-12-08 |
| D-88 | Idle-skip guard pipeline master (arch Q1) | Pipeline master có idle-skip guard theo `architecture.md` §6.1 bước 2: `Lookup_SRC_FP` (portal) và `Lookup_L1_FP` (SQL endpoint `lh_vv_silver`, chỉ batch có `_loaded_at` lớn nhất) tính (`count(*)`, `max(updated_at)`, tổng `updated_at` theo epoch microsecond) trên `updated_at >= lower`; bằng nhau thì bỏ `Copy_BRZ` và `Copy_L1` của bảng đó. Overlap 10 phút (D-63) giữ cho mọi lần nạp thật. Phụ thuộc `[VERIFY]` V2 (`timestamptz` giữ microsecond, UTC). | `architecture.md` §6.1, §18 Q1 | 2026-12-08 |
| D-89 | Tên và lịch pipeline master (arch Q2) | Tên `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`, concurrency 1, lịch 30 phút, có trigger tay; tham số `p_full_reload` (bool, mặc định false), `p_tables` (mặc định cả ba bảng). Độ trễ xấu nhất portal → gold khoảng 30 + 15 + 60 phút, cộng bước chuyển sang `apps`. | `architecture.md` §6.1, §18 Q2 | 2026-12-08 |
| D-90 | Ý nghĩa mã nguồn `pm` (arch Q3) | `pm` = portal master (`brz_pm_*`, `slv_pm_*`, D-39, D-56). Task implement cập nhật `docs/context/02_NAMING_CONVENTION.md` §1; đề xuất POI management `[PROPOSED]` dùng mã khác. Task này không sửa file convention (D-02). | `architecture.md` §18 Q3 | 2026-12-08 |
| D-91 | Cập nhật `model-design.md` (arch Q4) | (a) Khóa dictionary = khóa map D-66 × `lang`: (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`) (bảng gộp D-96). (b) Từ điển có cột `category_group_code` để dựng đường dẫn D-80 `<category_group_code>.[classification.]<enum_group_code>`; không ghim cứng đường dẫn trong notebook. Chạy lại `python scripts/vv.py run-author 20261204-amenity-place-type-design-lock --kind model` (EX-AUTHOR) để `model-design.md` khớp sổ quyết định D-66 đến D-93, trước khi Main viết mục A8 của `amenity_design.md`. | `architecture.md` §5, §18 Q4 | 2026-12-08 |
| D-92 | POI không khớp place type (arch Q5, model Q4) | Khi không có dòng place type khớp: `business_category_code` = `business_sector_code` của POI; `business_category` (nhãn `en`) = nhãn ngành `business_sector` ở `lang = 'en'`, tra theo `business_sector_code` trong từ điển, quy tắc rút về một nhãn ở D-97; nhãn ngôn ngữ khác tra theo `business_sector_code` + `lang` cùng quy tắc. Ngành không có nhãn trong từ điển (nhánh google ghi ngành `other`) giữ fallback hiện tại của nhánh (`other` / `other`). Hệ quả chấp nhận: POI partner ngành NULL vẫn có `business_category_code` NULL. Vẫn ghi log không khớp (D-48). Thay quy tắc `other` cố định của bản trước. | `architecture.md` §18 Q5; `model-design.md` Q4 | 2026-12-08 |
| D-93 | `map_type` của A14 `serves_meals` (arch Q6) | Dòng map A14 dùng `map_type` = `gg_bool`; tính trong 42 dòng `gg_bool` của `amenity_map_source`. | `architecture.md` §5, §18 Q6 | 2026-12-08 |
| D-94 | Đoạn `classification` của đường dẫn place type partner (model Q1, Q2) | Kết quả P-01 chạy lại 2026-12-08 lưu ở `evidence/results/raw_amenity_place_type_forms.md` (F-01..F-11, P-01d). Consumer đọc `<category_group_code>.<enum_group_code>`; không có thì đọc `<category_group_code>.classification.<enum_group_code>`. `classification` là hằng định dạng của D-84, không thêm cột ở master hay từ điển. Bằng chứng F-08: chỉ `attraction` dùng cấp `classification`, không ngành nào có cả hai dạng. | `model-design.md` Q1, Q2 | 2026-12-08 |
| D-95 | `business_category_vi` / `business_category_code` sau entity (model Q3) | Bỏ `business_category_vi` ở `gld_enr_poi_info` (`NB_ENR_POI_INFO`) và khỏi `ENTITY_OUT_COLS` của `NB_GLD_SRV_POI_INFO`. Thêm `business_category_code` vào `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info` và `apps.srv_poi_info` (`ENT_COLS`, `ENTITY_OUT_COLS`, `OUT_COLS`, DDL gold, `sql/postgres/gld_srv_serve.pg.sql`). Trường API do task API quyết (D-17). Bổ sung D-71, D-78. | `model-design.md` Q3 | 2026-12-08 |
| D-96 | Gộp hai bảng từ điển (review round 1 SQL-001) | Gộp `slv_ref_dictionary_place_type` vào `lh_vv_silver.dbo.slv_ref_dictionary_amenities`; một node `NB_SLV_REF_DICTIONARY_AMENITIES` trong `PL_VV_TRANS_SLV_TO_ENR_15M`, bỏ node và bảng place type. Grain: một dòng map active × một `lang`. Khóa (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`). Cột `is_category` (boolean) do node tính = `enum_group_code` thuộc tập D-35; tập D-35 chỉ nằm ở node này, consumer lọc theo `is_category`. Một cột raw `enum_map_value` (bỏ tên `place_type`) và một cột nhãn `enum_label` (bỏ `business_category` trong từ điển); mọi dòng có `category_group_code`, `category_group`, `amenity_group`. `NB_SLV_POI_ENTITY_NON_ENRICH` đọc dòng `is_category = true` và lấy `enum_label` làm `business_category`; `NB_SLV_POI_AMENITY` và hai notebook legacy đọc dòng `is_category = false`. Sửa D-40, D-42, D-91. Chạy lại `run-author --kind model` (EX-AUTHOR) rồi `run-gate` Architect (EX-ARCH, round 2/2) trước khi Main sửa `amenity_design.md`. | Người dùng, review round 1 SQL-001 | 2026-12-08 |
| D-97 | Nhãn ngành cho fallback D-92 (review round 1 SQL-001) | Nhãn ngành của (`business_sector_code`, `lang`) = `min(business_sector)` trên mọi dòng của `slv_ref_dictionary_amenities` (cả `is_category` true và false) có cặp đó; đúng một dòng mỗi cặp, cùng dữ liệu luôn ra cùng nhãn. Node từ điển ghi metric số (`business_sector_code`, `lang`) có hơn một nhãn `business_sector` khác nhau vào `qg_json`. Bổ sung D-92. | Người dùng, review round 1 SQL-001 | 2026-12-08 |

### Còn mở

- Không còn điểm mở. Phase architecture: Q1–Q6 của `architecture.md` §18 đã chốt (D-88 đến D-93).

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SQL-001 | P1 | `fixed` | Người dùng chọn gộp hai bảng từ điển (D-96) và quy tắc nhãn ngành `min(business_sector)` theo (`business_sector_code`, `lang`) trên bảng gộp, có metric nhãn khác nhau (D-97), 2026-12-08. Chưa áp dụng vào `amenity_design.md`: chờ `run-author --kind model` và Architect round 2, sau đó Main sửa §1, §7–§11 và review round 2 kiểm tra. | |
| SQL-002 | P1 | `fixed` | Người dùng chọn `fixed` (2026-12-08). `amenity_design.md` §6 bước 1, 3: `lower` truyền vào query portal là literal `timestamptz` đủ microsecond, có offset UTC tường minh. §11 V2: tách hệ quả mất microsecond (guard, dung lượng) và lệch UTC (watermark đọc 0 dòng mãi); V2 phải pass trước lần incremental đầu, tiêu chí `MAX(updated_at)` endpoint = `max(updated_at)` portal theo UTC. Khác `architecture.md` §17 V2: ghi ở `Sai lệch so với kiến trúc`. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## ARCHITECTURE

RESULT: PASS
size: 32001 bytes

## FILES

- architecture.md | 32001 bytes | large: use toc/show
- decision.md | 47728 bytes | large: use toc/show
- evidence/plan.md | 383 bytes | placeholder
- evidence/probes/raw_amenity_place_type_forms.py | 7364 bytes
- evidence/probes/README.md | 175 bytes | placeholder
- evidence/results/raw_amenity_place_type_forms.md | 34513 bytes | large: use toc/show
- handoffs/analysis-questions.md | 18291 bytes
- handoffs/architect.md | 49411 bytes | large: use toc/show
- handoffs/author-input.md | 4793 bytes
- handoffs/review-round-1.md | 1605 bytes
- model-design.md | 56842 bytes | large: use toc/show
- problem-analysis.md | 38687 bytes | large: use toc/show
- proposal.md | 39698 bytes | large: use toc/show
- request.md | 5661 bytes
- resume.md | 3185 bytes
- reviews/README.md | 157 bytes | placeholder
- reviews/round-1.json | 497 bytes
- reviews/round-1.md | 4741 bytes
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 2870 bytes
- verification/verify.log | 1129 bytes

## NEXT

python scripts/vv.py run-gate 20261204-amenity-place-type-design-lock

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### docs/context/master-data-amentity/amenity_design.md (66080 bytes)

# Thiết kế master data amenity và place type | L1-L607
## 1. Mô hình | L14-L48
## 2. Phạm vi lấy từ file | L49-L89
## 3. Bảng `amenity` | L90-L116
## 4. Bảng `amenity_map_source` | L117-L156
## 5. Quy tắc `enum_code` | L157-L183
## 6. Luồng nạp Fabric | L184-L224
## 7. Hai bảng từ điển | L225-L291
## 8. Rule tra cứu | L292-L312
## 9. Bảng hạ nguồn và consumer | L313-L357
## 10. Vận hành | L358-L384
## 11. Cutover và rollback | L385-L409
## 12. Sample | L410-L578
### Giá trị theo nhóm | L412-L448
### Nhãn `business_sector` | L449-L464
### Nhãn `category_group` | L465-L480
### Nhãn `amenity_group` | L481-L498
### `enum_code` và `enum_label` | L499-L516
### Ví dụ dòng đầy đủ của `amenity` | L517-L533
### 18 amenity mới từ key google (D-68 a, D-79, D-81) | L534-L560
### `amenity_map_source`: một ví dụ mỗi `map_type` | L561-L578
## 13. Lưu ý | L579-L607

### docs/context/master-data-amentity/policy_design.md (34775 bytes)

# Thiết kế master data policy | L1-L366
## 1. Mô hình | L9-L30
## 2. Phạm vi lấy từ file | L31-L74
## 3. Bảng `policy` | L75-L101
## 4. Quy tắc `policy_code` | L102-L121
## 5. Sample bảng `policy` | L122-L341
### Field theo nhóm: toàn bộ 108 field | L124-L165
### Field có enum: toàn bộ 21 field | L166-L193
### Nhãn `business_sector` | L194-L209
### Nhãn `category_group` | L210-L225
### Nhãn `policy_group` | L226-L265
### Nhãn `group_policy` | L266-L293
### Nhãn `policy` của giá trị enum | L294-L321
### Ví dụ dòng đầy đủ: `f_n_b` và `accommodation` | L322-L341
## 6. Luồng nạp Fabric | L342-L353
## 7. Lưu ý | L354-L366
