---
name: fix-pytest
description: >-
  Use when encountering recurring `pytest` verification or runtime errors in this project.
---

# fix-pytest

Auto-synthesized procedural runbook from recurring verified workflows.

## Procedure

1. Diagnose recurring failure signature `pytest`.
2. Apply verified fix pattern: Recovered `pytest` after `tests/test_extract_perf_optimizations.py::test_review_r1_3p_large_batch_no_collect_set_enrichment_retry_and_poi_merge_ov` via `python -X utf8 -m pytest tests/test_extract_perf_optimizations.py -k "test_review_r1_3p" -q; if ($LASTEXITCODE -ne 0) { ` (files: .ai/memory/ledger.jsonl, .ai/memory/lessons.jsonl, .ai/memory/proposals/learn-1dd860f5.yaml, .ai/memory/proposals/learn-1f8a9a6a.yaml, .ai/memory/proposals/learn-20e9ece5.yaml)..

## Verification

- Run `ak verify` and confirm exit status 0 before closing the step.
