---
id: ADR-0008
title: Zero-Prose Pointer-Only Code Policy
status: active
date: 2026-12-14
---

# ADR-0008: Zero-Prose Pointer-Only Code Policy

## Decision
- Newly authored Python (`tools/**`, `lakehouse/**`) and Java code bans prose comments describing behavior, changelog comments (`[SỬA dd/mm]`, `[THÊM ...]`), commented-out code, and redundant docstrings.
- Encode business intent via explicit function/constant names and executable regression tests.
- Permitted exceptions (machine-verified):
  1. Whitelisted tooling directives (`# noqa: ...`, `# type: ignore[...]`, `# pylint: ...`, `# %%`, `@SuppressWarnings`).
  2. Pointer-only tags (`# ADR-XXXX`, `# INV-XXX`, `// ADR-XXXX`, `// INV-XXX`) with zero narrative prose on non-obvious external constraints (Chesterton's Fence).
- Code-First Verification: Agents must never infer behavior from comments or doc headings without reading executable code.

## Enforcement
- Automated check `INV-006` in `tools/check_invariants.py` enforces zero-prose comments and validates every `# ADR-XXXX` / `# INV-XXX` pointer resolves to an `active` record.
