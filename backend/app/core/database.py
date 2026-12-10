import os
from collections.abc import AsyncGenerator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all LostLens ORM models."""


settings = get_settings()
_connect_args: dict = {}
if "supabase.co" in settings.database_url or "supabase.com" in settings.database_url:
    _connect_args = {"ssl": "require", "statement_cache_size": 0, "timeout": 15}

if os.environ.get("VERCEL"):
    engine = create_async_engine(
        settings.database_url,
        echo=False,
        poolclass=NullPool,
        connect_args=_connect_args,
    )
else:
    engine = create_async_engine(
        settings.database_url,
        echo=False,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        connect_args=_connect_args,
    )
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session."""
    async with AsyncSessionLocal() as session:
        yield session


async def check_database_health() -> tuple[bool, str]:
    """Check whether PostgreSQL is reachable without exposing credentials."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True, "connected"
    except Exception as exc:
        return False, f"unavailable ({type(exc).__name__})"
