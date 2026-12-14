from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class CatalogValidationError(ValueError):
    pass


@dataclass(frozen=True)
class CatalogManifest:
    tables: tuple[dict[str, Any], ...]
    registries: dict[str, tuple[dict[str, Any], ...]]
    pipelines: dict[str, tuple[dict[str, Any], ...]]
    watermarks: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tables": list(self.tables),
            "registries": {k: list(v) for k, v in self.registries.items()},
            "pipelines": {k: list(v) for k, v in self.pipelines.items()},
            "watermarks": list(self.watermarks),
        }


def _load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise CatalogValidationError(f"Expected YAML mapping in {path}")
    return data


def validate_table_spec(spec: dict[str, Any], source: Path) -> None:
    fq = str(spec.get("fq") or "").strip()
    if len(fq.split(".")) != 3:
        raise CatalogValidationError(f"{source}: invalid 3-part `fq` {fq!r}")
    cols = spec.get("columns")
    if not isinstance(cols, list) or not cols:
        raise CatalogValidationError(f"{source}: `columns` must be a non-empty list")
    seen_cols: set[str] = set()
    for col in cols:
        cname = str(col.get("name") or "").strip()
        ctype = str(col.get("spark_type") or "").strip()
        if not cname or not ctype:
            raise CatalogValidationError(f"{source}: column missing name/spark_type: {col!r}")
        key = cname.lower()
        if key in seen_cols:
            raise CatalogValidationError(f"{source}: duplicate column `{cname}`")
        seen_cols.add(key)

    pg = spec.get("postgres_serving")
    if isinstance(pg, dict) and pg.get("enabled"):
        # ADR-0006, INV-003
        pks = [str(c).lower() for c in (pg.get("primary_key") or [])]
        if not pks:
            raise CatalogValidationError(f"{source}: postgres_serving requires non-empty `primary_key`")
        pg_cols = [str(c.get("name", "")).lower() for c in (pg.get("columns") or [])]
        if "poi_id" in pg_cols and pks[0] != "poi_id":
            indexes = pg.get("indexes") or []
            has_poi_idx = any(
                isinstance(idx, dict)
                and idx.get("columns")
                and str(idx["columns"][0]).lower() == "poi_id"
                for idx in indexes
            )
            if not has_poi_idx:
                raise CatalogValidationError(
                    f"{source}: apps.{pg.get('table')} has `poi_id` not leading PK and lacks a `poi_id`-led index"
                )


def load_catalog(repo_root: Path) -> CatalogManifest:
    cat_dir = repo_root / "catalog"
    tables_dir = cat_dir / "tables"
    if not tables_dir.is_dir():
        raise CatalogValidationError(f"Catalog tables directory not found: {tables_dir}")

    tables: list[dict[str, Any]] = []
    seen_fq: set[str] = set()
    for path in sorted(tables_dir.rglob("*.yaml")):
        spec = _load_yaml(path)
        validate_table_spec(spec, path)
        fq_lower = str(spec["fq"]).lower()
        if fq_lower in seen_fq:
            raise CatalogValidationError(f"Duplicate table fq `{spec['fq']}` in {path}")
        seen_fq.add(fq_lower)
        tables.append(spec)
    tables.sort(key=lambda s: (int(s.get("order", 9999)), str(s["fq"])))

    registries: dict[str, tuple[dict[str, Any], ...]] = {}
    reg_root = cat_dir / "registry"
    if reg_root.is_dir():
        for src_dir in sorted(p for p in reg_root.iterdir() if p.is_dir()):
            entries = [_load_yaml(p) for p in sorted(src_dir.glob("*.yaml"))]
            entries.sort(key=lambda e: (int(e.get("order", 9999)), str(e.get("target_table", ""))))
            registries[src_dir.name] = tuple(entries)

    pipelines: dict[str, tuple[dict[str, Any], ...]] = {}
    watermarks: list[dict[str, Any]] = []
    pl_root = cat_dir / "pipelines"
    if pl_root.is_dir():
        for path in sorted(pl_root.glob("*.yaml")):
            doc = _load_yaml(path)
            if path.name == "watermarks.yaml":
                watermarks.extend(doc.get("watermarks") or [])
            else:
                pl_name = str(doc.get("pl_name") or path.stem)
                pipelines[pl_name] = tuple(doc.get("edges") or [])

    return CatalogManifest(
        tables=tuple(tables),
        registries=registries,
        pipelines=pipelines,
        watermarks=tuple(watermarks),
    )
