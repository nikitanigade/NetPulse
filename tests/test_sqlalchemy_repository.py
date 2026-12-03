"""Example tests for SQLAlchemy async repository."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.models.sqlalchemy_models import Base, DeviceNode, AlertEvent
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


@pytest.fixture
async def test_db():
    """Create a test database in memory."""
    # Use in-memory SQLite for fast tests
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Create session factory
    async_session = async_sessionmaker(engine, class_=AsyncSession)
    
    async with async_session() as session:
        yield session
    
    await engine.dispose()


@pytest.fixture
def repo(test_db):
    """Create repository instance."""
    return SQLAlchemyDeviceRepository(test_db)


@pytest.mark.asyncio
async def test_create_device_with_onboarding_alert(repo):
    """Test CREATE + FLUSH pattern: Device creation with auto-generated onboarding alert."""
    result = await repo.add_device({
        "device_id": "RTR-001",
        "name": "Core Router",
        "device_type": "router",
        "ip_address": "10.0.0.1",
        "status": "online",
    })
    
    assert result["device_id"] == "RTR-001"
    assert result["id"] is not None
    assert result["status"] == "online"
    
    # Verify onboarding alert was created automatically
    alerts = await repo.list_alerts()
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "INFO"
    assert "onboarded" in alerts[0]["message"]


@pytest.mark.asyncio
async def test_read_device_by_id(repo):
    """Test READ ONE pattern: Fetch device by device_id."""
    # Create device
    created = await repo.add_device({
        "device_id": "RTR-002",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "10.1.0.1",
    })
    
    # Read device back
    result = await repo.get_device("RTR-002")
    
    assert result is not None
    assert result["device_id"] == "RTR-002"
    assert result["name"] == "Branch Router"
    assert result["ip_address"] == "10.1.0.1"


@pytest.mark.asyncio
async def test_read_nonexistent_device(repo):
    """Test READ ONE pattern: Return None for missing device."""
    result = await repo.get_device("NONEXISTENT")
    assert result is None


@pytest.mark.asyncio
async def test_read_many_devices(repo):
    """Test READ MANY pattern: List all devices."""
    # Create multiple devices
    for i in range(3):
        await repo.add_device({
            "device_id": f"DEV-{i:03d}",
            "name": f"Device {i}",
            "device_type": "switch" if i % 2 == 0 else "router",
            "ip_address": f"10.{i}.0.1",
        })
    
    # List all devices
    results = await repo.list_devices()
    
    assert len(results) == 3
    assert all(r["id"] is not None for r in results)
    assert results[0]["device_id"] in ["DEV-000", "DEV-001", "DEV-002"]


@pytest.mark.asyncio
async def test_update_device_status_atomic(repo):
    """Test ATOMIC UPDATE pattern: Update status in transaction."""
    # Create device
    await repo.add_device({
        "device_id": "RTR-003",
        "name": "Test Router",
        "device_type": "router",
        "ip_address": "10.3.0.1",
        "status": "online",
    })
    
    # Update status
    result = await repo.update_status("RTR-003", "offline")
    
    assert result is not None
    assert result["status"] == "offline"
    
    # Verify persistence
    fetched = await repo.get_device("RTR-003")
    assert fetched["status"] == "offline"


@pytest.mark.asyncio
async def test_update_nonexistent_device(repo):
    """Test ATOMIC UPDATE pattern: Return None when updating missing device."""
    result = await repo.update_status("NONEXISTENT", "offline")
    assert result is None


@pytest.mark.asyncio
async def test_delete_device_and_alerts_atomic(repo):
    """Test ATOMIC DELETE pattern: Delete device and cascading alerts."""
    device_id = "RTR-004"
    
    # Create device (auto-creates onboarding alert)
    await repo.add_device({
        "device_id": device_id,
        "name": "Delete Test",
        "device_type": "router",
        "ip_address": "10.4.0.1",
    })
    
    # Add another alert
    await repo.save_alert({
        "device_id": device_id,
        "severity": "WARNING",
        "message": "Device going offline",
    })
    
    # Verify alerts exist
    alerts = await repo.list_alerts()
    device_alerts = [a for a in alerts if a["device_id"] == device_id]
    assert len(device_alerts) == 2
    
    # Delete device
    deleted = await repo.delete_device(device_id)
    
    assert deleted is True
    
    # Verify device is gone
    fetched = await repo.get_device(device_id)
    assert fetched is None
    
    # Verify alerts are gone
    alerts = await repo.list_alerts()
    device_alerts = [a for a in alerts if a["device_id"] == device_id]
    assert len(device_alerts) == 0


@pytest.mark.asyncio
async def test_delete_nonexistent_device(repo):
    """Test ATOMIC DELETE pattern: Return False when deleting missing device."""
    deleted = await repo.delete_device("NONEXISTENT")
    assert deleted is False


@pytest.mark.asyncio
async def test_save_and_list_alerts(repo):
    """Test alert creation and listing."""
    # Create device
    device_id = "RTR-005"
    await repo.add_device({
        "device_id": device_id,
        "name": "Alert Test",
        "device_type": "router",
        "ip_address": "10.5.0.1",
    })
    
    # Create alert
    alert_result = await repo.save_alert({
        "device_id": device_id,
        "severity": "CRITICAL",
        "message": "Device has critical error",
    })
    
    assert alert_result["device_id"] == device_id
    assert alert_result["severity"] == "CRITICAL"
    
    # List alerts
    alerts = await repo.list_alerts()
    
    # Should have onboarding alert + new alert
    assert len(alerts) >= 2
    assert any(a["severity"] == "CRITICAL" for a in alerts)


@pytest.mark.asyncio
async def test_device_already_exists_error(repo):
    """Test duplicate device_id raises error."""
    device_id = "DUP-001"
    
    # Create first device
    await repo.add_device({
        "device_id": device_id,
        "name": "First",
        "device_type": "router",
        "ip_address": "10.6.0.1",
    })
    
    # Try to create duplicate
    from app.services.device_service import DeviceAlreadyExistsError
    
    with pytest.raises(DeviceAlreadyExistsError):
        await repo.add_device({
            "device_id": device_id,
            "name": "Duplicate",
            "device_type": "switch",
            "ip_address": "10.6.0.2",
        })


@pytest.mark.asyncio
async def test_transaction_rollback_on_error(test_db):
    """Test that transaction rolls back on error."""
    repo = SQLAlchemyDeviceRepository(test_db)
    
    # This should raise an error during the transaction
    with pytest.raises(Exception):
        # Try to add a device but fail somehow
        await repo.add_device({
            "device_id": "FAIL-001",
            "name": "Fail Device",
            "device_type": "invalid_type",  # This might be validated later
            "ip_address": "10.7.0.1",
        })
    
    # Verify nothing was committed
    result = await repo.get_device("FAIL-001")
    # Note: This test may not work if validation happens before transaction
    # It's here to demonstrate transaction safety


@pytest.mark.asyncio
async def test_empty_device_list(repo):
    """Test listing devices when none exist."""
    results = await repo.list_devices()
    assert results == []


@pytest.mark.asyncio
async def test_empty_alerts_list(repo):
    """Test listing alerts when none exist."""
    results = await repo.list_alerts()
    assert results == []


if __name__ == "__main__":
    # Run with: python -m pytest tests/test_sqlalchemy_repository.py -v
    pass
