from typing import Literal

from pydantic import BaseModel, Field


DocumentType = Literal[
    "affidavit",
    "agreement_to_sell",
    "demand_notice",
    "employment_contract",
    "legal_notice",
    "mou",
    "nda",
    "partnership_deed",
    "power_of_attorney",
    "rental_agreement",
]


class DraftGenerationRequest(BaseModel):
    case_id: int = Field(gt=0)
    document_type: DocumentType
    overrides: dict[str, str] = Field(default_factory=dict)
    consent_to_external_processing: bool = False


class DraftEditRequest(BaseModel):
    content: str = Field(min_length=1, max_length=100000)
