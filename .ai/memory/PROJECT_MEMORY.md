# Project Semantic Memory (PROJECT_MEMORY.md)
<!-- Strictly bounded durable cross-repo facts loaded at SessionStart; domain gotchas live in .ai/memory/scoped/ -->
- Read active architectural decisions in `knowledge/adr/ADR-*.md` and path-scoped gotchas via `ak memory scoped --files <paths>`.
- Retrieve historical tasks or legacy notebooks without checkout via `python -m tools.vsvn archive <list|search|show>` (`knowledge/archive/ARCHIVE_INDEX.yaml`).
- Code-First Verification (ADR-0008): never infer code behavior from prose comments; new code bans prose/changelog comments and allows only CI-verified `# ADR-XXXX` / `# INV-XXX` pointers and tool directives.
- DEV serving PostgreSQL env vars live in git-ignored `services/data-serving-service/.env` (load in-memory for local API tests only with explicit user approval; never print, log, or commit secret values).
