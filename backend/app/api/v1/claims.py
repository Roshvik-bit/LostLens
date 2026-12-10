from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.entities import AuditLog, Claim, FoundReport, LostReport, MatchCandidate, User
from app.schemas.claims import (
    CLAIM_ALLOWED_TRANSITIONS,
    AdditionalInfoSubmitRequest,
    AdminClaimReviewRequest,
    ClaimAdminView,
    ClaimCreateRequest,
    ClaimPublic,
)
from app.services.notifications import create_notification
from app.services.verification.engine import evaluate_ownership_evidence

router = APIRouter(tags=["claims"])


def _check_admin_campus(admin: User, claim: Claim) -> None:
    if admin.role == "platform_admin":
        return
    if admin.role == "campus_admin":
        if not admin.campus_id or claim.campus_id != admin.campus_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot access claims outside your assigned campus",
            )
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")


@router.post("/claims", response_model=ClaimPublic, status_code=status.HTTP_201_CREATED)
async def create_claim(
    payload: ClaimCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClaimPublic:
    match = (
        await db.execute(select(MatchCandidate).where(MatchCandidate.id == payload.match_id))
    ).scalar_one_or_none()
    if not match or match.status in {"dismissed", "resolved"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Eligible match candidate not found")

    lost = (await db.execute(select(LostReport).where(LostReport.id == match.lost_report_id))).scalar_one_or_none()
    found = (await db.execute(select(FoundReport).where(FoundReport.id == match.found_report_id))).scalar_one_or_none()
    if not lost or not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match reports unavailable")

    if lost.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lost-item report owner can initiate a claim for this match",
        )

    existing_active = (
        await db.execute(
            select(Claim).where(
                Claim.match_id == match.id,
                Claim.claimant_id == current_user.id,
                Claim.status.notin_(["rejected", "withdrawn"]),
            )
        )
    ).scalar_one_or_none()
    if existing_active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An active claim already exists for this match")

    evidence_dict = payload.evidence.model_dump()
    verification = evaluate_ownership_evidence(
        evidence_summary=evidence_dict,
        private_lost_clues=lost.private_identifying_details,
        private_found_clues=found.private_holding_details,
    )

    campus = lost.campus_id or found.campus_id or current_user.campus_id
    claim = Claim(
        match_id=match.id,
        lost_report_id=lost.id,
        found_report_id=found.id,
        claimant_id=current_user.id,
        campus_id=campus,
        status="submitted",
        evidence_summary=evidence_dict,
        verification_result=verification,
    )
    db.add(claim)
    await db.flush()

    match.status = "under_review"
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="claim_submitted",
            entity_type="claim",
            entity_id=claim.id,
            details={"match_id": str(match.id), "consistency": verification["consistency"]},
        )
    )
    create_notification(
        db,
        user_id=current_user.id,
        event_type="claim_submitted",
        title="Claim submitted",
        body="Your ownership claim has been submitted for administrator review.",
        related_entity_type="claim",
        related_entity_id=claim.id,
    )
    await db.commit()
    await db.refresh(claim)
    return ClaimPublic.model_validate(claim)


@router.get("/claims", response_model=list[ClaimPublic])
async def list_my_claims(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ClaimPublic]:
    res = await db.execute(
        select(Claim).where(Claim.claimant_id == current_user.id).order_by(Claim.created_at.desc())
    )
    return [ClaimPublic.model_validate(c) for c in res.scalars().all()]


@router.get("/claims/{claim_id}", response_model=ClaimPublic)
async def get_claim(
    claim_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClaimPublic:
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found")
    if claim.claimant_id != current_user.id:
        _check_admin_campus(current_user, claim)
    return ClaimPublic.model_validate(claim)


@router.post("/claims/{claim_id}/additional-information", response_model=ClaimPublic)
async def submit_additional_information(
    claim_id: UUID,
    payload: AdditionalInfoSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClaimPublic:
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found")
    if claim.claimant_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the claimant can respond to this claim")
    if claim.status != "additional_information_required":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Additional information is not currently requested for this claim",
        )

    lost = (await db.execute(select(LostReport).where(LostReport.id == claim.lost_report_id))).scalar_one_or_none()
    found = (await db.execute(select(FoundReport).where(FoundReport.id == claim.found_report_id))).scalar_one_or_none()

    claim.additional_info_response = payload.response_text.strip()
    claim.status = "under_review"
    claim.verification_result = evaluate_ownership_evidence(
        evidence_summary=claim.evidence_summary or {},
        private_lost_clues=lost.private_identifying_details if lost else None,
        private_found_clues=found.private_holding_details if found else None,
        additional_info_response=claim.additional_info_response,
    )
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="claim_additional_info_submitted",
            entity_type="claim",
            entity_id=claim.id,
        )
    )
    create_notification(
        db,
        user_id=current_user.id,
        event_type="claim_under_review",
        title="Additional information received",
        body="Your claim has returned to under review.",
        related_entity_type="claim",
        related_entity_id=claim.id,
    )
    await db.commit()
    await db.refresh(claim)
    return ClaimPublic.model_validate(claim)


@router.post("/claims/{claim_id}/withdraw", response_model=ClaimPublic)
async def withdraw_claim(
    claim_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClaimPublic:
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found")
    if claim.claimant_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the claimant can withdraw this claim")
    if "withdrawn" not in CLAIM_ALLOWED_TRANSITIONS.get(claim.status, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot withdraw claim in status '{claim.status}'",
        )

    claim.status = "withdrawn"
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="claim_withdrawn",
            entity_type="claim",
            entity_id=claim.id,
        )
    )
    create_notification(
        db,
        user_id=current_user.id,
        event_type="claim_withdrawn",
        title="Claim withdrawn",
        body="You withdrew your ownership claim.",
        related_entity_type="claim",
        related_entity_id=claim.id,
    )
    await db.commit()
    await db.refresh(claim)
    return ClaimPublic.model_validate(claim)


@router.get("/admin/claims", response_model=list[ClaimAdminView])
async def admin_list_claims(
    campus_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("campus_admin", "platform_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[ClaimAdminView]:
    stmt = select(Claim)
    if current_user.role == "campus_admin":
        if not current_user.campus_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Campus administrator has no assigned campus")
        if campus_id and campus_id != current_user.campus_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access claims from another campus")
        stmt = stmt.where(Claim.campus_id == current_user.campus_id)
    elif campus_id:
        stmt = stmt.where(Claim.campus_id == campus_id)

    if status_filter:
        stmt = stmt.where(Claim.status == status_filter)

    res = await db.execute(stmt.order_by(Claim.created_at.desc()))
    return [ClaimAdminView.model_validate(c) for c in res.scalars().all()]


@router.post("/admin/claims/{claim_id}/review", response_model=ClaimAdminView)
async def admin_review_claim(
    claim_id: UUID,
    payload: AdminClaimReviewRequest,
    current_user: User = Depends(require_roles("campus_admin", "platform_admin")),
    db: AsyncSession = Depends(get_db),
) -> ClaimAdminView:
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found")
    _check_admin_campus(current_user, claim)

    allowed = CLAIM_ALLOWED_TRANSITIONS.get(claim.status, set())
    if payload.decision not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transition from '{claim.status}' to '{payload.decision}'",
        )
    if payload.decision == "additional_information_required" and not (payload.additional_info_request or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please specify what additional information is requested",
        )

    claim.status = payload.decision
    claim.reviewed_by = current_user.id
    claim.review_notes = payload.review_notes.strip()
    if payload.decision == "additional_information_required" and payload.additional_info_request:
        claim.additional_info_request = payload.additional_info_request.strip()

    match = (await db.execute(select(MatchCandidate).where(MatchCandidate.id == claim.match_id))).scalar_one_or_none()
    if match:
        if payload.decision == "approved":
            match.status = "verified"
        elif payload.decision in {"under_review", "additional_information_required"}:
            match.status = "under_review"

    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=f"claim_{payload.decision}",
            entity_type="claim",
            entity_id=claim.id,
            details={"review_notes": claim.review_notes},
        )
    )
    create_notification(
        db,
        user_id=claim.claimant_id,
        event_type=f"claim_{payload.decision}",
        title=f"Claim update: {payload.decision.replace('_', ' ')}",
        body="An administrator reviewed your claim. Open Claims to view the latest status and instructions.",
        related_entity_type="claim",
        related_entity_id=claim.id,
    )
    await db.commit()
    await db.refresh(claim)
    return ClaimAdminView.model_validate(claim)
