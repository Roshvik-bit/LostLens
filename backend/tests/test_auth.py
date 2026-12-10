from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.entities import AuditLog, User, UserSession


class _FakeResult:
    def __init__(self, items):
        self._items = items

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._items))


class InMemoryAuthDB:
    """Deterministic in-memory session for testing auth/RBAC routes without live Postgres."""

    def __init__(self) -> None:
        self.users: list[User] = []
        self.sessions: list[UserSession] = []
        self.audits: list[AuditLog] = []

    def add(self, obj) -> None:
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
            obj.updated_at = now
        if isinstance(obj, User):
            self.users.append(obj)
        elif isinstance(obj, UserSession):
            self.sessions.append(obj)
        elif isinstance(obj, AuditLog):
            self.audits.append(obj)

    async def flush(self) -> None:
        pass

    async def commit(self) -> None:
        pass

    async def refresh(self, obj) -> None:
        pass

    async def execute(self, stmt):
        sql_str = str(stmt)
        params = stmt.compile().params

        if "UPDATE user_sessions" in sql_str:
            jti = next(iter(params.values()))
            for s in self.sessions:
                if s.token_jti == jti:
                    s.revoked = True
            return _FakeResult([])

        if "FROM user_sessions" in sql_str:
            vals = list(params.values())
            jti = next((v for v in vals if isinstance(v, str)), None)
            uid = next((v for v in vals if hasattr(v, "hex")), None)
            now = datetime.now(timezone.utc)
            matches = [
                s
                for s in self.sessions
                if s.token_jti == jti and s.user_id == uid and not s.revoked and s.expires_at > now
            ]
            return _FakeResult(matches)

        if "FROM users" in sql_str:
            if "WHERE users.email" in sql_str:
                email = params.get("email_1")
                return _FakeResult([u for u in self.users if u.email == email])
            if "WHERE users.id" in sql_str:
                uid = next((v for v in params.values() if hasattr(v, "hex")), None)
                return _FakeResult([u for u in self.users if u.id == uid])
            if "WHERE users.campus_id" in sql_str:
                cid = params.get("campus_id_1")
                return _FakeResult([u for u in self.users if u.campus_id == cid])
            return _FakeResult(list(self.users))

        return _FakeResult([])


def _make_client(db: InMemoryAuthDB) -> TestClient:
    async def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    return TestClient(app)


def test_register_login_profile_and_logout_flow() -> None:
    db = InMemoryAuthDB()
    client = _make_client(db)
    try:
        # 1. Register
        res = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Alex Rivera",
                "email": "Alex@Campus.EDU",
                "password": "StrongPassword123",
                "campus_id": "north-campus",
            },
        )
        assert res.status_code == 201
        body = res.json()
        assert body["user"]["email"] == "alex@campus.edu"
        assert body["user"]["role"] == "student"
        assert "password_hash" not in body["user"]

        # 2. Duplicate registration rejected
        dup = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Alex Rivera",
                "email": "alex@campus.edu",
                "password": "StrongPassword123",
            },
        )
        assert dup.status_code == 409

        # 3. Authenticated /me works
        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == "alex@campus.edu"

        # 4. Update profile display name without CSRF fails (403), with CSRF succeeds (200)
        no_csrf = client.patch("/api/v1/auth/profile", json={"full_name": "Alex R."})
        assert no_csrf.status_code == 403

        csrf_token = res.cookies.get("lostlens_csrf")
        assert csrf_token
        upd = client.patch(
            "/api/v1/auth/profile",
            json={"full_name": "Alex R."},
            headers={"X-CSRF-Token": csrf_token},
        )
        assert upd.status_code == 200
        assert upd.json()["full_name"] == "Alex R."

        # 5. Logout revokes session
        out = client.post("/api/v1/auth/logout")
        assert out.status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 401

        # 6. Invalid login
        bad = client.post(
            "/api/v1/auth/login",
            json={"email": "alex@campus.edu", "password": "WrongPassword"},
        )
        assert bad.status_code == 401

        # 7. Valid login
        ok = client.post(
            "/api/v1/auth/login",
            json={"email": "alex@campus.edu", "password": "StrongPassword123"},
        )
        assert ok.status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_cannot_self_assign_role_or_access_admin() -> None:
    db = InMemoryAuthDB()
    client = _make_client(db)
    try:
        # Extra field 'role' is forbidden by ConfigDict(extra="forbid")
        bad_reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Sneaky User",
                "email": "sneaky@campus.edu",
                "password": "StrongPassword123",
                "role": "platform_admin",
            },
        )
        assert bad_reg.status_code == 422

        # Register normal student
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Student One",
                "email": "student@campus.edu",
                "password": "StrongPassword123",
            },
        )
        assert client.get("/api/v1/admin/users").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_campus_admin_scope_and_expired_token_rejection() -> None:
    db = InMemoryAuthDB()
    campus_admin = User(
        id=uuid4(),
        email="cadmin@north.edu",
        password_hash=hash_password("AdminPass123"),
        full_name="Campus Admin",
        role="campus_admin",
        campus_id="north",
        status="active",
        email_verified=True,
    )
    other_student = User(
        id=uuid4(),
        email="s@south.edu",
        password_hash=hash_password("StudentPass123"),
        full_name="South Student",
        role="student",
        campus_id="south",
        status="active",
        email_verified=False,
    )
    db.add(campus_admin)
    db.add(other_student)

    jti = uuid4().hex
    token, exp = create_access_token(user_id=campus_admin.id, role="campus_admin", jti=jti)
    db.add(UserSession(user_id=campus_admin.id, token_jti=jti, expires_at=exp))

    client = _make_client(db)
    try:
        # Campus admin cannot query another campus
        res_other = client.get(
            "/api/v1/admin/users?campus_id=south",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res_other.status_code == 403

        # Expired token is rejected
        expired_token, _ = create_access_token(
            user_id=campus_admin.id,
            role="campus_admin",
            jti=jti,
            expires_delta=timedelta(minutes=-5),
        )
        res_exp = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert res_exp.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_disabled_account_and_invalid_jwt_rejected() -> None:
    db = InMemoryAuthDB()
    suspended_user = User(
        id=uuid4(),
        email="suspended@campus.edu",
        password_hash=hash_password("Pass12345"),
        full_name="Suspended User",
        role="student",
        campus_id="north",
        status="suspended",
        email_verified=True,
    )
    db.add(suspended_user)
    jti = uuid4().hex
    token, exp = create_access_token(user_id=suspended_user.id, role="student", jti=jti)
    db.add(UserSession(user_id=suspended_user.id, token_jti=jti, expires_at=exp))

    client = _make_client(db)
    try:
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
        assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer malformed.jwt.token"}).status_code == 401
    finally:
        app.dependency_overrides.clear()
