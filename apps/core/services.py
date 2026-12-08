"""Cross-cutting services: audit writing and safe value coercion."""
from __future__ import annotations

from typing import Any

from .logging import get_request_id
from .models import AuditEvent


def record_audit(
    *,
    actor,
    action: str,
    entity: Any | None = None,
    summary: str = "",
    before: dict | None = None,
    after: dict | None = None,
    request=None,
) -> AuditEvent:
    """Write one append-only audit row.

    ``entity`` may be any model instance; its type and pk are recorded so the
    event can be traced back without a generic foreign key.
    """
    entity_type = entity_id = ""
    if entity is not None:
        entity_type = entity._meta.label_lower
        entity_id = str(getattr(entity, "public_id", None) or getattr(entity, "pk", ""))
    ip = user_agent = ""
    if request is not None:
        ip = request.META.get("REMOTE_ADDR") or ""
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:255]
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary[:255],
        before=before or {},
        after=after or {},
        ip_address=ip or None,
        user_agent=user_agent,
        request_id=get_request_id() if get_request_id() != "-" else "",
    )
