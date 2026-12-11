# Handoff: legacy gold -> gld_init / gld reconcile, D-13 runbook steps 7-8

Written 2026-12-11 by Main (EX-MAIN, claude-opus-5-5) of task `20261210-amenity-consumer-cutover`.
Audience: Main of the new task (suggested slug `legacy-gold-init-reconcile`, id `20261211-legacy-gold-init-reconcile` if created today).
This file is a pointer and fact sheet. Read the sources it names; do not copy them into the new task.

## 1. Why a new task

- The user wants a separate task to evaluate, analyse, run and fix the migration of old gold data (legacy tables) into the new `gld_init_srv_poi_*` and `gld_srv_poi_*` tables (scope A + B below). The cutover and D-13 tasks are too long.
- Scope A: D-13 runtime runbook steps 7.1 RUN, 7.2 PLAN/RUN, 7.3 rerun, and step 8 legacy checks (R-D13-7 legacy part), up to the user stop S2 for the legacy part.
- Scope B: full reconciliation of old vs new tables (probes p09a-p09e), classify each gap as by-design or defect, and fix defects in `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (plus tests and docs).
- User rule (2026-12-11, cutover `decision.md` D-13): a new task runs the full workflow in `docs/agent-system/WORKFLOW.md` (classification, analysis, architecture if required, implement, verify, review, runtime). A code fix in the legacy notebook therefore needs its own review rounds.

## 2. Ownership and coordination (must be settled first)

| Item | Owner now | After handoff |
|---|---|---|
| `NB_SETUP_LEGACY_GOLD_POI` code | D-13 task (`scope.files`) | New task. D-13 must not edit it meanwhile. |
| D-13 runbook steps 7-8 (legacy part) | D-13 task | New task. D-13 records the transfer as a decision (like cutover D-14) and waits for the new task's result before its S2 and Phase B. |
| D-13 steps 8 R-D13-3..6 (nodes), S2, 9-12 (Phase B, schedules) | D-13 | Unchanged, stay in D-13. |
| Cutover steps (S4, S6 `amdictdroppy`, closeout) | Cutover | Unchanged. |

- D-13 session: `local_23d5526c-24f5-4919-b81d-d2eb8ff275f2`, task `.ai/tasks/20261211-d13-label-code-contract/`. Cross-session approvals are not valid: the user must approve the scope transfer in the D-13 session directly.
- Both tasks share one checkout on `main`. Never touch the other task's files.
- Schedules and Copy Job stay paused (cutover D-08, D-14) until D-13 runtime ends. Everything runs by hand in Fabric DEV.

## 3. Current state (Fabric DEV `sgr_visitvn_dev`, 2026-12-11)

- Deployed code: commits `0e4a7c6` (D-13) + `f4ee481` (D-20/D-22), pushed to `origin/main`.
- Done in D-13 runbook: steps 0-6, L1-L4, all PASS. Gold node tables already carry the D-13 schema and labels for NODE rows.
- Step 7.1 PLAN `gld_init` done and clean: exec `gil-213a616e5f334c3e8cbeb5c548354e0f`. Summary saved in `.ai/tasks/20261211-d13-label-code-contract/evidence/results/r04_legacy_d13.json` key `7.1_plan`.
- RUN 7.1 is ON HOLD at the user's request until the p09 reconciliation is reviewed.
- Pins of PLAN 7.1 (use verbatim for RUN 7.1 if sources unchanged):
  `{"sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1}`
  These equal the latest versions of the dev sources (p08).
- `gld_init_*` content today = RUN 10.1 of the cutover (`gil-03fc1988…`) after `d13py` changed the schema. So `multi_lang.business_sector_label`, `business_category_label` and `amenity.category_group` are NULL until RUN 7.1. That is not a gap.
- `gld_*` LEGACY_INIT rows today = RUN 10.2 of the cutover (`lgp-1b6316bd…`, prd + dev sources). Step 7.2 rewrites them with D-13 labels.
- Before any RUN, record `DESCRIBE HISTORY` version of each target table: that is the rollback point (`RESTORE TABLE … TO VERSION AS OF <v_pre>`). D-13 runbook "Rollback và forward recovery" RB-1/RB-2 covers schema rollback.

## 4. How the legacy notebook maps old -> new (verify in code, cells `lgpconst`, `lgppure`, `lgpmain`)

- Old model: one row per legacy `poi_id` per language (vi/en/ko are separate legacy ids). New `poi_id = uuid_format(md5(source_name || source_id))`; `ingestion_source` google -> `google`, partner_portal -> `partner`. Map table `gld_poi_legacy_id_map`.
- `p_scope = gld_init`: source = old gold of `p_target_ws` (dev), target = six `gld_init_*` tables, no ctrl lock.
- `p_scope = gld`, target dev: sources `sgr_visitvn_prd_batch` then `sgr_visitvn_dev`; prd wins on same old id or same new id (D-12); LEGACY_INIT rows no longer in source are soft-deleted; map drift is hard-deleted; lock `PL_VV_TRANS_SLV_TO_GLD_30M`.
- info: one row per new poi, values from the vi row (`vi_key`); `is_active` forced true; `is_recommended` = source is partner; rating fields only for google.
- `business_category` (code) = dictionary category code matched by label in the same sector (en/vi); else the sector code (fallback, D-07/D-92); NULL when sector blank. Sector `other` is an allowed fallback sector (D-11).
- multi_lang: from `poi_enrichment_display` joined to the map by legacy id; rows whose legacy id is not in `poi_master` (orphans) are dropped. Labels from the dictionary per `lang`; `category_from_legacy` keeps the old label when no dictionary label (D-06).
- review: ranked dedup per `review_id` using `poi_rating` (`picked_n`).
- media and amenity: only `poi_detail` of the vi row. Amenity also needs a sector and a dictionary match (raw value, label en/vi, or gg_bool flag).
- `row_hash` uses `to_json`, which drops nulls: rows whose new columns are all NULL keep the same hash and are not updated.

## 5. Known numbers (gld_init, dev pins above)

Source: PLAN 7.1 summary and p08 (cutover `decision.md` history 2026-12-11, probe `evidence/probes/p08_gld_init_vs_legacy_counts.py`).

| Table | Old rows | New rows | Explained by |
|---|---|---|---|
| info | 74070 `poi_master` | 26799 | per-language merge: 47271 rows fold into the same new poi |
| multi_lang | 71320 display | 70332 | 988 orphans dropped |
| review | — | 358565 | exact; `picked_n` 565 (duplicate `poi_rating`) |
| media | — | 139646 | = candidates; vi row only |
| amenity | 26796 candidate POIs | 94002 rows on 11573 POIs | 15223 POIs have no dictionary match; cause (empty JSON vs dictionary coverage vs en/ko-only values) not yet split |

Other PLAN 7.1 signals worth a decision: `info.cross_lang_diff` 4708, `no_vi` 2, `old_inactive` 3768 (old inactive POIs become active), `category_code` matched 19256 / fallback 7542 / sector_fallback 1087 / null 1, `multi_lang.review_summary_unplaced` 2911, `enriched_ml_unplaced` 39, `category_from_legacy_n` 2401.

## 6. Reconciliation probes, written, not run yet

Path: `.ai/tasks/20261210-amenity-consumer-cutover/evidence/probes/` (also listed in that folder's `README.md`). Read-only PySpark, one cell each, notebook attached to `lh_vv_gold` (p09e also `lh_vv_silver`). `display()` samples are for viewing in Fabric only; only the final JSON goes back to the repo. Syntax checked, never executed: expect possible runtime fixes.

| Probe | Compares | Cases |
|---|---|---|
| `p09a_diff_info.py` | `poi_master`/`poi_detail`/`poi_rating`/`poi_review` vs `gld_init_srv_poi_info` | merge coverage, cross-language differences, ~25 column pairs, rating by source, old inactive, `business_category` MATCHED / FALLBACK / NULL with top groups |
| `p09b_diff_multi_lang.py` | display + master + ai vs `gld_init_srv_poi_multi_lang` | orphans and where else the old id exists (detail/review/ai/prd), key full-outer, per column, ai rows without a home |
| `p09c_diff_review.py` | `poi_review` + `poi_rating` vs `gld_init_srv_poi_review` | duplicate ratings, old-only/new-only keys, per column (text/author equality only) |
| `p09d_diff_media.py` | `poi_media_json` of all languages vs `gld_init_srv_poi_media_gallery` | `vi_and_new`, `vi_missing_in_new`, `lost_only_on_non_vi_rows`, `lost_poi_without_vi_row`, `new_only`, blob_url/cover diffs |
| `p09e_diff_amenity.py` | `amenities_json` of all languages vs `gld_init_srv_poi_amenity`, dictionary v1 | per-POI case NO_VI_ROW / SECTOR_BLANK / JSON_NO_VALUES / NO_VALUE_MATCHES_DICTIONARY / PARTIAL_MATCH / ALL_MATCH, top unmatched values, en/ko-only values, expected vs actual keys |

The new task may copy them into its own `evidence/probes/` or reference them by path. Each gap found must be dispositioned: by-design (cite D-xx), defect (fix), or business decision (ask the user).

## 7. Remaining runtime (from D-13 `runtime-runbook.md` Bước 7, Bước 8, "Chạy lại để kiểm tra idempotency")

1. After reconciliation and any fix (re-deploy, re-PLAN; new pins if sources moved): RUN 7.1 `p_mode=RUN, p_scope=gld_init, p_target_ws=sgr_visitvn_dev, p_pin_json=<pins of the last PLAN 7.1>`.
2. 7.2 PLAN `p_scope=gld` (sources prd then dev, holds GLD_30M lock), Main reviews, then RUN with its pins.
3. 7.3 rerun RUN 7.2 with the same pins: every stage `NOT_COMMITTED`.
4. Check at PLAN and RUN: `info.category_code.sector_normalized_n`; `multi_lang.label` (`sector_missing_n`, `category_missing_n`, `en_fallback_n`, `category_from_legacy_n`, `legacy_label_multi_n`); `amenity.label_drop_n`; every `dup_key_n` = 0. First RUN after migration updates every LEGACY_INIT row once (re-hash).
5. Save summaries (counts only) and hand the result to the D-13 task for its S2.

## 8. Constraints

- `AGENTS.md` applies. No push/merge/rebase/amend; commit only when the user asks in the current turn.
- Do not edit `services/data-serving-service`. Agents never run Fabric; the user runs probes and notebooks.
- Evidence: counts only, samples ≤ 50 rows, no personal data; never store phone, email, review text, author names, or lists of POI names/ids in the repo. `evidence/results/` is gitignored.
- No table delete/rename without rollback + forward recovery in a runbook.
- Vietnamese prose in `decision.md`, `runtime-runbook.md`, `problem-analysis.md`, `proposal.md` and with the user; identifiers in English.
- Bash on this machine: prefix `cd D:/git/SunGrp_VSVN && …`; set `PYTHONIOENCODING=utf-8` when printing notebook source.

## 9. Read list

- `AGENTS.md`, `docs/agent-system/WORKFLOW.md`.
- `.ai/tasks/20261210-amenity-consumer-cutover/decision.md`: D-06, D-07, D-11, D-12, D-13, D-14, RTF-001, history 2026-12-10/11.
- `.ai/tasks/20261211-d13-label-code-contract/runtime-runbook.md`: Bước 7, Bước 8, Kiểm tra kết quả (R-D13-7), Idempotency, Rollback.
- `.ai/tasks/20261211-d13-label-code-contract/evidence/results/r04_legacy_d13.json`.
- `docs/context/mapping_legacy_gold_to_gld_srv.md`, `mapping_gld_srv_poi_info.md`, `mapping_gld_srv_poi_multi_lang.md`, `mapping_gld_srv_poi_amenity.md`.
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` via `python scripts/vv.py toc` / `show` (cells `lgpparams`, `lgpconst`, `lgppure`, `lgpmain`).
- Tests: `tests/test_legacy_gold_poi_init_contract.py`, `tests/test_gld_init_legacy_poi_sandbox_contract.py`.
