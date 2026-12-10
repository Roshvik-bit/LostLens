import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import auth_rate_limiter
from app.core.security import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    create_access_token,
    decode_access_token,
    generate_csrf_token,
    hash_password,
    verify_password,
)
from app.models.entities import AuditLog, User, UserSession
from app.schemas.auth import (
    AuthMessageResponse,
    LoginRequest,
    PasswordResetRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserPublic,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    is_prod = settings.app_env == "production"
    max_age = settings.access_token_expire_minutes * 60
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=generate_csrf_token(),
        httponly=False,
        samesite="lax",
        secure=is_prod,
        max_age=max_age,
        path="/",
    )


@router.post("/register", response_model=AuthMessageResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(auth_rate_limiter)])
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthMessageResponse:
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role="student",
        campus_id=payload.campus_id,
        status="active",
        email_verified=False,
    )
    db.add(user)
    await db.flush()

    jti = uuid.uuid4().hex
    token, expires_at = create_access_token(user_id=user.id, role=user.role, jti=jti)
    db.add(UserSession(user_id=user.id, token_jti=jti, expires_at=expires_at))
    db.add(
        AuditLog(
            actor_id=user.id,
            action="user_registered",
            entity_type="user",
            entity_id=user.id,
            details={"campus_id": user.campus_id},
        )
    )
    await db.commit()
    await db.refresh(user)

    _set_session_cookie(response, token)
    return AuthMessageResponse(message="Registration successful", user=UserPublic.model_validate(user))


@router.post("/login", response_model=AuthMessageResponse, dependencies=[Depends(auth_rate_limiter)])
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthMessageResponse:
    res = await db.execute(select(User).where(User.email == payload.email))
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if user.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is not active")

    jti = uuid.uuid4().hex
    token, expires_at = create_access_token(user_id=user.id, role=user.role, jti=jti)
    db.add(UserSession(user_id=user.id, token_jti=jti, expires_at=expires_at))
    await db.commit()

    _set_session_cookie(response, token)
    return AuthMessageResponse(message="Login successful", user=UserPublic.model_validate(user))


@router.post("/logout", response_model=AuthMessageResponse)
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthMessageResponse:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        payload = decode_access_token(token)
        if payload and "jti" in payload:
            await db.execute(
                update(UserSession).where(UserSession.token_jti == payload["jti"]).values(revoked=True)
            )
            await db.commit()

    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="lax")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", samesite="lax")
    return AuthMessageResponse(message="Logged out")


@router.get("/me", response_model=UserPublic)
async def get_me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.model_validate(current_user)


@router.patch("/profile", response_model=UserPublic)
async def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserPublic:
    current_user.full_name = payload.full_name
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="profile_updated",
            entity_type="user",
            entity_id=current_user.id,
        )
    )
    await db.commit()
    await db.refresh(current_user)
    return UserPublic.model_validate(current_user)


@router.post("/password-reset-request", response_model=AuthMessageResponse, dependencies=[Depends(auth_rate_limiter)])
async def request_password_reset(payload: PasswordResetRequest) -> AuthMessageResponse:
    """Account recovery boundary. Never reveals whether an email exists."""
    return AuthMessageResponse(
        message="If an account matches this email, recovery instructions will be sent once an email provider is configured."
    )
