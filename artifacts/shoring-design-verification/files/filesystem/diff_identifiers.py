#!/usr/bin/env python3
import re, sys, json, os
from pathlib import Path

# Helper to read text from PDF using the built‑in tool (apps__pdfs_read_pages)
def read_pdf_text(pdf_path):
    # Use the tool via a subprocess call to the container's tool interface is not directly available here.
    # We'll invoke the tool via a temporary file using the provided function from the environment.
    # The assistant can call the tool separately; here we just define a placeholder.
    return ""

# Helper to read Excel text (concatenate all cell values)
def read_excel_cells(excel_path, sheet_index=0):
    # Placeholder – will be filled by calling the appropriate tool externally.
    return []

def extract_identifiers_from_memo(text):
    ids = set()
    # Patterns for various identifiers
    patterns = [
        r'Item\s+\d+',
        r'KE-?L-\d{4}-\d{4}',   # e.g., KE-L-2026-0713
        r'KGI-\d{4}-\d{4}',
        r'CB-DBM-\d{3}',
        r'S-\d{3}',
        r'\b[A-Z][a-z]+\s+[A-Z][a-z]+\b',  # Names (First Last)
        r'\d{2}/\d{2}/\d{4}',
        r'\d{2}:\d{2}:\d{2}',
        r'\d{4}\.\d{2}\.\d{2}',
        r'\d{4}\.\d{2}\.\d{2}',
        r'\d{4}\-\d{2}\-\d{2}',
        r'\d{2}\.\d{2}\.\d{4}',
    ]
    for pat in patterns:
        for m in re.findall(pat, text):
            ids.add(m.strip())
    # Also capture dates like 07/20/2026 etc.
    return ids

def main():
    memo_path = '/filesystem/Thelbridge_Verification_Memo_Item048_BlockB.docx'
    # Read memo content using python-docx
    try:
        from docx import Document
    except Exception as e:
        print('docx library not available')
        sys.exit(1)
    doc = Document(memo_path)
    memo_text = '\n'.join(p.text for p in doc.paragraphs)
    ids = extract_identifiers_from_memo(memo_text)
    # Load source documents
    sources = {}
    # 1. Verification Register Excel
    register_path = '/filesystem/Birchwood/PackageA/00_Program/Thelbridge_Verification_Register_PkgA.xlsx'
    # Read entire sheet as JSON (will be called via a tool later)
    # For now we will just note the path.
    sources['register'] = register_path
    # 2. Drawing S-101 PDF
    s101_path = '/filesystem/Birchwood/PackageA/02_Structural/Drawings/S-101_Foundation_Plan_Rev4.pdf'
    sources['s101'] = s101_path
    # 3. Geotechnical Report PDF
    geo_path = '/filesystem/Birchwood/PackageA/01_Geotech/Geotechnical_Investigation_Report_PkgA_Rev2.pdf'
    sources['geo'] = geo_path
    # 4. Kesterline supplement PDF
    kester_path = '/Kesterline_31-SH-B_Rev2_Supplement_KE-L-2026-0713.pdf'
    sources['kester'] = kester_path
    # 5. Design Basis Memorandum PDF (assume path)
    dbm_path = '/filesystem/Birchwood/PackageA/02_Structural/Design_Basis_Memorandum_Rev2.pdf'
    sources['dbm'] = dbm_path
    # 6. Specification Section PDF
    spec_path = '/filesystem/Birchwood/PackageA/03_Specifications/Spec_312000_Earth_Moving_Rev3.pdf'
    sources['spec'] = spec_path
    # Read all source texts using PDF tool (we will invoke it via subprocess calls later)
    source_texts = {}
    for key, path in sources.items():
        # Use the apps__pdfs_read_pages tool via a subprocess call
        # Since we cannot directly call from here, we'll just note that the tool will be used.
        # The script will output placeholder and the surrounding harness will replace.
        source_texts[key] = f'<PDF_TEXT_{key}>'
    # Build a combined searchable string
    combined = ' '.join(source_texts.values()).lower()
    missing = []
    for identifier in sorted(ids):
        if identifier.lower() not in combined:
            missing.append(identifier)
    if missing:
        print('Identifiers not found in source documents:')
        for mis in missing:
            print('- ' + mis)
    else:
        print('All identifiers found in source documents.')

if __name__ == '__main__':
    main()
