"""Device business rules."""

from typing import Any

from app.events import create_offline_alert


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: Any) -> None:
        self.repository = repository

    @staticmethod
    def _as_dict(value: Any) -> dict[str, Any]:
        if hasattr(value, "model_dump"):
            return value.model_dump()
        return dict(value)

    def register(self, device: Any) -> dict[str, Any]:
        data = self._as_dict(device)
        if self.repository.get_device(data["device_id"]):
            raise DeviceAlreadyExistsError(data["device_id"])
        return self.repository.add_device(data)

    def list(self) -> list[dict[str, Any]]:
        return self.repository.list_devices()

    def get(self, device_id: str) -> dict[str, Any]:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: Any) -> dict[str, Any]:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)

        new_status = status.status if hasattr(status, "status") else status
        if isinstance(new_status, dict):
            new_status = new_status["status"]

        previous_status = device["status"]
        if previous_status == "online" and new_status == "offline":
            updated = self.repository.update_status(device_id, new_status)
            create_offline_alert(self.repository, device_id)
            return updated

        updated = self.repository.update_status(device_id, new_status)
        return updated
