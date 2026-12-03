# PostgreSQL Setup Guide for NetPulse

This guide provides step-by-step instructions for setting up PostgreSQL with SQLAlchemy async (asyncpg) in the NetPulse project.

## Why PostgreSQL for Production?

PostgreSQL is excellent for production NetPulse deployments because:

✅ **Performance** - asyncpg is the fastest async Python database driver  
✅ **Reliability** - ACID compliance and data integrity  
✅ **Features** - JSON support, full-text search, arrays, ranges  
✅ **Scalability** - Replication, partitioning, connection pooling  
✅ **Cost** - Open source, runs on any infrastructure  

## Step 1: Install Required Packages

### Install PostgreSQL Driver for SQLAlchemy
```bash
# For PostgreSQL async support
pip install asyncpg

# Or install all at once
pip install -r requirements.txt asyncpg
```

### Verify Installation
```bash
python -c "import asyncpg; print('✓ asyncpg installed')"
```

## Step 2: Start PostgreSQL

### Option A: Docker (Fastest for Labs & Development)

#### Prerequisites
- Docker installed: `docker --version`

#### Start PostgreSQL 15 Container
```bash
docker run -d \
  --name netpulse-postgres \
  -e POSTGRES_DB=netpulse_db \
  -e POSTGRES_USER=netpulse_user \
  -e POSTGRES_PASSWORD=netpulse_pass \
  -p 5432:5432 \
  -v netpulse_pgdata:/var/lib/postgresql/data \
  postgres:15-alpine
```

**What this does:**
- `-d` - Run in background
- `--name netpulse-postgres` - Container name for easy reference
- `-e POSTGRES_DB=netpulse_db` - Creates database automatically
- `-e POSTGRES_USER=netpulse_user` - Creates user automatically
- `-e POSTGRES_PASSWORD=netpulse_pass` - User password
- `-p 5432:5432` - Maps port 5432 to host
- `-v netpulse_pgdata:/var/lib/postgresql/data` - Persistent storage
- `postgres:15-alpine` - Lightweight PostgreSQL 15

#### Verify Container is Healthy
```bash
# Check if container is running
docker ps | grep netpulse-postgres

# Wait for PostgreSQL to be ready (5-10 seconds)
docker exec -it netpulse-postgres pg_isready -U netpulse_user -d netpulse_db
```

Expected output: `accepting connections`

### Option B: Existing Local PostgreSQL Server

#### Using psql CLI
```bash
psql -U postgres -c "
  CREATE DATABASE netpulse_db ENCODING 'UTF8' LC_COLLATE 'C' LC_CTYPE 'C';
  CREATE USER netpulse_user WITH PASSWORD 'netpulse_pass';
  ALTER ROLE netpulse_user SET client_encoding TO 'utf8';
  ALTER ROLE netpulse_user SET default_transaction_isolation TO 'read committed';
  ALTER ROLE netpulse_user SET default_transaction_deferrable TO on;
  ALTER ROLE netpulse_user SET default_time_zone TO 'UTC';
  GRANT ALL PRIVILEGES ON DATABASE netpulse_db TO netpulse_user;
"
```

Prompted for password - enter your PostgreSQL admin password.

#### Verify User & Database
```bash
psql -U netpulse_user -d netpulse_db -c "SELECT version();"
```

Expected output:
```
PostgreSQL 15.x on ...
```

## Step 3: Configure Environment

### Create `.env` File
```bash
# Copy from example
cp .env.example .env

# Edit .env
nano .env  # or vim, code, etc.
```

### Set Database URL in `.env`

**For Docker PostgreSQL:**
```env
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://netpulse_user:netpulse_pass@127.0.0.1:5432/netpulse_db
SQLALCHEMY_AUTO_INIT=true
```

**For Localhost PostgreSQL:**
```env
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://netpulse_user:netpulse_pass@localhost:5432/netpulse_db
SQLALCHEMY_AUTO_INIT=true
```

**For Remote PostgreSQL Server (AWS RDS, etc.):**
```env
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://netpulse_user:netpulse_pass@your-postgres-host.rds.amazonaws.com:5432/netpulse_db?sslmode=require
SQLALCHEMY_AUTO_INIT=true
```

### URL Components Explained
```
postgresql+asyncpg://user:password@host:port/database
├─ postgresql+asyncpg = async PostgreSQL driver
├─ user:password       = credentials (netpulse_user:netpulse_pass)
├─ host:port           = PostgreSQL server (127.0.0.1:5432)
└─ database            = database name (netpulse_db)
```

## Step 4: Verify Connectivity

### Quick Smoke Test (Linux/macOS/WSL)
```bash
# Test SQLAlchemy + asyncpg connection
python -c "
import asyncio, os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def check():
    url = os.environ.get('SQLALCHEMY_DATABASE_URL', 
        'postgresql+asyncpg://netpulse_user:netpulse_pass@127.0.0.1:5432/netpulse_db')
    eng = create_async_engine(url)
    try:
        async with eng.connect() as c:
            version = (await c.execute(text('SELECT version()'))).scalar()
            print(f'✓ PostgreSQL Connected -> {version[:50]}...')
    except Exception as e:
        print(f'✗ Connection failed: {e}')
    finally:
        await eng.dispose()

asyncio.run(check())
"
```

### Quick Smoke Test (Windows PowerShell)
```powershell
$env:SQLALCHEMY_DATABASE_URL="postgresql+asyncpg://netpulse_user:netpulse_pass@127.0.0.1:5432/netpulse_db"

python -c "
import asyncio, os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def check():
    eng = create_async_engine(os.environ['SQLALCHEMY_DATABASE_URL'])
    async with eng.connect() as c:
        print('PostgreSQL Connected ->', (await c.execute(text('SELECT version()'))).scalar()[:40])
    await eng.dispose()

asyncio.run(check())
"
```

Expected output:
```
✓ PostgreSQL Connected -> PostgreSQL 15.x on x86_64-...
```

## Step 5: Initialize Database & Run Server

### Auto-Initialize Tables (Recommended)
```bash
# Edit .env
SQLALCHEMY_AUTO_INIT=true

# Start server (tables auto-created on startup)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Manual Table Initialization
```bash
# Edit .env
SQLALCHEMY_AUTO_INIT=false

# Initialize tables manually
python scripts/init_sqlalchemy.py

# Then start server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Step 6: Verify Server is Running

### Check API Health
```bash
curl http://localhost:8000/health
# Expected: {"status": "ok"}

# Or open in browser
open http://localhost:8000/docs
```

### Create a Test Device via API
```bash
curl -X POST http://localhost:8000/devices \
  -H "Content-Type: application/json" \
  -d '{
    "device_id": "TEST-PG-01",
    "name": "PostgreSQL Test Device",
    "device_type": "switch",
    "ip_address": "10.0.0.2",
    "status": "online"
  }'

# Expected response:
# {
#   "device_id": "TEST-PG-01",
#   "name": "PostgreSQL Test Device",
#   "device_type": "switch",
#   "ip_address": "10.0.0.2",
#   "status": "online"
# }
```

## Troubleshooting

### "Cannot connect to PostgreSQL server"

**Cause:** PostgreSQL is not running or port is wrong.

**Fix:**
```bash
# Check if PostgreSQL container is running (Docker)
docker ps | grep netpulse-postgres
docker logs netpulse-postgres

# Or check if service is running (Local)
ps aux | grep postgres

# Or try connecting manually
psql -U netpulse_user -d netpulse_db -h 127.0.0.1 -c "SELECT 1"
```

### "FATAL: role 'netpulse_user' does not exist"

**Cause:** User was not created in PostgreSQL.

**Fix:**
```bash
# Create user and database
psql -U postgres -c "
  CREATE USER netpulse_user WITH PASSWORD 'netpulse_pass';
  CREATE DATABASE netpulse_db OWNER netpulse_user ENCODING 'UTF8';
"
```

### "No module named 'asyncpg'"

**Fix:**
```bash
pip install asyncpg
```

### "FATAL: Ident authentication failed for user"

**Cause:** PostgreSQL expects system user authentication (local).

**Fix:**
Use TCP connection instead:
```env
# Instead of localhost, use 127.0.0.1
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://netpulse_user:netpulse_pass@127.0.0.1:5432/netpulse_db
```

## Connection Pooling & Performance

### Default Settings (Good for most cases)
Already configured in `app/db/sqlalchemy.py`:
- Pool size: 10 connections
- Overflow: 20 additional connections
- Pool pre-ping: Checks connection health before reuse

### For High-Concurrency Applications
```python
# In app/db/sqlalchemy.py, modify:
engine = create_async_engine(
    SQLALCHEMY_DATABASE_URL,
    echo=False,
    poolclass=AsyncAdaptedQueuePool,
    pool_size=20,          # Increase from 10
    max_overflow=40,       # Increase from 20
    pool_pre_ping=True,    # Health checks
    pool_recycle=3600,     # Recycle connections after 1 hour
)
```

## Common Database URLs

### SQLite (default - no server)
```
sqlite+aiosqlite:///./netpulse.db
```

### MySQL 8.0+ (requires aiomysql)
```
mysql+aiomysql://netpulse_user:netpulse_pass@127.0.0.1:3306/netpulse_db?charset=utf8mb4
```

### PostgreSQL (recommended for production)
```
postgresql+asyncpg://user:password@localhost:5432/netpulse_db
```

### PostgreSQL with SSL (recommended for remote)
```
postgresql+asyncpg://user:password@your-host.rds.amazonaws.com:5432/netpulse_db?sslmode=require
```

## Backup & Restore

### Backup Database
```bash
# Using pg_dump
pg_dump -U netpulse_user -d netpulse_db -F custom > netpulse_backup.dump

# Or plain SQL
pg_dump -U netpulse_user -d netpulse_db > netpulse_backup.sql
```

### Restore Database
```bash
# From custom dump
pg_restore -U netpulse_user -d netpulse_db netpulse_backup.dump

# From plain SQL
psql -U netpulse_user -d netpulse_db < netpulse_backup.sql
```

## Production Deployment Checklist

- [ ] Use strong password (not `netpulse_pass`)
- [ ] Enable SSL/TLS connections
- [ ] Set `SQLALCHEMY_DATABASE_URL` via secrets manager (not .env)
- [ ] Configure automated backups
- [ ] Enable slow query logging
- [ ] Monitor CPU/memory usage
- [ ] Set up connection pooling properly
- [ ] Use managed PostgreSQL (AWS RDS, Heroku, etc.)
- [ ] Enable read replicas for high availability
- [ ] Set up monitoring and alerting

## Monitoring Queries

### Check Database Size
```bash
psql -U netpulse_user -d netpulse_db -c "
  SELECT 
    schemaname, 
    tablename, 
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
  FROM pg_tables 
  WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
  ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
"
```

### Check Active Connections
```bash
psql -U netpulse_user -d netpulse_db -c "
  SELECT pid, usename, query, state FROM pg_stat_activity WHERE datname='netpulse_db';
"
```

### Check Index Usage
```bash
psql -U netpulse_user -d netpulse_db -c "
  SELECT schemaname, tablename, indexname, idx_scan 
  FROM pg_stat_user_indexes 
  WHERE idx_scan = 0;
"
```

## Cleanup & Reset

### Stop Docker Container
```bash
# Stop (doesn't delete data)
docker stop netpulse-postgres

# Start again
docker start netpulse-postgres

# Remove container completely (deletes data)
docker rm netpulse-postgres
```

### Reset Local PostgreSQL Database
```bash
psql -U postgres -c "
  DROP DATABASE IF EXISTS netpulse_db;
  CREATE DATABASE netpulse_db OWNER netpulse_user ENCODING 'UTF8';
"
```

## Next Steps

1. ✅ Install packages: `pip install asyncpg`
2. ✅ Start PostgreSQL: Docker or local server
3. ✅ Configure `.env`: Set `SQLALCHEMY_DATABASE_URL`
4. ✅ Verify: Run smoke test
5. ✅ Initialize: Run `python scripts/init_sqlalchemy.py`
6. ✅ Start server: `uvicorn app.main:app --reload`
7. ✅ Test API: `curl http://localhost:8000/health`

## Resources

- [asyncpg Documentation](https://magicstack.github.io/asyncpg/current/)
- [SQLAlchemy PostgreSQL](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [AWS RDS for PostgreSQL](https://aws.amazon.com/rds/postgresql/)
- [DigitalOcean Managed Databases](https://www.digitalocean.com/products/managed-databases-postgresql)

## Comparison: SQLite vs MySQL vs PostgreSQL

| Feature | SQLite | MySQL 8.0+ | PostgreSQL |
|---------|--------|-----------|------------|
| **Setup** | No server | Docker/Local | Docker/Local |
| **Performance** | ⭐ Fast | ⭐⭐⭐ Very Fast | ⭐⭐⭐⭐ Fastest (asyncpg) |
| **Scalability** | Single file | Good | Excellent |
| **Reliability** | Good | Very Good | Excellent |
| **Features** | Basic | Good | Excellent (JSON, Arrays, etc.) |
| **Best Use** | Development | Production | Production (recommended) |
| **Cost** | Free | Free | Free |

## Need Help?

1. Check this guide: PostgreSQL Setup Guide
2. Read: `SQLALCHEMY_ASYNC_GUIDE.md`
3. Review: `SQLALCHEMY_SETUP_GUIDE.md`
4. Run demo: `python scripts/init_sqlalchemy.py`
5. Run tests: `pytest tests/test_sqlalchemy_repository.py -v`
