from datetime import timedelta

import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def repository():
    return InMemoryDeviceRepository()


@pytest.fixture
def service(repository):
    return DeviceService(repository)


def make_device(status="online"):
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
        status=status,
    )


def test_registration_and_lookup(service):
    device = service.register(make_device())
    assert device.device_id == "RTR-101"
    assert device.status == "online"
    assert service.get("RTR-101") == device
    assert service.list_devices() == [device]


def test_duplicate_registration(service):
    service.register(make_device())
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


@pytest.mark.parametrize("operation", ["get", "update"])
def test_missing_device(service, operation):
    with pytest.raises(DeviceNotFoundError):
        if operation == "get":
            service.get("missing")
        else:
            service.update_status("missing", "offline")
    assert service.list_alerts() == []


def test_initial_offline_registration_has_no_alert(service):
    service.register(make_device("offline"))
    assert service.list_alerts() == []


def test_offline_transition_and_repeated_update(service):
    service.register(make_device())
    assert service.update_status("RTR-101", "offline").status == "offline"
    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"
    assert "offline" in alerts[0].message
    assert alerts[0].timestamp.utcoffset() == timedelta(0)

    service.update_status("RTR-101", "offline")
    assert service.list_alerts() == alerts

    service.update_status("RTR-101", "online")
    assert service.list_alerts() == alerts
    service.update_status("RTR-101", "offline")
    assert len(service.list_alerts()) == 2


def test_repository_returns_copies(service, repository):
    registered = service.register(make_device())
    registered.name = "changed"
    listed = repository.list_devices()
    listed[0].name = "also changed"
    fetched = repository.get_device("RTR-101")
    fetched.name = "changed again"
    assert service.get("RTR-101").name == "Branch Router"

    updated = service.update_status("RTR-101", "offline")
    updated.status = "online"
    assert service.get("RTR-101").status == "offline"
    alert = service.list_alerts()[0]
    alert.message = "changed"
    assert "offline" in service.list_alerts()[0].message
