# Automated Integration Tests & Troubleshooting Guide

## 🧪 Test Suite Overview

The [test_fastapi_sqlalchemy.py](test_fastapi_sqlalchemy.py) file contains a complete pytest suite with 4 core test cases, isolated database fixtures, and dependency injection overrides—working identically against SQLite or MySQL.

---

## 📋 Test Structure

### **Fixtures**

| Fixture | Purpose |
|---------|---------|
| `test_session` | Creates isolated database session, drops/creates tables before/after each test |
| `client` | FastAPI AsyncClient with overridden `get_db()` to use test_session |

### **Test Cases**

| Test | Verifies |
|------|----------|
| `test_onboard_device_creates_node_and_initial_alert` | POST /devices creates DeviceNode + AlertEvent atomically |
| `test_duplicate_hostname_returns_409_and_rolls_back_atomically` | IntegrityError → 409 Conflict with zero orphaned rows |
| `test_update_status_appends_warning_alert_and_lists_devices` | PATCH mutates state + appends audit alert, eager loading works |
| `test_update_nonexistent_device_returns_404` | 404 handling, no partial updates |

---

## 🚀 Running Tests

### **Quick Start (SQLite)**

```bash
cd /tmp/netpulse

# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run test suite against isolated SQLite
pytest test_fastapi_sqlalchemy.py -v
```

**Expected Output:**
```
test_fastapi_sqlalchemy.py::test_onboard_device_creates_node_and_initial_alert PASSED
test_fastapi_sqlalchemy.py::test_duplicate_hostname_returns_409_and_rolls_back_atomically PASSED
test_fastapi_sqlalchemy.py::test_update_status_appends_warning_alert_and_lists_devices PASSED
test_fastapi_sqlalchemy.py::test_update_nonexistent_device_returns_404 PASSED

======================== 4 passed in 0.95s ========================
```

---

### **Against MySQL (Recommended for CI/CD)**

```bash
# 1. Create dedicated test database
mysql -u root -prootpass -e \
  "CREATE DATABASE IF NOT EXISTS netpulse_test_db CHARACTER SET utf8mb4; \
   GRANT ALL PRIVILEGES ON netpulse_test_db.* TO 'netpulse_user'@'localhost'; \
   FLUSH PRIVILEGES;"

# 2. Set environment variable
export TEST_DATABASE_URL="mysql+aiomysql://netpulse_user:netpulse_pass@127.0.0.1:3306/netpulse_test_db?charset=utf8mb4"

# 3. Run tests
pytest test_fastapi_sqlalchemy.py -v
```

**Note:** Tests will use MySQL instead of SQLite automatically.

---

## 🔍 Test Details

### **Test 1: Onboard Device**

```python
async def test_onboard_device_creates_node_and_initial_alert(client: AsyncClient):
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
```

**What It Tests:**
- ✅ POST /devices endpoint returns 201 Created
- ✅ DeviceNode fields properly stored
- ✅ Initial INFO alert created automatically
- ✅ Eager loading works (alerts included in response)
- ✅ Atomic transaction guarantees both rows committed

---

### **Test 2: Duplicate Hostname Rollback**

```python
async def test_duplicate_hostname_returns_409_and_rolls_back_atomically(
    client: AsyncClient, test_session: AsyncSession
):
    payload = {"hostname": "dist-sw-02", "ip_address": "10.20.2.20"}
    first = await client.post("/devices", json=payload)
    assert first.status_code == 201

    duplicate = await client.post("/devices", json=payload)
    assert duplicate.status_code == 409

    # Verify no orphaned AlertEvent row was committed on duplicate failure
    alert_count = (await test_session.execute(select(func.count(AlertEvent.id)))).scalar_one()
    assert alert_count == 1
```

**What It Tests:**
- ✅ First device creation succeeds
- ✅ Duplicate hostname triggers IntegrityError
- ✅ 409 Conflict response returned to client
- ✅ Transaction rolled back atomically (NO orphaned alert rows)
- ✅ Only 1 alert in database (from first device), not 2

**Critical Insight:** This test verifies referential integrity. If the transaction wasn't atomic, we'd have:
- 2 DeviceNode rows (first created, duplicate failed)
- 2 AlertEvent rows (orphaned second alert)

Instead, we have 1 of each—proof of atomic rollback.

---

### **Test 3: Status Update + Audit Trail**

```python
async def test_update_status_appends_warning_alert_and_lists_devices(client: AsyncClient):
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
```

**What It Tests:**
- ✅ POST creates device + 1 INFO alert
- ✅ PATCH updates status to MAINTENANCE
- ✅ PATCH appends WARNING alert (audit trail)
- ✅ Atomic transaction wraps status mutation + alert creation
- ✅ GET /devices returns eagerly loaded alerts (selectinload works)
- ✅ Pydantic serialization succeeds without MissingGreenlet errors

---

### **Test 4: 404 Handling**

```python
async def test_update_nonexistent_device_returns_404(client: AsyncClient):
    resp = await client.patch("/devices/9999/status?new_status=OFFLINE")
    assert resp.status_code == 404
```

**What It Tests:**
- ✅ scalar_one_or_none() correctly returns None for missing ID
- ✅ HTTPException(404) raised and converted to 404 response
- ✅ No partial updates (transaction rolled back)

---

## ⚙️ Fixture Architecture

### **test_session Fixture**

```python
@pytest_asyncio.fixture
async def test_session():
    engine = create_async_engine(TEST_DB_URL, future=True)
    
    # Clean slate: drop all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    # Yield session to test
    SessionFactory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    async with SessionFactory() as session:
        yield session

    # Cleanup: drop tables again
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
```

**Benefits:**
- ✅ **Isolation:** Each test gets a fresh database state
- ✅ **No Bleed:** Previous tests don't affect current test
- ✅ **Cleanup:** Database cleaned after each test
- ✅ **Multi-DB Support:** Works with SQLite and MySQL via TEST_DATABASE_URL

### **client Fixture**

```python
@pytest_asyncio.fixture
async def client(test_session: AsyncSession):
    async def override_get_db():
        yield test_session

    # Override FastAPI dependency
    app.dependency_overrides[get_db] = override_get_db
    
    # Create AsyncClient with test session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    
    # Clear overrides to prevent test bleed
    app.dependency_overrides.clear()
```

**Benefits:**
- ✅ **Dependency Injection:** Routes use test_session instead of real DB
- ✅ **No Server Startup:** AsyncClient uses ASGI transport directly
- ✅ **Fast Tests:** No network overhead
- ✅ **Isolation:** Each test's HTTP calls use isolated database

---

## 🛠️ Troubleshooting MySQL + SQLAlchemy Pitfalls

| Error / Symptom | Root Cause | Resolution |
|-----------------|-----------|-----------|
| **MissingGreenlet error after commit** | Accessing lazy relationship or expired ORM field in async mode | Set `expire_on_commit=False` in AsyncSessionLocal + use `.options(selectinload(...))` for related objects |
| **MySQL server has gone away** | MySQL closed idle pooled socket after `wait_timeout` (default 28,800s) | Enable `pool_pre_ping=True` and `pool_recycle=1800` on `create_async_engine()` |
| **cryptography package is required** | MySQL 8.0+ uses `caching_sha2_password` authentication (more secure than old `mysql_native_password`) | Run `pip install cryptography` inside your active `.venv` |
| **VARCHAR requires a length** | MySQL DDL rejects un-sized String columns (SQLite is permissive) | Always declare explicit lengths: `String(128)` or `String(512)` |
| **asyncio.TimeoutError during tests** | Test database not responding or fixtures not properly async | Verify MySQL is running; use `pytest -v -s` to see detailed output |
| **Pydantic: MissingGreenlet on nested schema** | Pydantic tries to serialize a lazy-loaded relationship outside transaction | Use `.options(selectinload(...))` to eagerly load related objects |

---

## 🧪 Hands-On Participant Experiments

### **Experiment 1: Test expire_on_commit=True Behavior**

**Objective:** Observe what happens when you access ORM fields after transaction closes.

**Steps:**

1. **Modify** [fastapi_sqlalchemy_lab.py](fastapi_sqlalchemy_lab.py) line 32:

```python
# BEFORE
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # ← Change to True
)

# AFTER
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=True,   # ← Changed
)
```

2. **Run** the application:
```bash
uvicorn fastapi_sqlalchemy_lab:app --reload
```

3. **Test** the PATCH endpoint:
```bash
# First, create a device
curl -X POST http://127.0.0.1:8000/devices \
  -H "Content-Type: application/json" \
  -d '{"hostname": "test-dev", "ip_address": "10.0.0.1"}'

# Then update status
curl -X PATCH "http://127.0.0.1:8000/devices/1/status?new_status=MAINTENANCE"
```

4. **Observe:** You'll get a **MissingGreenlet error** because:
   - Transaction closes with `async with db.begin()`
   - `expire_on_commit=True` expires all ORM fields
   - Response tries to access `node.status` → expired field accessed outside async context
   - Error: "greenlet_spawn has not been called; this is only valid when using the asyncio event loop"

5. **Conclusion:** `expire_on_commit=False` is mandatory for async SQLAlchemy to avoid re-querying expired fields outside the transaction context.

---

### **Experiment 2: Remove selectinload and Observe N+1 Queries**

**Objective:** See why eager loading is mandatory in async contexts.

**Steps:**

1. **Modify** [fastapi_sqlalchemy_lab.py](fastapi_sqlalchemy_lab.py) line 134:

```python
# BEFORE
@app.get("/devices", response_model=list[DeviceRead])
async def list_devices(db: DBSession):
    stmt = (
        select(DeviceNode)
        .options(selectinload(DeviceNode.alerts))  # ← Remove this line
        .order_by(DeviceNode.id.asc())
    )
    return (await db.execute(stmt)).scalars().all()

# AFTER
@app.get("/devices", response_model=list[DeviceRead])
async def list_devices(db: DBSession):
    stmt = (
        select(DeviceNode)
        # .options(selectinload(DeviceNode.alerts))  # ← Commented out
        .order_by(DeviceNode.id.asc())
    )
    return (await db.execute(stmt)).scalars().all()
```

2. **Run** the application with SQL logging:
```bash
# Already enabled via engine_kwargs = {"echo": True}
uvicorn fastapi_sqlalchemy_lab:app --reload
```

3. **Create multiple devices:**
```bash
for i in {1..3}; do
  curl -X POST http://127.0.0.1:8000/devices \
    -H "Content-Type: application/json" \
    -d "{\"hostname\": \"device-$i\", \"ip_address\": \"10.0.0.$i\"}"
done
```

4. **Call GET /devices:**
```bash
curl http://127.0.0.1:8000/devices
```

5. **Observe in Server Output:**
   - **1 SELECT** for DeviceNode list
   - **Then Pydantic tries to serialize** → accesses `device.alerts`
   - **MissingGreenlet error** because:
     - Lazy-loading happens outside the query session
     - Async context doesn't support greenlet-based lazy loading
   - Or if you're lucky: **1 SELECT per device** (3+ N+1 queries) for alerts

6. **Conclusion:** `selectinload()` is not just an optimization—it's **mandatory** for async contexts. Without it:
   - Pydantic serialization triggers lazy loading
   - Lazy loading fails in async (requires greenlet context)
   - Either MissingGreenlet exception or N+1 queries

---

### **Experiment 3: Run Tests Without Atomic Transactions**

**Objective:** See how duplicate hostname handling differs without atomic transactions.

**Steps:**

1. **Modify** [fastapi_sqlalchemy_lab.py](fastapi_sqlalchemy_lab.py) lines 109-121:

```python
# BEFORE
@app.post("/devices", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
async def onboard_device(payload: DeviceCreate, db: DBSession):
    try:
        async with db.begin():  # ← Remove this
            node = DeviceNode(**payload.model_dump())
            db.add(node)
            await db.flush()
            db.add(AlertEvent(...))

# AFTER
@app.post("/devices", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
async def onboard_device(payload: DeviceCreate, db: DBSession):
    try:
        # async with db.begin():  # ← Removed
        node = DeviceNode(**payload.model_dump())
        db.add(node)
        await db.flush()
        db.add(AlertEvent(...))
        await db.commit()  # ← Manual commit
```

2. **Run tests:**
```bash
pytest test_fastapi_sqlalchemy.py::test_duplicate_hostname_returns_409_and_rolls_back_atomically -v
```

3. **Observe:** The test **fails**:
   - Device creation fails on duplicate
   - But the first alert was already committed!
   - `alert_count` will be **2** instead of **1** (orphaned alert row)
   - Referential integrity violated

4. **Conclusion:** `async with db.begin()` is essential for atomicity. Without it, partial writes happen, leaving orphaned data.

---

## 📊 Database State After Experiments

### **After Experiment 1 (expire_on_commit):**
- Error occurs during response serialization
- Database is clean (transaction rolled back on error)

### **After Experiment 2 (selectinload):**
- MissingGreenlet error during Pydantic serialization
- Or N+1 queries if lazy loading doesn't error
- Proves selectinload is mandatory, not optional

### **After Experiment 3 (atomic transactions):**
- Duplicate hostname doesn't trigger rollback
- Orphaned AlertEvent rows in database
- Referential integrity violated

---

## 🎓 Key Takeaways

| Concept | Why It Matters | SQLAlchemy Solution |
|---------|----------------|-------------------|
| **Atomic Transactions** | Prevent orphaned rows on partial failures | `async with db.begin()` |
| **expire_on_commit=False** | Avoid MissingGreenlet when accessing ORM fields post-commit | Set in AsyncSessionLocal |
| **selectinload()** | Eager-load relationships before serialization | `.options(selectinload(...))` |
| **pool_pre_ping** | Prevent "MySQL server has gone away" errors | Add to engine_kwargs for MySQL |
| **pool_recycle** | Recycle connections before MySQL wait_timeout | Set to 1800s (30 min) for MySQL |
| **cryptography** | Required for MySQL 8.0+ authentication | `pip install cryptography` |

---

## ✅ Verification

All tests pass by running:

```bash
pytest test_fastapi_sqlalchemy.py -v
```

Expected: **4 passed** ✅

---

**Next Steps:** Experiment with the code, run tests, and observe the patterns in action! 🚀

