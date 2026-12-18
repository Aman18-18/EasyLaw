import re

from pgvector import Vector

from .storage import get_rag_connection


RRF_CONSTANT = 60


def reciprocal_rank_fusion(*ranked_lists, limit=8):
    fused = {}
    for ranked_list in ranked_lists:
        for rank, result in enumerate(ranked_list, start=1):
            chunk_id = result["chunk_id"]
            if chunk_id not in fused:
                fused[chunk_id] = dict(result, fusion_score=0.0)
            fused[chunk_id]["fusion_score"] += 1 / (RRF_CONSTANT + rank)
    return sorted(
        fused.values(),
        key=lambda item: item["fusion_score"],
        reverse=True,
    )[:limit]


def _section_query(query):
    match = re.search(r"\b(?:section|sec\.?)\s*(\d+[A-Z]?)\b", query, re.I)
    return match.group(1) if match else None


def _query_rows(cursor, query):
    return [
        {
            "chunk_id": row[0],
            "document_id": row[1],
            "document_title": row[2],
            "act_name": row[3],
            "source_file": row[4],
            "source_type": row[5],
            "section_number": row[6],
            "page_map": row[7],
            "text": row[8],
            "semantic_similarity": row[9],
        }
        for row in cursor.fetchall()
    ]


def _retrieve_from_corpus(
    query,
    embedding,
    document_type,
    jurisdiction_filter,
    document_table,
    chunk_table,
    top_k,
):
    section_number = _section_query(query)
    with get_rag_connection() as connection:
        with connection.cursor() as cursor:
            semantic = []
            if embedding is not None:
                cursor.execute(
                    f"""
                    SELECT c.id, d.id, d.document_title, d.act_name,
                           d.source_file, d.source_type, c.section_number,
                           c.page_map, c.chunk_text,
                           1 - (c.embedding <=> %s) AS semantic_similarity
                    FROM {chunk_table} AS c
                    JOIN {document_table} AS d ON d.id = c.document_id
                    WHERE d.is_current_version = TRUE
                      AND d.document_type = %s
                      AND (%s = 'all' OR d.document_type = %s)
                      AND (%s = 'all' OR d.jurisdiction = ANY(%s))
                      AND c.embedding IS NOT NULL
                    ORDER BY c.embedding <=> %s
                    LIMIT %s
                    """,
                    (
                        Vector(embedding),
                        document_type,
                        document_type,
                        document_type,
                        "all" if jurisdiction_filter is None else "filtered",
                        jurisdiction_filter or ["India"],
                        Vector(embedding),
                        top_k,
                    ),
                )
                semantic = _query_rows(cursor, query)

            cursor.execute(
                f"""
                SELECT c.id, d.id, d.document_title, d.act_name,
                       d.source_file, d.source_type, c.section_number,
                       c.page_map, c.chunk_text,
                       NULL::double precision AS semantic_similarity
                FROM {chunk_table} AS c
                JOIN {document_table} AS d ON d.id = c.document_id
                WHERE d.is_current_version = TRUE
                  AND d.document_type = %s
                  AND (%s = 'all' OR d.jurisdiction = ANY(%s))
                  AND (
                    c.search_vector @@ websearch_to_tsquery('simple', %s)
                    OR (%s::text IS NOT NULL AND c.section_number = %s)
                  )
                ORDER BY
                  CASE WHEN %s::text IS NOT NULL AND c.section_number = %s
                       THEN 0 ELSE 1 END,
                  ts_rank_cd(
                    c.search_vector,
                    websearch_to_tsquery('simple', %s)
                  ) DESC
                LIMIT %s
                """,
                (
                    document_type,
                    "all" if jurisdiction_filter is None else "filtered",
                    jurisdiction_filter or ["India"],
                    query,
                    section_number,
                    section_number,
                    section_number,
                    section_number,
                    query,
                    top_k,
                ),
            )
            lexical = _query_rows(cursor, query)

            if not semantic and not lexical:
                cursor.execute(
                    f"""
                    SELECT c.id, d.id, d.document_title, d.act_name,
                           d.source_file, d.source_type, c.section_number,
                           c.page_map, c.chunk_text,
                           NULL::double precision AS semantic_similarity
                    FROM {chunk_table} AS c
                    JOIN {document_table} AS d ON d.id = c.document_id
                    WHERE d.is_current_version = TRUE
                      AND d.document_type = %s
                      AND (%s = 'all' OR d.jurisdiction = ANY(%s))
                    ORDER BY c.id ASC
                    LIMIT %s
                    """,
                    (
                        document_type,
                        "all" if jurisdiction_filter is None else "filtered",
                        jurisdiction_filter or ["India"],
                        top_k,
                    ),
                )
                lexical = _query_rows(cursor, query)

    return reciprocal_rank_fusion(semantic, lexical, limit=top_k)


def retrieve_legal(query, embedding, document_type, case_state=None, top_k=8):
    if document_type != "rental_agreement":
        return []
    jurisdictions = ["India"]
    if case_state and case_state.strip().casefold() in {
        "up",
        "uttar pradesh",
        "uttar pradesh, india",
    }:
        jurisdictions.append("Uttar Pradesh, India")
    return _retrieve_from_corpus(
        query=query,
        embedding=embedding,
        document_type=document_type,
        jurisdiction_filter=jurisdictions,
        document_table="legal_documents",
        chunk_table="legal_chunks",
        top_k=top_k,
    )


def retrieve_template(query, embedding, document_type, top_k=8):
    return _retrieve_from_corpus(
        query=query,
        embedding=embedding,
        document_type=document_type,
        jurisdiction_filter=None,
        document_table="template_documents",
        chunk_table="template_chunks",
        top_k=top_k,
    )
