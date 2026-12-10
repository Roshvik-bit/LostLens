from fastapi import APIRouter

from app.core.config import get_settings
from app.core.database import check_database_health
from app.schemas.health import DependencyStatus, HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
    )


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_check() -> ReadinessResponse:
    settings = get_settings()
    db_ok, db_status = await check_database_health()

    gemini_configured = bool(settings.gemini_api_key)
    storage_configured = bool(settings.supabase_url and settings.supabase_service_role_key)

    overall = "ready" if db_ok else "degraded"
    return ReadinessResponse(
        status=overall,
        database=DependencyStatus(configured=True, status=db_status),
        gemini_api=DependencyStatus(
            configured=gemini_configured,
            status="configured" if gemini_configured else "not_configured",
        ),
        supabase_storage=DependencyStatus(
            configured=storage_configured,
            status="configured" if storage_configured else "not_configured",
        ),
    )
