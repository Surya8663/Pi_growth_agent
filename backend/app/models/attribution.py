
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.connection import Base


class AttributionLink(Base):

    __tablename__ = "attribution_links"

    __table_args__ = (
        CheckConstraint(
            "source IN "
            "('PAYMENT_LINK', 'SIGNED_TOKEN', 'UTM')",
            name="ck_attribution_source"
        ),
        CheckConstraint(
            "expires_at_epoch > issued_at_epoch",
            name="ck_attribution_expiry"
        ),
        CheckConstraint(
            "issued_at_epoch >= 0",
            name="ck_attribution_timestamp"
        ),
    )

    attribution_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    campaign_id: Mapped[str] = mapped_column(
        ForeignKey("campaigns.campaign_id"),
        nullable=False,
        index=True
    )

    transaction_id: Mapped[str] = mapped_column(
        ForeignKey(
            "payment_transactions.transaction_id"
        ),
        nullable=False,
        unique=True
    )

    source: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    evidence_reference: Mapped[str] = mapped_column(
        String(128),
        nullable=False
    )

    issued_at_epoch: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    expires_at_epoch: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )
