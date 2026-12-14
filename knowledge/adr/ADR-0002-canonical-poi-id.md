---
id: ADR-0002
title: Canonical POI Identifier Formula
status: active
date: 2026-10-24
---

# ADR-0002: Canonical POI Identifier Formula

## Decision
- Canonical POI identifier is strictly `poi_id` (never `poi_uid`, and never includes `lang`).
- Third-party formula: `uuid_format(md5(concat(source_name, source_id)))`.
- Partner formula: `uuid_format(md5(concat(id, 'partner')))`.
- Legacy IDs resolve via `srv_poi_legacy_id_map` only when `poi_id_status = 'OK'`, `poi_id IS NOT NULL`, and no row in `srv_poi_info` already holds that exact `poi_id`.

## Enforcement
- Automated check `INV-002` in `tools/check_invariants.py` rejects `poi_uid` identifiers in active code and checks canonical formulas.
