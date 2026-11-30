"""Device repository implementations."""

from copy import deepcopy
from typing import Any


class InMemoryDeviceRepository:
    def __init__(self) -> None:
        self.devices: dict[str, dict[str, Any]] = {}
        self.alerts: list[dict[str, Any]] = []

    def add_device(self, device: dict[str, Any]) -> dict[str, Any]:
        stored = deepcopy(device)
        self.devices[stored["device_id"]] = stored
        return deepcopy(stored)

    def list_devices(self) -> list[dict[str, Any]]:
        return deepcopy(list(self.devices.values()))

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        device = self.devices.get(device_id)
        return deepcopy(device) if device is not None else None

    def update_status(self, device_id: str, status: str) -> dict[str, Any] | None:
        device = self.devices.get(device_id)
        if device is None:
            return None
        device["status"] = status
        return deepcopy(device)

    def save_alert(self, alert: dict[str, Any]) -> dict[str, Any]:
        stored = deepcopy(alert)
        self.alerts.append(stored)
        return deepcopy(stored)

    def list_alerts(self) -> list[dict[str, Any]]:
        return deepcopy(self.alerts)
