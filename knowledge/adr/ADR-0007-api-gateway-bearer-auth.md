---
id: ADR-0007
title: Serving API Bearer Auth and Environment-Injected Hosts
status: active
date: 2026-11-16
---

# ADR-0007: Serving API Bearer Auth and Environment-Injected Hosts

## Decision
- `/api/v1/pois/**` requires `Authorization: Bearer <token>` verified via SHA-256 constant-time comparison against `POI_API_BEARER_TOKEN`.
- `OpenApiConfig` reads `OPENAPI_GATEWAY_URL` from environment variables and never hardcodes DEV, UAT, or internal gateway URLs in source or config.
- Local DEV PostgreSQL credentials live strictly in git-ignored `services/data-serving-service/.env` and are never logged or committed.

## Enforcement
- Automated check `INV-005` in `tools/check_invariants.py` blocks hardcoded environment URLs and literal secrets in `services/**/src/main/**`.
