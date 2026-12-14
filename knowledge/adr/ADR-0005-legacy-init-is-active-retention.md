---
id: ADR-0005
title: Legacy Init is_active=false Retention
status: active
date: 2026-12-12
---

# ADR-0005: Legacy Init is_active=false Retention

## Decision
- `gld_srv_poi_info` preserves `is_active = false` for `LEGACY_INIT` rows (2,609 verified DEV rows) when recomputing or merging updates unless explicitly reactivated by authoritative upstream state.
- Backfill updates must prevent source-key fan-out across multiple `poi_id` values before mutating `is_active`.

## Enforcement
- Covered by `tests/test_gld_srv_poi_contract.py` and `tests/test_legacy_gold_poi_init_contract.py`.
