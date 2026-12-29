"""Generate sql/portal/init/portal_master_seed.pg.sql for the portal master tables.

D-99 schema is a required flag. D-100 ``explicit`` writes ``amenity_hash`` and
``policy_hash``. D-101 / AD-7: the seed writes ``updated_at = now()`` because
there is no trigger. ``created_at`` and ``enum_map_id`` stay on column defaults.

Value ids are UUID v5 of the business key so a rerun of this generator does not
churn the file. One id is shared by the three lang rows (D-73).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

LANGS = ("vi", "en", "ko")
SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
ID_NS = uuid.UUID("a3f1c2e4-7b58-4d0e-9a16-2c8b5e7d01f3")
PLACE_GROUPS = frozenset({
    "main_category",
    "core_competency",
    "main_cuisine",
    "business_category",
    "business_model",
    "vehicle_types",
    "business_type",
})
META_KEYS = frozenset({
    "field_title", "type", "required", "multiple_lang", "enum",
    "default_value", "format", "validate", "item_type", "example",
    "note", "regex", "min", "max", "pattern",
})
POLICY_SKIP = frozenset({"operating_hours", "holiday_exceptions", "menu"})
AMENITY_SKIP = frozenset({"visitor_logistics", "highlights"})
JSON_EQ_RE = re.compile(r"json_type = '([A-Za-z0-9_]+)'")
JSON_IN_RE = re.compile(r"json_type in \('([A-Za-z0-9_]+(?:', '[A-Za-z0-9_]+)*)'\)")

AMENITY_VALUES = {
    "accommodation": (60, 14, 46),
    "attraction": (52, 24, 28),
    "event": (14, 5, 9),
    "f_n_b": (69, 36, 33),
    "public_poi": (18, 18, 0),
    "shopping_n_retail": (39, 16, 23),
    "spa_n_wellness": (30, 13, 17),
    "tour_n_activities": (18, 0, 18),
    "transport_on_demand": (11, 5, 6),
    "transport_route_base": (21, 6, 15),
    "vehicle_rental": (13, 5, 8),
}
POLICY_VALUES = {
    "accommodation": 23,
    "attraction": 12,
    "event": 15,
    "f_n_b": 20,
    "other": 1,
    "shopping_n_retail": 21,
    "spa_n_wellness": 21,
    "tour_n_activities": 13,
    "transport_on_demand": 12,
    "transport_route_base": 9,
    "vehicle_rental": 21,
}

# Crosswalk targets for TYPE_MATCH triples (sector, notebook group, token).
TYPE_TARGETS = {
    ("accommodation", "general_amenities", "swimming_pool"): ("general_amenities", "accommodation-swimming_pool"),
    ("accommodation", "general_amenities", "hot_spring"): ("general_amenities", "accommodation-sauna"),
    ("accommodation", "general_amenities", "sauna"): ("general_amenities", "accommodation-sauna"),
    ("accommodation", "general_amenities", "garden"): ("general_amenities", "accommodation-garden"),
    ("accommodation", "general_amenities", "botanical_garden"): ("general_amenities", "accommodation-garden"),
    ("accommodation", "general_amenities", "meeting_rooms"): ("general_amenities", "accommodation-meeting_rooms"),
    ("f_n_b", "specialty_tags", "food_stand"): ("specialty_tags", "f_n_b-street_food"),
    ("f_n_b", "specialty_tags", "street_food_gathering"): ("specialty_tags", "f_n_b-street_food"),
    ("f_n_b", "specialty_tags", "seafood_restaurant"): ("specialty_tags", "f_n_b-seafood"),
    ("f_n_b", "specialty_tags", "oyster_bar_restaurant"): ("specialty_tags", "f_n_b-seafood"),
    ("f_n_b", "specialty_tags", "steakhouse"): ("specialty_tags", "f_n_b-steakhouse"),
    ("f_n_b", "specialty_tags", "bakery"): ("specialty_tags", "f_n_b-bakery"),
    ("f_n_b", "specialty_tags", "pastry_shop"): ("specialty_tags", "f_n_b-bakery"),
    ("f_n_b", "specialty_tags", "cake_shop"): ("specialty_tags", "f_n_b-bakery"),
}

# (sector, unique substring of the notebook raw, enum_group, enum_code).
# Attraction history/art/science/worship use specialty_tags (crosswalk T09–T12),
# not the notebook group facilities_and_services.
JSON_TARGETS = [
    ("accommodation", "vietnamese_restaurant", "general_amenities", "accommodation-restaurant"),
    ("accommodation", "json_type in ('bar'", "general_amenities", "accommodation-bar"),
    ("accommodation", "day_spa", "general_amenities", "accommodation-spa_n_wellness"),
    ("accommodation", "pilates_studio", "general_amenities", "accommodation-gym"),
    ("accommodation", "json_type = 'electric_vehicle_charging_station'", "general_amenities", "accommodation-ev_charging_station"),
    ("attraction", "historical_landmark", "specialty_tags", "attraction-history"),
    ("attraction", "json_type = 'art_gallery'", "specialty_tags", "attraction-art"),
    ("attraction", "json_type = 'planetarium'", "specialty_tags", "attraction-science"),
    ("attraction", "place_of_worship", "specialty_tags", "attraction-spiritual"),
    ("attraction", "json_type in ('restaurant'", "facilities_and_services", "attraction-restaurant_cafe"),
    ("attraction", "json_type = 'gift_shop'", "facilities_and_services", "attraction-gift_shop"),
    ("f_n_b", "json_type in ('bar'", "specialty_tags", "f_n_b-bar_pub"),
]

# gg_bool rows from the design-lock crosswalk. 42 rows.
GG_BOOL = [
    ("freeStreetParking", "general_amenities", "accommodation-free_street_parking"),
    ("valetParking", "general_amenities", "accommodation-valet_parking"),
    ("freeGarageParking", "general_amenities", "accommodation-free_garage_parking"),
    ("paidGarageParking", "general_amenities", "accommodation-paid_garage_parking"),
    ("outdoorSeating", "general_amenities", "accommodation-outdoor_seating"),
    ("restroom", "general_amenities", "accommodation-restroom"),
    ("goodForChildren", "general_amenities", "accommodation-good_for_children"),
    ("goodForGroups", "general_amenities", "accommodation-good_for_groups"),
    ("liveMusic", "general_amenities", "accommodation-live_music"),
    ("freeParkingLot", "general_amenities", "accommodation-parking"),
    ("paidParkingLot", "general_amenities", "accommodation-parking"),
    ("serves_meals", "general_amenities", "accommodation-restaurant"),
    ("servesCocktails", "general_amenities", "accommodation-bar"),
    ("freeElectricVehicleParking", "general_amenities", "accommodation-ev_charging_station"),
    ("paidElectricVehicleParking", "general_amenities", "accommodation-ev_charging_station"),
    ("wheelchairAccessibleSeating", "accessibility", "accommodation-wheelchair_accessible_seating"),
    ("wheelchairAccessibleElevator", "accessibility", "accommodation-wheelchair_accessible_elevator"),
    ("wheelchairAccessibleEntrance", "accessibility", "accommodation-wheelchair_path"),
    ("wheelchairAccessibleRestroom", "accessibility", "accommodation-grab_rail_toilet"),
    ("wheelchairAccessibleParking", "accessibility", "accommodation-accessible_parking"),
    ("restroom", "space_and_services", "f_n_b-restroom"),
    ("goodForChildren", "space_and_services", "f_n_b-good_for_children"),
    ("outdoorSeating", "space_and_services", "f_n_b-outdoor_seating"),
    ("wheelchairAccessibleEntrance", "space_and_services", "f_n_b-wheelchair_accessible"),
    ("goodForWatchingSports", "space_and_services", "f_n_b-sports_screening"),
    ("liveMusic", "space_and_services", "f_n_b-live_music"),
    ("freeParkingLot", "space_and_services", "f_n_b-car_parking"),
    ("paidParkingLot", "space_and_services", "f_n_b-car_parking"),
    ("dineIn", "space_and_services", "f_n_b-table_service"),
    ("wheelchairAccessibleEntrance", "facilities_and_services", "attraction-wheelchair_accessible_entrance"),
    ("wheelchairAccessibleParking", "facilities_and_services", "attraction-wheelchair_accessible_parking"),
    ("wheelchairAccessibleRestroom", "facilities_and_services", "attraction-wheelchair_accessible_restroom"),
    ("restroom", "facilities_and_services", "attraction-restroom"),
    ("liveMusic", "facilities_and_services", "attraction-live_music"),
    ("goodForChildren", "specialty_tags", "attraction-family_friendly"),
    ("goodForGroups", "specialty_tags", "attraction-group"),
    ("freeParkingLot", "facilities_and_services", "attraction-parking"),
    ("paidParkingLot", "facilities_and_services", "attraction-parking"),
    ("delivery", "facilities_and_services", "shopping_n_retail-shipping_delivery"),
    ("acceptsCreditCards", "facilities_and_services", "shopping_n_retail-credit_card_visa_master"),
    ("freeParkingLot", "facilities_and_services", "shopping_n_retail-parking"),
    ("paidParkingLot", "facilities_and_services", "shopping_n_retail-parking"),
]

NEW_LABELS = {
    "accommodation-free_street_parking": ("Đỗ xe miễn phí trên đường", "Free street parking", "무료 노상 주차"),
    "accommodation-valet_parking": ("Dịch vụ đỗ xe hộ", "Valet parking", "발레 파킹"),
    "accommodation-free_garage_parking": ("Bãi đỗ xe trong nhà miễn phí", "Free garage parking", "무료 실내 주차장"),
    "accommodation-paid_garage_parking": ("Bãi đỗ xe trong nhà có phí", "Paid garage parking", "유료 실내 주차장"),
    "accommodation-outdoor_seating": ("Chỗ ngồi ngoài trời", "Outdoor seating", "야외 좌석"),
    "accommodation-restroom": ("Nhà vệ sinh", "Restroom", "화장실"),
    "accommodation-good_for_children": ("Phù hợp với trẻ em", "Good for children", "어린이에게 적합"),
    "accommodation-good_for_groups": ("Phù hợp cho nhóm", "Good for groups", "단체에 적합"),
    "accommodation-live_music": ("Nhạc sống", "Live music", "라이브 음악"),
    "accommodation-wheelchair_accessible_seating": ("Chỗ ngồi cho xe lăn", "Wheelchair-accessible seating", "휠체어 이용 가능 좌석"),
    "accommodation-wheelchair_accessible_elevator": ("Thang máy cho xe lăn", "Wheelchair-accessible elevator", "휠체어 이용 가능 엘리베이터"),
    "f_n_b-restroom": ("Nhà vệ sinh", "Restroom", "화장실"),
    "f_n_b-good_for_children": ("Phù hợp với trẻ em", "Good for children", "어린이에게 적합"),
    "attraction-wheelchair_accessible_entrance": ("Lối vào cho xe lăn", "Wheelchair-accessible entrance", "휠체어 이용 가능 입구"),
    "attraction-wheelchair_accessible_parking": ("Chỗ đỗ xe cho xe lăn", "Wheelchair-accessible parking", "휠체어 이용 가능 주차장"),
    "attraction-wheelchair_accessible_restroom": ("Nhà vệ sinh cho xe lăn", "Wheelchair-accessible restroom", "휠체어 이용 가능 화장실"),
    "attraction-restroom": ("Nhà vệ sinh", "Restroom", "화장실"),
    "attraction-live_music": ("Nhạc sống", "Live music", "라이브 음악"),
}

# 9 structured Partner amenities discovered on DEV (D-03, p02_d03_authoritative_add_list.json).
NEW_PARTNER_AMENITIES: tuple[tuple[str, str, str, str, tuple[str, str, str], str], ...] = (
    (
        "accommodation",
        "facilities",
        "accessibility",
        "accommodation-wheelchair_accessible_entrance",
        ("Lối vào cho xe lăn", "Wheelchair Accessible Entrance", "휠체어 이용 가능 입구"),
        "Wheelchair Accessible Entrance",
    ),
    (
        "attraction",
        "facilities",
        "facilities_and_services",
        "attraction-good_for_children",
        ("Phù hợp với trẻ em", "Good for Children", "어린이에게 적합"),
        "Good for Children",
    ),
    (
        "f_n_b",
        "facilities",
        "space_and_services",
        "f_n_b-good_for_groups",
        ("Phù hợp cho nhóm", "Good for Groups", "단체에 적합"),
        "Good for Groups",
    ),
    (
        "f_n_b",
        "facilities",
        "space_and_services",
        "f_n_b-breakfast_available",
        ("Có phục vụ bữa sáng", "Breakfast Available", "조식 제공"),
        "Breakfast Available",
    ),
    (
        "f_n_b",
        "facilities",
        "space_and_services",
        "f_n_b-serves_coffee",
        ("Có phục vụ cà phê", "Serves Coffee", "커피 제공"),
        "Serves Coffee",
    ),
    (
        "f_n_b",
        "facilities",
        "space_and_services",
        "f_n_b-serves_dessert",
        ("Có phục vụ tráng miệng", "Serves Dessert", "디저트 제공"),
        "Serves Dessert",
    ),
    (
        "f_n_b",
        "facilities",
        "space_and_services",
        "f_n_b-serves_alcohol",
        ("Có phục vụ đồ uống có cồn", "Serves Alcohol", "주류 제공"),
        "Serves Alcohol",
    ),
    (
        "f_n_b",
        "facilities",
        "specialty_tags",
        "f_n_b-casual_dining",
        ("Ẩm thực bình dân (Casual Dining)", "Casual Dining", "캐주얼 다이닝"),
        "Casual Dining",
    ),
    (
        "spa_n_wellness",
        "center_profile",
        "facilities_and_ambience",
        "spa_n_wellness-sauna",
        ("Xông hơi (Sauna)", "Sauna", "사우나"),
        "Sauna",
    ),
)

# Live DEV Partner enum spelling / Vietnamese label variants mapped to existing codes (D-03).
EXTRA_PARTNER_LIVE_VARIANTS: tuple[tuple[str, str, str], ...] = (
    ("Café", "main_cuisine", "f_n_b-cafe"),
    ("Good for Children", "general_amenities", "accommodation-good_for_children"),
    ("Wheelchair Accessible Restroom", "facilities_and_services", "attraction-wheelchair_accessible_restroom"),
    ("Accessible Parking", "facilities_and_services", "attraction-wheelchair_accessible_parking"),
    ("Parking for Disabled", "accessibility", "accommodation-accessible_parking"),
    ("Wheelchair Ramps", "accessibility", "accommodation-wheelchair_path"),
    ("On-call Doctor", "safety_and_hygiene", "accommodation-doctor_on_call"),
    ("Fire Extinguishers", "safety_and_hygiene", "accommodation-fire_extinguisher"),
    ("Credit Card", "facilities_and_services", "shopping_n_retail-credit_card_visa_master"),
    ("WiFi", "on_board_amenities", "transport_route_base-free_wi_fi"),
    ("Private Room", "facilities_and_ambience", "spa_n_wellness-private_dining_room_vip"),
    ("VIP Suite", "facilities_and_ambience", "spa_n_wellness-private_dining_room_vip"),
    ("Wi-Fi miễn phí", "facilities_and_services", "attraction-free_wi_fi"),
    ("Bãi đậu xe", "facilities_and_services", "attraction-parking"),
    ("Phòng y tế", "facilities_and_services", "attraction-first_aid_room"),
    ("Cho thuê xe lăn", "facilities_and_services", "attraction-wheelchair_rental"),
    ("Tủ gửi đồ (Lockers)", "facilities_and_services", "attraction-lockers"),
    ("Nhà hàng - Quán ăn", "facilities_and_services", "attraction-restaurant_cafe"),
    ("Cho thuê xe đẩy trẻ em", "facilities_and_services", "attraction-stroller_rental"),
    ("Cửa hàng lưu niệm", "facilities_and_services", "attraction-gift_shop"),
    ("Ngoài trời", "specialty_tags", "attraction-outdoor"),
    ("Trong nhà", "specialty_tags", "attraction-indoor"),
    ("Cặp đôi", "specialty_tags", "attraction-couples"),
    ("Nhóm bạn", "specialty_tags", "attraction-group"),
    ("Tương tác", "specialty_tags", "attraction-interactive"),
    ("Thân thiện với gia đình", "specialty_tags", "attraction-family_friendly"),
)

# Portal's canonical amenity_group label override for facilities_and_services (mirrors V202612152155).
AMENITY_GROUP_LABEL_OVERRIDES: dict[str, dict[str, str]] = {
    "facilities_and_services": {
        "en": "Facilities & Services",
        "ko": "시설 및 서비스",
        "vi": "Tiện ích & Dịch vụ khách hàng",
    },
}


@dataclass(frozen=True)
class BusinessSector:
    code: str
    labels: dict


@dataclass(frozen=True)
class BusinessCategory:
    sector: str
    group_code: str
    code: str
    labels: dict

    @property
    def key(self) -> tuple[str, str]:
        return (self.sector, self.code)


@dataclass(frozen=True)
class AmenityGroup:
    code: str
    labels: dict


@dataclass(frozen=True)
class AmenityValue:
    sector: str
    sector_label: dict
    category_group: str
    category_label: dict
    enum_group: str
    group_label: dict
    enum_code: str
    enum_label: dict

    @property
    def key(self) -> tuple[str, str, str, str]:
        return (self.sector, self.category_group, self.enum_group, self.enum_code)


@dataclass(frozen=True)
class MapRow:
    source: str
    map_type: str
    enum_map_value: str
    enum_group: str
    enum_code: str

    @property
    def key(self) -> tuple[str, str, str, str, str]:
        return (self.source, self.map_type, self.enum_map_value, self.enum_group, self.enum_code)


@dataclass(frozen=True)
class PolicyValue:
    sector: str
    sector_label: dict
    category_group: str
    category_label: dict | None
    policy_group: str
    policy_group_label: dict | None
    group_policy: str
    group_policy_label: dict | None
    policy_code: str
    policy_label: dict | None
    enum: str | None
    sort_order: int | None

    @property
    def key(self) -> tuple[str, str, str, str, str]:
        return (self.sector, self.category_group, self.policy_group, self.group_policy, self.policy_code)


@dataclass(frozen=True)
class Seed:
    sectors: tuple[BusinessSector, ...]
    categories: tuple[BusinessCategory, ...]
    amenity_groups: tuple[AmenityGroup, ...]
    amenities: tuple[AmenityValue, ...]
    maps: tuple[MapRow, ...]
    policies: tuple[PolicyValue, ...]
    new_partner_amenities: tuple[AmenityValue, ...]
    added_partner_maps: tuple[MapRow, ...]


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def snake(text: str) -> str:
    text = text.replace("&", " n ")
    text = re.sub(r"[^0-9A-Za-z]+", "_", text)
    return text.strip("_").lower()


def hash_text(parts: list[str]) -> str:
    digest = hashlib.md5("|".join(parts).encode("utf-8")).hexdigest()
    return str(uuid.UUID(digest))


def value_id(kind: str, parts: tuple[str, ...]) -> str:
    return str(uuid.uuid5(ID_NS, kind + "|" + "|".join(parts)))


def _require_langs(labels: dict, where: str) -> dict:
    missing = [lang for lang in LANGS if not isinstance(labels.get(lang), str) or labels[lang] == ""]
    if missing:
        raise ValueError(f"thiếu nhãn {missing} tại {where}")
    return {lang: labels[lang] for lang in LANGS}


def _optional_langs(labels: object) -> dict | None:
    if not isinstance(labels, dict):
        return None
    if not any(isinstance(labels.get(lang), str) for lang in LANGS):
        return None
    return _require_langs(labels, "nhãn tùy chọn")


def sector_of(path: Path) -> str:
    if path.stem == "accomodation":
        return "accommodation"
    return path.stem


def has_child_field(node: dict) -> bool:
    for key, value in node.items():
        if key in META_KEYS or not isinstance(value, dict):
            continue
        if "field_title" in value or "enum" in value or "type" in value or has_child_field(value):
            return True
    return False


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def amenity_dir(root: Path) -> Path:
    return root / "docs" / "context" / "master-data-amentity" / "amentity"


def sector_files(root: Path) -> list[tuple[str, dict]]:
    rows = []
    for path in sorted(amenity_dir(root).glob("*.json")):
        if path.name == "business_category_gg.json":
            continue
        rows.append((sector_of(path), load_json(path)))
    return rows


def _field_title(data: dict, category_group: str, enum_group: str) -> dict:
    root = data[category_group]
    found: list[dict] = []

    def walk(node: dict, key: str) -> None:
        if key == enum_group and isinstance(node.get("field_title"), dict):
            found.append(node["field_title"])
        for child_key, child in node.items():
            if child_key in META_KEYS or not isinstance(child, dict):
                continue
            walk(child, child_key)

    walk(root, category_group)
    if len(found) != 1:
        raise ValueError(f"field_title của {category_group}.{enum_group}: tìm thấy {len(found)}")
    return _require_langs(found[0], f"{category_group}.{enum_group}")


def collect_json_amenities(files: list[tuple[str, dict]]) -> tuple[list[AmenityValue], list[MapRow]]:
    values: list[AmenityValue] = []
    maps: list[MapRow] = []
    for sector, data in files:
        if sector == "other":
            continue
        sector_label = _require_langs(data["category"], f"{sector}.category")
        for key, node in data.items():
            if key in {"category", "policies", "destination_regulations", "menu"} or not isinstance(node, dict):
                continue
            category_label = _require_langs(node["field_title"], f"{sector}.{key}.field_title")
            _walk_amenity(node, sector, sector_label, key, category_label, values, maps)
    return values, maps


def _walk_amenity(node, sector, sector_label, category_group, category_label, values, maps) -> None:
    for key, child in node.items():
        if key in META_KEYS or key in AMENITY_SKIP or not isinstance(child, dict):
            continue
        enum = child.get("enum")
        if isinstance(enum, dict) and not has_child_field(child):
            group_label = _require_langs(child["field_title"], f"{sector}.{key}")
            for raw, labels in enum.items():
                code = f"{sector}-{snake(str(raw))}"
                values.append(AmenityValue(
                    sector, sector_label, category_group, category_label, key, group_label,
                    code, _require_langs(labels, f"{sector}.{key}.{raw}"),
                ))
                maps.append(MapRow("partner", "enum", str(raw), key, code))
            continue
        _walk_amenity(child, sector, sector_label, category_group, category_label, values, maps)


def collect_new_categories(gg: dict) -> list[AmenityValue]:
    sectors = gg["sectors"]
    rows = []
    for item in gg["business_category"]:
        code = item["business_sector_code"]
        sector = sectors[code]
        if item["category_group_code"] != sector["category_group_code"]:
            raise ValueError(f"{item['enum_code']}: category_group khác sectors")
        if item["enum_group_code"] != sector["enum_group_code"]:
            raise ValueError(f"{item['enum_code']}: enum_group khác sectors")
        rows.append(AmenityValue(
            code,
            _require_langs(sector["business_sector"], code),
            sector["category_group_code"],
            _require_langs(sector["category_group"], code),
            sector["enum_group_code"],
            _require_langs(sector["amenity_group"], code),
            item["enum_code"],
            _require_langs(item["enum_label"], item["enum_code"]),
        ))
    return rows


def collect_new_amenities(files: list[tuple[str, dict]]) -> list[AmenityValue]:
    by_sector = dict(files)
    grouped: dict[tuple[str, str, str], list[str]] = {}
    for enum_code in NEW_LABELS:
        sector = enum_code.split("-", 1)[0]
        group = {
            "accommodation-wheelchair_accessible_seating": "accessibility",
            "accommodation-wheelchair_accessible_elevator": "accessibility",
        }.get(enum_code, {
            "f_n_b": "space_and_services",
            "attraction": "facilities_and_services",
        }.get(sector, "general_amenities"))
        grouped.setdefault((sector, "facilities", group), []).append(enum_code)
    rows = []
    for (sector, category_group, enum_group), codes in grouped.items():
        data = by_sector[sector]
        for enum_code in codes:
            vi, en, ko = NEW_LABELS[enum_code]
            rows.append(AmenityValue(
                sector,
                _require_langs(data["category"], sector),
                category_group,
                _require_langs(data[category_group]["field_title"], category_group),
                enum_group,
                _field_title(data, category_group, enum_group),
                enum_code,
                {"vi": vi, "en": en, "ko": ko},
            ))
    return rows


def _index(values: list[AmenityValue]) -> dict[tuple[str, str], AmenityValue]:
    found: dict[tuple[str, str], list[AmenityValue]] = {}
    for row in values:
        found.setdefault((row.enum_group, row.enum_code), []).append(row)
    out = {}
    for key, hits in found.items():
        if len(hits) != 1:
            raise ValueError(f"amenity không duy nhất {key}: {len(hits)}")
        out[key] = hits[0]
    return out


def _by_code(values: list[AmenityValue]) -> dict[str, list[AmenityValue]]:
    found: dict[str, list[AmenityValue]] = {}
    for row in values:
        found.setdefault(row.enum_code, []).append(row)
    return found


def resolve_place_group(enum_code: str, by_code: dict[str, list[AmenityValue]]) -> str:
    hits = by_code.get(enum_code, [])
    if not hits:
        raise ValueError(f"gg_type_map không có amenity {enum_code}")
    if len(hits) == 1:
        return hits[0].enum_group
    place = [row for row in hits if row.enum_group in PLACE_GROUPS]
    if len(place) == 1:
        return place[0].enum_group
    raise ValueError(f"gg_type_map {enum_code} không chốt được enum_group ({len(hits)} dòng)")


def collect_place_maps(gg: dict, values: list[AmenityValue]) -> list[MapRow]:
    by_code = _by_code(values)
    rows = []
    for item in gg["gg_type_map"]:
        code = item["enum_code"]
        group = resolve_place_group(code, by_code)
        if group not in PLACE_GROUPS:
            raise ValueError(f"{item['enum_map_value']} -> {code} không thuộc tập place type")
        rows.append(MapRow("google", "gg_type", item["enum_map_value"], group, code))
    return rows


# 20261210-amenity-consumer-cutover (D-09): NB_SLV_POI_AMENITY không còn tập khớp ghim cứng (D-43).
# Bản chụp nguyên văn TYPE_MATCH và JSON_MATCH của cell d1amenmatch tại commit 04a827c; seed sinh ra không đổi.
PINNED_MATCH_SOURCE = """\
TYPE_MATCH = frozenset({
    ("accommodation", "general_amenities", "swimming_pool"),
    ("accommodation", "general_amenities", "hot_spring"),
    ("accommodation", "general_amenities", "sauna"),
    ("accommodation", "general_amenities", "garden"),
    ("accommodation", "general_amenities", "botanical_garden"),
    ("accommodation", "general_amenities", "meeting_rooms"),
    ("f_n_b", "specialty_tags", "food_stand"),
    ("f_n_b", "specialty_tags", "street_food_gathering"),
    ("f_n_b", "specialty_tags", "seafood_restaurant"),
    ("f_n_b", "specialty_tags", "oyster_bar_restaurant"),
    ("f_n_b", "specialty_tags", "steakhouse"),
    ("f_n_b", "specialty_tags", "bakery"),
    ("f_n_b", "specialty_tags", "pastry_shop"),
    ("f_n_b", "specialty_tags", "cake_shop"),
})
JSON_MATCH = frozenset({
    ("accommodation", "general_amenities", "json_type in ('vietnamese_restaurant', 'chinese_restaurant', 'japanese_restaurant', 'korean_restaurant', 'thai_restaurant', 'french_restaurant', 'italian_restaurant', 'pizza_restaurant', 'american_restaurant', 'european_restaurant', 'british_restaurant', 'german_restaurant', 'spanish_restaurant', 'greek_restaurant', 'steak_house', 'portuguese_restaurant', 'austrian_restaurant', 'bavarian_restaurant', 'belgian_restaurant', 'danish_restaurant', 'dutch_restaurant', 'scandinavian_restaurant', 'swiss_restaurant', 'polish_restaurant', 'romanian_restaurant', 'russian_restaurant', 'ukrainian_restaurant', 'croatian_restaurant', 'czech_restaurant', 'hungarian_restaurant', 'australian_restaurant', 'californian_restaurant', 'tex_mex_restaurant', 'fish_and_chips_restaurant', 'basque_restaurant', 'irish_restaurant', 'soul_food_restaurant', 'southwestern_us_restaurant', 'eastern_european_restaurant', 'indian_restaurant', 'north_indian_restaurant', 'south_indian_restaurant', 'indonesian_restaurant', 'malaysian_restaurant', 'filipino_restaurant', 'cambodian_restaurant', 'burmese_restaurant', 'tibetan_restaurant', 'taiwanese_restaurant', 'afghani_restaurant', 'african_restaurant', 'ethiopian_restaurant', 'moroccan_restaurant', 'lebanese_restaurant', 'israeli_restaurant', 'persian_restaurant', 'turkish_restaurant', 'middle_eastern_restaurant', 'mediterranean_restaurant', 'mexican_restaurant', 'latin_american_restaurant', 'south_american_restaurant', 'brazilian_restaurant', 'argentinian_restaurant', 'colombian_restaurant', 'chilean_restaurant', 'peruvian_restaurant', 'cuban_restaurant', 'caribbean_restaurant', 'hawaiian_restaurant', 'asian_restaurant', 'asian_fusion_restaurant', 'mongolian_barbecue_restaurant', 'pakistani_restaurant', 'bangladeshi_restaurant', 'sri_lankan_restaurant', 'fusion_restaurant', 'bistro', 'bakery', 'cake_shop', 'pastry_shop', 'dessert_restaurant', 'dessert_shop', 'donut_shop', 'ice_cream_shop', 'confectionery', 'chocolate_shop', 'bar', 'pub', 'night_club', 'cocktail_bar', 'wine_bar', 'lounge_bar', 'sports_bar', 'hookah_bar', 'irish_pub', 'beer_garden', 'karaoke', 'fast_food_restaurant', 'meal_takeaway', 'sandwich_shop', 'deli', 'snack_bar', 'burrito_restaurant', 'taco_restaurant', 'chicken_restaurant', 'kebab_shop', 'gyro_restaurant', 'shawarma_restaurant', 'hamburger_restaurant', 'vegan_restaurant', 'vegetarian_restaurant', 'seafood_restaurant', 'oyster_bar_restaurant', 'coffee_shop', 'cafe', 'coffee_roastery', 'coffee_stand', 'tea_house', 'juice_shop', 'hot_pot_restaurant', 'barbecue_restaurant', 'bar_and_grill', 'korean_barbecue_restaurant', 'noodle_shop', 'ramen_restaurant', 'chinese_noodle_restaurant', 'fine_dining_restaurant', 'buffet_restaurant', 'brunch_restaurant', 'breakfast_restaurant', 'halal_restaurant', 'gastropub', 'brewpub', 'brewery', 'winery', 'restaurant', 'food_court', 'cafeteria', 'diner')"),
    ("accommodation", "general_amenities", "json_type in ('bar', 'pub', 'night_club', 'cocktail_bar', 'wine_bar', 'lounge_bar', 'sports_bar', 'hookah_bar', 'irish_pub', 'beer_garden', 'karaoke')"),
    ("accommodation", "general_amenities", "json_type in ('spa', 'day_spa', 'wellness_center', 'massage', 'skin_care_clinic', 'acupuncture_clinic', 'ayurvedic_clinic', 'hair_salon', 'hair_care', 'nail_salon', 'beauty_salon', 'barber_shop')"),
    ("accommodation", "general_amenities", "json_type in ('gym', 'fitness_center', 'sports_club', 'recreation_center', 'yoga_studio', 'pilates_studio')"),
    ("accommodation", "general_amenities", "json_type = 'electric_vehicle_charging_station'"),
    ("attraction", "facilities_and_services", "json_type in ('historical_landmark', 'archaeological_site', 'ruins', 'castle', 'palace', 'monument', 'sculpture', 'lighthouse')"),
    ("attraction", "facilities_and_services", "json_type = 'art_gallery'"),
    ("attraction", "facilities_and_services", "json_type = 'planetarium'"),
    ("attraction", "facilities_and_services", "json_type in ('church', 'hindu_temple', 'mosque', 'synagogue', 'buddhist_temple', 'place_of_worship')"),
    ("attraction", "facilities_and_services", "json_type in ('restaurant', 'cafe', 'coffee_shop')"),
    ("attraction", "facilities_and_services", "json_type = 'gift_shop'"),
    ("f_n_b", "specialty_tags", "json_type in ('bar', 'pub', 'night_club', 'cocktail_bar', 'wine_bar', 'lounge_bar', 'sports_bar', 'hookah_bar', 'irish_pub', 'beer_garden', 'karaoke')"),
})
"""


def _notebook_source(root: Path) -> str:
    return PINNED_MATCH_SOURCE


def _frozenset_body(source: str, name: str) -> str:
    match = re.search(rf"{name} = frozenset\(\{{(.*?)\}}\)", source, re.S)
    if not match:
        raise ValueError(f"Không thấy {name}")
    return match.group(1)


def collect_google_amenity_maps(root: Path, values: list[AmenityValue]) -> list[MapRow]:
    source = _notebook_source(root)
    index = _index(values)
    rows: list[MapRow] = []
    type_body = _frozenset_body(source, "TYPE_MATCH")
    type_rows = re.findall(r'\("([^"]+)", "([^"]+)", "([^"]+)"\)', type_body)
    if len(type_rows) != 14:
        raise ValueError(f"TYPE_MATCH kỳ vọng 14, có {len(type_rows)}")
    for sector, group, token in type_rows:
        target = TYPE_TARGETS.get((sector, group, token))
        if target is None:
            raise ValueError(f"TYPE_MATCH chưa có đích {(sector, group, token)}")
        enum_group, enum_code = target
        if (enum_group, enum_code) not in index:
            raise ValueError(f"TYPE_MATCH đích không có trong amenity {enum_code}/{enum_group}")
        rows.append(MapRow("google", "gg_type", token, enum_group, enum_code))

    json_body = _frozenset_body(source, "JSON_MATCH")
    json_rows = re.findall(r'\("([^"]+)", "([^"]+)", "([^"]+)"\)', json_body)
    token_count = 0
    for sector, _group, raw in json_rows:
        hits = [item for item in JSON_TARGETS if item[0] == sector and item[1] in raw]
        if len(hits) != 1:
            raise ValueError(f"JSON_MATCH không chốt đích {sector}: {raw[:80]}")
        enum_group, enum_code = hits[0][2], hits[0][3]
        if (enum_group, enum_code) not in index:
            raise ValueError(f"JSON_MATCH đích không có trong amenity {enum_code}/{enum_group}")
        one = JSON_EQ_RE.fullmatch(raw)
        many = JSON_IN_RE.fullmatch(raw)
        if one:
            tokens = [one.group(1)]
        elif many:
            tokens = many.group(1).split("', '")
        else:
            raise ValueError(f"JSON_MATCH không tách được token: {raw[:80]}")
        token_count += len(tokens)
        for token in tokens:
            rows.append(MapRow("google", "gg_type", token, enum_group, enum_code))
    if token_count != 201:
        raise ValueError(f"JSON_MATCH kỳ vọng 201 token, có {token_count}")

    rows.append(MapRow("google", "gg_type", "steak_house", "specialty_tags", "f_n_b-steakhouse"))
    if ("specialty_tags", "f_n_b-steakhouse") not in index:
        raise ValueError("thiếu f_n_b-steakhouse")

    if len(GG_BOOL) != 42:
        raise ValueError(f"gg_bool kỳ vọng 42, có {len(GG_BOOL)}")
    for enum_map_value, enum_group, enum_code in GG_BOOL:
        if (enum_group, enum_code) not in index:
            raise ValueError(f"gg_bool đích không có trong amenity {enum_code}/{enum_group}")
        rows.append(MapRow("google", "gg_bool", enum_map_value, enum_group, enum_code))
    return rows


def _is_bool_enum(enum: object) -> bool:
    return isinstance(enum, list) and bool(enum) and set(enum) <= {True, False}


def _emit_policy_field(node, sector, sector_label, category_group, category_label, group, group_label, rows) -> None:
    leaf = node.get("_leaf_key")
    if not isinstance(leaf, str):
        raise ValueError(f"thiếu leaf key policy {sector}.{group}")
    title = _optional_langs(node.get("field_title"))
    enum = node.get("enum")
    base = dict(
        sector=sector, sector_label=sector_label, category_group=category_group,
        category_label=category_label, policy_group=group, policy_group_label=group_label,
        group_policy=leaf, group_policy_label=title,
    )
    if node.get("type") in {"bool", "boolean"} or _is_bool_enum(enum):
        rows.append(PolicyValue(**base, policy_code=leaf, policy_label=title, enum=None, sort_order=None))
        return
    if isinstance(enum, dict):
        for index, (raw, labels) in enumerate(enum.items(), start=1):
            rows.append(PolicyValue(
                **base, policy_code=snake(str(raw)), policy_label=_require_langs(labels, f"{sector}.{leaf}.{raw}"),
                enum=str(raw), sort_order=index,
            ))
        return
    if isinstance(enum, list) and enum and all(isinstance(item, str) for item in enum):
        for index, raw in enumerate(enum, start=1):
            label = {lang: raw for lang in LANGS}
            rows.append(PolicyValue(
                **base, policy_code=snake(raw), policy_label=label, enum=raw, sort_order=index,
            ))
        return
    if enum is None:
        rows.append(PolicyValue(**base, policy_code=leaf, policy_label=title, enum=None, sort_order=None))
        return
    raise ValueError(f"enum policy không đọc được {sector}.{group}.{leaf}")


def _walk_policy_fixed(node, sector, sector_label, category_group, category_label, group, group_label, leaf, rows) -> None:
    if isinstance(node, dict) and not has_child_field(node) and leaf is not None:
        stamped = dict(node)
        stamped["_leaf_key"] = leaf
        _emit_policy_field(
            stamped, sector, sector_label, category_group, category_label, group, group_label, rows,
        )
        return
    for key, child in node.items():
        if key in META_KEYS or key in POLICY_SKIP or not isinstance(child, dict):
            continue
        if group is None:
            _walk_policy_fixed(
                child, sector, sector_label, category_group, category_label,
                key, _optional_langs(child.get("field_title")), key, rows,
            )
        else:
            _walk_policy_fixed(
                child, sector, sector_label, category_group, category_label,
                group, group_label, key, rows,
            )


def collect_policies_v(files: list[tuple[str, dict]]) -> list[PolicyValue]:
    rows: list[PolicyValue] = []
    for sector, data in files:
        sector_label = _require_langs(data["category"], f"{sector}.category")
        if "destination_regulations" in data and "policies" not in data:
            node = data["destination_regulations"]
            title = _optional_langs(node.get("field_title"))
            rows.append(PolicyValue(
                sector, sector_label, "destination_regulations", title,
                "destination_regulations", title, "destination_regulations", title,
                "destination_regulations", title, None, None,
            ))
            continue
        policies = data["policies"]
        category_label = _optional_langs(policies.get("field_title"))
        _walk_policy_fixed(
            policies, sector, sector_label, "policies", category_label, None, None, None, rows,
        )
    return rows


def collect_new_partner_amenities(files: list[tuple[str, dict]]) -> list[AmenityValue]:
    by_sector = dict(files)
    rows: list[AmenityValue] = []
    for sector, category_group, enum_group, enum_code, (vi, en, ko), _raw in NEW_PARTNER_AMENITIES:
        data = by_sector[sector]
        rows.append(AmenityValue(
            sector,
            _require_langs(data["category"], sector),
            category_group,
            _require_langs(data[category_group]["field_title"], category_group),
            enum_group,
            _field_title(data, category_group, enum_group),
            enum_code,
            {"vi": vi, "en": en, "ko": ko},
        ))
    return rows


def collect_extra_partner_maps(
    all_values: list[AmenityValue],
    baseline_maps: list[MapRow],
    new_partner_amenities: list[AmenityValue],
) -> list[MapRow]:
    existing_keys = {row.key for row in baseline_maps}
    existing_pmaps_by_pair: dict[tuple[str, str], set[str]] = {}
    for row in baseline_maps:
        if row.source == "partner":
            existing_pmaps_by_pair.setdefault((row.enum_group, row.enum_code), set()).add(row.enum_map_value)

    added: dict[tuple[str, str, str, str, str], MapRow] = {}

    def _add(raw_val: str, group: str, code: str) -> None:
        item = MapRow("partner", "enum", raw_val, group, code)
        if item.key in existing_keys or item.key in added:
            return
        added[item.key] = item

    for val in all_values:
        if val.enum_group in PLACE_GROUPS and (val.enum_group, val.enum_code) not in existing_pmaps_by_pair:
            _add(val.enum_label["en"], val.enum_group, val.enum_code)
    for val in all_values:
        if val.sector == "event" and val.enum_group == "core_competency":
            _add(val.enum_label["en"], val.enum_group, val.enum_code)
    for val in all_values:
        if val.enum_group not in PLACE_GROUPS and (val.enum_group, val.enum_code) not in existing_pmaps_by_pair:
            _add(val.enum_label["en"], val.enum_group, val.enum_code)
    for raw_val, group, code in EXTRA_PARTNER_LIVE_VARIANTS:
        _add(raw_val, group, code)
    for _sec, _cg, group, code, _lbls, raw_val in NEW_PARTNER_AMENITIES:
        _add(raw_val, group, code)

    valid_pairs = {(v.enum_group, v.enum_code) for v in all_values} | {
        (v.enum_group, v.enum_code) for v in new_partner_amenities
    }
    for row in added.values():
        if (row.enum_group, row.enum_code) not in valid_pairs:
            raise ValueError(f"extra partner map trỏ sai đích: {row}")
    return list(sorted(added.values(), key=lambda row: row.key))


def _dedupe_values(values: list[AmenityValue]) -> tuple[AmenityValue, ...]:
    seen = {}
    for row in values:
        if row.key in seen:
            raise ValueError(f"trùng amenity {row.key}")
        seen[row.key] = row
    return tuple(sorted(seen.values(), key=lambda row: row.key))


def _dedupe_maps(rows: list[MapRow]) -> tuple[MapRow, ...]:
    seen = {}
    for row in rows:
        if row.key in seen:
            raise ValueError(f"trùng map {row.key}")
        seen[row.key] = row
    return tuple(sorted(seen.values(), key=lambda row: row.key))


def _dedupe_policies(rows: list[PolicyValue]) -> tuple[PolicyValue, ...]:
    seen = {}
    for row in rows:
        if row.key in seen:
            raise ValueError(f"trùng policy {row.key}")
        seen[row.key] = row
    return tuple(sorted(seen.values(), key=lambda row: row.key))


def validate(seed: Seed) -> None:
    if len(seed.sectors) != 11:
        raise ValueError(f"business_sector {len(seed.sectors)} != 11")
    if len(seed.categories) != 142:
        raise ValueError(f"business_category {len(seed.categories)} != 142")
    if len(seed.amenity_groups) != 17:
        raise ValueError(f"amenity_group {len(seed.amenity_groups)} != 17")
    if any(g.code in PLACE_GROUPS for g in seed.amenity_groups):
        raise ValueError("amenity_group chứa mã nhóm business_category")
    if any(row.enum_group in PLACE_GROUPS for row in seed.amenities):
        raise ValueError("amenity chứa dòng business_category")

    cat_by_sector: dict[str, int] = {}
    for cat in seed.categories:
        cat_by_sector[cat.sector] = cat_by_sector.get(cat.sector, 0) + 1
    am_by_sector: dict[str, int] = {}
    for row in seed.amenities:
        am_by_sector[row.sector] = am_by_sector.get(row.sector, 0) + 1
    sectors_seen = {s.code for s in seed.sectors}
    if sectors_seen != set(AMENITY_VALUES):
        raise ValueError(f"ngành {sorted(sectors_seen)} != {sorted(AMENITY_VALUES)}")
    for sector, (total, place, amenity) in AMENITY_VALUES.items():
        got_place = cat_by_sector.get(sector, 0)
        got_amenity = am_by_sector.get(sector, 0)
        if (got_place + got_amenity, got_place, got_amenity) != (total, place, amenity):
            raise ValueError(
                f"{sector}: {(got_place + got_amenity, got_place, got_amenity)} != {(total, place, amenity)}"
            )
    if len(seed.amenities) != 203:
        raise ValueError(f"amenity values {len(seed.amenities)} != 203")
    if len(seed.new_partner_amenities) != 9:
        raise ValueError(f"new partner amenities {len(seed.new_partner_amenities)} != 9")
    if len(seed.added_partner_maps) != 122:
        raise ValueError(f"added partner maps {len(seed.added_partner_maps)} != 122")

    partner = [row for row in seed.maps if row.source == "partner"]
    place_gg = [
        row for row in seed.maps
        if row.source == "google" and row.map_type == "gg_type" and row.enum_group in PLACE_GROUPS
    ]
    amenity_gg = [
        row for row in seed.maps
        if row.source == "google" and row.map_type == "gg_type" and row.enum_group not in PLACE_GROUPS
    ]
    flags = [row for row in seed.maps if row.map_type == "gg_bool"]
    if (len(partner), len(place_gg), len(amenity_gg), len(flags), len(seed.maps)) != (376, 300, 216, 42, 934):
        raise ValueError(
            f"map {(len(partner), len(place_gg), len(amenity_gg), len(flags), len(seed.maps))}"
            " != (376, 300, 216, 42, 934)"
        )
    partner_place = sum(1 for row in partner if row.enum_group in PLACE_GROUPS)
    if partner_place != 148:
        raise ValueError(f"partner place {partner_place} != 148")

    master_pairs = {(row.enum_group, row.enum_code) for row in seed.amenities} | {
        (cat.group_code, cat.code) for cat in seed.categories
    }
    for row in seed.maps:
        if (row.enum_group, row.enum_code) not in master_pairs:
            raise ValueError(f"map orphan {row}")
    cat_partner_seen: dict[tuple[str, str, str], set[str]] = {}
    for row in partner:
        if row.enum_group in PLACE_GROUPS:
            sec = row.enum_code.split("-", 1)[0]
            cat_partner_seen.setdefault((sec, row.enum_group, row.enum_map_value), set()).add(row.enum_code)
    conflicts = {k: sorted(v) for k, v in cat_partner_seen.items() if len(v) > 1}
    if conflicts:
        raise ValueError(f"xung đột partner place map: {conflicts}")

    by_policy: dict[str, int] = {}
    for row in seed.policies:
        by_policy[row.sector] = by_policy.get(row.sector, 0) + 1
    if by_policy != POLICY_VALUES:
        raise ValueError(f"policy {by_policy} != {POLICY_VALUES}")


def build(root: Path | None = None) -> Seed:
    root = root or repo_root()
    files = sector_files(root)
    gg = load_json(amenity_dir(root) / "business_category_gg.json")
    baseline_values, partner_maps = collect_json_amenities(files)
    baseline_values.extend(collect_new_categories(gg))
    baseline_values.extend(collect_new_amenities(files))
    baseline_dedup = _dedupe_values(baseline_values)

    new_partner_amenities = _dedupe_values(collect_new_partner_amenities(files))
    all_values = _dedupe_values(list(baseline_dedup) + list(new_partner_amenities))

    baseline_maps = list(partner_maps)
    baseline_maps.extend(collect_place_maps(gg, list(baseline_dedup)))
    baseline_maps.extend(collect_google_amenity_maps(root, list(baseline_dedup)))
    baseline_maps_dedup = _dedupe_maps(baseline_maps)

    extra_partner_maps = _dedupe_maps(
        collect_extra_partner_maps(list(baseline_dedup), list(baseline_maps_dedup), list(new_partner_amenities))
    )
    all_maps = _dedupe_maps(list(baseline_maps_dedup) + list(extra_partner_maps))

    sector_map: dict[str, dict[str, str]] = {}
    category_rows: list[BusinessCategory] = []
    amenity_only: list[AmenityValue] = []
    group_map: dict[str, dict[str, str]] = {}
    for row in all_values:
        sector_map.setdefault(row.sector, dict(row.sector_label))
        if row.enum_group in PLACE_GROUPS:
            category_rows.append(BusinessCategory(row.sector, row.enum_group, row.enum_code, dict(row.enum_label)))
        else:
            amenity_only.append(row)
            if row.enum_group in AMENITY_GROUP_LABEL_OVERRIDES:
                group_map[row.enum_group] = dict(AMENITY_GROUP_LABEL_OVERRIDES[row.enum_group])
            else:
                group_map.setdefault(row.enum_group, dict(row.group_label))

    sectors = tuple(BusinessSector(code, sector_map[code]) for code in sorted(sector_map))
    categories = tuple(sorted(category_rows, key=lambda c: c.key))
    amenity_groups = tuple(AmenityGroup(code, group_map[code]) for code in sorted(group_map))
    amenities = _dedupe_values(amenity_only)
    policies = collect_policies_v(files)
    seed = Seed(
        sectors=sectors,
        categories=categories,
        amenity_groups=amenity_groups,
        amenities=amenities,
        maps=all_maps,
        policies=_dedupe_policies(policies),
        new_partner_amenities=new_partner_amenities,
        added_partner_maps=extra_partner_maps,
    )
    validate(seed)
    return seed


def sql_jsonb(labels: dict[str, str]) -> str:
    payload = json.dumps({k: labels[k] for k in ("en", "ko", "vi")}, ensure_ascii=False)
    return sql_text(payload) + "::jsonb"


def sql_text(value: str | None) -> str:
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'"


def _lang_rows(labels: dict | None, lang: str) -> str:
    if labels is None:
        return "NULL"
    return sql_text(labels[lang])


def render(seed: Seed, schema: str, hash_mode: str) -> str:
    if not SCHEMA_RE.fullmatch(schema):
        raise ValueError(f"schema không hợp lệ: {schema}")
    if hash_mode not in {"explicit", "generated"}:
        raise ValueError(f"hash-mode không hợp lệ: {hash_mode}")
    explicit = hash_mode == "explicit"
    lines = [
        "-- Seed portal master (6 bảng): business_sector, business_category, amenity_group, amenity, amenity_map_source, policy.",
        "-- Sinh bởi scripts/portal_master_seed/gen_portal_master_seed.py (task 20261228-refactor-amenity-business-category).",
        f"-- schema {schema}; hash-mode {hash_mode}. Seed ghi amenity_hash/policy_hash khi explicit (D-100).",
        "-- Seed ghi updated_at = now() (D-101, AD-7). Không ghi created_at, không ghi enum_map_id.",
        "-- Chạy cả file trong một session SQL. Không có lệnh psql.",
        "-- Init môi trường mới sau portal_master_ddl.pg.sql và patch_pm_updated_at_trigger.pg.sql (D-06: Portal sở hữu DDL/seed).",
        "-- Môi trường đã init (DEV): chạy sql/portal/patch_reconcile_amenity_business_category.pg.sql.",
        "-- Chạy lại khi amenity/amenity_map_source/policy đã có dòng: preflight raise, rollback, không đổi gì.",
        "BEGIN;",
        "SET LOCAL TimeZone = 'UTC';",
        f"SET LOCAL search_path TO {schema};",
        "LOCK TABLE business_sector, business_category, amenity_group, amenity, amenity_map_source, policy IN EXCLUSIVE MODE;",
        "DO $$",
        "BEGIN",
        "    IF current_schema() IS NULL THEN",
        "        RAISE EXCEPTION 'pm_seed: schema trong search_path không tồn tại';",
        "    END IF;",
        "    IF (SELECT count(*) FROM information_schema.columns",
        "         WHERE table_schema = current_schema()",
        "           AND table_name IN (",
        "               'amenity', 'amenity_map_source', 'policy',",
        "               'business_sector', 'business_category', 'amenity_group'",
        "           )) <> 61 THEN",
        "        RAISE EXCEPTION 'pm_seed: cần 61 cột';",
        "    END IF;",
        "    IF (SELECT count(*) FROM amenity) <> 0",
        "       OR (SELECT count(*) FROM amenity_map_source) <> 0",
        "       OR (SELECT count(*) FROM policy) <> 0 THEN",
        "        RAISE EXCEPTION 'pm_seed: bảng đã có dữ liệu';",
        "    END IF;",
        "    IF (SELECT count(*) FROM information_schema.columns",
        "         WHERE table_schema = current_schema()",
        "           AND column_name IN ('amenity_hash', 'policy_hash')",
        f"           AND is_generated = '{'ALWAYS' if explicit else 'NEVER'}') <> 0 THEN",
        f"        RAISE EXCEPTION 'pm_seed: is_generated không khớp hash-mode {hash_mode}';",
        "    END IF;",
        "END $$;",
    ]
    for sec in seed.sectors:
        lines.append(
            f"INSERT INTO business_sector (code, labels, is_active, updated_at) VALUES ("
            f"{sql_text(sec.code)}, {sql_jsonb(sec.labels)}, true, now()) ON CONFLICT (code) DO NOTHING;"
        )
    for cat in seed.categories:
        lines.append(
            f"INSERT INTO business_category (business_sector_code, group_code, code, labels, is_active, updated_at) VALUES ("
            f"{sql_text(cat.sector)}, {sql_text(cat.group_code)}, {sql_text(cat.code)}, "
            f"{sql_jsonb(cat.labels)}, true, now()) ON CONFLICT (business_sector_code, code) DO NOTHING;"
        )
    for grp in seed.amenity_groups:
        lines.append(
            f"INSERT INTO amenity_group (code, labels, is_active, updated_at) VALUES ("
            f"{sql_text(grp.code)}, {sql_jsonb(grp.labels)}, true, now()) ON CONFLICT (code) DO NOTHING;"
        )
    lines.append(
        "DELETE FROM amenity_group WHERE code IN ("
        "'main_category', 'core_competency', 'main_cuisine', 'business_category', "
        "'business_model', 'vehicle_types', 'business_type');"
    )
    amenity_cols = [
        "amenity_id", "lang", "business_sector_code", "business_sector", "category_group_code",
        "category_group", "enum_group_code", "amenity_group", "enum_code", "enum_label",
    ]
    if explicit:
        amenity_cols.append("amenity_hash")
    amenity_cols.extend(["is_active", "updated_at"])
    amenity_sql_rows = []
    for row in seed.amenities:
        amenity_id = value_id("amenity", row.key)
        for lang in LANGS:
            parts = [row.sector, row.category_group, row.enum_group, row.enum_code, lang]
            values = [
                sql_text(amenity_id), sql_text(lang), sql_text(row.sector), sql_text(row.sector_label[lang]),
                sql_text(row.category_group), sql_text(row.category_label[lang]), sql_text(row.enum_group),
                sql_text(row.group_label[lang]), sql_text(row.enum_code), sql_text(row.enum_label[lang]),
            ]
            if explicit:
                values.append(sql_text(hash_text(parts)))
            values.extend(["true", "now()"])
            amenity_sql_rows.append((parts, hash_text(parts), amenity_id, lang))
            lines.append(
                f"INSERT INTO amenity ({', '.join(amenity_cols)}) VALUES ({', '.join(values)});"
            )
    map_cols = [
        "source", "map_type", "enum_map_value", "enum_group_code", "enum_code", "is_active", "updated_at",
    ]
    for row in seed.maps:
        values = [
            sql_text(row.source), sql_text(row.map_type), sql_text(row.enum_map_value),
            sql_text(row.enum_group), sql_text(row.enum_code), "true", "now()",
        ]
        lines.append(
            f"INSERT INTO amenity_map_source ({', '.join(map_cols)}) VALUES ({', '.join(values)});"
        )
    policy_cols = [
        "policy_id", "lang", "business_sector_code", "business_sector", "category_group_code",
        "category_group", "policy_group_code", "policy_group", "group_policy_code", "group_policy",
        "policy_code", "policy", "enum", "sort_order",
    ]
    if explicit:
        policy_cols.append("policy_hash")
    policy_cols.extend(["is_active", "updated_at"])
    policy_sql_rows = []
    for row in seed.policies:
        policy_id = value_id("policy", row.key)
        for lang in LANGS:
            parts = [row.sector, row.category_group, row.policy_group, row.group_policy, row.policy_code, lang]
            values = [
                sql_text(policy_id), sql_text(lang), sql_text(row.sector), sql_text(row.sector_label[lang]),
                sql_text(row.category_group), _lang_rows(row.category_label, lang),
                sql_text(row.policy_group), _lang_rows(row.policy_group_label, lang),
                sql_text(row.group_policy), _lang_rows(row.group_policy_label, lang),
                sql_text(row.policy_code), _lang_rows(row.policy_label, lang),
                sql_text(row.enum), "NULL" if row.sort_order is None else str(row.sort_order),
            ]
            if explicit:
                values.append(sql_text(hash_text(parts)))
            values.extend(["true", "now()"])
            policy_sql_rows.append((parts, hash_text(parts), policy_id, lang))
            lines.append(
                f"INSERT INTO policy ({', '.join(policy_cols)}) VALUES ({', '.join(values)});"
            )
    lines.extend(_checks(amenity_sql_rows[:3], policy_sql_rows[:3]))
    lines.append("COMMIT;")
    lines.append("")
    return "\n".join(lines)


def _checks(amenity_sample, policy_sample) -> list[str]:
    sample_sql = []
    for _parts, digest, row_id, lang in amenity_sample:
        sample_sql.append(
            "    IF (SELECT a.amenity_hash FROM amenity AS a"
            f" WHERE a.amenity_id = {sql_text(row_id)} AND a.lang = {sql_text(lang)})"
            f" IS DISTINCT FROM {sql_text(digest)} THEN"
        )
        sample_sql.append("        RAISE EXCEPTION 'pm_seed: python_parity amenity';")
        sample_sql.append("    END IF;")
    for _parts, digest, row_id, lang in policy_sample:
        sample_sql.append(
            "    IF (SELECT p.policy_hash FROM policy AS p"
            f" WHERE p.policy_id = {sql_text(row_id)} AND p.lang = {sql_text(lang)})"
            f" IS DISTINCT FROM {sql_text(digest)} THEN"
        )
        sample_sql.append("        RAISE EXCEPTION 'pm_seed: python_parity policy';")
        sample_sql.append("    END IF;")
    return [
        "DO $$",
        "DECLARE",
        "    n int;",
        "BEGIN",
        "    IF (SELECT count(*) FROM business_sector) <> 11 THEN",
        "        RAISE EXCEPTION 'pm_seed: business_sector count';",
        "    END IF;",
        "    IF (SELECT count(*) FROM business_category) <> 142 THEN",
        "        RAISE EXCEPTION 'pm_seed: business_category count';",
        "    END IF;",
        "    IF (SELECT count(*) FROM amenity_group) <> 17 THEN",
        "        RAISE EXCEPTION 'pm_seed: amenity_group count';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT 1 FROM amenity_group AS g",
        "        WHERE g.code IN (",
        "              'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "              'business_model', 'vehicle_types', 'business_type')",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: amenity_group contains category group';",
        "    END IF;",
        "    IF (SELECT count(*) FROM amenity AS a) <> 609 THEN",
        "        RAISE EXCEPTION 'pm_seed: amenity count';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT 1 FROM amenity AS a",
        "        WHERE a.enum_group_code IN (",
        "              'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "              'business_model', 'vehicle_types', 'business_type')",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: amenity contains category row';",
        "    END IF;",
        "    IF (SELECT count(*) FROM amenity_map_source AS m) <> 934 THEN",
        "        RAISE EXCEPTION 'pm_seed: amenity_map_source count';",
        "    END IF;",
        "    IF (SELECT count(*) FROM policy AS p) <> 504 THEN",
        "        RAISE EXCEPTION 'pm_seed: policy count';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT a.business_sector_code, a.category_group_code, a.enum_group_code, a.enum_code",
        "        FROM amenity AS a",
        "        GROUP BY a.business_sector_code, a.category_group_code, a.enum_group_code, a.enum_code",
        "        HAVING count(DISTINCT a.amenity_id) <> 1 OR count(*) <> 3",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: amenity id lang';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT p.business_sector_code, p.category_group_code, p.policy_group_code,",
        "               p.group_policy_code, p.policy_code",
        "        FROM policy AS p",
        "        GROUP BY p.business_sector_code, p.category_group_code, p.policy_group_code,",
        "                 p.group_policy_code, p.policy_code",
        "        HAVING count(DISTINCT p.policy_id) <> 1 OR count(*) <> 3",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: policy id lang';",
        "    END IF;",
        "    IF EXISTS (",
        "        WITH master_all AS (",
        "            SELECT a.enum_group_code, a.enum_code, a.lang, a.amenity_id AS master_id",
        "            FROM amenity AS a",
        "            UNION ALL",
        "            SELECT bc.group_code AS enum_group_code, bc.code AS enum_code,",
        "                   l.lang, bc.id::text AS master_id",
        "            FROM business_category AS bc",
        "            CROSS JOIN (VALUES ('vi'), ('en'), ('ko')) AS l(lang)",
        "            WHERE bc.labels ? l.lang",
        "        )",
        "        SELECT m.source, m.map_type, m.enum_map_value, m.enum_group_code, m.enum_code, l.lang",
        "        FROM amenity_map_source AS m",
        "        CROSS JOIN (VALUES ('vi'), ('en'), ('ko')) AS l(lang)",
        "        LEFT JOIN master_all AS ma",
        "          ON ma.enum_group_code = m.enum_group_code",
        "         AND ma.enum_code = m.enum_code",
        "         AND ma.lang = l.lang",
        "        GROUP BY m.source, m.map_type, m.enum_map_value, m.enum_group_code, m.enum_code, l.lang",
        "        HAVING count(ma.master_id) <> 1",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: map lang match';",
        "    END IF;",
        "    IF EXISTS (",
        "        WITH master_vi AS (",
        "            SELECT a.business_sector_code, a.enum_group_code, a.enum_code",
        "            FROM amenity AS a",
        "            WHERE a.lang = 'vi'",
        "            UNION ALL",
        "            SELECT bc.business_sector_code, bc.group_code AS enum_group_code, bc.code AS enum_code",
        "            FROM business_category AS bc",
        "        )",
        "        SELECT mv.business_sector_code, m.enum_group_code, m.enum_map_value",
        "        FROM amenity_map_source AS m",
        "        JOIN master_vi AS mv",
        "          ON mv.enum_group_code = m.enum_group_code",
        "         AND mv.enum_code = m.enum_code",
        "        WHERE m.source = 'partner'",
        "        GROUP BY mv.business_sector_code, m.enum_group_code, m.enum_map_value",
        "        HAVING count(DISTINCT m.enum_code) <> 1",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: partner tuple';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT m.enum_map_value",
        "        FROM amenity_map_source AS m",
        "        JOIN business_category AS bc",
        "          ON bc.group_code = m.enum_group_code",
        "         AND bc.code = m.enum_code",
        "        WHERE m.source = 'google' AND m.map_type = 'gg_type'",
        "        GROUP BY m.enum_map_value",
        "        HAVING count(DISTINCT m.enum_code) <> 1",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: google place type';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT bc.business_sector_code",
        "        FROM business_category AS bc",
        "        GROUP BY bc.business_sector_code",
        "        HAVING count(DISTINCT bc.group_code) <> 1",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: place pair';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT 1 FROM business_category AS bc",
        "        WHERE bc.business_sector_code = 'tour_n_activities'",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: tour place pair';",
        "    END IF;",
        "    SELECT count(*) INTO n FROM amenity_map_source AS m",
        "    WHERE m.enum_group_code IN (",
        "          'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "          'business_model', 'vehicle_types', 'business_type');",
        "    IF n <> 448 THEN RAISE EXCEPTION 'pm_seed: category map count %', n; END IF;",
        "    SELECT count(*) INTO n FROM amenity_map_source AS m",
        "    WHERE m.enum_group_code NOT IN (",
        "          'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "          'business_model', 'vehicle_types', 'business_type');",
        "    IF n <> 486 THEN RAISE EXCEPTION 'pm_seed: amenity map count %', n; END IF;",
        "    IF EXISTS (",
        "        SELECT 1 FROM amenity AS a",
        "        WHERE a.amenity_hash IS DISTINCT FROM md5(concat_ws('|',",
        "            a.business_sector_code, a.category_group_code, a.enum_group_code, a.enum_code, a.lang",
        "        ))::uuid::text",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: formula_parity amenity';",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT 1 FROM policy AS p",
        "        WHERE p.policy_hash IS DISTINCT FROM md5(concat_ws('|',",
        "            p.business_sector_code, p.category_group_code, p.policy_group_code,",
        "            p.group_policy_code, p.policy_code, p.lang",
        "        ))::uuid::text",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_seed: formula_parity policy';",
        "    END IF;",
        *sample_sql,
        "END $$;",
    ]


def render_reconcile(seed: Seed, schema: str = "poi_mgmt") -> str:
    if not SCHEMA_RE.fullmatch(schema):
        raise ValueError(f"schema không hợp lệ: {schema}")
    new_amenity_tuples: list[tuple[str, str, str, str, str, str, str, str, str, str, str]] = []
    for row in seed.new_partner_amenities:
        aid = value_id("amenity", row.key)
        for lang in LANGS:
            parts = [row.sector, row.category_group, row.enum_group, row.enum_code, lang]
            new_amenity_tuples.append((
                aid,
                lang,
                row.sector,
                row.sector_label[lang],
                row.category_group,
                row.category_label[lang],
                row.enum_group,
                row.group_label[lang],
                row.enum_code,
                row.enum_label[lang],
                hash_text(parts),
            ))

    lines: list[str] = [
        "-- Patch reconcile Portal DEV/existing DBs: tách business_category khỏi amenity, bỏ 7 amenity_group, thêm 9 amenity + 122 map partner + 3 trigger updated_at.",
        "-- Sinh bởi scripts/portal_master_seed/gen_portal_master_seed.py (task 20261228-refactor-amenity-business-category, D-01..D-06).",
        "-- Chạy tay qua psql bằng role pgadmin (không dùng Flyway). Chạy lại hoàn toàn idempotent (0 dòng đổi).",
        "-- Không UPDATE, không DROP, không có lệnh psql bắt đầu bằng \\.",
        "-- Backup khuyến nghị trước khi chạy: pg_dump -t poi_mgmt.amenity -t poi_mgmt.amenity_group.",
        "BEGIN;",
        "SET LOCAL TimeZone = 'UTC';",
        f"SET LOCAL search_path TO {schema};",
        "SET LOCAL lock_timeout = '10s';",
        "SET LOCAL statement_timeout = '120s';",
        "LOCK TABLE business_sector, business_category, amenity_group, amenity, amenity_map_source"
        " IN SHARE ROW EXCLUSIVE MODE;",
        "",
        "DO $$",
        "DECLARE",
        "    n int;",
        "BEGIN",
        "    IF current_schema() IS NULL THEN",
        "        RAISE EXCEPTION 'pm_reconcile: schema trong search_path không tồn tại';",
        "    END IF;",
        "    IF to_regclass('amenity') IS NULL",
        "       OR to_regclass('amenity_map_source') IS NULL",
        "       OR to_regclass('policy') IS NULL",
        "       OR to_regclass('business_sector') IS NULL",
        "       OR to_regclass('business_category') IS NULL",
        "       OR to_regclass('amenity_group') IS NULL THEN",
        "        RAISE EXCEPTION 'pm_reconcile: thiếu bảng trong schema %', current_schema();",
        "    END IF;",
        "    IF to_regprocedure('pm_set_updated_at()') IS NULL THEN",
        "        RAISE EXCEPTION 'pm_reconcile: thiếu pm_set_updated_at(), chạy patch_pm_updated_at_trigger.pg.sql trước';",
        "    END IF;",
        "    -- I-11: không xóa dòng category nào ở amenity nếu chưa có đủ trong business_category kèm nhãn vi/en/ko.",
        "    SELECT count(*) INTO n",
        "    FROM (",
        "        SELECT DISTINCT a.enum_group_code, a.enum_code",
        "        FROM amenity AS a",
        "        WHERE a.enum_group_code IN (",
        "            'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "            'business_model', 'vehicle_types', 'business_type'",
        "        )",
        "    ) AS old_cat",
        "    LEFT JOIN business_category AS bc",
        "        ON bc.group_code = old_cat.enum_group_code",
        "       AND bc.code = old_cat.enum_code",
        "       AND bc.labels ?& ARRAY['vi', 'en', 'ko']",
        "    WHERE bc.id IS NULL;",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: % mã category ở amenity chưa khớp business_category (vi/en/ko)', n;",
        "    END IF;",
        "    -- I-12: chặn lệch amenity_id nếu hash đã tồn tại với amenity_id khác.",
        "    SELECT count(*) INTO n",
        "    FROM (",
        "        VALUES",
    ]
    for idx, item in enumerate(new_amenity_tuples):
        comma = "," if idx + 1 < len(new_amenity_tuples) else ""
        lines.append(f"            ({sql_text(item[0])}, {sql_text(item[10])}){comma}")
    lines.extend([
        "    ) AS exp(amenity_id, amenity_hash)",
        "    INNER JOIN amenity AS a",
        "        ON a.amenity_hash = exp.amenity_hash",
        "       AND a.amenity_id <> exp.amenity_id;",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: % amenity_hash đã tồn tại với amenity_id khác generator', n;",
        "    END IF;",
        "    -- Kiểm tra trôi nhãn (chỉ NOTICE, không UPDATE dòng thuộc sở hữu Portal theo I-10).",
        "    SELECT count(*) INTO n",
        "    FROM (",
        "        VALUES",
    ])
    for idx, sec in enumerate(seed.sectors):
        comma = "," if idx + 1 < len(seed.sectors) else ""
        lines.append(f"            ({sql_text(sec.code)}, {sql_jsonb(sec.labels)}){comma}")
    lines.extend([
        "    ) AS exp_sec(code, labels)",
        "    INNER JOIN business_sector AS s",
        "        ON s.code = exp_sec.code",
        "       AND s.labels IS DISTINCT FROM exp_sec.labels;",
        "    IF n <> 0 THEN",
        "        RAISE NOTICE 'pm_reconcile: % dòng business_sector có nhãn khác seed chuẩn', n;",
        "    END IF;",
        "    SELECT count(*) INTO n",
        "    FROM (",
        "        VALUES",
    ])
    for idx, cat in enumerate(seed.categories):
        comma = "," if idx + 1 < len(seed.categories) else ""
        lines.append(
            f"            ({sql_text(cat.sector)}, {sql_text(cat.code)}, {sql_jsonb(cat.labels)}){comma}"
        )
    lines.extend([
        "    ) AS exp_cat(business_sector_code, code, labels)",
        "    INNER JOIN business_category AS bc",
        "        ON bc.business_sector_code = exp_cat.business_sector_code",
        "       AND bc.code = exp_cat.code",
        "       AND bc.labels IS DISTINCT FROM exp_cat.labels;",
        "    IF n <> 0 THEN",
        "        RAISE NOTICE 'pm_reconcile: % dòng business_category có nhãn khác seed chuẩn', n;",
        "    END IF;",
        "END $$;",
        "",
        "-- 1. Insert-missing business_sector (11), business_category (142), amenity_group (17).",
        "INSERT INTO business_sector (code, labels, is_active, updated_at) VALUES",
    ])
    for idx, sec in enumerate(seed.sectors):
        suffix = "," if idx + 1 < len(seed.sectors) else ""
        lines.append(f"    ({sql_text(sec.code)}, {sql_jsonb(sec.labels)}, true, now()){suffix}")
    lines.append("ON CONFLICT (code) DO NOTHING;")
    lines.append("")
    lines.append(
        "INSERT INTO business_category (business_sector_code, group_code, code, labels, is_active, updated_at) VALUES"
    )
    for idx, cat in enumerate(seed.categories):
        suffix = "," if idx + 1 < len(seed.categories) else ""
        lines.append(
            f"    ({sql_text(cat.sector)}, {sql_text(cat.group_code)}, {sql_text(cat.code)}, "
            f"{sql_jsonb(cat.labels)}, true, now()){suffix}"
        )
    lines.append("ON CONFLICT (business_sector_code, code) DO NOTHING;")
    lines.append("")
    lines.append("INSERT INTO amenity_group (code, labels, is_active, updated_at) VALUES")
    for idx, grp in enumerate(seed.amenity_groups):
        suffix = "," if idx + 1 < len(seed.amenity_groups) else ""
        lines.append(f"    ({sql_text(grp.code)}, {sql_jsonb(grp.labels)}, true, now()){suffix}")
    lines.append("ON CONFLICT (code) DO NOTHING;")
    lines.extend([
        "",
        "-- 2. Xóa 7 group_code của business_category khỏi amenity_group (D-02).",
        "DELETE FROM amenity_group",
        "WHERE code IN (",
        "    'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "    'business_model', 'vehicle_types', 'business_type'",
        ");",
        "",
        "-- 3. Xóa các dòng business_category cũ khỏi amenity (D-01).",
        "DELETE FROM amenity",
        "WHERE enum_group_code IN (",
        "    'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "    'business_model', 'vehicle_types', 'business_type'",
        ");",
        "",
        "-- 4. Bổ sung 9 amenity Partner mới (27 dòng ngôn ngữ) với uuid5 và amenity_hash từ generator (D-03, I-12).",
        "INSERT INTO amenity (",
        "    amenity_id, lang, business_sector_code, business_sector, category_group_code,",
        "    category_group, enum_group_code, amenity_group, enum_code, enum_label,",
        "    amenity_hash, is_active, updated_at",
        ") VALUES",
    ])
    for idx, item in enumerate(new_amenity_tuples):
        suffix = "," if idx + 1 < len(new_amenity_tuples) else ""
        vals = ", ".join(sql_text(x) for x in item)
        lines.append(f"    ({vals}, true, now()){suffix}")
    lines.extend([
        "ON CONFLICT ON CONSTRAINT amenity_hash_key DO NOTHING;",
        "",
        "-- 5. Bổ sung 122 dòng map Partner còn thiếu vào amenity_map_source (D-03).",
        "INSERT INTO amenity_map_source (",
        "    enum_map_id, source, map_type, enum_map_value, enum_group_code, enum_code, is_active, updated_at",
        ") VALUES",
    ])
    for idx, row in enumerate(seed.added_partner_maps):
        suffix = "," if idx + 1 < len(seed.added_partner_maps) else ""
        mid = value_id("amenity_map_source", row.key)
        lines.append(
            f"    ({sql_text(mid)}, {sql_text(row.source)}, {sql_text(row.map_type)}, "
            f"{sql_text(row.enum_map_value)}, {sql_text(row.enum_group)}, {sql_text(row.enum_code)}, "
            f"true, now()){suffix}"
        )
    lines.extend([
        "ON CONFLICT ON CONSTRAINT amenity_map_source_bk_key DO NOTHING;",
        "",
        "-- 6. Gắn 3 trigger BEFORE UPDATE updated_at cho 3 bảng mới (idempotent qua pg_trigger).",
        "DO $$",
        "BEGIN",
        "    IF NOT EXISTS (",
        "        SELECT 1 FROM pg_trigger AS t",
        "        WHERE NOT t.tgisinternal",
        "          AND t.tgrelid = 'business_sector'::regclass",
        "          AND t.tgname = 'business_sector_set_updated_at'",
        "    ) THEN",
        "        CREATE TRIGGER business_sector_set_updated_at",
        "            BEFORE UPDATE ON business_sector",
        "            FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();",
        "    END IF;",
        "    IF NOT EXISTS (",
        "        SELECT 1 FROM pg_trigger AS t",
        "        WHERE NOT t.tgisinternal",
        "          AND t.tgrelid = 'business_category'::regclass",
        "          AND t.tgname = 'business_category_set_updated_at'",
        "    ) THEN",
        "        CREATE TRIGGER business_category_set_updated_at",
        "            BEFORE UPDATE ON business_category",
        "            FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();",
        "    END IF;",
        "    IF NOT EXISTS (",
        "        SELECT 1 FROM pg_trigger AS t",
        "        WHERE NOT t.tgisinternal",
        "          AND t.tgrelid = 'amenity_group'::regclass",
        "          AND t.tgname = 'amenity_group_set_updated_at'",
        "    ) THEN",
        "        CREATE TRIGGER amenity_group_set_updated_at",
        "            BEFORE UPDATE ON amenity_group",
        "            FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();",
        "    END IF;",
        "END $$;",
        "",
        "-- Post-checks cuối trạng thái (I-10): sai bất kỳ điều kiện nào sẽ ROLLBACK.",
        "DO $$",
        "DECLARE",
        "    n int;",
        "BEGIN",
        "    SELECT count(*) INTO n FROM amenity AS a",
        "    WHERE a.enum_group_code IN (",
        "        'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "        'business_model', 'vehicle_types', 'business_type'",
        "    );",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: còn % dòng category trong amenity', n;",
        "    END IF;",
        "    SELECT count(*) INTO n FROM amenity_group AS g",
        "    WHERE g.code IN (",
        "        'main_category', 'core_competency', 'main_cuisine', 'business_category',",
        "        'business_model', 'vehicle_types', 'business_type'",
        "    );",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: còn % nhóm category trong amenity_group', n;",
        "    END IF;",
        "    SELECT count(*) INTO n FROM (",
        "        VALUES",
    ])
    for idx, grp in enumerate(seed.amenity_groups):
        comma = "," if idx + 1 < len(seed.amenity_groups) else ""
        lines.append(f"            ({sql_text(grp.code)}){comma}")
    lines.extend([
        "    ) AS exp_grp(code)",
        "    LEFT JOIN amenity_group AS g ON g.code = exp_grp.code",
        "    WHERE g.id IS NULL;",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: thiếu % mã amenity_group chuẩn', n;",
        "    END IF;",
        "    SELECT count(*) INTO n FROM (",
        "        VALUES",
    ])
    for idx, cat in enumerate(seed.categories):
        comma = "," if idx + 1 < len(seed.categories) else ""
        lines.append(
            f"            ({sql_text(cat.sector)}, {sql_text(cat.group_code)}, {sql_text(cat.code)}){comma}"
        )
    lines.extend([
        "    ) AS exp_cat(business_sector_code, group_code, code)",
        "    LEFT JOIN business_category AS bc",
        "        ON bc.business_sector_code = exp_cat.business_sector_code",
        "       AND bc.code = exp_cat.code",
        "       AND bc.group_code = exp_cat.group_code",
        "    WHERE bc.id IS NULL;",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: thiếu hoặc sai group_code ở % dòng business_category chuẩn', n;",
        "    END IF;",
        "    SELECT count(*) INTO n FROM (",
        "        VALUES",
    ])
    for idx, item in enumerate(new_amenity_tuples):
        comma = "," if idx + 1 < len(new_amenity_tuples) else ""
        lines.append(f"            ({sql_text(item[0])}, {sql_text(item[10])}){comma}")
    lines.extend([
        "    ) AS exp_am(amenity_id, amenity_hash)",
        "    LEFT JOIN amenity AS a",
        "        ON a.amenity_hash = exp_am.amenity_hash",
        "       AND a.amenity_id = exp_am.amenity_id",
        "    WHERE a.amenity_id IS NULL;",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: thiếu hoặc sai amenity_id ở %/27 dòng amenity mới', n;",
        "    END IF;",
        "    SELECT count(*) INTO n FROM (",
        "        VALUES",
    ])
    for idx, row in enumerate(seed.added_partner_maps):
        comma = "," if idx + 1 < len(seed.added_partner_maps) else ""
        lines.append(
            f"            ({sql_text(row.source)}, {sql_text(row.map_type)}, "
            f"{sql_text(row.enum_map_value)}, {sql_text(row.enum_group)}, {sql_text(row.enum_code)}){comma}"
        )
    lines.extend([
        "    ) AS exp_map(source, map_type, enum_map_value, enum_group_code, enum_code)",
        "    LEFT JOIN amenity_map_source AS m",
        "        ON m.source = exp_map.source",
        "       AND m.map_type = exp_map.map_type",
        "       AND m.enum_map_value = exp_map.enum_map_value",
        "       AND m.enum_group_code = exp_map.enum_group_code",
        "       AND m.enum_code = exp_map.enum_code",
        "    WHERE m.enum_map_id IS NULL;",
        "    IF n <> 0 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: thiếu %/122 dòng map partner mới', n;",
        "    END IF;",
        "    IF EXISTS (",
        "        SELECT 1",
        "        FROM amenity_map_source AS m",
        "        WHERE m.is_active",
        "          AND NOT EXISTS (",
        "              SELECT 1 FROM amenity AS a",
        "              WHERE a.enum_group_code = m.enum_group_code",
        "                AND a.enum_code = m.enum_code",
        "          )",
        "          AND NOT EXISTS (",
        "              SELECT 1 FROM business_category AS bc",
        "              WHERE bc.group_code = m.enum_group_code",
        "                AND bc.code = m.enum_code",
        "          )",
        "    ) THEN",
        "        RAISE EXCEPTION 'pm_reconcile: tồn tại dòng map active không trỏ tới amenity hoặc business_category';",
        "    END IF;",
        "    SELECT count(*) INTO n",
        "    FROM pg_trigger AS t",
        "    WHERE NOT t.tgisinternal",
        "      AND t.tgfoid = 'pm_set_updated_at()'::regprocedure",
        "      AND t.tgname IN (",
        "          'amenity_set_updated_at', 'amenity_map_source_set_updated_at', 'policy_set_updated_at',",
        "          'business_sector_set_updated_at', 'business_category_set_updated_at', 'amenity_group_set_updated_at'",
        "      )",
        "      AND t.tgrelid IN (",
        "          'amenity'::regclass, 'amenity_map_source'::regclass, 'policy'::regclass,",
        "          'business_sector'::regclass, 'business_category'::regclass, 'amenity_group'::regclass",
        "      )",
        "      AND (t.tgtype & 2) <> 0",
        "      AND (t.tgtype & 1) <> 0",
        "      AND (t.tgtype & 16) <> 0",
        "      AND (t.tgtype & 4) = 0;",
        "    IF n <> 6 THEN",
        "        RAISE EXCEPTION 'pm_reconcile: cần 6 trigger BEFORE UPDATE, có %', n;",
        "    END IF;",
        "END $$;",
        "",
        "COMMIT;",
        "",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the portal master seed SQL")
    parser.add_argument("--schema", required=True)
    parser.add_argument("--hash-mode", required=True, choices=("explicit", "generated"))
    parser.add_argument("--out", type=Path, default=repo_root() / "sql" / "portal" / "init" / "portal_master_seed.pg.sql")
    parser.add_argument(
        "--reconcile-out",
        type=Path,
        default=None,
        help="Optional output path for the idempotent DEV reconcile SQL patch.",
    )
    args = parser.parse_args(argv)
    if not SCHEMA_RE.fullmatch(args.schema):
        parser.error(f"schema không khớp {SCHEMA_RE.pattern}")
    seed = build()
    text = render(seed, args.schema, args.hash_mode)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    if args.reconcile_out is not None:
        args.reconcile_out.parent.mkdir(parents=True, exist_ok=True)
        args.reconcile_out.write_text(render_reconcile(seed, args.schema), encoding="utf-8", newline="\n")
    print(
        f"wrote {args.out} sectors={len(seed.sectors)} categories={len(seed.categories)}"
        f" amenity_groups={len(seed.amenity_groups)} amenity_values={len(seed.amenities)}"
        f" maps={len(seed.maps)} policy_values={len(seed.policies)} hash_mode={args.hash_mode}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
