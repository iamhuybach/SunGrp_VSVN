Model: `claude-fable-5-2`, effort `medium` (EX-REVIEW, runtime Claude Code; `CLAUDE_EFFORT=medium`). No substitution.

# Review round 1: 20261204-amenity-place-type-design-lock

## 1. Model and reviewer manifest

| Role | Model | Effort | Mode | Result |
|---|---|---|---|---|
| Review Coordinator | `claude-fable-5-2` | `medium` | read-only, wrote this file only | consolidated below |
| `sql-data-reviewer` | `claude-fable-5-2` | `medium` | independent subagent, no history fork, read-only | `FIX_REQUIRED` |

- Required reviewers: `sql-data-reviewer` (invoked). `risk-gate`: `not_required` in task state, not invoked.
- Scope read: `architecture.md`; `decision.md` → `Quyết định hiện hành`, `Còn mở`, `Giả định còn lại`, `Sai lệch so với kiến trúc`, `Xử lý findings`; working-tree diff of `docs/context/master-data-amentity/amenity_design.md` and `policy_design.md`. No file outside this scope was opened.
- The coordinator checked every line quoted for SQL-001 and SQL-002 against the current working-tree text; all quotes match.
- This run replaces the Codex lane, which cannot call `claude-fable-5-2`. `task-state.yaml` was not changed by the review.

## 2. Gate verdict

`FIX_REQUIRED`

Two P1 findings, both text fixes in `amenity_design.md`. No P0. No evidence is missing for this documents-only task. `policy_design.md` has no P0/P1 finding.

## 3. P0/P1 findings

| ID | Sev | file:line | Failure | Fix |
|---|---|---|---|---|
| SQL-001 | P1 | `docs/context/master-data-amentity/amenity_design.md:308` (also `:287`, `:336`, `:344`) | The D-92 fallback reads the sector label by (`business_sector_code`, `lang = 'en'`) "in the two dictionaries", but that pair is not a key of either dictionary (grain is one active map row × `lang`, `:25`, `:231`–`:232`), the label is repeated on every value row (`:115`), and the portal changes one row per update (`:113`), so a sector-label edit leaves two labels for one sector for a while; a literal join then fans out and trips the duplicate-key `QualityGateError` of `slv_poi_entity_non_enrich` (`:311`), or an arbitrary pick changes between reruns. | In §8 and §9, state one deterministic single-valued rule: reduce to one row per (`business_sector_code`, `lang`) with a fixed precedence between the two dictionaries and a fixed tie-break (for example `min(business_sector)`), and add a dictionary-node metric for sectors with more than one distinct label per `lang`. |
| SQL-002 | P1 | `docs/context/master-data-amentity/amenity_design.md:403` (with `:192`, `:194`) | V2 says a failure to keep UTC "only affects growth", but `lower` is `MAX(updated_at)` of L1 minus 10 minutes and is the portal filter `updated_at >= lower`; if L1 holds a shifted time, or `lower` is passed as a zone-less literal, `lower` can sit hours after the true maximum, the Copy reads 0 rows on every run, and later portal edits never reach bronze or L1 until someone runs `p_full_reload = true`. | In §6 steps 1 and 3, require `lower` to be passed as a `timestamptz` literal with an explicit UTC offset; reword V2: losing microseconds affects only the guard and growth, a UTC shift breaks the watermark filter and must pass before the first incremental run, with pass criterion `MAX(updated_at)` from the endpoint equal to the portal `max(updated_at)` in UTC. |

Notes for disposition:

- SQL-001: the label inconsistency is a scenario derived from D-46 and from `:605` (the `en` label "Accomodation" is left for the portal to fix), not observed data. A dedupe rule is needed even when labels agree, because the lookup returns one row per map row.
- SQL-002: `architecture.md` §17 V2 has the same "only growth is affected" wording, so the design file follows the architecture here. Whether Copy or the SQL endpoint shifts the zone is unknown and stays deferred to V2 in the implementation task; the finding is the wrong stated consequence and the unspecified literal format. If Main fixes the design file, the difference from `architecture.md` §17 belongs under `decision.md` → `Sai lệch so với kiến trúc`.

Checked and consistent (no finding): totals in `amenity_design.md` §2, §4, §12, §13 and `policy_design.md` §2, §5 against `architecture.md` §5 (336 / 1,008; 812 = 254 + 300 + 216 + 42; 1,134; 1,302; policy 168 / 504); `amenity_hash` and `policy_hash` inputs are NOT NULL and match D-03, D-72; dictionary key matches D-91; downstream key matches D-70 and I7; join on (`enum_group_code`, `enum_code`) everywhere (I4); latest-version order (`updated_at`, `_loaded_at`, `_pipeline_run_id`) is deterministic; gold does not read gold; prefixes `brz_pm_`, `slv_pm_`, `slv_ref_` are consistent.

## 4. P2/P3

P2: 5. P3: 2. Not written up.

## 5. Probe

None.
