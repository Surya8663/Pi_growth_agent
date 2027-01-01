
import hmac
import os

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader

from sqlalchemy.orm import Session

from backend.app.database.connection import (
    SessionLocal
)


DEMO_MERCHANT_IDS = (
    "M001",
    "M002",
    "M003"
)


api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)


def get_db() -> Generator[Session, None, None]:
    """Provide an isolated database session."""

    with SessionLocal() as session:

        yield session


def get_current_merchant(
    api_key: Annotated[
        str | None,
        Depends(api_key_header)
    ]
) -> str:
    """Authenticate a synthetic merchant."""

    configured_keys = {
        merchant_id: os.getenv(
            f"PI_DEMO_TOKEN_{merchant_id}", ""
        )
        for merchant_id in DEMO_MERCHANT_IDS
    }

    keys = list(configured_keys.values())

    if (
        any(len(key) < 32 for key in keys)
        or len(set(keys)) != len(keys)
    ):

        raise HTTPException(
            status_code=503,
            detail="Demo authentication is not configured"
        )

    if not api_key:

        raise HTTPException(
            status_code=401,
            detail="API key required"
        )

    for merchant_id, configured_key in configured_keys.items():

        if hmac.compare_digest(
            api_key.encode("utf-8"),
            configured_key.encode("utf-8")
        ):

            return merchant_id

    raise HTTPException(
        status_code=401,
        detail="Invalid API key"
    )


def require_merchant_access(
    merchant_id: str,
    current_merchant: Annotated[
        str,
        Depends(get_current_merchant)
    ]
) -> str:
    """Ensure access is limited to the authenticated merchant."""

    if merchant_id != current_merchant:

        raise HTTPException(
            status_code=403,
            detail="Merchant access denied"
        )

    return current_merchant


DatabaseSession = Annotated[
    Session,
    Depends(get_db)
]

AuthenticatedMerchant = Annotated[
    str,
    Depends(get_current_merchant)
]

AuthorizedMerchant = Annotated[
    str,
    Depends(require_merchant_access)
]
