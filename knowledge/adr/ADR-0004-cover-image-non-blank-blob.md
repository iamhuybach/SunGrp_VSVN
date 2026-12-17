---
id: ADR-0004
title: Cover Image Non-Blank Blob Selection
status: active
date: 2026-12-13
---

# ADR-0004: Cover Image Non-Blank Blob Selection

## Decision
- In `gld_srv_poi_media_gallery`, choose `is_cover = true` strictly among live active rows having a non-null, non-blank `blob_url` (node rows first, then legacy rows).
- In the serving API, `compact`, `features`, and `practical_info` (GET and POST) check `srv_poi_info.cover_cdn_url` first (ignoring `cover_id` or `cover_blob_url` alone), then fall back to `srv_poi_media_gallery` filtered by `deleted_at IS NULL AND (is_active IS NULL OR is_active = true) AND is_cover = true` with non-blank `cdn_url`, ordered by `display_order ASC NULLS LAST, media_id ASC`.
- All 7 cover fields (`id` from `text` `cover_file_id`/`file_id` as JSON `String` to preserve 18-digit Snowflake ID precision across JavaScript clients, `media_id` from `cover_id`/`media_id`, `cdn_url`, `blur_hash`, `width_px`, `height_px`, `mime_type`) always originate from the same row. `blob_url` and `cover_blob_url` stay out of API responses.

## Enforcement
- Covered by `tests/test_gld_srv_poi_contract.py`, `tests/test_poi_media_amenity_contract.py`, `PoiServiceTest`, `PoiRepositoryIntegrationTest`, and `LegacyAndPracticalInfoIntegrationTest`.
