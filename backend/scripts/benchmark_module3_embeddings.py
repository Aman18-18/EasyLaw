import argparse
import json
import statistics
import sys
import threading
import time
from pathlib import Path

import numpy as np
import psutil
import torch
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from modules.module3_drafting.services.rag.chunker import chunk_pages
from modules.module3_drafting.services.rag.text_cleaner import clean_pdf_text


KNOWLEDGE_BASE = ROOT / "backend" / "knowledge_base" / "rental_agreement"
DATASET = (
    ROOT
    / "backend"
    / "modules"
    / "module3_drafting"
    / "tests"
    / "fixtures"
    / "retrieval_gold.jsonl"
)
MODEL_REVISIONS = {
    "intfloat/multilingual-e5-base": "d128750597153bb5987e10b1c3493a34e5a4502a",
    "BAAI/bge-m3": "5617a9f61b028005a4858fdac845db406aefb181",
}
GENERATION_DATASET = (
    ROOT
    / "backend"
    / "modules"
    / "module3_drafting"
    / "tests"
    / "fixtures"
    / "generation_gold.jsonl"
)


def load_gold_cases():
    with DATASET.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def load_unanswerable_cases():
    with GENERATION_DATASET.open(encoding="utf-8") as handle:
        return [
            item
            for line in handle
            if line.strip()
            for item in [json.loads(line)]
            if not item["expected_answerable"]
        ]


def load_page_corpus(cases):
    source_pages = {}
    for case in cases:
        source_pages.setdefault(case["expected_source"], set()).update(
            case["expected_pages"]
        )

    documents = []
    for relative_path, expected_pages in source_pages.items():
        path = KNOWLEDGE_BASE / relative_path
        reader = PdfReader(str(path))
        pages = [
            {
                "page_number": page_number,
                "text": clean_pdf_text(page.extract_text() or ""),
            }
            for page_number, page in enumerate(reader.pages, start=1)
        ]
        chunks = chunk_pages(pages)
        for chunk in chunks:
            page_numbers = [
                page["pdf_page_number"] for page in chunk["page_map"]
            ]
            documents.append(
                {
                    "source": relative_path,
                    "page_numbers": page_numbers,
                    "section_number": chunk["section_number"],
                    "text": chunk["text"],
                    "passage": (
                        f"{path.stem}. Section "
                        f"{chunk['section_number'] or 'unlabelled'}. "
                        f"Pages {', '.join(map(str, page_numbers))}. "
                        f"{chunk['text']}"
                    ),
                }
            )
        missing = expected_pages - {
            page_number
            for document in documents
            if document["source"] == relative_path
            for page_number in document["page_numbers"]
        }
        if missing:
            raise RuntimeError(
                f"Gold pages have no extractable text in {relative_path}: "
                f"{sorted(missing)}"
            )
    return documents


class PeakMemory:
    def __init__(self):
        self.process = psutil.Process()
        self.peak_rss = 0
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self):
        while not self.stop_event.is_set():
            try:
                self.peak_rss = max(
                    self.peak_rss, self.process.memory_info().rss
                )
            except psutil.Error:
                pass
            self.stop_event.wait(0.1)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop_event.set()
        self.thread.join()


def load_model(model_id, device):
    model_path = snapshot_download(
        model_id,
        revision=MODEL_REVISIONS[model_id],
    )
    if model_id == "intfloat/multilingual-e5-base":
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(model_path, device=device)

        def encode_passages(texts):
            return model.encode(
                [f"passage: {text}" for text in texts],
                batch_size=4,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )

        def encode_queries(texts):
            return model.encode(
                [f"query: {text}" for text in texts],
                batch_size=1,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )

        return model, encode_passages, encode_queries

    if model_id == "BAAI/bge-m3":
        from FlagEmbedding import BGEM3FlagModel
        from huggingface_hub import snapshot_download

        model = BGEM3FlagModel(
            model_path,
            use_fp16=device.startswith("cuda"),
        )

        def encode(texts):
            return model.encode(
                texts,
                batch_size=2,
                max_length=512,
                return_dense=True,
                return_sparse=False,
                return_colbert_vecs=False,
            )["dense_vecs"]

        return model, encode, encode

    raise ValueError(f"Unsupported benchmark model: {model_id}")


def evaluate_model(model_id, documents, cases, unanswerable_cases, device):
    if device.startswith("cuda"):
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    with PeakMemory() as memory:
        model, encode_passages, encode_queries = load_model(model_id, device)
        start = time.perf_counter()
        passage_vectors = np.asarray(
            encode_passages([item["passage"] for item in documents]),
            dtype=np.float32,
        )
        indexing_seconds = time.perf_counter() - start

        latencies = []
        hits_at_5 = []
        reciprocal_ranks = []
        ndcg_at_10 = []
        page_accuracies = []
        negative_similarities = []

        for case in cases:
            start = time.perf_counter()
            query_vector = np.asarray(
                encode_queries([case["query"]])[0], dtype=np.float32
            )
            scores = passage_vectors @ query_vector
            ranked_indices = np.argsort(scores)[::-1][:10]
            latencies.append(time.perf_counter() - start)

            expected_pages = set(case["expected_pages"])
            relevant_rank = None
            for rank, index in enumerate(ranked_indices, start=1):
                result = documents[index]
                if (
                    result["source"] == case["expected_source"]
                    and expected_pages.intersection(result["page_numbers"])
                    and result["section_number"] == case["expected_section"]
                ):
                    relevant_rank = rank
                    break

            hits_at_5.append(relevant_rank is not None and relevant_rank <= 5)
            reciprocal_ranks.append(
                1.0 / relevant_rank if relevant_rank is not None else 0.0
            )
            ndcg_at_10.append(
                1.0 / np.log2(relevant_rank + 1)
                if relevant_rank is not None
                else 0.0
            )
            page_accuracies.append(
                relevant_rank is not None
                and documents[ranked_indices[0]]["source"]
                == case["expected_source"]
                and bool(
                    expected_pages.intersection(
                        documents[ranked_indices[0]]["page_numbers"]
                    )
                )
                and documents[ranked_indices[0]]["section_number"]
                == case["expected_section"]
            )

        for case in unanswerable_cases:
            start = time.perf_counter()
            query_vector = np.asarray(
                encode_queries([case["query"]])[0], dtype=np.float32
            )
            negative_similarities.append(
                float(np.max(passage_vectors @ query_vector))
            )
            latencies.append(time.perf_counter() - start)

        peak_vram = (
            torch.cuda.max_memory_allocated() / (1024**3)
            if device.startswith("cuda")
            else 0.0
        )
        metrics = {
            "model": model_id,
            "model_revision": MODEL_REVISIONS[model_id],
            "device": device,
            "dimension": int(passage_vectors.shape[1]),
            "documents": len(documents),
            "questions": len(cases),
            "indexing_seconds": round(indexing_seconds, 3),
            "query_latency_ms_p50": round(
                statistics.median(latencies) * 1000, 3
            ),
            "query_latency_ms_p95": round(
                float(np.percentile(latencies, 95)) * 1000, 3
            ),
            "peak_process_rss_gb": round(memory.peak_rss / (1024**3), 3),
            "peak_gpu_allocated_gb": round(peak_vram, 3),
            "recall_at_5": round(sum(hits_at_5) / len(cases), 4),
            "mrr_at_10": round(sum(reciprocal_ranks) / len(cases), 4),
            "ndcg_at_10": round(sum(ndcg_at_10) / len(cases), 4),
            "top_1_source_section_page_accuracy": round(
                sum(page_accuracies) / len(cases), 4
            ),
            "unanswerable_top1_similarity_mean": round(
                statistics.mean(negative_similarities), 4
            ),
            "unanswerable_top1_similarity_max": round(
                max(negative_similarities), 4
            ),
        }

    del model
    if device.startswith("cuda"):
        torch.cuda.empty_cache()
    return metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--models",
        nargs="+",
        default=["intfloat/multilingual-e5-base", "BAAI/bge-m3"],
    )
    parser.add_argument(
        "--device",
        default="cuda" if torch.cuda.is_available() else "cpu",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    cases = load_gold_cases()
    unanswerable_cases = load_unanswerable_cases()
    documents = load_page_corpus(cases)
    results = []
    for model_id in args.models:
        results.append(
            evaluate_model(
                model_id,
                documents,
                cases,
                unanswerable_cases,
                args.device,
            )
        )
        print(json.dumps(results[-1], ensure_ascii=True), flush=True)

    if args.output:
        args.output.write_text(
            json.dumps(results, indent=2, ensure_ascii=True), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
