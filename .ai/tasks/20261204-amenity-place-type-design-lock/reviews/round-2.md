Model: `claude-fable-5-2`, effort `medium` (EX-REVIEW, runtime Claude Code). No substitution.

# Review round 2: 20261204-amenity-place-type-design-lock

## 1. Model and reviewer manifest

| Role | Model | Effort | Mode | Result |
|---|---|---|---|---|
| Review Coordinator | `claude-fable-5-2` | `medium` | read-only, wrote this file only | consolidated below |
| `sql-data-reviewer` | `claude-fable-5-2` | `medium` | independent subagent, no history fork, read-only | `PASS` |

- Required reviewers: `sql-data-reviewer` (invoked). `risk-gate`: `not_required` in task state, not invoked.
- The handoff names `gpt-5.6-sol`; this run uses `claude-fable-5-2` under the user-approved exception EX-REVIEW in `task-state.yaml`. The effort value is the one requested for the session and for the subagent; the coordinator cannot read it back from the runtime.
- Scope read: `handoffs/review-round-2.md` (round-1 carry-over); `architecture.md` → `Main brief` and the lines for I12, I13, §6.1, §17 V2; `decision.md` → `Còn mở`, `Giả định còn lại`, `Sai lệch so với kiến trúc`, `Xử lý findings`, D-96, D-97; the current text of `docs/context/master-data-amentity/amenity_design.md`. `model-design.md` was not read by either reviewer.
- The specialist received only the two round-1 findings, their dispositions, and the changed file. The coordinator checked every line the specialist cites against the working-tree text; all match.
- `task-state.yaml` was not changed by the review. No file other than this one was written.

## 2. Gate verdict

`PASS`

SQL-001 and SQL-002 are resolved. No new P0 or P1 finding. No evidence is missing for this documents-only task.

## 3. P0/P1 findings

| ID | Sev | file:line | Failure | Fix |
|---|---|---|---|---|
| (none open) | | | | |

Round-1 findings re-checked against their dispositions:

| ID | Sev | Disposition | Round-2 status | Evidence (`docs/context/master-data-amentity/amenity_design.md`) |
|---|---|---|---|---|
| SQL-001 | P1 | `fixed` (D-96, D-97) | Resolved | `:317`: sector label = `min(business_sector)` per (`business_sector_code`, `lang`) over all live rows of `slv_ref_dictionary_amenities`, both `is_category` values, one row per pair, aggregated before the join to POIs, binary string order. `:393`, `:288`, `:384`: metric `sector_label_conflicts` defined, computed in step 7, and listed as a partial-failure case. `:355`, `:346`, `:367`: the consumer reads one dictionary input and builds the reduction from it. No read joins on the pair without aggregation. |
| SQL-002 | P1 | `fixed` | Resolved | `:192`: `lower` is a `timestamptz` literal with microseconds and an explicit UTC offset for steps 2 and 3; a zone-less literal is excluded. `:194`: `Copy_BRZ` uses that literal. `:416`: V2 separates microsecond loss (guard and bronze growth) from a UTC shift (Copy reads 0 rows until `p_full_reload = true`), must pass before the first incremental run, and has the pass criterion. `architecture.md` I13, §6.1 and §17 V2 carry the same text, and the SQL-002 entry is no longer under `Sai lệch so với kiến trúc`. |

Regression review of the merge (no finding):

- Grain and key: `:231`, `:233` keep the D-66 key × `lang`. `is_category` depends only on the key column `enum_group_code`, so the merge cannot create a key collision.
- Consumer filters: the four lookup branches (`:307`–`:310`), the partner path (`:314`), the other-language lookup (`:318`), the consumer rows (`:355`, `:356`, `:360`), lineage (`:367`) and cutover step 4 (`:405`) each state an `is_category` filter. The only read across both values is the aggregated sector label.
- Codes shared by two groups (`f_n_b-buffet`, `f_n_b-fine_dining`): the build join and downstream keys use (`enum_group_code`, `enum_code`) (`:180`, `:285`, `:327`), and the place type and amenity reads are disjoint by `is_category`, so the label lookup at `:318` returns one label.
- Quarantine scope: `:287`, `:381`–`:383` match the Main brief invariant.
- Single node: one MERGE, `is_category` in `row_hash`, soft delete, completeness gate (`:219`, `:283`, `:289`, `:420`). Four edges and the order at `:293`–`:299`.
- Totals: `:601` gives 378 (78 + 300) + 434 (176 + 216 + 42) = 812 map rows, × 3 = 2,436 = 1,134 + 1,302; this agrees with §2 (142 − 64 = 78, 254 − 78 = 176) and §4 (812).
- Main brief checks run by the coordinator: no match for the rejected two-table names and phrases; `is_category = true` on 20 lines and `is_category = false` on 9 lines, two rows of each in the §8 table; `+00:00` present in §6 step 1; the excluded-term check on both design files has no match; `business_category_gg.json` has 300 `gg_type` rows; `vv.py validate` PASS. B1–B20 done-when conditions are met.
- The deferred item of B20 (`:615`) is written as not locked; no reviewer raised it as blocking.

Not verified: that all 216 google amenity `gg_type` rows target groups outside the D-35 set. This rests on the §13 arithmetic and the §12 example, because `model-design.md` → Google amenity crosswalk was outside the review scope. The seed check at `:599` and the row total at `:601` catch a deviation in the implementation task.

## 4. P2/P3

P2: 2. P3: 1. Not written up.

## 5. Probe

None required.
