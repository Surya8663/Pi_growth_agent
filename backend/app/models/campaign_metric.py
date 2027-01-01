
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    UniqueConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.connection import Base


class CampaignMetric(Base):

    __tablename__ = "campaign_metrics"

    __table_args__ = (
        UniqueConstraint(
            "campaign_id",
            "metric_date",
            name="uq_campaign_metric_date"
        ),
        CheckConstraint(
            "impressions >= 0",
            name="ck_metric_impressions"
        ),
        CheckConstraint(
            "clicks >= 0 AND clicks <= impressions",
            name="ck_metric_clicks"
        ),
        CheckConstraint(
            "leads >= 0",
            name="ck_metric_leads"
        ),
        CheckConstraint(
            "spend_paise >= 0",
            name="ck_metric_spend"
        ),
    )

    metric_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    campaign_id: Mapped[str] = mapped_column(
        ForeignKey("campaigns.campaign_id"),
        nullable=False,
        index=True
    )

    metric_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    impressions: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    clicks: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    leads: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    spend_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )
