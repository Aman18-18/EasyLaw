import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from modules.module3_drafting.services.rag.embedder import (
    MODEL_ID,
    MODEL_REVISION,
    get_embedder,
)
from modules.module3_drafting.services.rag.ingestion import ingest_corpora


def main():
    parser = argparse.ArgumentParser(
        description="Idempotently ingest Module 3 legal and template corpora."
    )
    parser.add_argument(
        "--include-ocr",
        action="store_true",
        help="Include OCR-derived legal PDFs after human review.",
    )
    parser.add_argument(
        "--ocr-reviewer",
        help="Named human reviewer; required when --include-ocr is used.",
    )
    args = parser.parse_args()

    results = ingest_corpora(
        embedder=get_embedder(),
        embedding_model_id=MODEL_ID,
        embedding_model_revision=MODEL_REVISION,
        include_ocr=args.include_ocr,
        human_ocr_reviewer=args.ocr_reviewer,
    )
    print(
        json.dumps(
            {
                "model": MODEL_ID,
                "revision": MODEL_REVISION,
                "documents": results,
                "counts": {
                    "indexed": sum(item["status"] == "indexed" for item in results),
                    "unchanged": sum(
                        item["status"] == "unchanged" for item in results
                    ),
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
