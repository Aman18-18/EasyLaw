
from pypdf import PdfReader

file_path = "backend/knowledge_base/rental_agreement/legislation/UP_Urban_Premises_Tenancy_Act_2021.pdf"

pdf = PdfReader(file_path)

for i, page in enumerate(pdf.pages):
    text = page.extract_text() or ""
    print(f"Page {i + 1}: {len(text)} characters")
