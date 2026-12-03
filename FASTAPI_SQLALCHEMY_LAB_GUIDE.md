# FastAPI + SQLAlchemy 2.0 Lab — Hands-On Walkthrough

This document provides a complete hands-on guide to execute the three core endpoints in [fastapi_sqlalchemy_lab.py](fastapi_sqlalchemy_lab.py), demonstrating atomic transactions, eager loading, and error handling.

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install fastapi uvicorn sqlalchemy[asyncio] aiosqlite pydantic
```

### 2. Run the Application

```bash
uvicorn fastapi_sqlalchemy_lab:app --reload
```

**Output:**
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     Application startup complete
```

The SQLite database (`netpulse_lab.db`) is created automatically on first run.

---

## 🎯 Endpoint Overview

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/devices` | POST | Onboard a new device (atomic transaction + IntegrityError) |
| `/devices` | GET | List all devices with eagerly loaded alerts |
| `/devices/{device_id}/status` | PATCH | Update device status + audit alert |

---

## 📋 Section 5: Endpoint Breakdown

### **Endpoint 1: POST /devices** — Atomic Multi-Table Transaction

**Code Section:**
```python
@app.post("/devices", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
async def onboard_device(payload: DeviceCreate, db: DBSession):
    try:
        async with db.begin():
            node = DeviceNode(**payload.model_dump())
            db.add(node)
            await db.flush()  # Generates node.id before committing
            
            db.add(
                AlertEvent(
                    device_id=node.id,
                    severity="INFO",
                    message=f"Device {node.hostname} onboarded",
                )
            )
        # Re-query with selectinload for safe relationship loading
        stmt = (
            select(DeviceNode)
            .options(selectinload(DeviceNode.alerts))
            .where(DeviceNode.id == node.id)
        )
        created = (await db.execute(stmt)).scalar_one()
        return created
    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Hostname '{payload.hostname}' already exists.",
        )
```

**Key Patterns:**
- ✅ **Atomic Transaction** (`async with db.begin()`)
- ✅ **Flush Before Commit** (`await db.flush()` to get auto-incremented PK)
- ✅ **Multi-Table Insert** (DeviceNode + AlertEvent in one transaction)
- ✅ **Error Handling** (IntegrityError → HTTP 409 Conflict)
- ✅ **Eager Loading** (selectinload for safe async Pydantic serialization)

---

### **Endpoint 2: GET /devices** — Eager Relationship Loading

**Code Section:**
```python
@app.get("/devices", response_model=list[DeviceRead])
async def list_devices(db: DBSession):
    stmt = (
        select(DeviceNode)
        .options(selectinload(DeviceNode.alerts))
        .order_by(DeviceNode.id.asc())
    )
    return (await db.execute(stmt)).scalars().all()
```

**Key Patterns:**
- ✅ **selectinload()** for N+1 prevention (single batched `SELECT ... IN (...)` query)
- ✅ **Avoids MissingGreenlet** errors during async Pydantic serialization
- ✅ **Ordering** by device ID for consistent results

---

### **Endpoint 3: PATCH /devices/{device_id}/status** — Transactional State Mutation

**Code Section:**
```python
@app.patch("/devices/{device_id}/status", response_model=DeviceRead)
async def update_device_status(device_id: int, new_status: str, db: DBSession):
    async with db.begin():
        stmt = (
            select(DeviceNode)
            .options(selectinload(DeviceNode.alerts))
            .where(DeviceNode.id == device_id)
        )
        node = (await db.execute(stmt)).scalar_one_or_none()
        if not node:
            raise HTTPException(status_code=404, detail="Device not found")
        
        node.status = new_status
        db.add(
            AlertEvent(
                device_id=node.id,
                severity="WARNING",
                message=f"Status changed to {new_status}",
            )
        )
    return node
```

**Key Patterns:**
- ✅ **Atomic Update** (status mutation + audit alert in one transaction)
- ✅ **Eager Loading** (selectinload for safe async response)
- ✅ **404 Handling** (scalar_one_or_none() with explicit error)

---

## 🧪 Hands-On Curl Walkthrough — Exercise All Three Endpoints

Open a **separate terminal** and run these curl commands while the FastAPI server is running.

### **Exercise 1: Onboard a New Device (201 Created + Initial INFO Alert)**

```bash
curl -X POST http://127.0.0.1:8000/devices \
  -H "Content-Type: application/json" \
  -d '{"hostname": "edge-sw-01", "ip_address": "192.168.10.1"}'
```

**Expected Response:**
```json
{
  "id": 1,
  "hostname": "edge-sw-01",
  "ip_address": "192.168.10.1",
  "status": "ACTIVE",
  "created_at": "2026-12-03T10:30:00+00:00",
  "alerts": [
    {
      "id": 1,
      "severity": "INFO",
      "message": "Device edge-sw-01 onboarded"
    }
  ]
}
```

**What Happened:**
1. **Transaction opened** with `async with db.begin()`
2. **DeviceNode created** and added to session
3. **db.flush()** called → assigns `node.id = 1` before commit
4. **AlertEvent created** with `device_id=1`
5. **Transaction committed** (both rows inserted atomically)
6. **Re-queried with selectinload()** to load alerts safely for response

---

### **Exercise 2: Trigger IntegrityError → 409 Conflict**

Run the **exact same POST** to trigger a duplicate hostname error:

```bash
curl -X POST http://127.0.0.1:8000/devices \
  -H "Content-Type: application/json" \
  -d '{"hostname": "edge-sw-01", "ip_address": "192.168.10.1"}'
```

**Expected Response:**
```json
{
  "detail": "Hostname 'edge-sw-01' already exists."
}
```

**HTTP Status:** `409 Conflict`

**What Happened:**
1. **Transaction opened**
2. **INSERT attempted** → Unique constraint violation
3. **IntegrityError raised** by SQLAlchemy
4. **Transaction rolled back atomically** (zero partial writes)
5. **HTTPException caught** and returned as 409 response

---

### **Exercise 3: List All Devices with Eagerly Loaded Alerts**

```bash
curl http://127.0.0.1:8000/devices
```

**Expected Response:**
```json
[
  {
    "id": 1,
    "hostname": "edge-sw-01",
    "ip_address": "192.168.10.1",
    "status": "ACTIVE",
    "created_at": "2026-12-03T10:30:00+00:00",
    "alerts": [
      {
        "id": 1,
        "severity": "INFO",
        "message": "Device edge-sw-01 onboarded"
      }
    ]
  }
]
```

**What Happened:**
1. **SELECT device_nodes** fetched 1 device
2. **selectinload() triggers** a **single batched query** `SELECT ... WHERE device_id IN (1)`
3. **No N+1 queries** (not 2 queries total; one for devices + one for all associated alerts)
4. **No MissingGreenlet errors** (relationship safely loaded before Pydantic serialization)

---

### **Exercise 4: Transition Device to MAINTENANCE Status (200 OK + Appended WARNING Alert)**

```bash
curl -X PATCH "http://127.0.0.1:8000/devices/1/status?new_status=MAINTENANCE"
```

**Expected Response:**
```json
{
  "id": 1,
  "hostname": "edge-sw-01",
  "ip_address": "192.168.10.1",
  "status": "MAINTENANCE",
  "created_at": "2026-12-03T10:30:00+00:00",
  "alerts": [
    {
      "id": 1,
      "severity": "INFO",
      "message": "Device edge-sw-01 onboarded"
    },
    {
      "id": 2,
      "severity": "WARNING",
      "message": "Status changed to MAINTENANCE"
    }
  ]
}
```

**What Happened:**
1. **Transaction opened** with `async with db.begin()`
2. **Device fetched** with selectinload()
3. **node.status mutated** to "MAINTENANCE"
4. **AlertEvent created** (severity="WARNING")
5. **Transaction committed** (both mutations atomic)
6. **Response includes both old + new alerts**

---

### **Exercise 5 (Bonus): Try Invalid Device ID (404 Not Found)**

```bash
curl -X PATCH "http://127.0.0.1:8000/devices/999/status?new_status=OFFLINE"
```

**Expected Response:**
```json
{
  "detail": "Device not found"
}
```

**HTTP Status:** `404 Not Found`

**What Happened:**
1. **Query executed** → `scalar_one_or_none()` returns `None`
2. **HTTPException raised** with 404 status
3. **Transaction rolled back** (no partial updates)

---

## 📊 Database State After All Exercises

### **device_nodes Table:**
```
id | hostname    | ip_address   | status      | created_at
---+-------------+--------------+-------------+----------------------------
1  | edge-sw-01  | 192.168.10.1 | MAINTENANCE | 2026-12-03 10:30:00+00:00
```

### **alert_events Table:**
```
id | device_id | severity | message
---+-----------+----------+----------------------------------
1  | 1         | INFO     | Device edge-sw-01 onboarded
2  | 1         | WARNING  | Status changed to MAINTENANCE
```

---

## 🔍 Key Takeaways

| Pattern | Implementation | Benefit |
|---------|----------------|---------|
| **Atomic Transactions** | `async with db.begin()` | All-or-nothing (no partial writes) |
| **Flush Before Commit** | `await db.flush()` | Get auto-incremented PK before transaction end |
| **Multi-Table Writes** | Add both rows in one transaction | Referential integrity guaranteed |
| **N+1 Prevention** | `selectinload()` | 1 batched query instead of N+1 |
| **Async Safe** | Re-query after transaction | Pydantic serialization never triggers MissingGreenlet |
| **Error Handling** | IntegrityError → HTTPException | User-friendly 409/404 responses |

---

## 💡 Database Options

### **SQLite (Default, Zero Setup)**
No configuration needed. Uses `sqlite+aiosqlite:///./netpulse_lab.db`.

### **MySQL 8.0+**
Set environment variable and ensure cryptography installed:

```bash
pip install aiomysql cryptography
export DATABASE_URL="mysql+aiomysql://user:pass@localhost:3306/netpulse_db?charset=utf8mb4"
uvicorn fastapi_sqlalchemy_lab:app --reload
```

**Note:** MySQL 8.0+ requires `cryptography` for `caching_sha2_password` authentication.

### **PostgreSQL (Recommended for Production)**
Install asyncpg and set database URL:

```bash
pip install asyncpg
export DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/netpulse_db"
uvicorn fastapi_sqlalchemy_lab:app --reload
```

---

## 🛠️ Troubleshooting

| Issue | Solution |
|-------|----------|
| **ModuleNotFoundError: No module named 'fastapi'** | Run `pip install -r requirements.txt` |
| **SQLAlchemy: MissingGreenlet error** | Endpoints are already using selectinload() ✅ |
| **IntegrityError not caught** | Ensure `except IntegrityError:` block is present ✅ |
| **404 Not Found returns null** | Check device_id before PATCH (use GET to list) |
| **MySQL 'cryptography' package is required** | Run `pip install cryptography` alongside aiomysql |

---

## 📚 Next Steps

1. **Modify the schema** — Add more fields to DeviceNode (e.g., `location`, `firmware_version`)
2. **Add DELETE endpoint** — Implement cascade delete with transaction wrapper
3. **Add filtering** — Extend GET /devices with query parameters (e.g., `?status=ACTIVE`)
4. **Add pagination** — Implement limit/offset for large device lists
5. **Switch database** — Set `DATABASE_URL` to MySQL or PostgreSQL and re-run

---

**Happy learning!** 🎓

