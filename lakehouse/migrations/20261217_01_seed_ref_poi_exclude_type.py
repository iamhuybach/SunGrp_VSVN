from __future__ import annotations

from pathlib import Path
from typing import Any

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog
from lakehouse.vsvn_core.catalog_apply.reconciler import render_create_table_sql
from lakehouse.vsvn_core.migrations.kit import MigrationSpec, compute_checksum

MIGRATION_ID = "20261217_01_seed_ref_poi_exclude_type"
TARGET_FQ = "lh_vv_silver.dbo.ref_poi_exclude_type"
DEFAULT_SOURCE_NAME = "google"
DEFAULT_DESCRIPTION = "non_tourism_exclude"
FORBIDDEN_GENERIC_TYPES: frozenset[str] = frozenset({"establishment", "point_of_interest"})

EXCLUDE_TYPES: tuple[str, ...] = (
    "accounting",
    "barber_shop",
    "bicycle_store",
    "body_piercing_shop",
    "car_dealer",
    "car_repair",
    "cell_phone_store",
    "dentist",
    "doctor",
    "electronics_store",
    "fitness_center",
    "funeral_home",
    "furniture_store",
    "gym",
    "hair_removal_service",
    "hardware_store",
    "home_improvement_store",
    "insurance_agency",
    "karaoke",
    "lawyer",
    "moving_company",
    "pilates_studio",
    "real_estate_agency",
    "recreation_center",
    "sporting_goods_store",
    "sports_club",
    "storage",
    "tattoo_parlor",
    "veterinary_care",
    "yoga_studio",
)


def _ddl_sql(repo_root: Path) -> str:
    manifest = load_catalog(repo_root)
    for spec in manifest.tables:
        if spec["fq"] == TARGET_FQ:
            return render_create_table_sql(spec)
    raise KeyError(f"Missing catalog table spec: {TARGET_FQ}")


def _validate_seed_list(types: tuple[str, ...]) -> None:
    normalized = [t.strip().lower() for t in types]
    if len(normalized) != 30 or len(set(normalized)) != 30:
        raise ValueError(f"Expected 30 unique exclude types, got {len(normalized)}")
    bad = set(normalized) & FORBIDDEN_GENERIC_TYPES
    if bad:
        raise ValueError(f"Forbidden generic types in seed: {sorted(bad)}")


def build_seed_merge_sql(target_fq: str, source_name: str = DEFAULT_SOURCE_NAME) -> str:
    _validate_seed_list(EXCLUDE_TYPES)
    src = source_name.strip().lower().replace("'", "''")
    desc = DEFAULT_DESCRIPTION.replace("'", "''")
    values_sql = ",\n        ".join(f"('{src}', '{t}', true, '{desc}')" for t in EXCLUDE_TYPES)
    return (
        f"MERGE INTO {target_fq} AS t\n"
        f"USING (\n"
        f"    SELECT source_name, exclude_type, is_active, description\n"
        f"    FROM VALUES\n"
        f"        {values_sql}\n"
        f"    AS v(source_name, exclude_type, is_active, description)\n"
        f") AS s\n"
        f"ON lower(trim(t.source_name)) = s.source_name AND lower(trim(t.exclude_type)) = s.exclude_type\n"
        f"WHEN NOT MATCHED THEN INSERT\n"
        f"    (source_name, exclude_type, is_active, description, created_at, updated_at)\n"
        f"    VALUES (s.source_name, s.exclude_type, s.is_active, s.description, "
        f"current_timestamp(), current_timestamp())"
    )


def build_migration(repo_root: Path) -> MigrationSpec:
    _validate_seed_list(EXCLUDE_TYPES)
    ddl = _ddl_sql(repo_root)
    merge_sql = build_seed_merge_sql(TARGET_FQ)
    checksum = compute_checksum(Path(__file__).read_text(encoding="utf-8"))

    def plan_fn(spark: Any) -> dict[str, Any]:
        exists = bool(spark.catalog.tableExists(TARGET_FQ))
        existing_active: set[str] = set()
        if exists:
            rows = spark.sql(
                f"SELECT lower(trim(exclude_type)) AS t FROM {TARGET_FQ} "
                f"WHERE lower(trim(source_name)) = '{DEFAULT_SOURCE_NAME}' AND is_active = true"
            ).collect()
            existing_active = {str(r["t"]) for r in rows if r["t"] is not None}
        missing = sorted(set(EXCLUDE_TYPES) - existing_active)
        return {
            "target": TARGET_FQ,
            "exists": exists,
            "ddl": ddl,
            "expected_count": len(EXCLUDE_TYPES),
            "existing_active_count": len(existing_active),
            "missing_to_insert": missing,
        }

    def apply_fn(spark: Any) -> dict[str, Any]:
        spark.sql(ddl)
        spark.sql(merge_sql)
        return {"target": TARGET_FQ, "seeded_count": len(EXCLUDE_TYPES)}

    def verify_fn(spark: Any) -> list[str]:
        if not spark.catalog.tableExists(TARGET_FQ):
            return [f"{TARGET_FQ} missing after apply"]
        rows = spark.sql(
            f"SELECT lower(trim(source_name)) AS s, lower(trim(exclude_type)) AS t, is_active "
            f"FROM {TARGET_FQ}"
        ).collect()
        seen_keys: set[tuple[str, str]] = set()
        dups: list[tuple[str, str]] = []
        active_google: set[str] = set()
        inactive_google: set[str] = set()
        generic_hits: list[str] = []
        for r in rows:
            s = str(r["s"] or "")
            t = str(r["t"] or "")
            key = (s, t)
            if key in seen_keys:
                dups.append(key)
            seen_keys.add(key)
            if t in FORBIDDEN_GENERIC_TYPES:
                generic_hits.append(t)
            if s == DEFAULT_SOURCE_NAME:
                if bool(r["is_active"]):
                    active_google.add(t)
                else:
                    inactive_google.add(t)
        errors: list[str] = []
        if dups:
            errors.append(f"Duplicate keys in {TARGET_FQ}: {sorted(dups)}")
        if generic_hits:
            errors.append(f"Forbidden generic types present: {sorted(set(generic_hits))}")
        expected_set = set(EXCLUDE_TYPES)
        missing = sorted(expected_set - active_google - inactive_google)
        extra = sorted((active_google | inactive_google) - expected_set)
        if missing:
            errors.append(f"Missing google exclude types: {missing}")
        if inactive_google & expected_set:
            errors.append(f"Deactivated expected types present: {sorted(inactive_google & expected_set)}")
        if extra:
            errors.append(f"Unexpected extra google types present: {extra}")
        return errors

    return MigrationSpec(
        migration_id=MIGRATION_ID,
        description="Create and idempotently seed lh_vv_silver.dbo.ref_poi_exclude_type (30 google types).",
        source_checksum=checksum,
        lock_id="wm_flow__REF_POI_EXCLUDE_TYPE",
        plan_fn=plan_fn,
        apply_fn=apply_fn,
        verify_fn=verify_fn,
    )
