import unittest

from modules.module3_drafting.services.rag.ingestion import _map_chunk_pages


class PageMappingTests(unittest.TestCase):
    def test_preserves_original_and_ocr_page_numbers_on_chunks(self):
        chunks = [
            {"page_map": [{"pdf_page_number": 2, "printed_page_label": None}]}
        ]
        page_mapping = [
            {
                "original_pdf_page_number": 1,
                "ocr_pdf_page_number": 1,
                "mapping": "same_index_requires_visual_confirmation",
            },
            {
                "original_pdf_page_number": 2,
                "ocr_pdf_page_number": 2,
                "mapping": "same_index_requires_visual_confirmation",
            },
        ]

        _map_chunk_pages(chunks, page_mapping)

        self.assertEqual(chunks[0]["page_map"][0]["pdf_page_number"], 2)
        self.assertEqual(chunks[0]["page_map"][0]["original_pdf_page_number"], 2)
        self.assertEqual(chunks[0]["page_map"][0]["extraction_pdf_page_number"], 2)
        self.assertEqual(chunks[0]["page_map"][0]["ocr_pdf_page_number"], 2)

    def test_rejects_pages_without_an_original_mapping(self):
        chunks = [{"page_map": [{"pdf_page_number": 2}]}]
        with self.assertRaises(ValueError):
            _map_chunk_pages(chunks, [])


if __name__ == "__main__":
    unittest.main()
