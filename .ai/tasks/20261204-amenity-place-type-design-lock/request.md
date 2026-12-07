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
