import unittest
from unittest.mock import patch

from modules.module3_drafting.services.rag.retriever import (
    reciprocal_rank_fusion,
    retrieve_legal,
)


class RetrievalFusionTests(unittest.TestCase):
    def test_fuses_duplicate_candidates_without_losing_source_metadata(self):
        semantic = [
            {"chunk_id": 1, "source_file": "law.pdf", "text": "legal text"},
            {"chunk_id": 2, "source_file": "other.pdf", "text": "other"},
        ]
        lexical = [
            {"chunk_id": 2, "source_file": "other.pdf", "text": "other"},
            {"chunk_id": 1, "source_file": "law.pdf", "text": "legal text"},
        ]

        results = reciprocal_rank_fusion(semantic, lexical, limit=2)

        self.assertEqual({item["chunk_id"] for item in results}, {1, 2})
        self.assertTrue(all(item["fusion_score"] > 0 for item in results))
        self.assertEqual(results[0]["source_file"], "law.pdf")

    @patch("modules.module3_drafting.services.rag.retriever._retrieve_from_corpus")
    def test_non_rental_document_types_never_query_legal_corpus(self, retrieve):
        self.assertEqual(
            retrieve_legal("employment terms", [0.0], "employment_contract"), []
        )
        retrieve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
