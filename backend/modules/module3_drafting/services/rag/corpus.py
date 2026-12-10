import hashlib
from pathlib import Path

from .pdf_extractor import extract_pdf_pages


BACKEND_ROOT = Path(__file__).resolve().parents[4]
KNOWLEDGE_ROOT = BACKEND_ROOT / "knowledge_base" / "rental_agreement"
TEMPLATE_ROOT = (
    BACKEND_ROOT / "modules" / "module3_drafting" / "templates"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _relative_backend_path(path: Path) -> str:
    return path.relative_to(BACKEND_ROOT).as_posix()


def _text_quality(path: Path) -> tuple[int, int]:
    pages = extract_pdf_pages(path)
    usable_pages = sum(len(page["text"].strip()) >= 40 for page in pages)
    total_chars = sum(len(page["text"].strip()) for page in pages)
    return usable_pages, total_chars


def _title_from_filename(path: Path) -> str:
    title = path.stem
    for prefix in ("IND_", "UP_"):
        title = title.removeprefix(prefix)
    return title.replace("_", " ").strip()


def _jurisdiction(path: Path) -> str:
    if path.name.startswith("UP_"):
        return "Uttar Pradesh, India"
    if path.name.startswith("IND_"):
        return "India"
    return "India"


def _ocr_candidates():
    return {
        path.stem.removesuffix("_OCR"): path
        for path in (KNOWLEDGE_ROOT / "ocr_processed").glob("*_OCR.pdf")
    }


def discover_legal_documents(include_ocr=False):
    ocr_by_stem = _ocr_candidates()
    directories = (
        ("legislation", KNOWLEDGE_ROOT / "legislation"),
        ("rules_and_notifications", KNOWLEDGE_ROOT / "rules_and_notifications"),
    )
    documents = []

    for source_type, directory in directories:
        for original_path in sorted(directory.glob("*.pdf")):
            usable_pages, total_chars = _text_quality(original_path)
            page_count = len(extract_pdf_pages(original_path))
            quality_ok = (
                total_chars >= 1000
                and usable_pages / max(page_count, 1) >= 0.75
            )
            extraction_path = original_path
            extraction_method = "native_pdf_text"

            if not quality_ok:
                candidate = ocr_by_stem.get(original_path.stem)
                if not candidate or not include_ocr:
                    continue
                extraction_path = candidate
                extraction_method = "provided_ocr_copy"

            title = _title_from_filename(original_path)
            documents.append(
                {
                    "document_key": f"legal:{_relative_backend_path(original_path)}",
                    "document_type": "rental_agreement",
                    "jurisdiction": _jurisdiction(original_path),
                    "document_title": title,
                    "act_name": title if source_type == "legislation" else None,
                    "source_type": source_type,
                    "source_file": _relative_backend_path(original_path),
                    "source_sha256": _sha256(original_path),
                    "extraction_file": _relative_backend_path(extraction_path),
                    "extraction_sha256": _sha256(extraction_path),
                    "extraction_method": extraction_method,
                    "ocr_provenance": {
                        "provided_ocr_copy": extraction_method
                        == "provided_ocr_copy",
                        "ocr_file": (
                            _relative_backend_path(extraction_path)
                            if extraction_method == "provided_ocr_copy"
                            else None
                        ),
                        "tool": None,
                        "tool_version": None,
                    },
                    "effective_date": None,
                    "original_path": original_path,
                    "extraction_path": extraction_path,
                }
            )
    return documents


def discover_template_documents():
    documents = []
    for template_path in sorted(TEMPLATE_ROOT.rglob("*.pdf")):
        relative = _relative_backend_path(template_path)
        document_type = template_path.parent.name
        title = _title_from_filename(template_path)
        documents.append(
            {
                "document_key": f"template:{relative}",
                "document_type": document_type,
                "jurisdiction": "India",
                "document_title": title,
                "act_name": None,
                "source_type": "template",
                "source_file": relative,
                "source_sha256": _sha256(template_path),
                "extraction_file": relative,
                "extraction_sha256": _sha256(template_path),
                "extraction_method": "native_pdf_text",
                "ocr_provenance": {
                    "provided_ocr_copy": False,
                    "ocr_file": None,
                    "tool": None,
                    "tool_version": None,
                },
                "effective_date": None,
                "original_path": template_path,
                "extraction_path": template_path,
            }
        )
    return documents
