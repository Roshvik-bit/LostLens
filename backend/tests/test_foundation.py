from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import Base
from app.main import app
from app.models import AuditLog, Claim, FoundReport, LostReport, VerificationQuestion
from app.schemas.reports import FoundReportPublic, LostReportPublic


def test_health_endpoint() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "LostLens API"


def test_readiness_endpoint() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/ready")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] in {"ready", "degraded"}
    assert "database" in body
    assert "gemini_api" in body
    assert "supabase_storage" in body


def test_settings_defaults() -> None:
    settings = Settings()
    assert settings.api_v1_prefix == "/api/v1"
    assert "http://localhost:5173" in settings.cors_origin_list


def test_public_private_schema_separation() -> None:
    now = datetime.now(timezone.utc)
    lost = LostReportPublic(
        id=uuid4(),
        title="Black Backpack",
        category="bag",
        color="black",
        brand="North Face",
        description="Left near library",
        last_seen_location="Main Library",
        last_seen_at=now,
        status="open",
        created_at=now,
    )
    assert "private_identifying_details" not in lost.model_dump()

    found = FoundReportPublic(
        id=uuid4(),
        title="Black Backpack",
        category="bag",
        color="black",
        brand=None,
        description="Found on 2nd floor",
        found_location="Main Library",
        found_at=now,
        status="open",
        created_at=now,
    )
    assert "private_holding_details" not in found.model_dump()


def test_database_models_and_audit_log_present() -> None:
    tables = set(Base.metadata.tables.keys())
    expected = {
        "users",
        "lost_reports",
        "found_reports",
        "item_images",
        "item_characteristics",
        "match_candidates",
        "claims",
        "verification_questions",
        "verification_responses",
        "notifications",
        "recovery_records",
        "agent_executions",
        "audit_logs",
    }
    assert expected.issubset(tables)
    assert "claim_id" in VerificationQuestion.__table__.columns


def test_orm_to_public_schema_strips_private_clues() -> None:
    now = datetime.now(timezone.utc)
    lost_orm = LostReport(
        id=uuid4(),
        user_id=uuid4(),
        title="Black Backpack",
        category="bag",
        color="black",
        brand="North Face",
        description="Left near library",
        last_seen_location="Main Library",
        last_seen_at=now,
        private_identifying_details="SECRET_KEYCHAIN_INSIDE",
        status="open",
        created_at=now,
    )
    public_lost = LostReportPublic.model_validate(lost_orm).model_dump()
    assert "private_identifying_details" not in public_lost
    assert "SECRET_KEYCHAIN_INSIDE" not in str(public_lost)

    found_orm = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Black Backpack",
        category="bag",
        color="black",
        brand=None,
        description="Found on 2nd floor",
        found_location="Main Library",
        found_at=now,
        private_holding_details="HELD_AT_DESK_B",
        status="open",
        created_at=now,
    )
    public_found = FoundReportPublic.model_validate(found_orm).model_dump()
    assert "private_holding_details" not in public_found
    assert "HELD_AT_DESK_B" not in str(public_found)


def test_claim_verification_question_relationship_and_audit_log() -> None:
    fk_targets = {fk.target_fullname for fk in VerificationQuestion.__table__.foreign_keys}
    assert "claims.id" in fk_targets
    assert "match_candidates.id" in fk_targets
    assert "questions" in Claim.__mapper__.relationships
    assert {"actor_id", "action", "entity_type", "entity_id", "details", "created_at"}.issubset(
        set(AuditLog.__table__.columns.keys())
    )
