"""Append-only audit trail."""

from datetime import datetime, timezone
from typing import Optional

from models import AuditEvent
from database import get_db


ACTIONS = [
    "LOGIN",
    "LOGOUT",
    "REGISTER",
    "DOCUMENT_UPLOAD",
    "OCR_PROCESSING",
    "HEALTH_MEMORY_CREATE",
    "HEALTH_MEMORY_MODIFY",
    "DOCTOR_ROUTING",
    "CONSENT_GRANT",
    "CONSENT_REVOKE",
    "RAG_RETRIEVAL",
    "AI_SUMMARY_GENERATION",
    "MEDICATION_VERIFICATION",
    "SHIFT_HANDOVER_GENERATION",
    "VERIFICATION_VERIFY",
    "VERIFICATION_CORRECT",
    "VERIFICATION_REJECT",
    "EMERGENCY_ACCESS",
    "ACCESS_DENIED",
    "CHAT_QUERY",
    "SHIFT_START",
]


def _next_id(db) -> int:
    """Generate the next integer ID for an audit event."""
    latest = db["audit_events"].find_one(
        {},
        sort=[("id", -1)]
    )
    return (latest.get("id", 0) if latest else 0) + 1


def log(
    db,
    action: str,
    actor=None,
    patient_id: Optional[int] = None,
    target: Optional[str] = None,
    detail: Optional[str] = None,
    commit: bool = True,
):
    """
    Create an append-only audit event in MongoDB.

    `commit` is kept for compatibility with existing service calls.
    MongoDB writes are immediate, so it does not control persistence.
    """

    actor_user = getattr(actor, "user", None)

    actor_user_id = getattr(actor_user, "id", None)

    actor_name = (
        getattr(actor, "name", None)
        or getattr(actor, "full_name", None)
        or getattr(actor_user, "full_name", None)
        or "system"
    )

    actor_role = (
        getattr(actor, "role", None)
        or getattr(actor_user, "role", None)
        or "system"
    )

    event = AuditEvent(
        id=_next_id(db),
        actor_user_id=actor_user_id,
        actor_name=actor_name,
        actor_role=actor_role,
        action=action,
        patient_id=patient_id,
        target=target,
        detail=(detail or "")[:2000] or None,
        created_at=datetime.now(timezone.utc),
    )

    db["audit_events"].insert_one(event.model_dump())

    return event


def recent(
    db,
    limit: int = 100,
    patient_id: Optional[int] = None,
):
    """
    Return recent audit events from MongoDB.
    """

    query = {}

    if patient_id is not None:
        query["patient_id"] = patient_id

    documents = list(
        db["audit_events"]
        .find(query)
        .sort("created_at", -1)
        .limit(limit)
    )

    return [
        AuditEvent.model_validate(document)
        for document in documents
    ]