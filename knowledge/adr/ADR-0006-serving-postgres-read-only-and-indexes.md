---
id: ADR-0006
title: Serving PostgreSQL Read-Only Boundary and Index Rules
status: active
date: 2026-12-14
---

# ADR-0006: Serving PostgreSQL Read-Only Boundary and Index Rules

## Decision
- `services/data-serving-service` reads strictly from PostgreSQL schema `apps` (`apps.srv_poi_*`), with `ddl-auto: none` and no Flyway. Never join `public`, `poi_mgmt`, `destination_mgmt`, or `admin_ref`.
- Every collection endpoint enforces bounded pagination (`size <= 100`).
- Batch ID lookups bind a single `text[]` parameter using `= ANY(:ids)`; never use `@>` (breaks B-tree PK scan) or unbounded `IN (...)` over 100 IDs.
- Every `apps.srv_poi_*` table containing `poi_id` where `poi_id` is not the leading column of `PRIMARY KEY` must declare an index led by `poi_id`.

## Enforcement
- Automated checks `INV-003` (leading `poi_id` index coverage) and `INV-004` (ban `@>` / hardcoded non-`apps` joins in Java repositories) in `tools/check_invariants.py`.
