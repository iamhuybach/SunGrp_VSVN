---
id: ADR-0003
title: D-13 Code and Label Separation Contract
status: active
date: 2026-12-11
---

# ADR-0003: D-13 Code and Label Separation Contract

## Decision
- `business_sector`, `business_category`, `amenity_group`, `amenity`, and `category_group` store and return canonical codes verbatim.
- Display labels come strictly from dedicated `*_label` columns (`srv_poi_multi_lang.business_sector_label`, `business_category_label`; `srv_poi_amenity.amenity_group_label`, `amenity_label`).
- Fallback chains: sector/category labels use `effectiveLang -> vi`; amenity labels use `requested lang -> vi -> en -> lexicographically smallest lang`.
- Missing labels serialize as JSON `null`; never substitute a raw code when a label is absent.

## Enforcement
- Covered by `PoiServiceTest`, `PoiControllerIntegrationTest`, and `tests/test_srv_poi_serving_contract.py`.
