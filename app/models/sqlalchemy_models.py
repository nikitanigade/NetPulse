"""SQLAlchemy ORM models for NetPulse."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String, Index
from sqlalchemy.orm import declarative_base, Mapped, mapped_column
from typing import Optional

Base = declarative_base()


class DeviceNode(Base):
    """Device node model for network monitoring."""
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    device_type: Mapped[str] = mapped_column(String(50), nullable=False)  # router, switch, server
    ip_address: Mapped[str] = mapped_column(String(45), nullable=False)  # IPv4/IPv6
    status: Mapped[str] = mapped_column(String(20), default="online", nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("ix_device_id", "device_id", unique=True),
        Index("ix_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<DeviceNode(id={self.id}, device_id={self.device_id}, status={self.status})>"


class AlertEvent(Base):
    """Alert event model for device status changes."""
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)  # INFO, WARNING, CRITICAL
    message: Mapped[str] = mapped_column(String(1024), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("ix_device_id", "device_id"),
        Index("ix_timestamp", "timestamp"),
        Index("ix_device_timestamp", "device_id", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<AlertEvent(id={self.id}, device_id={self.device_id}, severity={self.severity}, message={self.message})>"
