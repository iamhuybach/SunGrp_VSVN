---
domain: ddl_migrations_fabric
globs:
  - "notebooks/NB_CREATE_DDL.ipynb"
  - "notebooks/NB_SETUP_*.ipynb"
  - "catalog/**"
  - "lakehouse/migrations/**"
  - "pipelines/**"
---
- Never mask the original exception inside a lock-release `finally` block, and always re-verify lock lease ownership after long CTAS/count steps before committing manifests.
- Never issue `RESTORE TABLE` on skip/retry without matching the exact attempt ID and pre/post Delta version; blind restore can wipe valid concurrent writes.
- Do not assume Fabric Delta supports `ALTER COLUMN ... SET NOT NULL` and rollback `DROP NOT NULL` without runtime evidence; prefer nullable additive columns plus QG checks.
- On migration reruns, never classify any non-empty new-schema table as `NEW` without verifying row counts and key integrity against the backup snapshot.
- Do not fabricate unverified `ctrl_*` rows or live distributions; run a read-only `ak probe` or consult `knowledge/adr/`.
