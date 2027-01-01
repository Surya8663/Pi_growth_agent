
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATA_DIR = PROJECT_ROOT / "data"

DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_PATH = DATA_DIR / "pi_growth.db"

DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


def create_database_engine(url: str):
    """Create an engine with SQLite foreign-key enforcement."""

    db_engine = create_engine(
        url,
        echo=False
    )

    if db_engine.dialect.name == "sqlite":

        @event.listens_for(db_engine, "connect")
        def enable_foreign_keys(
            dbapi_connection,
            connection_record
        ):
            cursor = dbapi_connection.cursor()

            cursor.execute("PRAGMA foreign_keys=ON")

            cursor.close()

    return db_engine


engine = create_database_engine(DATABASE_URL)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


class Base(DeclarativeBase):
    pass
