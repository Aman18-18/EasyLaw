import unittest
from pathlib import Path
from unittest.mock import patch

from modules.module3_drafting.services.rag.ocr_validator import (
    validate_ocr_pair,
)


class OCRValidatorTests(unittest.TestCase):
    @patch(
        "modules.module3_drafting.services.rag.ocr_validator.extract_pdf_pages"
    )
    def test_requires_human_review_before_ocr_is_approved(self, extract_pages):
        extract_pages.side_effect = [
            [{"page_number": 1, "text": ""}],
            [{"page_number": 1, "text": "1. Section heading.\nProvided that..."}],
        ]

        report = validate_ocr_pair(Path("source.pdf"), Path("source_OCR.pdf"))

        self.assertEqual(report["status"], "needs_human_review")
        self.assertTrue(report["human_review_required"])
        self.assertEqual(
            report["page_mapping"][0]["original_pdf_page_number"], 1
        )
        self.assertEqual(report["page_mapping"][0]["ocr_pdf_page_number"], 1)

    @patch(
        "modules.module3_drafting.services.rag.ocr_validator.extract_pdf_pages"
    )
    def test_human_approval_is_rejected_if_page_mapping_fails(self, extract_pages):
        extract_pages.side_effect = [
            [{"page_number": 1, "text": ""}, {"page_number": 2, "text": ""}],
            [{"page_number": 1, "text": "1. Section heading."}],
        ]

        report = validate_ocr_pair(
            Path("source.pdf"),
            Path("source_OCR.pdf"),
            human_reviewer="reviewer",
        )

        self.assertEqual(report["status"], "failed")
        self.assertIsNone(report["human_reviewer"])

    @patch(
        "modules.module3_drafting.services.rag.ocr_validator.extract_pdf_pages"
    )
    def test_detects_missing_headings_tables_provisos_and_exceptions(
        self, extract_pages
    ):
        extract_pages.side_effect = [
            [
                {
                    "page_number": 1,
                    "text": (
                        "1. Lease terms\n| party | term |\n"
                        "Provided that rent is paid; except as agreed."
                    ),
                }
            ],
            [{"page_number": 1, "text": "1. Different heading\n"}],
        ]

        report = validate_ocr_pair(
            Path("source.pdf"),
            Path("source_OCR.pdf"),
            human_reviewer="reviewer",
        )

        finding_kinds = {finding["kind"] for finding in report["findings"]}
        self.assertIn("heading_mismatch", finding_kinds)
        self.assertIn("table_like_lines_mismatch", finding_kinds)
        self.assertIn("provisos_mismatch", finding_kinds)
        self.assertIn("exceptions_mismatch", finding_kinds)
        self.assertEqual(report["status"], "failed")


if __name__ == "__main__":
    unittest.main()
