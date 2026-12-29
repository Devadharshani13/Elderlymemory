"""
Patient-level authorization.

MongoDB version:
- No SQLAlchemy
- Patient-controlled doctor relationships
- Reviewer replaces Pharmacist
- DoctorAssignment is not used for active access
"""

from typing import List, Optional, Set

from fastapi import HTTPException

from models import Patient
from services import consent_service


class AccessContext:
    def __init__(
        self,
        patient: Patient,
        role: str,
        scopes: Set[str],
        reason: str,
    ):
        self.patient = patient
        self.role = role
        self.scopes = scopes
        self.reason = reason

    @property
    def patient_id(self) -> int:
        return self.patient.id

    def as_dict(self):
        return {
            "patient_id": self.patient.id,
            "role": self.role,
            "granted_scopes": sorted(self.scopes),
            "relationship": self.reason,
        }


def accessible_patient_ids(db, principal) -> List[int]:
    role = principal.role

    if role == "patient":
        return [principal.patient_id] if principal.patient_id else []

    if role == "doctor":
        doctor_id = principal.profile_id

        patients = db["patients"].find(
            {"doctor_ids": doctor_id},
            {"id": 1},
        )

        return sorted(
            {
                document["id"]
                for document in patients
                if document.get("id") is not None
            }
        )

    if role == "caregiver":
        caregiver = principal.profile

        if not caregiver:
            return []

        ids = set()

        assignments = db["care_assignments"].find(
            {
                "caregiver_id": caregiver.id,
                "active": True,
            },
            {"patient_id": 1},
        )

        ids.update(
            document["patient_id"]
            for document in assignments
            if document.get("patient_id") is not None
        )

        if (
            caregiver.care_type == "OLD_AGE_HOME"
            and caregiver.old_age_home_id
        ):
            residents = db["patients"].find(
                {
                    "old_age_home_id": caregiver.old_age_home_id
                },
                {"id": 1},
            )

            ids.update(
                document["id"]
                for document in residents
                if document.get("id") is not None
            )

        return sorted(ids)

    if role == "reviewer":
        ids = set()

        patients = db["patients"].find(
            {},
            {"id": 1},
        )

        for document in patients:
            patient_id = document.get("id")

            if patient_id is None:
                continue

            scopes = consent_service.allowed_scopes(
                db,
                patient_id,
                "reviewer",
                principal.profile_id,
            )

            if (
                "MEDICATION_INFORMATION" in scopes
                or "FULL_HEALTH_MEMORY" in scopes
            ):
                ids.add(patient_id)

        queue_ids = {
            document["patient_id"]
            for document in db["verification_tasks"].find(
                {},
                {"patient_id": 1},
            )
            if document.get("patient_id") is not None
        }

        return sorted(ids | queue_ids)

    return []


def relationship_reason(
    db,
    principal,
    patient: Patient,
) -> Optional[str]:

    role = principal.role

    if role == "patient":
        return (
            "Own health record"
            if principal.patient_id == patient.id
            else None
        )

    if role == "doctor":
        doctor_id = principal.profile_id

        if doctor_id in (patient.doctor_ids or []):
            return "Treating doctor"

        return None

    if role == "caregiver":
        caregiver = principal.profile

        if not caregiver:
            return None

        assignment = db["care_assignments"].find_one(
            {
                "caregiver_id": caregiver.id,
                "patient_id": patient.id,
                "active": True,
            }
        )

        if assignment:
            return "Assigned caregiver"

        if (
            caregiver.care_type == "OLD_AGE_HOME"
            and caregiver.old_age_home_id
            and patient.old_age_home_id
            == caregiver.old_age_home_id
        ):
            return "Resident of the same care facility"

        return None

    if role == "reviewer":
        return "Medication verification and dispensing"

    return None


def can_access_patient(
    db,
    principal,
    patient_id: int,
) -> bool:

    document = db["patients"].find_one(
        {"id": patient_id}
    )

    if not document:
        return False

    patient = Patient.model_validate(document)

    return relationship_reason(
        db,
        principal,
        patient,
    ) is not None


def require_patient_access(
    db,
    principal,
    patient_id: int,
) -> AccessContext:

    document = db["patients"].find_one(
        {"id": patient_id}
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="No health memory available.",
        )

    patient = Patient.model_validate(document)

    reason = relationship_reason(
        db,
        principal,
        patient,
    )

    if reason is None:
        from services import audit_service

        audit_service.log(
            db,
            "ACCESS_DENIED",
            principal,
            patient_id=patient_id,
            detail="No care relationship with this patient.",
        )

        raise HTTPException(
            status_code=403,
            detail="You do not have permission to view this information.",
        )

    care_type = getattr(
        principal.profile,
        "care_type",
        None,
    )

    scopes = consent_service.allowed_scopes(
        db,
        patient.id,
        principal.role,
        principal.profile_id,
        care_type,
    )

    if principal.role != "patient" and not scopes:
        raise HTTPException(
            status_code=403,
            detail=(
                "The patient has not granted consent for your role "
                "to view this health memory."
            ),
        )

    return AccessContext(
        patient,
        principal.role,
        scopes,
        reason,
    )