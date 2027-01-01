---
name: fix-agent-kit-verify
description: >-
  Use when encountering recurring `agent_kit-verify` verification or runtime errors in this project.
---

# fix-agent-kit-verify

Auto-synthesized procedural runbook from recurring verified workflows.

## Procedure

1. Diagnose recurring failure signature `agent_kit-verify`.
2. Apply verified fix pattern: Recovered `agent_kit-verify` after `[FAIL] python_ruff (21 files): 2745 | def test_stage2_fused_actions_empty_roles_qg_fastpath_and_lock_preread() -> None:` via `python -X utf8 -m agent_kit verify --task 20261231-optimize-silver-gold-notebooks
if ($LASTEXITCODE -ne 0) { exit $LASTE` (files: .ai/memory/ledger.jsonl, .ai/memory/lessons.jsonl, .ai/memory/proposals/learn-0493534e.yaml, .ai/memory/proposals/learn-0c8a710f.yaml, .ai/memory/proposals/learn-0ec7076c.yaml)..

## Verification

- Run `ak verify` and confirm exit status 0 before closing the step.
