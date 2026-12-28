from __future__ import annotations

import importlib
import json
import math
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from lakehouse.nodes.bronze import brz_copy_init_3rd_to_poi_raw_event as brz_copy
from lakehouse.nodes.bronze import brz_init_3rd_crawler_poi_stream as brz_init
from lakehouse.vsvn_core.catalog_apply.loader import load_catalog
from lakehouse.vsvn_core.catalog_apply.reconciler import plan_table_reconciliation
from tools.build_fabric import build_all_fabric_notebooks
from tools.check_invariants import check_inv_006_zero_prose_comments

ROOT = Path(__file__).resolve().parents[1]
SEED_MOD = importlib.import_module("lakehouse.migrations.20261217_01_seed_ref_poi_exclude_type")


def _sample_raw_payload(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "ChIJEYKTCNondTERAbSWd7LtfQc",
        "displayName": "Madame Lam",
        "formattedAddress": "10 Tran Ngoc Dien, An Khanh, Ho Chi Minh 700000, Viet Nam",
        "shortFormattedAddress": "10 Tran Ngoc Dien, An Khanh",
        "location": {"latitude": 10.8030526, "longitude": 106.7390035},
        "plusCode": {"globalCode": "7P28RP3Q+6J", "compoundCode": "RP3Q+6J"},
        "utcOffsetMinutes": 420,
        "businessStatus": "OPERATIONAL",
        "primaryType": "vietnamese_restaurant",
        "primaryTypeDisplayName": {"languageCode": "vi", "text": "Nha hang Viet Nam"},
        "types": ["vietnamese_restaurant", "restaurant", "point_of_interest", "establishment"],
        "rating": 4.8,
        "userRatingCount": 1793,
        "nationalPhoneNumber": "0703 226 262",
        "internationalPhoneNumber": "+84 703 226 262",
        "websiteUri": "https://madamelam.com/",
        "googleMapsUri": "https://maps.google.com/?cid=539848881120654337",
        "googleMapsLinks": {
            "directionsUri": "https://maps.google.com/dir",
            "photosUri": "https://maps.google.com/photos",
            "placeUri": "https://maps.google.com/place",
            "reviewsUri": "https://maps.google.com/reviews",
            "writeAReviewUri": "https://maps.google.com/write",
        },
        "regularOpeningHours": {
            "openNow": True,
            "periods": [
                {"open": {"day": 0, "hour": 7, "minute": 0}, "close": {"day": 0, "hour": 22, "minute": 0}}
            ],
            "weekdayDescriptions": ["Thu Hai: 07:00-22:00"],
        },
        "currentOpeningHours": {"openNow": True},
        "regularSecondaryOpeningHours": [],
        "currentSecondaryOpeningHours": [],
        "editorialSummary": {"languageCode": "vi", "text": "Am thuc Viet tinh te"},
        "addressComponents": [
            {"longText": "10", "shortText": "10", "types": ["street_number"]},
            {"longText": "Tran Ngoc Dien", "shortText": "Tran Ngoc Dien", "types": ["route"]},
            {"longText": "An Khanh", "shortText": "An Khanh", "types": ["sublocality_level_1"]},
            {"longText": "Ho Chi Minh", "shortText": "Ho Chi Minh", "types": ["administrative_area_level_1"]},
            {"longText": "Vietnam", "shortText": "VN", "types": ["country"]},
            {"longText": "700000", "shortText": "700000", "types": ["postal_code"]},
        ],
        "photos": [
            {
                "name": "places/ChIJEYKTCNondTERAbSWd7LtfQc/photos/scraper-01",
                "widthPx": 1600,
                "heightPx": 1200,
                "authorAttributions": [{"displayName": "Photographer A"}],
                "blob_url": "https://devvisitvnstsg01.blob.core.windows.net/data-collector/datacollector_media_ChIJEYKTCNondTERAbSWd7LtfQc_77489e551c56727fbb7660c8a09c5d32520b2aa1.jpg",
            },
            {
                "name": "places/ChIJEYKTCNondTERAbSWd7LtfQc/photos/scraper-02",
                "widthPx": 800,
                "heightPx": 600,
                "authorAttributions": [],
                "blob_url": "https://devvisitvnstsg01.blob.core.windows.net/data-collector/no_hex_suffix.jpg",
            },
        ],
        "reviews": [
            {
                "authorAttribution": {"displayName": "Reviewer 1"},
                "rating": 5,
                "text": {"text": "Great food", "languageCode": "en"},
                "publishTime": "2026-10-22T02:17:47.555331Z",
            }
        ],
        "servesBreakfast": True,
        "dineIn": True,
        "outdoorSeating": True,
        "accessibilityOptions": {"wheelchairAccessibleEntrance": True},
        "parkingOptions": {"freeStreetParking": True},
        "paymentOptions": {
            "acceptsCreditCards": True,
            "acceptsDebitCards": True,
            "acceptsNfc": True,
        },
        "routingSummaries": [],
        "x_scraper": {
            "complete_address": {
                "borough": "An Khanh",
                "street": "10 Tran Ngoc Dien",
                "city": "Ho Chi Minh",
                "country": "VN",
                "postal_code": "700000",
            }
        },
    }
    base.update(overrides)
    return base


def _sample_dict_rules() -> dict[str, dict[str, dict[str, list[tuple[str, str]]]]]:
    return {
        "f_n_b": {
            "gg_bool": {
                "outdoorSeating": [("space_and_services", "Outdoor Seating")],
                "dineIn": [("space_and_services", "Table Service")],
            },
            "gg_type": {"bar": [("specialty_tags", "Bar-Pub")]},
        },
        "accommodation": {
            "gg_bool": {
                "serves_meals": [("general_amenities", "Restaurant")],
                "freeStreetParking": [("general_amenities", "Free street parking")],
                "wheelchairAccessibleEntrance": [("accessibility", "Wheelchair Path")],
            },
            "gg_type": {"swimming_pool": [("general_amenities", "Swimming Pool")]},
        },
        "attraction": {
            "gg_bool": {"wheelchairAccessibleEntrance": [("facilities_and_services", "Wheelchair-accessible entrance")]},
            "gg_type": {"historical_landmark": [("specialty_tags", "History")]},
        },
        "shopping_n_retail": {
            "gg_bool": {"acceptsCreditCards": [("facilities_and_services", "Credit Card (Visa/Master)")]},
            "gg_type": {},
        },
    }


def _sample_dest_row() -> dict[str, Any]:
    return {
        "ward": "An Khanh",
        "district": None,
        "district_with_type": None,
        "city": "Ho Chi Minh",
        "old_ward_with_type": "Phuong Thao Dien",
        "old_district": "Thu Duc",
        "old_district_with_type": "Thanh pho Thu Duc",
        "old_city_with_type": "Thanh pho Ho Chi Minh",
        "old_formatted_address": "Phuong Thao Dien, Thanh pho Thu Duc, Thanh pho Ho Chi Minh",
        "formatted_address": "Phuong An Khanh, Thanh pho Ho Chi Minh",
        "lat": 10.8030526,
        "lng": 106.7390035,
        "country_code": None,
        "postal_code": None,
        "destination": json.dumps(
            [
                {
                    "id": "id-1",
                    "kind": "ADMIN_AREA",
                    "level": "ward",
                    "name": "Phuong An Khanh",
                    "slug": "phuong-an-khanh",
                    "status": "ACTIVE",
                    "strapi_document_id": "strapi-1",
                },
                {
                    "id": "id-2",
                    "kind": "ADMIN_AREA",
                    "level": "province",
                    "name": "Thanh pho Ho Chi Minh",
                    "slug": "tp-hcm",
                    "status": "ACTIVE",
                    "strapi_document_id": None,
                },
            ]
        ),
    }


def _sample_info_map() -> dict[str, dict[str, Any]]:
    exps = json.dumps([{"title": "T1", "keyword": "k1", "description": "D1"}])
    return {
        "vi": {
            "lang": "vi",
            "time_to_spend": '{"text":"20 tiếng","label":"Thời lượng"}',
            "best_time": '{"text":"Quanh năm","label":"Thời điểm"}',
            "cost": '{"text":"Từ 500,000đ","label":"Chi phí"}',
            "description": "Mo ta VI",
            "experience": exps,
            "translated_at": "2026-12-16 02:35:49.480089",
            "poi_name": "Madame Lam",
            "review_summary": "Tot VI",
        },
        "en": {
            "lang": "en",
            "time_to_spend": '{"text":"1 hour 15 minutes","label":"Duration"}',
            "best_time": '{"text":"Year round","label":"Best time"}',
            "cost": '{"text":"From 150,000 vnd","label":"Cost"}',
            "description": "Desc EN",
            "experience": exps,
            "translated_at": "2026-12-16 02:41:09.979661",
            "poi_name": "Madame Lam EN",
            "review_summary": "Good EN",
        },
        "ko": {
            "lang": "ko",
            "time_to_spend": '{"text":"20시간","label":"소요"}',
            "best_time": '{"text":"연중","label":"시기"}',
            "cost": '{"text":"500,000동부터","label":"비용"}',
            "description": "Desc KO",
            "experience": exps,
            "translated_at": "2026-12-16 02:38:04.441391",
            "poi_name": "Madame Lam KO",
            "review_summary": "Good KO",
        },
    }


def test_java_uuid_v3_matches_live_prod_samples_and_differs_from_silver_id() -> None:
    fixtures = [
        ("ChIJEYKTCNondTERAbSWd7LtfQc", "0cdeef4f-e939-35b8-b071-f56ce290ac8b"),
        ("ChIJLypGjTsvdTERqkhr30jg4Mg", "3287f2b0-dc35-3cdd-b605-9907c90e0848"),
        ("ChIJWewCLXwOQjERRkh9adZkWHY", "c2ee90fa-c645-3427-aedc-e71fe6216499"),
    ]
    for source_id, expected_prod_poi_id in fixtures:
        got_prod = brz_init.java_uuid_v3(f"GOOGLE{source_id}")
        got_copy = brz_copy.java_uuid_v3(f"GOOGLE{source_id}")
        got_silver = brz_init.silver_poi_id_of(source_id)
        assert got_prod == expected_prod_poi_id
        assert got_copy == expected_prod_poi_id
        assert got_silver != got_prod


def test_exclude_seed_parity_catalog_and_migration_lifecycle() -> None:
    assert SEED_MOD.EXCLUDE_TYPES == brz_init.EXCLUDE_TYPES
    assert len(brz_init.EXCLUDE_TYPES) == 30
    assert len(set(brz_init.EXCLUDE_TYPES)) == 30
    assert not (set(brz_init.EXCLUDE_TYPES) & brz_init.FORBIDDEN_GENERIC_TYPES)

    manifest = load_catalog(ROOT)
    spec = next(t for t in manifest.tables if t["fq"] == "lh_vv_silver.dbo.ref_poi_exclude_type")
    assert [c["name"] for c in spec["columns"]] == [
        "source_name",
        "exclude_type",
        "is_active",
        "description",
        "created_at",
        "updated_at",
    ]
    assert plan_table_reconciliation(spec, None).action == "CREATE_TABLE"
    assert (
        plan_table_reconciliation(spec, {c["name"]: c["spark_type"] for c in spec["columns"]}).action == "NOOP"
    )

    state: dict[str, Any] = {"exists": False, "rows": []}

    class _FakeRows:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def collect(self) -> list[dict[str, Any]]:
            return self._rows

    class _FakeSpark:
        def __init__(self) -> None:
            self.catalog = SimpleNamespace(tableExists=lambda fq: state["exists"])
            self.sql_log: list[str] = []

        def sql(self, query: str) -> _FakeRows:
            self.sql_log.append(query)
            q = query.strip().upper()
            if q.startswith("CREATE TABLE"):
                state["exists"] = True
                return _FakeRows([])
            if q.startswith("MERGE INTO"):
                existing_keys = {(r["s"], r["t"]) for r in state["rows"]}
                for t in SEED_MOD.EXCLUDE_TYPES:
                    if ("google", t) not in existing_keys:
                        state["rows"].append({"s": "google", "t": t, "is_active": True})
                return _FakeRows([])
            if q.startswith("SELECT "):
                if "WHERE " in q:
                    return _FakeRows([r for r in state["rows"] if r["s"] == "google" and r["is_active"]])
                return _FakeRows(list(state["rows"]))
            return _FakeRows([])

    fake = _FakeSpark()
    mig = SEED_MOD.build_migration(ROOT)
    plan = mig.plan_fn(fake)
    assert plan["exists"] is False
    assert len(plan["missing_to_insert"]) == 30
    assert state["exists"] is False

    mig.apply_fn(fake)
    merge_sql = next(q for q in fake.sql_log if q.startswith("MERGE INTO"))
    assert "WHEN NOT MATCHED THEN INSERT" in merge_sql
    assert "WHEN MATCHED" not in merge_sql
    assert mig.verify_fn(fake) == []

    state["rows"][0]["is_active"] = False
    mig.apply_fn(fake)
    assert state["rows"][0]["is_active"] is False
    errs = mig.verify_fn(fake)
    assert any("Deactivated expected types" in e for e in errs)

    state["rows"][0]["is_active"] = True
    state["rows"].append({"s": "google", "t": "unexpected_extra", "is_active": True})
    assert any("Unexpected extra" in e for e in mig.verify_fn(fake))


def test_null_safe_exclusion_matching_and_karaoke_bar_preserved() -> None:
    excl = frozenset(brz_init.EXCLUDE_TYPES)
    assert brz_init.classify_exclusion(None, ["restaurant", "point_of_interest"], excl) == ("none", [])
    assert brz_init.is_excluded_poi(None, ["restaurant"], excl) is False
    assert brz_init.classify_exclusion("karaoke_bar", ["karaoke_bar", "bar"], excl) == ("none", [])
    assert brz_init.classify_exclusion("video_karaoke", ["video_karaoke"], excl) == ("none", [])
    assert brz_init.classify_exclusion("  KARAOKE ", ["restaurant"], excl) == ("primary_only", ["karaoke"])
    assert brz_init.classify_exclusion("hotel", ["gym", "lodging"], excl) == ("types_only", ["gym"])
    assert brz_init.classify_exclusion("gym", ["gym", "sports_club"], excl) == ("both", ["gym", "sports_club"])


def test_full_payload_33_keys_null_retention_and_determinism() -> None:
    raw = json.dumps(_sample_raw_payload())
    rules = _sample_dict_rules()
    dest = _sample_dest_row()
    info = _sample_info_map()

    out1 = brz_init.build_prod_normalized_payload(
        raw,
        "ChIJEYKTCNondTERAbSWd7LtfQc",
        "2026-12-10T16:07:39.247222695Z",
        "vi",
        "f_n_b",
        "Vietnamese",
        dest,
        info,
        rules,
    )
    out2 = brz_init.build_prod_normalized_payload(
        raw,
        "ChIJEYKTCNondTERAbSWd7LtfQc",
        "2026-12-10T16:07:39.247222695Z",
        "vi",
        "f_n_b",
        "Vietnamese",
        dest,
        info,
        rules,
    )
    assert out1 == out2
    doc = json.loads(out1)
    assert tuple(doc.keys()) == brz_init.REQUIRED_PAYLOAD_KEYS
    assert "raw_data" not in doc
    for null_key in (
        "slug",
        "slug_history",
        "partner_id",
        "accommodation_type",
        "awards",
        "policies",
        "star_rating",
        "poi_content",
        "poi_amenity_schema",
        "price_level",
        "poi_price",
    ):
        assert null_key in doc and doc[null_key] is None
    assert doc["poi_amenity"]["ext_attributes"]["editorial_summary"] == "Am thuc Viet tinh te"

    assert doc["poi_id"] == "0cdeef4f-e939-35b8-b071-f56ce290ac8b"
    assert doc["source"] == "GOOGLE"
    assert doc["operating_status"] == "operational"
    assert doc["poi_name_normalized"] == "madame lam"

    raw_dict_display = _sample_raw_payload(
        displayName={"text": "Madame Lam Dict", "languageCode": "vi"},
        primaryTypeDisplayName="Quan an",
    )
    doc_dict_display = json.loads(
        brz_init.build_prod_normalized_payload(
            json.dumps(raw_dict_display),
            "ChIJEYKTCNondTERAbSWd7LtfQc",
            "2026-12-10T16:07:39.247222695Z",
            "vi",
            None,
            None,
            None,
            None,
            rules,
        )
    )
    assert doc_dict_display["poi_name"] == "Madame Lam Dict"
    assert doc_dict_display["poi_amenity"]["ext_attributes"]["primary_type_display"] == "Quan an"
    assert doc_dict_display["business_sector"] == "other"
    assert doc_dict_display["business_category"] is None
    assert doc_dict_display["extra_info"] == {}

    with pytest.raises(ValueError):
        brz_init.build_prod_normalized_payload(
            json.dumps(_sample_raw_payload(rating=math.nan)),
            "ChIJEYKTCNondTERAbSWd7LtfQc",
            "2026-12-10T16:07:39.247222695Z",
            "vi",
            "f_n_b",
            "Vietnamese",
            None,
            None,
            rules,
        )


def test_poi_address_media_hours_and_ext_attributes_contracts() -> None:
    src = _sample_raw_payload()
    addr = brz_init.build_poi_address(src, _sample_dest_row())
    assert len(addr) == 22
    assert addr["district"] == "Thanh pho Thu Duc"
    assert addr["address_viet_map"] == "Phuong An Khanh, Thanh pho Ho Chi Minh"
    assert addr["vietmap_status"] is None
    assert addr["vietmap_message"] is None
    assert addr["timezone"] == "Asia/Ho_Chi_Minh"
    assert len(addr["destination_extra_infos"]) == 2
    assert addr["destination_extra_infos"][0] == {
        "destinationId": "id-1",
        "kind": "ADMIN_AREA",
        "level": "ward",
        "name": "Phuong An Khanh",
        "status": "ACTIVE",
        "strapiDestinationIds": "strapi-1",
    }
    assert addr["destination_extra_infos"][1]["strapiDestinationIds"] is None

    addr_no_dest = brz_init.build_poi_address(src, None)
    assert len(addr_no_dest) == 21
    assert "destination_extra_infos" not in addr_no_dest
    assert addr_no_dest["address_viet_map"] is None

    media = brz_init.build_poi_media(src)
    assert len(media) == 2
    assert len(media[0]) == 16
    assert media[0]["media_id"] == "77489e551c56727fbb7660c8a09c5d32520b2aa1"
    assert media[0]["original_url"] == media[0]["photo_api_uri"]
    assert media[0]["thumbnail_url"] is None
    assert media[0]["category"] == "exterior"
    assert media[0]["is_blessed"] is True
    assert media[0]["width_px"] == 1600 and media[0]["height_px"] == 1200
    assert media[0]["file_size_bytes"] is None
    assert media[1]["is_blessed"] is False
    assert len(media[1]["media_id"]) == 40

    hours_24_7 = brz_init.build_poi_opening_hours(
        _sample_raw_payload(regularOpeningHours={"openNow": True, "periods": [{"open": {"day": 0, "hour": 0, "minute": 0}}]})
    )
    assert hours_24_7 is not None and hours_24_7["is_24_7"] is True
    assert hours_24_7["periods"][0]["close_day"] is None

    with pytest.raises(ValueError, match="secondary"):
        brz_init.build_poi_opening_hours(_sample_raw_payload(regularSecondaryOpeningHours=[{"periods": []}]))

    ext = brz_init.build_ext_attributes(_sample_raw_payload(websiteUri=None, allowsDogs=None))
    assert set(ext).issubset(set(brz_init.EXT_ATTRIBUTES_KEYS))
    assert "websiteUri" not in ext
    assert "allowsDogs" not in ext
    assert ext["dineIn"] == "true"
    assert ext["google_types_count"] == "4"
    assert all(isinstance(v, str) for v in ext.values())


def test_facilities_and_amenity_schema_option_b_across_sectors() -> None:
    rules = _sample_dict_rules()
    src = _sample_raw_payload(
        types=["restaurant", "bar", "swimming_pool", "electric_vehicle_charging_station"],
        evChargeOptions={"connectorCount": 2},
    )

    fac_fnb, sch_fnb = brz_init.build_facilities_and_amenity_schema(src, "f_n_b", "Vietnamese", rules)
    assert list(sch_fnb.keys()) == ["facilities"]
    assert sch_fnb["facilities"] == fac_fnb
    assert fac_fnb["main_cuisine"]["enum"] == ["Vietnamese"]
    assert fac_fnb["specialty_tags"]["enum"] == ["Bar-Pub"]
    assert fac_fnb["space_and_services"]["enum"] == ["Outdoor Seating", "Table Service"]
    assert fac_fnb["additional_amenities"]["enum"] == ["Credit Card", "E-Wallet"]

    fac_acc, sch_acc = brz_init.build_facilities_and_amenity_schema(src, "accommodation", "Hotel", rules)
    assert list(sch_acc.keys()) == ["facilities"]
    assert "Restaurant" in fac_acc["general_amenities"]["enum"]
    assert "Swimming Pool" in fac_acc["general_amenities"]["enum"]
    assert fac_acc["accessibility"]["enum"] == ["Wheelchair Path"]
    assert fac_acc["additional_amenities"]["enum"] == ["Credit Card", "E-Wallet"]

    fac_shop, sch_shop = brz_init.build_facilities_and_amenity_schema(src, "shopping_n_retail", "Mall-Supermarket", rules)
    assert list(sch_shop.keys()) == ["store_profile"]
    assert fac_shop["facilities_and_services"]["enum"] == ["Credit Card (Visa/Master)"]

    fac_spa, sch_spa = brz_init.build_facilities_and_amenity_schema(src, "spa_n_wellness", "Day Spa", rules)
    assert list(sch_spa.keys()) == ["center_profile"]
    assert fac_spa["amenities"]["enum"] == [
        "Credit Card",
        "Debit Card",
        "E-Wallet",
        "EV Charging Station",
        "Parking",
        "Wheelchair Accessible",
    ]

    fac_pub, sch_pub = brz_init.build_facilities_and_amenity_schema(src, "public_poi", "Airport", rules)
    assert list(sch_pub.keys()) == ["facilities"]
    assert len(fac_pub["amenities"]["enum"]) == 6

    fac_vr, _ = brz_init.build_facilities_and_amenity_schema(src, "vehicle_rental", "Self-drive Car Rental", rules)
    assert fac_vr["business_type"]["enum"] == ["Self-drive Car Rental"]
    assert fac_vr["additional_amenities"]["enum"] == ["Credit Card", "E-Wallet"]


def test_extra_info_parsers_and_i16_domain_gates() -> None:
    src = _sample_raw_payload()
    addr = brz_init.build_poi_address(src, _sample_dest_row())
    sid = "ChIJEYKTCNondTERAbSWd7LtfQc"
    spid = brz_init.silver_poi_id_of(sid)

    ei = brz_init.build_extra_info(src, sid, spid, "f_n_b", addr, _sample_info_map())
    assert set(ei.keys()) == {"enrichment", "enrichmentSiblings"}
    assert set(ei["enrichmentSiblings"].keys()) == {"en", "ko"}
    for block in (ei["enrichment"], ei["enrichmentSiblings"]["en"], ei["enrichmentSiblings"]["ko"]):
        assert tuple(block.keys()) == brz_init.EXTRA_INFO_KEYS
        assert block["reviews"] == []
        assert block["needsManualReview"] is False
        assert block["modelName"] is None

    assert ei["enrichment"]["timeToSpendMinutes"] == 1200
    assert ei["enrichment"]["timeToSpend"] == "1200"
    assert ei["enrichment"]["costVnd"] == 500000
    assert ei["enrichment"]["bestTime"] == {"type": "all_year", "fromMonth": None, "toMonth": None, "value": "all"}
    assert ei["enrichmentSiblings"]["en"]["timeToSpendMinutes"] == 75
    assert ei["enrichmentSiblings"]["en"]["costVnd"] == 150000
    assert ei["enrichmentSiblings"]["ko"]["timeToSpendMinutes"] == 1200

    assert brz_init.parse_best_time('{"text":"Tháng 11 - Tháng 3"}') == {
        "type": "month_range",
        "fromMonth": 11,
        "toMonth": 3,
        "value": "11-3",
    }
    assert brz_init.parse_best_time('{"text":"Th\\u00e1ng 11 - Th\\u00e1ng 3","label":"Top 1"}') == {
        "type": "month_range",
        "fromMonth": 11,
        "toMonth": 3,
        "value": "11-3",
    }
    assert brz_init.parse_best_time('{"text":"November - April"}') == {
        "type": "month_range",
        "fromMonth": 11,
        "toMonth": 4,
        "value": "11-4",
    }
    assert brz_init.parse_best_time('{"text":"March - March"}') == {
        "type": "month_range",
        "fromMonth": 3,
        "toMonth": 3,
        "value": "3-3",
    }
    assert brz_init.parse_best_time('{"text":"11월 - 4월"}') == {
        "type": "month_range",
        "fromMonth": 11,
        "toMonth": 4,
        "value": "11-4",
    }
    assert brz_init.parse_best_time('{"text":"December - January"}') == {
        "type": "month_range",
        "fromMonth": 12,
        "toMonth": 1,
        "value": "12-1",
    }
    assert brz_init.parse_cost_vnd('{"text":"Miễn phí"}') == 0
    assert brz_init.parse_cost_vnd('{"text":"Từ 2 triệu"}') is None
    assert brz_init.parse_cost_vnd('{"text":"T\\u1eeb 2 tri\\u1ec7u","label":"500"}') is None
    assert brz_init.parse_cost_vnd('{"text":"Khoảng 150k"}') is None
    assert brz_init.parse_cost_vnd('{"text":null,"is_free":false,"min":100}') is None
    assert brz_init.parse_cost_vnd('{"text":"500.000đ","label":"Cost (k)"}') == 500000
    assert brz_init.parse_time_to_spend_minutes('{"text":"unparseable"}') is None
    assert brz_init.parse_time_to_spend_minutes('{"text":"100 hectares"}') is None
    assert brz_init._parse_experiences("   ") == []
    assert brz_init.build_destination_extra_infos({"destination": "   "}) is None
    assert brz_init._format_iso_utc("2026-12-10 07:00:00+07:00") == "2026-12-10T00:00:00Z"

    with pytest.raises(ValueError, match="best_time"):
        brz_init.parse_best_time('{"text":"Mùa khô"}')
    with pytest.raises(ValueError, match="best_time"):
        brz_init.parse_best_time('{"text":null,"label":"Month 1-2"}')
    with pytest.raises(ValueError, match="businessStatus"):
        brz_init.map_operating_status("CLOSED_PERMANENTLY")
    with pytest.raises(ValueError, match="p_crawled_after"):
        brz_init.validate_crawled_after("not-a-timestamp")

    counters = brz_init.collect_loss_counters(
        json.dumps(_sample_raw_payload()),
        {
            "vi": {"time_to_spend": '{"text":"unparseable"}', "cost": '{"text":"Khoảng 150k"}'},
        },
    )
    assert counters == {
        "unparsed_time_cnt": 1,
        "unparsed_cost_cnt": 1,
        "missing_vi": 0,
        "missing_en": 1,
        "missing_ko": 1,
        "media_sha1_fallback_cnt": 1,
    }


def test_staging_and_prod_copy_guards_merge_sql_and_fabric_build(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="ALLOWED_STAGING_TARGETS"):
        brz_init.validate_init_params(
            "RUN",
            "true",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_prd_batch",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_3rd_crawler_poi_stream",
            "poi_raw_event",
            "poi_raw_event",
        )

    stg_sql = brz_init.build_staging_merge_sql("`t`", "`v`")
    assert "WHEN MATCHED AND (" in stg_sql
    assert "<=>" in stg_sql
    diff_section = stg_sql.split("WHEN MATCHED AND (", 1)[1].split(") THEN UPDATE SET", 1)[0]
    assert "crawled_at" not in diff_section
    assert "ingested_date" not in diff_section
    assert "t.`crawled_at` = s.`crawled_at`" in stg_sql
    assert "t.`ingested_date` = s.`ingested_date`" in stg_sql
    assert "WHEN NOT MATCHED THEN INSERT" in stg_sql
    assert "WHEN NOT MATCHED BY SOURCE THEN DELETE" in stg_sql

    dry_cfg = brz_copy.validate_copy_params(
        "DRY_RUN",
        "false",
        "",
        "sgr_visitvn_dev",
        "sgr_visitvn_prd_batch",
        "sgr_visitvn_dev",
        "lh_vv_bronze",
        "lh_vv_silver",
        "dbo",
        "brz_init_prd_3rd_crawler_poi_stream",
        "poi_raw_event",
        target_env="prd",
    )
    assert dry_cfg["mode"] == "DRY_RUN"
    assert dry_cfg["target_env"] == "prd"

    with pytest.raises(PermissionError, match="p_allow_prod_write"):
        brz_copy.validate_copy_params(
            "RUN",
            "false",
            "3",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_prd_3rd_crawler_poi_stream",
            "poi_raw_event",
            target_env="prd",
        )
    with pytest.raises(ValueError, match="p_pin_src_version"):
        brz_copy.validate_copy_params(
            "RUN",
            "true",
            "",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_prd_3rd_crawler_poi_stream",
            "poi_raw_event",
            target_env="prd",
        )

    valid_sha = "a" * 64
    with pytest.raises(ValueError, match="p_expected_pairs_sha256"):
        brz_copy.validate_copy_params(
            "RUN",
            "true",
            "3",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_prd_3rd_crawler_poi_stream",
            "poi_raw_event",
            "",
            target_env="prd",
        )

    run_zero_cfg = brz_copy.validate_copy_params(
        "RUN",
        "true",
        0,
        "sgr_visitvn_dev",
        "sgr_visitvn_prd_batch",
        "sgr_visitvn_dev",
        "lh_vv_bronze",
        "lh_vv_silver",
        "dbo",
        "brz_init_prd_3rd_crawler_poi_stream",
        "poi_raw_event",
        valid_sha,
        target_env="prd",
    )
    assert run_zero_cfg["pin_src_version"] == 0
    assert run_zero_cfg["expected_pairs_sha256"] == valid_sha

    with pytest.raises(ValueError, match="ALLOWED_PROD_TARGETS"):
        brz_copy.validate_copy_params(
            "RUN",
            "true",
            "3",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_prd_3rd_crawler_poi_stream",
            "other_prod_table",
            valid_sha,
            target_env="prd",
        )
    with pytest.raises(ValueError, match="p_expected_pairs_sha256"):
        brz_copy.validate_copy_params(
            "RUN",
            "true",
            "3",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_prd_3rd_crawler_poi_stream",
            "poi_raw_event",
            "bad-sha",
            target_env="prd",
        )
    dev_rehearsal_cfg = brz_copy.validate_copy_params(
        "RUN",
        "true",
        "1",
        "sgr_visitvn_dev",
        "sgr_visitvn_dev",
        "sgr_visitvn_dev",
        "lh_vv_bronze",
        "lh_vv_silver",
        "dbo",
        "brz_init_3rd_crawler_poi_stream",
        "poi_raw_event",
        valid_sha,
        target_env="dev",
    )
    assert dev_rehearsal_cfg["trg_fq"] == "`sgr_visitvn_dev`.`lh_vv_bronze`.`dbo`.`poi_raw_event`"

    with pytest.raises(ValueError, match="ASCII"):
        brz_copy.validate_copy_params(
            "RUN",
            "true",
            "\u0663",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_prd_3rd_crawler_poi_stream",
            "poi_raw_event",
            valid_sha,
            target_env="prd",
        )

    with pytest.raises(ValueError, match="ALLOWED_MANIFEST_SOURCES"):
        brz_copy.validate_copy_params(
            "RUN",
            "true",
            "3",
            "other_dev_ws",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_prd_3rd_crawler_poi_stream",
            "poi_raw_event",
            valid_sha,
            target_env="prd",
        )

    assert set(brz_copy.EXPECTED_EXCLUDE_TYPES) == set(SEED_MOD.EXCLUDE_TYPES)

    copy_sql = brz_copy.build_insert_only_merge_sql("`prod`", "`v`")
    assert "WHEN NOT MATCHED THEN INSERT" in copy_sql
    assert "WHEN MATCHED" not in copy_sql
    assert "DELETE" not in copy_sql

    ver_m, m_metrics = brz_copy.validate_post_merge_history(
        [
            {"version": 12, "operation": "OPTIMIZE", "operationMetrics": {}},
            {"version": 11, "operation": "MERGE", "operationMetrics": {"numTargetRowsInserted": "42"}},
            {"version": 10, "operation": "WRITE", "operationMetrics": {}},
        ],
        trg_version_before=10,
        expected_inserted_cnt=42,
    )
    assert ver_m == 11
    assert m_metrics["numTargetRowsInserted"] == "42"
    with pytest.raises(RuntimeError, match="concurrent"):
        brz_copy.validate_post_merge_history(
            [
                {"version": 12, "operation": "WRITE", "operationMetrics": {}},
                {"version": 11, "operation": "MERGE", "operationMetrics": {"numTargetRowsInserted": "42"}},
            ],
            trg_version_before=10,
            expected_inserted_cnt=42,
        )
    with pytest.raises(RuntimeError, match="inserted_cnt"):
        brz_copy.validate_post_merge_history(
            [{"version": 11, "operation": "MERGE", "operationMetrics": {"numTargetRowsInserted": "41"}}],
            trg_version_before=10,
            expected_inserted_cnt=42,
        )

    init_src = (ROOT / "lakehouse" / "nodes" / "bronze" / "brz_init_3rd_crawler_poi_stream.py").read_text(
        encoding="utf-8"
    )
    ts_idx = init_src.index('F.to_timestamp("crawled_at").desc()')
    ev_idx = init_src.index('F.col("event_id").desc()')
    raw_idx = init_src.index('F.col("crawled_at").desc()')
    assert ts_idx < ev_idx < raw_idx
    assert "WHEN NOT MATCHED THEN INSERT" in copy_sql
    assert "WHEN MATCHED" not in copy_sql
    assert "DELETE" not in copy_sql

    assert set(brz_copy.EXPECTED_EXCLUDE_TYPES) == set(brz_init.EXCLUDE_TYPES)
    h1 = brz_copy.compute_pairs_sha256([("b", "e2"), ("a", "e1")])
    h2 = brz_copy.compute_pairs_sha256([("a", "e1"), ("b", "e2")])
    assert h1 == h2

    from datetime import datetime, timedelta, timezone

    tz_vn = timezone(timedelta(hours=7))
    sample_dt = datetime(2026, 12, 18, 9, 30, 5, 123456, tzinfo=tz_vn)
    assert brz_init.format_run_timestamps(sample_dt) == ("2026-12-18T02:30:05.123456Z", "2026-12-18")
    assert brz_copy.format_run_timestamps(sample_dt) == ("2026-12-18T02:30:05.123456Z", "2026-12-18")
    naive_dt = datetime(2026, 12, 18, 2, 30, 5, 123456)
    assert brz_init.format_run_timestamps(naive_dt) == ("2026-12-18T02:30:05.123456Z", "2026-12-18")
    cur_ts, cur_date = brz_copy.format_run_timestamps()
    assert cur_ts.endswith("Z") and len(cur_date) == 10 and cur_ts.startswith(cur_date)

    built = build_all_fabric_notebooks(ROOT, out_dir=tmp_path)
    names = {p.name for p in built}
    assert {
        "NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM.ipynb",
        "NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT.ipynb",
    }.issubset(names)
    for nb_name in ("NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM.ipynb", "NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT.ipynb"):
        doc = json.loads((tmp_path / nb_name).read_text(encoding="utf-8"))
        assert doc["metadata"]["kernelspec"]["name"] == "synapse_pyspark"
        assert any("parameters" in (c.get("metadata", {}).get("tags") or []) for c in doc["cells"])

    assert check_inv_006_zero_prose_comments(ROOT) == []


def test_multi_env_binding_and_dest_map_source_resolution() -> None:
    expected = {
        "dev": ("sgr_visitvn_dev", "brz_init_3rd_crawler_poi_stream"),
        "stg": ("sgr_visitvn_stg", "brz_init_stg_3rd_crawler_poi_stream"),
        "prd": ("sgr_visitvn_prd_batch", "brz_init_prd_3rd_crawler_poi_stream"),
    }
    valid_sha = "b" * 64
    for env, (ws, stg_tbl) in expected.items():
        init_cfg = brz_init.validate_init_params(
            "DRY_RUN",
            "false",
            "sgr_visitvn_dev",
            "",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_3rd_crawler_poi_stream",
            "poi_raw_event",
            "",
            target_env=env,
        )
        assert init_cfg["target_env"] == env
        assert init_cfg["prod_fq"] == f"`{ws}`.`lh_vv_bronze`.`dbo`.`poi_raw_event`"
        assert init_cfg["trg_fq"] == f"`sgr_visitvn_dev`.`lh_vv_bronze`.`dbo`.`{stg_tbl}`"
        if env == "dev":
            assert init_cfg["dest_map_kind"] is None
            assert init_cfg["dest_map_source"] is None
        else:
            assert init_cfg["dest_map_kind"] == "csv"
            assert init_cfg["dest_map_source"].endswith("/Files/mapping/destination_env_mapping.csv")

        copy_cfg = brz_copy.validate_copy_params(
            "RUN",
            "true",
            "2",
            "sgr_visitvn_dev",
            "",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "",
            "poi_raw_event",
            valid_sha,
            target_env=env,
        )
        assert copy_cfg["target_env"] == env
        assert copy_cfg["src_fq"] == f"`sgr_visitvn_dev`.`lh_vv_bronze`.`dbo`.`{stg_tbl}`"
        assert copy_cfg["trg_fq"] == f"`{ws}`.`lh_vv_bronze`.`dbo`.`poi_raw_event`"

    with pytest.raises(ValueError, match="p_target_env"):
        brz_init.validate_init_params(
            "DRY_RUN",
            "false",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_3rd_crawler_poi_stream",
            "poi_raw_event",
            "brz_init_stg_3rd_crawler_poi_stream",
            target_env="stg",
        )
    with pytest.raises(ValueError, match="p_target_env"):
        brz_init.validate_init_params(
            "DRY_RUN",
            "false",
            "sgr_visitvn_dev",
            "sgr_visitvn_stg",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_3rd_crawler_poi_stream",
            "poi_raw_event",
            "brz_init_3rd_crawler_poi_stream",
            target_env="stg",
        )
    with pytest.raises(ValueError, match="p_target_env"):
        brz_copy.validate_copy_params(
            "DRY_RUN",
            "false",
            "",
            "sgr_visitvn_dev",
            "sgr_visitvn_prd_batch",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_stg_3rd_crawler_poi_stream",
            "poi_raw_event",
            target_env="prd",
        )
    with pytest.raises(ValueError, match="p_target_env"):
        brz_copy.validate_copy_params(
            "DRY_RUN",
            "false",
            "",
            "sgr_visitvn_dev",
            "sgr_visitvn_stg",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_init_3rd_crawler_poi_stream",
            "poi_raw_event",
            target_env="stg",
        )

    assert brz_init.resolve_dest_map_source(
        "sgr_visitvn_dev.lh_vv_silver.dbo.ref_destination_env_mapping",
        "stg",
        "sgr_visitvn_dev",
        "lh_vv_bronze",
        "lh_vv_silver",
    ) == ("table", "`sgr_visitvn_dev`.`lh_vv_silver`.`dbo`.`ref_destination_env_mapping`")
    assert brz_init.resolve_dest_map_source(
        "Files/custom/dest_map.csv",
        "prd",
        "sgr_visitvn_dev",
        "lh_vv_bronze",
        "lh_vv_silver",
    ) == (
        "csv",
        "abfss://sgr_visitvn_dev@onelake.dfs.fabric.microsoft.com/lh_vv_bronze.Lakehouse/Files/custom/dest_map.csv",
    )
    with pytest.raises(ValueError, match="Unsafe path"):
        brz_init.resolve_dest_map_source("Files/../secret.csv", "stg", "sgr_visitvn_dev", "lh_vv_bronze", "lh_vv_silver")
    with pytest.raises(ValueError, match="Unsafe path"):
        brz_init.resolve_dest_map_source("Files/%2e%2e/secret.csv", "stg", "sgr_visitvn_dev", "lh_vv_bronze", "lh_vv_silver")
    with pytest.raises(ValueError, match="Invalid relative CSV"):
        brz_init.resolve_dest_map_source("Files/mapping", "stg", "sgr_visitvn_dev", "lh_vv_bronze", "lh_vv_silver")
    with pytest.raises(ValueError, match="outside allowed OneLake Files CSV scope"):
        brz_init.resolve_dest_map_source(
            "abfss://other_ws@onelake.dfs.fabric.microsoft.com/lh_vv_bronze.Lakehouse/Files/a.csv",
            "stg",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
        )
    with pytest.raises(ValueError, match="outside allowed source lakehouse scope"):
        brz_init.resolve_dest_map_source(
            "sgr_visitvn_prd_batch.lh_vv_bronze.dbo.ref_dest",
            "stg",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
        )
    with pytest.raises(ValueError, match="Source workspace"):
        brz_init.validate_init_params(
            "DRY_RUN",
            "false",
            "sgr_visitvn_prd_batch",
            "",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_3rd_crawler_poi_stream",
            "poi_raw_event",
            "",
            target_env="stg",
        )
    with pytest.raises(ValueError, match="Anti-join target table"):
        brz_init.validate_init_params(
            "DRY_RUN",
            "false",
            "sgr_visitvn_dev",
            "",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_3rd_crawler_poi_stream",
            "brz_3rd_crawler_poi_stream",
            "",
            target_env="stg",
        )
    with pytest.raises(ValueError, match="Reference source"):
        brz_copy.validate_copy_params(
            "DRY_RUN",
            "false",
            "",
            "sgr_visitvn_dev",
            "",
            "sgr_visitvn_stg",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "",
            "poi_raw_event",
            target_env="stg",
        )
    with pytest.raises(ValueError, match="Reference source"):
        brz_copy.validate_copy_params(
            "DRY_RUN",
            "false",
            "",
            "sgr_visitvn_dev",
            "",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "other_silver_lh",
            "dbo",
            "",
            "poi_raw_event",
            target_env="stg",
        )


def test_blob_url_rewrite_media_id_invariance_and_copy_host_guard() -> None:
    dev_url = "https://devvisitvnstsg01.blob.core.windows.net/data-collector/media_abc_77489e551c56727fbb7660c8a09c5d32520b2aa1.jpg?sv=2024#frag1"
    assert brz_init.rewrite_blob_url(dev_url, "dev") == dev_url
    assert brz_init.rewrite_blob_url(dev_url, "stg") == (
        "https://stgvisitvnstsg01.blob.core.windows.net/data-collector/media_abc_77489e551c56727fbb7660c8a09c5d32520b2aa1.jpg?sv=2024#frag1"
    )
    assert brz_init.rewrite_blob_url(dev_url, "prd") == (
        "https://prdvisitvnstsg01.blob.core.windows.net/data-collector/media_abc_77489e551c56727fbb7660c8a09c5d32520b2aa1.jpg?sv=2024#frag1"
    )
    assert brz_init.rewrite_blob_url("http://DEVVISITVNSTSG01.blob.core.windows.net/c/p.jpg", "stg") == (
        "https://stgvisitvnstsg01.blob.core.windows.net/c/p.jpg"
    )
    assert brz_init.rewrite_blob_url("https://stgvisitvnstsg01.blob.core.windows.net/c/p.jpg", "stg") == (
        "https://stgvisitvnstsg01.blob.core.windows.net/c/p.jpg"
    )
    assert brz_init.rewrite_blob_url(None, "stg") is None
    assert brz_init.rewrite_blob_url("   ", "prd") is None
    with pytest.raises(ValueError, match="Unexpected blob_url host"):
        brz_init.rewrite_blob_url("https://evil.example.com/a.jpg?sig=secret", "stg")
    with pytest.raises(ValueError, match="Unexpected blob_url host"):
        brz_init.rewrite_blob_url("https://devvisitvnstsg01.blob.core.windows.net:443/a.jpg", "stg")
    with pytest.raises(ValueError, match="Unexpected blob_url host"):
        brz_init.rewrite_blob_url("https://user@devvisitvnstsg01.blob.core.windows.net/a.jpg", "stg")
    with pytest.raises(ValueError, match="Unexpected blob_url host") as exc_info:
        brz_init.rewrite_blob_url("https://evil.example.com/a.jpg?sig=topsecret#f", "stg")
    assert "topsecret" not in str(exc_info.value)

    raw_src = _sample_raw_payload(
        photos=[
            {
                "name": None,
                "widthPx": 800,
                "heightPx": 600,
                "authorAttributions": [],
                "blob_url": "https://devvisitvnstsg01.blob.core.windows.net/data-collector/no_hex_fallback.jpg",
            }
        ]
    )
    dev_media = brz_init.build_poi_media(raw_src, target_env="dev")
    stg_media = brz_init.build_poi_media(raw_src, target_env="stg")
    prd_media = brz_init.build_poi_media(raw_src, target_env="prd")
    assert dev_media[0]["media_id"] == stg_media[0]["media_id"] == prd_media[0]["media_id"]
    assert stg_media[0]["blob_url"] == "https://stgvisitvnstsg01.blob.core.windows.net/data-collector/no_hex_fallback.jpg"
    assert prd_media[0]["blob_url"] == "https://prdvisitvnstsg01.blob.core.windows.net/data-collector/no_hex_fallback.jpg"

    assert brz_copy.validate_blob_url_for_env(stg_media[0]["blob_url"], "stg") == ""
    assert brz_copy.validate_blob_url_for_env(prd_media[0]["blob_url"], "prd") == ""
    assert brz_copy.validate_blob_url_for_env(dev_url, "dev") == ""
    assert "blob_url_host_mismatch" in brz_copy.validate_blob_url_for_env(dev_url, "stg")
    assert "blob_url_host_mismatch" in brz_copy.validate_blob_url_for_env(stg_media[0]["blob_url"], "prd")
    assert "blob_url_cross_env_leak" in brz_copy.validate_blob_url_for_env(stg_media[0]["blob_url"], "dev")

    assert brz_init.validate_blob_url_for_env(stg_media[0]["blob_url"], "stg") == ""
    assert brz_init.validate_blob_url_for_env(prd_media[0]["blob_url"], "prd") == ""
    assert brz_init.validate_blob_url_for_env(dev_url, "dev") == ""
    assert "blob_url_host_mismatch" in brz_init.validate_blob_url_for_env(dev_url, "stg")
    assert "blob_url_cross_env_leak" in brz_init.validate_blob_url_for_env(stg_media[0]["blob_url"], "dev")
    assert brz_init.rewrite_blob_url("https://devvisitvnstsg01.blob.core.windows.net/c/p.jpg?", "stg") == (
        "https://stgvisitvnstsg01.blob.core.windows.net/c/p.jpg"
    )


def test_destination_env_mapping_seed_and_fail_fast_remapping() -> None:
    import csv

    csv_path = ROOT / "catalog" / "seeds" / "destination_env_mapping.csv"
    assert csv_path.is_file()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    stg_map, stg_stats = brz_init.parse_dest_env_mapping_rows(csv_rows, "stg")
    assert stg_stats["total_rows"] == 3361
    assert stg_stats["ready_rows"] == 3361
    assert stg_stats["strapi_ready_rows"] == 3361
    assert stg_stats["empty_dest_rows"] == 0
    prd_map, prd_stats = brz_init.parse_dest_env_mapping_rows(csv_rows, "prd")
    assert prd_stats["total_rows"] == 3361
    assert prd_stats["ready_rows"] == 3355
    assert prd_stats["strapi_ready_rows"] == 19
    assert prd_stats["empty_dest_rows"] == 6

    first = csv_rows[0]
    dev_id = first["dev_destination_id"]
    expected_stg_dest = first["stg_destination_id"]
    expected_stg_strapi = first["stg_strapi_id"]
    prd_with_strapi_row = next(r for r in csv_rows if r["prd_destination_id"] and r["prd_strapi_id"])
    prd_null_strapi_row = next(r for r in csv_rows if r["prd_destination_id"] and not r["prd_strapi_id"])
    prd_missing_dest_row = next(r for r in csv_rows if not r["prd_destination_id"])

    dest_row = {
        "destination": json.dumps(
            [
                {
                    "id": dev_id.upper(),
                    "kind": "ward",
                    "level": "3",
                    "name": "Sample Ward",
                    "status": "active",
                    "strapi_document_id": "intentionally_different_strapi_not_used_as_lookup_key",
                }
            ]
        )
    }
    assert brz_init.inspect_destination_mapping_issues(dest_row, "stg", stg_map) == []
    stg_out = brz_init.build_destination_extra_infos(dest_row, target_env="stg", dest_env_map=stg_map)
    assert stg_out == [
        {
            "destinationId": expected_stg_dest,
            "kind": "ward",
            "level": "3",
            "name": "Sample Ward",
            "status": "active",
            "strapiDestinationIds": expected_stg_strapi,
        }
    ]

    empty_prd_rows = [dict(first, prd_destination_id="", prd_strapi_id="")]
    empty_prd_map, empty_prd_stats = brz_init.parse_dest_env_mapping_rows(empty_prd_rows, "prd")
    assert empty_prd_stats["ready_rows"] == 0
    assert brz_init.inspect_destination_mapping_issues(dest_row, "prd", empty_prd_map) == [
        (dev_id.upper(), "empty_target_cols")
    ]
    with pytest.raises(ValueError, match="Incomplete destination mapping"):
        brz_init.build_destination_extra_infos(dest_row, target_env="prd", dest_env_map=empty_prd_map)

    prd_null_strapi_dest_row = {
        "destination": json.dumps(
            [
                {
                    "id": prd_null_strapi_row["dev_destination_id"].upper(),
                    "kind": "ward",
                    "level": "3",
                    "name": "Ward Without PRD Strapi",
                    "status": "active",
                    "strapi_document_id": "dev_strapi_ignored",
                }
            ]
        )
    }
    assert brz_init.inspect_destination_mapping_issues(prd_null_strapi_dest_row, "prd", prd_map) == []
    assert brz_init.has_prd_missing_destination(prd_null_strapi_dest_row, "prd", prd_map) is False
    prd_null_strapi_out = brz_init.build_destination_extra_infos(
        prd_null_strapi_dest_row, target_env="prd", dest_env_map=prd_map
    )
    assert prd_null_strapi_out == [
        {
            "destinationId": prd_null_strapi_row["prd_destination_id"],
            "kind": "ward",
            "level": "3",
            "name": "Ward Without PRD Strapi",
            "status": "active",
            "strapiDestinationIds": None,
        }
    ]

    prd_missing_dest_input = {
        "destination": json.dumps(
            [
                {
                    "id": prd_with_strapi_row["dev_destination_id"],
                    "kind": "city",
                    "level": "1",
                    "name": "Mapped City",
                    "status": "active",
                    "strapi_document_id": "dev_city_strapi",
                },
                {
                    "id": prd_missing_dest_row["dev_destination_id"],
                    "kind": "ward",
                    "level": "3",
                    "name": "Absent On PRD",
                    "status": "active",
                    "strapi_document_id": "dev_ward_strapi",
                },
            ]
        )
    }
    assert brz_init.inspect_destination_mapping_issues(prd_missing_dest_input, "prd", prd_map) == []
    assert brz_init.has_prd_missing_destination(prd_missing_dest_input, "prd", prd_map) is True
    assert brz_init.build_destination_extra_infos(prd_missing_dest_input, target_env="prd", dest_env_map=prd_map) is None
    prd_missing_addr = brz_init.build_poi_address(_sample_raw_payload(), prd_missing_dest_input, target_env="prd", dest_env_map=prd_map)
    assert "destination_extra_infos" in prd_missing_addr
    assert prd_missing_addr["destination_extra_infos"] is None

    with pytest.raises(ValueError, match="Malformed destination mapping"):
        brz_init.parse_dest_env_mapping_rows([dict(first, prd_destination_id="", prd_strapi_id="orphan_strapi")], "prd")

    unmapped_row = {
        "destination": json.dumps(
            [
                {"id": "00000000-0000-0000-0000-000000000000", "kind": "city", "level": "1", "name": "Missing", "status": "active", "strapi_document_id": "x"},
                {"id": "   ", "kind": "ward", "level": "3", "name": "Blank", "status": "active", "strapi_document_id": "y"},
            ]
        )
    }
    assert brz_init.inspect_destination_mapping_issues(unmapped_row, "stg", stg_map) == [
        ("00000000-0000-0000-0000-000000000000", "not_in_map"),
        ("<blank>", "blank_dev_dest_id"),
    ]
    with pytest.raises(ValueError, match="Unmapped dev destinationId"):
        brz_init.build_destination_extra_infos(unmapped_row, target_env="stg", dest_env_map=stg_map)

    assert brz_init.inspect_destination_mapping_issues(None, "stg", stg_map) == []
    assert brz_init.build_destination_extra_infos({"destination": "[]"}, target_env="stg", dest_env_map=stg_map) is None

    with pytest.raises(ValueError, match="Duplicate dev_destination_id"):
        brz_init.parse_dest_env_mapping_rows([first, dict(first, dev_destination_id=dev_id.upper())], "stg")
    with pytest.raises(ValueError, match="missing required columns"):
        brz_init.parse_dest_env_mapping_rows([{"dev_destination_id": dev_id}], "stg")

    raw_json = json.dumps(_sample_raw_payload())
    stg_payload_str = brz_init.build_prod_normalized_payload(
        raw_json,
        "ChIJEYKTCNondTERAbSWd7LtfQc",
        "2026-12-12T10:00:00Z",
        "vi",
        "f_n_b",
        "vietnamese",
        dest_row,
        None,
        _sample_dict_rules(),
        target_env="stg",
        dest_env_map=stg_map,
    )
    stg_payload = json.loads(stg_payload_str)
    assert all(
        m["blob_url"].startswith("https://stgvisitvnstsg01.blob.core.windows.net/")
        for m in stg_payload["poi_media"]
        if m["blob_url"]
    )
    assert stg_payload["poi_address"]["destination_extra_infos"][0]["destinationId"] == expected_stg_dest
    assert stg_payload["poi_address"]["destination_extra_infos"][0]["strapiDestinationIds"] == expected_stg_strapi
    assert "devvisitvnstsg01.blob.core.windows.net" in raw_json

    prd_filled_row = dict(
        first,
        prd_destination_id="11111111-2222-4333-8444-555555555555",
        prd_strapi_id="prdstrapi000000000000001",
    )
    prd_active_map, prd_active_stats = brz_init.parse_dest_env_mapping_rows([prd_filled_row], "prd")
    assert prd_active_stats["total_rows"] == 1 and prd_active_stats["ready_rows"] == 1
    raw_before_prd = raw_json
    prd_payload_str = brz_init.build_prod_normalized_payload(
        raw_json,
        "ChIJEYKTCNondTERAbSWd7LtfQc",
        "2026-12-12T10:00:00Z",
        "vi",
        "f_n_b",
        "vietnamese",
        dest_row,
        None,
        _sample_dict_rules(),
        target_env="prd",
        dest_env_map=prd_active_map,
    )
    prd_payload = json.loads(prd_payload_str)
    assert all(
        m["blob_url"].startswith("https://prdvisitvnstsg01.blob.core.windows.net/")
        for m in prd_payload["poi_media"]
        if m["blob_url"]
    )
    assert prd_payload["poi_address"]["destination_extra_infos"][0]["destinationId"] == "11111111-2222-4333-8444-555555555555"
    assert prd_payload["poi_address"]["destination_extra_infos"][0]["strapiDestinationIds"] == "prdstrapi000000000000001"
    assert raw_json == raw_before_prd

    init_pinned_cfg = brz_init.validate_init_params(
        "RUN",
        "false",
        "sgr_visitvn_dev",
        "",
        "sgr_visitvn_dev",
        "lh_vv_bronze",
        "lh_vv_silver",
        "dbo",
        "brz_3rd_crawler_poi_stream",
        "poi_raw_event",
        "",
        target_env="stg",
        expected_dest_map_sha256=stg_stats["sha256"],
    )
    assert init_pinned_cfg["expected_dest_map_sha256"] == stg_stats["sha256"]
    with pytest.raises(ValueError, match="p_expected_dest_map_sha256"):
        brz_init.validate_init_params(
            "RUN",
            "false",
            "sgr_visitvn_dev",
            "",
            "sgr_visitvn_dev",
            "lh_vv_bronze",
            "lh_vv_silver",
            "dbo",
            "brz_3rd_crawler_poi_stream",
            "poi_raw_event",
            "",
            target_env="stg",
            expected_dest_map_sha256="not-a-sha",
        )

    assert stg_stats["sha256"] and len(stg_stats["sha256"]) == 64
    bom_row = {f"\ufeff{k}" if k == "dev_destination_id" else k: v for k, v in first.items()}
    bom_map, bom_stats = brz_init.parse_dest_env_mapping_rows([bom_row], "stg")
    assert dev_id.lower() in bom_map and bom_stats["ready_rows"] == 1
    with pytest.raises(ValueError, match="empty"):
        brz_init.parse_dest_env_mapping_rows([], "stg")
    with pytest.raises(ValueError, match="Blank dev_destination_id"):
        brz_init.parse_dest_env_mapping_rows([dict(first, dev_destination_id="   ")], "stg")
    with pytest.raises(ValueError, match="unexpected extra columns"):
        brz_init.parse_dest_env_mapping_rows([dict(first, _c6="shifted")], "stg")
    with pytest.raises(ValueError, match="Null-sentinel"):
        brz_init.parse_dest_env_mapping_rows([dict(first, prd_destination_id="NULL")], "prd")
    with pytest.raises(ValueError, match="Cross-env collision"):
        brz_init.parse_dest_env_mapping_rows([dict(first, prd_destination_id=dev_id, prd_strapi_id="abc")], "prd")
    with pytest.raises(ValueError, match="Cross-env collision"):
        brz_init.parse_dest_env_mapping_rows(
            [dict(first, prd_destination_id=expected_stg_dest, prd_strapi_id="abc")], "prd"
        )
    with pytest.raises(ValueError, match="Duplicate stg_destination_id"):
        brz_init.parse_dest_env_mapping_rows(
            [first, dict(csv_rows[1], stg_destination_id=expected_stg_dest)], "stg"
        )

    assert brz_copy.validate_staging_payload_for_env(stg_payload_str, "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "stg") == ""
    assert "blob_url_host_mismatch" in brz_copy.validate_staging_payload_for_env(
        stg_payload_str, "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "prd"
    )
    prd_null_strapi_payload_str = brz_init.build_prod_normalized_payload(
        raw_json,
        "ChIJEYKTCNondTERAbSWd7LtfQc",
        "2026-12-12T10:00:00Z",
        "vi",
        "f_n_b",
        "vietnamese",
        prd_null_strapi_dest_row,
        None,
        _sample_dict_rules(),
        target_env="prd",
        dest_env_map=prd_map,
    )
    assert brz_copy.validate_staging_payload_for_env(
        prd_null_strapi_payload_str, "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "prd"
    ) == ""
    prd_nulled_dest_payload_str = brz_init.build_prod_normalized_payload(
        raw_json,
        "ChIJEYKTCNondTERAbSWd7LtfQc",
        "2026-12-12T10:00:00Z",
        "vi",
        "f_n_b",
        "vietnamese",
        prd_missing_dest_input,
        None,
        _sample_dict_rules(),
        target_env="prd",
        dest_env_map=prd_map,
    )
    assert json.loads(prd_nulled_dest_payload_str)["poi_address"]["destination_extra_infos"] is None
    assert brz_copy.validate_staging_payload_for_env(
        prd_nulled_dest_payload_str, "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "prd"
    ) == ""
    broken_prd_empty_strapi = json.loads(prd_null_strapi_payload_str)
    broken_prd_empty_strapi["poi_address"]["destination_extra_infos"][0]["strapiDestinationIds"] = ""
    assert "incomplete_destination_extra_item" in brz_copy.validate_staging_payload_for_env(
        json.dumps(broken_prd_empty_strapi), "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "prd"
    )
    broken_dest_doc = json.loads(stg_payload_str)
    broken_dest_doc["poi_address"]["destination_extra_infos"][0]["strapiDestinationIds"] = ""
    assert "incomplete_destination_extra_item" in brz_copy.validate_staging_payload_for_env(
        json.dumps(broken_dest_doc), "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "stg"
    )
    sentinel_dest_doc = json.loads(stg_payload_str)
    sentinel_dest_doc["poi_address"]["destination_extra_infos"][0]["destinationId"] = "NULL"
    assert "incomplete_destination_extra_item" in brz_copy.validate_staging_payload_for_env(
        json.dumps(sentinel_dest_doc), "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "stg"
    )
    bad_addr_doc = json.loads(stg_payload_str)
    bad_addr_doc["poi_address"] = "not-a-dict"
    assert brz_copy.validate_staging_payload_for_env(
        json.dumps(bad_addr_doc), "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "stg"
    ) == "invalid_poi_address"
    bad_media_doc = json.loads(stg_payload_str)
    bad_media_doc["poi_media"] = "not-a-list"
    assert brz_copy.validate_staging_payload_for_env(
        json.dumps(bad_media_doc), "ChIJEYKTCNondTERAbSWd7LtfQc", "google", "stg"
    ) == "invalid_poi_media"

    assert brz_init.validate_staging_post_delete_history(
        [
            {"version": 6, "operation": "DELETE", "operationMetrics": {"numDeletedRows": "10"}},
            {"version": 5, "operation": "MERGE", "operationMetrics": {}},
        ],
        staging_before=5,
        stg_after_ver=6,
    ) == (6, {"numDeletedRows": "10"})
    with pytest.raises(RuntimeError, match="Expected staging DELETE"):
        brz_init.validate_staging_post_delete_history(
            [{"version": 6, "operation": "MERGE", "operationMetrics": {}}],
            staging_before=5,
            stg_after_ver=6,
        )

    assert brz_init.validate_staging_post_merge_history(
        [{"version": 5, "operation": "MERGE", "operationMetrics": {}}],
        staging_before=5,
        stg_after_ver=5,
    ) == (5, {"noop": True})
    assert brz_init.validate_staging_post_merge_history(
        [
            {"version": 7, "operation": "OPTIMIZE", "operationMetrics": {}},
            {"version": 6, "operation": "MERGE", "operationMetrics": {"numTargetRowsInserted": "10"}},
            {"version": 5, "operation": "MERGE", "operationMetrics": {}},
        ],
        staging_before=5,
        stg_after_ver=7,
    ) == (6, {"numTargetRowsInserted": "10"})
    with pytest.raises(RuntimeError, match="concurrent staging commit"):
        brz_init.validate_staging_post_merge_history(
            [
                {"version": 7, "operation": "WRITE", "operationMetrics": {}},
                {"version": 6, "operation": "MERGE", "operationMetrics": {}},
            ],
            staging_before=5,
            stg_after_ver=7,
        )
