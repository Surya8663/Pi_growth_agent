
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.connection import Base


class PaymentTransaction(Base):

    __tablename__ = "payment_transactions"

    __table_args__ = (
        CheckConstraint(
            "amount_paise > 0",
            name="ck_payment_amount"
        ),
        CheckConstraint(
            "status IN "
            "('INITIATED', 'PENDING', 'FAILED', "
            "'SUCCESS', 'SETTLED')",
            name="ck_payment_status"
        ),
        CheckConstraint(
            "payment_method IN "
            "('UPI', 'CARD', 'WALLET', 'NET_BANKING')",
            name="ck_payment_method"
        ),
        CheckConstraint(
            "created_at_epoch >= 0",
            name="ck_payment_timestamp"
        ),
    )

    transaction_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    merchant_id: Mapped[str] = mapped_column(
        ForeignKey("merchants.merchant_id"),
        nullable=False,
        index=True
    )

    order_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True
    )

    amount_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    payment_method: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True
    )

    created_at_epoch: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True
    )
