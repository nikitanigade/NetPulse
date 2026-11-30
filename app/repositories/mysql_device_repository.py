from copy import deepcopy
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Alert, Device
from app.services.device_service import DeviceAlreadyExistsError


class MySqlDeviceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _device_dict(device: Device) -> dict[str, Any]:
        return deepcopy(
            {
                "device_id": device.device_id,
                "name": device.name,
                "device_type": device.device_type,
                "ip_address": device.ip_address,
                "status": device.status,
                "location": device.location,
            }
        )

    @staticmethod
    def _alert_dict(alert: Alert) -> dict[str, Any]:
        return deepcopy(
            {
                "device_id": alert.device_id,
                "message": alert.message,
                "timestamp": alert.timestamp,
            }
        )

    def add_device(self, device: dict[str, Any]) -> dict[str, Any]:
        stored = Device(
            device_id=device["device_id"],
            name=device["name"],
            device_type=device["device_type"],
            ip_address=device["ip_address"],
            status=device.get("status", "online"),
            location=device.get("location"),
        )
        self.session.add(stored)
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise DeviceAlreadyExistsError(device["device_id"]) from exc
        self.session.refresh(stored)
        return self._device_dict(stored)

    def list_devices(self) -> list[dict[str, Any]]:
        devices = self.session.query(Device).all()
        return [self._device_dict(device) for device in devices]

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        device = self.session.query(Device).filter(Device.device_id == device_id).first()
        return self._device_dict(device) if device is not None else None

    def update_status(self, device_id: str, status: str) -> dict[str, Any] | None:
        device = self.session.query(Device).filter(Device.device_id == device_id).first()
        if device is None:
            return None
        device.status = status
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise
        self.session.refresh(device)
        return self._device_dict(device)

    def save_alert(self, alert: dict[str, Any]) -> dict[str, Any]:
        stored = Alert(
            device_id=alert["device_id"],
            message=alert["message"],
            timestamp=alert["timestamp"],
        )
        self.session.add(stored)
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise
        self.session.refresh(stored)
        return self._alert_dict(stored)

    def list_alerts(self) -> list[dict[str, Any]]:
        alerts = self.session.query(Alert).order_by(Alert.timestamp.asc(), Alert.id.asc()).all()
        return [self._alert_dict(alert) for alert in alerts]
