from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from app.api.deps import get_current_user
from app.api.v1.claims import _check_admin_campus
from app.core.database import get_db
from app.main import app
from app.models.entities import AuditLog, Claim, FoundReport, LostReport, MatchCandidate, Notification, User
from app.schemas.claims import CLAIM_ALLOWED_TRANSITIONS, ClaimPublic
from app.services.verification.engine import evaluate_ownership_evidence


def test_private_verification_engine_never_leaks_clues_or_auto_approves() -> None:
    res = evaluate_ownership_evidence(
        evidence_summary={
            "identifying_characteristics": "Contains a blue titanium bottle and red notebook inside",
            "distinguishing_marks": "Scratch on left strap",
        },
        private_lost_clues="Blue titanium bottle and red notebook",
        private_found_clues="Kept at North Security Desk with red notebook",
    )
    assert res["requires_human_review"] is True
    assert res["consistency"] in {"consistent", "partial"}
    assert "North Security Desk" not in str(res)

    missing_res = evaluate_ownership_evidence(
        evidence_summary={"identifying_characteristics": "Black backpack"},
        private_lost_clues="",
        private_found_clues="",
    )
    assert missing_res["missing_clues"] is True
    assert missing_res["requires_human_review"] is True


def test_claim_schema_isolation_and_transitions() -> None:
    assert "verification_result" not in ClaimPublic.model_fields
    assert "private_identifying_details" not in ClaimPublic.model_fields
    assert CLAIM_ALLOWED_TRANSITIONS["approved"] == set()
    assert CLAIM_ALLOWED_TRANSITIONS["rejected"] == set()
    assert CLAIM_ALLOWED_TRANSITIONS["withdrawn"] == set()
    assert "approved" in CLAIM_ALLOWED_TRANSITIONS["under_review"]


def test_admin_campus_isolation_and_unauthenticated_rejection() -> None:
    client = TestClient(app)
    assert client.post("/api/v1/claims", json={"match_id": str(uuid4()), "evidence": {"identifying_characteristics": "my bag"}}).status_code == 401
    assert client.get("/api/v1/admin/claims").status_code == 401
    assert client.get("/api/v1/notifications").status_code == 401

    claim = Claim(id=uuid4(), match_id=uuid4(), claimant_id=uuid4(), campus_id="north", status="submitted")
    student = User(id=uuid4(), email="s@north.edu", password_hash="x", full_name="S", role="student", campus_id="north")
    south_admin = User(id=uuid4(), email="a@south.edu", password_hash="x", full_name="SA", role="campus_admin", campus_id="south")
    north_admin = User(id=uuid4(), email="a@north.edu", password_hash="x", full_name="NA", role="campus_admin", campus_id="north")
    p_admin = User(id=uuid4(), email="p@lostlens.edu", password_hash="x", full_name="PA", role="platform_admin")

    with pytest.raises(HTTPException) as exc1:
        _check_admin_campus(student, claim)
    assert exc1.value.status_code == 403

    with pytest.raises(HTTPException) as exc2:
        _check_admin_campus(south_admin, claim)
    assert exc2.value.status_code == 403

    _check_admin_campus(north_admin, claim)
    _check_admin_campus(p_admin, claim)


class _FakeRes:
    def __init__(self, items):
        self._items = items

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._items))


class InMemoryClaimsDB:
    def __init__(self, match: MatchCandidate, lost: LostReport, found: FoundReport) -> None:
        self.matches = [match]
        self.lost = [lost]
        self.found = [found]
        self.claims: list[Claim] = []
        self.audits: list[AuditLog] = []
        self.notifications: list[Notification] = []

    def add(self, obj) -> None:
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
            obj.updated_at = now
        if isinstance(obj, Claim):
            self.claims.append(obj)
        elif isinstance(obj, AuditLog):
            self.audits.append(obj)
        elif isinstance(obj, Notification):
            self.notifications.append(obj)

    async def flush(self) -> None:
        pass

    async def commit(self) -> None:
        pass

    async def refresh(self, obj) -> None:
        pass

    async def execute(self, stmt):
        sql = str(stmt)
        if "FROM match_candidates" in sql:
            return _FakeRes(self.matches)
        if "FROM lost_reports" in sql:
            return _FakeRes(self.lost)
        if "FROM found_reports" in sql:
            return _FakeRes(self.found)
        if "FROM claims" in sql:
            if "NOT IN" in sql:
                return _FakeRes([c for c in self.claims if c.status not in {"rejected", "withdrawn"}])
            return _FakeRes(self.claims)
        if "FROM notifications" in sql:
            return _FakeRes(self.notifications)
        return _FakeRes([])


def test_full_claim_lifecycle_with_admin_review_and_privacy() -> None:
    now = datetime.now(timezone.utc)
    owner = User(id=uuid4(), email="owner@north.edu", password_hash="x", full_name="Owner", role="student", campus_id="north")
    admin = User(id=uuid4(), email="admin@north.edu", password_hash="x", full_name="Admin", role="campus_admin", campus_id="north")
    finder = User(id=uuid4(), email="finder@north.edu", password_hash="x", full_name="Finder", role="student", campus_id="north")

    lost = LostReport(
        id=uuid4(),
        user_id=owner.id,
        title="Black Backpack",
        category="bags_backpacks",
        color="black",
        description="Backpack",
        last_seen_location="Library",
        last_seen_at=now,
        campus_id="north",
        private_identifying_details="SECRET_KEYRING_777",
        status="open",
        created_at=now,
    )
    found = FoundReport(
        id=uuid4(),
        finder_id=finder.id,
        title="Black Backpack",
        category="bags_backpacks",
        color="black",
        description="Found backpack",
        found_location="Library",
        found_at=now,
        campus_id="north",
        private_holding_details="SECRET_LOCKER_B",
        status="available",
        created_at=now,
    )
    match = MatchCandidate(
        id=uuid4(),
        lost_report_id=lost.id,
        found_report_id=found.id,
        overall_rank_score=0.88,
        confidence_tier="strong_candidate",
        explanation="Matched backpack",
        status="strong_candidate",
        created_at=now,
    )

    db = InMemoryClaimsDB(match, lost, found)
    active_user = {"current": owner}

    async def _db_override():
        yield db

    async def _user_override():
        return active_user["current"]

    app.dependency_overrides[get_db] = _db_override
    app.dependency_overrides[get_current_user] = _user_override
    client = TestClient(app)

    try:
        # 1. Submit claim
        res = client.post(
            "/api/v1/claims",
            json={
                "match_id": str(match.id),
                "evidence": {
                    "identifying_characteristics": "Has a special keyring inside the small pocket",
                    "distinguishing_marks": "Scuff on bottom corner",
                },
            },
        )
        assert res.status_code == 201
        claim_data = res.json()
        assert claim_data["status"] == "submitted"
        assert "SECRET_KEYRING_777" not in res.text
        assert "SECRET_LOCKER_B" not in res.text
        assert "verification_result" not in claim_data

        # 2. Duplicate active claim rejected
        dup = client.post(
            "/api/v1/claims",
            json={
                "match_id": str(match.id),
                "evidence": {"identifying_characteristics": "Duplicate attempt"},
            },
        )
        assert dup.status_code == 409

        # 3. Admin requests additional info
        active_user["current"] = admin
        req_info = client.post(
            f"/api/v1/admin/claims/{claim_data['id']}/review",
            json={
                "decision": "additional_information_required",
                "review_notes": "Need keyring detail",
                "additional_info_request": "What number or text is on the keyring?",
            },
        )
        assert req_info.status_code == 200
        assert req_info.json()["status"] == "additional_information_required"
        assert req_info.json()["verification_result"]["requires_human_review"] is True

        # 4. Claimant submits additional info -> returns to under_review
        active_user["current"] = owner
        add_res = client.post(
            f"/api/v1/claims/{claim_data['id']}/additional-information",
            json={"response_text": "It says SECRET_KEYRING_777 on the metal tag"},
        )
        assert add_res.status_code == 200
        assert add_res.json()["status"] == "under_review"

        # 5. Admin approves claim -> match becomes verified & terminal withdrawal rejected
        active_user["current"] = admin
        app_res = client.post(
            f"/api/v1/admin/claims/{claim_data['id']}/review",
            json={"decision": "approved", "review_notes": "Verified ownership details match."},
        )
        assert app_res.status_code == 200
        assert app_res.json()["status"] == "approved"
        assert match.status == "verified"

        active_user["current"] = owner
        bad_withdraw = client.post(f"/api/v1/claims/{claim_data['id']}/withdraw")
        assert bad_withdraw.status_code == 400

        # 6. Verify notifications never leak private clues & audit logs created
        notifs = client.get("/api/v1/notifications").json()
        assert len(notifs) >= 3
        assert "SECRET_LOCKER_B" not in str(notifs)
        assert len(db.audits) >= 4
    finally:
        app.dependency_overrides.clear()
