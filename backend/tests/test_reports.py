from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.core.categories import FOUND_ALLOWED_TRANSITIONS, ITEM_CATEGORIES, LOST_ALLOWED_TRANSITIONS
from app.main import app
from app.schemas.reports import LostReportCreate
from app.services.storage import LocalStorageProvider, detect_image_mime


def test_unauthenticated_report_creation_rejected() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/v1/reports/lost",
        json={
            "title": "Black Backpack",
            "description": "Left in library",
            "category": "bags_backpacks",
            "color": "black",
            "last_seen_location": "Main Library",
            "last_seen_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert res.status_code == 401


def test_invalid_category_rejected() -> None:
    with pytest.raises(ValidationError):
        LostReportCreate(
            title="Black Backpack",
            description="Left in library",
            category="invalid_category",  # type: ignore[arg-type]
            color="black",
            last_seen_location="Main Library",
            last_seen_at=datetime.now(timezone.utc),
        )


def test_categories_endpoint() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/reports/categories")
    assert res.status_code == 200
    assert res.json() == list(ITEM_CATEGORIES)


def test_magic_byte_image_validation_and_local_storage() -> None:
    assert detect_image_mime(b"\xff\xd8\xff\xe0" + b"0" * 20) == "image/jpeg"
    assert detect_image_mime(b"\x89PNG\r\n\x1a\n" + b"0" * 20) == "image/png"
    assert detect_image_mime(b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 20) == "image/webp"
    assert detect_image_mime(b"#!/bin/sh\nrm -rf /") is None

    with TemporaryDirectory() as tmp:
        storage = LocalStorageProvider(base_dir=Path(tmp))
        key = storage.save(b"\x89PNG\r\n\x1a\n" + b"12345", "image/png")
        assert "/" not in key
        assert key.endswith(".png")
        assert storage.read(key).startswith(b"\x89PNG")
        storage.delete(key)


def test_status_transition_rules() -> None:
    assert "resolved" in LOST_ALLOWED_TRANSITIONS["open"]
    assert "closed" in LOST_ALLOWED_TRANSITIONS["open"]
    assert LOST_ALLOWED_TRANSITIONS["closed"] == set()
    assert "handed_over" in FOUND_ALLOWED_TRANSITIONS["available"]
    assert FOUND_ALLOWED_TRANSITIONS["closed"] == set()
