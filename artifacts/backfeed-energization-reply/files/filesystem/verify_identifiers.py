#!/usr/bin/env python3
import subprocess, sys, os, re

def extract_text(pdf_path):
    # Use pdftotext to extract text to a temporary file
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix='.txt') as tmp:
        try:
            subprocess.run(['pdftotext', pdf_path, tmp.name], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            with open(tmp.name, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
        finally:
            os.unlink(tmp.name)
    return text

def normalize(text):
    # Replace various dash characters with standard hyphen
    dash_chars = "\u2010\u2011\u2012\u2013\u2014\u2212"
    for d in dash_chars:
        text = text.replace(d, '-')
    return text

# List of source pdf files that should contain the identifiers
source_pdfs = {
    'ISA_Summary': '/filesystem/Contracts/ISA-Halbray-Field-Site-3_Executed_Summary.pdf',
    'Permit': '/filesystem/Correspondence/2025-05-12_Kelloway_Township_Electrical_Permit_EP-25-0418.pdf',
    'Commissioning_Checklist': '/filesystem/Commissioning/PXA-2024-0002_Halbray_Commissioning_Checklist.pdf',
}

identifiers = [
    'PXA-2024-0002',
    'EP-25-0418',
    'ALN-159',
    'ISA-Halbray-Field-Site-3',
    'RM-0002',
]

# Extract and normalize texts
texts = {}
for name, path in source_pdfs.items():
    if not os.path.exists(path):
        print(f'ERROR: Source file {path} not found', file=sys.stderr)
        sys.exit(1)
    txt = extract_text(path)
    txt = normalize(txt)
    texts[name] = txt

# Function to search identifier in any source text
missing = []
print('Identifier verification results:')
for ident in identifiers:
    found = any(ident in txt for txt in texts.values())
    if found:
        print(f'PASS: {ident}')
    else:
        print(f'FAIL: {ident} NOT found in any source document')
        missing.append(ident)

if missing:
    sys.exit(1)
else:
    sys.exit(0)
