import unittest

from modules.module3_drafting.services.rag.ingestion import _version_fingerprint


class IngestionVersionTests(unittest.TestCase):
    def test_same_source_and_extraction_hashes_have_same_version(self):
        first = _version_fingerprint("source-hash", "extraction-hash")
        repeated = _version_fingerprint("source-hash", "extraction-hash")
        changed_ocr = _version_fingerprint("source-hash", "updated-extraction")

        self.assertEqual(first, repeated)
        self.assertNotEqual(first, changed_ocr)


if __name__ == "__main__":
    unittest.main()
