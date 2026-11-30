from copy import deepcopy
from typing import Any

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config import ALERTS_COLLECTION, DEVICES_COLLECTION
from app.db.collections import (
    alert_document,
    device_document,
    serialize_document,
    serialize_documents,
)
from app.services.device_service import DeviceAlreadyExistsError


class MongoDeviceRepository:
    def __init__(self, db: Database) -> None:
        self.devices = db[DEVICES_COLLECTION]
        self.alerts = db[ALERTS_COLLECTION]

    def add_device(self, device: dict[str, Any]) -> dict[str, Any]:
        document = device_document(device)
        try:
            self.devices.insert_one(document)
        except DuplicateKeyError as exc:
            raise DeviceAlreadyExistsError(document["device_id"]) from exc
        return serialize_document(document)

    def list_devices(self) -> list[dict[str, Any]]:
        return serialize_documents(list(self.devices.find({})))

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        document = self.devices.find_one({"device_id": device_id})
        return serialize_document(document)

    def update_status(self, device_id: str, status: str) -> dict[str, Any] | None:
        document = self.devices.find_one_and_update(
            {"device_id": device_id},
            {"$set": {"status": status}},
            return_document=True,
        )
        return serialize_document(document)

    def save_alert(self, alert: dict[str, Any]) -> dict[str, Any]:
        document = alert_document(
            alert["device_id"],
            alert["message"],
            alert["timestamp"],
        )
        self.alerts.insert_one(document)
        return deepcopy(serialize_document(document))

    def list_alerts(self) -> list[dict[str, Any]]:
        documents = list(self.alerts.find({}).sort("timestamp", 1))
        return serialize_documents(documents)
