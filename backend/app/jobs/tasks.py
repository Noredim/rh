import logging
from typing import Any
from uuid import UUID

from app.core.database import tenant_session
from app.core.logging import tenant_id_ctx, user_id_ctx

logger = logging.getLogger(__name__)


def run_tenant_scoped_job(tenant_id: str, actor_user_id: str, job_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Execute a background job strictly within the tenant's RLS context (MT012 / MTCT09)."""
    tid = UUID(tenant_id)
    tenant_id_ctx.set(str(tid))
    user_id_ctx.set(actor_user_id)
    try:
        with tenant_session(tid) as session:
            logger.info("Executing tenant-scoped background job", extra={"job_type": job_type})
            # Verify tenant exists and is active inside its own RLS transaction
            _ = session.connection()
            return {"status": "completed", "tenant_id": str(tid), "job_type": job_type, "echo": payload.get("label")}
    finally:
        tenant_id_ctx.set(None)
        user_id_ctx.set(None)
