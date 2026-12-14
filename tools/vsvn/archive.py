from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

INDEX_REL = Path("knowledge/archive/ARCHIVE_INDEX.yaml")


def load_archive_index(repo_root: Path) -> dict[str, Any]:
    index_path = repo_root / INDEX_REL
    if not index_path.is_file():
        raise FileNotFoundError(f"Archive index not found: {index_path}")
    data = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Invalid archive index format in {index_path}")
    return data


def _git_ref_exists(repo_root: Path, git_ref: str) -> bool:
    proc = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", git_ref],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def _run_git(repo_root: Path, args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def list_entries(
    repo_root: Path,
    *,
    kind: str = "all",
    domain: str | None = None,
    include_superseded: bool = False,
) -> list[dict[str, Any]]:
    data = load_archive_index(repo_root)
    results: list[dict[str, Any]] = []
    if kind in {"all", "tasks"}:
        for item in data.get("historical_tasks", []) or []:
            if domain and item.get("domain") != domain:
                continue
            if not include_superseded and item.get("superseded_by"):
                continue
            results.append({"kind": "task", **item})
    if kind in {"all", "legacy"}:
        for item in data.get("legacy_notebooks", []) or []:
            if domain and item.get("group") != domain:
                continue
            results.append({"kind": "legacy", **item})
    return results


def search_archive(
    repo_root: Path,
    query: str,
    *,
    git_ref: str | None = None,
    limit: int = 30,
) -> dict[str, Any]:
    data = load_archive_index(repo_root)
    q = query.lower()
    index_hits: list[dict[str, Any]] = []
    for item in data.get("historical_tasks", []) or []:
        hay = f"{item.get('id', '')} {item.get('title', '')} {item.get('domain', '')}".lower()
        if q in hay:
            index_hits.append({"kind": "task", **item})
    for item in data.get("legacy_notebooks", []) or []:
        hay = f"{item.get('name', '')} {item.get('group', '')} {item.get('path', '')}".lower()
        if q in hay:
            index_hits.append({"kind": "legacy", **item})

    refs_to_search: list[str] = []
    if git_ref:
        refs_to_search.append(git_ref)
    else:
        for meta in (data.get("refs") or {}).values():
            ref = str(meta.get("git_ref") or "").strip()
            if ref and ref not in refs_to_search:
                refs_to_search.append(ref)

    git_hits: list[str] = []
    for ref in refs_to_search:
        if not _git_ref_exists(repo_root, ref):
            continue
        rc, out, _ = _run_git(repo_root, ["grep", "-n", "-i", "--max-count=3", query, ref])
        if rc == 0 and out:
            for line in out.splitlines():
                git_hits.append(line[:200])
                if len(git_hits) >= limit:
                    break
        if len(git_hits) >= limit:
            break

    return {
        "query": query,
        "index_hits": index_hits[:limit],
        "git_grep_hits": git_hits[:limit],
    }


def _resolve_entry(data: dict[str, Any], target: str) -> dict[str, Any] | None:
    for item in data.get("historical_tasks", []) or []:
        if item.get("id") == target:
            return {"kind": "task", **item}
    for item in data.get("legacy_notebooks", []) or []:
        if item.get("name") == target or item.get("path") == target:
            return {"kind": "legacy", **item}
    for item in data.get("historical_tasks", []) or []:
        if target.lower() in str(item.get("id", "")).lower():
            return {"kind": "task", **item}
    for item in data.get("legacy_notebooks", []) or []:
        if target.lower() in str(item.get("name", "")).lower():
            return {"kind": "legacy", **item}
    return None


def show_archive_entry(
    repo_root: Path,
    target: str,
    *,
    subpath: str | None = None,
    max_lines: int = 200,
) -> dict[str, Any]:
    data = load_archive_index(repo_root)
    entry = _resolve_entry(data, target)
    if entry is None:
        raise KeyError(f"Archive entry not found: {target!r}")

    git_ref = str(entry["git_ref"])
    base_path = str(entry["path"]).rstrip("/")
    rel_target = f"{base_path}/{subpath.lstrip('/')}" if subpath else base_path
    use_git = _git_ref_exists(repo_root, git_ref)

    if entry["kind"] == "task" and not subpath:
        if use_git:
            rc, out, err = _run_git(repo_root, ["ls-tree", "-r", "--name-only", git_ref, base_path])
            if rc != 0:
                raise RuntimeError(err.strip() or f"Failed to list {git_ref}:{base_path}")
            files = [ln.strip() for ln in out.splitlines() if ln.strip()]
        else:
            local_dir = repo_root / base_path
            if not local_dir.is_dir():
                raise FileNotFoundError(
                    f"Ref `{git_ref}` is not created yet and local path `{base_path}` does not exist."
                )
            files = sorted(p.relative_to(repo_root).as_posix() for p in local_dir.rglob("*") if p.is_file())
        return {
            "entry": entry,
            "source": git_ref if use_git else "local_working_tree",
            "files": files,
        }

    if use_git:
        rc, out, err = _run_git(repo_root, ["show", f"{git_ref}:{rel_target}"])
        if rc != 0:
            raise FileNotFoundError(err.strip() or f"Missing object {git_ref}:{rel_target}")
        content = out
        source = f"{git_ref}:{rel_target}"
    else:
        local_file = repo_root / rel_target
        if not local_file.is_file():
            raise FileNotFoundError(
                f"Ref `{git_ref}` is not created yet and local file `{rel_target}` does not exist."
            )
        content = local_file.read_text(encoding="utf-8", errors="replace")
        source = rel_target

    lines = content.splitlines()
    truncated = len(lines) > max_lines
    return {
        "entry": entry,
        "source": source,
        "total_lines": len(lines),
        "truncated": truncated,
        "content": "\n".join(lines[:max_lines]),
    }


def register_archive_subparser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p_arch = subparsers.add_parser("archive", help="Read-only lookup across archived legacy notebooks and tasks")
    arch_sub = p_arch.add_subparsers(dest="archive_cmd", required=True)

    p_list = arch_sub.add_parser("list", help="List archived tasks or legacy notebooks")
    p_list.add_argument("--kind", choices=["all", "tasks", "legacy"], default="all")
    p_list.add_argument("--domain", default=None)
    p_list.add_argument("--include-superseded", action="store_true")

    p_search = arch_sub.add_parser("search", help="Search archive index and git archive refs")
    p_search.add_argument("query")
    p_search.add_argument("--ref", default=None)
    p_search.add_argument("--limit", type=int, default=30)

    p_show = arch_sub.add_parser("show", help="Inspect archived task file list or file contents")
    p_show.add_argument("target")
    p_show.add_argument("subpath", nargs="?", default=None)
    p_show.add_argument("--max-lines", type=int, default=200)


def handle_archive_command(repo_root: Path, args: argparse.Namespace) -> int:
    if args.archive_cmd == "list":
        rows = list_entries(
            repo_root,
            kind=args.kind,
            domain=args.domain,
            include_superseded=args.include_superseded,
        )
        for row in rows:
            if row["kind"] == "task":
                sup = f" [SUPERSEDED BY {row['superseded_by']}]" if row.get("superseded_by") else ""
                print(f"[task]   {row['id']} ({row['domain']}) {row['title']}{sup}")
            else:
                print(f"[legacy] {row['name']} ({row['group']}, {row['size_kb']} KB) -> {row['path']}")
        print(f"Total: {len(rows)}")
        return 0

    if args.archive_cmd == "search":
        result = search_archive(repo_root, args.query, git_ref=args.ref, limit=args.limit)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    if args.archive_cmd == "show":
        res = show_archive_entry(repo_root, args.target, subpath=args.subpath, max_lines=args.max_lines)
        if res["entry"].get("superseded_by"):
            print(
                f"WARNING: superseded by `{res['entry']['superseded_by']}`.",
                file=sys.stderr,
            )
        if "files" in res:
            print(f"Source: {res['source']}")
            for rel in res["files"]:
                print(f"  {rel}")
        else:
            print(f"Source: {res['source']} ({res['total_lines']} lines, truncated={res['truncated']})")
            print(res["content"])
        return 0

    return 2
