# Generated Pipeline Lineage & Extract Registry

> Auto-generated from `catalog/pipelines/*.yaml` and `catalog/registry/**/*.yaml`. Do not hand-edit.

- Pipelines: **4** (111 edges)
- Source Watermarks: **5**
- Extract Schema Registry Tables: **38**

## Pipelines & Active Edges

### `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` (39/39 active)

| Source | Target | Mode | Active | Notebook |
|---|---|---|---:|---|
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_products` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_translations` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_attributes` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_attribute_translations` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_attribute_values` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_attribute_value_translations` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_variants` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_variant_translations` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_business_service_relation` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_posts` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_product_post_translations` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_partners` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_business_services` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_business_locations` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_hotel_room_types` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_hotel_rate_plans` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_business_service_i18ns` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_business_service_poi_link` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_orders` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_order_refs` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_order_item_tickets` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_order_item_hotels` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.partner_raw_data` | `lh_vv_silver.dbo.slv_pn_order_item_flights` | `CDC` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_address` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_contact` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_opening_hours` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_rating` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_amenity` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_review` | `DOC_ARRAY` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_media` | `DOC_ARRAY` | 1 | - |
| `lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream` | `lh_vv_silver.dbo.slv_3p_poi_price` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.cms_raw_data` | `lh_vv_silver.dbo.slv_cms_blog` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.cms_raw_data` | `lh_vv_silver.dbo.slv_cms_destination` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.cms_raw_data` | `lh_vv_silver.dbo.slv_cms_news` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.cms_raw_data` | `lh_vv_silver.dbo.slv_cms_promotion_article` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_enrichment_result` | `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_enrichment_result` | `lh_vv_silver.dbo.slv_enr_poi_destination` | `DOC` | 1 | - |
| `lh_vv_bronze.dbo.brz_poi_changes_events_ver2` | `lh_vv_silver.dbo.slv_poi_change_field_override` | `DOC` | 1 | `NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV` |

### `PL_VV_TRANS_SLV_TO_ENR_15M` (23/26 active)

| Source | Target | Mode | Active | Notebook |
|---|---|---|---:|---|
| `lh_vv_silver.dbo.slv_3p_poi_review` | `lh_vv_gold.enr.gld_enr_poi_review` | `RECOMPUTE` | 0 | `NB_ENR_POI_REVIEW` |
| `lh_vv_silver.dbo.slv_3p_poi_rating` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 1 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_3p_poi_price` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 1 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_3p_poi_opening_hours` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 0 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_3p_poi_review` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 1 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 1 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_pn_business_service_i18ns` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 1 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 1 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_enr_poi_destination` | `lh_vv_gold.enr.gld_enr_poi_info` | `RECOMPUTE` | 1 | `NB_ENR_POI_INFO` |
| `lh_vv_silver.dbo.slv_enr_poi_review_multi_lang` | `lh_vv_gold.enr.gld_enr_poi_review` | `RECOMPUTE` | 0 | `NB_ENR_POI_REVIEW` |
| `lh_vv_silver.dbo.slv_3p_poi` | `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_3p_poi_address` | `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_pn_business_services` | `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_pn_business_service_i18ns` | `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_3p_poi_contact` | `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_3p_poi_opening_hours` | `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_3p_poi_amenity` | `lh_vv_silver.dbo.slv_poi_amenity` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `lh_vv_silver.dbo.slv_poi_amenity` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_pn_business_services` | `lh_vv_silver.dbo.slv_poi_amenity` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_pn_business_service_i18ns` | `lh_vv_silver.dbo.slv_poi_amenity` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_pm_amenity` | `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | `RECOMPUTE` | 1 | `NB_SLV_REF_DICTIONARY_AMENITIES` |
| `lh_vv_silver.dbo.slv_pm_amenity_map_source` | `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | `RECOMPUTE` | 1 | `NB_SLV_REF_DICTIONARY_AMENITIES` |
| `lh_vv_silver.dbo.slv_pm_business_sector` | `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | `RECOMPUTE` | 1 | `NB_SLV_REF_DICTIONARY_AMENITIES` |
| `lh_vv_silver.dbo.slv_pm_business_category` | `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | `RECOMPUTE` | 1 | `NB_SLV_REF_DICTIONARY_AMENITIES` |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `RECOMPUTE` | 1 | - |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | `lh_vv_silver.dbo.slv_poi_amenity` | `RECOMPUTE` | 1 | - |

### `PL_VV_TRANS_SLV_TO_GLD_1H` (2/2 active)

| Source | Target | Mode | Active | Notebook |
|---|---|---|---:|---|
| `lh_vv_silver.dbo.slv_poi_amenity` | `lh_vv_gold.dbo.gld_srv_poi_amenity` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_AMENITY` |
| `lh_vv_silver.dbo.slv_poi_change_field_override` | `lh_vv_gold.dbo.gld_srv_poi_amenity` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_AMENITY` |

### `PL_VV_TRANS_SLV_TO_GLD_30M` (43/44 active)

| Source | Target | Mode | Active | Notebook |
|---|---|---|---:|---|
| `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` | `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_MULTI_LANG` |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_MULTI_LANG` |
| `lh_vv_silver.dbo.slv_pn_business_service_i18ns` | `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_MULTI_LANG` |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_enr_poi_destination` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_3p_poi_rating` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_3p_poi_review` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_3p_poi_media` | `lh_vv_silver.dbo.slv_poi_media_info` | `RECOMPUTE` | 1 | `NB_SLV_POI_MEDIA_INFO` |
| `lh_vv_silver.dbo.slv_pn_business_service_i18ns` | `lh_vv_silver.dbo.slv_poi_media_info` | `RECOMPUTE` | 1 | `NB_SLV_POI_MEDIA_INFO` |
| `lh_vv_silver.dbo.slv_pn_business_services` | `lh_vv_silver.dbo.slv_poi_media_info` | `RECOMPUTE` | 1 | `NB_SLV_POI_MEDIA_INFO` |
| `lh_vv_silver.dbo.slv_poi_media_info` | `lh_vv_gold.dbo.gld_srv_poi_media_gallery` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_MEDIA_GALLERY` |
| `lh_vv_silver.dbo.slv_enr_poi_review_multi_lang` | `lh_vv_gold.dbo.gld_srv_poi_review` | `RECOMPUTE` | 0 | `NB_GLD_SRV_POI_REVIEW` |
| `lh_vv_silver.dbo.slv_3p_poi_review` | `lh_vv_gold.dbo.gld_srv_poi_review` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_REVIEW` |
| `lh_vv_silver.dbo.slv_3p_poi_rating` | `lh_vv_gold.dbo.gld_srv_poi_review` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_REVIEW` |
| `lh_vv_silver.dbo.slv_poi_media_info` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_3p_poi_price` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_pn_products` | `lh_vv_silver.dbo.slv_pn_product_sale` | `RECOMPUTE` | 1 | `NB_SLV_PN_PRODUCT_SALE` |
| `lh_vv_silver.dbo.slv_pn_product_posts` | `lh_vv_silver.dbo.slv_pn_product_sale` | `RECOMPUTE` | 1 | `NB_SLV_PN_PRODUCT_SALE` |
| `lh_vv_silver.dbo.slv_pn_product_variants` | `lh_vv_silver.dbo.slv_pn_product_sale` | `RECOMPUTE` | 1 | `NB_SLV_PN_PRODUCT_SALE` |
| `lh_vv_silver.dbo.slv_pn_hotel_room_types` | `lh_vv_silver.dbo.slv_pn_hotel_room_offer` | `RECOMPUTE` | 1 | `NB_SLV_PN_HOTEL_ROOM_OFFER` |
| `lh_vv_silver.dbo.slv_pn_hotel_rate_plans` | `lh_vv_silver.dbo.slv_pn_hotel_rate_offer` | `RECOMPUTE` | 1 | `NB_SLV_PN_HOTEL_RATE_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_sale` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_hotel_room_offer` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_hotel_rate_offer` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_products` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_translations` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_variants` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_variant_translations` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_attributes` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_attribute_values` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_attribute_value_translations` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_posts` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_product_business_service_relation` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_hotel_room_types` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_pn_hotel_rate_plans` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_enr_poi_destination` | `lh_vv_gold.dbo.gld_srv_product_offer` | `RECOMPUTE` | 1 | `NB_GLD_SRV_PRODUCT_OFFER` |
| `lh_vv_silver.dbo.slv_3p_poi` | `lh_vv_gold.dbo.gld_srv_poi_review` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_REVIEW` |
| `lh_vv_silver.dbo.slv_3p_poi` | `lh_vv_silver.dbo.slv_poi_media_info` | `RECOMPUTE` | 1 | `NB_SLV_POI_MEDIA_INFO` |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_MULTI_LANG` |
| `lh_vv_silver.dbo.slv_poi_change_field_override` | `lh_vv_gold.dbo.gld_srv_poi_info` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_INFO` |
| `lh_vv_silver.dbo.slv_poi_change_field_override` | `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_MULTI_LANG` |
| `lh_vv_silver.dbo.slv_poi_change_field_override` | `lh_vv_gold.dbo.gld_srv_poi_media_gallery` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_MEDIA_GALLERY` |
| `lh_vv_silver.dbo.slv_poi_change_field_override` | `lh_vv_gold.dbo.gld_srv_poi_review` | `RECOMPUTE` | 1 | `NB_GLD_SRV_POI_REVIEW` |

## Extract Registry Inventory

| Source Group | Target Table | Keys | Columns |
|---|---|---|---:|
| `cms` | `slv_cms_blog` | `document_id, locale` | 14 |
| `cms` | `slv_cms_destination` | `document_id, locale` | 15 |
| `cms` | `slv_cms_news` | `document_id, locale` | 13 |
| `cms` | `slv_cms_promotion_article` | `document_id, locale` | 17 |
| `enrichment` | `slv_enr_poi_info_multi_lang` | `poi_id, lang` | 11 |
| `enrichment` | `slv_enr_poi_destination` | `p, o, i, _, i, d` | 23 |
| `partner` | `slv_pn_products` | `i, d` | 10 |
| `partner` | `slv_pn_product_translations` | `i, d` | 7 |
| `partner` | `slv_pn_product_attributes` | `i, d` | 8 |
| `partner` | `slv_pn_product_attribute_translations` | `i, d` | 6 |
| `partner` | `slv_pn_product_attribute_values` | `i, d` | 7 |
| `partner` | `slv_pn_product_attribute_value_translations` | `i, d` | 4 |
| `partner` | `slv_pn_product_variants` | `i, d` | 9 |
| `partner` | `slv_pn_product_variant_translations` | `i, d` | 6 |
| `partner` | `slv_pn_product_business_service_relation` | `i, d` | 5 |
| `partner` | `slv_pn_product_posts` | `i, d` | 19 |
| `partner` | `slv_pn_product_post_translations` | `i, d` | 15 |
| `partner` | `slv_pn_partners` | `i, d` | 30 |
| `partner` | `slv_pn_business_services` | `i, d` | 31 |
| `partner` | `slv_pn_business_locations` | `i, d` | 12 |
| `partner` | `slv_pn_hotel_room_types` | `i, d` | 25 |
| `partner` | `slv_pn_hotel_rate_plans` | `i, d` | 19 |
| `partner` | `slv_pn_business_service_i18ns` | `business_service_id, locale` | 12 |
| `partner` | `slv_pn_business_service_poi_link` | `i, d` | 6 |
| `partner` | `slv_pn_orders` | `i, d` | 13 |
| `partner` | `slv_pn_order_refs` | `i, d` | 11 |
| `partner` | `slv_pn_order_item_tickets` | `o, r, d, e, r, _, r, e, f, _, i, d` | 15 |
| `partner` | `slv_pn_order_item_hotels` | `o, r, d, e, r, _, i, d` | 12 |
| `partner` | `slv_pn_order_item_flights` | `o, r, d, e, r, _, i, d` | 22 |
| `third_party` | `slv_3p_poi` | `p, o, i, _, i, d` | 9 |
| `third_party` | `slv_3p_poi_address` | `p, o, i, _, i, d` | 11 |
| `third_party` | `slv_3p_poi_contact` | `p, o, i, _, i, d` | 4 |
| `third_party` | `slv_3p_poi_price` | `p, o, i, _, i, d` | 5 |
| `third_party` | `slv_3p_poi_opening_hours` | `p, o, i, _, i, d` | 4 |
| `third_party` | `slv_3p_poi_rating` | `p, o, i, _, i, d` | 3 |
| `third_party` | `slv_3p_poi_amenity` | `p, o, i, _, i, d` | 2 |
| `third_party` | `slv_3p_poi_review` | `r, e, v, i, e, w, _, i, d` | 7 |
| `third_party` | `slv_3p_poi_media` | `m, e, d, i, a, _, d, e, d, u, p, _, k, e, y` | 8 |
