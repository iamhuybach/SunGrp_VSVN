# Architect handoff: 20261211-legacy-gold-init-reconcile

You are the VSVN Architect. Follow `AGENTS.md` and `CLAUDE.md`.

You own architecture on Claude Code `claude-opus-5-5`, effort `high`. You do not own model design. Inputs when they exist: `requirements-analysis.md` (business analysis), `problem-analysis.md` (problem analysis), `proposal.md` (solution proposal), and `model-design.md` (model design: entities, grain, keys, columns, lineage; written by `run-author --kind model` at effort `medium`). They never replace this design, and this design never writes or extends model design: cite `model-design.md` headings for grain and keys. If the task changes a table, column, grain, or key and `model-design.md` is missing, or if it conflicts with the ledger or cannot satisfy an invariant, return `RESULT: EVIDENCE_REQUIRED`, state the gap or conflict, and name `python scripts/vv.py run-author 20261211-legacy-gold-init-reconcile --kind model` as the blocking step.

The generated context pack at the end of this prompt already holds the task state, the request, the `decision.md` ledger, and the task file list; do not re-read them. Open the whole `decision.md` only for a decision the ledger points to. Then read the evidence and the source and context files the design needs. For files over 20 KB, use the generated table of contents: read a Markdown line range, or `Grep` a notebook function name or cell id with context, instead of reading the whole file. Do not read `.ai/tasks/*/evidence/context/` copies, `notebooks_lgc/`, or other tasks unless the request names them.

Produce only `.ai/tasks/20261211-legacy-gold-init-reconcile/architecture.md`. In an interactive handoff, write that file directly. When an automated contract requests structured output, do not edit the repository; return the content through that contract.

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

# Context 20261211-legacy-gold-init-reconcile | phase=triage

## STATE

id: 20261211-legacy-gold-init-reconcile
title: Legacy gold -> gld_init / gld reconcile and D-13 legacy runtime (steps 7-8)
status/owner: waiting_architecture/architect
complexity/risk: high/high
required: architecture_required=True, evidence_required=True, runtime_required=True
signals: idempotency, cross_state_impact, data_evidence_required, runtime_proof_required, stateful_logic, design_tradeoffs
gates: evidence=pass, architecture=pending, local_verification=pending, specialist_review=pending, risk_gate=pending, runtime=pending
rounds: verification=0, review=0, architecture=0, runtime_failure=0
reviewers: state-correctness-reviewer, spark-runtime-reviewer, sql-data-reviewer
open findings: none
exceptions: EX-MAIN main claude-opus-5-5 medium 2026-12-11, EX-ARCH architect claude-fable-5-2 medium 2026-12-11, EX-REVIEW review claude-fable-5-2 medium 2026-12-11
scope.files:
- notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb
- tests/test_legacy_gold_poi_init_contract.py
- tests/test_gld_init_legacy_poi_sandbox_contract.py
- docs/context/mapping_legacy_gold_to_gld_srv.md
- docs/context/mapping_gld_srv_poi_info.md
- docs/context/mapping_gld_srv_poi_multi_lang.md
- docs/context/mapping_gld_srv_poi_amenity.md

## VALIDATION

PASS

## RESUME

# Resume

## Status
`waiting_evidence`. Main = EX-MAIN (`claude-opus-5-5`, medium). Architect = EX-ARCH (`claude-fable-5-2`, medium, run-gate supported). Review = EX-REVIEW (`claude-fable-5-2`) NOT supported by `run-gate` (Codex-only runner): stop at the review gate and report. Architecture required (D-04).

## Done
- Task, request A + B + C (D-04 = R1) + D (D-05 = R2); classification D-02.
- p09a-p09e (D-03) and p10 (PLAN stage timing, now with `session_to_probe_s`) handed to the user; RUN baseline from Fabric Monitor hub (`evidence/plan.md`).
- D-04 answers (a) any-language false, (b) legacy and node, (d) reactivate only when a new source reports active (signal undefined).
- EX-ARCH, EX-REVIEW recorded and runner checked (2026-12-11).

## Next action
- p09, p10 received; U1-U6, R1 (a)-(d) decided (decision.md D-04, D-06, history 2026-12-12).
- Waiting for the user: realistic R2 target (proposed RUN `gld_init` <= 6 min, `gld` <= 15 min, session start excluded).
- Then set the evidence gate, write `handoffs/author-input.md`, `run-author --kind analysis`, architecture gate (EX-ARCH).
- Compare PLAN summaries after optimization with `evidence/results/p10_plan_summary_before.json` (same pins). R1, U1, U6 change values by design: prove the optimization separately from them.
- Before RUN 7.2: explain `media.soft_delete_n` 226.

## Read next
- `decision.md` EX-*, D-04, D-05; `evidence/plan.md`.
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` `lgpmain` info stage L339-565 (`_inactive` computed L361, `is_active` constant L369), media L738, `write_insert_only` L96.
- `notebooks/NB_GLD_SRV_POI_INFO.ipynb` `is_active` constant (D-1).

## Waiting on
- User: R2 target; forwarding `handoffs/d13-node-request.md` to the D-13 session.

## REQUEST

# Request

## User outcome

Legacy gold data (old tables `poi_master`, `poi_enrichment_display`, `poi_detail`, `poi_review`, `poi_rating`, `ai_enriched_poi`) is migrated into `gld_init_srv_poi_*` and the `LEGACY_INIT` rows of `gld_srv_poi_*` with the D-13 label/code contract. Every difference between old and new tables is explained as by-design (cited decision), fixed as a defect, or decided by the user. The D-13 task receives the legacy results it needs for its stop S2.

Source: user chat 2026-12-11; handoff `.ai/tasks/20261210-amenity-consumer-cutover/handoff-legacy-init.md` §1, §6, §7.

## Scope

### In scope

- B (first): reconcile old vs new tables with probes p09a-p09e (copied into `evidence/probes/`) on Fabric DEV `sgr_visitvn_dev`, pins of PLAN 7.1. Classify each gap: `by_design` (cite D-xx), `defect`, or `user_decision`.
- B: fix defects, if any, in `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`, its tests (`tests/test_legacy_gold_poi_init_contract.py`, `tests/test_gld_init_legacy_poi_sandbox_contract.py`) and mapping docs (`docs/context/mapping_legacy_gold_to_gld_srv.md`, `mapping_gld_srv_poi_info.md`, `mapping_gld_srv_poi_multi_lang.md`, `mapping_gld_srv_poi_amenity.md`), through the full workflow.
- A: D-13 runtime runbook (`.ai/tasks/20261211-d13-label-code-contract/runtime-runbook.md`) step 7.1 RUN, 7.2 PLAN/RUN, 7.3 rerun, and the legacy part of step 8 (R-D13-4 (c), R-D13-5 `gld_init_srv_poi_amenity`, R-D13-7 item 3), transferred by D-13 decision D-24. Record `DESCRIBE HISTORY` version of every target before each RUN.
- A: a result note for the D-13 session (S2 input).
- C (user 2026-12-11, D-04): POIs inactive in legacy gold must be `is_active = false` in `gld_init_srv_poi_info` and in `LEGACY_INIT` rows of `gld_srv_poi_info`, and stay `false` after later updates. Rule details pending user answers; the node part (`NB_GLD_SRV_POI_INFO`, owned by task D-13) needs a scope agreement in the D-13 session.
- D (user 2026-12-11, D-05): performance of `NB_SETUP_LEGACY_GOLD_POI` without changing its logic. Target set after stage timings are measured.

### Out of scope

- `services/data-serving-service` (T3).
- D-13 steps R-D13-3..6 for node rows, S2 itself, Phase B, schedules, S4 (stay in D-13).
- Cutover steps (S6 `amdictdroppy`, closeout).
- Editing files of the D-13 or cutover tasks.
- Production (`sgr_visitvn_prd_batch` as target).

## Acceptance criteria

- p09a-p09e results saved under `evidence/results/` (counts only); every gap has a disposition in `decision.md`.
- D-04 rule implemented and tested; legacy-inactive POIs are `false` after RUN 7.1/7.2 and after a node run.
- D-05: stage timings measured before and after; summaries of PLAN/RUN unchanged for the same pins.
- Each `defect` is fixed with a test; `python scripts/vv.py verify` passes; review gates pass with no open P0/P1.
- RUN 7.1, RUN 7.2 and rerun 7.3 SUCCESS; 7.3 all stages `NOT_COMMITTED`; every `dup_key_n` = 0; checks of handoff §7 item 4 reviewed at PLAN and RUN.
- Pre-RUN versions recorded for every target table (rollback points).
- Result note for D-13 S2 written in this task.

## Constraints

- `AGENTS.md`; user exceptions EX-MAIN (Main = `claude-opus-5-5`, effort `medium`, Claude Code), EX-ARCH and EX-REVIEW (`claude-fable-5-2`, effort `medium`, through `run-gate`). If the runner or the model cannot run a lane, stop the gate and report; never substitute a model.
- R1 (= C) and R2 (= D): any change outside `NB_SETUP_LEGACY_GOLD_POI` (gold node, DDL, PostgreSQL) stops for the user (D-13 scope).
- R2: the logic stays the same. Results, guards, pins, idempotency, soft delete and commit order must not change. All existing tests pass, and a PLAN summary run before and after optimization with the same pins gives identical counts.
- Agents never run Fabric; the user runs probes and notebooks. Schedules and Copy Job stay paused (cutover D-08, D-14).
- Evidence: counts only, samples viewed in Fabric only; no personal data, no lists of POI names or ids in the repo.
- No push; commit only when the user asks in the current turn.
- Vietnamese prose in `decision.md`, `runtime-runbook.md`, `problem-analysis.md`, `proposal.md` and with the user.

## Classification rationale

- Complexity: `high` signals `idempotency`, `cross_state_impact`, `data_evidence_required`, `runtime_proof_required`. The notebook writes six gold tables with soft delete, map hard delete and a ctrl lock (`p_scope=gld`).
- Risk: `high`. Wrong mapping changes serving data of ~37k LEGACY_INIT POIs; runtime-only proof.
- Architecture: likely required after D-04 (state ownership of `is_active` across legacy and node writers). Not set until the rule is settled.
- Architecture (earlier): not required at triage. The fix scope is unknown until p09. Re-classify after evidence: required if a fix changes a key, grain, soft-delete or lock behavior, source priority (D-12), or has material trade-offs.
- Evidence: required. Correctness of the mapping depends on legacy data (p09a-p09e).
- Runtime proof: required (D-13 runbook steps 7-8).
- Reviewer routing (if code changes): `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`, plus `risk-gate` (risk high).


## DECISIONS

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. `models.main.actual` = `claude-opus-5-5`. Ghi ở `task-state.yaml` `exceptions`. | Người dùng duyệt, chat 2026-12-11 | 2026-12-11 |
| EX-ARCH | Ngoại lệ model lane Architect | Architect chạy `claude-fable-5-2`, effort `medium`, thay `claude-opus-5-5` high, qua `python scripts/vv.py run-gate`. Kiểm tra 2026-12-11: `agent_runner.resolve_lane` nhận exception (`HONOR_EXCEPTIONS = True`); `run_architecture` gọi `claude -p --model <lane> --effort <lane>`; `external-doctor` PASS (Claude Code 2.1.345); gọi thử `claude -p --model claude-fable-5-2 --effort medium` trả `modelUsage` = `claude-fable-5-2`. `models.architect.actual` ghi khi gate chạy. Nếu lúc chạy gate model không dùng được: dừng gate, báo người dùng, không đổi model. | Người dùng duyệt, chat 2026-12-11 | 2026-12-11 |
| EX-REVIEW | Ngoại lệ model lane Review | Review Coordinator và specialist chạy `claude-fable-5-2`, effort `medium`, chỉ đọc, kết quả gộp dưới `reviews/`, yêu cầu chạy qua `run-gate`. Kiểm tra 2026-12-11: runner **không hỗ trợ**: `agent_runner.run_review` luôn gọi Codex CLI (`discover_executable("codex")`, `codex exec --model <lane>`), Codex không chạy được model Claude. Task cutover đã chạy EX-REVIEW thủ công trong Claude Code theo contract `run_review`, không qua `run-gate`. Theo yêu cầu người dùng: tới gate review thì dừng và báo; không tự đổi model, không sửa cấu hình agent-system khi chưa được yêu cầu. | Người dùng duyệt, chat 2026-12-11 | 2026-12-11 |
| D-01 | Phạm vi | A + B của handoff `.ai/tasks/20261210-amenity-consumer-cutover/handoff-legacy-init.md`: B trước (đối chiếu p09a–p09e, sửa lỗi `NB_SETUP_LEGACY_GOLD_POI`, test, docs mapping), rồi A (runbook D-13 bước 7.1 RUN, 7.2 PLAN/RUN, 7.3 và phần legacy bước 8). Nhận chuyển giao theo D-24 của task `20261211-d13-label-code-contract`. Không sửa `services/data-serving-service`, không sửa file của task D-13 và task cutover. | `request.md` Scope; D-13 `decision.md` D-24 | 2026-12-11 |
| D-02 | Phân loại | complexity `high`, risk `high`; signal `idempotency`, `cross_state_impact`, `data_evidence_required`, `runtime_proof_required`. Cần evidence (p09) và runtime. Architecture chưa cần ở triage; phân loại lại sau evidence (cần nếu bản sửa đổi khoá, grain, xoá mềm, khoá ctrl, ưu tiên nguồn D-12, hoặc có nhiều phương án đáng kể). Reviewer: state-correctness, spark-runtime, sql-data, cộng `risk-gate`. | `request.md` Classification rationale; `WORKFLOW.md` §5, §7 | 2026-12-11 |
| D-03 | Probe | Chép p09a–p09e từ `evidence/probes/` của task cutover sang `evidence/probes/` của task này (nguyên văn), để sửa lỗi runtime của probe (nếu có) mà không chạm file task cutover. Pin = PLAN 7.1 (dev `poi_master` 1598, `poi_enrichment_display` 837, `poi_detail` 799, `poi_review` 145, `poi_rating` 134, `ai_enriched_poi` 2709; từ điển 1). | `evidence/plan.md` | 2026-12-11 |
| D-04 | `is_active` của POI cũ đang inactive | Người dùng chốt: (1) POI mới = `false` khi **bất kỳ** dòng ngôn ngữ cũ (vi/en/ko) nào có `is_active = false` (cách đếm `old_inactive_n`, 3768 ở PLAN 7.1). (2) Giữ `false` ở **cả** notebook legacy (`gld_init_srv_poi_info`, dòng `LEGACY_INIT` của `gld_srv_poi_info`) **lẫn** node `NB_GLD_SRV_POI_INFO` khi node ghi đè cùng `poi_id`; trạng thái inactive phải bền, không mất khi node đặt `load_origin` NULL. (3) Chỉ bật lại `true` khi nguồn mới báo active. Hiện tại: legacy và node ghi hằng `true` (node D-1, `mapping_gld_srv_poi_info.md`); nguồn mới chưa có cột cờ active (node không đọc `status`), nên tín hiệu "nguồn báo active" chưa định nghĩa: cần người dùng chọn tín hiệu và probe. Hệ quả: đổi chủ trạng thái `is_active` giữa hai writer, nên cần Architect; `NB_GLD_SRV_POI_INFO` thuộc scope task D-13, cần người dùng duyệt chuyển/phối hợp trong phiên D-13. | Người dùng, chat 2026-12-11 | 2026-12-11 |
| D-05 | Hiệu năng `NB_SETUP_LEGACY_GOLD_POI` | Yêu cầu người dùng: chạy xong trong 10 giây, không đổi logic; người dùng yêu cầu Main đề xuất cách tối ưu. Main: 10 giây không khả thi trên F16 (khởi động session, đọc tới 12 bản pin trên 2 workspace, tới 7 commit Delta MERGE). Đề xuất: đo thời gian từng stage trước; rồi (a) persist DataFrame nguồn của mỗi stage một lần, (b) gom các `count()` của summary thành một aggregate mỗi stage (83 `count()` hiện chạy lại toàn bộ lineage, gồm UDF Python), (c) giảm `spark.sql.shuffle.partitions` cho dữ liệu cỡ trăm nghìn dòng, (d) thay UDF Python bằng hàm native hoặc pandas UDF khi giữ được đúng kết quả. Tiêu chí: summary PLAN/RUN giống hệt với cùng pin. Mục tiêu số chốt sau khi đo. Người dùng duyệt kế hoạch ("Duyệt kế hoạch"). Bước 1 làm bằng probe `p10_legacy_stage_timing.py` (bản copy tạm, chỉ PLAN), không sửa notebook trước Architect; bước 2-4 vào `architecture.md` cùng D-04. | Người dùng, chat 2026-12-11 | 2026-12-11 |

| D-06 | Đối chiếu p09a–p09e (pin PLAN 7.1, gld_init = version `p09_pre_versions`) | Khớp khoá tuyệt đối: info 26799, multi_lang 70332, review 358565, media 139646, amenity 94002 (`old_only` = `new_only` = 0); mọi cột so được `same`/`both_null` trừ các mục dưới. **by_design**: gộp lang về `vi_key` (handoff §4; mapping legacy §1); cross-lang poi_name 16256 / is_bookable 4661 / subcategory_tags 47 lấy dòng vi; 2 POI không dòng vi -> tên, địa chỉ, media, amenity rỗng (mapping legacy §1 dòng 2, §4, §5); `destination_id` 3 lệch chuỗi do chuẩn hoá `to_json(from_json())` (mapping dòng 7; PLAN p10 `destination_changed_n` = 0 nên không phải do `keep_cols`; suy luận, chưa xem từng dòng); rating/review chỉ google (mapping dòng 29-31); `business_category` MATCHED 19256 / FALLBACK 7542 / NULL 1 (D-13 D-07, D-11); 988 multi_lang mồ côi bị bỏ (handoff §4; 984 có ở prd `poi_master`, scope `gld` sẽ có cha); review `picked_n` cho 2894 POI nhiều `poi_rating` (D-09 task 20261203); amenity `JSON_NO_VALUES` 13296, `SECTOR_BLANK` 1; nhãn multi_lang và `category_group*` còn NULL tới RUN 7.1 (D-13). **defect**: `is_active` 3768 (R1, D-04); docs `mapping_legacy_gold_to_gld_srv.md` dòng 24 `is_recommended` (code = partner, theo `mapping_gld_srv_poi_info.md`) và §4 tên/điều kiện từ điển cũ (`ref_dictionary_amenities`, `is_active`; code = `slv_ref_dictionary_amenities`, `deleted_at`, `is_category`). **user_decision** (chờ trả lời): U1 media chỉ ở dòng en/ko 811 khoá / 144 POI; U2 `review_summary` 2911 và story/tips 39 không có dòng multi_lang; U3 độ phủ từ điển amenity (1927 POI không khớp, 10515 khớp một phần, 326 giá trị / 35685 lần); U4 amenity chỉ ở dòng en/ko 16 giá trị / 5 POI; U5 2 POI không dòng vi; U6 `is_recommended` 9 lệch. Người dùng chốt 2026-12-12: U1 (b) gộp media mọi lang, cover ưu tiên dòng vi (sửa trong notebook); U3 (b) bổ sung từ điển ở task khác (ngoài task này; PLAN lại theo pin từ điển mới nếu có trước RUN 7.1); U4 (a) giữ; U5 (a) NULL. U2 (a), chốt lại 2026-12-12: mỗi dòng (`poi_id`, `lang`) chỉ lấy `review_summary` của đúng (`poi_id` cũ, `lang`) đó; không có thì NULL; không lấy chéo lang, không tạo dòng mới = hành vi hiện tại, không sửa code; 2911 summary + 39 story/tips không có dòng display bị bỏ. U6 (chốt 2026-12-12): legacy `is_recommended` = cờ cũ của dòng `vi_key`; cờ cũ NULL -> quy tắc partner (`lower(trim(source_name)) = 'partner'`); chỉ `false` là bền (node không được đổi `false` thành `true`; `true` được đổi); đổi chỉ khi có sự kiện/field khác (tín hiệu chưa định nghĩa). Phần node (`NB_GLD_SRV_POI_INFO`, có thể DDL cờ đánh dấu) cùng phần node của R1 (D-04 (2)) gom thành một yêu cầu cho phiên D-13 (`handoffs/d13-node-request.md`); task này chỉ sửa notebook legacy. | `evidence/results/p09*.json`; người dùng, chat 2026-12-12 | 2026-12-12 |
| D-07 | Mục tiêu hiệu năng (thay mục tiêu 10 giây của D-05) | RUN `gld_init` tối đa 6 phút, `gld` tối đa 15 phút, không tính khởi động Spark session. Giữ nguyên kết quả, guard, pin, idempotency, xoá mềm, thứ tự commit. Đo sau tối ưu so với `p10_stage_timing.json`; count so với `p10_plan_summary_before.json` cùng pin (R1, U1, U6 đổi kết quả có chủ đích, kiểm riêng). | Người dùng, chat 2026-12-12 ("Chốt mục tiêu này") | 2026-12-12 |
| D-08 | Quy tắc cover khi gộp media (U1), chi tiết do Main đặt | Mỗi POI giữ cover của dòng vi; media chỉ có ở en/ko là gallery (`is_cover = false`). POI không có cover ở dòng vi: lấy cover theo thứ tự en, ko. Áp dụng cả 2 POI không có dòng vi. Dòng legacy thua `vi_key` vẫn bị loại. `info.cover_id` không đổi. Architect được phản biện. | Cụ thể hoá U1 (D-06) | 2026-12-12 |
| D-09 | Điểm mở cho Architect | (a) R1 (d) cho bật tay, nhưng chạy lại legacy sẽ đưa dòng `LEGACY_INIT` về `false` khi nguồn cũ vẫn `false` (`problem-analysis.md` câu 2): Architect nêu phương án, người dùng quyết nếu đổi hành vi. (b) Persist/cache không được đổi trạng thái mà các bước sau MERGE info đọc từ `INFO_FQ` (câu 14). (c) Media prd: khoá lệch `blob_url` giữa các lang chưa đo (câu 6); guard phải dừng trước mọi ghi. (d) Thời gian từng stage và từng MERGE của RUN phải có trong summary để kiểm D-07 (câu 9). Phần node (câu 1) thuộc D-13. | `problem-analysis.md` | 2026-12-12 |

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
- decision.md | 17245 bytes
- evidence/plan.md | 3831 bytes
- evidence/probes/__pycache__/p09b_diff_multi_lang.cpython-312.pyc | 14078 bytes
- evidence/probes/__pycache__/p10_legacy_stage_timing.cpython-312.pyc | 7395 bytes
- evidence/probes/p09a_diff_info.py | 10799 bytes
- evidence/probes/p09b_diff_multi_lang.py | 9030 bytes
- evidence/probes/p09c_diff_review.py | 5582 bytes
- evidence/probes/p09d_diff_media.py | 5342 bytes
- evidence/probes/p09e_diff_amenity.py | 10151 bytes
- evidence/probes/p10_legacy_stage_timing.py | 6044 bytes
- evidence/probes/README.md | 1632 bytes
- evidence/results/p09_pre_versions.json | 732 bytes
- evidence/results/p09a_diff_info.json | 2398 bytes
- evidence/results/p09b_diff_multi_lang.json | 1030 bytes
- evidence/results/p09c_diff_review.json | 683 bytes
- evidence/results/p09d_diff_media.json | 414 bytes
- evidence/results/p09e_diff_amenity.json | 4567 bytes
- evidence/results/p10_plan_summary_before.json | 8242 bytes
- evidence/results/p10_run_history.json | 367 bytes
- evidence/results/p10_stage_timing.json | 11229 bytes
- handoffs/author-input.md | 3134 bytes
- handoffs/d13-node-request.md | 2588 bytes
- problem-analysis.md | 16890 bytes
- request.md | 5254 bytes
- resume.md | 1770 bytes
- reviews/README.md | 157 bytes | placeholder
- runtime-runbook.md | 456 bytes | placeholder
- task-state.yaml | 2733 bytes

## NEXT

python scripts/vv.py run-gate 20261211-legacy-gold-init-reconcile

## Large scope files

Read these narrowly: `Read` with `offset`/`limit` for a Markdown line range; `Grep` with context for a notebook function name or cell id.

### notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb (94759 bytes)

[0] markdown id=lgpmd json=unknown lines=9 | NB_SETUP_LEGACY_GOLD_POI | defs: none
[1] code id=lgpparams json=unknown lines=4 | p_mode = "PLAN" | defs: none
[2] code id=lgplib json=unknown lines=1 | %run NB_LIB_TRANSFORM_SLV_GLD | defs: none
[3] code id=lgpconst json=unknown lines=38 | import re | defs: ddl_hint
[4] code id=lgphours json=unknown lines=99 | import json | defs: _int, _open, _closed, _all_day, _dump, google_hours, partner_hours, operating_hours
[5] code id=lgppure json=unknown lines=200 | ORIGIN = "LEGACY_INIT" | defs: legacy_source_name, new_poi_id, insert_only_sql, legacy_upsert_sql, map_sync_sql, legacy_hours, amenity_enum_values, add, walk, destination_ids_shape, label_relations, _rel_join, with_labels
[6] code id=lgpmain json=unknown lines=855 | import inspect | defs: _workspace_name, _history_version, _src, old, stale_count, present_counts, to_target, _metrics, _commit_lookup, write_insert_only, _j

### docs/context/mapping_gld_srv_poi_info.md (24665 bytes)

# Mapping GLD Service POI | L3-L357
## 1. Table: `gld_srv_poi_info` | L5-L357
### 1.1. Xử lý | L9-L37
### 1.6 Grain và địa chỉ đã chốt — 20261116-enr-lang-destination-from-bronze | L38-L47
### 1.2. Field Mapping | L48-L92
### 1.3. Operating Hours Transform | L93-L141
### 1.4. Operating Hours Examples | L142-L331
#### Case 1 | L144-L268
#### Case 2 | L269-L331
### 1.5. Operating Hours Transform — partner | L332-L357
