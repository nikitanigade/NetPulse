# SQLAlchemy 2.0 Async CRUD Quick Reference

## Installation

### SQLite (Default, No Server)
```bash
pip install -r requirements.txt
export SQLALCHEMY_DATABASE_URL="sqlite+aiosqlite:///./netpulse.db"
python scripts/init_sqlalchemy.py
```

### MySQL 8.0+ (Requires cryptography!)
```bash
pip install aiomysql cryptography
export SQLALCHEMY_DATABASE_URL="mysql+aiomysql://user:pass@localhost:3306/netpulse_db?charset=utf8mb4"
# See: MYSQL_SETUP_GUIDE.md
```

### PostgreSQL (Recommended for Production)
```bash
pip install asyncpg
export SQLALCHEMY_DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/netpulse_db"
# See: POSTGRESQL_SETUP_GUIDE.md
```

## 4 Core Patterns

### 1️⃣ CREATE + FLUSH (Assigns PK before commit)
```python
async with db.begin():
    node = DeviceNode(hostname='router1', ip_address='10.0.0.1')
    db.add(node)
    await db.flush()  # node.id populated, not committed
    db.add(AlertEvent(device_id=node.id, message='Created'))
    # Commits on context exit
```

**When:** Need generated ID in same transaction for related records  
**Location:** `app/repositories/sqlalchemy_device_repository.py:add_device()`

### 2️⃣ READ ONE (By PK or Filter)
```python
# Option A: By primary key (fastest)
node = await db.get(DeviceNode, node_id)

# Option B: By filter
stmt = select(DeviceNode).where(DeviceNode.hostname == 'router1')
node = (await db.execute(stmt)).scalar_one_or_none()
```

**When:** Fetching single record for display/processing  
**Location:** `app/repositories/sqlalchemy_device_repository.py:get_device()`

### 3️⃣ READ MANY + EAGER LOAD (Prevents N+1)
```python
stmt = (
    select(DeviceNode)
    .options(selectinload(DeviceNode.alerts))  # Prevents N+1!
    .where(DeviceNode.status == 'online')
    .order_by(DeviceNode.id.desc())
    .offset(0).limit(50)
)
nodes = (await db.execute(stmt)).scalars().all()
```

**When:** Fetching multiple records with relationships  
**When NOT:** Skipping eager load causes MissingGreenlet errors in async!  
**Location:** `app/repositories/sqlalchemy_device_repository.py:list_devices()`

### 4️⃣ ATOMIC UPDATE & DELETE (Transaction safe)
```python
# UPDATE
async with db.begin():
    await db.execute(
        update(DeviceNode)
        .where(DeviceNode.id == 1)
        .values(status='offline')
    )

# DELETE (with cascade)
async with db.begin():
    await db.execute(delete(AlertEvent).where(AlertEvent.device_id == 1))
    await db.execute(delete(DeviceNode).where(DeviceNode.id == 1))
```

**When:** Ensuring data consistency; all changes commit together or rollback  
**Location:** `update_status()` and `delete_device()` in repository

## FastAPI Integration

```python
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.sqlalchemy import get_async_db
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository

@app.get("/devices/{device_id}")
async def get_device(device_id: str, db: AsyncSession = Depends(get_async_db)):
    repo = SQLAlchemyDeviceRepository(db)
    result = await repo.get_device(device_id)
    if not result:
        raise HTTPException(status_code=404, detail="Not found")
    return result
```

## ORM Models

### DeviceNode
```python
id: int              # Primary key
device_id: str      # Unique identifier (business key)
name: str           # Display name
device_type: str    # router | switch | server
ip_address: str     # IPv4/IPv6
status: str         # online | offline
location: str       # Physical location (optional)
created_at: datetime  # Auto-generated
updated_at: datetime  # Auto-updated
```

### AlertEvent
```python
id: int             # Primary key
device_id: str      # Reference to device (indexed)
severity: str       # INFO | WARNING | CRITICAL
message: str        # Alert message
timestamp: datetime # Event occurrence time
created_at: datetime  # Auto-generated
```

## Repository API

```python
repo = SQLAlchemyDeviceRepository(db)

# CRUD
await repo.add_device(device_dict)              # CREATE + onboarding alert
await repo.get_device(device_id)                # READ ONE
await repo.list_devices()                       # READ MANY
await repo.update_status(device_id, status)     # UPDATE
await repo.delete_device(device_id)             # DELETE + cascade alerts

# Alerts
await repo.save_alert(alert_dict)               # Create alert
await repo.list_alerts()                        # List alerts
```

## Common Errors & Fixes

### "RuntimeError: 'cryptography' required"
```bash
# MySQL 8.0+ needs cryptography for caching_sha2_password
pip install cryptography
```

### "MissingGreenlet" Error
```python
# ❌ Bad - lazy load after transaction
async with db.begin():
    node = await db.get(DeviceNode, 1)
# node.alerts  # Error!

# ✓ Good - eager load in query
stmt = select(DeviceNode).options(selectinload(DeviceNode.alerts))
node = (await db.execute(stmt)).scalar_one_or_none()
```

### Cannot connect to database
```bash
# Check URL in .env
grep SQLALCHEMY_DATABASE_URL .env

# Test connection
python -c "
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
async def test():
    engine = create_async_engine('your-url-here')
    async with engine.connect() as conn:
        print('Connected:', (await conn.execute(text('SELECT 1'))).scalar())
asyncio.run(test())
"
```

### N+1 Query Problem
```python
# ❌ Bad - fires 100 queries
for device_id in device_ids:
    device = await db.get(DeviceNode, device_id)

# ✓ Good - fires 1 query
devices = (
    await db.execute(
        select(DeviceNode).where(DeviceNode.id.in_(device_ids))
    )
).scalars().all()
```

## Testing

```bash
# Run all tests
pytest tests/test_sqlalchemy_repository.py -v

# Run specific test
pytest tests/test_sqlalchemy_repository.py::test_create_device_with_onboarding_alert -v

# With coverage
pytest tests/test_sqlalchemy_repository.py --cov=app.repositories
```

## Configuration

### .env Variables
```env
# Database URL (required)
SQLALCHEMY_DATABASE_URL=sqlite+aiosqlite:///./netpulse.db

# Auto-create tables on startup (optional)
SQLALCHEMY_AUTO_INIT=true
```

### Environment URLs
```
SQLite:      sqlite+aiosqlite:///./netpulse.db
MySQL:       mysql+aiomysql://user:pass@localhost:3306/db?charset=utf8mb4
PostgreSQL:  postgresql+asyncpg://user:pass@localhost:5432/db
```

## Files

| File | Purpose |
|------|---------|
| `app/db/sqlalchemy.py` | Engine & sessions |
| `app/models/sqlalchemy_models.py` | ORM models |
| `app/repositories/sqlalchemy_device_repository.py` | Async CRUD |
| `app/db/sqlalchemy_patterns.py` | 10+ examples |
| `tests/test_sqlalchemy_repository.py` | 15+ tests |
| `scripts/init_sqlalchemy.py` | Demo script |

## Documentation

- [SQLALCHEMY_SETUP_GUIDE.md](SQLALCHEMY_SETUP_GUIDE.md) - Quick start (SQLite)
- [MYSQL_SETUP_GUIDE.md](MYSQL_SETUP_GUIDE.md) - MySQL 8.0+ setup
- [POSTGRESQL_SETUP_GUIDE.md](POSTGRESQL_SETUP_GUIDE.md) - PostgreSQL setup
- [SQLALCHEMY_ASYNC_GUIDE.md](SQLALCHEMY_ASYNC_GUIDE.md) - Full reference
- [SQLALCHEMY_DATABASE_GUIDE.md](SQLALCHEMY_DATABASE_GUIDE.md) - Database comparison

## Quick Start

```bash
# 1. Install
pip install -r requirements.txt

# 2. Run demo
python scripts/init_sqlalchemy.py

# 3. Run tests
pytest tests/test_sqlalchemy_repository.py -v

# 4. Start server
uvicorn app.main:app --reload
```

## Transaction Pattern Cheat Sheet

```python
# Simple transaction (auto-commits on exit)
async with db.begin():
    db.add(node)
    await db.flush()

# With error handling
try:
    async with db.begin():
        await db.execute(update(...))
        await db.flush()
except Exception as e:
    # Automatic rollback
    logger.error(f"Transaction failed: {e}")

# Conditional transaction
async with db.begin():
    device = await db.get(DeviceNode, 1)
    if device.status == "online":
        await db.execute(update(...).values(status="offline"))

# Nested transaction (savepoint)
async with db.begin():
    await db.execute(insert1)
    async with db.begin_nested():
        await db.execute(insert2)
        # Can rollback just this part if needed
```

## Performance Tips

1. **Use eager loading:** `selectinload()` for related records
2. **Filter early:** `.where()` before `.limit()`
3. **Index frequently queried fields:** Already done (device_id, status, timestamp)
4. **Batch operations:** Use bulk insert/update for many records
5. **Connection pooling:** Configured by default
6. **Choose right database:** PostgreSQL for production (asyncpg is fastest)

## Keyboard Shortcuts

```bash
# Quick connections test
alias test-db='python -c "import asyncio; from sqlalchemy.ext.asyncio import create_async_engine; from sqlalchemy import text; async def t(): e = create_async_engine(\"${SQLALCHEMY_DATABASE_URL}\"); async with e.connect() as c: print((await c.execute(text(\"SELECT 1\"))).scalar()); await e.dispose(); asyncio.run(t())"'

# Run demo
python scripts/init_sqlalchemy.py

# Run tests
pytest tests/test_sqlalchemy_repository.py -v

# Start server
uvicorn app.main:app --reload
```

## Need Help?

1. **Quick start:** `python scripts/init_sqlalchemy.py`
2. **Patterns:** `app/db/sqlalchemy_patterns.py`
3. **Full guide:** `SQLALCHEMY_ASYNC_GUIDE.md`
4. **Tests:** `pytest tests/test_sqlalchemy_repository.py -v`
5. **Database setup:** Choose [MySQL](MYSQL_SETUP_GUIDE.md) or [PostgreSQL](POSTGRESQL_SETUP_GUIDE.md)

---

**Version:** SQLAlchemy 2.0+  
**Python:** 3.10+  
**Last updated:** Dec 3, 2024
