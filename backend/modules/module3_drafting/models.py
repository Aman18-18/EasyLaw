from pydantic import BaseModel
from typing import Optional


class DraftRequest(BaseModel):
    case_id: int
    template_type: str  # e.g. "legal_notice", "petition", "affidavit", "bail_application", etc.
    instructions: Optional[str] = None


class DraftUpdateRequest(BaseModel):
    title: Optional[str] = None
    content: str
