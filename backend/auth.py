"""Authentication dependencies and role guards."""

from typing import Optional

from fastapi import Depends, Header, HTTPException, status

from database import get_db
from models import (
    Caregiver,
    Doctor,
    Patient,
    Reviewer,
    User,
)
from utils.security import decode_access_token


class Principal:
    """The authenticated user plus their resolved role profile."""

    def __init__(self, user: User, profile=None):
        self.user = user
        self.profile = profile

    @property
    def id(self) -> int:
        return self.user.id

    @property
    def role(self) -> str:
        return self.user.role

    @property
    def name(self) -> str:
        return self.user.full_name

    @property
    def profile_id(self) -> Optional[int]:
        return getattr(self.profile, "id", None)

    @property
    def patient_id(self) -> Optional[int]:
        if self.user.role == "patient" and self.profile:
            return self.profile.id

        return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _user_id_from_token(value) -> Optional[int]:
    """
    Convert the JWT subject into the application's integer user ID.

    JWT subjects are commonly stored as strings, while the application
    currently uses integer application-level IDs.
    """

    if value is None:
        return None

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Resolve role profile
# ---------------------------------------------------------------------------

def _resolve_profile(db, user: User):
    """
    Resolve the profile belonging to the authenticated user's role.

    MongoDB replaces the old SQLAlchemy relationship queries.
    """

    if not user.id:
        return None

    if user.role == "patient":

        document = db["patients"].find_one(
            {
                "user_id": user.id
            }
        )

        if not document:
            return None

        return Patient.model_validate(document)

    if user.role == "doctor":

        document = db["doctors"].find_one(
            {
                "user_id": user.id
            }
        )

        if not document:
            return None

        return Doctor.model_validate(document)

    if user.role == "caregiver":

        document = db["caregivers"].find_one(
            {
                "user_id": user.id
            }
        )

        if not document:
            return None

        return Caregiver.model_validate(document)

    if user.role == "reviewer":

        document = db["reviewers"].find_one(
            {
                "user_id": user.id
            }
        )

        if not document:
            return None

        return Reviewer.model_validate(document)

    return None


# ---------------------------------------------------------------------------
# Current authenticated user
# ---------------------------------------------------------------------------

def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db=Depends(get_db),
) -> Principal:

    # -----------------------------------------------------------------------
    # Authorization header
    # -----------------------------------------------------------------------

    if not authorization or not authorization.lower().startswith("bearer "):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to continue.",
        )

    token = authorization.split(
        " ",
        1,
    )[1].strip()

    # -----------------------------------------------------------------------
    # Decode JWT
    # -----------------------------------------------------------------------

    payload = decode_access_token(token)

    if not payload:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please sign in again.",
        )

    # -----------------------------------------------------------------------
    # Extract user ID
    # -----------------------------------------------------------------------

    user_id = _user_id_from_token(
        payload.get("sub")
    )

    if user_id is None:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    # -----------------------------------------------------------------------
    # MongoDB user lookup
    # -----------------------------------------------------------------------

    document = db["users"].find_one(
        {
            "id": user_id
        }
    )

    if not document:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found.",
        )

    # -----------------------------------------------------------------------
    # Convert MongoDB document to application model
    # -----------------------------------------------------------------------

    try:

        user = User.model_validate(document)

    except Exception as exc:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load your account information.",
        ) from exc

    # -----------------------------------------------------------------------
    # Resolve patient / doctor / caregiver / reviewer profile
    # -----------------------------------------------------------------------

    profile = _resolve_profile(
        db,
        user,
    )

    return Principal(
        user,
        profile,
    )


# ---------------------------------------------------------------------------
# Role guard
# ---------------------------------------------------------------------------

def require_roles(*roles: str):

    def dependency(
        principal: Principal = Depends(get_current_user),
    ) -> Principal:

        if principal.role not in roles:

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this information.",
            )

        return principal

    return dependency