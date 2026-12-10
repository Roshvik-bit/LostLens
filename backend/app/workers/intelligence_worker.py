import asyncio
import logging
import signal
import uuid

from app.core.database import AsyncSessionLocal
from app.services.intelligence_jobs import (
    claim_next_job,
    enqueue_intelligence_job,
    mark_job_completed,
    mark_job_failed,
)
from app.services.intelligence_pipeline import run_report_intelligence
from app.services.matching.engine import run_matching_for_report

logger = logging.getLogger("lostlens.worker")


async def process_one_job(worker_id: str) -> bool:
    """Claim and process a single eligible intelligence or matching job."""
    async with AsyncSessionLocal() as db:
        job = await claim_next_job(db, worker_id=worker_id)
        if not job:
            return False

        try:
            job_type = getattr(job, "job_type", "report_analysis")
            if job_type == "report_matching":
                await run_matching_for_report(
                    db,
                    report_type=job.report_type,
                    report_id=job.report_id,
                )
            else:
                await run_report_intelligence(
                    db,
                    report_type=job.report_type,
                    report_id=job.report_id,
                    force=True,
                )
                await enqueue_intelligence_job(
                    db,
                    report_type=job.report_type,
                    report_id=job.report_id,
                    job_type="report_matching",
                    force=True,
                )
            await mark_job_completed(db, job)
            logger.info("Completed job %s (%s %s:%s)", job.id, job_type, job.report_type, job.report_id)
        except Exception as exc:
            await mark_job_failed(db, job, f"{type(exc).__name__}: {exc}")
            logger.warning("Failed intelligence job %s: %s", job.id, type(exc).__name__)
        return True


async def run_worker_loop(poll_interval_seconds: float = 2.0) -> None:
    """Continuously poll for and process intelligence jobs until shutdown signal."""
    worker_id = f"worker-{uuid.uuid4().hex[:8]}"
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    logger.info("Starting LostLens intelligence worker %s", worker_id)
    while not stop_event.is_set():
        try:
            processed = await process_one_job(worker_id)
            if not processed:
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=poll_interval_seconds)
                except TimeoutError:
                    pass
        except Exception:
            logger.exception("Worker loop error; sleeping before retry")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=poll_interval_seconds)
            except TimeoutError:
                pass

    logger.info("Gracefully stopped intelligence worker %s", worker_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker_loop())
