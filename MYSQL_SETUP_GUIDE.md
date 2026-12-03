# MySQL 8.0+ Setup Guide for NetPulse

This guide provides step-by-step instructions for setting up MySQL 8.0+ with SQLAlchemy async (aiomysql) in the NetPulse project.

## Why MySQL 8.0+ Requires 'cryptography'

MySQL 8.0 changed its default authentication method to `caching_sha2_password`. This is more secure than the older `mysql_native_password` but requires the `cryptography` package for aiomysql to work.

**Without `cryptography`**, you'll get:
```
RuntimeError: 'cryptography' package is required for sha256_password or caching_sha2_password auth methods
```

**Solution**: Always install together:
```bash
pip install aiomysql cryptography
```

## Step 1: Install Required Packages

### Install All SQLAlchemy Drivers and MySQL Dependencies
```bash
# For MySQL 8.0+ (includes cryptography for authentication)
pip install aiomysql cryptography

# For PostgreSQL (alternative)
pip install asyncpg

# Or install all at once
pip install -r requirements.txt aiomysql cryptography
```

### Verify Installation
```bash
python -c "import aiomysql; import cryptography; print('✓ aiomysql and cryptography installed')"
```

## Step 2: Start MySQL

### Option A: Docker (Fastest for Labs & Development)

#### Prerequisites
- Docker installed: `docker --version`

#### Start MySQL 8.0 Container
```bash
docker run -d \
  --name netpulse-mysql \
  -e MYSQL_ROOT_PASSWORD=rootpass \
  -e MYSQL_DATABASE=netpulse_db \
  -e MYSQL_USER=netpulse_user \
  -e MYSQL_PASSWORD=netpulse_pass \
  -p 3306:3306 \
  mysql:8.0 \
  --character-set-server=utf8mb4 \
  --collation-server=utf8mb4_unicode_ci
```

**What this does:**
- `-d` - Run in background
- `--name netpulse-mysql` - Container name for easy reference
- `-e MYSQL_ROOT_PASSWORD=rootpass` - Root password
- `-e MYSQL_DATABASE=netpulse_db` - Creates database automatically
- `-e MYSQL_USER=netpulse_user` - Creates user automatically
- `-e MYSQL_PASSWORD=netpulse_pass` - User password
- `-p 3306:3306` - Maps port 3306 to host
- `--character-set-server=utf8mb4` - UTF-8 support for emojis, international chars
- `--collation-server=utf8mb4_unicode_ci` - UTF-8 collation

#### Verify Container is Healthy
```bash
# Check if container is running
docker ps | grep netpulse-mysql

# Wait for MySQL to be ready (10-20 seconds)
# Repeat until it shows "healthy" or connection succeeds
docker exec -it netpulse-mysql mysqladmin ping -h localhost -u root -prootpass
```

Expected output: `mysqld is alive`

### Option B: Existing Local MySQL Server

#### Using mysql CLI
```bash
mysql -u root -p -e "
  CREATE DATABASE IF NOT EXISTS netpulse_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  CREATE USER IF NOT EXISTS 'netpulse_user'@'localhost' IDENTIFIED BY 'netpulse_pass';
  GRANT ALL PRIVILEGES ON netpulse_db.* TO 'netpulse_user'@'localhost';
  FLUSH PRIVILEGES;
"
```

Prompted for password - enter your MySQL root password.

#### Verify User & Database
```bash
mysql -u netpulse_user -pnetpulse_pass -e "SELECT DATABASE(); SELECT VERSION();"
```

Expected output:
```
DATABASE()
netpulse_db
VERSION()
8.0.xx-...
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

**For Docker MySQL:**
```env
SQLALCHEMY_DATABASE_URL=mysql+aiomysql://netpulse_user:netpulse_pass@127.0.0.1:3306/netpulse_db?charset=utf8mb4
SQLALCHEMY_AUTO_INIT=true
```

**For Localhost MySQL:**
```env
SQLALCHEMY_DATABASE_URL=mysql+aiomysql://netpulse_user:netpulse_pass@localhost:3306/netpulse_db?charset=utf8mb4
SQLALCHEMY_AUTO_INIT=true
```

**For Remote MySQL Server:**
```env
SQLALCHEMY_DATABASE_URL=mysql+aiomysql://netpulse_user:netpulse_pass@your-mysql-host.com:3306/netpulse_db?charset=utf8mb4
SQLALCHEMY_AUTO_INIT=true
```

### URL Components Explained
```
mysql+aiomysql://user:password@host:port/database?charset=utf8mb4
├─ mysql+aiomysql  = async MySQL driver
├─ user:password    = credentials (netpulse_user:netpulse_pass)
├─ host:port        = MySQL server location (127.0.0.1:3306)
├─ database         = database name (netpulse_db)
└─ charset=utf8mb4  = UTF-8 encoding
```

## Step 4: Verify Connectivity

### Quick Smoke Test (Linux/macOS/WSL)
```bash
# Test SQLAlchemy + aiomysql connection
python -c "
import asyncio, os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def check():
    url = os.environ.get('SQLALCHEMY_DATABASE_URL', 
        'mysql+aiomysql://netpulse_user:netpulse_pass@127.0.0.1:3306/netpulse_db?charset=utf8mb4')
    eng = create_async_engine(url)
    try:
        async with eng.connect() as c:
            version = (await c.execute(text('SELECT VERSION()'))).scalar()
            print(f'✓ MySQL Connected -> {version}')
    except Exception as e:
        print(f'✗ Connection failed: {e}')
    finally:
        await eng.dispose()

asyncio.run(check())
"
```

### Quick Smoke Test (Windows PowerShell)
```powershell
$env:SQLALCHEMY_DATABASE_URL="mysql+aiomysql://netpulse_user:netpulse_pass@127.0.0.1:3306/netpulse_db?charset=utf8mb4"

python -c "
import asyncio, os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def check():
    eng = create_async_engine(os.environ['SQLALCHEMY_DATABASE_URL'])
    async with eng.connect() as c:
        print('MySQL Connected ->', (await c.execute(text('SELECT VERSION()'))).scalar())
    await eng.dispose()

asyncio.run(check())
"
```

Expected output:
```
✓ MySQL Connected -> 8.0.35-0ubuntu0.20.04.1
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
    "device_id": "TEST-MYSQL-01",
    "name": "MySQL Test Device",
    "device_type": "router",
    "ip_address": "10.0.0.1",
    "status": "online"
  }'

# Expected response:
# {
#   "device_id": "TEST-MYSQL-01",
#   "name": "MySQL Test Device",
#   "device_type": "router",
#   "ip_address": "10.0.0.1",
#   "status": "online"
# }
```

## Troubleshooting

### "RuntimeError: 'cryptography' package is required"

**Cause:** MySQL 8.0 uses `caching_sha2_password` authentication.

**Fix:**
```bash
# Install cryptography
pip install cryptography

# Verify
python -c "import cryptography; print('✓ cryptography installed')"
```

### "Cannot connect to MySQL server on '127.0.0.1' (111)"

**Cause:** MySQL is not running or port is wrong.

**Fix:**
```bash
# Check if MySQL container is running (Docker)
docker ps | grep netpulse-mysql
docker logs netpulse-mysql

# Or check if service is running (Local)
ps aux | grep mysqld

# Or try connecting manually
mysql -u netpulse_user -pnetpulse_pass -h 127.0.0.1 -e "SELECT 1"
```

### "Access denied for user 'netpulse_user'@'localhost'"

**Cause:** Wrong credentials in DATABASE_URL.

**Fix:**
```bash
# Check .env
grep SQLALCHEMY_DATABASE_URL .env

# Verify user exists in MySQL
mysql -u root -prootpass -e "SELECT user, host FROM mysql.user WHERE user='netpulse_user';"

# Reset user password
mysql -u root -prootpass -e "
  ALTER USER 'netpulse_user'@'localhost' IDENTIFIED BY 'netpulse_pass';
  FLUSH PRIVILEGES;
"
```

### "No module named 'aiomysql'"

**Fix:**
```bash
pip install aiomysql cryptography
```

### Database is empty after restart

**Cause:** `SQLALCHEMY_AUTO_INIT=false` and tables weren't manually initialized.

**Fix:**
```bash
# Option 1: Enable auto-init
SQLALCHEMY_AUTO_INIT=true

# Option 2: Run initialization script
python scripts/init_sqlalchemy.py

# Option 3: Manually create tables
python -c "
import asyncio
from app.db.init_sqlalchemy import create_tables
asyncio.run(create_tables())
"
```

## Common Database URLs

### SQLite (default - no server needed)
```
sqlite+aiosqlite:///./netpulse.db
```

### MySQL 8.0+ (Docker)
```
mysql+aiomysql://netpulse_user:netpulse_pass@127.0.0.1:3306/netpulse_db?charset=utf8mb4
```

### MySQL 8.0+ (Localhost)
```
mysql+aiomysql://netpulse_user:netpulse_pass@localhost:3306/netpulse_db?charset=utf8mb4
```

### PostgreSQL (recommended for production)
```
postgresql+asyncpg://user:password@localhost:5432/netpulse_db
```

## Performance Tips for MySQL

### 1. Use connection pooling (default in SQLAlchemy)
Already configured in `app/db/sqlalchemy.py`

### 2. Enable query caching (MySQL 5.7 only, not 8.0+)
MySQL 8.0 removed query cache for performance reasons.

### 3. Use indexes
Already created on:
- `device_id` (unique)
- `status` (for filtering)
- `timestamp` (for sorting)
- `(device_id, timestamp)` (composite for alerts)

### 4. Regular backups
```bash
# Backup database
mysqldump -u netpulse_user -pnetpulse_pass netpulse_db > netpulse_backup.sql

# Restore from backup
mysql -u netpulse_user -pnetpulse_pass netpulse_db < netpulse_backup.sql
```

## Production Deployment Checklist

- [ ] Use strong password (not `netpulse_pass`)
- [ ] Configure MySQL remote backups
- [ ] Enable SSL/TLS connections
- [ ] Set `SQLALCHEMY_DATABASE_URL` via secrets manager (not .env)
- [ ] Enable slow query logging
- [ ] Monitor CPU/memory usage
- [ ] Set up automated backups
- [ ] Use PostgreSQL or dedicated MySQL service (AWS RDS, etc.)

## Cleanup & Reset

### Stop Docker Container
```bash
# Stop (doesn't delete data)
docker stop netpulse-mysql

# Start again
docker start netpulse-mysql

# Remove container completely (deletes data)
docker rm netpulse-mysql
```

### Reset Local MySQL Database
```bash
mysql -u root -prootpass -e "
  DROP DATABASE netpulse_db;
  CREATE DATABASE netpulse_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
"
```

## Next Steps

1. ✅ Install packages: `pip install aiomysql cryptography`
2. ✅ Start MySQL: Docker or local server
3. ✅ Configure `.env`: Set `SQLALCHEMY_DATABASE_URL`
4. ✅ Verify: Run smoke test
5. ✅ Initialize: Run `python scripts/init_sqlalchemy.py`
6. ✅ Start server: `uvicorn app.main:app --reload`
7. ✅ Test API: `curl http://localhost:8000/health`

## Resources

- [aiomysql Documentation](https://github.com/aio-libs/aiomysql)
- [SQLAlchemy Async MySQL](https://docs.sqlalchemy.org/en/20/dialects/mysql.html#aio-aiomysql)
- [MySQL 8.0 Authentication](https://dev.mysql.com/doc/refman/8.0/en/server-system-variables.html#sysvar_default_authentication_plugin)
- [cryptography Library](https://cryptography.io/)

## Need Help?

1. Check this guide: MySQL 8.0+ Setup Guide
2. Read: `SQLALCHEMY_ASYNC_GUIDE.md`
3. Review: `SQLALCHEMY_SETUP_GUIDE.md`
4. Run demo: `python scripts/init_sqlalchemy.py`
5. Run tests: `pytest tests/test_sqlalchemy_repository.py -v`
