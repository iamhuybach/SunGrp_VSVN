## Model and reviewer manifest

- Model: `gpt-5.6-sol`, reasoning `medium`
- Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`
- Risk gate: completed

## Gate verdict

`FIX_REQUIRED`

## P0/P1 findings

- `STATE-001` — P1 — `.ai/tasks/20261213-gld-gallery-cover-image/runtime-runbook.md:75`: rollback can overwrite a shared-key `LEGACY_INIT` cover with silver’s old value while the current verification excludes that takeover key. Fix: block takeover cover drift before writing, or snapshot, restore, and verify every takeover key.
- `SPARK-001` — P1 — `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb:67`: `COVER_SQL` ignores `is_active`, so an inactive image can win while a live image remains without a live cover. Fix: make cover eligibility live-aware, force inactive rows to non-cover, and add live-only checks and an inactive-row regression test.
- `SQL-001` — P1 — `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb:67`: source-key uniqueness and non-nullness are unproven, so duplicate `(media_id, poi_id)` rows can make Delta MERGE fail or reruns become nondeterministic. Fix: prove zero null and duplicate keys for the pinned input, or deterministically remediate them before MERGE.

P2/P3: 0.

Probe: require `takeover_cover_drift_n = 0`, `live_without_live_cover_n = 0`, `null_key_n = 0`, and `duplicate_key_group_n = 0` for the exact pinned silver input.
