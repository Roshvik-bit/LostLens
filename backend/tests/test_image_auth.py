from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
import pytest

from app.api.v1.reports import _authorize_image_access
from app.models.entities import ItemImage, LostReport, User


class _FakeImgDB:
    def __init__(self, report: LostReport) -> None:
        self.report = report

    async def execute(self, stmt):
        return SimpleNamespace(scalar_one_or_none=lambda: self.report)


@pytest.mark.asyncio
async def test_image_authorization_matrix() -> None:
    now = datetime.now(timezone.utc)
    owner_id = uuid4()
    report = LostReport(
        id=uuid4(),
        user_id=owner_id,
        title="Black Backpack",
        category="bags_backpacks",
        color="black",
        description="Backpack",
        last_seen_location="Library",
        last_seen_at=now,
        campus_id="north",
        private_identifying_details="secret",
        status="open",
        created_at=now,
    )
    img = ItemImage(
        id=uuid4(),
        report_type="lost",
        report_id=report.id,
        storage_path="opaque-uuid.png",
        mime_type="image/png",
        is_primary=False,
        created_at=now,
    )
    db = _FakeImgDB(report)

    owner = User(id=owner_id, email="owner@north.edu", password_hash="x", full_name="Owner", role="student", campus_id="north")
    same_campus_other = User(id=uuid4(), email="peer@north.edu", password_hash="x", full_name="Peer", role="student", campus_id="north")
    other_campus_student = User(id=uuid4(), email="other@south.edu", password_hash="x", full_name="Other", role="student", campus_id="south")
    north_admin = User(id=uuid4(), email="admin@north.edu", password_hash="x", full_name="NAdmin", role="campus_admin", campus_id="north")
    south_admin = User(id=uuid4(), email="admin@south.edu", password_hash="x", full_name="SAdmin", role="campus_admin", campus_id="south")
    platform_admin = User(id=uuid4(), email="padmin@lostlens.edu", password_hash="x", full_name="PAdmin", role="platform_admin", campus_id=None)

    # 1. Owner allowed
    await _authorize_image_access(db, img, owner)  # type: ignore[arg-type]
    # 2. Same-campus campus_admin allowed
    await _authorize_image_access(db, img, north_admin)  # type: ignore[arg-type]
    # 3. Platform admin allowed
    await _authorize_image_access(db, img, platform_admin)  # type: ignore[arg-type]

    # 4. Same-campus non-owner student REJECTED (403)
    with pytest.raises(HTTPException) as exc_same:
        await _authorize_image_access(db, img, same_campus_other)  # type: ignore[arg-type]
    assert exc_same.value.status_code == 403

    # 5. Other-campus student REJECTED (403)
    with pytest.raises(HTTPException) as exc_other:
        await _authorize_image_access(db, img, other_campus_student)  # type: ignore[arg-type]
    assert exc_other.value.status_code == 403

    # 6. Other-campus campus_admin REJECTED (403)
    with pytest.raises(HTTPException) as exc_sadmin:
        await _authorize_image_access(db, img, south_admin)  # type: ignore[arg-type]
    assert exc_sadmin.value.status_code == 403
