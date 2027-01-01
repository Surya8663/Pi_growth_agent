
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


@dataclass(frozen=True)
class TrustedPaymentLink:

    evidence_reference: str
    merchant_id: str
    campaign_id: str
    transaction_id: str


def build_synthetic_registry() -> Mapping[
    str, TrustedPaymentLink
]:

    registry = {}

    configurations = [
        ("M001", "C001", 12),
        ("M001", "C002", 3),
        ("M002", "C003", 10),
        ("M002", "C004", 6),
        ("M003", "C005", 8),
        ("M003", "C006", 15)
    ]

    for merchant_id, campaign_id, count in configurations:

        for index in range(1, count + 1):

            if campaign_id == "C005":

                # UTM-only evidence
                if index == 1:
                    continue

                # Missing attribution evidence
                if index == 4:
                    continue

                # Unverified signed token
                if index == 5:
                    continue

            reference = (
                f"SYNTHETIC-{campaign_id}-{index:03d}"
            )

            transaction_id = (
                f"TXN-{campaign_id}-{index:03d}"
            )

            registry[reference] = TrustedPaymentLink(
                evidence_reference=reference,
                merchant_id=merchant_id,
                campaign_id=campaign_id,
                transaction_id=transaction_id
            )

    # A genuine link can still have a failed payment.
    # Payment status must be checked independently.

    registry["SYNTHETIC-FAILED-001"] = (
        TrustedPaymentLink(
            evidence_reference="SYNTHETIC-FAILED-001",
            merchant_id="M001",
            campaign_id="C001",
            transaction_id="TXN-FAILED-001"
        )
    )

    return MappingProxyType(registry)


def verify_payment_link(
    registry: Mapping[str, TrustedPaymentLink],
    evidence_reference: str,
    merchant_id: str,
    campaign_id: str,
    transaction_id: str
) -> bool:

    trusted_link = registry.get(
        evidence_reference
    )

    if trusted_link is None:
        return False

    return (
        trusted_link.evidence_reference
        == evidence_reference

        and trusted_link.merchant_id
        == merchant_id

        and trusted_link.campaign_id
        == campaign_id

        and trusted_link.transaction_id
        == transaction_id
    )
