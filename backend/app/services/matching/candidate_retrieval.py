from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import FoundReport, ItemCharacteristic, LostReport

ELIGIBLE_LOST_STATUSES = ("open", "matched")
ELIGIBLE_FOUND_STATUSES = ("available", "open", "matched")


def _is_postgres_session(db: AsyncSession) -> bool:
    try:
        bind = db.get_bind()
        return getattr(getattr(bind, "dialect", None), "name", None) == "postgresql"
    except Exception:
        return False


async def retrieve_candidates(
    db: AsyncSession,
    *,
    report_type: str,
    report_id: UUID,
    limit: int = 50,
    date_window_days: int = 45,
) -> tuple[LostReport | FoundReport | None, ItemCharacteristic | None, list[tuple[LostReport | FoundReport, ItemCharacteristic | None]]]:
    """Retrieve eligible opposite-type candidates, prioritizing pgvector semantic neighbors when available."""
    if report_type == "lost":
        src_res = await db.execute(select(LostReport).where(LostReport.id == report_id))
        source = src_res.scalar_one_or_none()
        if not source:
            return None, None, []
        src_char = (
            await db.execute(
                select(ItemCharacteristic).where(
                    ItemCharacteristic.report_type == "lost",
                    ItemCharacteristic.report_id == report_id,
                )
            )
        ).scalar_one_or_none()
        opp_model = FoundReport
        opp_type = "found"
        opp_statuses = ELIGIBLE_FOUND_STATUSES
        opp_time_col = FoundReport.found_at
        anchor_time = source.last_seen_at
    else:
        src_res = await db.execute(select(FoundReport).where(FoundReport.id == report_id))
        source = src_res.scalar_one_or_none()
        if not source:
            return None, None, []
        src_char = (
            await db.execute(
                select(ItemCharacteristic).where(
                    ItemCharacteristic.report_type == "found",
                    ItemCharacteristic.report_id == report_id,
                )
            )
        ).scalar_one_or_none()
        opp_model = LostReport
        opp_type = "lost"
        opp_statuses = ELIGIBLE_LOST_STATUSES
        opp_time_col = LostReport.last_seen_at
        anchor_time = source.found_at

    min_date = anchor_time - timedelta(days=date_window_days)
    max_date = anchor_time + timedelta(days=date_window_days)

    cand_rows: list[LostReport | FoundReport] = []
    seen_ids: set[UUID] = set()

    # Use pgvector HNSW cosine distance ordering first when both Postgres and source text_embedding exist
    if (
        _is_postgres_session(db)
        and src_char is not None
        and src_char.text_embedding is not None
        and len(list(src_char.text_embedding)) > 0
    ):
        vec = list(src_char.text_embedding)
        vec_stmt = (
            select(opp_model)
            .join(
                ItemCharacteristic,
                (ItemCharacteristic.report_type == opp_type)
                & (ItemCharacteristic.report_id == opp_model.id),
            )
            .where(
                opp_model.status.in_(opp_statuses),
                opp_time_col >= min_date,
                opp_time_col <= max_date,
                ItemCharacteristic.text_embedding.is_not(None),
            )
        )
        if source.campus_id:
            vec_stmt = vec_stmt.where(opp_model.campus_id == source.campus_id)
        vec_stmt = vec_stmt.order_by(ItemCharacteristic.text_embedding.cosine_distance(vec)).limit(limit)
        for row in (await db.execute(vec_stmt)).scalars().all():
            if row.id not in seen_ids:
                seen_ids.add(row.id)
                cand_rows.append(row)

    remaining = limit - len(cand_rows)
    if remaining > 0:
        stmt = select(opp_model).where(
            opp_model.status.in_(opp_statuses),
            opp_time_col >= min_date,
            opp_time_col <= max_date,
        )
        if source.campus_id:
            stmt = stmt.where(opp_model.campus_id == source.campus_id)
        if seen_ids:
            stmt = stmt.where(opp_model.id.notin_(seen_ids))
        stmt = stmt.order_by(opp_model.created_at.desc()).limit(remaining)
        for row in (await db.execute(stmt)).scalars().all():
            if row.id not in seen_ids:
                seen_ids.add(row.id)
                cand_rows.append(row)

    if not cand_rows:
        return source, src_char, []

    cand_ids = [c.id for c in cand_rows]
    chars_res = await db.execute(
        select(ItemCharacteristic).where(
            ItemCharacteristic.report_type == opp_type,
            ItemCharacteristic.report_id.in_(cand_ids),
        )
    )
    char_map = {c.report_id: c for c in chars_res.scalars().all()}
    return source, src_char, [(c, char_map.get(c.id)) for c in cand_rows]
