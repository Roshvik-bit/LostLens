from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import AsyncSessionLocal, get_db
from app.core.rate_limit import ai_rate_limiter
from app.models.entities import FoundReport, ItemCharacteristic, LostReport, User
from app.schemas.intelligence import IntelligencePublicResponse
from app.services.intelligence_jobs import enqueue_intelligence_job
from app.services.intelligence_pipeline import run_report_intelligence

router = APIRouter(prefix="/intelligence", tags=["intelligence"])


async def _bg_run_intelligence(report_type: str, report_id: UUID, force: bool) -> None:
    async with AsyncSessionLocal() as session:
        await run_report_intelligence(session, report_type=report_type, report_id=report_id, force=force)


@router.post("/{report_type}/{report_id}/analyze", response_model=IntelligencePublicResponse, dependencies=[Depends(ai_rate_limiter)])
async def trigger_analysis(
    report_type: Literal["lost", "found"],
    report_id: UUID,
    background_tasks: BackgroundTasks,
    force: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> IntelligencePublicResponse:
    if report_type == "lost":
        res = await db.execute(select(LostReport).where(LostReport.id == report_id))
        report = res.scalar_one_or_none()
        owner_id = report.user_id if report else None
    else:
        res = await db.execute(select(FoundReport).where(FoundReport.id == report_id))
        report = res.scalar_one_or_none()
        owner_id = report.finder_id if report else None

    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    if owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the report owner can trigger analysis")

    char_res = await db.execute(
        select(ItemCharacteristic).where(
            ItemCharacteristic.report_type == report_type,
            ItemCharacteristic.report_id == report_id,
        )
    )
    char = char_res.scalar_one_or_none()
    if not char:
        char = ItemCharacteristic(report_type=report_type, report_id=report_id, analysis_status="pending")
        db.add(char)
        await db.commit()
        await db.refresh(char)

    await enqueue_intelligence_job(db, report_type=report_type, report_id=report_id, force=force)

    if char.analysis_status != "processing" and (char.analysis_status != "completed" or force):
        background_tasks.add_task(_bg_run_intelligence, report_type, report_id, force)

    return IntelligencePublicResponse.model_validate(char)


@router.get("/{report_type}/{report_id}", response_model=IntelligencePublicResponse)
async def get_analysis(
    report_type: Literal["lost", "found"],
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> IntelligencePublicResponse:
    char_res = await db.execute(
        select(ItemCharacteristic).where(
            ItemCharacteristic.report_type == report_type,
            ItemCharacteristic.report_id == report_id,
        )
    )
    char = char_res.scalar_one_or_none()
    if not char:
        return IntelligencePublicResponse(
            report_type=report_type,
            report_id=report_id,
            analysis_status="pending",
        )
    return IntelligencePublicResponse.model_validate(char)
