# Request

## User outcome

An operator can add or change amenity and place-type master data without editing `ref_dictionary_amenities` or `ref_dictionary_place_type` by hand in Fabric. Master data lives in the Web Portal PostgreSQL database. The portal administration UI is out of scope. This task owns the data model, the path that carries that data into Fabric, and how current Fabric flows keep running after the two dictionary tables change or are replaced.

## Scope

### In scope

- PostgreSQL model for master data on the Web Portal database.
- Fabric landing and transform after portal data arrives.
- A source-to-master map for place type and for amenity raw. The name `amenity_raw` may change when the new name matches the grain and the role. Sources that must remain mappable: partner, google, and any other source that actually participates.
- Change or replacement of `ref_dictionary_amenities` and `ref_dictionary_place_type`, and every affected consumer.
- Silver, gold, seeds, setup notebooks, and serving only as far as current flows must stay correct.

### Out of scope

- Web Portal UI and portal application behavior.
- Source edits during analysis, proposal, model design, and architecture: notebooks, DDL, pipeline JSON, SQL, and schemas.
- Changing the agent system so review `run-gate` runs Claude. `run_review` calls Codex. At the review phase, stop if `run-gate` cannot run `claude-fable-5-2` effort `medium` on the recorded runtime. Do not fall back to `gpt-5.6-sol` and do not edit `scripts/` to bypass that.

## Acceptance criteria

- `problem-analysis.md` states the problem, the cited current state, the gaps, the affected objects, and the open questions.
- `proposal.md` selects one direction, states why the user's draft direction is kept or replaced, and states how flows that use the two dictionary tables are handled.
- `model-design.md` has entities, grain, keys, columns, and lineage from portal PostgreSQL to Fabric tables and to consumers.
- `architecture.md` has a Main brief the implement phase can follow: invariants, state owners, order, idempotency, retry, partial failure, observability, rollback, and required evidence.
- Decisions that are closed sit in `decision.md` → `Quyết định hiện hành`. A decision the user has not accepted stays pending and is not written as closed.
- Implementation starts only after the user accepts the proposal in `decision.md`, and is done by Claude Code `claude-opus-5-5` effort `high` under `EX-MAIN`. This Grok session does not edit source.

## Constraints

- Challenge the user's draft in full. The draft is not accepted.
- Draft files, spelling of the directory `amentity` kept as-is:
  - `docs/context/master-data-amentity/amenity_design.md`
  - `docs/context/master-data-amentity/policy_design.md`
  - `docs/context/master-data-amentity/amentity/*.json`
- The user leans toward: master tables designed and created on Web Portal PostgreSQL; Fabric integration by Copy Data Activity; landed data processed and used to replace `ref_dictionary_amenities` and `ref_dictionary_place_type`, which may be altered to fit the new model.
- `policy_design.md` mixes non-master concepts, including `data_type`, `item_type`, and keys such as `operating_hours` and `holiday_exceptions`. The policy portion may be redesigned. Keep a concept only when it is master data an operator must administer on the portal.
- The user is undecided between many tables and fewer tables. The proposal must choose one option and justify it by grain, keys, data lifecycle, and the cost of adding a master value.
- Apply `AGENTS.md` §7: bronze, silver, and gold lakehouses; gold does not read gold; `poi_id`; prefixes `slv_pn_`, `slv_3p_`, `gld_`; `NB_SETUP_INITIAL_DDL` and `NB_CREATE_DDL`.
- Do not guess data properties. If runtime evidence is missing, the lane verdict is `EVIDENCE_REQUIRED`, the smallest probe goes under `evidence/probes/`, and the task stops. If several options stay equally material, the verdict is `USER_DECISION` and the task stops for the user to choose.
- Do not copy context files into the task. Read large files with `python scripts/vv.py toc` and `python scripts/vv.py show`.
- Approved model overrides are only in `exceptions`. `models.*.expected` and `models.*.effort` stay at system defaults.

## Classification rationale

- Complexity: `high`. The change replaces reference grain across Portal PostgreSQL and Fabric bronze, silver, and gold, with an open split-versus-merge choice and a policy boundary that is not settled.
- Risk: `high`. Replacing the two dictionaries can break current silver and gold flows. Rollback is required. There is no accepted path to irreversible production loss in this planning phase, so the level is not `critical`.
- Architecture: required. Grain, keys, state ownership, and the portal-to-Fabric commit order change, and more than one implementation is viable.
- Evidence: not required at classification. The draft, the JSON summaries, and the repository consumers are the inspection set. A lane sets `EVIDENCE_REQUIRED` if a data property is not in those files.
- Runtime proof: required before merge. Copy and dictionary replacement cannot be accepted from repository inspection alone. No Fabric DEV step runs in this planning session.
- Reviewer routing: `state-correctness-reviewer`, `sql-data-reviewer`, `spark-runtime-reviewer`, `fabric-pipeline-reviewer`, `api-contract-reviewer`. Risk gate is required because risk is `high`. `app-security-reviewer` and `jpa-performance-reviewer` stay off the plan because portal UI and serving-API code are out of scope unless a later accepted design names them.
