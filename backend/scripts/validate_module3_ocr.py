import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from modules.module3_drafting.services.rag.corpus import (
    discover_legal_documents,
)
from modules.module3_drafting.services.rag.ocr_validator import (
    validate_ocr_pair,
)


def main():
    reports = []
    for document in discover_legal_documents(include_ocr=True):
        if document["extraction_method"] != "provided_ocr_copy":
            continue
        reports.append(
            validate_ocr_pair(
                document["original_path"],
                document["extraction_path"],
            )
        )
    print(json.dumps(reports, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
