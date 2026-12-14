# SunGrp Visit Vietnam Data Platform & Serving API — Project Invariants

Project ID: `sungrp-vsvn` | Enabled Packs: `ak-core`, `ak-mission-control`, `ak-pack-data-eng`, `ak-pack-backend-jvm`

Microsoft Fabric F16 Medallion Lakehouse (Bronze/Silver/Gold) + PostgreSQL-backed Spring Boot POI Serving API.

## Domain & Platform Invariants
- Microsoft Fabric F16 per environment; Bronze (`lh_vv_bronze`), Silver (`lh_vv_silver`), and Gold (`lh_vv_gold`) are separate Lakehouses.
- Ingestion flows Event Hub -> Eventstream -> Bronze; Spark SQL/PySpark notebooks transform; Fabric Data Pipeline (`PL_VV_TRANS_SLV_TO_ENR_15M`, 10-15m cadence, 30-60m SLA) orchestrates.
- Gold exposes serving projections only and never reads another Gold table; shared canonical entities and reusable rules belong in Silver (`slv_pn_` partner, `slv_3p_` third-party, `gld_` gold).
- {'Canonical POI identifier is `poi_id` (never `poi_uid`, never includes language)': "third-party `uuid_format(md5(concat(source_name, source_id)))`, partner `uuid_format(md5(concat(id, 'partner')))`."}
- Schema & topology Single Source of Truth is per-entity `catalog/` YAML (`catalog/tables/`, `catalog/registry/`, `catalog/pipelines/`) compiled via `python -X utf8 -m tools.vsvn build-fabric` into `dist/fabric/notebooks/NB_APPLY_CATALOG.ipynb` (replaces dual-write edits to legacy `NB_SETUP_INITIAL_DDL` / `NB_CREATE_DDL`); stateful/destructive changes use immutable files in `lakehouse/migrations/` (`NB_MIGRATE_RUNNER`).
- Serving API `services/data-serving-service/` reads only PostgreSQL `apps.srv_poi_*` derived from `lh_vv_gold.dbo.gld_srv_poi_*` (`sql/postgres/gld_srv_serve.pg.sql`, no Flyway).
- Code-First Verification (`knowledge/adr/ADR-0008-zero-prose-machine-verified-code.md`): never infer code behavior from comments or doc headings; new code in `tools/**` and `lakehouse/**` prohibits prose/changelog comments and allows only CI-verified `# ADR-XXXX` / `# INV-XXX` pointers and whitelisted tool directives.
- Durable architectural decisions live in `knowledge/adr/ADR-*.md`; path-scoped gotchas live in `.ai/memory/scoped/*.md`; archived legacy notebooks and historical tasks are queried read-only via `python -m tools.vsvn archive <list|search|show>`.

## Harness Commands
- Classify change tier: `python -m agent_kit classify --files <paths>`
- Slice large files (>20KB): `python -m agent_kit toc <path>` / `python -m agent_kit show <path> <anchor>`
- Local deterministic verification: `python -m agent_kit verify`
- Level 3 architectural invariants: `python -X utf8 -m tools.vsvn check-invariants`
- Compile Fabric artifacts / PG DDL / Generated Docs: `python -X utf8 -m tools.vsvn build-fabric` | `gen-pg-ddl --check` | `gen-docs --check`
- Parallel task isolation: `python -m agent_kit worktree start <slug>` / `list` / `remove`
- Learning metrics & path-scoped gotchas: `python -m agent_kit learn metrics` / `memory scoped --files <paths>`
- Search episodic memory & archive: `python -m agent_kit memory search "<query>"` / `python -m tools.vsvn archive search "<query>"`
