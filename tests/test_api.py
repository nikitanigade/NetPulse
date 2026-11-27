import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def device():
    return {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }


def test_endpoints_and_transition(client, device):
    assert client.get("/health").json() == {"status": "ok"}
    response = client.post("/devices", json=device)
    assert response.status_code == 201
    assert response.json() == device
    assert client.post("/devices", json=device).status_code == 409
    assert client.get("/devices").json() == [device]
    assert client.get("/devices/RTR-101").json() == device

    for _ in range(2):
        response = client.patch("/devices/RTR-101/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == "RTR-101"
    assert "offline" in alerts[0]["message"]


def test_missing_device(client):
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ip_address", "not-an-ip"),
        ("ip_address", "2001:db8::1"),
        ("device_type", "firewall"),
        ("status", "unknown"),
    ],
)
def test_invalid_device(client, device, field, value):
    device[field] = value
    assert client.post("/devices", json=device).status_code == 422


def test_default_and_invalid_status(client, device):
    del device["status"]
    assert client.post("/devices", json=device).json()["status"] == "online"
    assert client.patch("/devices/RTR-101/status", json={"status": "unknown"}).status_code == 422


def test_openapi_contract(client):
    schema = client.get("/openapi.json").json()
    operations = {
        (method.upper(), path)
        for path, methods in schema["paths"].items()
        for method in methods
    }
    assert operations == {
        ("POST", "/devices"),
        ("GET", "/devices"),
        ("GET", "/devices/{device_id}"),
        ("PATCH", "/devices/{device_id}/status"),
        ("GET", "/alerts"),
        ("GET", "/health"),
    }
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]
    assert schema["components"]["schemas"]["DeviceCreate"]["examples"]
    assert schema["components"]["schemas"]["StatusUpdate"]["examples"]
    assert client.get("/docs").status_code == 200


def test_new_app_starts_with_empty_storage(device):
    with TestClient(create_app()) as first:
        assert first.post("/devices", json=device).status_code == 201
    with TestClient(create_app()) as second:
        assert second.get("/devices").json() == []
        assert second.get("/alerts").json() == []
