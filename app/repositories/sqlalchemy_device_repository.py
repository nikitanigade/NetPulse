"""Async SQLAlchemy repository implementation for devices."""

from typing import Any

from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.sqlalchemy_models import DeviceNode, AlertEvent
from app.services.device_service import DeviceAlreadyExistsError


class SQLAlchemyDeviceRepository:
    """Async SQLAlchemy repository for device management with transaction support."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add_device(self, device: dict[str, Any]) -> dict[str, Any]:
        """
        CREATE + FLUSH: Assigns primary key inside active transaction.
        
        Example:
            async with db.begin():
                node = DeviceNode(hostname='core-rtr-01', ip_address='10.10.1.1')
                db.add(node)
                await db.flush()   # node.id is now populated without committing yet
                db.add(AlertEvent(device_id=node.id, severity='INFO', message='Onboarded'))
        """
        # Check if device already exists
        existing = await self.get_device(device.get("device_id"))
        if existing is not None:
            raise DeviceAlreadyExistsError(device.get("device_id"))

        async with self.db.begin():
            node = DeviceNode(
                device_id=device["device_id"],
                name=device["name"],
                device_type=device["device_type"],
                ip_address=device["ip_address"],
                status=device.get("status", "online"),
                location=device.get("location"),
            )
            self.db.add(node)
            await self.db.flush()  # node.id is now populated without committing yet
            
            # Optional: Create onboarding alert
            alert = AlertEvent(
                device_id=node.device_id,
                severity="INFO",
                message=f"Device {node.device_id} onboarded",
            )
            self.db.add(alert)
            await self.db.flush()

        return self._node_to_dict(node)

    async def get_device(self, device_id: str) -> dict[str, Any] | None:
        """
        READ ONE BY PRIMARY KEY OR FILTER.
        
        Example:
            node = await db.get(DeviceNode, node_id)
            node = (await db.execute(select(DeviceNode).where(DeviceNode.hostname == 'core-rtr-01'))).scalar_one_or_none()
        """
        stmt = select(DeviceNode).where(DeviceNode.device_id == device_id)
        result = await self.db.execute(stmt)
        node = result.scalar_one_or_none()
        return self._node_to_dict(node) if node else None

    async def list_devices(self) -> list[dict[str, Any]]:
        """
        READ MANY + EAGER LOAD RELATIONSHIPS.
        
        Example:
            stmt = (
                select(DeviceNode)
                .options(selectinload(DeviceNode.alerts))
                .where(DeviceNode.status == 'ACTIVE')
                .order_by(DeviceNode.id.desc())
                .offset(0).limit(50)
            )
            nodes = (await db.execute(stmt)).scalars().all()
        """
        stmt = (
            select(DeviceNode)
            .order_by(DeviceNode.id.desc())
            .offset(0).limit(500)
        )
        result = await self.db.execute(stmt)
        nodes = result.scalars().all()
        return [self._node_to_dict(node) for node in nodes]

    async def update_status(self, device_id: str, status: str) -> dict[str, Any] | None:
        """
        ATOMIC UPDATE & DELETE.
        
        Example:
            await db.execute(update(DeviceNode).where(DeviceNode.id == node_id).values(status='MAINTENANCE'))
            await db.execute(delete(DeviceNode).where(DeviceNode.id == node_id))
            await db.commit()
        """
        async with self.db.begin():
            # First, verify device exists
            node = await self.get_device(device_id)
            if node is None:
                return None

            # Update status atomically
            stmt = (
                update(DeviceNode)
                .where(DeviceNode.device_id == device_id)
                .values(status=status)
                .returning(DeviceNode)
            )
            result = await self.db.execute(stmt)
            updated_node = result.scalar_one()
            await self.db.flush()

        return self._node_to_dict(updated_node)

    async def save_alert(self, alert: dict[str, Any]) -> dict[str, Any]:
        """Save an alert event."""
        async with self.db.begin():
            event = AlertEvent(
                device_id=alert["device_id"],
                severity=alert.get("severity", "INFO"),
                message=alert["message"],
                timestamp=alert.get("timestamp"),
            )
            self.db.add(event)
            await self.db.flush()

        return self._alert_to_dict(event)

    async def list_alerts(self) -> list[dict[str, Any]]:
        """List all alerts ordered by timestamp (newest first)."""
        stmt = (
            select(AlertEvent)
            .order_by(AlertEvent.timestamp.desc())
            .limit(500)
        )
        result = await self.db.execute(stmt)
        events = result.scalars().all()
        return [self._alert_to_dict(event) for event in events]

    async def delete_device(self, device_id: str) -> bool:
        """Delete a device and its associated alerts."""
        async with self.db.begin():
            # Delete alerts first
            await self.db.execute(
                delete(AlertEvent).where(AlertEvent.device_id == device_id)
            )
            
            # Delete device
            stmt = delete(DeviceNode).where(DeviceNode.device_id == device_id)
            result = await self.db.execute(stmt)
            await self.db.flush()

        return result.rowcount > 0

    @staticmethod
    def _node_to_dict(node: DeviceNode | None) -> dict[str, Any] | None:
        """Convert DeviceNode ORM object to dictionary."""
        if node is None:
            return None
        return {
            "id": node.id,
            "device_id": node.device_id,
            "name": node.name,
            "device_type": node.device_type,
            "ip_address": node.ip_address,
            "status": node.status,
            "location": node.location,
            "created_at": node.created_at,
            "updated_at": node.updated_at,
        }

    @staticmethod
    def _alert_to_dict(alert: AlertEvent | None) -> dict[str, Any] | None:
        """Convert AlertEvent ORM object to dictionary."""
        if alert is None:
            return None
        return {
            "id": alert.id,
            "device_id": alert.device_id,
            "severity": alert.severity,
            "message": alert.message,
            "timestamp": alert.timestamp,
            "created_at": alert.created_at,
        }
