from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import FoundReport, ItemCharacteristic, ItemImage, LostReport
from app.services.description.analyzer import DescriptionAnalysisError, analyze_item_description
from app.services.embeddings.generator import EmbeddingGenerationError, generate_text_embedding
from app.services.storage import StorageError, get_storage_provider
from app.services.vision.analyzer import VisionAnalysisError, analyze_item_image


async def run_report_intelligence(
    db: AsyncSession,
    *,
    report_type: str,
    report_id: UUID,
    force: bool = False,
) -> ItemCharacteristic | None:
    """Run vision, description, and embedding intelligence with persisted status."""
    if report_type == "lost":
        res = await db.execute(select(LostReport).where(LostReport.id == report_id))
        report = res.scalar_one_or_none()
    else:
        res = await db.execute(select(FoundReport).where(FoundReport.id == report_id))
        report = res.scalar_one_or_none()

    if not report:
        return None

    char_res = await db.execute(
        select(ItemCharacteristic).where(
            ItemCharacteristic.report_type == report_type,
            ItemCharacteristic.report_id == report_id,
        )
    )
    char = char_res.scalar_one_or_none()
    if char and char.analysis_status == "processing":
        return char
    if char and char.analysis_status == "completed" and not force:
        return char

    if not char:
        char = ItemCharacteristic(report_type=report_type, report_id=report_id, analysis_status="processing")
        db.add(char)
    else:
        char.analysis_status = "processing"
        char.error_message = None
    await db.commit()

    errors: list[str] = []

    # 1. Vision analysis (optional if no image)
    img_res = await db.execute(
        select(ItemImage)
        .where(ItemImage.report_type == report_type, ItemImage.report_id == report_id)
        .order_by(ItemImage.is_primary.desc(), ItemImage.created_at.asc())
    )
    primary_img = img_res.scalars().first()
    if primary_img:
        try:
            img_bytes = get_storage_provider().read(primary_img.storage_path)
            vision = analyze_item_image(img_bytes)
            char.vision_attributes = vision.model_dump()
            char.ai_category = vision.category
            char.ai_colors = vision.main_colors
            char.visible_features = vision.distinctive_features
        except (FileNotFoundError, StorageError, VisionAnalysisError) as exc:
            errors.append(str(exc))

    # 2. Description analysis
    try:
        desc_res = analyze_item_description(
            title=report.title,
            description=report.description,
            category_hint=report.category,
            color_hint=report.color,
        )
        char.description_attributes = desc_res.model_dump()
        char.semantic_summary = f"{desc_res.item_type}: {', '.join(desc_res.key_phrases)}"
    except DescriptionAnalysisError as exc:
        errors.append(str(exc))

    # 3. Text embedding (preserve existing valid embedding on transient failure)
    try:
        emb = generate_text_embedding(f"{report.title}. {report.description}")
        char.text_embedding = emb.vector
        char.model_metadata = {
            "embedding_model": emb.model_name,
            "embedding_modality": emb.modality,
            "embedding_dimensions": emb.dimensions,
        }
    except EmbeddingGenerationError as exc:
        errors.append(str(exc))

    char.last_analyzed_at = datetime.now(timezone.utc)
    if errors and not char.description_attributes and not char.vision_attributes:
        char.analysis_status = "failed"
        char.error_message = "; ".join(errors)
    else:
        char.analysis_status = "completed"
        char.error_message = "; ".join(errors) if errors else None

    await db.commit()
    await db.refresh(char)
    return char
