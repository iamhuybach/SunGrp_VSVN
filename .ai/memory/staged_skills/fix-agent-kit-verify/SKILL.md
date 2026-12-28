---
name: fix-agent-kit-verify
description: >-
  Use when encountering recurring `agent_kit-verify` verification or runtime errors in this project.
---

# fix-agent-kit-verify

Auto-synthesized procedural runbook from recurring verified workflows.

## Procedure

1. Diagnose recurring failure signature `agent_kit-verify`.
2. Apply verified fix pattern: Recovered `agent_kit-verify` after `[FAIL] python_ast (2 files): tests/test_update_destination_strapi_id_migration.py:601: expected an indented block after ` via `python -m agent_kit verify --task 20261223-update-destination-strapi-id; if ($LASTEXITCODE -eq 0) { python -m agent_kit ` (files: lakehouse/migrations/20261223_01_update_destination_strapi_id.py, sql/postgres/20261223_01_update_destination_strapi_id.pg.sql, tests/test_update_destination_strapi_id_migration.py)..

## Verification

- Run `ak verify` and confirm exit status 0 before closing the step.
