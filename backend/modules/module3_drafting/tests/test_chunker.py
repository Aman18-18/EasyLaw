import unittest

from modules.module3_drafting.services.rag.chunker import chunk_pages


class ChunkerTests(unittest.TestCase):
    def test_preserves_section_and_page_metadata(self):
        chunks = chunk_pages(
            [
                {
                    "page_number": 1,
                    "text": "10. What agreements are contracts.\n"
                    "A contract is an agreement enforceable by law.",
                },
                {
                    "page_number": 2,
                    "text": "The section continues on this page.\n"
                    "11. Who are competent to contract.\n"
                    "Every person is competent subject to the law.",
                },
            ]
        )

        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["section_number"], "10")
        self.assertEqual(
            [page["pdf_page_number"] for page in chunks[0]["page_map"]],
            [1, 2],
        )
        self.assertEqual(chunks[1]["section_number"], "11")
        self.assertEqual(chunks[1]["page_map"][0]["pdf_page_number"], 2)

    def test_splits_long_sections_without_losing_section_metadata(self):
        chunks = chunk_pages(
            [{"page_number": 3, "text": "5. Heading.\n" + ("legal text " * 100)}],
            max_chars=200,
            overlap_chars=20,
        )

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunk["section_number"] == "5" for chunk in chunks))
        self.assertTrue(all(chunk["page_map"][0]["pdf_page_number"] == 3 for chunk in chunks))


if __name__ == "__main__":
    unittest.main()
