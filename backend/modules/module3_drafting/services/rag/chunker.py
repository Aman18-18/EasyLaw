import re


SECTION_HEADING = re.compile(
    r"^\s*(?P<section>\d{1,3}[A-Z]?)\.\s+"
    r"(?P<heading>(?:\(\d+\)\s*)?[\W_]*[^\W\d_][^\n]{2,180})\s*$"
)


def _new_chunk(section_number, heading, parts, page_numbers):
    text = "\n".join(part for part in parts if part).strip()
    if not text:
        return None
    return {
        "section_number": section_number,
        "heading": heading,
        "text": text,
        "page_map": [
            {"pdf_page_number": number, "printed_page_label": None}
            for number in sorted(set(page_numbers))
        ],
    }


def _split_long_chunk(chunk, max_chars, overlap_chars):
    text = chunk["text"]
    if len(text) <= max_chars:
        return [chunk]

    pieces = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            boundary = text.rfind("\n", start + max_chars // 2, end)
            if boundary > start:
                end = boundary
        piece = dict(chunk)
        piece["text"] = text[start:end].strip()
        pieces.append(piece)
        if end == len(text):
            break
        start = max(start + 1, end - overlap_chars)
    return pieces


def chunk_pages(pages, max_chars=1800, overlap_chars=220):
    chunks = []
    section_number = None
    heading = None
    parts = []
    page_numbers = []
    last_section_key = None

    def flush():
        chunk = _new_chunk(section_number, heading, parts, page_numbers)
        if chunk:
            chunks.extend(_split_long_chunk(chunk, max_chars, overlap_chars))

    for page in pages:
        page_number = page["page_number"]
        lines = page["text"].splitlines()
        for line in lines:
            match = SECTION_HEADING.match(line)
            if match:
                number = re.match(r"\d+", match.group("section"))
                suffix = match.group("section")[len(number.group(0)) :]
                section_key = (int(number.group(0)), suffix)
                if last_section_key is not None and section_key <= last_section_key:
                    match = None
            if match:
                flush()
                section_number = match.group("section")
                heading = match.group("heading").strip()
                parts = [line.strip()]
                page_numbers = [page_number]
                last_section_key = section_key
                continue

            if not parts:
                section_number = None
                heading = None
            parts.append(line)
            if page_number not in page_numbers:
                page_numbers.append(page_number)

        if not lines and page_number not in page_numbers:
            page_numbers.append(page_number)

    flush()
    return [chunk for chunk in chunks if chunk["text"]]
