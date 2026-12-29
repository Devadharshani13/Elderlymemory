"""
Consent Control Center logic (§30).

Consent is checked *before* any retrieval, never after.

MongoDB version:
- No SQLAlchemy
- No Session
- No SQLite
- Keeps the existing consent behavior
"""

from datetime import datetime, timezone
from typing import List, Optional, Set

from config import CONSENT_SCOPES
from models import Consent, ConsentHistory, Patient


# Which memory events each scope covers.
SCOPE_EVENT_TYPES = {
    "MEDICATION_INFORMATION": {
        "MEDICATION",
        "PRESCRIPTION",
        "MEDICATION_CHANGE",
        "MEDICATION_ADMINISTRATION",
        "ALLERGY",
    },
    "RECENT_HISTORY": {
        "CONSULTATION",
        "DIAGNOSIS",
        "SYMPTOM",
        "HOSPITAL_VISIT",
        "LAB_RESULT",
        "NOTE",
    },
    "CAREGIVER_NOTES": {
        "OBSERVATION",
    },
    "VOICE_DIARY": {
        "VOICE_ENTRY",
    },
    "DOCUMENTS": {
        "DOCUMENT",
    },
    "EMERGENCY_INFORMATION": {
        "ALLERGY",
        "DIAGNOSIS",
        "MEDICATION",
    },
}


# Reviewer replaces the old Pharmacist role.
DEFAULT_GRANTS = {
    "doctor": [
        "FULL_HEALTH_MEMORY",
        "MEDICATION_INFORMATION",
        "RECENT_HISTORY",
        "DOCUMENTS",
        "CAREGIVER_NOTES",
        "EMERGENCY_INFORMATION",
    ],
    "caregiver": [
        "MEDICATION_INFORMATION",
        "CAREGIVER_NOTES",
        "EMERGENCY_INFORMATION",
        "RECENT_HISTORY",
    ],
    "old_age_home": [
        "MEDICATION_INFORMATION",
        "CAREGIVER_NOTES",
        "EMERGENCY_INFORMATION",
    ],
    "reviewer": [
        "MEDICATION_INFORMATION",
    ],
    "emergency": [
        "EMERGENCY_INFORMATION",
    ],
}


def _next_id(db, collection_name: str) -> int:
    """Generate the next integer ID for a MongoDB collection."""

    latest = db[collection_name].find_one(
        {},
        sort=[("id", -1)],
    )

    return (latest.get("id", 0) if latest else 0) + 1


def ensure_default_consents(
    db,
    patient: Patient,
    commit: bool = True,
):
    """
    Create the default consent configuration for a new patient.

    `commit` is retained for compatibility with the old service.
    MongoDB writes are immediate, so no commit operation is required.
    """

    existing = {
        (document.get("grantee_role"), document.get("scope"))
        for document in db["consents"].find(
            {"patient_id": patient.id}
        )
    }

    now = datetime.now(timezone.utc)

    documents = []

    for role, scopes in DEFAULT_GRANTS.items():
        for scope in scopes:

            if (role, scope) in existing:
                continue

            consent = Consent(
                id=_next_id(db, "consents"),
                patient_id=patient.id,
                grantee_role=role,
                scope=scope,
                granted=True,
                note="Default consent created with the health memory record",
                granted_at=now,
                revoked_at=None,
            )

            documents.append(consent.model_dump())

    if documents:
        db["consents"].insert_many(documents)


def list_consents(
    db,
    patient_id: int,
) -> List[Consent]:
    """Return all consent records for a patient."""

    documents = list(
        db["consents"]
        .find({"patient_id": patient_id})
        .sort(
            [
                ("grantee_role", 1),
                ("scope", 1),
            ]
        )
    )

    return [
        Consent.model_validate(document)
        for document in documents
    ]


def set_consent(
    db,
    patient_id: int,
    grantee_role: str,
    scope: str,
    granted: bool,
    grantee_id: Optional[int] = None,
    grantee_name: Optional[str] = None,
    actor_name: Optional[str] = None,
    note: Optional[str] = None,
) -> Consent:

    if scope not in CONSENT_SCOPES:
        raise ValueError(
            f"Unknown consent scope '{scope}'"
        )

    query = {
        "patient_id": patient_id,
        "grantee_role": grantee_role,
        "scope": scope,
    }

    if grantee_id is not None:
        query["grantee_id"] = grantee_id

    consent_document = db["consents"].find_one(query)

    now = datetime.now(timezone.utc)

    if consent_document:

        consent = Consent.model_validate(consent_document)

        consent.granted = granted
        consent.note = note
        consent.grantee_name = (
            grantee_name
            or consent.grantee_name
        )

        if granted:
            consent.granted_at = now
            consent.revoked_at = None
        else:
            consent.revoked_at = now

        db["consents"].replace_one(
            {"id": consent.id},
            consent.model_dump(),
        )

    else:

        consent = Consent(
            id=_next_id(db, "consents"),
            patient_id=patient_id,
            grantee_role=grantee_role,
            grantee_id=grantee_id,
            grantee_name=grantee_name,
            scope=scope,
            granted=granted,
            note=note,
            granted_at=now if granted else None,
            revoked_at=None if granted else now,
        )

        db["consents"].insert_one(
            consent.model_dump()
        )

    # Keep an immutable consent history record.
    history = ConsentHistory(
        id=_next_id(db, "consent_history"),
        patient_id=patient_id,
        grantee_role=grantee_role,
        grantee_name=grantee_name,
        scope=scope,
        action="GRANTED" if granted else "REVOKED",
        actor_name=actor_name or "Patient / Guardian",
        created_at=now,
    )

    db["consent_history"].insert_one(
        history.model_dump()
    )

    return consent


def consent_history(
    db,
    patient_id: int,
    limit: int = 60,
):
    """Return recent consent history."""

    documents = list(
        db["consent_history"]
        .find({"patient_id": patient_id})
        .sort("created_at", -1)
        .limit(limit)
    )

    return [
        ConsentHistory.model_validate(document)
        for document in documents
    ]


def allowed_scopes(
    db,
    patient_id: int,
    viewer_role: str,
    viewer_profile_id: Optional[int] = None,
    care_type: Optional[str] = None,
) -> Set[str]:
    """
    Return the consent scopes a viewer currently holds.

    Patient:
        Full access to their own record.

    Everyone else:
        Only explicitly granted scopes are returned.
    """

    if viewer_role == "patient":
        return set(CONSENT_SCOPES)

    role_key = viewer_role

    if (
        viewer_role == "caregiver"
        and care_type == "OLD_AGE_HOME"
    ):
        role_key = "old_age_home"

    documents = list(
        db["consents"].find(
            {
                "patient_id": patient_id,
                "grantee_role": {
                    "$in": [role_key, viewer_role]
                },
                "granted": True,
            }
        )
    )

    scopes = {
        document.get("scope")
        for document in documents
        if (
            document.get("grantee_id") is None
            or document.get("grantee_id") == viewer_profile_id
        )
    }

    if "FULL_HEALTH_MEMORY" in scopes:
        scopes |= set(CONSENT_SCOPES)

    return scopes


def scopes_for_event_type(
    event_type: str,
) -> Set[str]:
    """Return scopes that grant visibility of an event type."""

    scopes = {"FULL_HEALTH_MEMORY"}

    for scope, types in SCOPE_EVENT_TYPES.items():
        if event_type in types:
            scopes.add(scope)

    return scopes


def event_visible(
    event_type: str,
    granted_scopes: Set[str],
) -> bool:
    """Check whether an event is visible under the granted scopes."""

    return bool(
        scopes_for_event_type(event_type)
        & granted_scopes
    )