import hashlib

from pgvector import Vector
from psycopg.types.json import Jsonb

from .chunker import chunk_pages
from .corpus import discover_legal_documents, discover_template_documents
from .ocr_validator import validate_ocr_pair
from .pdf_extractor import extract_pdf_pages
from .storage import get_rag_connection
from .text_cleaner import clean_pdf_text


CHUNKER_VERSION = "section-aware-v1"

CORPORA = {
    "legal": ("legal_documents", "legal_chunks"),
    "template": ("template_documents", "template_chunks"),
}


def _version_fingerprint(source_sha256, extraction_sha256):
    value = f"{source_sha256}:{extraction_sha256}".encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def _document_page_mapping(pages):
    return [
        {
            "original_pdf_page_number": page["page_number"],
            "extraction_pdf_page_number": page["page_number"],
            "printed_page_label": None,
            "mapping": "identity_native_pdf_text",
        }
        for page in pages
    ]


def _map_chunk_pages(chunks, page_mapping):
    for chunk in chunks:
        mapped_pages = []
        for extraction_page in chunk["page_map"]:
            extraction_number = extraction_page["pdf_page_number"]
            if extraction_number > len(page_mapping):
                raise ValueError(
                    "A chunk page is missing from the source-to-extraction mapping."
                )
            mapping = page_mapping[extraction_number - 1]
            original_number = mapping.get("original_pdf_page_number")
            if original_number is None:
                raise ValueError(
                    "A chunk page cannot be mapped to an original source page."
                )
            mapped_pages.append(
                {
                    "pdf_page_number": original_number,
                    "original_pdf_page_number": original_number,
                    "extraction_pdf_page_number": extraction_number,
                    "ocr_pdf_page_number": mapping.get("ocr_pdf_page_number"),
                    "printed_page_label": mapping.get("printed_page_label"),
                    "mapping": mapping.get("mapping", "verified_page_mapping"),
                }
            )
        chunk["page_map"] = mapped_pages


def _persist_document(connection, document, page_mapping, ocr_provenance):
    document_table, _ = CORPORA[
        "legal" if document["source_type"] != "template" else "template"
    ]
    version_fingerprint = _version_fingerprint(
        document["source_sha256"], document["extraction_sha256"]
    )
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            UPDATE {document_table}
            SET is_current_version = FALSE
            WHERE document_key = %s AND version_fingerprint <> %s
            """,
            (document["document_key"], version_fingerprint),
        )
        cursor.execute(
            f"""
            INSERT INTO {document_table} (
                document_key, version_fingerprint, document_type,
                jurisdiction, document_title, act_name, source_type,
                source_file, source_sha256, extraction_file,
                extraction_sha256, extraction_method, ocr_provenance,
                page_mapping, effective_date, is_current_version
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, TRUE
            )
            ON CONFLICT (document_key, version_fingerprint)
            DO UPDATE SET
                is_current_version = TRUE,
                ocr_provenance = EXCLUDED.ocr_provenance,
                page_mapping = EXCLUDED.page_mapping
            RETURNING id
            """,
            (
                document["document_key"],
                version_fingerprint,
                document["document_type"],
                document["jurisdiction"],
                document["document_title"],
                document["act_name"],
                document["source_type"],
                document["source_file"],
                document["source_sha256"],
                document["extraction_file"],
                document["extraction_sha256"],
                document["extraction_method"],
                Jsonb(ocr_provenance),
                Jsonb(page_mapping),
                document["effective_date"],
            ),
        )
        return cursor.fetchone()[0]


def _existing_chunk_count(
    connection,
    document_table,
    chunk_table,
    document,
    embedding_model_id,
    embedding_model_revision,
):
    version_fingerprint = _version_fingerprint(
        document["source_sha256"], document["extraction_sha256"]
    )
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT d.id, COUNT(c.id)
            FROM {document_table} AS d
            LEFT JOIN {chunk_table} AS c
              ON c.document_id = d.id
             AND c.chunker_version = %s
             AND c.embedding_model_id = %s
             AND c.embedding_model_revision = %s
            WHERE d.document_key = %s
              AND d.version_fingerprint = %s
            GROUP BY d.id
            """,
            (
                CHUNKER_VERSION,
                embedding_model_id,
                embedding_model_revision,
                document["document_key"],
                version_fingerprint,
            ),
        )
        return cursor.fetchone()


def _persist_chunks(
    connection,
    chunk_table,
    document_id,
    chunks,
    embeddings,
    embedding_model_id,
    embedding_model_revision,
):
    with connection.cursor() as cursor:
        for chunk_index, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            cursor.execute(
                f"""
                INSERT INTO {chunk_table} (
                    document_id, chunk_index, section_number, heading,
                    chunk_text, page_map, chunker_version,
                    embedding_model_id, embedding_model_revision,
                    embedding, search_vector
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    to_tsvector('simple', concat_ws(' ', %s, %s, %s))
                )
                ON CONFLICT (
                    document_id, chunker_version, embedding_model_id,
                    embedding_model_revision, chunk_index
                )
                DO UPDATE SET
                    section_number = EXCLUDED.section_number,
                    heading = EXCLUDED.heading,
                    chunk_text = EXCLUDED.chunk_text,
                    page_map = EXCLUDED.page_map,
                    embedding = EXCLUDED.embedding,
                    search_vector = EXCLUDED.search_vector
                """,
                (
                    document_id,
                    chunk_index,
                    chunk["section_number"],
                    chunk["heading"],
                    chunk["text"],
                    Jsonb(chunk["page_map"]),
                    CHUNKER_VERSION,
                    embedding_model_id,
                    embedding_model_revision,
                    Vector(embedding),
                    chunk["heading"],
                    chunk["section_number"],
                    chunk["text"],
                ),
            )
        cursor.execute(
            f"""
            DELETE FROM {chunk_table}
            WHERE document_id = %s
              AND chunker_version = %s
              AND embedding_model_id = %s
              AND embedding_model_revision = %s
              AND chunk_index >= %s
            """,
            (
                document_id,
                CHUNKER_VERSION,
                embedding_model_id,
                embedding_model_revision,
                len(chunks),
            ),
        )


def _index_document(
    document,
    embedder,
    embedding_model_id,
    embedding_model_revision,
    human_ocr_reviewer=None,
):
    corpus = "template" if document["source_type"] == "template" else "legal"
    document_table, chunk_table = CORPORA[corpus]
    pages = extract_pdf_pages(document["extraction_path"])
    for page in pages:
        page["text"] = clean_pdf_text(page["text"])
    chunks = chunk_pages(pages)
    if not chunks:
        raise ValueError(f"No text chunks extracted from {document['source_file']}")

    if document["extraction_method"] == "provided_ocr_copy":
        validation = validate_ocr_pair(
            document["original_path"],
            document["extraction_path"],
            human_reviewer=human_ocr_reviewer,
        )
        if validation["status"] != "passed":
            raise ValueError(
                f"OCR validation did not pass for {document['source_file']}"
            )
        page_mapping = validation["page_mapping"]
        ocr_provenance = {
            **document["ocr_provenance"],
            "validation_status": validation["status"],
            "reviewer": validation["human_reviewer"],
            "reviewed_at": validation["reviewed_at"],
        }
    else:
        page_mapping = _document_page_mapping(pages)
        ocr_provenance = document["ocr_provenance"]
    _map_chunk_pages(chunks, page_mapping)

    with get_rag_connection() as connection:
        existing = _existing_chunk_count(
            connection,
            document_table,
            chunk_table,
            document,
            embedding_model_id,
            embedding_model_revision,
        )
    if existing is not None and existing[1] == len(chunks):
        return {
            "document": document["source_file"],
            "status": "unchanged",
            "chunks": existing[1],
        }

    embeddings = embedder.encode_documents(
        [chunk["text"] for chunk in chunks]
    )
    expected_dimension = getattr(embedder, "dimension", None)
    if len(embeddings) != len(chunks):
        raise ValueError("The embedding model returned an incomplete batch.")
    if expected_dimension is not None and any(
        len(embedding) != expected_dimension for embedding in embeddings
    ):
        raise ValueError(
            "The embedding model dimension does not match its configured dimension."
        )
    with get_rag_connection() as connection:
        with connection.transaction():
            document_id = _persist_document(
                connection, document, page_mapping, ocr_provenance
            )
            _persist_chunks(
                connection,
                chunk_table,
                document_id,
                chunks,
                embeddings,
                embedding_model_id,
                embedding_model_revision,
            )
    return {
        "document": document["source_file"],
        "status": "indexed",
        "chunks": len(chunks),
    }


def ingest_corpora(
    embedder,
    embedding_model_id,
    embedding_model_revision,
    include_ocr=False,
    human_ocr_reviewer=None,
):
    if include_ocr and not human_ocr_reviewer:
        raise ValueError(
            "A named human OCR reviewer is required to ingest OCR-derived PDFs."
        )

    results = []
    documents = discover_legal_documents(include_ocr=include_ocr)
    documents.extend(discover_template_documents())
    for document in documents:
        results.append(
            _index_document(
                document,
                embedder,
                embedding_model_id,
                embedding_model_revision,
                human_ocr_reviewer=human_ocr_reviewer,
            )
        )
    return results
