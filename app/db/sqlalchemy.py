"""SQLAlchemy async configuration and session factory."""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.config import SQLALCHEMY_DATABASE_URL


engine = create_async_engine(
    SQLALCHEMY_DATABASE_URL,
    echo=False,
    poolclass=NullPool,  # For SQLite async compatibility
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_async_db() -> AsyncSession:
    """Dependency for async database session."""
    async with async_session_factory() as session:
        yield session


async def close_async_db() -> None:
    """Close async database engine."""
    await engine.dispose()
