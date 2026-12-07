# Resume

## Status

`implementing`, owner `main`. Phase `architecture` complete on 2026-12-08; `gates.evidence = pass`, `gates.architecture = pass`; `python scripts/vv.py validate 20261204-amenity-place-type-design-lock` = PASS. Main session: Claude Code `claude-opus-5-5` effort `medium` (EX-MAIN).

## Done this phase

- `run-gate` ran on `MODEL OVERRIDE EX-ARCH: claude-fable-5-2 medium` (465 s): `architecture.md` RESULT PASS (307 lines; Main brief with edit list A1–A14, P1–P7, J1; §18 Q1–Q6). Runner set status `implementing`.
- User answered Q1–Q6 (all recommendations; Q5 with `business_category_code` = `other`, not NULL). `decision.md` → `Quyết định hiện hành`: D-88 to D-93 added; D-87 edited in place (unmatched POI gets the D-92 fallback). Deviation from architecture recorded (Q5). No open point.

## Key facts for the next phase

- D-88 idle-skip guard; D-89 `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`, 30 min + manual trigger; D-90 `pm` = portal master (convention update is implementation-task work); D-91 dictionary key = D-66 key × `lang`, `slv_ref_dictionary_place_type` gets `category_group_code`, rerun `run-author --kind model` before A8; D-92 fallback `other` / `other` / `Other`, `business_category_code` = `other`; D-93 A14 `serves_meals` = `gg_bool`.
- `run-author --kind model` does not check status. Because `model-design.md` exists, it writes `model-design.new.md` ("Main must merge"); Main merges it into `model-design.md` and deletes the `.new` file. Main first rewrites `handoffs/author-input.md` (≤ 60 lines) to ask for: amendment to D-66..D-93, the D-91 key and column, counts of `architecture.md` §5.
- Totals (architecture §5): `amenity` 336 / 1,008; `amenity_map_source` 812; `policy` 168 / 504; dictionaries 1,134 and 1,302.

## Next action

Phase `implementing` in a new chat:

1. `python scripts/vv.py context 20261204-amenity-place-type-design-lock`; read this file, `decision.md` (Quyết định hiện hành), `architecture.md` Main brief.
2. Rewrite `handoffs/author-input.md`; run `python scripts/vv.py run-author 20261204-amenity-place-type-design-lock --kind model` (expect `MODEL OVERRIDE EX-AUTHOR: claude-fable-5-2 medium`, lane `models.author`); merge `model-design.new.md`.
3. Edit list in brief order: A1–A6, P1–P5, A7–A12, P6, A13, A14, P7; J1 verify only.
4. Run the brief's checks (`validate`, `rg` lists, `git status --short`).
5. `python scripts/vv.py run-gate 20261204-amenity-place-type-design-lock` for review; expect EX-REVIEW `claude-fable-5-2` medium. Stop and report if different.

## Read next

- `architecture.md` Main brief; full-document sections only as the brief's "Read only if needed" says.
- `model-design.md` (after merge) §Columns, §Dictionaries, §Downstream tables, §Consumer impact.
- `evidence/results/raw_amenity_place_type_forms.md` §Facts only (for A14 backlog lists: F-03, F-05).

## Waiting on

Nothing. Next step is Main's implementing phase in a new chat.
