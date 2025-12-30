# Ensure PyMuPDF is installed before running this script: pip install pymupdf

import fitz  # PyMuPDF
import os
import re

PDF_DIR = "sebi_rhp_pdfs"
OUTPUT_DIR = "rhp_text"

os.makedirs(OUTPUT_DIR, exist_ok=True)


def clean_text(text: str) -> str:
    """
    Basic cleaning for financial documents
    """
    text = re.sub(r'\s+', ' ', text)    # collapse whitespace
    text = re.sub(r'\u00a0', ' ', text) # remove non-breaking spaces
    return text.strip()


def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Extract text from a PDF using PyMuPDF
    """
    doc = fitz.open(pdf_path)
    full_text = []

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text("text")
        if text:
            full_text.append(text)

    doc.close()
    return clean_text("\n".join(full_text))


def process_all_pdfs():
    pdf_files = [f for f in os.listdir(PDF_DIR) if f.lower().endswith(".pdf")]

    print(f"📄 Found {len(pdf_files)} PDFs")

    for idx, pdf_file in enumerate(pdf_files, 1):
        pdf_path = os.path.join(PDF_DIR, pdf_file)
        output_file = pdf_file.replace(".pdf", ".txt")
        output_path = os.path.join(OUTPUT_DIR, output_file)

        if os.path.exists(output_path):
            print(f"⏭ Skipping existing: {output_file}")
            continue

        text = extract_text_from_pdf(pdf_path)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text)

        print(f"✅ [{idx}/{len(pdf_files)}] Extracted: {output_file}")


if __name__ == "__main__":
    process_all_pdfs()