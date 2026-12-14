# Probes

Place minimal, read-only SQL or Python probes here. Every probe must identify its target environment, prerequisites, output schema, and the decision it resolves.

| Probe | Environment | Resolves | Output |
|---|---|---|---|
| `b1_copy_job_definition.py` | Fabric DEV notebook (temporary, not saved to repo) | B-1 (Copy Job definition, redacted) | `../results/b1_copy_job.json` |
| `b1_copy_job_checklist.md` | Fabric DEV UI | B-1 items 1-13, B-3 items 14-16 | `../results/b1_copy_job_checklist.md` |
| `b1b_watermark_and_runs.md` | Fabric DEV UI + gold SQL endpoint; PostgreSQL DEV read-only | B-1 item 10, real pause state, NULL watermark rows | `../results/b1b_watermark_and_runs.md` |
| `g01_gold_watermark.sql` | Fabric DEV, `lh_vv_gold` SQL analytics endpoint | b1b B (NULL watermark rows) | `../results/g01_gold_watermark.txt` |
| `p04_b2_pg_dependents.sql` | PostgreSQL DEV, one read-only SELECT, no comments and no `::` casts (DBeaver: Ctrl+A, then Ctrl+Enter; Fetch all rows; copy the grid with Ctrl+Shift+C). Counts and metadata only; replace real-person role names with `<user>` before sending. Sections 01 and 16 = b1b C | P04, B-2, b1b C | `../results/p04_b2_pg.txt` |
