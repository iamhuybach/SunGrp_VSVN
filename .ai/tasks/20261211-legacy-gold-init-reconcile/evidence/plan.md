# Evidence plan

## Decision to resolve

D-05 (performance): baseline timings per stage and action before choosing the optimization and its target (p10).


For every difference between legacy gold (dev, pins of PLAN 7.1) and `gld_init_srv_poi_*`: is it by-design (cite D-xx), a defect in `NB_SETUP_LEGACY_GOLD_POI`, or a business decision for the user? Defects decide whether architecture is required (D-02) and what is fixed before RUN 7.1.

## Existing evidence

- PLAN 7.1 summary: `.ai/tasks/20261211-d13-label-code-contract/evidence/results/r04_legacy_d13.json` key `7.1_plan`.
- Row-count explanation p08: cutover `decision.md` history 2026-12-11 (info 26799, multi_lang 70332 = 71320 − 988 orphans, review 358565, media 139646, amenity 94002 rows on 11573 POIs).
- Handoff §4, §5: `.ai/tasks/20261210-amenity-consumer-cutover/handoff-legacy-init.md`.

## Required probes

All: Fabric DEV `sgr_visitvn_dev`, one PySpark cell, read-only, notebook default lakehouse `lh_vv_gold` (p09e also `lh_vv_silver`). Run before RUN 7.1 (current `gld_init_*` = RUN 10.1 after `d13py`; D-13 labels still NULL).

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `p09a_diff_info.py` | Fabric DEV | info: merge coverage, cross-language diffs, ~25 columns, rating by source, old inactive, category code MATCHED/FALLBACK/NULL | Every non-`same` case explained by a rule of handoff §4 or a D-xx; else defect or user decision | `evidence/results/p09a_diff_info.json` |
| `p09b_diff_multi_lang.py` | Fabric DEV | multi_lang: orphans and where their old id still exists, key full-outer, per column, AI rows without a home | `old_only` = `new_only` = 0; orphans and unplaced explained | `evidence/results/p09b_diff_multi_lang.json` |
| `p09c_diff_review.py` | Fabric DEV | review: duplicate ratings, old-only/new-only keys, per column (text/author equality only) | `old_only` = `new_only` = 0 except unmapped; columns `same` | `evidence/results/p09c_diff_review.json` |
| `p09d_diff_media.py` | Fabric DEV | media of all languages vs new: vi-only read, POIs without vi row, blob/cover | `vi_missing_in_new` = `new_only` = 0; lost-on-non-vi counts dispositioned | `evidence/results/p09d_diff_media.json` |
| `p09e_diff_amenity.py` | Fabric DEV | amenity per-POI case, unmatched values, en/ko-only values, expected vs actual keys | `expected_only` = `new_only` = 0; each POI case dispositioned | `evidence/results/p09e_diff_amenity.json` |
| `p10_legacy_stage_timing.py` | Fabric DEV, temporary copy `NB_TMP_P10_TIMING` of the legacy notebook, PLAN only | D-05: wall time per stage, time per Spark action (count/collect/first/take/sql) with function and cell line, Spark conf | Report line `P10_TIMING` for `gld_init` and `gld`; baseline for the optimization target | `evidence/results/p10_stage_timing.json` |

### D-05 RUN baseline (no probe, no write)

RUN writes the targets, so it is not timed before reconcile. Baseline RUN durations come from Fabric DEV Monitor hub (notebook `NB_SETUP_LEGACY_GOLD_POI`, and earlier `NB_SETUP_GLD_INIT_LEGACY_POI` RUN 10.1): per run, `p_mode`, `p_scope`, total duration, and Spark session start/queue time shown by the run details. Record durations only in `evidence/results/p10_run_history.json`. After optimization, RUN 7.1, 7.2 and the 7.3 rerun (all `NOT_COMMITTED`) are the RUN measurements.

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- `display()` samples are viewed in Fabric only, never saved. Only the final JSON (counts) goes to `evidence/results/` (gitignored).
- p09e `unmatched_top20` holds amenity values (not POI names/ids); remove any entry that looks like personal data before saving.
- Do not store personal data, secrets, POI name/id lists, or production extracts.
