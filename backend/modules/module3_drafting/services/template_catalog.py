from pathlib import Path

from .rag.corpus import TEMPLATE_ROOT


TEMPLATE_LABELS = {
    "affidavit": "Affidavit",
    "agreement_to_sell": "Agreement to Sell",
    "demand_notice": "Demand Notice",
    "employment_contract": "Employment Contract",
    "legal_notice": "Legal Notice",
    "mou": "Memorandum of Understanding",
    "nda": "Non-Disclosure Agreement",
    "partnership_deed": "Partnership Deed",
    "power_of_attorney": "Power of Attorney",
    "rental_agreement": "Rental Agreement",
}


def list_templates():
    templates = []
    for document_type, label in TEMPLATE_LABELS.items():
        files = sorted((TEMPLATE_ROOT / document_type).glob("*.pdf"))
        templates.append(
            {
                "document_type": document_type,
                "label": label,
                "available": bool(files),
                "source_file": (
                    files[0].relative_to(TEMPLATE_ROOT.parents[2]).as_posix()
                    if files
                    else None
                ),
            }
        )
    return templates


def get_template_path(document_type: str) -> Path:
    if document_type not in TEMPLATE_LABELS:
        raise ValueError(f"Unknown document type: {document_type}")
    files = sorted((TEMPLATE_ROOT / document_type).glob("*.pdf"))
    if not files:
        raise FileNotFoundError(
            f"No PDF template is configured for {document_type}"
        )
    return files[0]
