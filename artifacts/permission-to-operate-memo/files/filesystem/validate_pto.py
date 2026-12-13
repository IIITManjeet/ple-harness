import sys
import re
from pathlib import Path

# Helper functions to extract text from files

def read_pdf_text(path):
    try:
        import PyPDF2
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            txt = "\n".join(page.extract_text() or "" for page in reader.pages)
            return txt
    except Exception as e:
        print(f"Error reading PDF {path}: {e}")
        return ""

def read_docx_text(path):
    try:
        from docx import Document
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    except Exception as e:
        print(f"Error reading DOCX {path}: {e}")
        return ""

def read_excel_cells(path, sheet_name=None):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        ws = wb[sheet_name] if sheet_name else wb.active
        data = []
        for row in ws.iter_rows(values_only=True):
            data.append(list(row))
        return data
    except Exception as e:
        print(f"Error reading Excel {path}: {e}")
        return []

# Paths to needed documents
base = Path('/')
checklist_pdf = base / 'filesystem' / 'Commissioning' / 'PXA-2023-0629_Corwyn_Commissioning_Checklist.pdf'
witness_pdf = base / 'filesystem' / 'Commissioning' / 'PXA-2023-0629_Corwyn_Witness_Test_Record_WT-0629-01.pdf'
hold_log_xlsx = base / 'filesystem' / 'Equipment' / 'SOC_PTO_Hold_Log.xlsx'
request_pdf = base / 'filesystem' / 'Correspondence' / '2025-07-10_Corwyn_PTO_Request.pdf'
cel_xlsx = base / 'filesystem' / 'Standards' / 'CEL-2025-Q2_Certified_Equipment_List.xlsx'
memo_docx = base / 'filesystem' / 'Corwyn_PTO_Memo.docx'

# Load texts
checklist_text = read_pdf_text(str(checklist_pdf))
witness_text = read_pdf_text(str(witness_pdf))
request_text = read_pdf_text(str(request_pdf))
memo_text = read_docx_text(str(memo_docx))

# Helper to test pattern presence
def pattern_ok(pattern, text, flags=re.IGNORECASE):
    return bool(re.search(pattern, text, flags))

# Define checks as a list of (description, boolean result, optional detail)
checks = []

# 1 Interconnection Service Agreement executed
checks.append(("ISA executed", pattern_ok(r"Interconnection Service Agreement", checklist_text) and pattern_ok(r"Executed", checklist_text)))
# 2 Utility RTU installed and end‑to‑end test accepted
checks.append(("RTU installed & test accepted", pattern_ok(r"Utility RTU installed and end[-]?to[-]?end", checklist_text) and pattern_ok(r"Accepted", checklist_text)))
# 3 RTU points valid at SCADA
checks.append(("RTU points valid at SCADA", pattern_ok(r"RTU points valid at SCADA", checklist_text) and pattern_ok(r"Confirmed", checklist_text)))
# 4 POI recloser settings & protection coordination study issued
checks.append(("POI settings & coordination issued", pattern_ok(r"POI recloser settings and protection coordination study", checklist_text) and pattern_ok(r"Issued", checklist_text)))
# 5 DER‑side protection review completed
checks.append(("DER side protection review", pattern_ok(r"DER[-]?side protection review", checklist_text) and pattern_ok(r"Reviewed", checklist_text)))
# 6 POI recloser site acceptance complete
checks.append(("POI site acceptance", pattern_ok(r"POI recloser site acceptance", checklist_text) and pattern_ok(r"Complete", checklist_text)))
# 7 Revenue meter set and tested
checks.append(("Revenue meter set", pattern_ok(r"Revenue meter", checklist_text) and pattern_ok(r"Set and tested", checklist_text)))
# 8 Inverter CEL check & certificate of conformance present
checks.append(("Inverter CEL & certificate", pattern_ok(r"Inverter CEL check", checklist_text) and pattern_ok(r"Certificate of conformance", checklist_text)))
# 9 Witness test performed and passed (disposition line contains PASS)
checks.append(("Witness test passed", pattern_ok(r"Disposition", witness_text) and pattern_ok(r"PASS", witness_text)))
# 10 Telemetry live at SOC
checks.append(("Telemetry live at SOC", pattern_ok(r"Telemetry live at the SOC", checklist_text) and pattern_ok(r"Confirmed", checklist_text)))
# 11 Final permit approval
checks.append(("Final permit approval", pattern_ok(r"Final approval", checklist_text) and pattern_ok(r"WEP[-]?25[-]?0317", checklist_text)))
# 12 Construction completed (look in request PDF)
checks.append(("Construction completed", pattern_ok(r"Construction was completed on", request_text) or pattern_ok(r"Construction completed on", request_text)))
# 13 No hold entry for site in PTO hold log
hold_rows = read_excel_cells(str(hold_log_xlsx))
has_hold = False
for row in hold_rows:
    if row and isinstance(row[0], str) and "Corwyn" in row[0]:
        has_hold = True
        break
checks.append(("No telemetry hold entry", not has_hold))
# 14 Inverter model VX-140C listed in CEL list
cel_data = read_excel_cells(str(cel_xlsx), sheet_name='Inverters')
found_vx = any(isinstance(cell, str) and "VX-140C" in cell for row in cel_data for cell in row if cell)
checks.append(("VX-140C in CEL list", found_vx))
# 15 Memo contains all required statements (simple check for each bullet phrase)
required_phrases = [
    r"Interconnection Service Agreement executed",
    r"Utility RTU installed and end‑to‑end point‑to‑point test accepted",
    r"RTU points valid at SCADA",
    r"POI recloser settings and protection coordination study issued",
    r"DER‑side protection review completed",
    r"POI recloser site acceptance complete",
    r"Revenue meter set and tested",
    r"Inverter CEL check and certificate of conformance present",
    r"Witness test performed and passed",
    r"Telemetry live at SOC",
    r"Final permit approval",
    r"Construction completed",
]
for phrase in required_phrases:
    checks.append((f"Memo contains phrase: {phrase}", pattern_ok(phrase, memo_text)))

# Print results
all_pass = True
for desc, result in checks:
    print(f"{desc}: {'PASS' if result else 'FAIL'}")
    if not result:
        all_pass = False

if all_pass:
    print("ALL CHECKS PASSED")
    sys.exit(0)
else:
    print("SOME CHECKS FAILED")
    sys.exit(1)
