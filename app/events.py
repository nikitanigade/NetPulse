"""Domain event hooks for NetPulse."""

from datetime import datetime, timezone
from typing import Any


def create_offline_alert(repository: Any, device_id: str) -> None:
    alert = {
        "device_id": device_id,
        "message": f"Device {device_id} changed from online to offline",
        "timestamp": datetime.now(timezone.utc),
    }
    repository.save_alert(alert)
