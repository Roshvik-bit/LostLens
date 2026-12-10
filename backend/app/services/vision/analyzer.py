import json
from google import genai
from google.genai import types
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.intelligence import VisionAnalysisResult
from app.services.storage import ALLOWED_IMAGE_TYPES, detect_image_mime

VISION_MODEL = "gemini-3.5-flash-lite"


class VisionAnalysisError(Exception):
    """Raised when vision analysis cannot be completed."""


def analyze_item_image(image_bytes: bytes, client: genai.Client | None = None) -> VisionAnalysisResult:
    """Analyze an item photograph using Gemini multimodal structured output."""
    mime = detect_image_mime(image_bytes)
    if not mime or mime not in ALLOWED_IMAGE_TYPES:
        raise VisionAnalysisError("Unsupported or invalid image format")

    settings = get_settings()
    if client is None:
        if not settings.gemini_api_key:
            raise VisionAnalysisError("GEMINI_API_KEY is not configured")
        client = genai.Client(api_key=settings.gemini_api_key)

    prompt = (
        "Analyze this lost-and-found item photograph. Extract only clearly visible, "
        "non-sensitive physical attributes (category, item_type, main_colors, "
        "visible_materials, distinctive_features, shape_appearance, visible_text_or_logos, "
        "and uncertainty_notes). Do NOT infer owner identity or hidden contents."
    )

    try:
        response = client.models.generate_content(
            model=VISION_MODEL,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VisionAnalysisResult,
                temperature=0.1,
            ),
        )
    except Exception as exc:
        raise VisionAnalysisError(f"Vision provider error: {type(exc).__name__}") from exc

    raw_text = getattr(response, "text", None)
    if not raw_text:
        raise VisionAnalysisError("Empty response from vision model")

    try:
        data = json.loads(raw_text)
        result = VisionAnalysisResult.model_validate(data)
        result.model_name = VISION_MODEL
        return result
    except (json.JSONDecodeError, ValidationError) as exc:
        raise VisionAnalysisError("Malformed structured output from vision model") from exc
