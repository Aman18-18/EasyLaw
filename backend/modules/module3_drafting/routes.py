from fastapi import APIRouter, HTTPException
from datetime import datetime
from database import get_connection
from core.notifier import manager
from .models import DraftRequest, DraftUpdateRequest
from .services.drafter import generate_draft

router = APIRouter()

CASE_COLUMNS = [
    "id", "full_name", "date_of_birth", "aadhar_last4",
    "address", "city", "state", "pin_code", "phone", "email",
    "case_type", "incident_date", "opposing_party",
    "claim_amount", "court_preference", "case_description",
    "fir_number", "fir_date", "police_station", "has_documents",
    "additional_entities", "created_at",
]


@router.post("/draft")
async def create_draft(req: DraftRequest):
    # 1. Fetch case data & recent meeting notes from DB
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cols_str = ", ".join(CASE_COLUMNS)
        cursor.execute(f"SELECT {cols_str} FROM cases WHERE id = %s", (req.case_id,))
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            raise HTTPException(status_code=404, detail=f"Case #{req.case_id} not found")

        case_data = dict(zip(CASE_COLUMNS, row))

        cursor.execute(
            """
            SELECT summary, action_items, decisions, risk_flags
            FROM meeting_notes
            WHERE case_id = %s
            ORDER BY created_at DESC
            LIMIT 3
            """,
            (req.case_id,),
        )
        note_rows = cursor.fetchall()
        meeting_notes = [
            {
                "summary": nr[0],
                "action_items": nr[1],
                "decisions": nr[2],
                "risk_flags": nr[3],
            }
            for nr in note_rows
        ]

        cursor.close()
        conn.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    # 2. Generate draft with Groq LLM
    try:
        result = generate_draft(
            case_data=case_data,
            template_type=req.template_type,
            instructions=req.instructions,
            meeting_notes=meeting_notes,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Draft generation error: {str(e)}")

    # 3. Save to drafts table
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO drafts (case_id, template_type, title, instructions, content, created_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, created_at
            """,
            (
                req.case_id,
                req.template_type,
                result["title"],
                req.instructions,
                result["content"],
                datetime.utcnow(),
            ),
        )
        saved = cursor.fetchone()
        draft_id = saved[0]
        created_at = str(saved[1])

        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error saving draft: {str(e)}")

    # 4. Broadcast WebSocket event
    await manager.broadcast({
        "event": "NEW_DRAFT",
        "data": {
            "id": draft_id,
            "case_id": req.case_id,
            "case_name": case_data.get("full_name"),
            "case_type": case_data.get("case_type"),
            "template_type": req.template_type,
            "title": result["title"],
            "created_at": created_at,
        },
    })

    return {
        "message": "Draft generated successfully",
        "draft": {
            "id": draft_id,
            "case_id": req.case_id,
            "case_name": case_data.get("full_name"),
            "case_type": case_data.get("case_type"),
            "template_type": req.template_type,
            "title": result["title"],
            "instructions": req.instructions,
            "content": result["content"],
            "created_at": created_at,
        },
    }


@router.get("/drafts")
def get_all_drafts():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT d.id, d.case_id, d.template_type, d.title, d.instructions,
                   d.content, d.created_at, c.full_name, c.case_type
            FROM drafts d
            LEFT JOIN cases c ON d.case_id = c.id
            ORDER BY d.created_at DESC
            """
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        drafts = [
            {
                "id": r[0],
                "case_id": r[1],
                "template_type": r[2],
                "title": r[3],
                "instructions": r[4],
                "content": r[5],
                "created_at": str(r[6]) if r[6] else "",
                "client_name": r[7],
                "case_type": r[8],
            }
            for r in rows
        ]
        return {"drafts": drafts, "count": len(drafts)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/drafts/{case_id}")
def get_drafts_by_case(case_id: int):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT d.id, d.case_id, d.template_type, d.title, d.instructions,
                   d.content, d.created_at, c.full_name, c.case_type
            FROM drafts d
            LEFT JOIN cases c ON d.case_id = c.id
            WHERE d.case_id = %s
            ORDER BY d.created_at DESC
            """,
            (case_id,),
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        drafts = [
            {
                "id": r[0],
                "case_id": r[1],
                "template_type": r[2],
                "title": r[3],
                "instructions": r[4],
                "content": r[5],
                "created_at": str(r[6]) if r[6] else "",
                "client_name": r[7],
                "case_type": r[8],
            }
            for r in rows
        ]
        return {"drafts": drafts, "count": len(drafts)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/draft/{draft_id}")
def get_single_draft(draft_id: int):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT d.id, d.case_id, d.template_type, d.title, d.instructions,
                   d.content, d.created_at, c.full_name, c.case_type
            FROM drafts d
            LEFT JOIN cases c ON d.case_id = c.id
            WHERE d.id = %s
            """,
            (draft_id,),
        )
        r = cursor.fetchone()
        cursor.close()
        conn.close()

        if not r:
            raise HTTPException(status_code=404, detail=f"Draft #{draft_id} not found")

        return {
            "draft": {
                "id": r[0],
                "case_id": r[1],
                "template_type": r[2],
                "title": r[3],
                "instructions": r[4],
                "content": r[5],
                "created_at": str(r[6]) if r[6] else "",
                "client_name": r[7],
                "case_type": r[8],
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/draft/{draft_id}")
def update_draft(draft_id: int, req: DraftUpdateRequest):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        if req.title is not None:
            cursor.execute(
                "UPDATE drafts SET content = %s, title = %s WHERE id = %s RETURNING id",
                (req.content, req.title, draft_id),
            )
        else:
            cursor.execute(
                "UPDATE drafts SET content = %s WHERE id = %s RETURNING id",
                (req.content, draft_id),
            )
        updated = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()

        if not updated:
            raise HTTPException(status_code=404, detail=f"Draft #{draft_id} not found")

        return {"message": "Draft updated successfully", "id": draft_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/draft/{draft_id}")
def delete_draft(draft_id: int):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM drafts WHERE id = %s RETURNING id", (draft_id,))
        deleted = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()

        if not deleted:
            raise HTTPException(status_code=404, detail=f"Draft #{draft_id} not found")

        return {"message": "Draft deleted successfully", "id": draft_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
