from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import IntelligenceJob

STALE_LOCK_MINUTES = 5


def build_idempotency_key(
    report_type: str,
    report_id: UUID,
    job_type: str = "report_analysis",
    version: str = "v1",
) -> str:
    return f"{job_type}:{report_type}:{report_id}:{version}"


async def enqueue_intelligence_job(
    db: AsyncSession,
    *,
    report_type: str,
    report_id: UUID,
    job_type: str = "report_analysis",
    force: bool = False,
) -> IntelligenceJob:
    """Idempotently enqueue an intelligence or matching job for a report."""
    key = build_idempotency_key(report_type, report_id, job_type=job_type)
    res = await db.execute(select(IntelligenceJob).where(IntelligenceJob.idempotency_key == key))
    existing = res.scalar_one_or_none()

    if existing:
        if existing.status in {"queued", "processing"}:
            return existing
        if existing.status == "completed" and not force:
            return existing
        # Reset for retry/re-analysis
        existing.status = "queued"
        existing.attempt_count = 0
        existing.next_retry_at = None
        existing.locked_at = None
        existing.worker_id = None
        existing.last_error = None
        await db.commit()
        await db.refresh(existing)
        return existing

    job = IntelligenceJob(
        idempotency_key=key,
        job_type=job_type,
        report_type=report_type,
        report_id=report_id,
        status="queued",
        attempt_count=0,
        max_attempts=3,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


async def claim_next_job(db: AsyncSession, *, worker_id: str) -> IntelligenceJob | None:
    """Claim the next eligible queued or stale-locked job using FOR UPDATE SKIP LOCKED."""
    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(minutes=STALE_LOCK_MINUTES)

    stmt = (
        select(IntelligenceJob)
        .where(
            or_(
                and_(
                    IntelligenceJob.status == "queued",
                    or_(IntelligenceJob.next_retry_at.is_(None), IntelligenceJob.next_retry_at <= now),
                ),
                and_(
                    IntelligenceJob.status == "processing",
                    IntelligenceJob.locked_at < stale_cutoff,
                    IntelligenceJob.attempt_count < IntelligenceJob.max_attempts,
                ),
            )
        )
        .order_by(IntelligenceJob.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    res = await db.execute(stmt)
    job = res.scalar_one_or_none()
    if not job:
        return None

    job.status = "processing"
    job.attempt_count += 1
    job.locked_at = now
    job.worker_id = worker_id
    await db.commit()
    await db.refresh(job)
    return job


async def mark_job_completed(db: AsyncSession, job: IntelligenceJob) -> None:
    job.status = "completed"
    job.locked_at = None
    job.last_error = None
    await db.commit()


async def mark_job_failed(db: AsyncSession, job: IntelligenceJob, error_message: str) -> None:
    job.locked_at = None
    job.last_error = error_message[:500]
    if job.attempt_count >= job.max_attempts:
        job.status = "failed"
        job.next_retry_at = None
    else:
        backoff_seconds = 30 * (2 ** (job.attempt_count - 1))
        job.status = "queued"
        job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
    await db.commit()
