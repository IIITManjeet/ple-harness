import sys, re
from pathlib import Path

# Helpers to extract text
def read_pdf_text(path: str) -> str:
    try:
        from pypdf import PdfReader
        with open(path, "rb") as f:
            reader = PdfReader(f)
            txt = "\n".join(page.extract_text() or "" for page in reader.pages)
        return txt
    except Exception as e:
        print(f"Error reading PDF {path}: {e}")
        return ""

def read_docx_text(path: str) -> str:
    try:
        from docx import Document
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    except Exception as e:
        print(f"Error reading DOCX {path}: {e}")
        return ""

def read_excel(path: str, sheet_name: str = None):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        ws = wb[sheet_name] if sheet_name else wb.active
        return [[cell for cell in row] for row in ws.iter_rows(values_only=True)]
    except Exception as e:
        print(f"Error reading Excel {path}: {e}")
        return []

base = Path('/')
# Files
checklist_pdf = base / 'filesystem' / 'Commissioning' / 'PXA-2023-0629_Corwyn_Commissioning_Checklist.pdf'
witness_pdf = base / 'filesystem' / 'Commissioning' / 'PXA-2023-0629_Corwyn_Witness_Test_Record_WT-0629-01.pdf'
request_pdf = base / 'filesystem' / 'Correspondence' / '2025-07-10_Corwyn_PTO_Request.pdf'
hold_log_xlsx = base / 'filesystem' / 'Equipment' / 'SOC_PTO_Hold_Log.xlsx'
cel_xlsx = base / 'filesystem' / 'Standards' / 'CEL-2025-Q2_Certified_Equipment_List.xlsx'
memo_docx = base / 'filesystem' / 'Corwyn_PTO_Memo.docx'

# Extract text
checklist_text = read_pdf_text(str(checklist_pdf))
witness_text = read_pdf_text(str(witness_pdf))
request_text = read_pdf_text(str(request_pdf))
memo_text = read_docx_text(str(memo_docx))

# Helper to test pattern
def has(pattern, text, flags=0):
    return bool(re.search(pattern, text, flags))

# Perform checks
checks = []
# 1 ISA executed
checks.append(("ISA executed", has(r"Interconnection Service Agreement", checklist_text) and has(r"Executed", checklist_text)))
# 2 RTU installed & test accepted
checks.append(("RTU installed & test accepted", has(r"Utility RTU installed and end[-]?to[-]?end", checklist_text) and has(r"Accepted", checklist_text)))
# 3 RTU points valid SCADA
checks.append(("RTU points valid SCADA", has(r"RTU points valid at SCADA", checklist_text) and has(r"Confirmed", checklist_text)))
# 4 POI settings & coordination issued
checks.append(("POI settings issued", has(r"POI recloser settings and\s+protection coordination study", checklist_text, re.IGNORECASE) and has(r"Issued", checklist_text, re.IGNORECASE)))
# 5 DER side protection review completed
checks.append(("DER protection review", has(r"DER[-]?side protection review", checklist_text) and has(r"Reviewed", checklist_text)))
# 6 POI site acceptance complete
checks.append(("POI site acceptance", has(r"POI recloser site acceptance", checklist_text) and has(r"Complete", checklist_text)))
# 7 Revenue meter set & tested
checks.append(("Revenue meter", has(r"Revenue meter", checklist_text) and has(r"Set and tested", checklist_text)))
# 8 Inverter CEL & certificate present
checks.append(("Inverter CEL", has(r"Inverter CEL check", checklist_text) and has(r"Certificate of conformance", checklist_text)))
# 9 Witness test passed (Disposition line includes PASS)
checks.append(("Witness test passed", has(r"Disposition", witness_text) and has(r"pass", witness_text, re.IGNORECASE)))
# 10 Telemetry live at SOC
checks.append(("Telemetry live", has(r"Telemetry live at the SOC", checklist_text) and has(r"Confirmed", checklist_text)))
# 11 Final permit approval
checks.append(("Final permit approval", has(r"Final approval", checklist_text) and has(r"WEP[-]?25[-]?0317", checklist_text)))
# 12 Construction completed (from request letter)
checks.append(("Construction completed", has(r"Construction was completed on", request_text) or has(r"Construction completed on", request_text)))
# 13 No hold entry for site
hold_rows = read_excel(str(hold_log_xlsx))
has_hold = any(row and isinstance(row[0], str) and "Corwyn" in row[0] for row in hold_rows)
checks.append(("No telemetry hold entry", not has_hold))
# 14 Inverter model VX-140C in CEL list
cel_data = read_excel(str(cel_xlsx), sheet_name='Inverters')
found_vx = any(isinstance(cell, str) and "VX-140C" in cell for row in cel_data for cell in row)
checks.append(("VX-140C in CEL list", found_vx))
# 15 Memo contains all required bullet phrases (simple check)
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
    checks.append((f"Memo contains phrase: {phrase}", has(phrase, memo_text)))

# Output results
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
