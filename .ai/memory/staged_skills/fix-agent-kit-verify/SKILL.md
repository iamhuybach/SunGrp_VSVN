---
name: fix-agent-kit-verify
description: >-
  Use when encountering recurring `agent_kit-verify` verification or runtime errors in this project.
---

# fix-agent-kit-verify

Auto-synthesized procedural runbook from recurring verified workflows.

## Procedure

1. Diagnose recurring failure signature `agent_kit-verify`.
2. Apply verified fix pattern: Recovered `agent_kit-verify` after `[FAIL] java_maven (5 files):` via `python -m agent_kit verify --task 20261224-add-destination-portal-id-api` (files: catalog/tables/gold/gld_srv_poi_info.yaml, docs/context/api-mapping/compact.md, docs/context/api-mapping/practical_info.md, docs/context/api-mapping/practical_info_list.md, docs/context/mapping_gld_srv_poi_info.md)..

## Verification

- Run `ak verify` and confirm exit status 0 before closing the step.
