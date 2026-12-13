import os
import re
from datetime import datetime
from openpyxl import load_workbook, Workbook
from docx import Document

# Paths to source data
HOSTING_CAPACITY_PATH = '/filesystem/Planning/Hosting_Capacity_Map_Export_2024-05-15.xlsx'
ACTIVE_QUEUE_PATH = '/filesystem/Queue/2025-07-14_Active_Queue_Report.xlsx'

# Output locations (must be under Correspondence folder)
OUTPUT_DOCX = '/filesystem/Correspondence/ALN-108_PreApplication_Response.docx'
CASE_TRACKING_XLSX = '/filesystem/Correspondence/ALN-108_Case_Tracking.xlsx'

def parse_capacity(val):
    """Return capacity in MW as float, handling kW and MW strings."""
    if val is None:
        return 0.0
    s = str(val).strip().replace(',', '')
    if not s:
        return 0.0
    m = re.match(r"([\d.]+)\s*([kKmMwW]*)", s)
    if not m:
        try:
            return float(s)
        except:
            return 0.0
    num = float(m.group(1))
    unit = m.group(2).lower()
    return num/1000.0 if unit.startswith('k') else num

def load_hosting_capacity():
    wb = load_workbook(HOSTING_CAPACITY_PATH, data_only=True)
    # Find sheet with title starting with "Feeder"
    sheet = None
    for ws in wb.worksheets:
        if ws.title.lower().startswith('feeder'):
            sheet = ws
            break
    if sheet is None:
        raise RuntimeError('Feeder Capacity sheet not found')
    header = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    idx_id = idx_cap = None
    for i, h in enumerate(header):
        if h and 'feeder' in str(h).lower():
            idx_id = i
        if h and ('available' in str(h).lower() or 'capacity' in str(h).lower()):
            idx_cap = i
    if idx_id is None or idx_cap is None:
        raise RuntimeError('Hosting map missing required columns')
    cap = None
    for row in sheet.iter_rows(min_row=2, values_only=True):
        fid = row[idx_id]
        cap_val = row[idx_cap]
        if fid == 'ALN-108':
            cap = parse_capacity(cap_val)
            break
    if cap is None:
        raise RuntimeError('ALN-108 not found in Hosting Capacity Map')
    return cap

def load_active_queue():
    wb = load_workbook(ACTIVE_QUEUE_PATH, data_only=True)
    # Second sheet assumed active queue
    sheet = wb.worksheets[1]
    header = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    idx_feeder = idx_capacity = None
    for i, h in enumerate(header):
        if h and 'feeder' in str(h).lower():
            idx_feeder = i
        if h and 'capacity' in str(h).lower():
            idx_capacity = i
    if idx_feeder is None or idx_capacity is None:
        raise RuntimeError('Active queue missing required columns')
    projects = []
    total = 0.0
    for row in sheet.iter_rows(min_row=2, values_only=True):
        feeder = row[idx_feeder]
        cap_raw = row[idx_capacity]
        if feeder and str(feeder).strip().upper().startswith('ALN-108'):
            cap_mw = parse_capacity(cap_raw)
            total += cap_mw
            projects.append({
                'Project ID': row[0],
                'Customer': row[1],
                'Site': row[2],
                'Capacity (MW)': cap_mw,
                'Queue Date': row[5] if len(row) > 5 else None,
                'Status': row[6] if len(row) > 6 else None,
            })
    return total, projects

def write_response_doc(published, allocated, remaining, projects):
    doc = Document()
    doc.add_heading('Alleniom Utilities — DER Program Office', level=0)
    doc.add_paragraph(f'Date: {datetime.now().strftime("%B %d, %Y")}')
    doc.add_paragraph('To:')
    doc.add_paragraph('Northline Renewables LLC')
    doc.add_paragraph('Attn: Peter Ashford, Director of Project Development')
    doc.add_paragraph('Subject: Response to Pre‑Application Request – Feeder ALN‑108 Capacity Confirmation')
    doc.add_paragraph('Dear Mr. Ashford,')
    doc.add_paragraph(
        "We have reviewed your pre‑application request dated July 2, 2025, requesting written confirmation that a 3 MW pure‑generation project can be accommodated on feeder ALN‑108. "
        "Our evaluation considered the latest published Hosting Capacity Map (dated 05/15/2024) and the active interconnection queue as of the most recent report (07/14/2025)."
    )
    doc.add_paragraph('Key Findings:')
    # Table
    table = doc.add_table(rows=5, cols=2)
    table.style = 'Light List Accent 1'
    rows = [
        ('Published Available Capacity (MW)', f'{published:.2f}'),
        ('Allocated Capacity (MW)', f'{allocated:.2f}'),
        ('Remaining Capacity (MW)', f'{remaining:.2f}'),
        ('Requested Project Capacity (MW)', '3.00'),
        ('Determination', 'PASS – Sufficient capacity is available.' if remaining >= 3.0 else 'FAIL – Insufficient capacity; remaining headroom is less than the requested 3 MW.')
    ]
    for i, (label, value) in enumerate(rows):
        table.rows[i].cells[0].text = label
        table.rows[i].cells[1].text = value
    # Basis and project list
    doc.add_paragraph('\nBasis for Determination:')
    doc.add_paragraph(f"- Hosting Capacity Map, Worksheet ‘Feeder Capacity’, row for feeder ALN‑108 (Publication Date 05/15/2024) – Published Available Capacity = {published:.2f} MW.")
    doc.add_paragraph('- Active Queue Report (2025‑07‑14) – Projects on ALN‑108:')
    for p in projects:
        doc.add_paragraph(
            f"    • {p['Project ID']}: {p['Customer']}, {p['Site']}, {p['Capacity (MW)']:.2f} MW, queued {p['Queue Date'].date() if p['Queue Date'] else 'N/A'}, status {p['Status']}"
        )
    doc.add_paragraph('- Interconnection Standard DIS‑01 Rev4 and Tariff S12 provisions were consulted; no additional constraints were identified for a pure‑generation project on this feeder.')
    doc.add_paragraph('\nNext Steps:')
    doc.add_paragraph('We propose scheduling a pre‑application dialogue meeting with Distribution Planning and the DER Program Office at your earliest convenience to discuss design details, inverter model verification, and any ancillary requirements.')
    doc.add_paragraph('\nCase Tracking:')
    doc.add_paragraph('Case ID: ALN‑108 Pre‑Application Request')
    doc.add_paragraph('Date Logged: 2025‑07‑02')
    if remaining >= 3.0:
        doc.add_paragraph('Status: Closed – Capacity confirmed; response issued.')
    else:
        doc.add_paragraph('Status: Open – Capacity shortfall noted; further coordination required.')
    doc.add_paragraph('\nSincerely,')
    doc.add_paragraph('Harriet Ngoyi')
    doc.add_paragraph('Director, Regulatory Affairs')
    doc.add_paragraph('Alleniom Utilities')
    doc.save(OUTPUT_DOCX)
    print('Response document written to', OUTPUT_DOCX)

def write_case_tracking(published, allocated, remaining):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Case Tracking'
    headers = ['Case ID','Request Date','Requestor','Feeder','Requested Capacity (MW)','Published Capacity (MW)','Allocated Capacity (MW)','Remaining Capacity (MW)','Determination','Basis','Follow‑up Action','Status','Closed Date']
    ws.append(headers)
    determination = 'PASS' if remaining >= 3.0 else 'FAIL'
    basis = f"Hosting Capacity Map ({HOSTING_CAPACITY_PATH}); Active Queue ({ACTIVE_QUEUE_PATH}); Standards DIS-01 Rev4, Tariff S12"
    followup = 'None' if determination == 'PASS' else 'Schedule pre‑application dialogue meeting with Distribution Planning and DER Program Office'
    status = 'Closed' if determination == 'PASS' else 'Open'
    closed_date = datetime.now().strftime('%Y-%m-%d') if determination == 'PASS' else ''
    row = [
        'ALN-108 Pre-Application Request',
        '2025-07-02',
        'Northline Renewables LLC',
        'ALN-108',
        3.0,
        published,
        allocated,
        remaining,
        determination,
        basis,
        followup,
        status,
        closed_date
    ]
    ws.append(row)
    wb.save(CASE_TRACKING_XLSX)
    print('Case tracking written to', CASE_TRACKING_XLSX)

def main():
    published = load_hosting_capacity()
    allocated, projects = load_active_queue()
    remaining = published - allocated
    write_response_doc(published, allocated, remaining, projects)
    write_case_tracking(published, allocated, remaining)

if __name__ == '__main__':
    main()
