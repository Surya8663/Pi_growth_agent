
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.connection import Base


class MerchantCostProfile(Base):

    __tablename__ = "merchant_cost_profiles"

    __table_args__ = (
        CheckConstraint(
            "cogs_bps BETWEEN 0 AND 10000",
            name="ck_cost_cogs_bps"
        ),
        CheckConstraint(
            "payment_fee_bps BETWEEN 0 AND 10000",
            name="ck_cost_payment_fee_bps"
        ),
        CheckConstraint(
            "fulfilment_cost_paise >= 0",
            name="ck_cost_fulfilment"
        ),
    )

    merchant_id: Mapped[str] = mapped_column(
        ForeignKey("merchants.merchant_id"),
        primary_key=True
    )

    cogs_bps: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    payment_fee_bps: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    fulfilment_cost_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )
