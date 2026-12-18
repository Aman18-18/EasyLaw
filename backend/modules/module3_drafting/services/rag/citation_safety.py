import re


CITATION_MARKER = re.compile(r"\[L(\d+)\]")
TEMPLATE_MARKER = re.compile(r"\[T\d+\]")
LEGAL_SECTION_REFERENCE = re.compile(
    r"(?:\b(?:section|sections|sec\.|s\.)\s+\d+[A-Z]?"
    r"|\barticle\s+\d+[A-Z]?"
    r"|§\s*\d+[A-Z]?"
    r"|\b(?:Act|Rules)\s*,?\s*\d{4}\b)",
    re.IGNORECASE,
)


class CitationValidationError(ValueError):
    pass


def _validate_references(draft_text, allowed_markers):
    if TEMPLATE_MARKER.search(draft_text):
        raise CitationValidationError(
            "Generated draft used a template reference as a citation."
        )
    used = []
    for match in CITATION_MARKER.finditer(draft_text):
        marker = f"[L{match.group(1)}]"
        if marker not in allowed_markers:
            raise CitationValidationError(
                f"Generated draft contains an unknown citation marker: {marker}"
            )
        if marker not in used:
            used.append(marker)
    for sentence in re.split(r"(?<=[.!?])\s+", draft_text):
        if LEGAL_SECTION_REFERENCE.search(sentence) and not CITATION_MARKER.search(
            sentence
        ):
            raise CitationValidationError(
                "Generated draft contains a legal reference without a "
                "retrieved-source citation."
            )
    return used


def validate_legal_citations(draft_text, legal_sources):
    markers = {
        f"[L{index}]": source
        for index, source in enumerate(legal_sources, start=1)
    }
    used = _validate_references(draft_text, set(markers))

    citations = []
    for marker in used:
        source = markers[marker]
        citations.append(
            {
                "marker": marker,
                "document_title": source["document_title"],
                "act_name": source.get("act_name"),
                "section_number": source.get("section_number"),
                "source_file": source["source_file"],
                "page_map": source["page_map"],
            }
        )
    return citations


def validate_edited_citations(draft_text, existing_citations):
    citations_by_marker = {
        citation["marker"]: citation for citation in existing_citations
    }
    used = _validate_references(draft_text, set(citations_by_marker))
    return [citations_by_marker[marker] for marker in used]
