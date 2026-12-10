import argparse
import json
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from psycopg import ClientCursor

from database import create_tables, get_connection
from modules.module3_drafting.services.rag.embedder import (
    MODEL_ID,
    MODEL_REVISION,
    get_embedder,
)
from modules.module3_drafting.services.rag.ingestion import ingest_corpora


MIGRATION_PATH = BACKEND_ROOT / "migrations" / "001_module3_rag.sql"


def apply_migration():
    migration = MIGRATION_PATH.read_text(encoding="utf-8")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass('cases')")
            if cursor.fetchone()[0] is None:
                raise RuntimeError(
                    "The cases table is unavailable. Run the application database "
                    "setup before configuring Module 3."
                )
        connection.commit()
        with ClientCursor(connection) as cursor:
            cursor.execute(migration)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Initialize Module 3's database schema and ingest the default "
            "non-OCR legal corpus and document templates."
        )
    )
    parser.add_argument(
        "--include-ocr",
        action="store_true",
        help="Include OCR PDFs after visual human review.",
    )
    parser.add_argument(
        "--ocr-reviewer",
        help="Name of the human reviewer; required with --include-ocr.",
    )
    args = parser.parse_args()

    create_tables()
    apply_migration()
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
