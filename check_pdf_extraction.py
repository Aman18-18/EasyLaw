
from pathlib import Path
from pypdf import PdfReader

folder = Path("backend/knowledge_base/rental_agreement")

for pdf_path in folder.rglob("*.pdf"):
    print("\n" + "=" * 60)
    print("FILE:", pdf_path.name)

    try:
        reader = PdfReader(str(pdf_path))
        total_pages = len(reader.pages)

        extracted_text = ""

        for page in reader.pages:
            extracted_text += page.extract_text() or ""

        print("Pages:", total_pages)
        print("Extracted characters:", len(extracted_text))

        if len(extracted_text.strip()) < 100:
            print("STATUS: POSSIBLY SCANNED - OCR MAY BE NEEDED")
        else:
            print("STATUS: TEXT EXTRACTION WORKING")
            print("SAMPLE:")
            print(extracted_text[:500])

    except Exception as error:
        print("STATUS: FAILED")
        print("ERROR:", error)
