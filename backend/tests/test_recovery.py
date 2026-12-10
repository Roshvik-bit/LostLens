from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.database import get_db
from app.main import app
from app.models.entities import (
    AuditLog,
    Claim,
    FoundReport,
    HandoverConfirmation,
    LostReport,
    MatchCandidate,
    Notification,
    RecoveryArrangement,
    RecoveryCase,
    RecoveryEvent,
    RecoveryRecord,
    User,
)
from app.schemas.recovery import RECOVERY_ALLOWED_TRANSITIONS, RecoveryCasePublic


def test_recovery_unauthenticated_and_transitions() -> None:
    client = TestClient(app)
    assert client.post("/api/v1/recovery", json={"claim_id": str(uuid4())}).status_code == 401
    assert client.get("/api/v1/recovery").status_code == 401
    assert client.get("/api/v1/admin/recovery").status_code == 401

    assert RECOVERY_ALLOWED_TRANSITIONS["completed"] == set()
    assert RECOVERY_ALLOWED_TRANSITIONS["cancelled"] == set()
    assert "completed" in RECOVERY_ALLOWED_TRANSITIONS["handover_in_progress"]
    assert "private_identifying_details" not in RecoveryCasePublic.model_fields


class _FakeRes:
    def __init__(self, items):
        self._items = items

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._items))


class InMemoryRecoveryDB:
    def __init__(self, claim: Claim, lost: LostReport, found: FoundReport, match: MatchCandidate) -> None:
        self.claims = [claim]
        self.lost = [lost]
        self.found = [found]
        self.matches = [match]
        self.cases: list[RecoveryCase] = []
        self.arrangements: list[RecoveryArrangement] = []
        self.confirmations: list[HandoverConfirmation] = []
        self.events: list[RecoveryEvent] = []
        self.records: list[RecoveryRecord] = []
        self.audits: list[AuditLog] = []
        self.notifications: list[Notification] = []

    def add(self, obj) -> None:
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        for field in ("created_at", "updated_at", "confirmed_at", "handover_at"):
            if hasattr(obj, field) and getattr(obj, field, None) is None:
                setattr(obj, field, now)
        if isinstance(obj, RecoveryCase):
            self.cases.append(obj)
        elif isinstance(obj, RecoveryArrangement):
            self.arrangements.append(obj)
        elif isinstance(obj, HandoverConfirmation):
            self.confirmations.append(obj)
        elif isinstance(obj, RecoveryEvent):
            self.events.append(obj)
        elif isinstance(obj, RecoveryRecord):
            self.records.append(obj)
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
        params = stmt.compile().params
        if "FROM claims" in sql:
            return _FakeRes(self.claims)
        if "FROM lost_reports" in sql:
            return _FakeRes(self.lost)
        if "FROM found_reports" in sql:
            return _FakeRes(self.found)
        if "FROM match_candidates" in sql:
            return _FakeRes(self.matches)
        if "FROM recovery_cases" in sql:
            return _FakeRes(self.cases)
        if "FROM recovery_arrangements" in sql:
            return _FakeRes(self.arrangements)
        if "FROM handover_confirmations" in sql:
            if "confirmed_by" in sql:
                uid = next((v for v in params.values() if hasattr(v, "hex") and v in {c.confirmed_by for c in self.confirmations}), None)
                if "handover_confirmations.confirmed_by =" in sql:
                    uid_param = params.get("confirmed_by_1")
                    return _FakeRes([c for c in self.confirmations if c.confirmed_by == uid_param])
            return _FakeRes(self.confirmations)
        if "FROM recovery_events" in sql:
            return _FakeRes(self.events)
        if "FROM recovery_records" in sql:
            return _FakeRes(self.records)
        return _FakeRes([])


def test_full_recovery_lifecycle_and_security() -> None:
    now = datetime.now(timezone.utc)
    claimant = User(id=uuid4(), email="c@north.edu", password_hash="x", full_name="Claimant", role="student", campus_id="north")
    finder = User(id=uuid4(), email="f@north.edu", password_hash="x", full_name="Finder", role="student", campus_id="north")
    outsider = User(id=uuid4(), email="o@south.edu", password_hash="x", full_name="Outsider", role="student", campus_id="south")
    admin = User(id=uuid4(), email="a@north.edu", password_hash="x", full_name="Admin", role="campus_admin", campus_id="north")

    lost = LostReport(id=uuid4(), user_id=claimant.id, title="Black Backpack", category="bags_backpacks", color="black", description="Backpack", last_seen_location="Library", last_seen_at=now, campus_id="north", private_identifying_details="SECRET_CLUE", status="open", created_at=now)
    found = FoundReport(id=uuid4(), finder_id=finder.id, title="Black Backpack", category="bags_backpacks", color="black", description="Found backpack", found_location="Library", found_at=now, campus_id="north", private_holding_details="SECRET_DESK", status="available", created_at=now)
    match = MatchCandidate(id=uuid4(), lost_report_id=lost.id, found_report_id=found.id, overall_rank_score=0.88, confidence_tier="strong_candidate", explanation="Matched", status="verified", created_at=now)
    claim = Claim(id=uuid4(), match_id=match.id, lost_report_id=lost.id, found_report_id=found.id, claimant_id=claimant.id, campus_id="north", status="rejected", created_at=now)

    db = InMemoryRecoveryDB(claim, lost, found, match)
    active = {"user": claimant}

    async def _db_override():
        yield db

    async def _user_override():
        return active["user"]

    app.dependency_overrides[get_db] = _db_override
    app.dependency_overrides[get_current_user] = _user_override
    client = TestClient(app)

    try:
        # 1. Unapproved claim rejected
        assert client.post("/api/v1/recovery", json={"claim_id": str(claim.id)}).status_code == 400
        claim.status = "approved"

        # 2. Outsider rejected
        active["user"] = outsider
        assert client.post("/api/v1/recovery", json={"claim_id": str(claim.id)}).status_code == 403

        # 3. Claimant creates recovery case
        active["user"] = claimant
        res = client.post("/api/v1/recovery", json={"claim_id": str(claim.id)})
        assert res.status_code == 201
        case_id = res.json()["id"]
        assert res.json()["status"] == "initiated"

        # 4. Duplicate recovery case rejected
        assert client.post("/api/v1/recovery", json={"claim_id": str(claim.id)}).status_code == 409

        # 5. Propose arrangement
        prop = client.post(
            f"/api/v1/recovery/{case_id}/arrangements",
            json={"handover_point": "Main Library Desk", "scheduled_window": "Tomorrow 2 PM"},
        )
        assert prop.status_code == 201
        arr_id = prop.json()["arrangements"][0]["id"]
        assert prop.json()["status"] == "coordination_pending"

        # 6. Cannot accept own proposal
        assert (
            client.post(
                f"/api/v1/recovery/{case_id}/arrangements/{arr_id}/respond",
                json={"decision": "accepted"},
            ).status_code
            == 403
        )

        # 7. Finder accepts arrangement -> handover_scheduled
        active["user"] = finder
        acc = client.post(
            f"/api/v1/recovery/{case_id}/arrangements/{arr_id}/respond",
            json={"decision": "accepted", "response_note": "See you at the desk."},
        )
        assert acc.status_code == 200
        assert acc.json()["status"] == "handover_scheduled"

        # 8. Claimant confirms handover -> handover_in_progress, duplicate confirmation rejected
        active["user"] = claimant
        c1 = client.post(f"/api/v1/recovery/{case_id}/confirm-handover", json={"confirmation_note": "Received"})
        assert c1.status_code == 200
        assert c1.json()["status"] == "handover_in_progress"
        assert client.post(f"/api/v1/recovery/{case_id}/confirm-handover", json={}).status_code == 409

        # 9. Finder confirms handover -> completed, RecoveryRecord + report statuses updated
        active["user"] = finder
        c2 = client.post(f"/api/v1/recovery/{case_id}/confirm-handover", json={"confirmation_note": "Handed over"})
        assert c2.status_code == 200
        assert c2.json()["status"] == "completed"
        assert len(db.records) == 1
        assert lost.status == "recovered"
        assert found.status == "recovered"
        assert match.status == "resolved"
        assert "SECRET_CLUE" not in str(db.notifications)
        assert len(db.audits) >= 2

        # 10. Responding to an already-accepted arrangement or terminal completed case fails cleanly
        assert (
            client.post(
                f"/api/v1/recovery/{case_id}/arrangements/{arr_id}/respond",
                json={"decision": "declined"},
            ).status_code
            == 400
        )
    finally:
        app.dependency_overrides.clear()


def test_recovery_dispute_cancellation_and_admin_campus_scope() -> None:
    now = datetime.now(timezone.utc)
    claimant = User(id=uuid4(), email="c2@north.edu", password_hash="x", full_name="Claimant", role="student", campus_id="north")
    finder = User(id=uuid4(), email="f2@north.edu", password_hash="x", full_name="Finder", role="student", campus_id="north")
    admin_north = User(id=uuid4(), email="a2@north.edu", password_hash="x", full_name="Admin North", role="campus_admin", campus_id="north")
    admin_south = User(id=uuid4(), email="a2@south.edu", password_hash="x", full_name="Admin South", role="campus_admin", campus_id="south")

    lost = LostReport(id=uuid4(), user_id=claimant.id, title="Keys", category="keys", color="silver", description="Keys", last_seen_location="Quad", last_seen_at=now, campus_id="north", private_identifying_details="PRIVATE_TAG", status="open", created_at=now)
    found = FoundReport(id=uuid4(), finder_id=finder.id, title="Keys", category="keys", color="silver", description="Found keys", found_location="Quad", found_at=now, campus_id="north", private_holding_details="PRIVATE_DESK", status="available", created_at=now)
    match = MatchCandidate(id=uuid4(), lost_report_id=lost.id, found_report_id=found.id, overall_rank_score=0.90, confidence_tier="strong_candidate", explanation="Matched", status="verified", created_at=now)
    claim = Claim(id=uuid4(), match_id=match.id, lost_report_id=lost.id, found_report_id=found.id, claimant_id=claimant.id, campus_id="north", status="approved", created_at=now)

    db = InMemoryRecoveryDB(claim, lost, found, match)
    active = {"user": claimant}

    async def _db_override():
        yield db

    async def _user_override():
        return active["user"]

    app.dependency_overrides[get_db] = _db_override
    app.dependency_overrides[get_current_user] = _user_override
    client = TestClient(app)

    try:
        res = client.post("/api/v1/recovery", json={"claim_id": str(claim.id)})
        assert res.status_code == 201
        case_id = res.json()["id"]

        # Cancel without documented reason rejected
        assert client.patch(f"/api/v1/recovery/{case_id}/status", json={"status": "cancelled"}).status_code == 400

        # Claimant raises dispute
        disp = client.post(f"/api/v1/recovery/{case_id}/dispute", json={"reason": "Finder did not show at desk."})
        assert disp.status_code == 200
        assert disp.json()["status"] == "disputed"

        # Participant cannot resolve disputed case
        assert (
            client.patch(
                f"/api/v1/recovery/{case_id}/status",
                json={"status": "coordination_pending", "reason": "Try self-resolve"},
            ).status_code
            == 403
        )

        # Cross-campus admin cannot resolve north campus dispute
        active["user"] = admin_south
        assert (
            client.patch(
                f"/api/v1/recovery/{case_id}/status",
                json={"status": "coordination_pending", "reason": "Wrong campus"},
            ).status_code
            == 403
        )

        # North campus admin resolves dispute back to coordination_pending
        active["user"] = admin_north
        resolved = client.patch(
            f"/api/v1/recovery/{case_id}/status",
            json={"status": "coordination_pending", "reason": "Rescheduled via campus desk"},
        )
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "coordination_pending"
        assert "recovery_disputed" in {n.type for n in db.notifications}
    finally:
        app.dependency_overrides.clear()
