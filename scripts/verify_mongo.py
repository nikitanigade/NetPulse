import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.collections import ensure_indexes
from app.db.mongo import close_mongo_client, get_db


def main() -> None:
    db = get_db()
    db.command("ping")
    ensure_indexes(db)

    devices = db["devices"]
    alerts = db["alerts"]
    print("collections:", db.list_collection_names())
    print("device indexes:", devices.index_information())
    print("alert indexes:", alerts.index_information())


if __name__ == "__main__":
    try:
        main()
    finally:
        close_mongo_client()
