---
id: ADR-0001
title: Medallion Layer Separation and Gold Isolation
status: active
date: 2026-10-08
---

# ADR-0001: Medallion Layer Separation and Gold Isolation

## Decision
- Microsoft Fabric F16 per environment separates Bronze (`lh_vv_bronze`), Silver (`lh_vv_silver`), Gold (`lh_vv_gold`), and Control (`lh_vv_ctrl`) Lakehouses.
- Gold exposes serving and enrichment projections only and never reads another Gold table (`lh_vv_gold.*`).
- Shared canonical entities, entity resolution, deduplication, and reusable business rules live strictly in Silver (`slv_pn_*`, `slv_3p_*`, `slv_poi_*`, `ref_*`).

## Enforcement
- Automated check `INV-001` in `tools/check_invariants.py` fails verification if any Gold transform references another `lh_vv_gold.` source table.
