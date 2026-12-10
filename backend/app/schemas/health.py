from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str


class DependencyStatus(BaseModel):
    configured: bool
    status: str


class ReadinessResponse(BaseModel):
    status: str
    database: DependencyStatus
    gemini_api: DependencyStatus
    supabase_storage: DependencyStatus
