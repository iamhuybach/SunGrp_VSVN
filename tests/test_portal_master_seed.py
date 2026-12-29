"""Contract tests for the portal master DDL and the generated seed."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DDL_PATH = ROOT / "sql" / "portal" / "init" / "portal_master_ddl.pg.sql"
SEED_PATH = ROOT / "sql" / "portal" / "init" / "portal_master_seed.pg.sql"
PATCH_PATH = ROOT / "sql" / "portal" / "patch_pm_updated_at_trigger.pg.sql"
RECONCILE_PATH = ROOT / "sql" / "portal" / "patch_reconcile_amenity_business_category.pg.sql"
PIPELINE = (
    ROOT / "pipelines" / "PL_VV_TRANSFORM_PM_TO_SILVER_FL_00"
    / "PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json"
)

_SPEC = importlib.util.spec_from_file_location(
    "gen_portal_master_seed",
    ROOT / "scripts" / "portal_master_seed" / "gen_portal_master_seed.py",
)
gen = importlib.util.module_from_spec(_SPEC)
sys.modules["gen_portal_master_seed"] = gen
_SPEC.loader.exec_module(gen)

SEED = gen.build(ROOT)
SQL = SEED_PATH.read_text(encoding="utf-8")
DDL = DDL_PATH.read_text(encoding="utf-8")

SNAKE_EXAMPLES = (
    ("Hotel", "main_category", "accommodation-hotel"),
    ("Swimming Pool", "general_amenities", "accommodation-swimming_pool"),
    ("24/7 Security", "safety_and_hygiene", "accommodation-24_7_security"),
    ("Campground/ Glamping", "main_category", "accommodation-campground_glamping"),
    ("Zoo-Aquarium", "main_category", "attraction-zoo_aquarium"),
    ("music_n_entertainment", "core_competency", "event-music_n_entertainment"),
    ("Bakery & Dessert", "main_cuisine", "f_n_b-bakery_n_dessert"),
    ("Bar & Pub/ Nightlife", "main_cuisine", "f_n_b-bar_n_pub_nightlife"),
    ("Outdoor/Al Fresco Seating", "facilities_and_ambience", "spa_n_wellness-outdoor_al_fresco_seating"),
    ("Private Dining Room (VIP)", "facilities_and_ambience", "spa_n_wellness-private_dining_room_vip"),
)
POLICY_SNAKE = (
    ("Non-Refundable", "non_refundable"),
    ("PERCENTAGE", "percentage"),
    ("FIXED_AMOUNT", "fixed_amount"),
    ("FIRST_NIGHT", "first_night"),
    ("Outside Food & Drink", "outside_food_n_drink"),
    ("Banners/Flags", "banners_flags"),
    ("Non-Smoking", "non_smoking"),
    ("In-store Pickup Only", "in_store_pickup_only"),
)

AMENITY_COLS = (
    "amenity_id", "lang", "business_sector_code", "business_sector", "category_group_code",
    "category_group", "enum_group_code", "amenity_group", "enum_code", "enum_label",
    "amenity_hash", "is_active", "created_at", "updated_at",
)
MAP_COLS = (
    "enum_map_id", "source", "map_type", "enum_map_value", "enum_group_code", "enum_code",
    "is_active", "created_at", "updated_at",
)
POLICY_COLS = (
    "policy_id", "lang", "business_sector_code", "business_sector", "category_group_code",
    "category_group", "policy_group_code", "policy_group", "group_policy_code", "group_policy",
    "policy_code", "policy", "enum", "sort_order", "policy_hash", "is_active", "created_at", "updated_at",
)
POLICY_NULLABLE = {"category_group", "group_policy", "policy", "enum", "sort_order"}
SECTOR_COLS = ("id", "code", "labels", "is_active", "created_at", "updated_at")
CATEGORY_COLS = (
    "id", "business_sector_code", "group_code", "code", "labels", "is_active", "created_at", "updated_at",
)
AMENITY_GROUP_COLS = ("id", "code", "labels", "is_active", "created_at", "updated_at")
CONSTRAINTS = (
    "amenity_pkey", "amenity_hash_key", "policy_pkey", "policy_hash_key",
    "amenity_map_source_pkey", "amenity_map_source_bk_key",
    "amenity_updated_at_idx", "amenity_map_source_updated_at_idx", "policy_updated_at_idx",
    "amenity_map_source_type_ck", "amenity_hash_formula_ck", "policy_hash_formula_ck",
    "idx_business_sector_active_order", "idx_business_sector_updated_at",
    "idx_business_category_active_order", "idx_business_category_group_code", "idx_business_category_updated_at",
    "idx_amenity_group_active_order", "idx_amenity_group_updated_at",
)


def _strip_comments(sql: str) -> str:
    return re.sub(r"--.*?$", "", sql, flags=re.M)


def _inserts(table: str) -> list[tuple[list[str], list[str]]]:
    rows = []
    pattern = re.compile(rf"^INSERT INTO {table} \(([^)]+)\) VALUES \((.*)\);$")
    for line in SQL.splitlines():
        match = pattern.match(line)
        if match:
            cols = [part.strip() for part in match.group(1).split(",")]
            rows.append((cols, _split_values(match.group(2))))
    return rows


def _split_values(body: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    quoted = False
    i = 0
    while i < len(body):
        char = body[i]
        if char == "'":
            if quoted and i + 1 < len(body) and body[i + 1] == "'":
                buf.append("''")
                i += 2
                continue
            quoted = not quoted
            buf.append(char)
        elif char == "," and not quoted:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(char)
        i += 1
    parts.append("".join(buf).strip())
    return parts


def _unquote(token: str):
    if token == "NULL":
        return None
    if token == "true":
        return True
    if token == "now()":
        return "now()"
    if token.isdigit():
        return int(token)
    if len(token) >= 2 and token[0] == "'" and token[-1] == "'":
        return token[1:-1].replace("''", "'")
    raise AssertionError(token)


def _row_dict(cols: list[str], values: list[str]) -> dict:
    return {col: _unquote(value) for col, value in zip(cols, values, strict=True)}


def _create_columns(sql: str) -> dict[str, list[tuple[str, bool]]]:
    found = {}
    for match in re.finditer(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+) \((.*?)\n\);", sql, re.S):
        cols = []
        for col in re.finditer(
            r"^    (\w+)\s+(?:text|boolean|timestamptz|integer|uuid|jsonb|varchar\(\d+\))(.*)$",
            match.group(2),
            re.M,
        ):
            tail = col.group(2)
            nullable = ("NOT NULL" not in tail) and ("PRIMARY KEY" not in tail)
            cols.append((col.group(1), nullable))
        found[match.group(1)] = cols
    return found


def test_seed_file_matches_generator():
    assert SQL == gen.render(SEED, "poi_mgmt", "explicit")


def test_seed_counts():
    assert len(SEED.sectors) == 11
    assert len(SEED.categories) == 142
    assert len(SEED.amenity_groups) == 17
    assert len(_inserts("amenity")) == 609
    assert len(_inserts("amenity_map_source")) == 934
    assert len(_inserts("policy")) == 504
    assert len(SEED.amenities) == 203
    assert len(SEED.new_partner_amenities) == 9
    assert len(SEED.added_partner_maps) == 122
    assert len(SEED.maps) == 934
    assert len(SEED.policies) == 168
    body = _strip_comments(SQL)
    assert "pm_seed: category map count" in body
    assert "pm_seed: amenity map count" in body
    assert "IF n <> 448" in body
    assert "IF n <> 486" in body


def test_seed_ids_shared_across_lang():
    grouped: dict[tuple, set] = {}
    langs: dict[tuple, set] = {}
    for cols, values in _inserts("amenity"):
        row = _row_dict(cols, values)
        key = (row["business_sector_code"], row["category_group_code"], row["enum_group_code"], row["enum_code"])
        grouped.setdefault(key, set()).add(row["amenity_id"])
        langs.setdefault(key, set()).add(row["lang"])
    assert all(len(ids) == 1 and langs[key] == {"vi", "en", "ko"} for key, ids in grouped.items())
    grouped = {}
    langs = {}
    for cols, values in _inserts("policy"):
        row = _row_dict(cols, values)
        key = (
            row["business_sector_code"], row["category_group_code"], row["policy_group_code"],
            row["group_policy_code"], row["policy_code"],
        )
        grouped.setdefault(key, set()).add(row["policy_id"])
        langs.setdefault(key, set()).add(row["lang"])
    assert all(len(ids) == 1 and langs[key] == {"vi", "en", "ko"} for key, ids in grouped.items())


def test_seed_snake_examples():
    codes = {(row.enum_group, row.enum_code) for row in SEED.amenities} | {
        (cat.group_code, cat.code) for cat in SEED.categories
    }
    partner = {(row.enum_map_value, row.enum_group, row.enum_code) for row in SEED.maps if row.source == "partner"}
    for raw, group, code in SNAKE_EXAMPLES:
        assert (group, code) in codes
        assert (raw, group, code) in partner
        assert gen.snake(raw) == code.split("-", 1)[1]
    enums = {row.enum: row.policy_code for row in SEED.policies if row.enum}
    for raw, code in POLICY_SNAKE:
        assert enums[raw] == code
        assert gen.snake(raw) == code


def test_seed_hash_formula():
    for cols, values in _inserts("amenity"):
        row = _row_dict(cols, values)
        parts = [
            row["business_sector_code"], row["category_group_code"], row["enum_group_code"],
            row["enum_code"], row["lang"],
        ]
        assert row["amenity_hash"] == gen.hash_text(parts)
    for cols, values in _inserts("policy"):
        row = _row_dict(cols, values)
        parts = [
            row["business_sector_code"], row["category_group_code"], row["policy_group_code"],
            row["group_policy_code"], row["policy_code"], row["lang"],
        ]
        assert row["policy_hash"] == gen.hash_text(parts)


def test_seed_hash_parity_sample():
    amenity = [_row_dict(cols, values) for cols, values in _inserts("amenity")[:3]]
    policy = [_row_dict(cols, values) for cols, values in _inserts("policy")[:3]]
    assert len({row["amenity_id"] for row in amenity}) == 1
    assert [row["lang"] for row in amenity] == ["vi", "en", "ko"]
    assert len({row["policy_id"] for row in policy}) == 1
    assert [row["lang"] for row in policy] == ["vi", "en", "ko"]
    for row in amenity:
        digest = gen.hash_text([
            row["business_sector_code"], row["category_group_code"], row["enum_group_code"],
            row["enum_code"], row["lang"],
        ])
        assert row["amenity_hash"] == digest
        assert f"a.amenity_id = '{row['amenity_id']}' AND a.lang = '{row['lang']}'" in SQL
        assert f"IS DISTINCT FROM '{digest}'" in SQL
    for row in policy:
        digest = gen.hash_text([
            row["business_sector_code"], row["category_group_code"], row["policy_group_code"],
            row["group_policy_code"], row["policy_code"], row["lang"],
        ])
        assert row["policy_hash"] == digest
        assert f"p.policy_id = '{row['policy_id']}' AND p.lang = '{row['lang']}'" in SQL
        assert f"IS DISTINCT FROM '{digest}'" in SQL
    assert "pm_seed: python_parity amenity" in SQL
    assert "pm_seed: python_parity policy" in SQL
    assert "pm_seed: formula_parity amenity" in SQL
    assert "pm_seed: formula_parity policy" in SQL


def test_seed_sql_single_transaction_and_checks():
    body = _strip_comments(SQL)
    assert body.count("BEGIN;") == 1
    assert body.count("COMMIT;") == 1
    assert body.count("SET LOCAL search_path TO poi_mgmt;") == 1
    assert (
        "LOCK TABLE business_sector, business_category, amenity_group, amenity, amenity_map_source, policy"
        " IN EXCLUSIVE MODE;"
    ) in body
    assert not any(line.startswith("\\") for line in SQL.splitlines())
    assert "pm_seed: bảng đã có dữ liệu" in body
    for table, forbidden in (
        ("amenity", ("created_at", "enum_map_id")),
        ("amenity_map_source", ("created_at", "enum_map_id")),
        ("policy", ("created_at", "enum_map_id")),
    ):
        cols = _inserts(table)[0][0]
        assert "updated_at" in cols
        assert "now()" in _inserts(table)[0][1]
        for name in forbidden:
            assert name not in cols
    assert "amenity_hash" in _inserts("amenity")[0][0]
    assert "policy_hash" in _inserts("policy")[0][0]


def test_seed_quotes_escaped():
    assert gen.sql_text("a'b") == "'a''b'"
    assert gen.sql_text(None) == "NULL"
    for table in ("amenity", "amenity_map_source", "policy"):
        for cols, values in _inserts(table):
            assert len(cols) == len(values)
            for token in values:
                if token.startswith("'"):
                    assert token.endswith("'")
                    assert token.count("'") % 2 == 0


def test_portal_ddl_contract():
    body = _strip_comments(DDL)
    columns = _create_columns(DDL)
    assert list(columns) == [
        "amenity", "amenity_map_source", "policy",
        "business_sector", "business_category", "amenity_group",
    ]
    assert [name for name, _ in columns["amenity"]] == list(AMENITY_COLS)
    assert [name for name, _ in columns["amenity_map_source"]] == list(MAP_COLS)
    assert [name for name, _ in columns["policy"]] == list(POLICY_COLS)
    assert [name for name, _ in columns["business_sector"]] == list(SECTOR_COLS)
    assert [name for name, _ in columns["business_category"]] == list(CATEGORY_COLS)
    assert [name for name, _ in columns["amenity_group"]] == list(AMENITY_GROUP_COLS)
    assert sum(len(cols) for cols in columns.values()) == 61
    for table, cols in columns.items():
        for name, nullable in cols:
            if (table == "policy" and name in POLICY_NULLABLE) or (
                table == "business_category" and name == "group_code"
            ):
                assert nullable
            else:
                assert not nullable
    for name in CONSTRAINTS:
        assert name in body
    assert body.count("BEGIN;") == 1
    assert body.count("COMMIT;") == 1
    assert len(re.findall(r"^SET LOCAL search_path TO \w+;$", DDL, re.M)) == 1
    for word in (r"\bDROP\b", r"\bGRANT\b", r"\bALTER\b", r"\bCREATE\s+SCHEMA\b", r"\bTRIGGER\b"):
        assert re.search(word, body) is None
    assert "concat_ws" not in body
    assert "GENERATED" not in body
    assert "pm_set_updated_at" not in body
    assert "amenity_hash_formula_ck" in body and "policy_hash_formula_ck" in body
    assert "::uuid::text" in body


def test_portal_schema_consistent():
    paths = re.findall(r"^SET LOCAL search_path TO (\w+);$", DDL + "\n" + SQL, re.M)
    assert paths == ["poi_mgmt", "poi_mgmt"]
    assert gen.SCHEMA_RE.fullmatch("poi_mgmt")
    if PIPELINE.is_file():
        text = PIPELINE.read_text(encoding="utf-8")
        assert '"v_portal_schema"' in text
        assert "poi_mgmt" in text


def test_portal_updated_at_patch_contract():
    """GATE-003 / D-102 / D-06: trigger BEFORE UPDATE gán updated_at = now() cho 6 bảng (fresh env)."""
    text = PATCH_PATH.read_text(encoding="utf-8")
    body = _strip_comments(text)
    assert body.count("BEGIN;") == 1 and body.count("COMMIT;") == 1
    assert body.index("BEGIN;") < body.index("SET LOCAL search_path TO poi_mgmt;") < body.index("COMMIT;")
    assert re.findall(r"^SET LOCAL search_path TO (\w+);$", text, re.M) == ["poi_mgmt"]
    for word in ("DROP", "GRANT", "ALTER", r"CREATE\s+SCHEMA", r"OR\s+REPLACE"):
        assert re.search(rf"(?<!\w){word}(?!\w)", body) is None, word
    assert not re.search(r"(?m)^\\", text)
    assert "to_regprocedure('pm_set_updated_at()') IS NOT NULL" in body
    assert "NEW.updated_at := now();" in body
    assert "created_at" not in body
    for table in (
        "amenity", "amenity_map_source", "policy",
        "business_sector", "business_category", "amenity_group",
    ):
        assert re.search(
            rf"CREATE TRIGGER {table}_set_updated_at\s+BEFORE UPDATE ON {table}\s+"
            r"FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at\(\);",
            body,
        ), table
    assert body.count("CREATE TRIGGER ") == 6
    assert "INSERT" not in body.split("CREATE FUNCTION", 1)[1].split("DECLARE n int;", 1)[0]
    assert "IF n <> 6 THEN" in body
    assert "pm_set_updated_at" not in _strip_comments(DDL)


def test_portal_reconcile_patch_contract():
    """I-10, I-11, I-12: reconcile SQL khớp generator diff, idempotent, không UPDATE/DROP."""
    text = RECONCILE_PATH.read_text(encoding="utf-8")
    assert text == gen.render_reconcile(SEED, "poi_mgmt")
    body = _strip_comments(text)
    assert body.count("BEGIN;") == 1 and body.count("COMMIT;") == 1
    assert "SET LOCAL search_path TO poi_mgmt;" in body
    assert "SET LOCAL lock_timeout = '10s';" in body
    assert "SET LOCAL statement_timeout = '120s';" in body
    assert not re.search(r"(?m)^\\", text)
    for word in (r"\bDROP\b", r"\bALTER\b", r"\bTRUNCATE\b", r"\bGRANT\b"):
        assert re.search(word, body) is None, word
    # Chỉ có UPDATE trong BEFORE UPDATE ON (trigger), không có câu lệnh UPDATE bảng.
    assert re.search(r"(?<!BEFORE\s)\bUPDATE\b", body) is None
    deletes = re.findall(r"DELETE FROM\s+(\w+)", body)
    assert deletes == ["amenity_group", "amenity"]
    assert body.count("CREATE TRIGGER ") == 3
    for row in SEED.new_partner_amenities:
        aid = gen.value_id("amenity", row.key)
        assert aid in body
        for lang in gen.LANGS:
            digest = gen.hash_text([row.sector, row.category_group, row.enum_group, row.enum_code, lang])
            assert digest in body
    for row in SEED.added_partner_maps:
        mid = gen.value_id("amenity_map_source", row.key)
        assert mid in body
        assert gen.sql_text(row.enum_map_value) in body
