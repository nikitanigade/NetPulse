import pytest
from pymongo.errors import ServerSelectionTimeoutError

from app.db.collections import ensure_indexes
from app.db.mongo import get_db
from app.repositories.mongo_device_repository import MongoDeviceRepository
from app.services.device_service import DeviceService, DeviceAlreadyExistsError


@pytest.fixture
def mongo_repository():
    db = get_db()
    try:
        db.command("ping")
    except ServerSelectionTimeoutError:
        pytest.skip("MongoDB is not available")
    ensure_indexes(db)

    test_db = get_db().client[f"{db.name}_test"]
    test_db.devices.drop()
    test_db.alerts.drop()
    ensure_indexes(test_db)

    repository = MongoDeviceRepository(test_db)
    yield repository

    test_db.devices.drop()
    test_db.alerts.drop()


def test_mongo_service_transitions_and_duplicate(mongo_repository):
    service = DeviceService(mongo_repository)
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }

    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)

    service.update_status("RTR-101", "offline")
    service.update_status("RTR-101", "offline")

    assert len(mongo_repository.list_alerts()) == 1
