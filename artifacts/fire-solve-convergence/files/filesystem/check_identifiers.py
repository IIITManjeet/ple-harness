import re, os
from docx import Document

# Paths
DOCX_PATH = '/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx'
PROJECT_ROOT = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI'

# Load docx and extract all text
doc = Document(DOCX_PATH)
full_text = '\n'.join([p.text for p in doc.paragraphs])

# Identify identifiers via regex
identifiers = set()
# Project ID pattern
identifiers.update(re.findall(r'CFDME-\d{4}-\d{3}', full_text))
# Geometry revision pattern
identifiers.update(re.findall(r'OAS-WUI-01_rev[A-Z]', full_text))
# Case directory identifier
if re.search(r'CFDME-2025-041_Ocotillo_WUI', full_text):
    identifiers.add('CFDME-2025-041_Ocotillo_WUI')
# Person names
if 'Marguerite Falk' in full_text:
    identifiers.add('Marguerite Falk')
if 'Gordon Selby' in full_text:
    identifiers.add('Gordon Selby')
# Add generic identifiers we expect
identifiers.update(['CFDME-2025-041', 'OAS-WUI-01_revC'])

print('Identifiers extracted:', identifiers)

# Search each identifier in project files
def search_identifier(id_str):
    # Walk through files under PROJECT_ROOT
    for root, dirs, files in os.walk(PROJECT_ROOT):
        for f in files:
            fpath = os.path.join(root, f)
            # Skip very large binary files (>10 MB)
            try:
                if os.path.getsize(fpath) > 10*1024*1024:
                    continue
                with open(fpath, 'r', encoding='utf-8', errors='ignore') as fh:
                    content = fh.read()
                    if id_str in content:
                        return True, fpath
            except Exception:
                continue
    return False, None

# Perform checks
all_pass = True
for id_str in identifiers:
    found, file_path = search_identifier(id_str)
    if found:
        print(f'PASS: "{id_str}" found in {file_path}')
    else:
        print(f'FAIL: "{id_str}" NOT found in any project file')
        all_pass = False

if all_pass:
    print('All identifiers verified.')
else:
    print('Some identifiers missing; review required.')
