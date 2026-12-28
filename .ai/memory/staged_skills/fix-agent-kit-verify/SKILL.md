---
name: fix-agent-kit-verify
description: >-
  Use when encountering recurring `agent_kit-verify` verification or runtime errors in this project.
---

# fix-agent-kit-verify

Auto-synthesized procedural runbook from recurring verified workflows.

## Procedure

1. Diagnose recurring failure signature `agent_kit-verify`.
2. Apply verified fix pattern: Recovered `agent_kit-verify` after `ERROR: Cannot run Adversarial Risk Gate before `local_verify` and `specialist_review` both pass.` via `python -m agent_kit task resolve-finding 20261216-add-cdn-url-media-gallery --id ARG-201 --disposition fixed --note "Fix` (files: .ai/memory/ledger.jsonl, .ai/memory/lessons.jsonl, .ai/memory/proposals/, catalog/tables/gold/gld_srv_poi_info.yaml, catalog/tables/gold/gld_srv_poi_media_gallery.yaml)..

## Verification

- Run `ak verify` and confirm exit status 0 before closing the step.
