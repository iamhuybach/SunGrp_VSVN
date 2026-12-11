# Probes

Copied verbatim on 2026-12-11 from `.ai/tasks/20261210-amenity-consumer-cutover/evidence/probes/` (D-03). Runtime fixes are made here only.

| Probe | Decision it resolves | Target | Prerequisite | Output |
|---|---|---|---|---|
| `p09a_diff_info.py` | Disposition of info gaps (old `poi_master`/`poi_detail`/`poi_rating`/`poi_review` vs `gld_init_srv_poi_info`) | Fabric DEV, PySpark cell, default lakehouse `lh_vv_gold` | Before RUN 7.1; pins of PLAN 7.1 | JSON counts -> `evidence/results/p09a_diff_info.json` |
| `p09b_diff_multi_lang.py` | Multi_lang gaps (display + master + ai vs `gld_init_srv_poi_multi_lang`) | same | same; optional read of `sgr_visitvn_prd_batch` (error is caught) | `p09b_diff_multi_lang.json` |
| `p09c_diff_review.py` | Review gaps (`poi_review` + `poi_rating` vs `gld_init_srv_poi_review`) | same | same | `p09c_diff_review.json` |
| `p09d_diff_media.py` | Media gaps (`poi_media_json` all languages vs `gld_init_srv_poi_media_gallery`) | same | same | `p09d_diff_media.json` |
| `p09e_diff_amenity.py` | Amenity gaps (`amenities_json` all languages vs `gld_init_srv_poi_amenity`, dictionary v1) | same, plus `lh_vv_silver` | same | `p09e_diff_amenity.json` |
| `p10_legacy_stage_timing.py` | D-05 baseline: stage wall time and per-action time of `NB_SETUP_LEGACY_GOLD_POI` PLAN, without changing the repo notebook | Fabric DEV, extra cell in a temporary copy `NB_TMP_P10_TIMING` after `lgplib` | `p_mode = PLAN`; delete the copy afterwards | Line `P10_TIMING` -> `evidence/results/p10_stage_timing.json` |

`display()` output is for viewing in Fabric only and is never saved.
