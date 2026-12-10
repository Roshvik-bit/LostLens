from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.rate_limit import ai_rate_limiter
from app.models.entities import FoundReport, LostReport, MatchCandidate, User
from app.schemas.matching import (
    CandidateSummaryPublic,
    MatchCandidatePublic,
    MatchSignalBreakdown,
    PaginatedMatchesResponse,
)
from app.services.matching.engine import run_matching_for_report

router = APIRouter(tags=["matching"])


def _check_report_access(user: User, report: LostReport | FoundReport, owner_id: UUID) -> None:
    if owner_id == user.id or user.role == "platform_admin":
        return
    if user.role == "campus_admin" and user.campus_id and report.campus_id == user.campus_id:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view matches for this report")


def _build_match_public(
    m: MatchCandidate,
    *,
    candidate_report: LostReport | FoundReport | None = None,
    candidate_type: Literal["lost", "found"] | None = None,
) -> MatchCandidatePublic:
    signals = MatchSignalBreakdown(
        text_similarity=m.text_similarity,
        category_score=m.category_score,
        item_type_score=m.item_type_score,
        color_score=m.color_score,
        feature_score=m.feature_score,
        temporal_score=m.temporal_score,
        location_score=m.location_score,
        contributing_signals=list(m.contributing_signals or []),
    )
    summary = None
    if candidate_report and candidate_type:
        loc = (
            candidate_report.last_seen_location
            if isinstance(candidate_report, LostReport)
            else candidate_report.found_location
        )
        evt = (
            candidate_report.last_seen_at
            if isinstance(candidate_report, LostReport)
            else candidate_report.found_at
        )
        summary = CandidateSummaryPublic(
            id=candidate_report.id,
            report_type=candidate_type,
            title=candidate_report.title,
            category=candidate_report.category,
            color=candidate_report.color,
            location=loc,
            event_at=evt,
            status=candidate_report.status,
        )
    return MatchCandidatePublic(
        id=m.id,
        lost_report_id=m.lost_report_id,
        found_report_id=m.found_report_id,
        overall_rank_score=m.overall_rank_score,
        confidence_tier=m.confidence_tier,
        status=m.status,
        explanation=m.explanation,
        signals=signals,
        candidate_report=summary,
        created_at=m.created_at,
    )


@router.post("/matching/{report_type}/{report_id}/run", response_model=PaginatedMatchesResponse, dependencies=[Depends(ai_rate_limiter)])
async def run_matching(
    report_type: Literal["lost", "found"],
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedMatchesResponse:
    if report_type == "lost":
        report = (await db.execute(select(LostReport).where(LostReport.id == report_id))).scalar_one_or_none()
        owner_id = report.user_id if report else None
    else:
        report = (await db.execute(select(FoundReport).where(FoundReport.id == report_id))).scalar_one_or_none()
        owner_id = report.finder_id if report else None

    if not report or not owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    _check_report_access(current_user, report, owner_id)

    matches = await run_matching_for_report(db, report_type=report_type, report_id=report_id)
    return await list_report_matches(
        report_type=report_type,
        report_id=report_id,
        page=1,
        page_size=min(20, max(1, len(matches) or 10)),
        current_user=current_user,
        db=db,
    )


@router.get("/matching/{report_type}/{report_id}", response_model=PaginatedMatchesResponse)
async def list_report_matches(
    report_type: Literal["lost", "found"],
    report_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedMatchesResponse:
    if report_type == "lost":
        report = (await db.execute(select(LostReport).where(LostReport.id == report_id))).scalar_one_or_none()
        owner_id = report.user_id if report else None
        filter_col = MatchCandidate.lost_report_id
        opp_type: Literal["lost", "found"] = "found"
    else:
        report = (await db.execute(select(FoundReport).where(FoundReport.id == report_id))).scalar_one_or_none()
        owner_id = report.finder_id if report else None
        filter_col = MatchCandidate.found_report_id
        opp_type = "lost"

    if not report or not owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    _check_report_access(current_user, report, owner_id)

    stmt = select(MatchCandidate).where(filter_col == report_id)
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one() or 0)
    rows = list(
        (
            await db.execute(
                stmt.order_by(MatchCandidate.overall_rank_score.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )

    cand_ids = [m.found_report_id if opp_type == "found" else m.lost_report_id for m in rows]
    cand_map: dict[UUID, LostReport | FoundReport] = {}
    if cand_ids:
        cand_model = FoundReport if opp_type == "found" else LostReport
        cand_rows = (await db.execute(select(cand_model).where(cand_model.id.in_(cand_ids)))).scalars().all()
        cand_map = {c.id: c for c in cand_rows}

    items: list[MatchCandidatePublic] = []
    for m in rows:
        cid = m.found_report_id if opp_type == "found" else m.lost_report_id
        items.append(_build_match_public(m, candidate_report=cand_map.get(cid), candidate_type=opp_type))

    return PaginatedMatchesResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/matches/{match_id}", response_model=MatchCandidatePublic)
async def get_match_detail(
    match_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MatchCandidatePublic:
    m = (await db.execute(select(MatchCandidate).where(MatchCandidate.id == match_id))).scalar_one_or_none()
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    lost = (await db.execute(select(LostReport).where(LostReport.id == m.lost_report_id))).scalar_one_or_none()
    found = (await db.execute(select(FoundReport).where(FoundReport.id == m.found_report_id))).scalar_one_or_none()
    if not lost or not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match reports unavailable")

    authorized = (
        current_user.id in {lost.user_id, found.finder_id}
        or current_user.role == "platform_admin"
        or (
            current_user.role == "campus_admin"
            and current_user.campus_id is not None
            and current_user.campus_id in {lost.campus_id, found.campus_id}
        )
    )
    if not authorized:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this match")

    return _build_match_public(
        m,
        candidate_report=found if current_user.id == lost.user_id else lost,
        candidate_type="found" if current_user.id == lost.user_id else "lost",
    )
