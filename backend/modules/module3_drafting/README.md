# Module 3: Drafting and RAG

Module 3 is a demo-only drafting flow. Its API router is intentionally not
mounted by `backend/main.py` until authentication, authorization, privacy, and
retention controls are in place. Do not register or expose it publicly before
those controls are implemented. Draft generation sends case details to the
configured Groq service; the UI requires explicit user consent.

## Corpus boundaries

- `legal_documents` and `legal_chunks` contain legal legislation and rules.
- `template_documents` and `template_chunks` contain document templates only.
  Templates are drafting-structure references, not legal authorities.
- Legal retrieval is currently enabled only for rental agreements. Other
  document types use template structure and must mark unsupported legal
  provisions for lawyer review.
- Document hashes and version fingerprints make ingestion repeatable. Chunk
  uniqueness includes document version, chunker version, and embedding model
  revision.

## Model selection

The section-aware benchmark used 35 labeled questions over 628 chunks, including
five Hindi queries. Both candidates ran on CPU in this environment:

| Model | Dimensions | Recall@5 | MRR@10 | nDCG@10 | Top-1 source/section/page | Unanswerable max cosine | Indexing | Query p50/p95 | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| multilingual-e5-base (`d128750597153bb5987e10b1c3493a34e5a4502a`) | 768 | 0.9429 | 0.8929 | 0.9055 | 0.8571 | 0.8231 | 167.0 s | 89/101 ms | 1.932 GB |
| BGE-M3 (`5617a9f61b028005a4858fdac845db406aefb181`) | 1024 | 0.9429 | 0.8343 | 0.8614 | 0.7714 | 0.5232 | 597.3 s | 614/2099 ms | 1.970 GB |

`intfloat/multilingual-e5-base` was selected for higher ranking and page accuracy,
lower indexing/query latency, and fewer vector dimensions. It achieved higher
cosine scores for the five unanswerable probes, so raw cosine similarity is not
used as an abstention threshold. Retrieval results must be treated as evidence
for review, not proof that a query is answerable. The machine has an RTX 2050
with 4 GB VRAM, but measured VRAM use was 0 GB because the benchmark environment
had a CPU-only PyTorch installation.

## Setup and ingestion

1. Install backend requirements, including `pypdf`, `pgvector`, and
   `sentence-transformers`. Configure `DATABASE_URL` and `GROQ_API_KEY` in
   `backend/.env`.
2. From the project root, run `python backend/scripts/setup_module3.py`. This
   creates the base application tables, applies the Module 3 migration, and
   ingests native-text legislation and templates. OCR PDFs stay excluded.
   The API endpoints remain unavailable until authentication and privacy
   controls are implemented and the router is registered in `backend/main.py`.
   For local frontend development, set
   `NEXT_PUBLIC_BACKEND_URL=http://localhost:8000` in `frontend/.env.local` so
   the browser calls the local backend.
3. Run `python backend/scripts/validate_module3_ocr.py`. Supplied OCR pairs
   require visual human review even when automated page counts and checks pass.
   The Transfer of Property Act and Uttar Pradesh Urban Premises Tenancy Act
   and Rules remain excluded until this review is completed.
4. After visual review of OCR pages, section numbers, headings, tables,
   provisos, and exceptions, rerun setup with
   `--include-ocr --ocr-reviewer "Reviewer Name"`.

The setup command is idempotent and can be rerun after an interrupted ingestion.
It writes schema and document index rows to the configured database.

## Retrieval evaluation

- `tests/fixtures/retrieval_gold.jsonl`: source, section, and PDF-page targets
  for retrieval evaluation.
- `tests/fixtures/generation_gold.jsonl`: answerable and unanswerable legal
  prompts for separate generation/abstention evaluation.
- Citation validation rejects unknown or template citation markers, and saves
  remove stale citations and reject new unsupported section references.

Run focused tests from `backend/`:

```powershell
python -m unittest discover -s modules\module3_drafting\tests -p "test_*.py"
```
