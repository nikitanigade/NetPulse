"""Database initialization utilities for SQLAlchemy async models."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.sqlalchemy import engine
from app.models.sqlalchemy_models import Base


async def create_tables() -> None:
    """Create all tables in the database."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_tables() -> None:
    """Drop all tables from the database (use with caution)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
