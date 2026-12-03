# SQLAlchemy 2.0 Async Integration - Installation & Setup Guide

## 🚀 Quick Installation (5 minutes)

### Step 1: Install Dependencies
```bash
cd /path/to/netpulse
pip install -r requirements.txt
```

Installed packages:
- `sqlalchemy[asyncio]` - SQLAlchemy with async support
- `aiosqlite` - Async SQLite driver (default)

### Step 2: Choose Your Database

| Database | Use Case | Setup Time | Guide |
|----------|----------|-----------|-------|
| **SQLite** | Development, testing, quick start | ⚡ 1 min | 👇 Below (default) |
| **MySQL 8.0+** | Production, mid-scale | 🐳 5 min (Docker) | [MYSQL_SETUP_GUIDE.md](MYSQL_SETUP_GUIDE.md) |
| **PostgreSQL** | Production, recommended | 🐳 5 min (Docker) | [POSTGRESQL_SETUP_GUIDE.md](POSTGRESQL_SETUP_GUIDE.md) |

**Quick Recommendation:**
- 👨‍💻 **Just learning?** → Use SQLite (default, no setup)
- 🚀 **Going to production?** → Use PostgreSQL (faster asyncpg driver)
- 🔄 **Migrating from MySQL?** → Use MySQL 8.0+ (requires cryptography)

### Step 3: Configure Database (Optional)
Create or edit `.env`:
```bash
# Default: SQLite in-memory/file (no server needed)
SQLALCHEMY_DATABASE_URL=sqlite+aiosqlite:///./netpulse.db
SQLALCHEMY_AUTO_INIT=true
```

**Other options:**
- MySQL: `mysql+aiomysql://user:pass@localhost:3306/db?charset=utf8mb4` → See [MYSQL_SETUP_GUIDE.md](MYSQL_SETUP_GUIDE.md)
- PostgreSQL: `postgresql+asyncpg://user:pass@localhost:5432/db` → See [POSTGRESQL_SETUP_GUIDE.md](POSTGRESQL_SETUP_GUIDE.md)

### Step 3: Verify Installation
```bash
# Run quick start demo
python scripts/init_sqlalchemy.py
```

Expected output:
```
======================================================================
SQLAlchemy 2.0 Async CRUD & Transaction Patterns - Quick Start
======================================================================

Step 1: Creating database tables...
✓ Tables created successfully
...
```

## 📂 File Structure

```
netpulse/
├── app/
│   ├── db/
│   │   ├── sqlalchemy.py              # ✨ NEW: Engine & session factory
│   │   ├── init_sqlalchemy.py         # ✨ NEW: Table initialization
│   │   └── sqlalchemy_patterns.py     # ✨ NEW: Pattern examples
│   ├── models/
│   │   ├── __init__.py                # ✨ NEW: Package init
│   │   └── sqlalchemy_models.py       # ✨ NEW: ORM models
│   └── repositories/
│       └── sqlalchemy_device_repository.py  # ✨ NEW: Async repository
├── scripts/
│   └── init_sqlalchemy.py             # ✨ NEW: Demo script
├── tests/
│   └── test_sqlalchemy_repository.py  # ✨ NEW: Test suite
├── SQLALCHEMY_ASYNC_GUIDE.md          # ✨ NEW: Full guide
├── SQLALCHEMY_INTEGRATION_SUMMARY.md  # ✨ NEW: Changes summary
├── .env.example                       # 📝 UPDATED: DB config examples
└── requirements.txt                   # 📝 UPDATED: Added sqlalchemy
```

## 🎯 Four CRUD Patterns

All patterns are implemented and demonstrated:

### 1️⃣ CREATE + FLUSH
Assigns primary key inside transaction before committing.
```python
async with db.begin():
    node = DeviceNode(hostname='core-rtr-01', ip_address='10.10.1.1')
    db.add(node)
    await db.flush()   # node.id is now populated
    db.add(AlertEvent(device_id=node.id, ...))
```
**File:** `app/repositories/sqlalchemy_device_repository.py:add_device()`

### 2️⃣ READ ONE
Fetch single record by primary key or filter.
```python
node = await db.get(DeviceNode, node_id)
# OR
node = (await db.execute(
    select(DeviceNode).where(DeviceNode.hostname == 'core-rtr-01')
)).scalar_one_or_none()
```
**File:** `app/repositories/sqlalchemy_device_repository.py:get_device()`

### 3️⃣ READ MANY + EAGER LOAD
Prevents N+1 queries and MissingGreenlet errors.
```python
stmt = (
    select(DeviceNode)
    .options(selectinload(DeviceNode.alerts))
    .where(DeviceNode.status == 'ACTIVE')
    .order_by(DeviceNode.id.desc())
    .offset(0).limit(50)
)
nodes = (await db.execute(stmt)).scalars().all()
```
**File:** `app/repositories/sqlalchemy_device_repository.py:list_devices()`

### 4️⃣ ATOMIC UPDATE & DELETE
Ensures data consistency with transaction safety.
```python
async with db.begin():
    await db.execute(
        update(DeviceNode).where(...).values(status='MAINTENANCE')
    )

async with db.begin():
    await db.execute(delete(AlertEvent).where(...))
    await db.execute(delete(DeviceNode).where(...))
```
**Files:** `update_status()` and `delete_device()` in repository

## 🧪 Running Tests

### Install Test Dependencies
```bash
pip install pytest pytest-asyncio
```

### Run SQLAlchemy Repository Tests
```bash
# Run all async repository tests
pytest tests/test_sqlalchemy_repository.py -v

# Run specific test
pytest tests/test_sqlalchemy_repository.py::test_create_device_with_onboarding_alert -v

# Run with detailed output
pytest tests/test_sqlalchemy_repository.py -vv -s
```

Expected output:
```
tests/test_sqlalchemy_repository.py::test_create_device_with_onboarding_alert PASSED
tests/test_sqlalchemy_repository.py::test_read_device_by_id PASSED
tests/test_sqlalchemy_repository.py::test_read_many_devices PASSED
...
================ 15 passed in 0.23s ================
```

## 📚 Documentation Guide

### For Quick Start (5 min read)
1. Start here: This file
2. Run: `python scripts/init_sqlalchemy.py`
3. Check: See all patterns in action

### For Complete Understanding (30 min read)
1. `SQLALCHEMY_ASYNC_GUIDE.md` - Full documentation
   - Setup instructions
   - Detailed pattern explanations
   - ORM model reference
   - FastAPI integration
   - Testing patterns
   - Performance tips

2. `SQLALCHEMY_INTEGRATION_SUMMARY.md` - What was added
   - Files created/modified
   - API reference
   - Migration guide
   - Verification checklist

### For Learning Patterns (20 min read)
1. `app/db/sqlalchemy_patterns.py` - 10+ working examples
2. `tests/test_sqlalchemy_repository.py` - 15+ test cases

## 🔧 Integration with FastAPI

### Add to your routes

**Before:**
```python
from app.repositories.device_repository import InMemoryDeviceRepository
repository = InMemoryDeviceRepository()
```

**After (using SQLAlchemy):**
```python
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.sqlalchemy import get_async_db
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository

@router.get("/devices")
async def list_devices(db: AsyncSession = Depends(get_async_db)):
    repo = SQLAlchemyDeviceRepository(db)
    return await repo.list_devices()
```

### Add lifespan management (optional)
```python
from contextlib import asynccontextmanager
from app.db.init_sqlalchemy import create_tables
from app.db.sqlalchemy import close_async_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    if SQLALCHEMY_AUTO_INIT:
        await create_tables()
    try:
        yield
    finally:
        # Shutdown
        await close_async_db()

app = FastAPI(title="NetPulse", lifespan=lifespan)
```

## 🗄️ Database Drivers

### SQLite (Default)
```env
SQLALCHEMY_DATABASE_URL=sqlite+aiosqlite:///./netpulse.db
```
✓ No additional installation needed  
✓ Perfect for development and testing  
✓ File-based, persists between runs

### PostgreSQL
```bash
pip install asyncpg
```
```env
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/netpulse_db
```

### MySQL
```bash
pip install aiomysql
```
```env
SQLALCHEMY_DATABASE_URL=mysql+aiomysql://user:password@localhost:3306/netpulse_db
```

## ✅ Verification Checklist

After installation, verify everything works:

```bash
# 1. Run quick start demo
python scripts/init_sqlalchemy.py
# Expected: Creates database and demonstrates all patterns

# 2. Run test suite
pytest tests/test_sqlalchemy_repository.py -v
# Expected: 15+ tests pass

# 3. Check database was created
ls -lh netpulse.db
# Expected: File exists (for SQLite)

# 4. Import modules
python3 -c "from app.models.sqlalchemy_models import DeviceNode, AlertEvent; print('✓ Imports work')"
# Expected: ✓ Imports work (or SQLAlchemy not installed message)
```

## 🐛 Troubleshooting

### "ModuleNotFoundError: No module named 'sqlalchemy'"
```bash
# Solution: Install requirements
pip install -r requirements.txt
```

### "aiosqlite not found" / Database connection errors
```bash
# Check database URL in .env
cat .env

# For SQLite, verify driver is installed
pip install aiosqlite

# Try reinitializing database
rm netpulse.db  # Remove old database
python scripts/init_sqlalchemy.py
```

### Tests fail with "MissingGreenlet"
This is already handled! The repository uses `selectinload()` to prevent this.
If you see it in custom code:
```python
# ❌ Bad - lazy loading after transaction
async with db.begin():
    node = await db.get(DeviceNode, 1)
# node.alerts  # Error!

# ✓ Good - eager load in query
stmt = select(DeviceNode).options(selectinload(DeviceNode.alerts))
node = (await db.execute(stmt)).scalar_one_or_none()
```

### "Duplicate key value" error
Device with same `device_id` already exists:
```python
# Check if device exists first
existing = await repo.get_device("RTR-001")
if existing:
    print("Device already exists!")
else:
    await repo.add_device({...})
```

## 📖 Next Steps

1. **Understand the patterns**
   - Run: `python scripts/init_sqlalchemy.py`
   - Review: `app/db/sqlalchemy_patterns.py`
   - Read: `SQLALCHEMY_ASYNC_GUIDE.md`

2. **Write your own queries**
   - Extend: `SQLAlchemyDeviceRepository` with custom methods
   - Follow: Pattern examples in `sqlalchemy_patterns.py`

3. **Test your code**
   - Use: `test_sqlalchemy_repository.py` as template
   - Run: `pytest tests/test_sqlalchemy_repository.py -v`

4. **Deploy to production**
   - Choose database: PostgreSQL or MySQL (more scalable)
   - Configure `.env` with production URL
   - Run migrations if needed
   - Monitor performance

## 📞 Key Resources

| Resource | Purpose | Location |
|----------|---------|----------|
| **SQLite (Default)** | Development & testing setup | 👇 Below (this file) |
| **MySQL 8.0+ Setup** | Production MySQL setup (requires cryptography) | [MYSQL_SETUP_GUIDE.md](MYSQL_SETUP_GUIDE.md) |
| **PostgreSQL Setup** | Production PostgreSQL setup (recommended) | [POSTGRESQL_SETUP_GUIDE.md](POSTGRESQL_SETUP_GUIDE.md) |
| Quick Start Demo | First 5 minutes | `scripts/init_sqlalchemy.py` |
| Full Guide | Complete documentation | `SQLALCHEMY_ASYNC_GUIDE.md` |
| Integration Summary | What was added | `SQLALCHEMY_INTEGRATION_SUMMARY.md` |
| Pattern Examples | 10+ working examples | `app/db/sqlalchemy_patterns.py` |
| Test Suite | 15+ test cases | `tests/test_sqlalchemy_repository.py` |
| ORM Models | Database schema | `app/models/sqlalchemy_models.py` |
| Repository API | CRUD operations | `app/repositories/sqlalchemy_device_repository.py` |
| SQLAlchemy Async Docs | Official documentation | https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html |

## 🎓 Learning Path

### Beginner (1 hour)
1. Run quick start: `python scripts/init_sqlalchemy.py`
2. Read: This file
3. Try: `pytest tests/test_sqlalchemy_repository.py::test_create_device_with_onboarding_alert -v`

### Intermediate (2 hours)
1. Read: `SQLALCHEMY_ASYNC_GUIDE.md` sections 1-5
2. Study: `app/db/sqlalchemy_patterns.py` - each pattern
3. Run: `pytest tests/test_sqlalchemy_repository.py -v` - all tests
4. Try: Modify a test and run it

### Advanced (3-4 hours)
1. Read: Full `SQLALCHEMY_ASYNC_GUIDE.md`
2. Study: Repository implementation in detail
3. Create: Custom repository methods
4. Write: Your own tests for new features
5. Deploy: To development environment

## 🎉 You're All Set!

The SQLAlchemy 2.0 async integration is ready to use. Start with the quick start:

```bash
python scripts/init_sqlalchemy.py
```

This will demonstrate all four CRUD patterns in action. Happy coding! 🚀
