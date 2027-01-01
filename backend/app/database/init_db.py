
from backend.app.database.connection import (
    Base,
    engine,
    DATABASE_PATH
)

from backend.app.models import Merchant, Campaign


def init_database():
    """Create registered database tables."""

    Base.metadata.create_all(bind=engine)

    print("Database initialised successfully.")
    print(f"Database location: {DATABASE_PATH}")


if __name__ == "__main__":
    init_database()
