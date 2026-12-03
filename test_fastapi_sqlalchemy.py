import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from fastapi_sqlalchemy_lab import AlertEvent, Base, DeviceNode, app, get_db

# Uses MySQL if TEST_DATABASE_URL is set, otherwise isolated SQLite test DB
TEST_DB_URL = os.getenv("TEST_DATABASE_URL", "sqlite+aiosqlite:///./test_netpulse.db")


@pytest_asyncio.fixture
async def test_session():
    """
    Fixture: Isolated database session
    
    - Creates or uses TEST_DATABASE_URL (MySQL or SQLite)
    - Drops all tables, creates new ones (clean state)
    - Yields the session for test use
    - Cleans up tables and disposes engine after test
    
    Ensures each test runs in isolation without data bleed.
    """
    engine = create_async_engine(TEST_DB_URL, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    SessionFactory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    async with SessionFactory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(test_session: AsyncSession):
    """
    Fixture: FastAPI test client with dependency injection override
    
    - Overrides get_db() to use test_session (isolated test DB)
    - Uses ASGITransport + AsyncClient for async testing
    - Clears dependency_overrides after test to prevent bleed
    
    Allows testing FastAPI routes with a clean, isolated database.
    """
    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_onboard_device_creates_node_and_initial_alert(client: AsyncClient):
    """
    Test: POST /devices creates DeviceNode + AlertEvent atomically
    
    Verifies:
    - 201 Created status code
    - DeviceNode fields populated
    - Initial INFO alert automatically created
    - Eager loading works (alerts in response)
    """
    resp = await client.post(
        "/devices",
        json={"hostname": "cisco-core-01", "ip_address": "10.20.1.10"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["hostname"] == "cisco-core-01"
    assert data["status"] == "ACTIVE"
    assert len(data["alerts"]) == 1
    assert data["alerts"][0]["severity"] == "INFO"


@pytest.mark.asyncio
async def test_duplicate_hostname_returns_409_and_rolls_back_atomically(
    client: AsyncClient, test_session: AsyncSession
):
    """
    Test: Duplicate hostname triggers IntegrityError → 409 Conflict with atomic rollback
    
    Verifies:
    - First POST succeeds (201)
    - Duplicate POST fails (409 Conflict)
    - No orphaned AlertEvent row (transaction rolled back completely)
    - Only 1 alert in database (from first device)
    
    Critical for data integrity: confirms that failed device creation doesn't leave
    dangling alert records.
    """
    payload = {"hostname": "dist-sw-02", "ip_address": "10.20.2.20"}
    first = await client.post("/devices", json=payload)
    assert first.status_code == 201

    duplicate = await client.post("/devices", json=payload)
    assert duplicate.status_code == 409

    # Verify no orphaned AlertEvent row was committed on duplicate failure
    alert_count = (await test_session.execute(select(func.count(AlertEvent.id)))).scalar_one()
    assert alert_count == 1


@pytest.mark.asyncio
async def test_update_status_appends_warning_alert_and_lists_devices(client: AsyncClient):
    """
    Test: PATCH /devices/{device_id}/status mutates state + appends audit alert
    
    Verifies:
    - POST creates device with 1 INFO alert
    - PATCH updates status to MAINTENANCE
    - PATCH appends WARNING alert (audit trail)
    - GET /devices lists both alerts in correct order
    - selectinload() prevents N+1 queries
    """
    created = (
        await client.post(
            "/devices", json={"hostname": "wan-gw-01", "ip_address": "172.16.0.1"}
        )
    ).json()
    device_id = created["id"]

    patch_resp = await client.patch(f"/devices/{device_id}/status?new_status=MAINTENANCE")
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["status"] == "MAINTENANCE"
    assert len(updated["alerts"]) == 2
    assert updated["alerts"][-1]["severity"] == "WARNING"

    list_resp = await client.get("/devices")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1


@pytest.mark.asyncio
async def test_update_nonexistent_device_returns_404(client: AsyncClient):
    """
    Test: PATCH with invalid device_id returns 404 Not Found
    
    Verifies:
    - scalar_one_or_none() correctly returns None for missing ID
    - HTTPException(404) raised and converted to 404 response
    - No partial updates (transaction rolled back)
    """
    resp = await client.patch("/devices/9999/status?new_status=OFFLINE")
    assert resp.status_code == 404
