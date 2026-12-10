from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.categories import (
    FOUND_ALLOWED_TRANSITIONS,
    ITEM_CATEGORIES,
    LOST_ALLOWED_TRANSITIONS,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import AuditLog, FoundReport, ItemImage, LostReport, User
from app.schemas.reports import (
    FoundReportCreate,
    FoundReportPublic,
    FoundReportUpdate,
    ItemImagePublic,
    LostReportCreate,
    LostReportPublic,
    LostReportUpdate,
    PaginatedFoundReports,
    PaginatedLostReports,
)
from app.services.intelligence_jobs import enqueue_intelligence_job
from app.services.matching.engine import dismiss_stale_matches_for_report
from app.services.storage import (
    MAX_IMAGE_BYTES,
    MAX_IMAGES_PER_REPORT,
    StorageError,
    SupabaseStorageProvider,
    detect_image_mime,
    get_storage_provider,
)

router = APIRouter(prefix="/reports", tags=["reports"])


async def _enqueue_report_pipeline(
    db: AsyncSession,
    *,
    report_type: str,
    report_id: UUID,
    force: bool = False,
) -> None:
    try:
        job_type = "report_analysis" if get_settings().gemini_api_key else "report_matching"
        await enqueue_intelligence_job(
            db,
            report_type=report_type,
            report_id=report_id,
            job_type=job_type,
            force=force,
        )
    except Exception:
        pass


@router.get("/categories", response_model=list[str])
async def list_categories() -> list[str]:
    return list(ITEM_CATEGORIES)


async def _get_report_images(db: AsyncSession, report_type: str, report_id: UUID) -> list[ItemImagePublic]:
    res = await db.execute(
        select(ItemImage)
        .where(ItemImage.report_type == report_type, ItemImage.report_id == report_id)
        .order_by(ItemImage.created_at.asc())
    )
    return [ItemImagePublic.model_validate(img) for img in res.scalars().all()]


async def _get_report_images_map(
    db: AsyncSession, report_type: str, report_ids: list[UUID]
) -> dict[UUID, list[ItemImagePublic]]:
    if not report_ids:
        return {}
    res = await db.execute(
        select(ItemImage)
        .where(ItemImage.report_type == report_type, ItemImage.report_id.in_(report_ids))
        .order_by(ItemImage.created_at.asc())
    )
    grouped: dict[UUID, list[ItemImagePublic]] = {}
    for img in res.scalars().all():
        grouped.setdefault(img.report_id, []).append(ItemImagePublic.model_validate(img))
    return grouped


def _to_lost_public(report: LostReport, user_id: UUID, images: list[ItemImagePublic]) -> LostReportPublic:
    data = LostReportPublic.model_validate(report)
    data.is_owner = report.user_id == user_id
    data.images = images
    return data


def _to_found_public(report: FoundReport, user_id: UUID, images: list[ItemImagePublic]) -> FoundReportPublic:
    data = FoundReportPublic.model_validate(report)
    data.is_owner = report.finder_id == user_id
    data.images = images
    return data


@router.post("/lost", response_model=LostReportPublic, status_code=status.HTTP_201_CREATED)
async def create_lost_report(
    payload: LostReportCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LostReportPublic:
    campus = payload.campus_id or current_user.campus_id
    report = LostReport(
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        color=payload.color.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        last_seen_location=payload.last_seen_location.strip(),
        last_seen_at=payload.last_seen_at,
        campus_id=campus,
        private_identifying_details=payload.private_identifying_details.strip(),
        status="open",
    )
    db.add(report)
    await db.flush()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="lost_report_created",
            entity_type="lost_report",
            entity_id=report.id,
        )
    )
    await db.commit()
    await db.refresh(report)
    await _enqueue_report_pipeline(db, report_type="lost", report_id=report.id)
    return _to_lost_public(report, current_user.id, [])


@router.get("/lost", response_model=PaginatedLostReports)
async def list_lost_reports(
    q: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None),
    campus_id: str | None = Query(default=None),
    location: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status"),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    mine: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedLostReports:
    stmt = select(LostReport)
    if mine:
        stmt = stmt.where(LostReport.user_id == current_user.id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(LostReport.title.ilike(pattern), LostReport.description.ilike(pattern)))
    if category:
        stmt = stmt.where(LostReport.category == category)
    if campus_id:
        stmt = stmt.where(LostReport.campus_id == campus_id)
    if location:
        stmt = stmt.where(LostReport.last_seen_location.ilike(f"%{location.strip()}%"))
    if status_filter:
        stmt = stmt.where(LostReport.status == status_filter)
    if date_from:
        stmt = stmt.where(LostReport.last_seen_at >= date_from)
    if date_to:
        stmt = stmt.where(LostReport.last_seen_at <= date_to)

    total_res = await db.execute(select(func.count()).select_from(stmt.subquery()))
    total = int(total_res.scalar_one() or 0)

    rows_res = await db.execute(
        stmt.order_by(LostReport.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    rows = list(rows_res.scalars().all())
    img_map = await _get_report_images_map(db, "lost", [r.id for r in rows])
    items = [_to_lost_public(r, current_user.id, img_map.get(r.id, [])) for r in rows]
    return PaginatedLostReports(items=items, total=total, page=page, page_size=page_size)


@router.get("/lost/{report_id}", response_model=LostReportPublic)
async def get_lost_report(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LostReportPublic:
    res = await db.execute(select(LostReport).where(LostReport.id == report_id))
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lost report not found")
    imgs = await _get_report_images(db, "lost", report.id)
    return _to_lost_public(report, current_user.id, imgs)


@router.patch("/lost/{report_id}", response_model=LostReportPublic)
async def update_lost_report(
    report_id: UUID,
    payload: LostReportUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LostReportPublic:
    res = await db.execute(select(LostReport).where(LostReport.id == report_id))
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lost report not found")
    if report.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the report owner can modify this report")

    if payload.status and payload.status != report.status:
        allowed = LOST_ALLOWED_TRANSITIONS.get(report.status, set())
        if payload.status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status transition from '{report.status}' to '{payload.status}'",
            )
        report.status = payload.status
        db.add(
            AuditLog(
                actor_id=current_user.id,
                action="lost_report_status_changed",
                entity_type="lost_report",
                entity_id=report.id,
                details={"new_status": payload.status},
            )
        )

    content_changed = False
    for field in ("title", "description", "category", "color", "brand", "last_seen_location"):
        val = getattr(payload, field)
        if val is not None:
            setattr(report, field, val.strip() if isinstance(val, str) else val)
            if field in {"title", "description", "category", "color", "brand"}:
                content_changed = True

    await db.commit()
    await db.refresh(report)
    if payload.status in {"closed", "resolved", "recovered"}:
        try:
            await dismiss_stale_matches_for_report(db, report_type="lost", report_id=report.id)
        except Exception:
            pass
    elif content_changed:
        await _enqueue_report_pipeline(db, report_type="lost", report_id=report.id, force=True)
    imgs = await _get_report_images(db, "lost", report.id)
    return _to_lost_public(report, current_user.id, imgs)


@router.post("/found", response_model=FoundReportPublic, status_code=status.HTTP_201_CREATED)
async def create_found_report(
    payload: FoundReportCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FoundReportPublic:
    campus = payload.campus_id or current_user.campus_id
    report = FoundReport(
        finder_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        color=payload.color.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        found_location=payload.found_location.strip(),
        found_at=payload.found_at,
        campus_id=campus,
        private_holding_details=payload.private_holding_details.strip(),
        status="available",
    )
    db.add(report)
    await db.flush()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="found_report_created",
            entity_type="found_report",
            entity_id=report.id,
        )
    )
    await db.commit()
    await db.refresh(report)
    await _enqueue_report_pipeline(db, report_type="found", report_id=report.id)
    return _to_found_public(report, current_user.id, [])


@router.get("/found", response_model=PaginatedFoundReports)
async def list_found_reports(
    q: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None),
    campus_id: str | None = Query(default=None),
    location: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status"),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    mine: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedFoundReports:
    stmt = select(FoundReport)
    if mine:
        stmt = stmt.where(FoundReport.finder_id == current_user.id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(FoundReport.title.ilike(pattern), FoundReport.description.ilike(pattern)))
    if category:
        stmt = stmt.where(FoundReport.category == category)
    if campus_id:
        stmt = stmt.where(FoundReport.campus_id == campus_id)
    if location:
        stmt = stmt.where(FoundReport.found_location.ilike(f"%{location.strip()}%"))
    if status_filter:
        stmt = stmt.where(FoundReport.status == status_filter)
    if date_from:
        stmt = stmt.where(FoundReport.found_at >= date_from)
    if date_to:
        stmt = stmt.where(FoundReport.found_at <= date_to)

    total_res = await db.execute(select(func.count()).select_from(stmt.subquery()))
    total = int(total_res.scalar_one() or 0)

    rows_res = await db.execute(
        stmt.order_by(FoundReport.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    rows = list(rows_res.scalars().all())
    img_map = await _get_report_images_map(db, "found", [r.id for r in rows])
    items = [_to_found_public(r, current_user.id, img_map.get(r.id, [])) for r in rows]
    return PaginatedFoundReports(items=items, total=total, page=page, page_size=page_size)


@router.get("/found/{report_id}", response_model=FoundReportPublic)
async def get_found_report(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FoundReportPublic:
    res = await db.execute(select(FoundReport).where(FoundReport.id == report_id))
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Found report not found")
    imgs = await _get_report_images(db, "found", report.id)
    return _to_found_public(report, current_user.id, imgs)


@router.patch("/found/{report_id}", response_model=FoundReportPublic)
async def update_found_report(
    report_id: UUID,
    payload: FoundReportUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FoundReportPublic:
    res = await db.execute(select(FoundReport).where(FoundReport.id == report_id))
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Found report not found")
    if report.finder_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the finder can modify this report")

    if payload.status and payload.status != report.status:
        allowed = FOUND_ALLOWED_TRANSITIONS.get(report.status, set())
        if payload.status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status transition from '{report.status}' to '{payload.status}'",
            )
        report.status = payload.status
        db.add(
            AuditLog(
                actor_id=current_user.id,
                action="found_report_status_changed",
                entity_type="found_report",
                entity_id=report.id,
                details={"new_status": payload.status},
            )
        )

    content_changed = False
    for field in ("title", "description", "category", "color", "brand", "found_location"):
        val = getattr(payload, field)
        if val is not None:
            setattr(report, field, val.strip() if isinstance(val, str) else val)
            if field in {"title", "description", "category", "color", "brand"}:
                content_changed = True

    await db.commit()
    await db.refresh(report)
    if payload.status in {"closed", "recovered", "handed_over", "claimed"}:
        try:
            await dismiss_stale_matches_for_report(db, report_type="found", report_id=report.id)
        except Exception:
            pass
    elif content_changed:
        await _enqueue_report_pipeline(db, report_type="found", report_id=report.id, force=True)
    imgs = await _get_report_images(db, "found", report.id)
    return _to_found_public(report, current_user.id, imgs)


@router.post("/{report_type}/{report_id}/images", response_model=ItemImagePublic, status_code=status.HTTP_201_CREATED)
async def upload_report_image(
    report_type: Literal["lost", "found"],
    report_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ItemImagePublic:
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
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the report owner can upload images")

    existing_imgs = await _get_report_images(db, report_type, report_id)
    if len(existing_imgs) >= MAX_IMAGES_PER_REPORT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {MAX_IMAGES_PER_REPORT} images allowed per report",
        )

    data = await file.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Image exceeds 5 MB limit")

    detected_mime = detect_image_mime(data)
    if not detected_mime:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported or malformed image file")

    try:
        storage_key = get_storage_provider().save(data, detected_mime)
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Storage service unavailable") from exc
    img = ItemImage(
        report_type=report_type,
        report_id=report_id,
        storage_path=storage_key,
        mime_type=detected_mime,
        is_primary=len(existing_imgs) == 0,
    )
    db.add(img)
    await db.commit()
    await db.refresh(img)
    await _enqueue_report_pipeline(db, report_type=report_type, report_id=report_id, force=True)
    return ItemImagePublic.model_validate(img)


async def _authorize_image_access(db: AsyncSession, img: ItemImage, user: User) -> None:
    if img.report_type == "lost":
        report = (await db.execute(select(LostReport).where(LostReport.id == img.report_id))).scalar_one_or_none()
        owner_id = report.user_id if report else None
    else:
        report = (await db.execute(select(FoundReport).where(FoundReport.id == img.report_id))).scalar_one_or_none()
        owner_id = report.finder_id if report else None

    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent report not found")
    if owner_id == user.id or user.role == "platform_admin":
        return
    if user.role == "campus_admin" and user.campus_id is not None and report.campus_id == user.campus_id:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this report image")


@router.get("/images/{image_id}")
async def get_report_image(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    res = await db.execute(select(ItemImage).where(ItemImage.id == image_id))
    img = res.scalar_one_or_none()
    if not img:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
    await _authorize_image_access(db, img, current_user)
    try:
        content = get_storage_provider().read(img.storage_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file missing") from exc
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Storage service unavailable") from exc
    return Response(content=content, media_type=img.mime_type)


@router.get("/images/{image_id}/signed-url")
async def get_report_image_signed_url(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | int]:
    res = await db.execute(select(ItemImage).where(ItemImage.id == image_id))
    img = res.scalar_one_or_none()
    if not img:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
    await _authorize_image_access(db, img, current_user)

    provider = get_storage_provider()
    if not isinstance(provider, SupabaseStorageProvider):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Signed URLs are only available when Supabase Storage is active",
        )
    expires_in = 120
    try:
        signed_url = provider.create_signed_url(img.storage_path, expires_in=expires_in)
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Storage service unavailable") from exc
    return {"signed_url": signed_url, "expires_in": expires_in}


@router.delete("/{report_type}/{report_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report_image(
    report_type: Literal["lost", "found"],
    report_id: UUID,
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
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
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the report owner can delete images")

    img_res = await db.execute(
        select(ItemImage).where(
            ItemImage.id == image_id,
            ItemImage.report_type == report_type,
            ItemImage.report_id == report_id,
        )
    )
    img = img_res.scalar_one_or_none()
    if not img:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    get_storage_provider().delete(img.storage_path)
    await db.delete(img)
    await db.commit()
    await _enqueue_report_pipeline(db, report_type=report_type, report_id=report_id, force=True)
