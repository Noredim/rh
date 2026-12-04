from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.persistence.models.saas import AuditEvent


def record_audit_event(
    session: Session,
    tenant_id: UUID,
    actor_user_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    decision: str = "allow",
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        decision=decision,
        details=details or {},
    )
    session.add(event)
    return event
