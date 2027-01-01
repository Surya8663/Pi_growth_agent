
import pytest

from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    create_database_engine
)

from backend.app.database.seed_data import (
    seed_database
)

from backend.app.models import Refund

from backend.app.services.refund_validation import (
    get_refund_balance,
    validate_refund_request
)


@pytest.fixture
def session():

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(engine)

    try:
        with Session(engine) as db:

            seed_database(db)

            db.commit()

            yield db

    finally:
        engine.dispose()


def test_partial_refund_balance(session):

    balance = get_refund_balance(
        session,
        "M002",
        "TXN-C004-003"
    )

    assert balance.original_amount_paise == 100000

    assert balance.successful_refunds_paise == 70000

    assert balance.net_collections_paise == 30000

    assert balance.available_refund_paise == 30000


def test_full_refund_balance(session):

    balance = get_refund_balance(
        session,
        "M002",
        "TXN-C004-001"
    )

    assert balance.net_collections_paise == 0

    assert balance.available_refund_paise == 0


def test_pending_refund_reserves_balance(session):

    balance = get_refund_balance(
        session,
        "M002",
        "TXN-C003-003"
    )

    assert balance.pending_refunds_paise == 30000

    assert balance.net_collections_paise == 150000

    assert balance.available_refund_paise == 120000


def test_failed_refund_does_not_reduce_balance(session):

    balance = get_refund_balance(
        session,
        "M001",
        "TXN-C002-001"
    )

    assert balance.successful_refunds_paise == 0

    assert balance.pending_refunds_paise == 0

    assert balance.available_refund_paise == 60000


def test_valid_refund_request(session):

    balance = validate_refund_request(
        session,
        "M002",
        "TXN-C004-003",
        20000
    )

    assert balance.available_refund_paise == 30000


def test_exact_remaining_refund(session):

    balance = validate_refund_request(
        session,
        "M002",
        "TXN-C004-003",
        30000
    )

    assert balance.available_refund_paise == 30000


def test_excessive_refund_request(session):

    with pytest.raises(ValueError):

        validate_refund_request(
            session,
            "M002",
            "TXN-C004-003",
            40000
        )


def test_zero_refund_request(session):

    with pytest.raises(ValueError):

        validate_refund_request(
            session,
            "M002",
            "TXN-C004-003",
            0
        )


def test_negative_refund_request(session):

    with pytest.raises(ValueError):

        validate_refund_request(
            session,
            "M002",
            "TXN-C004-003",
            -100
        )


def test_invalid_refund_amount_type(session):

    with pytest.raises(TypeError):

        validate_refund_request(
            session,
            "M002",
            "TXN-C004-003",
            100.50
        )


def test_failed_payment_refund(session):

    with pytest.raises(ValueError):

        get_refund_balance(
            session,
            "M001",
            "TXN-FAILED-001"
        )


def test_pending_payment_refund(session):

    with pytest.raises(ValueError):

        get_refund_balance(
            session,
            "M002",
            "TXN-PENDING-001"
        )


def test_cross_merchant_refund_access(session):

    with pytest.raises(ValueError):

        get_refund_balance(
            session,
            "M001",
            "TXN-C004-003"
        )


def test_unknown_transaction(session):

    with pytest.raises(ValueError):

        get_refund_balance(
            session,
            "M001",
            "UNKNOWN"
        )


def test_corrupted_refund_records(session):

    session.add(
        Refund(
            refund_id="REF-INVALID-001",
            transaction_id="TXN-C004-003",
            amount_paise=50000,
            status="SUCCESS",
            created_at_epoch=1796731200
        )
    )

    session.commit()

    with pytest.raises(ValueError):

        get_refund_balance(
            session,
            "M002",
            "TXN-C004-003"
        )
