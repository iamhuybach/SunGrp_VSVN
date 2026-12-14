from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tools.build_fabric import build_all_fabric_notebooks
from tools.check_invariants import run_all_invariants
from tools.gen_docs import generate_or_check_docs
from tools.gen_postgres_ddl import generate_or_check_postgres_ddl
from tools.vsvn.archive import handle_archive_command, register_archive_subparser


def _configure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vsvn", description="VSVN Platform Engineering CLI")
    parser.add_argument("--repo", type=Path, default=Path("."))
    sub = parser.add_subparsers(dest="cmd", required=True)
    register_archive_subparser(sub)

    p_inv = sub.add_parser("check-invariants", help="Execute Level 3 architectural invariant guards")
    p_inv.add_argument("--strict-warnings", action="store_true")

    p_bf = sub.add_parser("build-fabric", help="Compile catalog/, migrations/, and lakehouse/nodes/ into dist/fabric/notebooks/*.ipynb")
    p_bf.add_argument("--out", type=Path, default=None)

    p_pg = sub.add_parser("gen-pg-ddl", help="Generate or drift-check serving PostgreSQL DDL from catalog/tables/gold/*.yaml")
    p_pg.add_argument("--check", action="store_true")

    p_doc = sub.add_parser("gen-docs", help="Generate or drift-check knowledge/generated/*.md from catalog/ and knowledge/adr/")
    p_doc.add_argument("--check", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = args.repo.resolve()
    try:
        if args.cmd == "archive":
            return handle_archive_command(repo_root, args)
        if args.cmd == "check-invariants":
            return run_all_invariants(repo_root, fail_on_warn=args.strict_warnings)
        if args.cmd == "build-fabric":
            out = (repo_root / args.out) if args.out and not args.out.is_absolute() else args.out
            built = build_all_fabric_notebooks(repo_root, out_dir=out)
            for p in built:
                print(f"[BUILT] {p.as_posix()} ({p.stat().st_size} bytes)")
            return 0
        if args.cmd == "gen-pg-ddl":
            return generate_or_check_postgres_ddl(repo_root, check=args.check)
        if args.cmd == "gen-docs":
            return generate_or_check_docs(repo_root, check=args.check)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
