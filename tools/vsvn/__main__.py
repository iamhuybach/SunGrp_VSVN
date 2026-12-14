from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tools.check_invariants import run_all_invariants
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
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
