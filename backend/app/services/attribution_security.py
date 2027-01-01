
import hashlib
import hmac
import json

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class AttributionPayload:

    merchant_id: str
    campaign_id: str
    transaction_id: str
    issued_at_epoch: int
    expires_at_epoch: int


def validate_payload(
    payload: AttributionPayload
) -> None:

    identifiers = [
        payload.merchant_id,
        payload.campaign_id,
        payload.transaction_id
    ]

    for identifier in identifiers:

        if not isinstance(identifier, str):
            raise TypeError(
                "Identifiers must be strings"
            )

        if not identifier.strip():
            raise ValueError(
                "Identifiers cannot be empty"
            )

    if type(payload.issued_at_epoch) is not int:
        raise TypeError(
            "Issue timestamp must be an integer"
        )

    if type(payload.expires_at_epoch) is not int:
        raise TypeError(
            "Expiry timestamp must be an integer"
        )

    if payload.issued_at_epoch < 0:
        raise ValueError(
            "Issue timestamp cannot be negative"
        )

    if payload.expires_at_epoch <= payload.issued_at_epoch:
        raise ValueError(
            "Expiry must be after issue timestamp"
        )


def canonical_payload(
    payload: AttributionPayload
) -> bytes:

    validate_payload(payload)

    data = asdict(payload)

    serialized = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True
    )

    return serialized.encode("utf-8")


def validate_secret_key(
    secret_key: bytes
) -> None:

    if not isinstance(secret_key, bytes):
        raise TypeError(
            "Secret key must be bytes"
        )

    if len(secret_key) < 32:
        raise ValueError(
            "Secret key must contain at least 32 bytes"
        )


def sign_attribution(
    payload: AttributionPayload,
    secret_key: bytes
) -> str:

    validate_secret_key(secret_key)

    message = canonical_payload(payload)

    signature = hmac.new(
        secret_key,
        message,
        hashlib.sha256
    )

    return signature.hexdigest()


def verify_attribution_signature(
    payload: AttributionPayload,
    signature: str,
    secret_key: bytes
) -> bool:

    if not isinstance(signature, str):
        return False

    if len(signature) != 64:
        return False

    if any(
        character not in "0123456789abcdef"
        for character in signature
    ):
        return False

    try:

        expected_signature = sign_attribution(
            payload,
            secret_key
        )

    except (TypeError, ValueError):
        return False

    return hmac.compare_digest(
        expected_signature,
        signature
    )
