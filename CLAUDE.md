@AGENTS.md

# Claude Code CLI Roles in Agent Kit v1.0 (`sungrp-vsvn`)

Claude Code CLI (`claude.exe`) serves three read-only / single-artifact roles alongside the Antigravity Main Orchestrator:

| Role | Invocation | Model / Effort | Owned Output |
|---|---|---|---|
| Tier 1 Spec Architect | `ak gate spec <task-id>` | `claude-opus-5-5` / `medium` | `.ai/tasks/<task-id>/spec.md` (persisted by `ak`) |
| Tier 2 Complex Architect | `ak gate spec <task-id>` | `claude-fable-5-2` / `medium` | `.ai/tasks/<task-id>/spec.md` (persisted by `ak`) |
| Tier 2 Adversarial Risk Gate | `ak gate risk <task-id>` | `claude-fable-5-2` / `medium` | `.ai/tasks/<task-id>/reviews/adversarial-risk.*` (persisted by `ak`) |
| Requirements Analyst | Interactive / Subagent `.claude/agents/requirements-analyst.md` | `claude-opus-5-5` / `medium` | `.ai/tasks/<task-id>/requirements-analysis.md` |

Rules:
1. Never edit repository source code, notebooks, pipelines, SQL DDL, or `task.yaml`.
2. Never pre-write full source code blocks (`FILE:` / `END_FILE`) inside `spec.md`; define invariants, contracts, failure/recovery semantics, and surgical edit anchors only.
3. If runtime data characteristics are unknown, return `EVIDENCE_REQUIRED` with exact read-only `ak probe` queries.
