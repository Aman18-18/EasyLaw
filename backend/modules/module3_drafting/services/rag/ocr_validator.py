import re
from datetime import datetime, timezone
from pathlib import Path

from .pdf_extractor import extract_pdf_pages
from .text_cleaner import clean_pdf_text


SECTION_PATTERN = re.compile(r"(?m)^\s*(\d{1,3}[A-Z]?)\.\s+")
PROVISO_PATTERN = re.compile(r"\b(provided that|provided further that|provided, however)\b", re.I)
EXCEPTION_PATTERN = re.compile(r"\b(except|excluding|notwithstanding|unless)\b", re.I)
TABLE_PATTERN = re.compile(r"\S\s{2,}\S|\|")


def validate_ocr_pair(
    original_path: Path,
    ocr_path: Path,
    human_reviewer: str | None = None,
) -> dict:
    original_pages = extract_pdf_pages(original_path)
    ocr_pages = extract_pdf_pages(ocr_path)
    page_mapping = []
    findings = []

    if len(original_pages) != len(ocr_pages):
        findings.append(
            {
                "kind": "page_count_mismatch",
                "original_pages": len(original_pages),
                "ocr_pages": len(ocr_pages),
            }
        )

    for page_number, ocr_page in enumerate(ocr_pages, start=1):
        source_page = (
            original_pages[page_number - 1]
            if page_number <= len(original_pages)
            else None
        )
        ocr_text = clean_pdf_text(ocr_page["text"])
        source_text = clean_pdf_text(source_page["text"]) if source_page else ""

        features = {
            "section_numbers": SECTION_PATTERN.findall(ocr_text),
            "headings": [
                line.strip()
                for line in ocr_text.splitlines()
                if SECTION_PATTERN.match(line)
            ],
            "table_like_lines": sum(
                bool(TABLE_PATTERN.search(line)) for line in ocr_text.splitlines()
            ),
            "provisos": len(PROVISO_PATTERN.findall(ocr_text)),
            "exceptions": len(EXCEPTION_PATTERN.findall(ocr_text)),
        }
        source_features = None
        if source_text:
            source_features = {
                "section_numbers": SECTION_PATTERN.findall(source_text),
                "headings": [
                    line.strip()
                    for line in source_text.splitlines()
                    if SECTION_PATTERN.match(line)
                ],
                "table_like_lines": sum(
                    bool(TABLE_PATTERN.search(line))
                    for line in source_text.splitlines()
                ),
                "provisos": len(PROVISO_PATTERN.findall(source_text)),
                "exceptions": len(EXCEPTION_PATTERN.findall(source_text)),
            }

        if not ocr_text:
            findings.append(
                {"kind": "empty_ocr_page", "ocr_page_number": page_number}
            )
        if source_features:
            source_sections = set(source_features["section_numbers"])
            ocr_sections = set(features["section_numbers"])
            missing_sections = sorted(source_sections - ocr_sections)
            if missing_sections:
                findings.append(
                    {
                        "kind": "section_number_mismatch",
                        "page_number": page_number,
                        "missing_from_ocr": missing_sections,
                    }
                )
            missing_headings = sorted(
                set(source_features["headings"]) - set(features["headings"])
            )
            if missing_headings:
                findings.append(
                    {
                        "kind": "heading_mismatch",
                        "page_number": page_number,
                        "missing_from_ocr": missing_headings,
                    }
                )
            for feature_name in ("table_like_lines", "provisos", "exceptions"):
                if features[feature_name] < source_features[feature_name]:
                    findings.append(
                        {
                            "kind": f"{feature_name}_mismatch",
                            "page_number": page_number,
                            "source_count": source_features[feature_name],
                            "ocr_count": features[feature_name],
                        }
                    )

        page_mapping.append(
            {
                "original_pdf_page_number": page_number if source_page else None,
                "ocr_pdf_page_number": page_number,
                "mapping": "same_index_requires_visual_confirmation",
                "features": features,
                "source_features": source_features,
                "text_comparison_available": bool(source_text),
            }
        )

    failed = bool(findings) or len(original_pages) != len(ocr_pages)
    approved = bool(human_reviewer and human_reviewer.strip()) and not failed
    return {
        "original_file": str(original_path),
        "ocr_file": str(ocr_path),
        "page_count_match": len(original_pages) == len(ocr_pages),
        "page_mapping": page_mapping,
        "findings": findings,
        "status": "failed" if failed else ("passed" if approved else "needs_human_review"),
        "human_review_required": not approved,
        "human_reviewer": human_reviewer.strip() if approved else None,
        "reviewed_at": (
            datetime.now(timezone.utc).isoformat() if approved else None
        ),
    }
