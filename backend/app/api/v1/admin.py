from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.entities import AuditLog, User
from app.schemas.auth import RoleUpdateRequest, UserPublic

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[UserPublic])
async def list_users(
    campus_id: str | None = Query(default=None),
    current_user: User = Depends(require_roles("campus_admin", "platform_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[UserPublic]:
    stmt = select(User)
    if current_user.role == "campus_admin":
        if not current_user.campus_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Campus administrator has no assigned campus")
        if campus_id and campus_id != current_user.campus_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access another campus")
        stmt = stmt.where(User.campus_id == current_user.campus_id)
    elif campus_id:
        stmt = stmt.where(User.campus_id == campus_id)

    res = await db.execute(stmt.order_by(User.created_at.desc()))
    return [UserPublic.model_validate(u) for u in res.scalars().all()]


@router.patch("/users/{user_id}/role", response_model=UserPublic)
async def update_user_role(
    user_id: UUID,
    payload: RoleUpdateRequest,
    current_user: User = Depends(require_roles("platform_admin")),
    db: AsyncSession = Depends(get_db),
) -> UserPublic:
    res = await db.execute(select(User).where(User.id == user_id))
    target = res.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    old_role = target.role
    target.role = payload.role
    if payload.campus_id is not None:
        target.campus_id = payload.campus_id

    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="user_role_updated",
            entity_type="user",
            entity_id=target.id,
            details={"old_role": old_role, "new_role": payload.role, "campus_id": target.campus_id},
        )
    )
    await db.commit()
    await db.refresh(target)
    return UserPublic.model_validate(target)
