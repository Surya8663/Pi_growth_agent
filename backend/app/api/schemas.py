
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class ResponseSchema(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )


class HealthResponse(ResponseSchema):

    status: str
    service: str
    version: str
    mode: str


class MerchantResponse(ResponseSchema):

    merchant_id: str
    business_name: str
    business_category: str
    city: str


class CampaignResponse(ResponseSchema):

    campaign_id: str
    merchant_id: str
    campaign_name: str
    platform: str
    daily_budget_paise: int
    status: str


class PaymentSummaryResponse(ResponseSchema):

    merchant_id: str
    settled_transactions: int
    paid_orders: int
    gross_collections_paise: int
    successful_refunds_paise: int
    pending_refunds_paise: int
    net_collections_paise: int
    failed_transactions: int
    pending_transactions: int


class AttributionSummaryResponse(ResponseSchema):

    merchant_id: str

    verified_transactions: int
    unattributed_transactions: int
    excluded_transactions: int

    verified_revenue_paise: int
    unattributed_revenue_paise: int
    excluded_amount_paise: int

    campaign_revenue_paise: dict[str, int]


class ProfitabilityResponse(ResponseSchema):

    gross_collected_revenue: Decimal
    net_revenue: Decimal
    cogs: Decimal
    payment_fees: Decimal
    fulfilment_cost: Decimal
    ad_spend: Decimal

    contribution_before_ads: Decimal
    contribution_after_ads: Decimal

    contribution_margin_pct: Decimal | None

    gross_roas: Decimal | None
    net_roas: Decimal | None
    break_even_roas: Decimal | None


class CampaignIntelligenceResponse(ResponseSchema):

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

    profitability: ProfitabilityResponse | None

    profitability_status: str

    warnings: tuple[str, ...]
