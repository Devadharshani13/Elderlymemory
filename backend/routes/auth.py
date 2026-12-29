"""Authentication routes."""

from fastapi import APIRouter, Depends, HTTPException

from auth import Principal, get_current_user
from database import get_db
from models import Caregiver, Doctor, Patient, Reviewer, User
from schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from services import audit_service, consent_service
from utils.security import create_access_token, hash_password, verify_password


router = APIRouter(
    prefix="/api/auth",
    tags=["auth"],
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _profile_payload(db, user: User) -> dict:
    """
    Resolve the profile belonging to the authenticated user.

    MongoDB replaces the previous SQLAlchemy relationship queries.
    """

    if user.role == "patient":

        patient_doc = db["patients"].find_one(
            {
                "user_id": user.id
            }
        )

        patient = (
            Patient.model_validate(patient_doc)
            if patient_doc
            else None
        )

        return {
            "profile_id": getattr(patient, "id", None),
            "patient_id": getattr(patient, "id", None),
            "extra": {
                "age": getattr(patient, "age", None),
                "blood_group": getattr(
                    patient,
                    "blood_group",
                    None,
                ),
                "guardian_name": getattr(
                    patient,
                    "guardian_name",
                    None,
                ),
            },
        }

    # -----------------------------------------------------------------------
    # Doctor
    # -----------------------------------------------------------------------

    if user.role == "doctor":

        doctor_doc = db["doctors"].find_one(
            {
                "user_id": user.id
            }
        )

        doctor = (
            Doctor.model_validate(doctor_doc)
            if doctor_doc
            else None
        )

        return {
            "profile_id": getattr(doctor, "id", None),
            "extra": {
                "specialty": getattr(
                    doctor,
                    "specialty",
                    None,
                ),
                "hospital": getattr(
                    doctor,
                    "hospital",
                    None,
                ),
                "registration_no": getattr(
                    doctor,
                    "registration_no",
                    None,
                ),
            },
        }

    # -----------------------------------------------------------------------
    # Caregiver
    # -----------------------------------------------------------------------

    if user.role == "caregiver":

        caregiver_doc = db["caregivers"].find_one(
            {
                "user_id": user.id
            }
        )

        caregiver = (
            Caregiver.model_validate(caregiver_doc)
            if caregiver_doc
            else None
        )

        old_age_home_name = None

        if caregiver and caregiver.old_age_home_id:

            old_age_home_doc = db["old_age_homes"].find_one(
                {
                    "id": caregiver.old_age_home_id
                }
            )

            if old_age_home_doc:
                old_age_home_name = old_age_home_doc.get(
                    "name"
                )

        return {
            "profile_id": getattr(caregiver, "id", None),
            "extra": {
                "care_type": getattr(
                    caregiver,
                    "care_type",
                    None,
                ),
                "old_age_home_id": getattr(
                    caregiver,
                    "old_age_home_id",
                    None,
                ),
                "old_age_home": old_age_home_name,
                "staff_code": getattr(
                    caregiver,
                    "staff_code",
                    None,
                ),
            },
        }

    # -----------------------------------------------------------------------
    # Reviewer
    # -----------------------------------------------------------------------

    if user.role == "reviewer":

        reviewer_doc = db["reviewers"].find_one(
            {
                "user_id": user.id
            }
        )

        reviewer = (
            Reviewer.model_validate(reviewer_doc)
            if reviewer_doc
            else None
        )

        return {
            "profile_id": getattr(
                reviewer,
                "id",
                None,
            ),
            "extra": {
                "pharmacy_name": getattr(
                    reviewer,
                    "pharmacy_name",
                    None,
                ),
                "license_no": getattr(
                    reviewer,
                    "license_no",
                    None,
                ),
            },
        }

    return {
        "profile_id": None,
        "extra": {},
    }


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    payload: LoginRequest,
    db=Depends(get_db),
):

    email = payload.email.strip().lower()

    # -----------------------------------------------------------------------
    # MongoDB user lookup
    # -----------------------------------------------------------------------

    user_doc = db["users"].find_one(
        {
            "email": email
        }
    )

    if not user_doc:

        raise HTTPException(
            status_code=401,
            detail="Incorrect email address or password.",
        )

    try:
        user = User.model_validate(user_doc)

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to load account information.",
        ) from exc

    # -----------------------------------------------------------------------
    # Password verification
    # -----------------------------------------------------------------------

    if not verify_password(
        payload.password,
        user.password_hash,
    ):

        raise HTTPException(
            status_code=401,
            detail="Incorrect email address or password.",
        )

    # -----------------------------------------------------------------------
    # Profile
    # -----------------------------------------------------------------------

    profile = _profile_payload(
        db,
        user,
    )

    # -----------------------------------------------------------------------
    # Audit
    # -----------------------------------------------------------------------

    audit_service.log(
        db,
        "LOGIN",
        None,
        target=user.email,
        detail=f"role={user.role}",
    )

    # -----------------------------------------------------------------------
    # Response
    # -----------------------------------------------------------------------

    return TokenResponse(
        access_token=create_access_token(
            user.id,
            user.role,
            user.email,
        ),
        user=UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            **profile,
        ),
    )


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------

@router.post(
    "/register",
    response_model=TokenResponse,
)
def register(
    payload: RegisterRequest,
    db=Depends(get_db),
):

    email = payload.email.strip().lower()

    # -----------------------------------------------------------------------
    # Validate role
    # -----------------------------------------------------------------------

    allowed_roles = {
        "patient",
        "doctor",
        "caregiver",
        "reviewer",
    }

    if payload.role not in allowed_roles:

        raise HTTPException(
            status_code=400,
            detail="Unknown role.",
        )

    # -----------------------------------------------------------------------
    # Check existing account
    # -----------------------------------------------------------------------

    existing_user = db["users"].find_one(
        {
            "email": email
        }
    )

    if existing_user:

        raise HTTPException(
            status_code=400,
            detail=(
                "An account already exists for this "
                "email address."
            ),
        )

    # -----------------------------------------------------------------------
    # Generate user ID
    # -----------------------------------------------------------------------
    #
    # We keep the existing integer ID convention used by the application
    # instead of forcing the frontend/backend to immediately switch every
    # existing ID to ObjectId.
    #

    last_user = db["users"].find_one(
        sort=[
            ("id", -1)
        ]
    )

    next_user_id = (
        (last_user.get("id", 0) + 1)
        if last_user
        else 1
    )

    # -----------------------------------------------------------------------
    # Create user document
    # -----------------------------------------------------------------------

    user = User(
        id=next_user_id,
        email=email,
        password_hash=hash_password(
            payload.password
        ),
        full_name=payload.full_name.strip(),
        role=payload.role,
        phone=payload.phone,
    )

    user_doc = user.model_dump()

    db["users"].insert_one(
        user_doc
    )

    # -----------------------------------------------------------------------
    # Create role-specific profile
    # -----------------------------------------------------------------------

    if payload.role == "patient":

        last_patient = db["patients"].find_one(
            sort=[
                ("id", -1)
            ]
        )

        next_patient_id = (
            (last_patient.get("id", 0) + 1)
            if last_patient
            else 1
        )

        patient = Patient(
            id=next_patient_id,
            user_id=user.id,
            full_name=user.full_name,
            age=payload.age,
            gender=payload.gender,
            blood_group=payload.blood_group,
            guardian_name=payload.guardian_name,
            phone=payload.phone,

            # ---------------------------------------------------------------
            # New patient-controlled doctor relationship
            # ---------------------------------------------------------------
            doctor_ids=[],
        )

        db["patients"].insert_one(
            patient.model_dump()
        )

        # Existing consent behavior is preserved.
        #
        # This function will need to be converted to MongoDB when we
        # update consent_service.py.
        consent_service.ensure_default_consents(
            db,
            patient,
            commit=False,
        )

    elif payload.role == "doctor":

        last_doctor = db["doctors"].find_one(
            sort=[
                ("id", -1)
            ]
        )

        next_doctor_id = (
            (last_doctor.get("id", 0) + 1)
            if last_doctor
            else 1
        )

        doctor = Doctor(
            id=next_doctor_id,
            user_id=user.id,
            full_name=user.full_name,
            is_registered=True,
        )

        db["doctors"].insert_one(
            doctor.model_dump()
        )

    elif payload.role == "caregiver":

        last_caregiver = db["caregivers"].find_one(
            sort=[
                ("id", -1)
            ]
        )

        next_caregiver_id = (
            (last_caregiver.get("id", 0) + 1)
            if last_caregiver
            else 1
        )

        caregiver = Caregiver(
            id=next_caregiver_id,
            user_id=user.id,
            full_name=user.full_name,
        )

        db["caregivers"].insert_one(
            caregiver.model_dump()
        )

    elif payload.role == "reviewer":

        last_reviewer = db["reviewers"].find_one(
            sort=[
                ("id", -1)
            ]
        )

        next_reviewer_id = (
            (last_reviewer.get("id", 0) + 1)
            if last_reviewer
            else 1
        )

        reviewer = Reviewer(
            id=next_reviewer_id,
            user_id=user.id,
            full_name=user.full_name,
        )

        db["reviewers"].insert_one(
            reviewer.model_dump()
        )

    # -----------------------------------------------------------------------
    # Audit
    # -----------------------------------------------------------------------

    audit_service.log(
        db,
        "REGISTER",
        None,
        target=email,
        detail=f"role={payload.role}",
        commit=False,
    )

    # -----------------------------------------------------------------------
    # Resolve profile
    # -----------------------------------------------------------------------

    profile = _profile_payload(
        db,
        user,
    )

    return TokenResponse(
        access_token=create_access_token(
            user.id,
            user.role,
            user.email,
        ),
        user=UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            **profile,
        ),
    )


# ---------------------------------------------------------------------------
# Current user
# ---------------------------------------------------------------------------

@router.get(
    "/me",
    response_model=UserOut,
)
def me(
    principal: Principal = Depends(get_current_user),
    db=Depends(get_db),
):

    profile = _profile_payload(
        db,
        principal.user,
    )

    return UserOut(
        id=principal.user.id,
        email=principal.user.email,
        full_name=principal.user.full_name,
        role=principal.user.role,
        **profile,
    )