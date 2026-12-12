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
