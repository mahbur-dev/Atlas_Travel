"""``Idempotency-Key`` handling for money-creating API calls.

A claim row is inserted in the *same* transaction as the business operation, so:

* a retry after a successful call reads the stored response and creates nothing;
* a retry after a failed call inserts a fresh row (the failed transaction rolled
  its claim back), so the client can correct the payload and retry;
* two concurrent identical calls serialise on the unique index; the loser reads
  the winner's committed response instead of creating a second booking.

The request hash covers the canonical JSON body *and the identity of the target
resource* (the booking a payment or refund belongs to, the quote being accepted,
the package being booked). Reusing a key against a different resource is refused
with ``IDEMPOTENCY_CONFLICT`` rather than replaying the other resource's stored
result, and reusing it with a different payload for the same resource is refused
the same way. A retry with the same key, resource and payload still replays the
original response.
"""
from __future__ import annotations

import hashlib
import json

from django.db import IntegrityError
from rest_framework.exceptions import ValidationError
from rest_framework.utils.encoders import JSONEncoder

from .exceptions import AtlasError


class IdempotencyConflict(AtlasError):
    status_code = 400

    def __init__(self, message: str = "This Idempotency-Key was used with a different payload."):
        super().__init__("IDEMPOTENCY_CONFLICT", message)


def request_fingerprint(payload, *, resource: str = "") -> str:
    """Canonical digest of the target resource and the request body.

    The operation type is already part of the claim's unique scope; the target
    resource is hashed here so one key can never replay a result that belongs to
    a different booking, refund target, quote or package.
    """
    canonical = json.dumps(
        {"resource": resource or "", "payload": payload},
        sort_keys=True, separators=(",", ":"), default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def read_key(request) -> str:
    key = (request.headers.get("Idempotency-Key") or "").strip()
    if not key:
        raise ValidationError(
            {"Idempotency-Key": ["This header is required for this operation."]}
        )
    if len(key) > 64:
        raise ValidationError({"Idempotency-Key": ["Must be at most 64 characters."]})
    return key


def claim(request, *, scope: str, payload, resource: str = ""):
    """Claim the key inside the caller's transaction.

    ``scope`` is the operation type (``payment``, ``refund``, ``booking``, …) and
    ``resource`` is the identity of the target the operation acts on (for example
    the booking reference). Both are part of the canonical fingerprint, so a key
    is bound to one operation on one resource.

    Returns ``(record, replay_response)``. ``replay_response`` is the stored
    ``(status_code, body)`` tuple for a repeated key, or ``None`` for a new one.
    """
    from .models import ApiIdempotencyRecord

    key = read_key(request)
    digest = request_fingerprint(payload, resource=f"{scope}:{resource}")
    try:
        with transaction_savepoint():
            record = ApiIdempotencyRecord.objects.create(
                user=request.user, scope=scope, key=key, request_hash=digest
            )
            return record, None
    except IntegrityError:
        record = (
            ApiIdempotencyRecord.objects.select_for_update()
            .filter(user=request.user, scope=scope, key=key)
            .first()
        )
        if record is None:  # pragma: no cover - extremely unlikely race
            raise IdempotencyConflict("The key is being processed; retry shortly.")
        if record.request_hash != digest:
            raise IdempotencyConflict()
        if record.response_body is None:
            raise AtlasError(
                "IDEMPOTENCY_IN_PROGRESS",
                "A request with this Idempotency-Key is still being processed.",
                status_code=409,
            )
        return record, (record.status_code or 200, record.response_body)


def complete(record, *, status_code: int, body) -> None:
    record.status_code = status_code
    record.response_body = json.loads(json.dumps(body, cls=JSONEncoder))
    record.save(update_fields=["status_code", "response_body", "completed_at"])


class transaction_savepoint:
    """Nested atomic block so an IntegrityError does not poison the transaction."""

    def __enter__(self):
        from django.db import transaction

        self._atomic = transaction.atomic()
        return self._atomic.__enter__()

    def __exit__(self, exc_type, exc, tb):
        return self._atomic.__exit__(exc_type, exc, tb)
