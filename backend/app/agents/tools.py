import json

from dataclasses import asdict
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from backend.app.services.business_data import (
    get_merchant,
    get_merchant_campaigns,
    get_merchant_payment_summary,
)

from backend.app.services.campaign_intelligence import (
    analyze_campaign,
    validate_reporting_dates,
)

from backend.app.services.attribution import (
    summarize_attribution,
)

from backend.app.services.trusted_evidence import (
    build_synthetic_registry,
)


# ==========================================
# Tool input schemas
# ==========================================

class EmptyArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CampaignReportArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    campaign_id: str
    start_date: date
    end_date: date
    refund_as_of: date


# ==========================================
# Tool registry
# ==========================================

TOOL_REGISTRY = {
    "list_campaigns": {
        "description": (
            "List all campaigns belonging to the "
            "authenticated merchant."
        ),
        "schema": EmptyArguments,
    },

    "get_campaign_intelligence": {
        "description": (
            "Retrieve campaign performance, verified "
            "payments, refunds, ROAS and contribution "
            "for the specified reporting period."
        ),
        "schema": CampaignReportArguments,
    },

    "get_payment_summary": {
        "description": (
            "Retrieve the authenticated merchant's "
            "all-time payment collections, settled "
            "transactions and refunds."
        ),
        "schema": EmptyArguments,
    },

    "get_attribution_summary": {
        "description": (
            "Retrieve all-time verified and "
            "unattributed payment revenue for the "
            "authenticated merchant."
        ),
        "schema": EmptyArguments,
    },
}


# ==========================================
# JSON serialization
# ==========================================

def json_serializer(value):
    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, date):
        return value.isoformat()

    raise TypeError(
        f"Unsupported data type: {type(value).__name__}"
    )


def serialize_result(result):
    if isinstance(result, BaseModel):
        return result.model_dump(mode="json")

    if isinstance(result, dict):
        data = result
    else:
        data = asdict(result)

    return json.loads(
        json.dumps(
            data,
            default=json_serializer,
        )
    )


# ==========================================
# Tool definitions for the future LLM
# ==========================================

def get_tool_definitions():
    definitions = []

    for name, config in TOOL_REGISTRY.items():
        definitions.append(
            {
                "name": name,
                "description": config["description"],
                "parameters": (
                    config["schema"].model_json_schema()
                ),
            }
        )

    return definitions


# ==========================================
# Merchant-scoped tool execution
# ==========================================

class MerchantTools:

    def __init__(
        self,
        session: Session,
        merchant_id: str,
    ):
        get_merchant(session, merchant_id)

        self._session = session
        self._merchant_id = merchant_id
        self._registry = build_synthetic_registry()

    def list_campaigns(self):
        campaigns = get_merchant_campaigns(
            self._session,
            self._merchant_id,
        )

        return {
            "merchant_id": self._merchant_id,
            "campaigns": [
                {
                    "campaign_id": campaign.campaign_id
                }
                for campaign in campaigns
            ],
        }

    def get_campaign_intelligence(
        self,
        arguments: CampaignReportArguments,
    ):
        validate_reporting_dates(
            arguments.start_date,
            arguments.end_date,
            arguments.refund_as_of,
        )

        reporting_days = (
            arguments.end_date
            - arguments.start_date
        ).days + 1

        if reporting_days > 90:
            raise ValueError(
                "Reporting period cannot exceed 90 days."
            )

        if arguments.refund_as_of == date.max:
            raise ValueError(
                "Unsupported refund cutoff date."
            )

        allowed_campaigns = {
            campaign["campaign_id"]
            for campaign in self.list_campaigns()["campaigns"]
        }

        if arguments.campaign_id not in allowed_campaigns:
            raise ValueError(
                "Campaign not found or inaccessible."
            )

        result = analyze_campaign(
            self._session,
            self._merchant_id,
            arguments.campaign_id,
            arguments.start_date,
            arguments.end_date,
            arguments.refund_as_of,
            self._registry,
        )

        return serialize_result(result)

    def get_payment_summary(self):
        result = get_merchant_payment_summary(
            self._session,
            self._merchant_id,
        )

        return serialize_result(result)

    def get_attribution_summary(self):
        result = summarize_attribution(
            self._session,
            self._merchant_id,
            self._registry,
        )

        return serialize_result(result)

    def execute(
        self,
        tool_name: str,
        arguments: dict,
    ):
        if tool_name not in TOOL_REGISTRY:
            raise ValueError(
                "Unknown or unsupported tool."
            )

        schema = TOOL_REGISTRY[tool_name]["schema"]

        validated_arguments = schema.model_validate(
            arguments
        )

        if tool_name == "list_campaigns":
            return self.list_campaigns()

        if tool_name == "get_campaign_intelligence":
            return self.get_campaign_intelligence(
                validated_arguments
            )

        if tool_name == "get_payment_summary":
            return self.get_payment_summary()

        if tool_name == "get_attribution_summary":
            return self.get_attribution_summary()

        raise ValueError(
            "Tool execution is not supported."
        )