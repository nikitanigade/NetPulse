import os

from dotenv import load_dotenv


load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "netpulse_db")
DEVICES_COLLECTION = os.getenv("DEVICES_COLLECTION", "devices")
ALERTS_COLLECTION = os.getenv("ALERTS_COLLECTION", "alerts")
MONGO_AUTO_INIT = os.getenv("MONGO_AUTO_INIT", "false").lower() in {"1", "true", "yes", "on"}
REPOSITORY_BACKEND = os.getenv("REPOSITORY_BACKEND", "memory").lower()

# SQLAlchemy async database URL
# Examples:
#   SQLite (async): sqlite+aiosqlite:///./netpulse.db
#   PostgreSQL: postgresql+asyncpg://user:password@localhost:5432/netpulse_db
#   MySQL: mysql+aiomysql://user:password@localhost:3306/netpulse_db
SQLALCHEMY_DATABASE_URL = os.getenv(
    "SQLALCHEMY_DATABASE_URL",
    "sqlite+aiosqlite:///./netpulse.db"
)
SQLALCHEMY_AUTO_INIT = os.getenv("SQLALCHEMY_AUTO_INIT", "false").lower() in {"1", "true", "yes", "on"}
