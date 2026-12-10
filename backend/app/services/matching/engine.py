from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import FoundReport, ItemCharacteristic, LostReport, MatchCandidate, Notification
from app.services.matching.candidate_retrieval import retrieve_candidates
from app.services.matching.explanations import build_match_explanation
from app.services.matching.scoring import (
    MatchScoreResult,
    compute_dynamic_match_score,
    score_brand_conflict,
    score_category,
    score_color,
    score_features,
    score_item_type,
    score_location,
    score_temporal,
    score_text_similarity_with_mode,
)
from app.services.notifications import create_notification

MIN_PERSIST_SCORE = 0.35
_ACTIVE_MATCH_STATUSES = {"pending", "potential_match", "strong_candidate", "notified"}


def _extract_features(report: LostReport | FoundReport, char: ItemCharacteristic | None) -> list[str]:
    feats: list[str] = []
    if report.brand:
        feats.append(report.brand)
    if char:
        if isinstance(char.visible_features, list):
            feats.extend(str(x) for x in char.visible_features)
        if isinstance(char.vision_attributes, dict):
            for key in ("distinctive_features", "visible_materials"):
                vals = char.vision_attributes.get(key) or []
                feats.extend(str(x) for x in vals)
            shape = char.vision_attributes.get("shape_appearance")
            if shape:
                feats.append(str(shape))
        if isinstance(char.description_attributes, dict):
            for key in ("distinctive_characteristics", "materials"):
                vals = char.description_attributes.get(key) or []
                feats.extend(str(x) for x in vals)
    return feats


def _extract_item_type(report: LostReport | FoundReport, char: ItemCharacteristic | None) -> str:
    if char and isinstance(char.description_attributes, dict) and char.description_attributes.get("item_type"):
        return str(char.description_attributes["item_type"])
    if char and isinstance(char.vision_attributes, dict) and char.vision_attributes.get("item_type"):
        return str(char.vision_attributes["item_type"])
    return report.title


def _extract_colors(report: LostReport | FoundReport, char: ItemCharacteristic | None) -> list[str]:
    colors = [report.color] if report.color else []
    if char and isinstance(char.ai_colors, list):
        colors.extend(str(c) for c in char.ai_colors)
    return colors


def score_report_pair(
    *,
    lost: LostReport,
    lost_char: ItemCharacteristic | None,
    found: FoundReport,
    found_char: ItemCharacteristic | None,
) -> MatchScoreResult:
    """Compute multi-signal dynamic score for a (lost, found) report pair."""
    text_sim, text_mode = score_text_similarity_with_mode(
        emb_a=list(lost_char.text_embedding) if lost_char and lost_char.text_embedding is not None else None,
        emb_b=list(found_char.text_embedding) if found_char and found_char.text_embedding is not None else None,
        text_a=f"{lost.title} {lost.description}",
        text_b=f"{found.title} {found.description}",
    )
    signals: dict[str, float | None] = {
        "text_similarity": text_sim,
        "category_score": score_category(lost.category, found.category),
        "item_type_score": score_item_type(_extract_item_type(lost, lost_char), _extract_item_type(found, found_char)),
        "color_score": score_color(_extract_colors(lost, lost_char), _extract_colors(found, found_char)),
        "feature_score": score_features(_extract_features(lost, lost_char), _extract_features(found, found_char)),
        "temporal_score": score_temporal(lost.last_seen_at, found.found_at),
        "location_score": score_location(
            lat_a=lost.last_seen_lat,
            lng_a=lost.last_seen_lng,
            loc_a=lost.last_seen_location,
            lat_b=found.found_lat,
            lng_b=found.found_lng,
            loc_b=found.found_location,
        ),
    }
    return compute_dynamic_match_score(
        signals,
        text_similarity_mode=text_mode,
        brand_conflict=score_brand_conflict(lost.brand, found.brand),
    )


async def dismiss_stale_matches_for_report(
    db: AsyncSession,
    *,
    report_type: str,
    report_id: UUID,
) -> None:
    """Dismiss non-locked match candidates when a report is closed, recovered, or resolved."""
    col = MatchCandidate.lost_report_id if report_type == "lost" else MatchCandidate.found_report_id
    await db.execute(
        update(MatchCandidate)
        .where(col == report_id, MatchCandidate.status.in_(tuple(_ACTIVE_MATCH_STATUSES)))
        .values(status="dismissed")
    )
    await db.commit()


async def run_matching_for_report(
    db: AsyncSession,
    *,
    report_type: str,
    report_id: UUID,
    min_score: float = MIN_PERSIST_SCORE,
    notify: bool = True,
) -> list[MatchCandidate]:
    """Retrieve candidates, score pairs, idempotently upsert MatchCandidate records, and emit safe notifications."""
    source, src_char, candidates = await retrieve_candidates(
        db,
        report_type=report_type,
        report_id=report_id,
    )
    if not source:
        return []
    if not candidates:
        return []

    persisted: list[MatchCandidate] = []
    newly_notifiable: list[tuple[MatchCandidate, LostReport]] = []
    for cand, cand_char in candidates:
        lost = source if report_type == "lost" else cand
        lost_char = src_char if report_type == "lost" else cand_char
        found = cand if report_type == "lost" else source
        found_char = cand_char if report_type == "lost" else src_char

        result = score_report_pair(
            lost=lost,  # type: ignore[arg-type]
            lost_char=lost_char,
            found=found,  # type: ignore[arg-type]
            found_char=found_char,
        )
        existing_res = await db.execute(
            select(MatchCandidate).where(
                MatchCandidate.lost_report_id == lost.id,
                MatchCandidate.found_report_id == found.id,
            )
        )
        match = existing_res.scalar_one_or_none()
        if result.overall_score < min_score:
            if match and match.status in _ACTIVE_MATCH_STATUSES:
                match.status = "dismissed"
            continue

        explanation = build_match_explanation(
            result,
            category=found.category,
            color=found.color,
        )
        if match:
            prev_tier = match.confidence_tier
            match.text_similarity = result.signals["text_similarity"] or 0.0
            match.category_score = result.signals["category_score"] or 0.0
            match.item_type_score = result.signals["item_type_score"] or 0.0
            match.color_score = result.signals["color_score"] or 0.0
            match.feature_score = result.signals["feature_score"] or 0.0
            match.temporal_score = result.signals["temporal_score"] or 0.0
            match.location_score = result.signals["location_score"] or 0.0
            match.overall_rank_score = result.overall_score
            match.confidence_tier = result.confidence_tier
            match.contributing_signals = result.contributing_signals
            match.explanation = explanation
            if match.status not in {"dismissed", "resolved", "under_review", "verified"}:
                match.status = result.confidence_tier if result.confidence_tier in {"strong_candidate", "potential_match"} else "potential_match"
                if notify and result.confidence_tier == "strong_candidate" and prev_tier != "strong_candidate":
                    newly_notifiable.append((match, lost))  # type: ignore[arg-type]
        else:
            initial_status = (
                result.confidence_tier
                if result.confidence_tier in {"strong_candidate", "potential_match"}
                else "potential_match"
            )
            match = MatchCandidate(
                lost_report_id=lost.id,
                found_report_id=found.id,
                image_similarity=0.0,
                text_similarity=result.signals["text_similarity"] or 0.0,
                category_score=result.signals["category_score"] or 0.0,
                item_type_score=result.signals["item_type_score"] or 0.0,
                color_score=result.signals["color_score"] or 0.0,
                feature_score=result.signals["feature_score"] or 0.0,
                temporal_score=result.signals["temporal_score"] or 0.0,
                location_score=result.signals["location_score"] or 0.0,
                overall_rank_score=result.overall_score,
                confidence_tier=result.confidence_tier,
                contributing_signals=result.contributing_signals,
                explanation=explanation,
                status=initial_status,
            )
            db.add(match)
            if notify and result.confidence_tier in {"strong_candidate", "potential_match"}:
                newly_notifiable.append((match, lost))  # type: ignore[arg-type]
        persisted.append(match)

    await db.flush()
    for match, lost in newly_notifiable:
        already = (
            await db.execute(
                select(Notification).where(
                    Notification.user_id == lost.user_id,
                    Notification.type == "potential_match_found",
                    Notification.related_entity_id == match.id,
                )
            )
        ).scalar_one_or_none()
        if not already:
            create_notification(
                db,
                user_id=lost.user_id,
                event_type="potential_match_found",
                title=f"Potential match found for {lost.title}",
                body="A found report matches visible characteristics of your lost item. Review the candidate and submit ownership verification details to claim.",
                related_entity_type="match_candidate",
                related_entity_id=match.id,
            )

    await db.commit()
    for m in persisted:
        await db.refresh(m)
    persisted.sort(key=lambda m: m.overall_rank_score, reverse=True)
    return persisted
