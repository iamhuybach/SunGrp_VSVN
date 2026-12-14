from __future__ import annotations

import datetime as dt
import hashlib
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable


class MigrationError(RuntimeError):
    pass


def compute_checksum(source_text: str) -> str:
    return hashlib.sha256(source_text.encode("utf-8")).hexdigest()


def compute_schema_hash(columns: list[tuple[str, str]]) -> str:
    normalized = sorted((name.lower(), dtype.lower()) for name, dtype in columns)
    payload = json.dumps(normalized, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class MigrationSpec:
    migration_id: str
    description: str
    source_checksum: str
    lock_id: str
    plan_fn: Callable[[Any], dict[str, Any]]
    apply_fn: Callable[[Any], dict[str, Any]]
    verify_fn: Callable[[Any], list[str]]
    rollback_fn: Callable[[Any], dict[str, Any]] | None = None


class LockGuard:
    def __init__(
        self,
        acquire_fn: Callable[[str, str], None],
        refresh_fn: Callable[[str, str], None],
        release_fn: Callable[[str, str], None],
        lock_id: str,
        exec_id: str,
    ) -> None:
        self._acquire = acquire_fn
        self._refresh = refresh_fn
        self._release = release_fn
        self.lock_id = lock_id
        self.exec_id = exec_id
        self._held = False

    def __enter__(self) -> LockGuard:
        self._acquire(self.lock_id, self.exec_id)
        self._held = True
        return self

    def refresh(self) -> None:
        if not self._held:
            raise MigrationError(f"Lock `{self.lock_id}` is not held.")
        self._refresh(self.lock_id, self.exec_id)

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if self._held:
            self._held = False
            try:
                self._release(self.lock_id, self.exec_id)
            except Exception:
                if exc is None:
                    raise
        return False


class MigrationRunner:
    def __init__(
        self,
        *,
        load_history_fn: Callable[[], dict[str, dict[str, Any]]],
        record_history_fn: Callable[[dict[str, Any]], None],
        lock_factory: Callable[[str, str], LockGuard],
    ) -> None:
        self._load_history = load_history_fn
        self._record_history = record_history_fn
        self._lock_factory = lock_factory

    def run(
        self,
        ctx: Any,
        spec: MigrationSpec,
        *,
        apply: bool = False,
    ) -> dict[str, Any]:
        history = self._load_history()
        prior = history.get(spec.migration_id)
        if prior and prior.get("status") == "APPLIED":
            if prior.get("checksum_sha256") != spec.source_checksum:
                raise MigrationError(
                    f"Immutable migration `{spec.migration_id}` checksum mismatch: "
                    f"recorded={prior.get('checksum_sha256')}, current={spec.source_checksum}"
                )
            return {
                "migration_id": spec.migration_id,
                "status": "SKIPPED_ALREADY_APPLIED",
                "checksum_sha256": spec.source_checksum,
            }

        plan_result = spec.plan_fn(ctx)
        if not apply:
            return {
                "migration_id": spec.migration_id,
                "status": "DRY_RUN_PLAN",
                "checksum_sha256": spec.source_checksum,
                "plan": plan_result,
            }

        exec_id = str(uuid.uuid4())
        t0 = time.perf_counter()
        with self._lock_factory(spec.lock_id, exec_id) as lock:
            apply_result = spec.apply_fn(ctx)
            lock.refresh()
            issues = spec.verify_fn(ctx)
            if issues:
                raise MigrationError(
                    f"Post-apply verification failed for `{spec.migration_id}`: {issues}"
                )
            dur_ms = int((time.perf_counter() - t0) * 1000)
            record = {
                "migration_id": spec.migration_id,
                "checksum_sha256": spec.source_checksum,
                "status": "APPLIED",
                "exec_id": exec_id,
                "applied_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                "duration_ms": dur_ms,
                "summary_json": json.dumps(apply_result, ensure_ascii=False),
            }
            self._record_history(record)
            return {**record, "plan": plan_result, "apply": apply_result}
