---
name: fix-agent-kit-verify
description: >-
  Use when encountering recurring `agent_kit-verify` verification or runtime errors in this project.
---

# fix-agent-kit-verify

Auto-synthesized procedural runbook from recurring verified workflows.

## Procedure

1. Diagnose recurring failure signature `agent_kit-verify`.
2. Apply verified fix pattern: Recovered `agent_kit-verify` after `[FAIL] python_pytest (9 files): E        +  where 28 = <built-in method count of str object at 0x0000027C76191010>('keep` via `python .ai/tasks/20261221-legacy-init-gld-enr-poi-info/fix_tz_finally.py ; python -X utf8 -m agent_kit verify --task 202` (files: .ai/memory/ledger.jsonl, .ai/memory/lessons.jsonl, .ai/memory/proposals/, catalog/tables/gold/gld_enr_poi_info.yaml, knowledge/generated/DATA_MODEL.md)..

## Verification

- Run `ak verify` and confirm exit status 0 before closing the step.
