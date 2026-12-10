from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.workers import intelligence_worker


@pytest.mark.asyncio
async def test_process_one_job_completes_and_handles_empty_queue(monkeypatch) -> None:
    fake_job = SimpleNamespace(id=uuid4(), report_type="lost", report_id=uuid4())
    completed = []
    failed = []

    @asynccontextmanager
    async def _fake_session():
        yield SimpleNamespace()

    async def _claim(db, *, worker_id: str):
        return fake_job

    async def _run_intel(db, *, report_type: str, report_id, force: bool):
        return SimpleNamespace(analysis_status="completed")

    async def _mark_completed(db, job):
        completed.append(job.id)

    async def _mark_failed(db, job, err):
        failed.append((job.id, err))

    async def _enqueue(db, *, report_type: str, report_id, job_type: str = "report_analysis", force: bool = False):
        return SimpleNamespace(id=uuid4())

    monkeypatch.setattr(intelligence_worker, "AsyncSessionLocal", _fake_session)
    monkeypatch.setattr(intelligence_worker, "claim_next_job", _claim)
    monkeypatch.setattr(intelligence_worker, "run_report_intelligence", _run_intel)
    monkeypatch.setattr(intelligence_worker, "enqueue_intelligence_job", _enqueue)
    monkeypatch.setattr(intelligence_worker, "mark_job_completed", _mark_completed)
    monkeypatch.setattr(intelligence_worker, "mark_job_failed", _mark_failed)

    assert await intelligence_worker.process_one_job("worker-test") is True
    assert completed == [fake_job.id]
    assert failed == []

    async def _claim_none(db, *, worker_id: str):
        return None

    monkeypatch.setattr(intelligence_worker, "claim_next_job", _claim_none)
    assert await intelligence_worker.process_one_job("worker-test") is False


@pytest.mark.asyncio
async def test_process_one_job_records_failure_on_exception(monkeypatch) -> None:
    fake_job = SimpleNamespace(id=uuid4(), report_type="found", report_id=uuid4())
    failed = []

    @asynccontextmanager
    async def _fake_session():
        yield SimpleNamespace()

    async def _claim(db, *, worker_id: str):
        return fake_job

    async def _run_intel(db, *, report_type: str, report_id, force: bool):
        raise RuntimeError("Gemini 503")

    async def _mark_failed(db, job, err):
        failed.append((job.id, err))

    monkeypatch.setattr(intelligence_worker, "AsyncSessionLocal", _fake_session)
    monkeypatch.setattr(intelligence_worker, "claim_next_job", _claim)
    monkeypatch.setattr(intelligence_worker, "run_report_intelligence", _run_intel)
    monkeypatch.setattr(intelligence_worker, "mark_job_failed", _mark_failed)

    assert await intelligence_worker.process_one_job("worker-test") is True
    assert len(failed) == 1
    assert "RuntimeError: Gemini 503" in failed[0][1]


@pytest.mark.asyncio
async def test_process_one_job_runs_matching_job(monkeypatch) -> None:
    fake_job = SimpleNamespace(id=uuid4(), job_type="report_matching", report_type="lost", report_id=uuid4())
    completed = []
    matched = []

    @asynccontextmanager
    async def _fake_session():
        yield SimpleNamespace()

    async def _claim(db, *, worker_id: str):
        return fake_job

    async def _run_match(db, *, report_type: str, report_id):
        matched.append((report_type, report_id))
        return []

    async def _mark_completed(db, job):
        completed.append(job.id)

    monkeypatch.setattr(intelligence_worker, "AsyncSessionLocal", _fake_session)
    monkeypatch.setattr(intelligence_worker, "claim_next_job", _claim)
    monkeypatch.setattr(intelligence_worker, "run_matching_for_report", _run_match)
    monkeypatch.setattr(intelligence_worker, "mark_job_completed", _mark_completed)

    assert await intelligence_worker.process_one_job("worker-test") is True
    assert matched == [("lost", fake_job.report_id)]
    assert completed == [fake_job.id]
