from __future__ import annotations

import sys
from pathlib import Path

import yaml

from lakehouse.vsvn_core.catalog_apply.loader import load_catalog
from tools.check_invariants import REGISTERED_INVARIANTS

GEN_DIR_REL = Path("knowledge/generated")


def render_data_model_doc(repo_root: Path) -> str:
    manifest = load_catalog(repo_root)
    by_layer: dict[str, list[dict]] = {}
    for spec in manifest.tables:
        by_layer.setdefault(str(spec.get("layer") or "other"), []).append(spec)

    lines = [
        "# Generated Data Model Inventory",
        "",
        "> Auto-generated from `catalog/tables/**/*.yaml`. Do not hand-edit; run `python -X utf8 -m tools.vsvn gen-docs`.",
        "",
        f"Total catalog tables: **{len(manifest.tables)}**",
        "",
    ]
    for layer in ("ctrl", "bronze", "silver", "gold"):
        items = by_layer.get(layer, [])
        if not items:
            continue
        lines.append(f"## Layer: `{layer}` ({len(items)} tables)")
        lines.append("")
        lines.append("| Table FQ | Columns | PostgreSQL Serving | Indexes |")
        lines.append("|---|---:|---|---|")
        for spec in items:
            pg = spec.get("postgres_serving") or {}
            pg_name = f"`{pg.get('schema', 'apps')}.{pg['table']}`" if pg.get("enabled") else "-"
            idx_names = ", ".join(f"`{i['name']}`" for i in (pg.get("indexes") or [])) or "-"
            lines.append(f"| `{spec['fq']}` | {len(spec['columns'])} | {pg_name} | {idx_names} |")
        lines.append("")
    return "\n".join(lines)


def render_ctrl_lineage_doc(repo_root: Path) -> str:
    manifest = load_catalog(repo_root)
    total_edges = sum(len(v) for v in manifest.pipelines.values())
    total_reg = sum(len(v) for v in manifest.registries.values())
    lines = [
        "# Generated Pipeline Lineage & Extract Registry",
        "",
        "> Auto-generated from `catalog/pipelines/*.yaml` and `catalog/registry/**/*.yaml`. Do not hand-edit.",
        "",
        f"- Pipelines: **{len(manifest.pipelines)}** ({total_edges} edges)",
        f"- Source Watermarks: **{len(manifest.watermarks)}**",
        f"- Extract Schema Registry Tables: **{total_reg}**",
        "",
        "## Pipelines & Active Edges",
        "",
    ]
    for pl_name, edges in sorted(manifest.pipelines.items()):
        active = sum(1 for e in edges if e.get("is_active") == 1)
        lines.append(f"### `{pl_name}` ({active}/{len(edges)} active)")
        lines.append("")
        lines.append("| Source | Target | Mode | Active | Notebook |")
        lines.append("|---|---|---|---:|---|")
        for edge in edges:
            src = f"`{edge['src_schema']}.{edge['src_tbl']}`"
            trg = f"`{edge['trg_schema']}.{edge['trg_tbl']}`"
            nb = f"`{edge['nb_name']}`" if edge.get("nb_name") else "-"
            lines.append(f"| {src} | {trg} | `{edge['load_mode']}` | {edge['is_active']} | {nb} |")
        lines.append("")

    lines.append("## Extract Registry Inventory")
    lines.append("")
    lines.append("| Source Group | Target Table | Keys | Columns |")
    lines.append("|---|---|---|---:|")
    for group, entries in sorted(manifest.registries.items()):
        for item in entries:
            keys = ", ".join(str(k) for k in (item.get("key") or []))
            lines.append(f"| `{group}` | `{item['target_table']}` | `{keys}` | {len(item.get('columns') or [])} |")
    lines.append("")
    return "\n".join(lines)


def render_adr_index_doc(repo_root: Path) -> str:
    adr_dir = repo_root / "knowledge" / "adr"
    rows: list[tuple[str, str, str, str, str]] = []
    if adr_dir.is_dir():
        for path in sorted(adr_dir.glob("ADR-*.md")):
            raw = path.read_text(encoding="utf-8", errors="ignore")
            meta = {}
            if raw.startswith("---"):
                parts = raw.split("---", 2)
                if len(parts) >= 3:
                    meta = yaml.safe_load(parts[1]) or {}
            rows.append(
                (
                    str(meta.get("id") or path.stem),
                    str(meta.get("status") or "unknown"),
                    str(meta.get("date") or "-"),
                    str(meta.get("title") or path.stem),
                    path.name,
                )
            )
    lines = [
        "# Generated ADR & Invariant Index",
        "",
        "> Auto-generated from `knowledge/adr/ADR-*.md` and `tools/check_invariants.py`. Do not hand-edit.",
        "",
        "## Architectural Decision Records",
        "",
        "| ID | Status | Date | Title | File |",
        "|---|---|---|---|---|",
    ]
    for adr_id, status, date_str, title, fname in rows:
        lines.append(f"| `{adr_id}` | `{status}` | {date_str} | {title} | `{fname}` |")
    lines.append("")
    lines.append("## Registered Level 3 Invariants")
    lines.append("")
    for inv_id in sorted(REGISTERED_INVARIANTS):
        lines.append(f"- `{inv_id}`")
    lines.append("")
    return "\n".join(lines)


def generate_or_check_docs(repo_root: Path, *, check: bool = False) -> int:
    outputs = {
        GEN_DIR_REL / "DATA_MODEL.md": render_data_model_doc(repo_root),
        GEN_DIR_REL / "CTRL_LINEAGE.md": render_ctrl_lineage_doc(repo_root),
        GEN_DIR_REL / "ADR_INDEX.md": render_adr_index_doc(repo_root),
    }
    drifts: list[str] = []
    for rel, content in outputs.items():
        path = repo_root / rel
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                drifts.append(rel.as_posix())
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            print(f"[GENERATED] {rel.as_posix()} ({len(content)} bytes)")
    if check:
        if drifts:
            print(f"[FAIL] Generated doc drift in: {', '.join(drifts)}; run `python -X utf8 -m tools.vsvn gen-docs`.")
            return 1
        print(f"[PASS] {len(outputs)} generated docs match catalog/ and knowledge/adr/.")
    return 0


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    return generate_or_check_docs(repo_root, check="--check" in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
