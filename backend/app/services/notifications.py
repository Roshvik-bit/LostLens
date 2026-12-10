from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Notification


def create_notification(
    db: AsyncSession,
    *,
    user_id: UUID,
    event_type: str,
    title: str,
    body: str,
    related_entity_type: str | None = None,
    related_entity_id: UUID | None = None,
) -> Notification:
    """Persist a non-sensitive user notification."""
    notif = Notification(
        user_id=user_id,
        type=event_type,
        title=title[:255],
        body=body,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        is_read=False,
    )
    db.add(notif)
    return notif
