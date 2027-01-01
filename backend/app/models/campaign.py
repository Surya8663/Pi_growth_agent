
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.connection import Base


class Campaign(Base):

    __tablename__ = "campaigns"

    __table_args__ = (
        CheckConstraint(
            "daily_budget_paise >= 0",
            name="ck_campaign_budget_nonnegative"
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'PAUSED', 'COMPLETED')",
            name="ck_campaign_status"
        ),
    )

    campaign_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True
    )

    merchant_id: Mapped[str] = mapped_column(
        ForeignKey("merchants.merchant_id"),
        nullable=False,
        index=True
    )

    campaign_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    platform: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    daily_budget_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
