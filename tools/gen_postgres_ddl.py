from __future__ import annotations

import sys
from pathlib import Path

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog

GENERATED_REL = Path("services/data-serving-service/db/generated/srv_poi_tables.pg.sql")


def render_serving_postgres_ddl(repo_root: Path) -> str:
    # ADR-0006, INV-003
    manifest = load_catalog(repo_root)
    serving_specs = [
        t for t in manifest.tables
        if isinstance(t.get("postgres_serving"), dict) and t["postgres_serving"].get("enabled")
    ]
    blocks: list[str] = ["BEGIN;"]

    for spec in serving_specs:
        pg = spec["postgres_serving"]
        schema = str(pg.get("schema") or "apps")
        table = str(pg["table"])
        pk_cols = ", ".join(str(c) for c in pg["primary_key"])
        col_lines: list[str] = []
        for col in pg["columns"]:
            cname = str(col["name"])
            ptype = str(col["pg_type"])
            nn = "" if col.get("nullable", True) else " NOT NULL"
            col_lines.append(f"    {cname} {ptype}{nn},")
        col_lines.append(f"    PRIMARY KEY ({pk_cols})")
        table_sql = f"CREATE TABLE {schema}.{table} (\n" + "\n".join(col_lines) + "\n);"
        blocks.append(table_sql)

        for idx in pg.get("indexes") or []:
            idx_name = str(idx["name"])
            idx_cols = ", ".join(str(c) for c in idx["columns"])
            where_clause = str(idx.get("where") or "").strip()
            idx_sql = f"CREATE INDEX {idx_name} ON {schema}.{table} ({idx_cols})"
            if where_clause:
                idx_sql += f"\n    WHERE {where_clause}"
            blocks.append(idx_sql + ";")

    blocks.append("COMMIT;")
    return "\n\n".join(blocks) + "\n"


def generate_or_check_postgres_ddl(repo_root: Path, *, check: bool = False) -> int:
    rendered = render_serving_postgres_ddl(repo_root)
    out_path = repo_root / GENERATED_REL
    if check:
        if not out_path.is_file():
            print(f"[FAIL] Missing generated PostgreSQL DDL: {GENERATED_REL}")
            return 1
        current = out_path.read_text(encoding="utf-8")
        if current != rendered:
            print(f"[FAIL] Drift detected in {GENERATED_REL}; run `python -X utf8 -m tools.vsvn gen-pg-ddl`.")
            return 1
        print(f"[PASS] {GENERATED_REL} matches catalog/tables/gold/*.yaml.")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    print(f"[GENERATED] {GENERATED_REL} ({len(rendered)} bytes)")
    return 0


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    return generate_or_check_postgres_ddl(repo_root, check="--check" in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
