from collections.abc import Generator

from pymongo import MongoClient
from pymongo.database import Database

from app.config import MONGODB_DB_NAME, MONGODB_URI


mongo_client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)


def get_client() -> MongoClient:
    return mongo_client


def get_db() -> Database:
    return mongo_client[MONGODB_DB_NAME]


def close_mongo_client() -> None:
    mongo_client.close()


def mongo_dependency() -> Generator[MongoClient, None, None]:
    client = get_client()
    try:
        yield client
    finally:
        client.close()
