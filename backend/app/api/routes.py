
from datetime import date

from fastapi import APIRouter, HTTPException

from sqlalchemy import select

from backend.app.models import Campaign

from backend.app.api.dependencies import (
    DatabaseSession,
    AuthenticatedMerchant,
    AuthorizedMerchant
)

from backend.app.api.schemas import (
    MerchantResponse,
    CampaignResponse,
    PaymentSummaryResponse,
    AttributionSummaryResponse,
    CampaignIntelligenceResponse
)

from backend.app.services.business_data import (
    get_merchant,
    get_merchant_campaigns,
    get_merchant_payment_summary
)

from backend.app.services.attribution import (
    summarize_attribution
)

from backend.app.services.campaign_intelligence import (
    analyze_campaign,
    validate_reporting_dates
)

from backend.app.services.trusted_evidence import (
    build_synthetic_registry
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Merchant Intelligence"]
)


registry = build_synthetic_registry()


# ==================================================
# MERCHANT ENDPOINTS
# ==================================================

@router.get(
    "/merchants",
    response_model=list[MerchantResponse]
)
def list_merchants(
    session: DatabaseSession,
    current_merchant: AuthenticatedMerchant
):

    try:

        merchant = get_merchant(
            session,
            current_merchant
        )

    except ValueError:

        raise HTTPException(
            status_code=404,
            detail="Merchant not found"
        )

    return [merchant]


@router.get(
    "/merchants/{merchant_id}",
    response_model=MerchantResponse
)
def merchant_details(
    merchant_id: AuthorizedMerchant,
    session: DatabaseSession
):

    try:

        return get_merchant(
            session,
            merchant_id
        )

    except ValueError:

        raise HTTPException(
            status_code=404,
            detail="Merchant not found"
        )


# ==================================================
# CAMPAIGN ENDPOINTS
# ==================================================

@router.get(
    "/merchants/{merchant_id}/campaigns",
    response_model=list[CampaignResponse]
)
def merchant_campaigns(
    merchant_id: AuthorizedMerchant,
    session: DatabaseSession
):

    try:

        return get_merchant_campaigns(
            session,
            merchant_id
        )

    except ValueError:

        raise HTTPException(
            status_code=404,
            detail="Merchant not found"
        )


# ==================================================
# PAYMENT SUMMARY
# ==================================================

@router.get(
    "/merchants/{merchant_id}/payments/summary",
    response_model=PaymentSummaryResponse,
    description=(
        "Payment summary covering all stored dates."
    )
)
def payment_summary(
    merchant_id: AuthorizedMerchant,
    session: DatabaseSession
):

    try:

        return get_merchant_payment_summary(
            session,
            merchant_id
        )

    except ValueError as error:

        if str(error) == "Merchant not found":

            raise HTTPException(
                status_code=404,
                detail="Merchant not found"
            )

        raise HTTPException(
            status_code=409,
            detail="Inconsistent financial records"
        )


# ==================================================
# ATTRIBUTION SUMMARY
# ==================================================

@router.get(
    "/merchants/{merchant_id}/attribution",
    response_model=AttributionSummaryResponse,
    description=(
        "Gross attribution summary covering "
        "all stored dates, before refunds."
    )
)
def attribution_summary(
    merchant_id: AuthorizedMerchant,
    session: DatabaseSession
):

    try:

        return summarize_attribution(
            session=session,
            merchant_id=merchant_id,
            registry=registry
        )

    except ValueError as error:

        if str(error) == "Merchant not found":

            raise HTTPException(
                status_code=404,
                detail="Merchant not found"
            )

        raise HTTPException(
            status_code=409,
            detail="Inconsistent attribution records"
        )


# ==================================================
# CAMPAIGN INTELLIGENCE
# ==================================================

@router.get(
    "/merchants/{merchant_id}/campaigns/"
    "{campaign_id}/intelligence",
    response_model=CampaignIntelligenceResponse
)
def campaign_intelligence(
    merchant_id: AuthorizedMerchant,
    campaign_id: str,
    start_date: date,
    end_date: date,
    refund_as_of: date,
    session: DatabaseSession
):

    # Validate reporting period

    try:

        validate_reporting_dates(
            start_date,
            end_date,
            refund_as_of
        )

        if (end_date - start_date).days >= 90:

            raise ValueError(
                "Reporting period cannot exceed 90 days"
            )

        if refund_as_of == date.max:

            raise ValueError(
                "Refund cutoff date is out of range"
            )

    except (ValueError, TypeError) as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    # Validate campaign ownership

    campaign = session.scalar(
        select(Campaign).where(
            Campaign.campaign_id == campaign_id,
            Campaign.merchant_id == merchant_id
        )
    )

    if campaign is None:

        raise HTTPException(
            status_code=404,
            detail="Campaign not found for merchant"
        )

    # Generate financial report

    try:

        return analyze_campaign(
            session=session,
            merchant_id=merchant_id,
            campaign_id=campaign_id,
            start_date=start_date,
            end_date=end_date,
            refund_as_of=refund_as_of,
            registry=registry
        )

    except ValueError:

        raise HTTPException(
            status_code=409,
            detail=(
                "Campaign report cannot be generated "
                "because financial records are inconsistent"
            )
        )
