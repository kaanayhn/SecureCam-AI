from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import bindparam, create_engine, func, inspect, select, update
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.orm import sessionmaker

from app.database.models import Base, Event, EventReceipt, UTCDateTime


def _upgrade_receipts(connection: Connection) -> None:
    columns = inspect(connection).get_columns("event_receipts")
    if any(column["name"] == "recorded_at" for column in columns):
        return
    connection.exec_driver_sql("ALTER TABLE event_receipts ADD COLUMN recorded_at DATETIME")
    event_time = select(Event.created_at).where(Event.id == EventReceipt.id).scalar_subquery()
    upgrade_time = bindparam("upgrade_time", type_=UTCDateTime())
    connection.execute(
        update(EventReceipt).values(recorded_at=func.coalesce(event_time, upgrade_time)),
        {"upgrade_time": datetime.now(UTC)},
    )
    connection.exec_driver_sql(
        "CREATE INDEX IF NOT EXISTS ix_event_receipts_recorded_at ON event_receipts (recorded_at)"
    )


class Database:
    def __init__(self, database_url: str) -> None:
        url = make_url(database_url)
        if url.drivername not in ("sqlite", "sqlite+pysqlite") or url.query:
            raise ValueError("DATABASE_URL must identify a local SQLite database")
        if not url.database or url.database == ":memory:":
            raise ValueError("DATABASE_URL must identify a SQLite file")
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 5})
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
        try:
            with self.engine.begin() as connection:
                # Serialize startup and include SQLite DDL in the transaction.
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                Base.metadata.create_all(connection)
                _upgrade_receipts(connection)
        except Exception:
            self.engine.dispose()
            raise

    def close(self) -> None:
        self.engine.dispose()
