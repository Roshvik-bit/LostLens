from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.entities import (
    AuditLog,
    Claim,
    FoundReport,
    HandoverConfirmation,
    LostReport,
    MatchCandidate,
    RecoveryArrangement,
    RecoveryCase,
    RecoveryEvent,
    RecoveryRecord,
    User,
)
from app.schemas.recovery import (
    RECOVERY_ALLOWED_TRANSITIONS,
    ArrangementCreateRequest,
    ArrangementRespondRequest,
    DisputeCreateRequest,
    HandoverConfirmationPublic,
    HandoverConfirmRequest,
    RecoveryArrangementPublic,
    RecoveryCasePublic,
    RecoveryCreateRequest,
    RecoveryEventPublic,
    RecoveryStatusUpdateRequest,
)
from app.services.notifications import create_notification

router = APIRouter(tags=["recovery"])


def _is_authorized_admin(user: User, case_campus: str | None) -> bool:
    if user.role == "platform_admin":
        return True
    if user.role == "campus_admin" and user.campus_id and case_campus == user.campus_id:
        return True
    return False


def _authorize_case_access(user: User, case: RecoveryCase) -> str:
    if user.id == case.claimant_id:
        return "claimant"
    if user.id == case.finder_id:
        return "finder"
    if _is_authorized_admin(user, case.campus_id):
        return "coordinator"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this recovery case")


async def _hydrate_case(db: AsyncSession, case: RecoveryCase) -> RecoveryCasePublic:
    arrs = (
        await db.execute(
            select(RecoveryArrangement)
            .where(RecoveryArrangement.recovery_case_id == case.id)
            .order_by(RecoveryArrangement.created_at.asc())
        )
    ).scalars().all()
    confs = (
        await db.execute(
            select(HandoverConfirmation)
            .where(HandoverConfirmation.recovery_case_id == case.id)
            .order_by(HandoverConfirmation.confirmed_at.asc())
        )
    ).scalars().all()
    events = (
        await db.execute(
            select(RecoveryEvent)
            .where(RecoveryEvent.recovery_case_id == case.id)
            .order_by(RecoveryEvent.created_at.asc())
        )
    ).scalars().all()

    data = RecoveryCasePublic.model_validate(case)
    data.arrangements = [RecoveryArrangementPublic.model_validate(a) for a in arrs]
    data.confirmations = [HandoverConfirmationPublic.model_validate(c) for c in confs]
    data.events = [RecoveryEventPublic.model_validate(e) for e in events]
    return data


async def _hydrate_cases_batch(db: AsyncSession, cases: list[RecoveryCase]) -> list[RecoveryCasePublic]:
    if not cases:
        return []
    case_ids = [c.id for c in cases]
    arrs = (
        await db.execute(
            select(RecoveryArrangement)
            .where(RecoveryArrangement.recovery_case_id.in_(case_ids))
            .order_by(RecoveryArrangement.created_at.asc())
        )
    ).scalars().all()
    confs = (
        await db.execute(
            select(HandoverConfirmation)
            .where(HandoverConfirmation.recovery_case_id.in_(case_ids))
            .order_by(HandoverConfirmation.confirmed_at.asc())
        )
    ).scalars().all()
    events = (
        await db.execute(
            select(RecoveryEvent)
            .where(RecoveryEvent.recovery_case_id.in_(case_ids))
            .order_by(RecoveryEvent.created_at.asc())
        )
    ).scalars().all()

    arr_map: dict[UUID, list[RecoveryArrangementPublic]] = {}
    for a in arrs:
        arr_map.setdefault(a.recovery_case_id, []).append(RecoveryArrangementPublic.model_validate(a))
    conf_map: dict[UUID, list[HandoverConfirmationPublic]] = {}
    for c in confs:
        conf_map.setdefault(c.recovery_case_id, []).append(HandoverConfirmationPublic.model_validate(c))
    event_map: dict[UUID, list[RecoveryEventPublic]] = {}
    for e in events:
        event_map.setdefault(e.recovery_case_id, []).append(RecoveryEventPublic.model_validate(e))

    out: list[RecoveryCasePublic] = []
    for case in cases:
        data = RecoveryCasePublic.model_validate(case)
        data.arrangements = arr_map.get(case.id, [])
        data.confirmations = conf_map.get(case.id, [])
        data.events = event_map.get(case.id, [])
        out.append(data)
    return out


def _notify_participants(
    db: AsyncSession,
    case: RecoveryCase,
    *,
    event_type: str,
    title: str,
    body: str,
) -> None:
    for uid in {case.claimant_id, case.finder_id}:
        create_notification(
            db,
            user_id=uid,
            event_type=event_type,
            title=title,
            body=body,
            related_entity_type="recovery_case",
            related_entity_id=case.id,
        )


async def _finalize_recovery(
    db: AsyncSession,
    case: RecoveryCase,
    *,
    actor: User,
    handover_location: str,
    notes: str | None,
) -> None:
    now = datetime.now(timezone.utc)
    prev_status = case.status
    case.status = "completed"
    case.completed_at = now
    if actor.role in {"campus_admin", "platform_admin"}:
        case.coordinator_id = actor.id

    existing_record = (
        await db.execute(select(RecoveryRecord).where(RecoveryRecord.claim_id == case.claim_id))
    ).scalar_one_or_none()
    if not existing_record:
        db.add(
            RecoveryRecord(
                claim_id=case.claim_id,
                handover_location=handover_location,
                handover_at=now,
                approved_by=case.coordinator_id or actor.id,
                notes=notes,
            )
        )

    lost = (await db.execute(select(LostReport).where(LostReport.id == case.lost_report_id))).scalar_one_or_none()
    found = (await db.execute(select(FoundReport).where(FoundReport.id == case.found_report_id))).scalar_one_or_none()
    claim = (await db.execute(select(Claim).where(Claim.id == case.claim_id))).scalar_one_or_none()
    if lost:
        lost.status = "recovered"
    if found:
        found.status = "recovered"
    if claim:
        match = (await db.execute(select(MatchCandidate).where(MatchCandidate.id == claim.match_id))).scalar_one_or_none()
        if match:
            match.status = "resolved"

    db.add(
        RecoveryEvent(
            recovery_case_id=case.id,
            actor_id=actor.id,
            event_type="recovery_completed",
            from_status=prev_status,
            to_status="completed",
            note=notes or "Handover confirmed and recovery completed.",
        )
    )
    db.add(
        AuditLog(
            actor_id=actor.id,
            action="recovery_completed",
            entity_type="recovery_case",
            entity_id=case.id,
            details={"claim_id": str(case.claim_id), "handover_location": handover_location},
        )
    )
    _notify_participants(
        db,
        case,
        event_type="recovery_completed",
        title="Recovery completed",
        body="Item handover has been confirmed and the recovery case is now complete.",
    )


@router.post("/recovery", response_model=RecoveryCasePublic, status_code=status.HTTP_201_CREATED)
async def create_recovery_case(
    payload: RecoveryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecoveryCasePublic:
    claim = (await db.execute(select(Claim).where(Claim.id == payload.claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found")
    if claim.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only approved claims can enter recovery coordination",
        )

    found = (await db.execute(select(FoundReport).where(FoundReport.id == claim.found_report_id))).scalar_one_or_none()
    lost = (await db.execute(select(LostReport).where(LostReport.id == claim.lost_report_id))).scalar_one_or_none()
    if not found or not lost:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated reports not found")

    if current_user.id not in {claim.claimant_id, found.finder_id} and not _is_authorized_admin(
        current_user, claim.campus_id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to initiate recovery")

    existing = (await db.execute(select(RecoveryCase).where(RecoveryCase.claim_id == claim.id))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A recovery case already exists for this claim")

    case = RecoveryCase(
        claim_id=claim.id,
        lost_report_id=lost.id,
        found_report_id=found.id,
        claimant_id=claim.claimant_id,
        finder_id=found.finder_id,
        coordinator_id=claim.reviewed_by,
        campus_id=claim.campus_id,
        status="initiated",
    )
    db.add(case)
    await db.flush()

    db.add(
        RecoveryEvent(
            recovery_case_id=case.id,
            actor_id=current_user.id,
            event_type="recovery_case_created",
            from_status=None,
            to_status="initiated",
            note="Recovery case initiated from approved claim.",
        )
    )
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="recovery_case_created",
            entity_type="recovery_case",
            entity_id=case.id,
            details={"claim_id": str(claim.id)},
        )
    )
    _notify_participants(
        db,
        case,
        event_type="recovery_case_created",
        title="Recovery coordination started",
        body="Your approved claim now has an active recovery case. Propose a safe campus collection point.",
    )
    await db.commit()
    await db.refresh(case)
    return await _hydrate_case(db, case)


@router.get("/recovery", response_model=list[RecoveryCasePublic])
async def list_my_recoveries(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[RecoveryCasePublic]:
    res = await db.execute(
        select(RecoveryCase)
        .where(or_(RecoveryCase.claimant_id == current_user.id, RecoveryCase.finder_id == current_user.id))
        .order_by(RecoveryCase.created_at.desc())
    )
    return await _hydrate_cases_batch(db, list(res.scalars().all()))


@router.get("/recovery/{recovery_id}", response_model=RecoveryCasePublic)
async def get_recovery_case(
    recovery_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecoveryCasePublic:
    case = (await db.execute(select(RecoveryCase).where(RecoveryCase.id == recovery_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery case not found")
    _authorize_case_access(current_user, case)
    return await _hydrate_case(db, case)


@router.patch("/recovery/{recovery_id}/status", response_model=RecoveryCasePublic)
async def update_recovery_status(
    recovery_id: UUID,
    payload: RecoveryStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecoveryCasePublic:
    case = (await db.execute(select(RecoveryCase).where(RecoveryCase.id == recovery_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery case not found")
    role = _authorize_case_access(current_user, case)

    if payload.status not in RECOVERY_ALLOWED_TRANSITIONS.get(case.status, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid recovery transition from '{case.status}' to '{payload.status}'",
        )
    if payload.status in {"cancelled", "disputed"} and not (payload.reason or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A documented reason is required when setting status to '{payload.status}'",
        )
    if case.status == "disputed" and role != "coordinator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized administrator can resolve a disputed recovery",
        )
    if payload.status == "completed" and role != "coordinator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Use handover confirmation or administrator approval to complete recovery",
        )

    prev = case.status
    if payload.status == "completed":
        await _finalize_recovery(
            db,
            case,
            actor=current_user,
            handover_location=case.campus_id or "Campus Lost & Found Desk",
            notes=payload.reason,
        )
    else:
        case.status = payload.status
        case.status_reason = payload.reason.strip() if payload.reason else None
        db.add(
            RecoveryEvent(
                recovery_case_id=case.id,
                actor_id=current_user.id,
                event_type=f"recovery_{payload.status}",
                from_status=prev,
                to_status=payload.status,
                note=case.status_reason,
            )
        )
        db.add(
            AuditLog(
                actor_id=current_user.id,
                action=f"recovery_{payload.status}",
                entity_type="recovery_case",
                entity_id=case.id,
                details={"reason": case.status_reason},
            )
        )
        _notify_participants(
            db,
            case,
            event_type=f"recovery_{payload.status}",
            title=f"Recovery update: {payload.status.replace('_', ' ')}",
            body="Your recovery case status has been updated.",
        )

    await db.commit()
    await db.refresh(case)
    return await _hydrate_case(db, case)


@router.post("/recovery/{recovery_id}/arrangements", response_model=RecoveryCasePublic, status_code=status.HTTP_201_CREATED)
async def propose_arrangement(
    recovery_id: UUID,
    payload: ArrangementCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecoveryCasePublic:
    case = (await db.execute(select(RecoveryCase).where(RecoveryCase.id == recovery_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery case not found")
    _authorize_case_access(current_user, case)

    if case.status in {"completed", "cancelled", "disputed"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot propose arrangement when recovery is '{case.status}'",
        )

    arr = RecoveryArrangement(
        recovery_case_id=case.id,
        proposed_by=current_user.id,
        handover_point=payload.handover_point.strip(),
        scheduled_window=payload.scheduled_window.strip(),
        notes=payload.notes.strip() if payload.notes else None,
        status="proposed",
    )
    db.add(arr)
    prev = case.status
    if case.status == "initiated":
        case.status = "coordination_pending"
    db.add(
        RecoveryEvent(
            recovery_case_id=case.id,
            actor_id=current_user.id,
            event_type="arrangement_proposed",
            from_status=prev,
            to_status=case.status,
            note=f"Proposed {arr.handover_point} ({arr.scheduled_window})",
        )
    )
    _notify_participants(
        db,
        case,
        event_type="arrangement_proposed",
        title="Handover arrangement proposed",
        body="A safe campus collection point and time window have been proposed.",
    )
    await db.commit()
    await db.refresh(case)
    return await _hydrate_case(db, case)


@router.post("/recovery/{recovery_id}/arrangements/{arrangement_id}/respond", response_model=RecoveryCasePublic)
async def respond_to_arrangement(
    recovery_id: UUID,
    arrangement_id: UUID,
    payload: ArrangementRespondRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecoveryCasePublic:
    case = (await db.execute(select(RecoveryCase).where(RecoveryCase.id == recovery_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery case not found")
    role = _authorize_case_access(current_user, case)

    if case.status in {"completed", "cancelled", "disputed"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot respond to arrangement when recovery is '{case.status}'",
        )

    arr = (
        await db.execute(
            select(RecoveryArrangement).where(
                RecoveryArrangement.id == arrangement_id,
                RecoveryArrangement.recovery_case_id == case.id,
            )
        )
    ).scalar_one_or_none()
    if not arr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arrangement not found")
    if arr.status != "proposed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Arrangement has already been resolved as '{arr.status}'",
        )
    if arr.proposed_by == current_user.id and role != "coordinator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot accept your own proposed arrangement",
        )

    arr.status = payload.decision
    arr.responded_by = current_user.id
    arr.response_note = payload.response_note.strip() if payload.response_note else None

    prev = case.status
    if payload.decision == "accepted":
        case.status = "handover_scheduled"
        event_type = "handover_scheduled"
        notif_title = "Handover scheduled"
        notif_body = f"Handover scheduled at {arr.handover_point} ({arr.scheduled_window})."
    else:
        case.status = "coordination_pending"
        event_type = "arrangement_updated"
        notif_title = "Arrangement update requested"
        notif_body = "A participant requested changes to the proposed handover arrangement."

    db.add(
        RecoveryEvent(
            recovery_case_id=case.id,
            actor_id=current_user.id,
            event_type=event_type,
            from_status=prev,
            to_status=case.status,
            note=arr.response_note,
        )
    )
    _notify_participants(db, case, event_type=event_type, title=notif_title, body=notif_body)
    await db.commit()
    await db.refresh(case)
    return await _hydrate_case(db, case)


@router.post("/recovery/{recovery_id}/confirm-handover", response_model=RecoveryCasePublic)
async def confirm_handover(
    recovery_id: UUID,
    payload: HandoverConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecoveryCasePublic:
    case = (await db.execute(select(RecoveryCase).where(RecoveryCase.id == recovery_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery case not found")
    role = _authorize_case_access(current_user, case)

    if case.status not in {"handover_scheduled", "handover_in_progress"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Handover cannot be confirmed while recovery is '{case.status}'",
        )

    existing_conf = (
        await db.execute(
            select(HandoverConfirmation).where(
                HandoverConfirmation.recovery_case_id == case.id,
                HandoverConfirmation.confirmed_by == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if existing_conf:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You have already confirmed this handover")

    conf = HandoverConfirmation(
        recovery_case_id=case.id,
        confirmed_by=current_user.id,
        participant_role=role,
        confirmation_note=payload.confirmation_note.strip() if payload.confirmation_note else None,
    )
    db.add(conf)
    await db.flush()

    all_confs = list(
        (
            await db.execute(select(HandoverConfirmation).where(HandoverConfirmation.recovery_case_id == case.id))
        )
        .scalars()
        .all()
    )
    roles_confirmed = {c.participant_role for c in all_confs}

    if {"claimant", "finder"}.issubset(roles_confirmed) or (
        "coordinator" in roles_confirmed and ("claimant" in roles_confirmed or "finder" in roles_confirmed)
    ):
        arrs = (
            await db.execute(
                select(RecoveryArrangement)
                .where(RecoveryArrangement.recovery_case_id == case.id, RecoveryArrangement.status == "accepted")
                .order_by(RecoveryArrangement.created_at.desc())
            )
        ).scalars().all()
        loc = arrs[0].handover_point if arrs else (case.campus_id or "Campus Lost & Found Desk")
        await _finalize_recovery(
            db,
            case,
            actor=current_user,
            handover_location=loc,
            notes=payload.confirmation_note,
        )
    else:
        prev = case.status
        case.status = "handover_in_progress"
        db.add(
            RecoveryEvent(
                recovery_case_id=case.id,
                actor_id=current_user.id,
                event_type="handover_confirmed",
                from_status=prev,
                to_status="handover_in_progress",
                note=f"Confirmed by {role}. Awaiting counterpart/coordinator confirmation.",
            )
        )
        db.add(
            AuditLog(
                actor_id=current_user.id,
                action="handover_confirmed",
                entity_type="recovery_case",
                entity_id=case.id,
                details={"participant_role": role},
            )
        )
        _notify_participants(
            db,
            case,
            event_type="handover_confirmed",
            title="Handover confirmation recorded",
            body="One participant confirmed handover; awaiting final counterpart confirmation.",
        )

    await db.commit()
    await db.refresh(case)
    return await _hydrate_case(db, case)


@router.post("/recovery/{recovery_id}/dispute", response_model=RecoveryCasePublic)
async def dispute_recovery(
    recovery_id: UUID,
    payload: DisputeCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecoveryCasePublic:
    case = (await db.execute(select(RecoveryCase).where(RecoveryCase.id == recovery_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery case not found")
    _authorize_case_access(current_user, case)

    if "disputed" not in RECOVERY_ALLOWED_TRANSITIONS.get(case.status, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot dispute recovery in status '{case.status}'",
        )

    prev = case.status
    case.status = "disputed"
    case.status_reason = payload.reason.strip()
    db.add(
        RecoveryEvent(
            recovery_case_id=case.id,
            actor_id=current_user.id,
            event_type="recovery_disputed",
            from_status=prev,
            to_status="disputed",
            note=case.status_reason,
        )
    )
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="recovery_disputed",
            entity_type="recovery_case",
            entity_id=case.id,
            details={"reason": case.status_reason},
        )
    )
    _notify_participants(
        db,
        case,
        event_type="recovery_disputed",
        title="Recovery case disputed",
        body="A recovery issue was reported and escalated to an administrator.",
    )
    await db.commit()
    await db.refresh(case)
    return await _hydrate_case(db, case)


@router.get("/admin/recovery", response_model=list[RecoveryCasePublic])
async def admin_list_recoveries(
    campus_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("campus_admin", "platform_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[RecoveryCasePublic]:
    stmt = select(RecoveryCase)
    if current_user.role == "campus_admin":
        if not current_user.campus_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Campus administrator has no assigned campus")
        if campus_id and campus_id != current_user.campus_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access recovery cases from another campus")
        stmt = stmt.where(RecoveryCase.campus_id == current_user.campus_id)
    elif campus_id:
        stmt = stmt.where(RecoveryCase.campus_id == campus_id)

    if status_filter:
        stmt = stmt.where(RecoveryCase.status == status_filter)

    rows = (await db.execute(stmt.order_by(RecoveryCase.created_at.desc()))).scalars().all()
    return await _hydrate_cases_batch(db, list(rows))
