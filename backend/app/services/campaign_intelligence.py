
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Mapping

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    Campaign,
    CampaignMetric,
    MerchantCostProfile,
    PaymentTransaction,
    Refund
)

from backend.app.services.attribution import (
    classify_merchant_payments
)

from backend.app.services.trusted_evidence import (
    TrustedPaymentLink
)

from backend.app.services.money import (
    paise_to_rupees
)

from backend.app.services.metrics import (
    calculate_ctr,
    calculate_cpc,
    calculate_cpl,
    calculate_cpa
)

from backend.app.services.profitability import (
    ProfitabilityResult,
    calculate_profitability
)


# ==================================================
# STRUCTURED CAMPAIGN REPORT
# ==================================================

@dataclass(frozen=True)
class CampaignIntelligence:

    merchant_id: str
    campaign_id: str
    campaign_name: str

    start_date: date
    end_date: date
    refund_as_of: date

    impressions: int
    clicks: int
    leads: int
    verified_paid_orders: int

    ad_spend: Decimal
    gross_collections: Decimal
    successful_refunds: Decimal
    pending_refunds: Decimal

    ctr: Decimal | None
    cpc: Decimal | None
    cpl: Decimal | None
    cpa: Decimal | None

    profitability: ProfitabilityResult | None

    profitability_status: str

    warnings: tuple[str, ...]


# ==================================================
# DATE UTILITIES
# ==================================================

def start_of_day_epoch(value: date) -> int:

    timestamp = datetime.combine(
        value,
        time.min,
        tzinfo=timezone.utc
    )

    return int(timestamp.timestamp())


def validate_reporting_dates(
    start_date: date,
    end_date: date,
    refund_as_of: date
) -> None:

    for value in [
        start_date,
        end_date,
        refund_as_of
    ]:

        if type(value) is not date:

            raise TypeError(
                "Reporting dates must be date objects"
            )

    if start_date > end_date:

        raise ValueError(
            "Start date cannot be after end date"
        )

    if refund_as_of < end_date:

        raise ValueError(
            "Refund cutoff cannot precede report end date"
        )


# ==================================================
# CAMPAIGN INTELLIGENCE ENGINE
# ==================================================

def analyze_campaign(
    session: Session,
    merchant_id: str,
    campaign_id: str,
    start_date: date,
    end_date: date,
    refund_as_of: date,
    registry: Mapping[str, TrustedPaymentLink],
    secret_key: bytes | None = None
) -> CampaignIntelligence:

    validate_reporting_dates(
        start_date,
        end_date,
        refund_as_of
    )

    warnings = []

    # STEP 1: Validate campaign ownership

    campaign = session.scalar(
        select(Campaign).where(
            Campaign.campaign_id == campaign_id,
            Campaign.merchant_id == merchant_id
        )
    )

    if campaign is None:

        raise ValueError(
            "Campaign not found for merchant"
        )

    # STEP 2: Retrieve advertising metrics

    metric_rows = session.scalars(
        select(CampaignMetric).where(
            CampaignMetric.campaign_id == campaign_id,
            CampaignMetric.metric_date >= start_date,
            CampaignMetric.metric_date <= end_date
        )
    ).all()

    impressions = sum(
        row.impressions for row in metric_rows
    )

    clicks = sum(
        row.clicks for row in metric_rows
    )

    leads = sum(
        row.leads for row in metric_rows
    )

    spend_paise = sum(
        row.spend_paise for row in metric_rows
    )

    expected_days = (
        end_date - start_date
    ).days + 1

    metrics_complete = (
        len(metric_rows) == expected_days
    )

    if not metric_rows:

        warnings.append(
            "NO_CAMPAIGN_METRICS"
        )

    elif not metrics_complete:

        warnings.append(
            "INCOMPLETE_CAMPAIGN_METRICS"
        )

    # STEP 3: Retrieve verified attribution

    attribution_results = classify_merchant_payments(
        session=session,
        merchant_id=merchant_id,
        registry=registry,
        secret_key=secret_key
    )

    verified_ids = [
        item.transaction_id
        for item in attribution_results
        if item.classification == "VERIFIED"
        and item.campaign_id == campaign_id
    ]

    # STEP 4: Apply payment reporting window

    start_epoch = start_of_day_epoch(
        start_date
    )

    end_epoch = start_of_day_epoch(
        end_date + timedelta(days=1)
    )

    refund_cutoff_epoch = start_of_day_epoch(
        refund_as_of + timedelta(days=1)
    )

    payments = session.scalars(
        select(PaymentTransaction).where(
            PaymentTransaction.transaction_id.in_(
                verified_ids
            ),
            PaymentTransaction.merchant_id
            == merchant_id,
            PaymentTransaction.created_at_epoch
            >= start_epoch,
            PaymentTransaction.created_at_epoch
            < end_epoch,
            PaymentTransaction.status == "SETTLED"
        )
    ).all()

    gross_paise = sum(
        payment.amount_paise
        for payment in payments
    )

    paid_orders = len({
        payment.order_id
        for payment in payments
    })

    # STEP 5: Retrieve and validate refunds

    payment_ids = [
        payment.transaction_id
        for payment in payments
    ]

    refund_rows = session.scalars(
        select(Refund).where(
            Refund.transaction_id.in_(
                payment_ids
            ),
            Refund.created_at_epoch
            < refund_cutoff_epoch
        )
    ).all()

    refunds_by_transaction = {}

    for refund in refund_rows:

        refunds_by_transaction.setdefault(
            refund.transaction_id,
            []
        ).append(refund)

    successful_refund_paise = 0

    pending_refund_paise = 0

    for payment in payments:

        related_refunds = (
            refunds_by_transaction.get(
                payment.transaction_id,
                []
            )
        )

        successful = sum(
            refund.amount_paise
            for refund in related_refunds
            if refund.status == "SUCCESS"
        )

        pending = sum(
            refund.amount_paise
            for refund in related_refunds
            if refund.status == "PENDING"
        )

        if successful + pending > payment.amount_paise:

            raise ValueError(
                "Refund records exceed payment amount: "
                + payment.transaction_id
            )

        if any(
            refund.created_at_epoch
            < payment.created_at_epoch
            for refund in related_refunds
        ):

            raise ValueError(
                "Refund predates payment: "
                + payment.transaction_id
            )

        successful_refund_paise += successful

        pending_refund_paise += pending

    if pending_refund_paise > 0:

        warnings.append(
            "PENDING_REFUNDS_MAY_CHANGE_REVENUE"
        )

    # STEP 6: Convert currency units

    ad_spend = paise_to_rupees(
        spend_paise
    )

    gross_collections = paise_to_rupees(
        gross_paise
    )

    successful_refunds = paise_to_rupees(
        successful_refund_paise
    )

    pending_refunds = paise_to_rupees(
        pending_refund_paise
    )

    # STEP 7: Calculate advertising KPIs

    ctr = calculate_ctr(
        clicks,
        impressions
    )

    cpc = calculate_cpc(
        ad_spend,
        clicks
    )

    cpl = calculate_cpl(
        ad_spend,
        leads
    )

    cpa = calculate_cpa(
        ad_spend,
        paid_orders
    )

    # Incomplete advertising data makes
    # the period-level KPIs unreliable.

    if not metrics_complete:

        ctr = None
        cpc = None
        cpl = None
        cpa = None

    # STEP 8: Retrieve merchant cost profile

    cost_profile = session.get(
        MerchantCostProfile,
        merchant_id
    )

    profitability = None

    profitability_status = (
        "INSUFFICIENT_DATA"
    )

    if cost_profile is None:

        warnings.append(
            "MISSING_COST_PROFILE"
        )

    # STEP 9: Calculate financial performance

    if (
        cost_profile is not None
        and metrics_complete
    ):

        cogs_pct = (
            Decimal(cost_profile.cogs_bps)
            / Decimal("100")
        )

        payment_fee_pct = (
            Decimal(cost_profile.payment_fee_bps)
            / Decimal("100")
        )

        fulfilment_cost = paise_to_rupees(
            cost_profile.fulfilment_cost_paise
            * paid_orders
        )

        profitability = calculate_profitability(
            gross_order_value=gross_collections,
            discounts=Decimal("0"),
            refunds=successful_refunds,
            ad_spend=ad_spend,
            cogs_pct=cogs_pct,
            payment_fee_pct=payment_fee_pct,
            fulfilment_cost=fulfilment_cost
        )

        contribution = (
            profitability.contribution_after_ads
        )

        if contribution > 0:

            profitability_status = (
                "POSITIVE_CONTRIBUTION"
            )

        elif contribution < 0:

            profitability_status = (
                "NEGATIVE_CONTRIBUTION"
            )

        else:

            profitability_status = (
                "BREAK_EVEN"
            )

    # STEP 10: Attach financial assumptions

    warnings.append(
        "SYNTHETIC_COST_ASSUMPTIONS"
    )

    warnings.append(
        "ATTRIBUTION_NOT_CAUSAL_INCREMENTALITY"
    )

    warnings.append(
        "CURRENT_STATUS_HISTORICAL_ESTIMATE"
    )

    if ad_spend == Decimal("0"):

        warnings.append(
            "ZERO_AD_SPEND"
        )

    # STEP 11: Return structured report

    return CampaignIntelligence(
        merchant_id=merchant_id,
        campaign_id=campaign_id,
        campaign_name=campaign.campaign_name,
        start_date=start_date,
        end_date=end_date,
        refund_as_of=refund_as_of,
        impressions=impressions,
        clicks=clicks,
        leads=leads,
        verified_paid_orders=paid_orders,
        ad_spend=ad_spend,
        gross_collections=gross_collections,
        successful_refunds=successful_refunds,
        pending_refunds=pending_refunds,
        ctr=ctr,
        cpc=cpc,
        cpl=cpl,
        cpa=cpa,
        profitability=profitability,
        profitability_status=profitability_status,
        warnings=tuple(warnings)
    )


# ==================================================
# MERCHANT-LEVEL CAMPAIGN ANALYSIS
# ==================================================

def analyze_merchant_campaigns(
    session: Session,
    merchant_id: str,
    start_date: date,
    end_date: date,
    refund_as_of: date,
    registry: Mapping[str, TrustedPaymentLink],
    secret_key: bytes | None = None
) -> list[CampaignIntelligence]:

    from backend.app.services.business_data import (
        get_merchant
    )

    validate_reporting_dates(
        start_date,
        end_date,
        refund_as_of
    )

    get_merchant(
        session,
        merchant_id
    )

    campaigns = session.scalars(
        select(Campaign)
        .where(
            Campaign.merchant_id == merchant_id
        )
        .order_by(
            Campaign.campaign_id
        )
    ).all()

    reports = []

    for campaign in campaigns:

        report = analyze_campaign(
            session=session,
            merchant_id=merchant_id,
            campaign_id=campaign.campaign_id,
            start_date=start_date,
            end_date=end_date,
            refund_as_of=refund_as_of,
            registry=registry,
            secret_key=secret_key
        )

        reports.append(report)

    return reports
