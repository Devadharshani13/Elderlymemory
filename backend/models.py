from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.utcnow()


# ============================================================================
# Identity
# ============================================================================

class User(BaseModel):
    """
    MongoDB document: users
    """

    id: Optional[int] = None
    email: str
    password_hash: str
    full_name: str
    role: str  # patient | doctor | caregiver | reviewer
    phone: Optional[str] = None
    is_guardian: bool = False
    created_at: datetime = Field(default_factory=_now)


class Patient(BaseModel):
    """
    MongoDB document: patients

    IMPORTANT:
    doctor_ids contains the doctors currently selected by the patient.

    One patient can have multiple doctors.
    """

    id: Optional[int] = None

    user_id: Optional[int] = None

    full_name: str
    date_of_birth: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None

    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    emergency_contact_relation: Optional[str] = None

    # ============================================================
    # NEW:
    # Patient-controlled doctor relationship
    # ============================================================
    doctor_ids: List[int] = Field(default_factory=list)

    old_age_home_id: Optional[int] = None
    room_number: Optional[str] = None

    guardian_name: Optional[str] = None
    guardian_phone: Optional[str] = None

    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=_now)


class Doctor(BaseModel):
    """
    MongoDB document: doctors
    """

    id: Optional[int] = None
    user_id: Optional[int] = None

    full_name: str
    specialty: Optional[str] = None
    hospital: Optional[str] = None
    registration_no: Optional[str] = None
    phone: Optional[str] = None

    # External doctor identified from medical records
    # but not necessarily a registered application user.
    is_registered: bool = True

    created_at: datetime = Field(default_factory=_now)


class Caregiver(BaseModel):
    """
    MongoDB document: caregivers
    """

    id: Optional[int] = None
    user_id: Optional[int] = None

    full_name: str

    # INDIVIDUAL | OLD_AGE_HOME
    care_type: str = "INDIVIDUAL"

    old_age_home_id: Optional[int] = None
    staff_code: Optional[str] = None
    phone: Optional[str] = None


class OldAgeHome(BaseModel):
    """
    MongoDB document: old_age_homes
    """

    id: Optional[int] = None

    name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    license_no: Optional[str] = None


class Reviewer(BaseModel):
    """
    MongoDB document: reviewers

    This replaces the old Pharmacist model.
    """

    id: Optional[int] = None
    user_id: Optional[int] = None

    full_name: str
    pharmacy_name: Optional[str] = None
    license_no: Optional[str] = None


# ============================================================================
# Patient / Caregiver relationship
# ============================================================================

class CareAssignment(BaseModel):
    """
    MongoDB document: care_assignments

    Caregiver functionality remains unchanged.
    """

    id: Optional[int] = None

    caregiver_id: int
    patient_id: int

    active: bool = True


# ============================================================================
# Patient / Doctor relationship
# ============================================================================

class DoctorAssignment(BaseModel):
    """
    LEGACY / HISTORICAL relationship record.

    This is NOT used to control the patient's CURRENT doctors.

    Current relationship is controlled exclusively by:

        Patient.doctor_ids

    This document can be retained only for historical/audit purposes
    when migrating existing data.
    """

    id: Optional[int] = None

    doctor_id: int
    patient_id: int

    relationship_type: str = "TREATING"

    routed_from_document_id: Optional[int] = None

    created_at: datetime = Field(default_factory=_now)

    # Optional historical lifecycle fields
    active: bool = False
    removed_at: Optional[datetime] = None


# ============================================================================
# Health Memory
# ============================================================================

class MemoryEvent(BaseModel):
    """
    MongoDB document: memory_events

    Stores provenance-carrying health information.
    """

    id: Optional[int] = None

    patient_id: int

    event_type: str

    # CONSULTATION | MEDICATION | PRESCRIPTION | DIAGNOSIS
    # SYMPTOM | ALLERGY | LAB_RESULT | HOSPITAL_VISIT
    # OBSERVATION | VOICE_ENTRY | DOCUMENT
    # MEDICATION_ADMINISTRATION | MEDICATION_CHANGE | NOTE

    title: str
    content: str

    event_date: datetime = Field(default_factory=_now)

    # ----------------------------------------------------------------
    # Provenance
    # ----------------------------------------------------------------

    source_type: str
    trust_level: str = "Patient Reported"

    author_role: Optional[str] = None
    author_name: Optional[str] = None
    author_user_id: Optional[int] = None

    # Historical doctor who authored/was associated with this event.
    #
    # IMPORTANT:
    # This does NOT mean the doctor is currently associated with
    # the patient.
    doctor_id: Optional[int] = None

    document_id: Optional[int] = None

    confidence: float = 1.0
    verification_status: str = "NOT_REQUIRED"

    # Raw OCR / raw voice transcript
    original_text: Optional[str] = None

    consent_scope: str = "FULL_HEALTH_MEMORY"

    severity: str = "normal"

    tags: List[Any] = Field(default_factory=list)
    extra: Dict[str, Any] = Field(default_factory=dict)

    is_active: bool = True
    created_at: datetime = Field(default_factory=_now)


class Medication(BaseModel):
    """
    MongoDB document: medications
    """

    id: Optional[int] = None

    patient_id: int
    memory_event_id: Optional[int] = None

    name: str
    dose: Optional[str] = None
    frequency: Optional[str] = None

    route: str = "Oral"
    instruction: Optional[str] = None

    started_on: datetime = Field(default_factory=_now)
    stopped_on: Optional[datetime] = None

    # ACTIVE | STOPPED | CHANGED
    status: str = "ACTIVE"

    # Historical prescribing doctor.
    # This must NOT be changed when the patient changes
    # their current doctor list.
    prescriber_doctor_id: Optional[int] = None

    source_type: str = "DOCTOR_DOCUMENT"
    confidence: float = 1.0
    verification_status: str = "NOT_REQUIRED"

    schedule_times: List[str] = Field(default_factory=list)


class Prescription(BaseModel):
    """
    MongoDB document: prescriptions
    """

    id: Optional[int] = None

    patient_id: int

    # Historical prescribing doctor
    doctor_id: Optional[int] = None

    document_id: Optional[int] = None

    issued_on: datetime = Field(default_factory=_now)

    items: List[Any] = Field(default_factory=list)

    instruction: Optional[str] = None

    source_type: str = "DOCTOR_DOCUMENT"
    verification_status: str = "NOT_REQUIRED"


class Diagnosis(BaseModel):
    """
    MongoDB document: diagnoses
    """

    id: Optional[int] = None

    patient_id: int
    memory_event_id: Optional[int] = None

    name: str

    status: str = "ACTIVE"

    diagnosed_on: datetime = Field(default_factory=_now)

    # Historical doctor
    doctor_id: Optional[int] = None

    is_critical: bool = False

    source_type: str = "DOCTOR_RECORDED"


class Allergy(BaseModel):
    """
    MongoDB document: allergies
    """

    id: Optional[int] = None

    patient_id: int

    substance: str
    reaction: Optional[str] = None

    severity: str = "moderate"

    source_type: str = "DOCTOR_RECORDED"
    verification_status: str = "NOT_REQUIRED"


class LabResult(BaseModel):
    """
    MongoDB document: lab_results
    """

    id: Optional[int] = None

    patient_id: int
    memory_event_id: Optional[int] = None

    test_name: str
    value: Optional[str] = None
    unit: Optional[str] = None
    reference_range: Optional[str] = None

    # normal | high | low | critical
    flag: str = "normal"

    tested_on: datetime = Field(default_factory=_now)

    lab_name: Optional[str] = None
    document_id: Optional[int] = None


class HospitalVisit(BaseModel):
    """
    MongoDB document: hospital_visits
    """

    id: Optional[int] = None

    patient_id: int

    hospital: Optional[str] = None
    reason: Optional[str] = None

    admitted_on: Optional[datetime] = None
    discharged_on: Optional[datetime] = None

    summary: Optional[str] = None

    # Historical doctor
    doctor_id: Optional[int] = None


class DoctorConsultation(BaseModel):
    """
    MongoDB document: doctor_consultations
    """

    id: Optional[int] = None

    patient_id: int

    # Historical consultation doctor
    doctor_id: Optional[int] = None

    memory_event_id: Optional[int] = None

    consulted_on: datetime = Field(default_factory=_now)

    reason: Optional[str] = None
    findings: Optional[str] = None
    advice: Optional[str] = None

    follow_up_on: Optional[datetime] = None

    source_type: str = "DOCTOR_RECORDED"


class CaregiverObservation(BaseModel):
    """
    MongoDB document: caregiver_observations
    """

    id: Optional[int] = None

    patient_id: int
    caregiver_id: Optional[int] = None
    shift_id: Optional[int] = None
    memory_event_id: Optional[int] = None

    # meal | sleep | mood | incident | general
    category: str = "general"

    observation: str

    severity: str = "normal"

    observed_at: datetime = Field(default_factory=_now)


class VoiceEntry(BaseModel):
    """
    MongoDB document: voice_entries
    """

    id: Optional[int] = None

    patient_id: int
    memory_event_id: Optional[int] = None

    # Keep original transcript exactly as recognized.
    transcript: str

    audio_ref: Optional[str] = None
    duration_seconds: Optional[float] = None

    recorded_at: datetime = Field(default_factory=_now)

    confidence: float = 0.9

    extracted_entities: Dict[str, Any] = Field(default_factory=dict)

    source_type: str = "PATIENT_VOICE"

    # NEW:
    # en-IN / ta-IN / mixed
    language: Optional[str] = None


# ============================================================================
# Documents / OCR
# ============================================================================

class Document(BaseModel):
    """
    MongoDB document: documents
    """

    id: Optional[int] = None

    patient_id: int

    filename: str
    stored_path: Optional[str] = None
    mime_type: Optional[str] = None

    size_bytes: int = 0

    # SCANNED_DOCUMENT
    # PRESCRIPTION
    # LAB_REPORT
    # DISCHARGE_SUMMARY
    # HANDWRITTEN_NOTE
    # OTHER
    document_type: str = "SCANNED_DOCUMENT"

    is_handwritten: bool = False

    upload_date: datetime = Field(default_factory=_now)

    uploaded_by_user_id: Optional[int] = None

    source_type: str = "SCANNED_DOCUMENT"

    # PENDING | PROCESSED | FAILED
    ocr_status: str = "PENDING"

    ocr_engine: Optional[str] = None

    confidence: Optional[float] = None

    verification_status: str = "NOT_REQUIRED"

    # Historical doctor associated with document
    doctor_id: Optional[int] = None

    doctor_name_raw: Optional[str] = None

    notes: Optional[str] = None


class OCRResult(BaseModel):
    """
    MongoDB document: ocr_results
    """

    id: Optional[int] = None

    document_id: int

    # PrintedOCR | HandwritingOCR
    engine: str

    raw_text: Optional[str] = None

    overall_confidence: float = 0.0

    fields: List[Dict[str, Any]] = Field(default_factory=list)

    processed_at: datetime = Field(default_factory=_now)

    handwriting_detected: bool = False


# ============================================================================
# Reviewer / Verification
# ============================================================================

class VerificationTask(BaseModel):
    """
    MongoDB document: verification_tasks

    This is the existing Pharmacist verification workflow,
    now handled by Reviewers.
    """

    id: Optional[int] = None

    patient_id: int

    document_id: Optional[int] = None
    ocr_result_id: Optional[int] = None
    memory_event_id: Optional[int] = None

    field_key: Optional[str] = None
    field_label: Optional[str] = None

    extracted_value: Optional[str] = None

    confidence: Optional[float] = None

    # NORMAL | HIGH
    priority: str = "NORMAL"

    status: str = "PENDING_VERIFICATION"

    reason: Optional[str] = None

    created_at: datetime = Field(default_factory=_now)


class VerificationResult(BaseModel):
    """
    MongoDB document: verification_results

    Pharmacist → Reviewer
    """

    id: Optional[int] = None

    task_id: int

    # NEW:
    # Reviewer who performed the verification.
    reviewer_id: Optional[int] = None

    reviewer_name: Optional[str] = None

    # VERIFIED | CORRECTED | REJECTED
    action: str

    original_value: Optional[str] = None
    original_confidence: Optional[float] = None

    corrected_value: Optional[str] = None

    clarification: Optional[str] = None

    verified_at: datetime = Field(default_factory=_now)


# ============================================================================
# Consent
# ============================================================================

class Consent(BaseModel):
    """
    MongoDB document: consents
    """

    id: Optional[int] = None

    patient_id: int

    # doctor | caregiver | old_age_home | reviewer | emergency
    grantee_role: str

    # null => all holders of that role
    grantee_id: Optional[int] = None

    grantee_name: Optional[str] = None

    scope: str

    granted: bool = True

    granted_at: datetime = Field(default_factory=_now)

    revoked_at: Optional[datetime] = None

    note: Optional[str] = None


class ConsentHistory(BaseModel):
    """
    MongoDB document: consent_history
    """

    id: Optional[int] = None

    patient_id: int

    grantee_role: Optional[str] = None
    grantee_name: Optional[str] = None

    scope: Optional[str] = None

    # GRANTED | REVOKED
    action: str

    actor_name: Optional[str] = None

    created_at: datetime = Field(default_factory=_now)


# ============================================================================
# Caregiver / Old Age Home
# ============================================================================

class Shift(BaseModel):
    """
    MongoDB document: shifts
    """

    id: Optional[int] = None

    facility_id: Optional[int] = None
    caregiver_id: Optional[int] = None

    # MORNING | AFTERNOON | NIGHT
    shift_code: Optional[str] = None

    shift_date: Optional[str] = None

    start_time: Optional[str] = None
    end_time: Optional[str] = None

    # ACTIVE | CLOSED
    status: str = "ACTIVE"

    assigned_patient_ids: List[int] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=_now)


class MedicationAdministration(BaseModel):
    """
    MongoDB document: medication_administrations
    """

    id: Optional[int] = None

    patient_id: int
    medication_id: int

    caregiver_id: Optional[int] = None
    shift_id: Optional[int] = None
    memory_event_id: Optional[int] = None

    scheduled_time: Optional[str] = None
    scheduled_date: Optional[str] = None

    # Pending | Administered | Missed | Skipped
    # Delayed | Needs Attention
    status: str = "Pending"

    administered_at: Optional[datetime] = None

    notes: Optional[str] = None


class CareTask(BaseModel):
    """
    MongoDB document: care_tasks
    """

    id: Optional[int] = None

    patient_id: int

    shift_id: Optional[int] = None
    caregiver_id: Optional[int] = None

    title: str

    category: str = "general"

    due_time: Optional[str] = None

    # Pending | Done | Skipped
    status: str = "Pending"

    notes: Optional[str] = None

    completed_at: Optional[datetime] = None


class ShiftHandover(BaseModel):
    """
    MongoDB document: shift_handovers
    """

    id: Optional[int] = None

    shift_id: Optional[int] = None
    caregiver_id: Optional[int] = None
    facility_id: Optional[int] = None

    patient_ids: List[int] = Field(default_factory=list)

    content: Optional[str] = None

    sources: List[Any] = Field(default_factory=list)

    # DRAFT | SAVED
    status: str = "DRAFT"

    generated_at: datetime = Field(default_factory=_now)

    saved_at: Optional[datetime] = None


# ============================================================================
# Doctor Visit Summary
# ============================================================================

class VisitSummary(BaseModel):
    """
    MongoDB document: visit_summaries
    """

    id: Optional[int] = None

    patient_id: int

    # Historical doctor
    doctor_id: Optional[int] = None

    content: Optional[str] = None

    sources: List[Any] = Field(default_factory=list)

    # DRAFT | SAVED
    status: str = "DRAFT"

    generated_at: datetime = Field(default_factory=_now)

    saved_at: Optional[datetime] = None

    is_ai_generated: bool = True


# ============================================================================
# RAG
# ============================================================================

class MemoryChunk(BaseModel):
    """
    MongoDB document: memory_chunks

    RAG index entry.
    """

    id: Optional[int] = None

    patient_id: int

    # Example:
    # memory_event:12
    source_id: str

    source_type: str

    # memory_event | document | observation | ...
    source_kind: Optional[str] = None

    text: str

    title: Optional[str] = None

    event_date: datetime = Field(default_factory=_now)

    author: Optional[str] = None

    # Historical doctor
    doctor_id: Optional[int] = None

    confidence: float = 1.0

    verification_status: str = "NOT_REQUIRED"

    consent_scope: str = "FULL_HEALTH_MEMORY"

    trust_level: Optional[str] = None

    # Embedding vector
    vector: List[float] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=_now)


# ============================================================================
# Audit
# ============================================================================

class AuditEvent(BaseModel):
    """
    MongoDB document: audit_events
    """

    id: Optional[int] = None

    actor_user_id: Optional[int] = None
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None

    action: str

    patient_id: Optional[int] = None

    target: Optional[str] = None

    detail: Optional[str] = None

    created_at: datetime = Field(default_factory=_now)