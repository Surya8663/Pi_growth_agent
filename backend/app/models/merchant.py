
from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.connection import Base


class Merchant(Base):

    __tablename__ = "merchants"

    merchant_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True
    )

    business_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    business_category: Mapped[str] = mapped_column(
        String(80),
        nullable=False
    )

    city: Mapped[str] = mapped_column(
        String(80),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
