import unittest

from modules.module3_drafting.services.rag.citation_safety import (
    CitationValidationError,
    validate_edited_citations,
    validate_legal_citations,
)


class CitationSafetyTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "document_title": "Contract Act",
            "act_name": "Contract Act",
            "section_number": "10",
            "source_file": "legislation/contract.pdf",
            "page_map": [{"pdf_page_number": 1}],
        }

    def test_resolves_only_retrieved_markers(self):
        citations = validate_legal_citations(
            "Agreements are contracts under Section 10 [L1].",
            [self.source],
        )

        self.assertEqual(citations[0]["marker"], "[L1]")
        self.assertEqual(citations[0]["section_number"], "10")

    def test_rejects_fabricated_marker(self):
        with self.assertRaises(CitationValidationError):
            validate_legal_citations("See Section 99 [L9].", [self.source])

    def test_rejects_uncited_legal_section(self):
        with self.assertRaises(CitationValidationError):
            validate_legal_citations("Section 99 permits this.", [self.source])

    def test_rejects_an_unsupported_statute_claim_without_sources(self):
        with self.assertRaises(CitationValidationError):
            validate_legal_citations(
                "The Hindu Marriage Act, 1955 permits the filing.",
                [],
            )

    def test_rejects_markers_without_retrieved_legal_sources(self):
        with self.assertRaises(CitationValidationError):
            validate_legal_citations("See Section 10 [L1].", [])

    def test_edit_cannot_add_a_fabricated_marker_and_drops_stale_citations(self):
        citations = [
            {"marker": "[L1]", "source_file": "one.pdf"},
            {"marker": "[L2]", "source_file": "two.pdf"},
        ]
        result = validate_edited_citations("Supported point [L1].", citations)
        self.assertEqual(result, [citations[0]])

        with self.assertRaises(CitationValidationError):
            validate_edited_citations("Unsupported point [L3].", citations)

    def test_rejects_template_reference_markers_in_edits(self):
        with self.assertRaises(CitationValidationError):
            validate_edited_citations("Copied structure [T1].", [])


if __name__ == "__main__":
    unittest.main()
