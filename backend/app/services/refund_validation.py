
from dataclasses import dataclass

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.models import (
    PaymentTransaction,
    Refund
)


@dataclass(frozen=True)
class RefundBalance:

    transaction_id: str
    original_amount_paise: int
    successful_refunds_paise: int
    pending_refunds_paise: int
    net_collections_paise: int
    available_refund_paise: int


def get_refund_balance(
    session: Session,
    merchant_id: str,
    transaction_id: str
) -> RefundBalance:

    payment = session.scalar(
        select(PaymentTransaction).where(
            PaymentTransaction.transaction_id
            == transaction_id,
            PaymentTransaction.merchant_id
            == merchant_id
        )
    )

    if payment is None:
        raise ValueError(
            "Transaction not found for merchant"
        )

    if payment.status != "SETTLED":
        raise ValueError(
            "Payment must be settled"
        )

    statement = (
        select(
            Refund.status,
            func.sum(Refund.amount_paise)
        )
        .where(
            Refund.transaction_id == transaction_id
        )
        .group_by(Refund.status)
    )

    totals = {
        status: amount
        for status, amount
        in session.execute(statement)
    }

    successful = totals.get("SUCCESS", 0)

    pending = totals.get("PENDING", 0)

    original = payment.amount_paise

    if successful + pending > original:
        raise ValueError(
            "Refund records exceed original payment amount"
        )

    return RefundBalance(
        transaction_id=transaction_id,
        original_amount_paise=original,
        successful_refunds_paise=successful,
        pending_refunds_paise=pending,
        net_collections_paise=original - successful,
        available_refund_paise=original - successful - pending
    )


def validate_refund_request(
    session: Session,
    merchant_id: str,
    transaction_id: str,
    requested_amount_paise: int
) -> RefundBalance:

    if type(requested_amount_paise) is not int:
        raise TypeError(
            "Refund amount must be integer paise"
        )

    if requested_amount_paise <= 0:
        raise ValueError(
            "Refund amount must be positive"
        )

    balance = get_refund_balance(
        session,
        merchant_id,
        transaction_id
    )

    if requested_amount_paise > balance.available_refund_paise:
        raise ValueError(
            "Requested refund exceeds available balance"
        )

    return balance
