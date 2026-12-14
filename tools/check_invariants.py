from __future__ import annotations

import io
import json
import re
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml

REGISTERED_INVARIANTS: frozenset[str] = frozenset(
    {"INV-001", "INV-002", "INV-003", "INV-004", "INV-005", "INV-006", "INV-007", "INV-008"}
)

ALLOWED_TOOL_DIRECTIVE_RE = re.compile(
    r"^#\s*(?:!|-\*-\s*coding:|noqa\b|type:\s*ignore\b|pylint:|pragma:|ruff:|%%|COMMAND\s+-{5,}|Fabric\s+notebook\s+source)",
    re.IGNORECASE,
)
POINTER_ONLY_COMMENT_RE = re.compile(
    r"^#\s*(?:ADR-\d{4}|INV-\d{3})(?:\s*,\s*(?:ADR-\d{4}|INV-\d{3}))*\s*$"
)
POINTER_TOKEN_RE = re.compile(r"\b(ADR-\d{4}|INV-\d{3})\b")
GOLD_SOURCE_READ_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+[`\"']?lh_vv_gold\.[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+",
    re.IGNORECASE,
)
DELTA_SUBQUERY_RE = re.compile(
    r"\bFROM\s*\(\s*DESCRIBE\s+HISTORY\b",
    re.IGNORECASE,
)
FORBIDDEN_SCHEMA_JOIN_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+(?:public|poi_mgmt|destination_mgmt|admin_ref)\.",
    re.IGNORECASE,
)
HARDCODED_ENV_URL_RE = re.compile(
    r"""["']https?://(?!(?:localhost|127\.0\.0\.1|example\.com|json-schema\.org|www\.w3\.org|schemas\.))[^"'\s]*(?:dev|uat|staging|internal|visitvietnam|sunworld)[^"'\s]*["']""",
    re.IGNORECASE,
)
GHOST_HARNESS_RE = re.compile(
    r"(?:scripts/vv\.py|\bvv\.py\s+verify\b|\.cursor/mcp\.json|AGENT_PROMPT_SAMPLES\.md|\bWORKFLOW\s*§)",
)


@dataclass(frozen=True)
class Finding:
    inv_id: str
    severity: str
    path: str
    message: str


def _load_adr_statuses(repo_root: Path) -> dict[str, str]:
    statuses: dict[str, str] = {}
    adr_dir = repo_root / "knowledge" / "adr"
    if not adr_dir.is_dir():
        return statuses
    for path in sorted(adr_dir.glob("ADR-*.md")):
        raw = path.read_text(encoding="utf-8", errors="ignore")
        if not raw.startswith("---"):
            continue
        parts = raw.split("---", 2)
        if len(parts) < 3:
            continue
        try:
            meta = yaml.safe_load(parts[1]) or {}
        except yaml.YAMLError:
            continue
        adr_id = str(meta.get("id") or "").strip().upper()
        status = str(meta.get("status") or "").strip().lower()
        if adr_id:
            statuses[adr_id] = status
    return statuses


def _notebook_code_text(nb_path: Path) -> str:
    doc = json.loads(nb_path.read_text(encoding="utf-8-sig"))
    chunks: list[str] = []
    for cell in doc.get("cells", []):
        if cell.get("cell_type") == "code":
            chunks.append("".join(cell.get("source", [])))
    return "\n".join(chunks)


def check_inv_001_gold_isolation(repo_root: Path) -> list[Finding]:
    # ADR-0001
    findings: list[Finding] = []
    targets: list[Path] = []
    nb_dir = repo_root / "notebooks"
    if nb_dir.is_dir():
        targets.extend(sorted(nb_dir.glob("NB_GLD_*.ipynb")))
        targets.extend(sorted(nb_dir.glob("NB_ENR_*.ipynb")))
    gold_nodes = repo_root / "lakehouse" / "nodes" / "gold"
    if gold_nodes.is_dir():
        targets.extend(sorted(gold_nodes.rglob("*.py")))

    for path in targets:
        rel = path.relative_to(repo_root).as_posix()
        text = _notebook_code_text(path) if path.suffix == ".ipynb" else path.read_text(encoding="utf-8", errors="ignore")
        own_table = path.stem.removeprefix("NB_").lower()
        for match in GOLD_SOURCE_READ_RE.finditer(text):
            snippet = match.group(0)
            if own_table and own_table in snippet.lower():
                continue
            findings.append(
                Finding(
                    "INV-001",
                    "FAIL",
                    rel,
                    f"Gold node reads another Gold table: `{snippet}` (violates ADR-0001).",
                )
            )
    return findings


def check_inv_002_canonical_poi_id(repo_root: Path) -> list[Finding]:
    # ADR-0002
    findings: list[Finding] = []
    scan_roots = [
        repo_root / "tools",
        repo_root / "lakehouse",
        repo_root / "services" / "data-serving-service" / "src" / "main",
    ]
    self_path = (repo_root / "tools" / "check_invariants.py").resolve()
    poi_uid_re = re.compile(r"\bpoi_uid\b", re.IGNORECASE)
    for base in scan_roots:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.resolve() == self_path:
                continue
            if path.suffix.lower() not in {".py", ".java", ".sql", ".yaml", ".yml"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            if poi_uid_re.search(text):
                findings.append(
                    Finding(
                        "INV-002",
                        "FAIL",
                        path.relative_to(repo_root).as_posix(),
                        "Forbidden identifier `poi_uid` detected; canonical key is `poi_id` (ADR-0002).",
                    )
                )
    return findings


def check_inv_003_serving_pg_poi_id_indexes(repo_root: Path) -> list[Finding]:
    # ADR-0006
    findings: list[Finding] = []
    ddl_targets: list[tuple[Path, str]] = []
    legacy_ddl = repo_root / "sql" / "postgres" / "gld_srv_serve.pg.sql"
    if legacy_ddl.is_file():
        ddl_targets.append((legacy_ddl, "WARN"))
    gen_dir = repo_root / "services" / "data-serving-service" / "db" / "generated"
    if gen_dir.is_dir():
        for p in sorted(gen_dir.glob("*.sql")):
            ddl_targets.append((p, "FAIL"))

    create_re = re.compile(r"CREATE\s+TABLE\s+apps\.(srv_poi_\w+)\s*\((.*?)\n\);", re.S | re.I)
    pk_re = re.compile(r"PRIMARY\s+KEY\s*\(([^)]+)\)", re.I)
    idx_re = re.compile(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+\S+\s+ON\s+apps\.(srv_poi_\w+)\s*(?:USING\s+\w+\s*)?\(([^)]+)\)", re.I)

    for path, severity in ddl_targets:
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(repo_root).as_posix()
        indexed_tables: set[str] = set()
        for m in idx_re.finditer(text):
            tbl = m.group(1).lower()
            cols = [c.strip().split()[0].strip('"').lower() for c in m.group(2).split(",")]
            if cols and cols[0] == "poi_id":
                indexed_tables.add(tbl)
        for m in create_re.finditer(text):
            tbl = m.group(1).lower()
            body = m.group(2)
            has_poi_id = bool(re.search(r"^\s*poi_id\s+", body, re.M | re.I))
            if not has_poi_id:
                continue
            pk_match = pk_re.search(body)
            pk_leading = ""
            if pk_match:
                pk_cols = [c.strip().strip('"').lower() for c in pk_match.group(1).split(",")]
                pk_leading = pk_cols[0] if pk_cols else ""
            if pk_leading != "poi_id" and tbl not in indexed_tables:
                findings.append(
                    Finding(
                        "INV-003",
                        severity,
                        rel,
                        f"Table `apps.{tbl}` has `poi_id` not leading PRIMARY KEY ({pk_leading!r}) and lacks a `poi_id`-led index (ADR-0006).",
                    )
                )
    return findings


def check_inv_004_java_pg_safety(repo_root: Path) -> list[Finding]:
    # ADR-0006
    findings: list[Finding] = []
    java_main = repo_root / "services" / "data-serving-service" / "src" / "main" / "java"
    if not java_main.is_dir():
        return findings
    for path in sorted(java_main.rglob("*.java")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(repo_root).as_posix()
        if "@>" in text:
            findings.append(
                Finding(
                    "INV-004",
                    "FAIL",
                    rel,
                    "PostgreSQL `@>` operator detected; bind `= ANY(:ids)` on `text[]` instead (ADR-0006).",
                )
            )
        schema_match = FORBIDDEN_SCHEMA_JOIN_RE.search(text)
        if schema_match:
            findings.append(
                Finding(
                    "INV-004",
                    "FAIL",
                    rel,
                    f"Cross-schema reference `{schema_match.group(0)}` violates `apps`-only boundary (ADR-0006).",
                )
            )
    return findings


def check_inv_005_no_hardcoded_env_hosts(repo_root: Path) -> list[Finding]:
    # ADR-0007
    findings: list[Finding] = []
    main_dir = repo_root / "services" / "data-serving-service" / "src" / "main"
    if not main_dir.is_dir():
        return findings
    for path in sorted(main_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".java", ".yml", ".yaml", ".properties"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(repo_root).as_posix()
        for match in HARDCODED_ENV_URL_RE.finditer(text):
            snippet = match.group(0)
            if "${" in snippet:
                continue
            findings.append(
                Finding(
                    "INV-005",
                    "FAIL",
                    rel,
                    f"Hardcoded environment URL `{snippet}` must be injected via env var (ADR-0007).",
                )
            )
    return findings


def check_inv_006_zero_prose_comments(
    repo_root: Path,
    *,
    python_roots: Iterable[Path] | None = None,
) -> list[Finding]:
    # ADR-0008
    findings: list[Finding] = []
    adr_statuses = _load_adr_statuses(repo_root)
    roots = list(python_roots) if python_roots is not None else [
        repo_root / "tools",
        repo_root / "lakehouse",
    ]
    for base in roots:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            rel = path.relative_to(repo_root).as_posix()
            raw = path.read_text(encoding="utf-8", errors="ignore")
            try:
                tokens = list(tokenize.generate_tokens(io.StringIO(raw).readline))
            except tokenize.TokenError as exc:
                findings.append(Finding("INV-006", "FAIL", rel, f"Tokenize error: {exc}"))
                continue
            for tok in tokens:
                if tok.type != tokenize.COMMENT:
                    continue
                comment = tok.string.strip()
                if ALLOWED_TOOL_DIRECTIVE_RE.match(comment):
                    continue
                if POINTER_ONLY_COMMENT_RE.match(comment):
                    for ref in POINTER_TOKEN_RE.findall(comment):
                        if ref.startswith("ADR-"):
                            status = adr_statuses.get(ref)
                            if status is None:
                                findings.append(
                                    Finding("INV-006", "FAIL", f"{rel}:{tok.start[0]}", f"Unknown ADR pointer `{ref}`.")
                                )
                            elif status != "active":
                                findings.append(
                                    Finding(
                                        "INV-006",
                                        "FAIL",
                                        f"{rel}:{tok.start[0]}",
                                        f"Stale ADR pointer `{ref}` has status `{status}` (expected `active`).",
                                    )
                                )
                        elif ref.startswith("INV-") and ref not in REGISTERED_INVARIANTS:
                            findings.append(
                                Finding("INV-006", "FAIL", f"{rel}:{tok.start[0]}", f"Unknown INV pointer `{ref}`.")
                            )
                    continue
                findings.append(
                    Finding(
                        "INV-006",
                        "FAIL",
                        f"{rel}:{tok.start[0]}",
                        f"Prose/changelog comment prohibited by ADR-0008: `{comment[:80]}`",
                    )
                )
    return findings


def check_inv_007_no_delta_command_subquery(repo_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    targets: list[Path] = []
    if (repo_root / "notebooks").is_dir():
        targets.extend(sorted((repo_root / "notebooks").glob("*.ipynb")))
    if (repo_root / "lakehouse").is_dir():
        targets.extend(sorted((repo_root / "lakehouse").rglob("*.py")))
    for path in targets:
        rel = path.relative_to(repo_root).as_posix()
        text = _notebook_code_text(path) if path.suffix == ".ipynb" else path.read_text(encoding="utf-8", errors="ignore")
        if DELTA_SUBQUERY_RE.search(text):
            findings.append(
                Finding(
                    "INV-007",
                    "FAIL",
                    rel,
                    "Delta command `DESCRIBE HISTORY` cannot be nested inside a SQL subquery on Fabric Spark.",
                )
            )
    return findings


def check_inv_008_no_ghost_harness_refs(repo_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    active_docs = [
        repo_root / "AGENTS.md",
        repo_root / "CLAUDE.md",
        repo_root / "services" / "data-serving-service" / "AGENTS.md",
        repo_root / "docs" / "context" / "00_README.md",
    ]
    skills_dir = repo_root / ".agents" / "skills"
    if skills_dir.is_dir():
        active_docs.extend(sorted(skills_dir.rglob("SKILL.md")))
    for path in active_docs:
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        match = GHOST_HARNESS_RE.search(text)
        if match:
            findings.append(
                Finding(
                    "INV-008",
                    "FAIL",
                    rel,
                    f"Ghost reference to retired harness artifact `{match.group(0)}`.",
                )
            )
    return findings


def collect_invariants(repo_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    findings.extend(check_inv_001_gold_isolation(repo_root))
    findings.extend(check_inv_002_canonical_poi_id(repo_root))
    findings.extend(check_inv_003_serving_pg_poi_id_indexes(repo_root))
    findings.extend(check_inv_004_java_pg_safety(repo_root))
    findings.extend(check_inv_005_no_hardcoded_env_hosts(repo_root))
    findings.extend(check_inv_006_zero_prose_comments(repo_root))
    findings.extend(check_inv_007_no_delta_command_subquery(repo_root))
    findings.extend(check_inv_008_no_ghost_harness_refs(repo_root))
    return findings


def run_all_invariants(repo_root: Path, *, fail_on_warn: bool = False) -> int:
    findings = collect_invariants(repo_root)
    fails = [f for f in findings if f.severity == "FAIL"]
    warns = [f for f in findings if f.severity == "WARN"]
    for f in findings:
        print(f"[{f.severity}] {f.inv_id} {f.path}: {f.message}")
    print(
        f"Invariant summary: {len(REGISTERED_INVARIANTS)} rules checked, {len(fails)} FAIL, {len(warns)} WARN."
    )
    if fails or (fail_on_warn and warns):
        return 1
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    repo_root = Path(__file__).resolve().parents[1]
    fail_on_warn = "--strict-warnings" in sys.argv[1:]
    return run_all_invariants(repo_root, fail_on_warn=fail_on_warn)


if __name__ == "__main__":
    sys.exit(main())
