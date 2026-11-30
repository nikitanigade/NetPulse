from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import MONGO_AUTO_INIT
from app.db.collections import ensure_indexes
from app.db.mongo import close_mongo_client, get_db
from app.routes.devices import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    if MONGO_AUTO_INIT:
        db = get_db()
        db.command("ping")
        ensure_indexes(db)
    try:
        yield
    finally:
        close_mongo_client()


app = FastAPI(title="NetPulse", lifespan=lifespan)
app.include_router(router)
