# Generated Data Model Inventory

> Auto-generated from `catalog/tables/**/*.yaml`. Do not hand-edit; run `python -X utf8 -m tools.vsvn gen-docs`.

Total catalog tables: **36**

## Layer: `ctrl` (8 tables)

| Table FQ | Columns | PostgreSQL Serving | Indexes |
|---|---:|---|---|
| `lh_vv_ctrl.dbo.ctrl_mng_pipeline_config` | 12 | - | - |
| `lh_vv_ctrl.dbo.ctrl_mng_watermark` | 18 | - | - |
| `lh_vv_ctrl.dbo.ctrl_cfg_schema_registry` | 17 | - | - |
| `lh_vv_ctrl.dbo.ctrl_log_run` | 32 | - | - |
| `lh_vv_ctrl.dbo.ctrl_log_table_run` | 29 | - | - |
| `lh_vv_ctrl.dbo.ctrl_cdc_state` | 14 | - | - |
| `lh_vv_ctrl.dbo.ctrl_cdc_reject` | 25 | - | - |
| `lh_vv_ctrl.dbo.ctrl_mng_migration_history` | 7 | - | - |

## Layer: `bronze` (5 tables)

| Table FQ | Columns | PostgreSQL Serving | Indexes |
|---|---:|---|---|
| `lh_vv_bronze.dbo.brz_pm_amenity` | 17 | - | - |
| `lh_vv_bronze.dbo.brz_pm_amenity_map_source` | 12 | - | - |
| `lh_vv_bronze.dbo.brz_pm_policy` | 21 | - | - |
| `lh_vv_bronze.dbo.brz_pm_business_sector` | 9 | - | - |
| `lh_vv_bronze.dbo.brz_pm_business_category` | 11 | - | - |

## Layer: `silver` (14 tables)

| Table FQ | Columns | PostgreSQL Serving | Indexes |
|---|---:|---|---|
| `lh_vv_silver.dbo.slv_poi_amenity` | 13 | - | - |
| `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` | 18 | - | - |
| `lh_vv_silver.dbo.slv_enr_poi_destination` | 32 | - | - |
| `lh_vv_silver.dbo.slv_enr_poi_review_multi_lang` | 7 | - | - |
| `lh_vv_silver.dbo.slv_poi_media_info` | 14 | - | - |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | 31 | - | - |
| `lh_vv_silver.dbo.slv_poi_change_field_override` | 24 | - | - |
| `lh_vv_silver.dbo.slv_pm_amenity` | 17 | - | - |
| `lh_vv_silver.dbo.slv_pm_amenity_map_source` | 12 | - | - |
| `lh_vv_silver.dbo.slv_pm_policy` | 21 | - | - |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | 19 | - | - |
| `lh_vv_silver.dbo.ref_poi_exclude_type` | 6 | - | - |
| `lh_vv_silver.dbo.slv_pm_business_sector` | 9 | - | - |
| `lh_vv_silver.dbo.slv_pm_business_category` | 11 | - | - |

## Layer: `gold` (9 tables)

| Table FQ | Columns | PostgreSQL Serving | Indexes |
|---|---:|---|---|
| `lh_vv_gold.enr.gld_enr_poi_info` | 36 | - | - |
| `lh_vv_gold.enr.gld_enr_poi_review` | 11 | - | - |
| `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | 19 | `apps.srv_poi_multi_lang` | - |
| `lh_vv_gold.dbo.gld_srv_poi_info` | 46 | `apps.srv_poi_info` | - |
| `lh_vv_gold.dbo.gld_srv_poi_media_gallery` | 15 | `apps.srv_poi_media_gallery` | `idx_srv_poi_media_gallery_poi_cover`, `idx_srv_poi_media_gallery_poi_cdn_active` |
| `lh_vv_gold.dbo.gld_srv_poi_amenity` | 14 | `apps.srv_poi_amenity` | - |
| `lh_vv_gold.dbo.gld_srv_poi_review` | 15 | `apps.srv_poi_review` | `idx_srv_poi_review_poi_id` |
| `lh_vv_gold.dbo.gld_srv_product_offer` | 31 | - | - |
| `lh_vv_gold.dbo.gld_poi_legacy_id_map` | 7 | `apps.srv_poi_legacy_id_map` | `idx_srv_poi_legacy_id_map_poi_id` |
