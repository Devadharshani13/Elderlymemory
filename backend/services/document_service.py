# backend/services/document_service.py

from datetime import datetime, timezone
from typing import Optional

from models import Document


def _next_id(db) -> int:
    latest = db["documents"].find_one({}, sort=[("id", -1)])
    return (latest.get("id", 0) if latest else 0) + 1


def create_document(
    db,
    patient_id: int,
    filename: str,
    file_path: Optional[str] = None,
    content_type: Optional[str] = None,
    size_bytes: Optional[int] = None,
    uploaded_by_user_id: Optional[int] = None,
    doctor_id: Optional[int] = None,
    **kwargs,
):
    """
    Create a document record in MongoDB.

    IMPORTANT:
    doctor_id is historical provenance only.
    Uploading a document must NOT create or modify
    the patient's active doctor relationship.
    """

    document = Document(
        id=_next_id(db),
        patient_id=patient_id,
        filename=filename,
        file_path=file_path,
        content_type=content_type,
        size_bytes=size_bytes,
        uploaded_by_user_id=uploaded_by_user_id,
        doctor_id=doctor_id,
        created_at=datetime.now(timezone.utc),
        **{
            key: value
            for key, value in kwargs.items()
            if key in Document.model_fields
        },
    )

    db["documents"].insert_one(document.model_dump())

    return document


def get_document(
    db,
    document_id: int,
) -> Optional[Document]:

    document = db["documents"].find_one(
        {"id": document_id}
    )

    if not document:
        return None

    return Document.model_validate(document)


def list_patient_documents(
    db,
    patient_id: int,
):
    documents = list(
        db["documents"]
        .find({"patient_id": patient_id})
        .sort("created_at", -1)
    )

    return [
        Document.model_validate(document)
        for document in documents
    ]


def update_document(
    db,
    document_id: int,
    **updates,
):
    document = db["documents"].find_one(
        {"id": document_id}
    )

    if not document:
        return None

    allowed_fields = set(Document.model_fields)

    updates = {
        key: value
        for key, value in updates.items()
        if key in allowed_fields and key != "id"
    }

    if not updates:
        return Document.model_validate(document)

    db["documents"].update_one(
        {"id": document_id},
        {"$set": updates},
    )

    updated = db["documents"].find_one(
        {"id": document_id}
    )

    return Document.model_validate(updated)


def delete_document(
    db,
    document_id: int,
) -> bool:

    result = db["documents"].delete_one(
        {"id": document_id}
    )

    return result.deleted_count > 0