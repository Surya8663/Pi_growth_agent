
from dataclasses import dataclass
from typing import Mapping

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.models import (
    Campaign,
    PaymentTransaction,
    AttributionLink
)

from backend.app.services.business_data import (
    get_merchant
)

from backend.app.services.attribution_security import (
    AttributionPayload,
    verify_attribution_signature
)

from backend.app.services.trusted_evidence import (
    TrustedPaymentLink,
    verify_payment_link
)


MAX_ATTRIBUTION_WINDOW_SECONDS = 7 * 24 * 60 * 60


# ==================================================
# STRUCTURED ATTRIBUTION RESULTS
# ==================================================

@dataclass(frozen=True)
class AttributionResult:

    transaction_id: str
    merchant_id: str
    campaign_id: str | None
    classification: str
    reason: str
    amount_paise: int


@dataclass(frozen=True)
class AttributionSummary:

    merchant_id: str

    verified_transactions: int
    unattributed_transactions: int
    excluded_transactions: int

    verified_revenue_paise: int
    unattributed_revenue_paise: int
    excluded_amount_paise: int

    campaign_revenue_paise: dict[str, int]


# ==================================================
# ATTRIBUTION CLASSIFICATION
# ==================================================

def classify_payment(
    session: Session,
    merchant_id: str,
    transaction_id: str,
    registry: Mapping[str, TrustedPaymentLink],
    secret_key: bytes | None = None
) -> AttributionResult:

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

    def result(
        classification: str,
        reason: str,
        campaign_id: str | None = None
    ) -> AttributionResult:

        return AttributionResult(
            transaction_id=payment.transaction_id,
            merchant_id=payment.merchant_id,
            campaign_id=campaign_id,
            classification=classification,
            reason=reason,
            amount_paise=payment.amount_paise
        )

    # STEP 1: Validate payment status

    if payment.status != "SETTLED":

        return result(
            "EXCLUDED",
            "PAYMENT_NOT_SETTLED"
        )

    # STEP 2: Detect ambiguous duplicate collections

    settled_order_count = session.scalar(
        select(func.count())
        .select_from(PaymentTransaction)
        .where(
            PaymentTransaction.merchant_id
            == merchant_id,
            PaymentTransaction.order_id
            == payment.order_id,
            PaymentTransaction.status
            == "SETTLED"
        )
    )

    if settled_order_count > 1:

        return result(
            "UNATTRIBUTED",
            "DUPLICATE_SETTLED_ORDER"
        )

    # STEP 3: Retrieve candidate attribution evidence

    link = session.scalar(
        select(AttributionLink).where(
            AttributionLink.transaction_id
            == transaction_id
        )
    )

    if link is None:

        return result(
            "UNATTRIBUTED",
            "NO_ATTRIBUTION_EVIDENCE"
        )

    # STEP 4: Validate campaign ownership

    campaign = session.get(
        Campaign,
        link.campaign_id
    )

    if campaign is None:

        return result(
            "UNATTRIBUTED",
            "CAMPAIGN_NOT_FOUND"
        )

    if campaign.merchant_id != merchant_id:

        return result(
            "UNATTRIBUTED",
            "CROSS_MERCHANT_ATTRIBUTION"
        )

    # STEP 5: Validate attribution window

    if link.expires_at_epoch <= link.issued_at_epoch:

        return result(
            "UNATTRIBUTED",
            "INVALID_ATTRIBUTION_WINDOW"
        )

    window_duration = (
        link.expires_at_epoch
        - link.issued_at_epoch
    )

    if window_duration > MAX_ATTRIBUTION_WINDOW_SECONDS:

        return result(
            "UNATTRIBUTED",
            "ATTRIBUTION_WINDOW_TOO_LONG"
        )

    if payment.created_at_epoch < link.issued_at_epoch:

        return result(
            "UNATTRIBUTED",
            "PAYMENT_BEFORE_EVIDENCE"
        )

    if payment.created_at_epoch >= link.expires_at_epoch:

        return result(
            "UNATTRIBUTED",
            "ATTRIBUTION_EXPIRED"
        )

    # STEP 6: Verify payment-link evidence

    if link.source == "PAYMENT_LINK":

        verified = verify_payment_link(
            registry=registry,
            evidence_reference=link.evidence_reference,
            merchant_id=merchant_id,
            campaign_id=campaign.campaign_id,
            transaction_id=transaction_id
        )

        if not verified:

            return result(
                "UNATTRIBUTED",
                "PAYMENT_LINK_VERIFICATION_FAILED"
            )

        return result(
            "VERIFIED",
            "TRUSTED_PAYMENT_LINK",
            campaign.campaign_id
        )

    # STEP 7: Verify HMAC-signed evidence

    if link.source == "SIGNED_TOKEN":

        if secret_key is None:

            return result(
                "UNATTRIBUTED",
                "SIGNATURE_KEY_UNAVAILABLE"
            )

        payload = AttributionPayload(
            merchant_id=merchant_id,
            campaign_id=campaign.campaign_id,
            transaction_id=transaction_id,
            issued_at_epoch=link.issued_at_epoch,
            expires_at_epoch=link.expires_at_epoch
        )

        verified = verify_attribution_signature(
            payload=payload,
            signature=link.evidence_reference,
            secret_key=secret_key
        )

        if not verified:

            return result(
                "UNATTRIBUTED",
                "INVALID_SIGNATURE"
            )

        return result(
            "VERIFIED",
            "VALID_SIGNED_TOKEN",
            campaign.campaign_id
        )

    # STEP 8: Reject unsupported or weak evidence

    return result(
        "UNATTRIBUTED",
        "UNSUPPORTED_EVIDENCE"
    )


# ==================================================
# MERCHANT-LEVEL CLASSIFICATION
# ==================================================

def classify_merchant_payments(
    session: Session,
    merchant_id: str,
    registry: Mapping[str, TrustedPaymentLink],
    secret_key: bytes | None = None
) -> list[AttributionResult]:

    get_merchant(
        session,
        merchant_id
    )

    statement = (
        select(PaymentTransaction.transaction_id)
        .where(
            PaymentTransaction.merchant_id
            == merchant_id
        )
        .order_by(
            PaymentTransaction.transaction_id
        )
    )

    transaction_ids = session.scalars(
        statement
    ).all()

    results = []

    for transaction_id in transaction_ids:

        classification = classify_payment(
            session=session,
            merchant_id=merchant_id,
            transaction_id=transaction_id,
            registry=registry,
            secret_key=secret_key
        )

        results.append(classification)

    return results


# ==================================================
# FINANCIAL AGGREGATION
# ==================================================

def summarize_attribution(
    session: Session,
    merchant_id: str,
    registry: Mapping[str, TrustedPaymentLink],
    secret_key: bytes | None = None
) -> AttributionSummary:

    results = classify_merchant_payments(
        session=session,
        merchant_id=merchant_id,
        registry=registry,
        secret_key=secret_key
    )

    verified_count = 0
    unattributed_count = 0
    excluded_count = 0

    verified_revenue = 0
    unattributed_revenue = 0
    excluded_amount = 0

    campaign_revenue = {}

    for item in results:

        if item.classification == "VERIFIED":

            verified_count += 1

            verified_revenue += item.amount_paise

            campaign_id = item.campaign_id

            campaign_revenue[campaign_id] = (
                campaign_revenue.get(campaign_id, 0)
                + item.amount_paise
            )

        elif item.classification == "UNATTRIBUTED":

            unattributed_count += 1

            unattributed_revenue += item.amount_paise

        elif item.classification == "EXCLUDED":

            excluded_count += 1

            excluded_amount += item.amount_paise

    return AttributionSummary(
        merchant_id=merchant_id,
        verified_transactions=verified_count,
        unattributed_transactions=unattributed_count,
        excluded_transactions=excluded_count,
        verified_revenue_paise=verified_revenue,
        unattributed_revenue_paise=unattributed_revenue,
        excluded_amount_paise=excluded_amount,
        campaign_revenue_paise=campaign_revenue
    )
