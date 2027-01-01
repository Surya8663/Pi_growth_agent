
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.connection import Base


class Refund(Base):

    __tablename__ = "refunds"

    __table_args__ = (
        CheckConstraint(
            "amount_paise > 0",
            name="ck_refund_amount"
        ),
        CheckConstraint(
            "status IN "
            "('PENDING', 'SUCCESS', 'FAILED')",
            name="ck_refund_status"
        ),
        CheckConstraint(
            "created_at_epoch >= 0",
            name="ck_refund_timestamp"
        ),
    )

    refund_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    transaction_id: Mapped[str] = mapped_column(
        ForeignKey(
            "payment_transactions.transaction_id"
        ),
        nullable=False,
        index=True
    )

    amount_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    created_at_epoch: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )
