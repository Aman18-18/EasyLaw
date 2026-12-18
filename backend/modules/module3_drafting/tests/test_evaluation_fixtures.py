import json
import unittest
from pathlib import Path


FIXTURES = Path(__file__).parent / "fixtures"


def _read_jsonl(filename):
    with (FIXTURES / filename).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


class EvaluationFixtureTests(unittest.TestCase):
    def test_retrieval_gold_has_source_section_and_page_labels(self):
        cases = _read_jsonl("retrieval_gold.jsonl")

        self.assertGreaterEqual(len(cases), 30)
        self.assertTrue(
            all(
                item["expected_source"]
                and item["expected_section"]
                and item["expected_pages"]
                for item in cases
            )
        )

    def test_generation_gold_separates_answer_and_abstention_targets(self):
        cases = _read_jsonl("generation_gold.jsonl")
        answerable = [item for item in cases if item["expected_answerable"]]
        unanswerable = [item for item in cases if not item["expected_answerable"]]

        self.assertTrue(
            all(
                item["expected_behavior"] == "answer_with_citation"
                and item["expected_citations"]
                for item in answerable
            )
        )
        self.assertTrue(
            all(
                item["expected_behavior"] == "abstain_and_identify_corpus_gap"
                for item in unanswerable
            )
        )


if __name__ == "__main__":
    unittest.main()
