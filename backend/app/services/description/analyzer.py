import json
from google import genai
from google.genai import types
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.intelligence import DescriptionAnalysisResult

DESCRIPTION_MODEL = "gemini-3.5-flash-lite"


class DescriptionAnalysisError(Exception):
    """Raised when description analysis cannot be completed."""


def analyze_item_description(
    *,
    title: str,
    description: str,
    category_hint: str,
    color_hint: str,
    client: genai.Client | None = None,
) -> DescriptionAnalysisResult:
    """Extract structured semantic attributes from a user-provided item description."""
    if not description or not description.strip():
        raise DescriptionAnalysisError("Description cannot be empty")

    settings = get_settings()
    if client is None:
        if not settings.gemini_api_key:
            raise DescriptionAnalysisError("GEMINI_API_KEY is not configured")
        client = genai.Client(api_key=settings.gemini_api_key)

    prompt = (
        f"Extract structured non-sensitive item attributes from this report.\n"
        f"Title: {title.strip()}\n"
        f"User-selected category: {category_hint}\n"
        f"User-selected color: {color_hint}\n"
        f"Description: {description.strip()}\n"
        "Preserve uncertainty in uncertain_attributes. Never invent missing details."
    )

    try:
        response = client.models.generate_content(
            model=DESCRIPTION_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=DescriptionAnalysisResult,
                temperature=0.1,
            ),
        )
    except Exception as exc:
        raise DescriptionAnalysisError(f"Description provider error: {type(exc).__name__}") from exc

    raw_text = getattr(response, "text", None)
    if not raw_text:
        raise DescriptionAnalysisError("Empty response from description model")

    try:
        data = json.loads(raw_text)
        result = DescriptionAnalysisResult.model_validate(data)
        result.model_name = DESCRIPTION_MODEL
        return result
    except (json.JSONDecodeError, ValidationError) as exc:
        raise DescriptionAnalysisError("Malformed structured output from description model") from exc
