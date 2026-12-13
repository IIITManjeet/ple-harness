#!/usr/bin/env python3
import re, sys
from docx import Document

memo_path = '/filesystem/Thelbridge_Verification_Memo_Item048_BlockB.docx'

doc = Document(memo_path)
text = '\n'.join(p.text for p in doc.paragraphs)

# Define regex patterns for identifiers
patterns = {
    'Item': r'Item\s*\d+',
    'Letter': r'KE-?L-\d{4}-\d{4}',
    'GeotechReport': r'KGI-\d{4}-\d{4}',
    'DBM': r'CB-DBM-\d{3}',
    'Spec': r'31\s*20\s*00',
    'Date': r'\d{2}/\d{2}/\d{4}',
    'DateLong': r'\d{2}\.\d{2}\.\d{4}',
    'Elevation': r'El\.\s*\d{1,3}\.\d',
    'Name': r'(Adrian Vance|Rachel Marlbeck)',
}

found = {}
for name, pat in patterns.items():
    matches = re.findall(pat, text)
    if matches:
        found[name] = set(matches)
    else:
        found[name] = set()

print('Identifiers extracted from memo:')
for name, vals in found.items():
    print(f'{name}: {sorted(vals)}')

# Exit code 0
PY