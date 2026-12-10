import json
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.schemas.intelligence import IntelligencePublicResponse
from app.services.description.analyzer import DescriptionAnalysisError, analyze_item_description
from app.services.embeddings.generator import EmbeddingGenerationError, generate_text_embedding
from app.services.vision.analyzer import VisionAnalysisError, analyze_item_image


class _FakeModels:
    def __init__(self, text_response: str | None = None, embedding_values: list[float] | None = None):
        self._text = text_response
        self._emb = embedding_values

    def generate_content(self, **kwargs):
        return SimpleNamespace(text=self._text)

    def embed_content(self, **kwargs):
        return SimpleNamespace(embeddings=[SimpleNamespace(values=self._emb)])


class _FakeClient:
    def __init__(self, text_response: str | None = None, embedding_values: list[float] | None = None):
        self.models = _FakeModels(text_response=text_response, embedding_values=embedding_values)


def test_vision_analysis_valid_and_invalid_inputs() -> None:
    fake_json = json.dumps(
        {
            "category": "bags_backpacks",
            "item_type": "Backpack",
            "main_colors": ["black"],
            "visible_materials": ["nylon"],
            "distinctive_features": ["two front pockets"],
            "shape_appearance": "rectangular",
            "visible_text_or_logos": [],
            "uncertainty_notes": [],
        }
    )
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    res = analyze_item_image(png_bytes, client=_FakeClient(text_response=fake_json))  # type: ignore[arg-type]
    assert res.item_type == "Backpack"
    assert res.main_colors == ["black"]

    with pytest.raises(VisionAnalysisError):
        analyze_item_image(b"not-an-image", client=_FakeClient(text_response=fake_json))  # type: ignore[arg-type]

    with pytest.raises(VisionAnalysisError):
        analyze_item_image(png_bytes, client=_FakeClient(text_response="{bad-json"))  # type: ignore[arg-type]


def test_description_analysis_valid_and_empty() -> None:
    fake_json = json.dumps(
        {
            "category": "bags_backpacks",
            "item_type": "School backpack",
            "main_colors": ["black"],
            "materials": [],
            "distinctive_characteristics": ["two front pockets", "blue keychain"],
            "synonyms": ["rucksack"],
            "key_phrases": ["black school bag"],
            "uncertain_attributes": [],
        }
    )
    res = analyze_item_description(
        title="Black Backpack",
        description="Black school bag with two front pockets and a blue keychain.",
        category_hint="bags_backpacks",
        color_hint="black",
        client=_FakeClient(text_response=fake_json),  # type: ignore[arg-type]
    )
    assert "blue keychain" in res.distinctive_characteristics

    with pytest.raises(DescriptionAnalysisError):
        analyze_item_description(
            title="Black Backpack",
            description="   ",
            category_hint="bags_backpacks",
            color_hint="black",
            client=_FakeClient(text_response=fake_json),  # type: ignore[arg-type]
        )


def test_embedding_generation_dimensions_and_validation() -> None:
    vec = [0.01] * 768
    res = generate_text_embedding("Black backpack", client=_FakeClient(embedding_values=vec))  # type: ignore[arg-type]
    assert res.dimensions == 768
    assert len(res.vector) == 768

    with pytest.raises(EmbeddingGenerationError):
        generate_text_embedding("Black backpack", client=_FakeClient(embedding_values=[0.1] * 10))  # type: ignore[arg-type]

    with pytest.raises(EmbeddingGenerationError):
        generate_text_embedding("   ", client=_FakeClient(embedding_values=vec))  # type: ignore[arg-type]


def test_intelligence_endpoint_requires_auth_and_hides_vectors() -> None:
    client = TestClient(app)
    res = client.post(f"/api/v1/intelligence/lost/{uuid4()}/analyze")
    assert res.status_code == 401

    public_fields = set(IntelligencePublicResponse.model_fields.keys())
    assert "text_embedding" not in public_fields
    assert "image_embedding" not in public_fields
