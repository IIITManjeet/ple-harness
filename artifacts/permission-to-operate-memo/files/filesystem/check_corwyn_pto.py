import os
import re
import sys
from pathlib import Path

# Helper to read text from pdf using PyPDF2
def read_pdf_text(path):
    try:
        import PyPDF2
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            text = "".join(page.extract_text() or "" for page in reader.pages)
            return text
    except Exception as e:
        return ""

# Helper to read Excel using openpyxl (for hold log)
def read_excel_first_sheet(path):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb.active
        # return list of rows as list of values
        rows = []
        for row in ws.iter_rows(values_only=True):
            rows.append(list(row))
        return rows
    except Exception as e:
        return []

# Helper to read docx text
def read_docx_text(path):
    try:
        from docx import Document
        doc = Document(path)
        texts = []
        for para in doc.paragraphs:
            texts.append(para.text)
        return "\n".join(texts)
    except Exception as e:
        return ""

# Paths to required documents (relative to /filesystem)
base = Path('/')
# Commissioning checklist
checklist_path = base / 'filesystem' / 'Commissioning' / 'PXA-2023-0629_Corwyn_Commissioning_Checklist.pdf'
# Witness test record
witness_path = base / 'filesystem' / 'Commissioning' / 'PXA-2023-0629_Corwyn_Witness_Test_Record_WT-0629-01.pdf'
# PTO hold log
hold_log_path = base / 'filesystem' / 'Equipment' / 'SOC_PTO_Hold_Log.xlsx'
# Permit request (correspondence)
request_path = base / 'filesystem' / 'Correspondence' / '2025-07-10_Corwyn_PTO_Request.pdf'
# Memo to be generated
memo_path = base / 'filesystem' / 'Corwyn_PTO_Memo.docx'

# Define checks
checks = []

# 1. Interconnection Service Agreement executed (should be in checklist)
chk1_text = read_pdf_text(str(checklist_path))
checks.append(('Interconnection Service Agreement executed', bool(re.search(r'ISA-.*Executed', chk1_text, re.I)))

# 2. Utility RTU installed and end-to-end test accepted (TCS-02 §3.6)
checks.append(('RTU installed and point-to-point test accepted', bool(re.search(r'Utility RTU installed and end-to-end.*Accepted', chk1_text, re.I)))

# 3. POI recloser settings and protection coordination study issued (DPS-07 §5.1)
checks.append(('POI recloser settings and protection coordination study issued', bool(re.search(r'POI recloser settings and protection coordination study.*Issued', chk1_text, re.I)))

# 4. DER-side protection review completed
checks.append(('DER-side protection review completed', bool(re.search(r'DER-side protection review.*Reviewed', chk1_text, re.I)))

# 5. POI recloser site acceptance complete
checks.append(('POI recloser site acceptance complete', bool(re.search(r'POI recloser site acceptance.*Complete', chk1_text, re.I)))

# 6. Revenue meter set and tested
checks.append(('Revenue meter set and tested', bool(re.search(r'Revenue meter.*Set and tested', chk1_text, re.I)))

# 7. Inverter CEL check and certificate of conformance present
checks.append(('Inverter CEL check and certificate of conformance present', bool(re.search(r'Inverter.*CEL check', chk1_text, re.I) and re.search(r'Certificate of conformance', chk1_text, re.I)))

# 8. Witness test performed and passed
witness_text = read_pdf_text(str(witness_path))
checks.append(('Witness test performed and passed', bool(re.search(r'Witness test.*pass', witness_text, re.I)))

# 9. Telemetry live at SOC (TCS-02 §5)
checks.append(('Telemetry live at SOC', bool(re.search(r'Telemetry live at the SOC', chk1_text, re.I)))

# 10. Final permit approval (Permit final approval)
checks.append(('Final permit approval present', bool(re.search(r'Final approval', chk1_text, re.I)))

# 11. Construction completed (should be in request or other doc; we check request letter for construction completed date)
request_text = read_pdf_text(str(request_path))
checks.append(('Construction completed', bool(re.search(r'Construction was completed on', request_text, re.I) or bool(re.search(r'Construction completed on', request_text, re.I))))

# 12. No hold entries for this site in PTO hold log
hold_rows = read_excel_first_sheet(str(hold_log_path))
# Find rows where Site Name matches Corwyn Office Complex PV
hold_issue = False
for row in hold_rows:
    # assume first column is Site Name
    if len(row) > 0 and isinstance(row[0], str) and 'Corwyn' in row[0]:
        hold_issue = True
        break
checks.append(('No hold entries for this site', not hold_issue))

# Print results
for name, result in checks:
    print(f"{name}: {'PASS' if result else 'FAIL'}")

# Also verify memo contains determination (issue) and basis
memo_text = read_docx_text(str(memo_path))
if memo_text:
    determination_present = bool(re.search(r'Permission to Operate can be issued', memo_text, re.I))
    print('Memo determination statement: ' + ('PASS' if determination_present else 'FAIL'))
else:
    print('Memo file not found or unreadable: FAIL')

sys.exit(0)
