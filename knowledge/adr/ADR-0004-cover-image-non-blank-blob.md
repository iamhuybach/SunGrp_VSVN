---
id: ADR-0004
title: Cover Image Non-Blank Blob Selection
status: active
date: 2026-12-13
---

# ADR-0004: Cover Image Non-Blank Blob Selection

## Decision
- In `gld_srv_poi_media_gallery`, choose `is_cover = true` strictly among live active rows having a non-null, non-blank `blob_url` (node rows first, then legacy rows).
- In the serving API, compact and features endpoints check `srv_poi_info.cover_blob_url` first (ignoring `cover_id` alone), then fall back to `srv_poi_media_gallery` filtered by `deleted_at IS NULL AND is_active = true AND is_cover = true` with non-blank `blob_url`, ordered by `display_order ASC NULLS LAST, media_id ASC`.
- `cover.id` and `cover.file_key` always originate from the same row.

## Enforcement
- Covered by `tests/test_gld_srv_poi_contract.py` and `PoiServiceTest`.
