from google import genai
from google.genai import types

from app.core.config import get_settings
from app.schemas.intelligence import EmbeddingResult

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768


class EmbeddingGenerationError(Exception):
    """Raised when embedding generation fails."""


def generate_text_embedding(text: str, client: genai.Client | None = None) -> EmbeddingResult:
    """Generate a 768-dim text embedding using gemini-embedding-001."""
    cleaned = text.strip()
    if not cleaned:
        raise EmbeddingGenerationError("Cannot embed empty text")

    settings = get_settings()
    if client is None:
        if not settings.gemini_api_key:
            raise EmbeddingGenerationError("GEMINI_API_KEY is not configured")
        client = genai.Client(api_key=settings.gemini_api_key)

    try:
        response = client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=cleaned,
            config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIMENSIONS),
        )
    except Exception as exc:
        raise EmbeddingGenerationError(f"Embedding provider error: {type(exc).__name__}") from exc

    embeddings = getattr(response, "embeddings", None)
    if not embeddings or not getattr(embeddings[0], "values", None):
        raise EmbeddingGenerationError("Empty embedding response")

    vector = list(embeddings[0].values)
    if len(vector) != EMBEDDING_DIMENSIONS:
        raise EmbeddingGenerationError(
            f"Unexpected embedding dimension {len(vector)}; expected {EMBEDDING_DIMENSIONS}"
        )

    return EmbeddingResult(
        vector=vector,
        model_name=EMBEDDING_MODEL,
        modality="text",
        dimensions=EMBEDDING_DIMENSIONS,
    )
