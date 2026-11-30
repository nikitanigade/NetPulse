from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database

from app.config import ALERTS_COLLECTION, DEVICES_COLLECTION


def device_document(device: dict[str, Any]) -> dict[str, Any]:
    document = deepcopy(device)
    document.setdefault("status", "online")
    document.setdefault("location", None)
    document.setdefault("created_at", datetime.now(timezone.utc))
    document.setdefault("updated_at", datetime.now(timezone.utc))
    return document


def alert_document(device_id: str, message: str, timestamp: datetime) -> dict[str, Any]:
    return {
        "device_id": device_id,
        "message": message,
        "timestamp": timestamp,
    }


def serialize_document(document: dict[str, Any] | None) -> dict[str, Any] | None:
    if document is None:
        return None
    result = deepcopy(document)
    result.pop("_id", None)
    result.setdefault("location", None)
    return result


def serialize_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [serialized for document in documents if (serialized := serialize_document(document)) is not None]


def ensure_indexes(db: Database) -> None:
    devices = db[DEVICES_COLLECTION]
    alerts = db[ALERTS_COLLECTION]

    devices.create_index("device_id", unique=True, name="device_id_1")
    alerts.create_index("device_id", name="alerts_device_id_1")
    alerts.create_index("timestamp", name="alerts_timestamp_1")
