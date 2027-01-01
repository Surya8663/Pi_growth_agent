
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select, func, distinct
from sqlalchemy.orm import Session

from backend.app.models import (
    Merchant,
    MerchantCostProfile,
    Campaign,
    CampaignMetric,
    PaymentTransaction,
    Refund
)


@dataclass(frozen=True)
class CampaignPerformance:

    campaign_id: str
    campaign_name: str
    impressions: int
    clicks: int
    leads: int
    spend_paise: int
    days_available: int


@dataclass(frozen=True)
class MerchantPaymentSummary:

    merchant_id: str
    settled_transactions: int
    paid_orders: int
    gross_collections_paise: int
    successful_refunds_paise: int
    pending_refunds_paise: int
    net_collections_paise: int
    failed_transactions: int
    pending_transactions: int


def get_merchant(
    session: Session,
    merchant_id: str
) -> Merchant:

    merchant = session.get(Merchant, merchant_id)

    if merchant is None:
        raise ValueError("Merchant not found")

    return merchant


def get_cost_profile(
    session: Session,
    merchant_id: str
) -> MerchantCostProfile | None:

    get_merchant(session, merchant_id)

    return session.get(
        MerchantCostProfile,
        merchant_id
    )


def get_merchant_campaigns(
    session: Session,
    merchant_id: str
) -> list[Campaign]:

    get_merchant(session, merchant_id)

    statement = (
        select(Campaign)
        .where(
            Campaign.merchant_id == merchant_id
        )
        .order_by(Campaign.campaign_id)
    )

    return list(
        session.scalars(statement).all()
    )


def get_campaign_performance(
    session: Session,
    merchant_id: str,
    campaign_id: str,
    start_date: date,
    end_date: date
) -> CampaignPerformance:

    if start_date > end_date:
        raise ValueError("Invalid date range")

    campaign = session.scalar(
        select(Campaign).where(
            Campaign.campaign_id == campaign_id,
            Campaign.merchant_id == merchant_id
        )
    )

    if campaign is None:
        raise ValueError("Campaign not found for merchant")

    statement = select(
        func.coalesce(
            func.sum(CampaignMetric.impressions), 0
        ),
        func.coalesce(
            func.sum(CampaignMetric.clicks), 0
        ),
        func.coalesce(
            func.sum(CampaignMetric.leads), 0
        ),
        func.coalesce(
            func.sum(CampaignMetric.spend_paise), 0
        ),
        func.count(CampaignMetric.metric_id)
    ).where(
        CampaignMetric.campaign_id == campaign_id,
        CampaignMetric.metric_date >= start_date,
        CampaignMetric.metric_date <= end_date
    )

    row = session.execute(statement).one()

    return CampaignPerformance(
        campaign_id=campaign.campaign_id,
        campaign_name=campaign.campaign_name,
        impressions=row[0],
        clicks=row[1],
        leads=row[2],
        spend_paise=row[3],
        days_available=row[4]
    )


def get_merchant_payment_summary(
    session: Session,
    merchant_id: str
) -> MerchantPaymentSummary:

    get_merchant(session, merchant_id)

    payment_statement = select(
        func.count(PaymentTransaction.transaction_id),
        func.count(
            distinct(PaymentTransaction.order_id)
        ),
        func.coalesce(
            func.sum(PaymentTransaction.amount_paise), 0
        )
    ).where(
        PaymentTransaction.merchant_id == merchant_id,
        PaymentTransaction.status == "SETTLED"
    )

    settled_count, paid_orders, gross = (
        session.execute(payment_statement).one()
    )

    refund_statement = (
        select(
            Refund.status,
            func.sum(Refund.amount_paise)
        )
        .join(
            PaymentTransaction,
            Refund.transaction_id
            == PaymentTransaction.transaction_id
        )
        .where(
            PaymentTransaction.merchant_id == merchant_id,
            PaymentTransaction.status == "SETTLED"
        )
        .group_by(Refund.status)
    )

    refund_totals = {
        status: amount
        for status, amount
        in session.execute(refund_statement)
    }

    successful_refunds = refund_totals.get(
        "SUCCESS", 0
    )

    pending_refunds = refund_totals.get(
        "PENDING", 0
    )

    if successful_refunds > gross:
        raise ValueError(
            "Successful refunds exceed gross collections"
        )

    status_statement = (
        select(
            PaymentTransaction.status,
            func.count(
                PaymentTransaction.transaction_id
            )
        )
        .where(
            PaymentTransaction.merchant_id == merchant_id
        )
        .group_by(PaymentTransaction.status)
    )

    status_counts = {
        status: count
        for status, count
        in session.execute(status_statement)
    }

    return MerchantPaymentSummary(
        merchant_id=merchant_id,
        settled_transactions=settled_count,
        paid_orders=paid_orders,
        gross_collections_paise=gross,
        successful_refunds_paise=successful_refunds,
        pending_refunds_paise=pending_refunds,
        net_collections_paise=gross - successful_refunds,
        failed_transactions=status_counts.get("FAILED", 0),
        pending_transactions=status_counts.get("PENDING", 0)
    )
