import re
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
from docx import Document

# Paths (hard‑coded).
RESPONSE_DOC = Path('/filesystem/ALN-108_PreApplication_Response.docx')
CASE_TRACK_XLSX = Path('/filesystem/Correspondence/ALN-108_Case_Tracking.xlsx')
HOSTING_CAPACITY_XLSX = Path('/filesystem/Planning/Hosting_Capacity_Map_Export_2024-05-15.xlsx')
ACTIVE_QUEUE_XLSX = Path('/filesystem/Queue/2025-07-14_Active_Queue_Report.xlsx')

# Helper to print PASS/FAIL.
def report(name, ok, details=''):
    status = 'PASS' if ok else 'FAIL'
    print(f"{name}: {status}{' – ' + details if details else ''}

# 1. File existence.
report('Response doc exists', RESPONSE_DOC.is_file())
report('Case tracking file exists', CASE_TRACK_XLSX.is_file())

# 2. Load source data.
# Hosting capacity map – find row for feeder ALN-108.
wb_hc = openpyxl.load_workbook(HOSTING_CAPACITY_XLSX, data_only=True)
# Assume sheet name contains "Feeder Capacity" or use first sheet.
ws_hc = None
for sheet in wb_hc.worksheets:
    if any('Feeder' in str(cell.value) for cell in sheet[1]):
        ws_hc = sheet
        break
if ws_hc is None:
    ws_hc = wb_hc.active

published_capacity_map = None
for row in ws_hc.iter_rows(min_row=2, values_only=True):
    feeder_id = row[0]
    capacity = row[3] if len(row) > 3 else None
    if str(feeder_id).strip() == 'ALN-108':
        # capacity column may be labelled "Published Available Capacity (MW)" – try to locate it.
        if isinstance(capacity, (int, float)):
            published_capacity_map = float(capacity)
        else:
            # try column 4 (index 3) as numeric.
            try:
                published_capacity_map = float(capacity)
            except Exception:
                continue
        break
report('Published capacity found in map', published_capacity_map is not None)

# 3. Active queue – sum capacities for feeder ALN-108.
wb_q = openpyxl.load_workbook(ACTIVE_QUEUE_XLSX, data_only=True)
# Identify the "Active Queue" sheet (usually second sheet).
ws_q = wb_q[wb_q.sheetnames[1]] if len(wb_q.sheetnames) > 1 else wb_q.active
allocated_sum = 0.0
allocated_projects = []
for row in ws_q.iter_rows(min_row=2, values_only=True):
    # Expected columns: Project ID, Customer, Site, Capacity, Feeder, Queue Date, Status
    if len(row) < 5:
        continue
    feeder = row[4]
    if str(feeder).strip() != 'ALN-108':
        continue
    cap_raw = row[3]
    if cap_raw is None:
        continue
    # Capacity may be like '1.1 MW' or numeric kW.
    cap_str = str(cap_raw).strip()
    m = re.match(r'([\d.,]+)\s*([kKmMwW]*)', cap_str)
    if m:
        val = float(m.group(1).replace(',', ''))
        unit = m.group(2).upper()
        if unit == 'KW' or unit == 'K' or unit == '' or unit == 'K W':
            val = val / 1000.0
        # else assume MW.
        allocated_sum += val
        allocated_projects.append((row[0], val))
    else:
        # fallback: assume numeric value in MW.
        try:
            allocated_sum += float(cap_raw)
        except Exception:
            pass
report('Allocated capacity summed from active queue', allocated_sum > 0)

# 4. Load response doc.
if not RESPONSE_DOC.is_file():
    sys.exit('Response doc missing')

doc = Document(RESPONSE_DOC)
# Extract date line (paragraph starting with 'Date:').
response_date = None
for para in doc.paragraphs:
    txt = para.text.strip()
    if txt.startswith('Date:'):
        # format "Date: July 13, 2025" etc.
        parts = txt.split(':', 1)[1].strip()
        try:
            response_date = datetime.strptime(parts, '%B %d, %Y')
        except Exception:
            # try other format
            try:
                response_date = datetime.strptime(parts, '%m/%d/%Y')
            except Exception:
                response_date = None
        break
report('Response date present', response_date is not None)
if response_date:
    deadline = datetime(2025, 8, 15)
    report('Response date before deadline', response_date < deadline, f"{response_date.date()} vs {deadline.date()}")

# Extract capacity table (first table in doc).
if not doc.tables:
    sys.exit('No tables in response doc')

table = doc.tables[0]
# Build a dict from first column to second column.
capacity_vals = {}
for r_idx in range(len(table.rows)):
    key = table.cell(r_idx, 0).text.strip()
    val = table.cell(r_idx, 1).text.strip()
    capacity_vals[key] = val

# Helper to parse MW value from string.
def parse_mw(txt):
    if txt is None:
        return None
    txt = txt.replace(',', '').strip()
    m = re.match(r'([\d.]+)', txt)
    return float(m.group(1)) if m else None

published_doc = parse_mw(capacity_vals.get('Published Available Capacity (MW)'))
allocated_doc = parse_mw(capacity_vals.get('Allocated Capacity (MW)'))
remaining_doc = parse_mw(capacity_vals.get('Remaining Capacity (MW)'))
requested_doc = parse_mw(capacity_vals.get('Requested Project Capacity (MW)'))

determination_doc = capacity_vals.get('Determination', '').lower()

report('Published capacity in doc matches map', published_doc is not None and abs(published_doc - published_capacity_map) < 0.01, f"doc {published_doc} vs map {published_capacity_map}")
report('Allocated capacity in doc matches summed queue', allocated_doc is not None and abs(allocated_doc - allocated_sum) < 0.01, f"doc {allocated_doc} vs sum {allocated_sum}")
expected_remaining = (published_doc or 0) - (allocated_doc or 0)
report('Remaining capacity in doc correct', remaining_doc is not None and abs(remaining_doc - expected_remaining) < 0.01, f"doc {remaining_doc} vs calc {expected_remaining}")
report('Requested capacity in doc correct (3 MW)', requested_doc is not None and abs(requested_doc - 3.0) < 0.01)
# Determination logic.
should_fail = expected_remaining < 3.0
if should_fail:
    report('Determination string indicates FAIL', 'fail' in determination_doc)
else:
    report('Determination string indicates PASS', 'pass' in determination_doc)

# 5. Load case tracking sheet.
wb_ct = openpyxl.load_workbook(CASE_TRACK_XLSX)
ws_ct = wb_ct.active
# Assume first row header, second row data.
headers = [c.value for c in ws_ct[1]]
row_vals = [c.value for c in ws_ct[2]]
# Map header -> value.
ct = dict(zip(headers, row_vals))
# Required columns list (exact order not needed for check, just presence).
required_cols = ['Case ID','Request Date','Requestor','Feeder','Requested Capacity (MW)','Published Capacity (MW)','Allocated Capacity (MW)','Remaining Capacity (MW)','Determination','Basis','Follow‑up Action','Status','Closed Date']
missing = [col for col in required_cols if col not in ct]
report('All required columns present in case tracking', len(missing) == 0, f"missing: {missing}")
# Validate numeric values.
published_ct = parse_mw(ct.get('Published Capacity (MW)'))
allocated_ct = parse_mw(ct.get('Allocated Capacity (MW)'))
remaining_ct = parse_mw(ct.get('Remaining Capacity (MW)'))
request_ct = parse_mw(ct.get('Requested Capacity (MW)'))

report('Published capacity in case tracking matches map', published_ct is not None and abs(published_ct - published_capacity_map) < 0.01)
report('Allocated capacity in case tracking matches sum', allocated_ct is not None and abs(allocated_ct - allocated_sum) < 0.01)
expected_remaining_ct = (published_ct or 0) - (allocated_ct or 0)
report('Remaining capacity in case tracking correct', remaining_ct is not None and abs(remaining_ct - expected_remaining_ct) < 0.01)
report('Requested capacity in case tracking correct (3 MW)', request_ct is not None and abs(request_ct - 3.0) < 0.01)

# 6. Verify IDs and feeder match.
feeder_in_doc = any('ALN-108' in cell.text for table in doc.tables for row in table.rows for cell in row.cells)
report('Feeder ID ALN-108 appears in doc table', feeder_in_doc)
feeder_ct = ct.get('Feeder')
report('Feeder ID in case tracking matches', feeder_ct == 'ALN-108')

print('\nVerification complete.')
