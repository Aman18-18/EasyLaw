from datetime import datetime, timezone

import psycopg
from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb

from database import get_connection
from .models import DraftEditRequest, DraftGenerationRequest
from .services.drafting import DraftingError, generate_case_draft
from .services.rag.citation_safety import (
    CitationValidationError,
    validate_edited_citations,
)
from .services.template_catalog import list_templates


router = APIRouter()

CASE_FIELDS = (
    "id",
    "full_name",
    "date_of_birth",
    "aadhar_last4",
    "address",
    "city",
    "state",
    "pin_code",
    "phone",
    "email",
    "case_type",
    "incident_date",
    "opposing_party",
    "claim_amount",
    "court_preference",
    "case_description",
    "fir_number",
    "fir_date",
    "police_station",
    "has_documents",
    "additional_entities",
    "created_at",
)


def _case_by_id(case_id):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT {', '.join(CASE_FIELDS)} FROM cases WHERE id = %s",
                (case_id,),
            )
            row = cursor.fetchone()
    if not row:
        return None
    result = dict(zip(CASE_FIELDS, row))
    result["created_at"] = (
        result["created_at"].isoformat() if result["created_at"] else None
    )
    return result


@router.get("/cases")
def get_cases():
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, full_name, case_type, city, state, created_at
                    FROM cases
                    ORDER BY created_at DESC
                    """
                )
                rows = cursor.fetchall()
        return {
            "cases": [
                {
                    "id": row[0],
                    "full_name": row[1],
                    "case_type": row[2],
                    "city": row[3],
                    "state": row[4],
                    "created_at": row[5].isoformat() if row[5] else None,
                }
                for row in rows
            ]
        }
    except psycopg.Error as error:
        raise HTTPException(
            status_code=503, detail="Module 3 case storage is unavailable."
        ) from error


@router.get("/templates")
def get_templates():
    templates = list_templates()
    indexed_counts = {}
    storage_ready = False
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT d.document_type, COUNT(DISTINCT d.id)
                    FROM template_documents AS d
                    JOIN template_chunks AS c ON c.document_id = d.id
                    WHERE d.is_current_version = TRUE
                    GROUP BY d.document_type
                    """
                )
                indexed_counts = dict(cursor.fetchall())
                cursor.execute("SELECT to_regclass('module3_drafts') IS NOT NULL")
                storage_ready = bool(cursor.fetchone()[0])
    except psycopg.Error:
        # Keep the catalog usable so the UI can explain that setup is needed.
        pass

    for template in templates:
        template["indexed"] = indexed_counts.get(template["document_type"], 0) > 0
        template["ready"] = (
            storage_ready and template["available"] and template["indexed"]
        )

    return {
        "templates": templates,
        "storage_ready": storage_ready,
        "setup_required": not storage_ready or any(
            template["available"] and not template["ready"]
            for template in templates
        ),
        "legal_authority_coverage": {
            "rental_agreement": "rental_agreement knowledge base",
            "other_document_types": "template structure only; no legal authorities indexed",
        },
    }


@router.get("/cases/{case_id}/prefill")
def get_case_prefill(case_id: int):
    try:
        case = _case_by_id(case_id)
    except psycopg.Error as error:
        raise HTTPException(
            status_code=503, detail="Module 3 case storage is unavailable."
        ) from error
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")

    fields = {
        "client_name": case["full_name"],
        "client_address": case["address"],
        "city": case["city"],
        "state": case["state"],
        "pin_code": case["pin_code"],
        "phone": case["phone"],
        "email": case["email"],
        "date_of_birth": case["date_of_birth"],
        "aadhar_last4": (
            f"XXXX-XXXX-{case['aadhar_last4']}" if case["aadhar_last4"] else None
        ),
        "case_type": case["case_type"],
        "incident_date": case["incident_date"],
        "opposing_party": case["opposing_party"],
        "claim_amount": case["claim_amount"],
        "court_preference": case["court_preference"],
        "case_description": case["case_description"],
        "fir_number": case["fir_number"],
        "fir_date": case["fir_date"],
        "police_station": case["police_station"],
        "additional_entities": case["additional_entities"],
    }
    return {"case_id": case_id, "fields": fields}


@router.get("/cases/{case_id}/drafts")
def get_case_drafts(case_id: int):
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT id FROM cases WHERE id = %s", (case_id,))
                if cursor.fetchone() is None:
                    raise HTTPException(status_code=404, detail="Case not found.")
                cursor.execute(
                    """
                    SELECT id, case_id, document_type, title, created_at, updated_at
                    FROM module3_drafts
                    WHERE case_id = %s
                    ORDER BY updated_at DESC, id DESC
                    """,
                    (case_id,),
                )
                rows = cursor.fetchall()
        return {
            "drafts": [
                {
                    "draft_id": row[0],
                    "case_id": row[1],
                    "document_type": row[2],
                    "title": row[3],
                    "created_at": row[4].isoformat() if row[4] else None,
                    "updated_at": row[5].isoformat() if row[5] else None,
                }
                for row in rows
            ]
        }
    except HTTPException:
        raise
    except psycopg.Error as error:
        raise HTTPException(
            status_code=503,
            detail="Module 3 draft storage is not initialized or is unavailable.",
        ) from error


@router.post("/drafts/generate")
def generate_draft(request: DraftGenerationRequest):
    if not request.consent_to_external_processing:
        raise HTTPException(
            status_code=400,
            detail=(
                "Confirm that case data may be sent to the configured Groq "
                "generation service."
            ),
        )
    try:
        case = _case_by_id(request.case_id)
        if case is None:
            raise HTTPException(status_code=404, detail="Case not found.")
        generated = generate_case_draft(
            case,
            request.document_type,
            request.overrides,
        )
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO module3_drafts (
                        case_id, template_document_id, document_type,
                        title, content, citations, metadata, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id, created_at, updated_at
                    """,
                    (
                        request.case_id,
                        generated["template_document_id"],
                        request.document_type,
                        f"{request.document_type.replace('_', ' ').title()} draft",
                        generated["content"],
                        Jsonb(generated["citations"]),
                        Jsonb(
                            {
                                "template_references": generated[
                                    "template_references"
                                ],
                                "embedding_model": generated["embedding_model"],
                                "generation_model": generated["generation_model"],
                            }
                        ),
                        datetime.now(timezone.utc),
                        datetime.now(timezone.utc),
                    ),
                )
                draft_id, created_at, updated_at = cursor.fetchone()
        return {
            "draft_id": draft_id,
            "case_id": request.case_id,
            "document_type": request.document_type,
            "title": f"{request.document_type.replace('_', ' ').title()} draft",
            "content": generated["content"],
            "citations": generated["citations"],
            "template_references": generated["template_references"],
            "created_at": created_at.isoformat(),
            "updated_at": updated_at.isoformat(),
            "external_provider": "Groq",
        }
    except HTTPException:
        raise
    except CitationValidationError as error:
        raise HTTPException(
            status_code=502,
            detail="Generated draft failed citation validation; it was not saved.",
        ) from error
    except DraftingError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except psycopg.Error as error:
        raise HTTPException(
            status_code=503,
            detail="Module 3 storage is not initialized or is unavailable.",
        ) from error


@router.get("/drafts/{draft_id}")
def get_draft(draft_id: int):
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, case_id, document_type, title, content,
                           citations, metadata, created_at, updated_at
                    FROM module3_drafts
                    WHERE id = %s
                    """,
                    (draft_id,),
                )
                row = cursor.fetchone()
    except psycopg.Error as error:
        raise HTTPException(
            status_code=503, detail="Module 3 draft storage is unavailable."
        ) from error
    if not row:
        raise HTTPException(status_code=404, detail="Draft not found.")
    return {
        "draft_id": row[0],
        "case_id": row[1],
        "document_type": row[2],
        "title": row[3],
        "content": row[4],
        "citations": row[5],
        "metadata": row[6],
        "template_references": (row[6] or {}).get("template_references", []),
        "created_at": row[7].isoformat() if row[7] else None,
        "updated_at": row[8].isoformat() if row[8] else None,
    }


@router.put("/drafts/{draft_id}")
def update_draft(draft_id: int, request: DraftEditRequest):
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT citations
                    FROM module3_drafts
                    WHERE id = %s
                    """,
                    (draft_id,),
                )
                citations_row = cursor.fetchone()
                if citations_row is None:
                    raise HTTPException(status_code=404, detail="Draft not found.")
                citations = validate_edited_citations(
                    request.content, citations_row[0] or []
                )
                cursor.execute(
                    """
                    UPDATE module3_drafts
                    SET content = %s, citations = %s, updated_at = %s
                    WHERE id = %s
                    RETURNING id, case_id, document_type, title, content,
                              citations, metadata, created_at, updated_at
                    """,
                    (
                        request.content,
                        Jsonb(citations),
                        datetime.now(timezone.utc),
                        draft_id,
                    ),
                )
                row = cursor.fetchone()
    except psycopg.Error as error:
        raise HTTPException(
            status_code=503, detail="Module 3 draft storage is unavailable."
        ) from error
    except CitationValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not row:
        raise HTTPException(status_code=404, detail="Draft not found.")
    return {
        "draft_id": row[0],
        "case_id": row[1],
        "document_type": row[2],
        "title": row[3],
        "content": row[4],
        "citations": row[5],
        "metadata": row[6],
        "template_references": (row[6] or {}).get("template_references", []),
        "created_at": row[7].isoformat() if row[7] else None,
        "updated_at": row[8].isoformat() if row[8] else None,
    }
