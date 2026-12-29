"""
MongoDB database connection for the Elder Health Memory application.

This replaces the previous SQLAlchemy + SQLite database layer.
"""

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from config import MONGODB_URI, MONGODB_DATABASE


# ---------------------------------------------------------------------------
# MongoDB client
# ---------------------------------------------------------------------------

client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=5000,
)


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

db = client[MONGODB_DATABASE]


# ---------------------------------------------------------------------------
# Collections
# ---------------------------------------------------------------------------

users_collection = db["users"]

patients_collection = db["patients"]

doctors_collection = db["doctors"]

caregivers_collection = db["caregivers"]

old_age_homes_collection = db["old_age_homes"]

reviewers_collection = db["reviewers"]


# Patient / caregiver relationships
care_assignments_collection = db["care_assignments"]


# Legacy/historical doctor relationships.
# Current active doctor relationships are stored in:
# patients.doctor_ids
doctor_assignments_collection = db["doctor_assignments"]


# ---------------------------------------------------------------------------
# Health memory
# ---------------------------------------------------------------------------

memory_events_collection = db["memory_events"]

medications_collection = db["medications"]

prescriptions_collection = db["prescriptions"]

diagnoses_collection = db["diagnoses"]

allergies_collection = db["allergies"]

lab_results_collection = db["lab_results"]

hospital_visits_collection = db["hospital_visits"]

doctor_consultations_collection = db["doctor_consultations"]

caregiver_observations_collection = db["caregiver_observations"]

voice_entries_collection = db["voice_entries"]


# ---------------------------------------------------------------------------
# Documents / OCR
# ---------------------------------------------------------------------------

documents_collection = db["documents"]

ocr_results_collection = db["ocr_results"]


# ---------------------------------------------------------------------------
# Reviewer / verification
# ---------------------------------------------------------------------------

verification_tasks_collection = db["verification_tasks"]

verification_results_collection = db["verification_results"]


# ---------------------------------------------------------------------------
# Consent
# ---------------------------------------------------------------------------

consents_collection = db["consents"]

consent_history_collection = db["consent_history"]


# ---------------------------------------------------------------------------
# Caregiver / old-age-home
# ---------------------------------------------------------------------------

shifts_collection = db["shifts"]

medication_administrations_collection = db[
    "medication_administrations"
]

care_tasks_collection = db["care_tasks"]

shift_handovers_collection = db["shift_handovers"]


# ---------------------------------------------------------------------------
# Doctor visit summaries
# ---------------------------------------------------------------------------

visit_summaries_collection = db["visit_summaries"]


# ---------------------------------------------------------------------------
# RAG
# ---------------------------------------------------------------------------

memory_chunks_collection = db["memory_chunks"]


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

audit_events_collection = db["audit_events"]


# ---------------------------------------------------------------------------
# FastAPI database dependency
# ---------------------------------------------------------------------------

def get_db():
    """
    FastAPI dependency.

    Unlike SQLAlchemy, MongoDB does not require opening and closing a
    database session for every request.

    The shared MongoDB database object is yielded here so existing
    FastAPI routes can continue using a database dependency.
    """

    yield db


# ---------------------------------------------------------------------------
# MongoDB initialization
# ---------------------------------------------------------------------------

def init_db():
    """
    Verify the MongoDB connection and create useful indexes.

    MongoDB creates collections automatically when documents are inserted,
    so there is no equivalent of SQLAlchemy's Base.metadata.create_all().
    """

    try:
        client.admin.command("ping")

        print(
            f"Connected to MongoDB database: {MONGODB_DATABASE}"
        )

    except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
        raise RuntimeError(
            "Could not connect to MongoDB. "
            "Check MONGODB_URI and make sure MongoDB is running."
        ) from exc

    # -----------------------------------------------------------------------
    # Important indexes
    # -----------------------------------------------------------------------

    users_collection.create_index(
        "email",
        unique=True,
    )

    patients_collection.create_index(
        "user_id"
    )

    patients_collection.create_index(
        "doctor_ids"
    )

    doctors_collection.create_index(
        "user_id"
    )

    caregivers_collection.create_index(
        "user_id"
    )

    reviewers_collection.create_index(
        "user_id"
    )

    memory_events_collection.create_index(
        "patient_id"
    )

    memory_events_collection.create_index(
        [
            ("patient_id", 1),
            ("event_date", -1),
        ]
    )

    medications_collection.create_index(
        "patient_id"
    )

    prescriptions_collection.create_index(
        "patient_id"
    )

    diagnoses_collection.create_index(
        "patient_id"
    )

    allergies_collection.create_index(
        "patient_id"
    )

    lab_results_collection.create_index(
        "patient_id"
    )

    hospital_visits_collection.create_index(
        "patient_id"
    )

    doctor_consultations_collection.create_index(
        "patient_id"
    )

    caregiver_observations_collection.create_index(
        "patient_id"
    )

    voice_entries_collection.create_index(
        "patient_id"
    )

    documents_collection.create_index(
        "patient_id"
    )

    ocr_results_collection.create_index(
        "document_id"
    )

    verification_tasks_collection.create_index(
        [
            ("patient_id", 1),
            ("status", 1),
        ]
    )

    consents_collection.create_index(
        [
            ("patient_id", 1),
            ("granted", 1),
        ]
    )

    consent_history_collection.create_index(
        "patient_id"
    )

    shifts_collection.create_index(
        "caregiver_id"
    )

    medication_administrations_collection.create_index(
        "patient_id"
    )

    care_tasks_collection.create_index(
        "patient_id"
    )

    shift_handovers_collection.create_index(
        "facility_id"
    )

    visit_summaries_collection.create_index(
        "patient_id"
    )

    memory_chunks_collection.create_index(
        "patient_id"
    )

    audit_events_collection.create_index(
        "patient_id"
    )

    print("MongoDB indexes initialized.")