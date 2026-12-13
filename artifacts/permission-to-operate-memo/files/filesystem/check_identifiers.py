import re
import sys
from pathlib import Path

# Helper to read docx
def read_docx_text(path):
    try:
        from docx import Document
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    except Exception as e:
        return ""

# Helper to read excel first column (tags)
def read_excel_tags(path):
    tags = set()
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb.active
        for row in ws.iter_rows(min_row=2, values_only=True):  # assume header row
            if row and isinstance(row[0], str):
                tags.add(row[0].strip())
    except Exception as e:
        pass
    return tags

base = Path('/')
# Paths
memo_path = base / 'filesystem' / 'Corwyn_PTO_Memo.docx'
# Equipment schedule (the main one for Corwyn)
schedule_path = base / 'filesystem' / 'Equipment' / 'PXA-2023-0629_Corwyn_Equipment_Schedule.xlsx'

# Extract identifiers from memo
memo_text = read_docx_text(str(memo_path))
# Find tokens that look like identifiers: contain hyphen or all caps with digits.
identifier_pattern = re.compile(r"\b[A-Z0-9]+(?:[-_][A-Z0-9]+)+\b")
identifiers = set(identifier_pattern.findall(memo_text))

# Load schedule tags
schedule_tags = read_excel_tags(str(schedule_path))

print('Identifiers extracted from memo:')
for iden in sorted(identifiers):
    print('  ', iden)

print('\nChecking each identifier against schedule tags:')
all_pass = True
for iden in sorted(identifiers):
    if iden in schedule_tags:
        print(f"{iden}: PASS (found in schedule)")
    else:
        print(f"{iden}: FAIL (not found in schedule)")
        all_pass = False

# Also check that all schedule tags appear in memo (optional)
print('\nChecking schedule tags presence in memo:')
for tag in sorted(schedule_tags):
    if tag in identifiers:
        print(f"{tag}: PASS (present in memo)")
    else:
        print(f"{tag}: NOTE (not referenced in memo)")

sys.exit(0 if all_pass else 1)
