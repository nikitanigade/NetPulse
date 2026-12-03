# SQLAlchemy 2.0 Async Integration for NetPulse

This guide documents the SQLAlchemy 2.0 async CRUD and transaction patterns integrated into NetPulse.

## Overview

The integration provides:
- **Async-first design** using `sqlalchemy.ext.asyncio`
- **Transaction safety** with `async with db.begin()` context managers
- **CRUD operations** with the four core patterns:
  1. CREATE + FLUSH (assigns primary key inside transaction)
  2. READ ONE (by primary key or filter)
  3. READ MANY (with eager loading to prevent N+1 queries)
  4. ATOMIC UPDATE & DELETE

## Installation

### 1. Update dependencies
```bash
pip install -r requirements.txt
```

The following packages are required:
- `sqlalchemy[asyncio]` - SQLAlchemy with async support
- `aiosqlite` - Async SQLite driver (included by default)
- For PostgreSQL: `asyncpg`
- For MySQL: `aiomysql`

### 2. Configure database

Edit `.env`:
```env
# SQLite (default)
SQLALCHEMY_DATABASE_URL=sqlite+aiosqlite:///./netpulse.db

# PostgreSQL
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/netpulse_db

# MySQL
SQLALCHEMY_DATABASE_URL=mysql+aiomysql://user:password@localhost:3306/netpulse_db

# Auto-initialize tables on startup
SQLALCHEMY_AUTO_INIT=true
```

## Project Structure

```
app/
├── db/
│   ├── sqlalchemy.py              # Session factory & configuration
│   ├── init_sqlalchemy.py         # Table initialization
│   └── sqlalchemy_patterns.py     # Pattern examples (reference)
├── models/
│   └── sqlalchemy_models.py       # DeviceNode & AlertEvent ORM models
└── repositories/
    └── sqlalchemy_device_repository.py  # Async repository implementation
```

## Core CRUD Patterns

### 1. CREATE + FLUSH (Assigns primary key inside transaction)

**When to use:** When you need the generated ID before committing.

```python
async with db.begin():
    node = DeviceNode(hostname='core-rtr-01', ip_address='10.10.1.1')
    db.add(node)
    await db.flush()   # node.id is now populated without committing yet
    db.add(AlertEvent(device_id=node.id, severity='INFO', message='Onboarded'))
    # Transaction commits automatically on context exit
```

**Key points:**
- `db.begin()` starts an atomic transaction
- `await db.flush()` persists and assigns primary keys without committing
- Allows creating related records with the new ID in the same transaction
- Transaction commits automatically when exiting the `async with` block

### 2. READ ONE BY PRIMARY KEY OR FILTER

**When to use:** Fetching a single record for display or processing.

**Option A: By primary key**
```python
node = await db.get(DeviceNode, node_id)
```

**Option B: By filter condition**
```python
node = (await db.execute(
    select(DeviceNode).where(DeviceNode.hostname == 'core-rtr-01')
)).scalar_one_or_none()
```

**Key points:**
- Use `db.get()` for simple primary key lookups (fastest)
- Use `select()` with `where()` for complex filters
- `scalar_one_or_none()` returns single result or None

### 3. READ MANY + EAGER LOAD RELATIONSHIPS

**When to use:** Fetching multiple records to avoid N+1 query problems.

```python
stmt = (
    select(DeviceNode)
    .options(selectinload(DeviceNode.alerts))  # Prevents N+1 queries
    .where(DeviceNode.status == 'ACTIVE')
    .order_by(DeviceNode.id.desc())
    .offset(0).limit(50)
)
nodes = (await db.execute(stmt)).scalars().all()
```

**Key points:**
- `selectinload()` eagerly loads relationships (prevents MissingGreenlet errors)
- `scalars()` returns only model instances (without row wrappers)
- Chain filters, ordering, and pagination before executing
- Always include `limit()` for large datasets

### 4. ATOMIC UPDATE & DELETE

**When to use:** Ensuring data consistency during modifications.

**Update:**
```python
await db.execute(
    update(DeviceNode)
    .where(DeviceNode.id == node_id)
    .values(status='MAINTENANCE')
)
await db.commit()
```

**Delete with related cleanup:**
```python
async with db.begin():
    # Delete related records first
    await db.execute(
        delete(AlertEvent).where(AlertEvent.device_id == device_id)
    )
    # Delete the main record
    await db.execute(
        delete(DeviceNode).where(DeviceNode.id == node_id)
    )
    # Transaction commits on exit
```

**Key points:**
- Use `.returning(Model)` to get updated records back
- Always delete foreign key dependencies before the parent
- Wrap in `async with db.begin()` for atomic consistency

## ORM Models

### DeviceNode
```python
class DeviceNode(Base):
    """Device node model for network monitoring."""
    __tablename__ = "devices"

    id: Mapped[int]                    # Primary key
    device_id: Mapped[str]             # Unique identifier (business key)
    name: Mapped[str]                  # Device name
    device_type: Mapped[str]           # router | switch | server
    ip_address: Mapped[str]            # IPv4/IPv6
    status: Mapped[str]                # online | offline
    location: Mapped[Optional[str]]    # Physical location
    created_at: Mapped[datetime]       # Creation timestamp
    updated_at: Mapped[datetime]       # Last update timestamp
```

### AlertEvent
```python
class AlertEvent(Base):
    """Alert event model for device status changes."""
    __tablename__ = "alerts"

    id: Mapped[int]                    # Primary key
    device_id: Mapped[str]             # Reference to device (indexed)
    severity: Mapped[str]              # INFO | WARNING | CRITICAL
    message: Mapped[str]               # Alert message
    timestamp: Mapped[datetime]        # Event timestamp
    created_at: Mapped[datetime]       # Record creation timestamp
```

## Repository API

### SQLAlchemyDeviceRepository

```python
repo = SQLAlchemyDeviceRepository(db)

# CREATE - with onboarding alert
device_dict = await repo.add_device({
    "device_id": "RTR-001",
    "name": "Core Router",
    "device_type": "router",
    "ip_address": "10.0.0.1",
    "status": "online",
})

# READ ONE
device = await repo.get_device("RTR-001")

# READ MANY
devices = await repo.list_devices()

# UPDATE
updated = await repo.update_status("RTR-001", "offline")

# DELETE (cascades to alerts)
deleted = await repo.delete_device("RTR-001")

# ALERTS
alert_dict = await repo.save_alert({
    "device_id": "RTR-001",
    "severity": "WARNING",
    "message": "Device offline",
})
alerts = await repo.list_alerts()
```

## FastAPI Integration

### Dependency Injection

```python
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.sqlalchemy import get_async_db

@router.get("/devices")
async def list_devices(db: AsyncSession = Depends(get_async_db)):
    repo = SQLAlchemyDeviceRepository(db)
    devices = await repo.list_devices()
    return devices
```

### Lifespan Management

```python
from app.db.init_sqlalchemy import create_tables

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    if SQLALCHEMY_AUTO_INIT:
        await create_tables()
    try:
        yield
    finally:
        # Shutdown
        from app.db.sqlalchemy import close_async_db
        await close_async_db()

app = FastAPI(title="NetPulse", lifespan=lifespan)
```

## Transaction Patterns

### Simple Transaction
```python
async with db.begin():
    db.add(node)
    await db.flush()
    # Commits automatically on exit
```

### Conditional Logic in Transaction
```python
async with db.begin():
    device = await db.get(DeviceNode, device_id)
    if device.status == "online":
        await db.execute(update(DeviceNode).values(status="offline"))
        db.add(AlertEvent(...))
    await db.flush()
```

### Savepoints (Nested Transactions)
```python
async with db.begin_nested():
    # Partial rollback possible
    await db.execute(update(DeviceNode).values(status="maintenance"))
```

## Common Pitfalls & Solutions

### ❌ MissingGreenlet Error
```python
# BAD - Accessing lazy-loaded relationships after commit
async with db.begin():
    node = await db.get(DeviceNode, 1)
    # Exit transaction
device.alerts  # Error: MissingGreenlet

# GOOD - Eager load relationships
stmt = select(DeviceNode).options(selectinload(DeviceNode.alerts))
node = (await db.execute(stmt)).scalar_one_or_none()
```

### ❌ N+1 Query Problem
```python
# BAD - Query in loop
for device_id in device_ids:
    device = await db.get(DeviceNode, device_id)  # 100 queries!

# GOOD - Batch query
stmt = select(DeviceNode).where(DeviceNode.id.in_(device_ids))
devices = (await db.execute(stmt)).scalars().all()  # 1 query
```

### ❌ Foreign Key Violations
```python
# BAD - Deleting parent before children
await db.execute(delete(DeviceNode).where(...))
await db.execute(delete(AlertEvent).where(...))

# GOOD - Delete children first
await db.execute(delete(AlertEvent).where(...))
await db.execute(delete(DeviceNode).where(...))
```

## Testing

### Setup Test Database

```python
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.models.sqlalchemy_models import Base

@pytest.fixture
async def test_db():
    # Use in-memory SQLite for tests
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = async_sessionmaker(engine, class_=AsyncSession)
    
    async with async_session() as session:
        yield session
    
    await engine.dispose()
```

### Test Example

```python
@pytest.mark.asyncio
async def test_device_creation(test_db):
    repo = SQLAlchemyDeviceRepository(test_db)
    
    result = await repo.add_device({
        "device_id": "TEST-001",
        "name": "Test Device",
        "device_type": "router",
        "ip_address": "192.168.1.1",
    })
    
    assert result["device_id"] == "TEST-001"
    assert result["status"] == "online"
    
    # Verify alert was created
    alerts = await repo.list_alerts()
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "INFO"
```

## Migration from MongoDB

If migrating from PyMongo:

1. **Keep existing MongoDB code** - Use `REPOSITORY_BACKEND=mongo`
2. **Add SQLAlchemy** - Use `REPOSITORY_BACKEND=sqlalchemy` to try it out
3. **Run both** - Gradual migration with parallel databases
4. **Routes.py supports both** - Dependency injection in `get_repository()`

```python
def get_repository():
    if REPOSITORY_BACKEND == "sqlalchemy":
        return SQLAlchemyDeviceRepository(get_async_db())
    elif REPOSITORY_BACKEND == "mongo":
        return MongoDeviceRepository(get_db())
    return InMemoryDeviceRepository()
```

## Performance Tips

1. **Always eager load relationships** - Use `selectinload()` for related records
2. **Use connection pooling** - Configured in `sqlalchemy.py` via `NullPool` for SQLite
3. **Index frequently queried columns** - Already defined in models (device_id, status, timestamp)
4. **Batch operations** - Use bulk insert/update for large datasets
5. **Connection timeout** - Adjust in `SQLALCHEMY_DATABASE_URL` for production

## Resources

- [SQLAlchemy Async Documentation](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [Async IO and ORM](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#AsyncSession)
- [SQLAlchemy 2.0 ORM Guide](https://docs.sqlalchemy.org/en/20/orm/index.html)
- [FastAPI Async Support](https://fastapi.tiangolo.com/async-sql-databases/)

## Example: Full CRUD Endpoint

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.sqlalchemy import get_async_db
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.models import DeviceCreate, DeviceResponse

router = APIRouter()

@router.post("/devices", response_model=DeviceResponse, status_code=201)
async def create_device(
    payload: DeviceCreate,
    db: AsyncSession = Depends(get_async_db),
):
    repo = SQLAlchemyDeviceRepository(db)
    try:
        result = await repo.add_device(payload.model_dump())
        return result
    except DeviceAlreadyExistsError:
        raise HTTPException(status_code=409, detail="Device already exists")

@router.get("/devices/{device_id}", response_model=DeviceResponse)
async def get_device(
    device_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    repo = SQLAlchemyDeviceRepository(db)
    result = await repo.get_device(device_id)
    if not result:
        raise HTTPException(status_code=404, detail="Device not found")
    return result

@router.patch("/devices/{device_id}/status", response_model=DeviceResponse)
async def update_status(
    device_id: str,
    status_update: StatusUpdate,
    db: AsyncSession = Depends(get_async_db),
):
    repo = SQLAlchemyDeviceRepository(db)
    result = await repo.update_status(device_id, status_update.status)
    if not result:
        raise HTTPException(status_code=404, detail="Device not found")
    return result

@router.delete("/devices/{device_id}")
async def delete_device(
    device_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    repo = SQLAlchemyDeviceRepository(db)
    deleted = await repo.delete_device(device_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"message": "Device deleted"}
```
