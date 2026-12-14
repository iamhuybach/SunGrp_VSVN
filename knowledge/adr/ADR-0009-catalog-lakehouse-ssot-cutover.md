---
id: ADR-0009
title: Official SSoT Cutover to catalog/ and lakehouse/
status: active
date: 2026-12-14
---

# ADR-0009: Official SSoT Cutover to `catalog/` and `lakehouse/`

## Decision
- Per-entity `catalog/` YAML (`catalog/tables/`, `catalog/registry/`, `catalog/pipelines/`) and pure-Python `lakehouse/` (`lakehouse/vsvn_core/`, `lakehouse/nodes/`, `lakehouse/migrations/`) are the authoritative Single Source of Truth for Fabric Lakehouse schema, pipelines, and runtime code.
- Legacy monolithic notebooks (`notebooks/NB_CREATE_DDL.ipynb`, `notebooks/NB_SETUP_INITIAL_DDL.ipynb`, and `notebooks/NB_*.ipynb`) are frozen transition snapshots; agents must NOT dual-write edits back into them unless an explicit legacy-hotfix request overrides this ADR.
- Deployable Fabric notebooks are compiled on demand via `python -X utf8 -m tools.vsvn build-fabric` into git-ignored `dist/fabric/notebooks/*.ipynb`.
- Parity assertions against legacy `notebooks/*.ipynb` are opt-in only (`VSVN_CHECK_LEGACY_PARITY=1`).

## Enforcement
- Enforced by `tests/test_catalog_and_reconciler.py`, `tests/test_fabric_compiler_and_docgen.py`, `catalog_pg_drift`, and `catalog_docs_drift` verify lanes.
