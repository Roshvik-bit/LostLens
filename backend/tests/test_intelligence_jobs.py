from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.database import Base
from app.models.entities import IntelligenceJob
from app.services.intelligence_jobs import (
    build_idempotency_key,
    enqueue_intelligence_job,
    mark_job_completed,
    mark_job_failed,
)


class _FakeJobDB:
    def __init__(self) -> None:
        self.jobs: list[IntelligenceJob] = []

    def add(self, obj: IntelligenceJob) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.jobs.append(obj)

    async def commit(self) -> None:
        pass

    async def refresh(self, obj) -> None:
        pass

    async def execute(self, stmt):
        params = stmt.compile().params
        key = next(iter(params.values()), None)
        matches = [j for j in self.jobs if j.idempotency_key == key]
        return SimpleNamespace(scalar_one_or_none=lambda: matches[0] if matches else None)


@pytest.mark.asyncio
async def test_idempotent_job_enqueue_and_state_transitions() -> None:
    db = _FakeJobDB()
    rid = uuid4()
    j1 = await enqueue_intelligence_job(db, report_type="lost", report_id=rid)  # type: ignore[arg-type]
    j2 = await enqueue_intelligence_job(db, report_type="lost", report_id=rid)  # type: ignore[arg-type]
    assert len(db.jobs) == 1
    assert j1.id == j2.id
    assert j1.idempotency_key == build_idempotency_key("lost", rid)
    assert j1.status == "queued"

    j1.attempt_count = 1
    await mark_job_failed(db, j1, "Transient 503")  # type: ignore[arg-type]
    assert j1.status == "queued"
    assert j1.next_retry_at is not None

    j1.attempt_count = 3
    await mark_job_failed(db, j1, "Permanent failure")  # type: ignore[arg-type]
    assert j1.status == "failed"

    await mark_job_completed(db, j1)  # type: ignore[arg-type]
    assert j1.status == "completed"
    assert j1.last_error is None


def test_intelligence_job_table_registered() -> None:
    assert "intelligence_jobs" in Base.metadata.tables
    cols = set(IntelligenceJob.__table__.columns.keys())
    assert {"idempotency_key", "status", "attempt_count", "max_attempts", "locked_at", "worker_id"}.issubset(cols)
