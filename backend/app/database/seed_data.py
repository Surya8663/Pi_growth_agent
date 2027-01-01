
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    engine,
    SessionLocal
)

from backend.app.models import (
    Merchant,
    Campaign,
    MerchantCostProfile,
    CampaignMetric,
    PaymentTransaction,
    Refund,
    AttributionLink
)

from backend.app.services.money import rupees_to_paise


# ==================================================
# SECTION A: CONFIGURATION AND HELPER FUNCTIONS
# ==================================================

BASE_DATE = date(2026, 12, 1)

ATTRIBUTION_WINDOW_SECONDS = 7 * 24 * 60 * 60


def money(value: str) -> int:
    """Convert a synthetic rupee amount to integer paise."""

    return rupees_to_paise(Decimal(value))


def timestamp(day_offset: int, hour: int = 12) -> int:
    """Generate a deterministic UTC timestamp."""

    base = datetime(
        2026, 12, 1,
        tzinfo=timezone.utc
    )

    result = base + timedelta(
        days=day_offset,
        hours=hour
    )

    return int(result.timestamp())


def insert_if_missing(
    session: Session,
    model,
    primary_key,
    **values
):
    """Insert a record only if its primary key is absent."""

    existing = session.get(model, primary_key)

    if existing is None:

        record = model(**values)

        session.add(record)

        session.flush()

        return record

    return existing


# ==================================================
# SECTION B: MERCHANTS AND COST PROFILES
# ==================================================

def seed_merchants(session: Session):

    merchants = [
        ("M001", "Meera's Wellness Studio", "Beauty"),
        ("M002", "Aarav's Apparel", "Fashion"),
        ("M003", "Vikram's Kitchen", "Food")
    ]

    for merchant_id, name, category in merchants:

        insert_if_missing(
            session,
            Merchant,
            merchant_id,
            merchant_id=merchant_id,
            business_name=name,
            business_category=category,
            city="Bengaluru",
            created_at=datetime(
                2026, 12, 1,
                tzinfo=timezone.utc
            )
        )


def seed_cost_profiles(session: Session):

    profiles = [
        ("M001", 3000, 100, "50"),
        ("M002", 8000, 200, "100"),
        ("M003", 4500, 50, "30")
    ]

    for merchant_id, cogs, fee, fulfilment in profiles:

        insert_if_missing(
            session,
            MerchantCostProfile,
            merchant_id,
            merchant_id=merchant_id,
            cogs_bps=cogs,
            payment_fee_bps=fee,
            fulfilment_cost_paise=money(fulfilment)
        )


# ==================================================
# SECTION C: ADVERTISING CAMPAIGNS
# ==================================================

def seed_campaigns(session: Session):

    campaigns = [
        ("C001", "M001", "Premium Facial", "500"),
        ("C002", "M001", "Hair Spa", "500"),
        ("C003", "M002", "Festive Fashion", "500"),
        ("C004", "M002", "Clearance Sale", "400"),
        ("C005", "M003", "Weekend Special", "300"),
        ("C006", "M003", "Lunch Combo", "300")
    ]

    for campaign_id, merchant_id, name, budget in campaigns:

        insert_if_missing(
            session,
            Campaign,
            campaign_id,
            campaign_id=campaign_id,
            merchant_id=merchant_id,
            campaign_name=name,
            platform="META",
            daily_budget_paise=money(budget),
            status="ACTIVE",
            created_at=datetime(
                2026, 12, 1,
                tzinfo=timezone.utc
            )
        )


# ==================================================
# SECTION D: HISTORICAL CAMPAIGN METRICS
# ==================================================

def seed_campaign_metrics(session: Session):

    configurations = [
        ("C001", 3000, 150, 15, 200),
        ("C002", 4000, 100, 8, 200),
        ("C003", 5000, 250, 25, 200),
        ("C004", 3500, 120, 10, 150),
        ("C005", 2000, 80, 8, 100),
        ("C006", 2500, 125, 12, 100)
    ]

    for campaign_id, impressions, clicks, leads, spend in configurations:

        for day in range(7):

            metric_date = BASE_DATE + timedelta(days=day)

            existing = session.scalar(
                select(CampaignMetric).where(
                    CampaignMetric.campaign_id == campaign_id,
                    CampaignMetric.metric_date == metric_date
                )
            )

            if existing is not None:
                continue

            metric = CampaignMetric(
                campaign_id=campaign_id,
                metric_date=metric_date,
                impressions=impressions + day * 100,
                clicks=clicks + day * 5,
                leads=leads + day,
                spend_paise=money(str(spend))
            )

            session.add(metric)

            session.flush()


# ==================================================
# SECTION E: PAYMENT TRANSACTIONS
# ==================================================

def seed_payments(session: Session):

    configurations = [
        ("C001", "M001", 12, "1500"),
        ("C002", "M001", 3, "600"),
        ("C003", "M002", 10, "1500"),
        ("C004", "M002", 6, "1000"),
        ("C005", "M003", 8, "400"),
        ("C006", "M003", 15, "350")
    ]

    for campaign_id, merchant_id, count, amount in configurations:

        for index in range(1, count + 1):

            transaction_id = f"TXN-{campaign_id}-{index:03d}"

            insert_if_missing(
                session,
                PaymentTransaction,
                transaction_id,
                transaction_id=transaction_id,
                merchant_id=merchant_id,
                order_id=f"ORD-{campaign_id}-{index:03d}",
                amount_paise=money(amount),
                payment_method="UPI",
                status="SETTLED",
                created_at_epoch=timestamp(index % 7)
            )

    additional_payments = [
        (
            "TXN-FAILED-001",
            "M001",
            "ORD-C001-001",
            "1500",
            "FAILED"
        ),
        (
            "TXN-PENDING-001",
            "M002",
            "ORD-PENDING-001",
            "2000",
            "PENDING"
        ),
        (
            "TXN-UNATTRIBUTED-001",
            "M003",
            "ORD-UNATTRIBUTED-001",
            "750",
            "SETTLED"
        ),
        (
            "TXN-UNATTRIBUTED-002",
            "M003",
            "ORD-UNATTRIBUTED-002",
            "500",
            "SETTLED"
        )
    ]

    for txn_id, merchant_id, order_id, amount, status in additional_payments:

        insert_if_missing(
            session,
            PaymentTransaction,
            txn_id,
            transaction_id=txn_id,
            merchant_id=merchant_id,
            order_id=order_id,
            amount_paise=money(amount),
            payment_method="UPI",
            status=status,
            created_at_epoch=timestamp(3, 9)
        )


# ==================================================
# SECTION F: REFUND RECORDS
# ==================================================

def seed_refunds(session: Session):

    refunds = [
        (
            "REF001",
            "TXN-C003-001",
            "500",
            "SUCCESS"
        ),
        (
            "REF002",
            "TXN-C003-002",
            "1500",
            "SUCCESS"
        ),
        (
            "REF003",
            "TXN-C004-001",
            "1000",
            "SUCCESS"
        ),
        (
            "REF004",
            "TXN-C004-002",
            "1000",
            "SUCCESS"
        ),
        (
            "REF005",
            "TXN-C004-003",
            "500",
            "SUCCESS"
        ),
        (
            "REF006",
            "TXN-C004-003",
            "200",
            "SUCCESS"
        ),
        (
            "REF007",
            "TXN-C003-003",
            "300",
            "PENDING"
        ),
        (
            "REF008",
            "TXN-C002-001",
            "200",
            "FAILED"
        )
    ]

    for refund_id, txn_id, amount, status in refunds:

        insert_if_missing(
            session,
            Refund,
            refund_id,
            refund_id=refund_id,
            transaction_id=txn_id,
            amount_paise=money(amount),
            status=status,
            created_at_epoch=timestamp(7)
        )


# ==================================================
# SECTION G: ATTRIBUTION RECORDS AND EDGE CASES
# ==================================================

def seed_attributions(session: Session):

    campaign_counts = [
        ("C001", 12),
        ("C002", 3),
        ("C003", 10),
        ("C004", 6),
        ("C005", 8),
        ("C006", 15)
    ]

    for campaign_id, count in campaign_counts:

        for index in range(1, count + 1):

            txn_id = f"TXN-{campaign_id}-{index:03d}"

            payment = session.get(
                PaymentTransaction,
                txn_id
            )

            source = "PAYMENT_LINK"

            mapped_campaign = campaign_id

            issued_at = payment.created_at_epoch - 3600

            expires_at = (
                issued_at + ATTRIBUTION_WINDOW_SECONDS
            )

            # Deliberate attribution edge cases

            if campaign_id == "C005":

                # Weak attribution evidence
                if index == 1:
                    source = "UTM"

                # Expired attribution window
                elif index == 2:
                    issued_at -= 8 * 24 * 60 * 60

                    expires_at = (
                        issued_at
                        + ATTRIBUTION_WINDOW_SECONDS
                    )

                # Cross-merchant attribution
                elif index == 3:
                    mapped_campaign = "C001"

                # Missing attribution record
                elif index == 4:
                    continue

                # Unverified signed token
                elif index == 5:
                    source = "SIGNED_TOKEN"

            attribution_id = (
                f"ATT-{campaign_id}-{index:03d}"
            )

            insert_if_missing(
                session,
                AttributionLink,
                attribution_id,
                attribution_id=attribution_id,
                campaign_id=mapped_campaign,
                transaction_id=txn_id,
                source=source,
                evidence_reference=(
                    f"SYNTHETIC-{campaign_id}-{index:03d}"
                ),
                issued_at_epoch=issued_at,
                expires_at_epoch=expires_at
            )

    # Failed payment with candidate attribution evidence

    insert_if_missing(
        session,
        AttributionLink,
        "ATT-FAILED-001",
        attribution_id="ATT-FAILED-001",
        campaign_id="C001",
        transaction_id="TXN-FAILED-001",
        source="PAYMENT_LINK",
        evidence_reference="SYNTHETIC-FAILED-001",
        issued_at_epoch=timestamp(3, 8),
        expires_at_epoch=(
            timestamp(3, 8)
            + ATTRIBUTION_WINDOW_SECONDS
        )
    )


# ==================================================
# SECTION H: ORCHESTRATION AND DATABASE SUMMARY
# ==================================================

def seed_database(session: Session):
    """Populate the database with deterministic synthetic data."""

    seed_merchants(session)

    seed_cost_profiles(session)

    seed_campaigns(session)

    seed_campaign_metrics(session)

    seed_payments(session)

    seed_refunds(session)

    seed_attributions(session)


def get_dataset_summary(session: Session) -> dict:

    models = {
        "merchants": Merchant,
        "cost_profiles": MerchantCostProfile,
        "campaigns": Campaign,
        "campaign_metrics": CampaignMetric,
        "payments": PaymentTransaction,
        "refunds": Refund,
        "attributions": AttributionLink
    }

    summary = {}

    for name, model in models.items():

        count = session.scalar(
            select(func.count()).select_from(model)
        )

        summary[name] = count

    return summary


def main():

    Base.metadata.create_all(engine)

    with SessionLocal.begin() as session:

        seed_database(session)

        summary = get_dataset_summary(session)

    print("Synthetic dataset created successfully.")

    print("-" * 40)

    for name, count in summary.items():

        print(f"{name:25} {count}")

    print("-" * 40)


if __name__ == "__main__":
    main()
