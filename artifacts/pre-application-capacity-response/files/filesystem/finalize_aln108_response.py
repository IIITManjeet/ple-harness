import re
import sys
from datetime import datetime
from openpyxl import Workbook, load_workbook
from docx import Document

# Paths
HOSTING_CAPACITY_PATH = '/filesystem/Planning/Hosting_Capacity_Map_Export_2024-05-15.xlsx'
ACTIVE_QUEUE_PATH = '/filesystem/Queue/2025-07-14_Active_Queue_Report.xlsx'
RESPONSE_DOC_PATH = '/filesystem/ALN-108_PreApplication_Response.docx'
CASE_TRACKING_PATH = '/filesystem/Correspondence/ALN-108_Case_Tracking.xlsx'

def parse_capacity(val):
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
    sheet = None
    for ws in wb.worksheets:
        if ws.title.lower().startswith('feeder'):
            sheet = ws
            break
    if sheet is None:
        raise ValueError('Feeder Capacity sheet not found')
    # Identify columns
    header = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    idx_id = idx_cap = None
    for i, h in enumerate(header):
        if h and 'feeder' in str(h).lower():
            idx_id = i
        if h and ('available' in str(h).lower() or 'capacity' in str(h).lower()):
            idx_cap = i
    if idx_id is None or idx_cap is None:
        raise ValueError('Hosting map columns missing')
    cap_dict = {}
    for row in sheet.iter_rows(min_row=2, values_only=True):
        fid = row[idx_id]
        cap_val = row[idx_cap]
        if fid:
            cap_dict[str(fid).strip()] = parse_capacity(cap_val)
    return cap_dict

def load_active_queue():
    wb = load_workbook(ACTIVE_QUEUE_PATH, data_only=True)
    # second sheet assumed Active Queue
    sheet = wb.worksheets[1]
    header = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    idx_feeder = idx_capacity = None
    for i, h in enumerate(header):
        if h and 'feeder' in str(h).lower():
            idx_feeder = i
        if h and 'capacity' in str(h).lower():
            idx_capacity = i
    if idx_feeder is None or idx_capacity is None:
        raise ValueError('Active queue columns missing')
    caps = []
    projects = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        feeder = row[idx_feeder]
        cap_raw = row[idx_capacity]
        if feeder and str(feeder).strip().upper().startswith('ALN-108'):
            cap_mw = parse_capacity(cap_raw)
            caps.append(cap_mw)
            projects.append({
                'Project ID': row[0],
                'Customer': row[1],
                'Site': row[2],
                'Capacity (MW)': cap_mw,
                'Queue Date': row[5] if len(row) > 5 else None,
                'Status': row[6] if len(row) > 6 else None,
            })
    return caps, projects

def update_response_status(doc_path, new_status):
    doc = Document(doc_path)
    # Find paragraph starting with 'Status:'
    for para in doc.paragraphs:
        if para.text.startswith('Status:'):
            para.text = f'Status: {new_status}'
            break
    doc.save(doc_path)

def write_case_tracking(path, case_data):
    # case_data is a dict with keys for columns
    wb = Workbook()
    ws = wb.active
    ws.title = 'Case Tracking'
    headers = ['Case ID', 'Request Date', 'Requestor', 'Feeder', 'Requested Capacity (MW)',
               'Published Capacity (MW)', 'Allocated Capacity (MW)', 'Remaining Capacity (MW)',
               'Determination', 'Basis', 'Follow‑up Action', 'Status', 'Closed Date']
    ws.append(headers)
    ws.append([
        case_data.get('Case ID'),
        case_data.get('Request Date'),
        case_data.get('Requestor'),
        case_data.get('Feeder'),
        case_data.get('Requested Capacity (MW)'),
        case_data.get('Published Capacity (MW)'),
        case_data.get('Allocated Capacity (MW)'),
        case_data.get('Remaining Capacity (MW)'),
        case_data.get('Determination'),
        case_data.get('Basis'),
        case_data.get('Follow‑up Action'),
        case_data.get('Status'),
        case_data.get('Closed Date')
    ])
    wb.save(path)

def main():
    hosting = load_hosting_capacity()
    published = hosting.get('ALN-108')
    if published is None:
        print('Error: ALN-108 not found in hosting capacity map')
        sys.exit(1)
    allocated_list, project_details = load_active_queue()
    allocated = sum(allocated_list)
    remaining = published - allocated
    # Determination
    determination = 'PASS' if remaining >= 3.0 else 'FAIL'
    # Update response document status
    if determination == 'PASS':
        new_status = 'Closed – Capacity confirmed; can proceed.'
    else:
        new_status = 'Closed – Capacity insufficient; no further action required.'
    update_response_status(RESPONSE_DOC_PATH, new_status)

    # Build case tracking entry
    case_data = {
        'Case ID': 'ALN-108 Pre-Application Request',
        'Request Date': '2025-07-02',
        'Requestor': 'Northline Renewables LLC',
        'Feeder': 'ALN-108',
        'Requested Capacity (MW)': 3.0,
        'Published Capacity (MW)': published,
        'Allocated Capacity (MW)': allocated,
        'Remaining Capacity (MW)': remaining,
        'Determination': determination,
        'Basis': f"Hosting Capacity Map ({HOSTING_CAPACITY_PATH}); Active Queue ({ACTIVE_QUEUE_PATH}); Standards DIS-01 Rev4, Tariff S12",
        'Follow‑up Action': 'None' if determination == 'PASS' else 'Schedule pre‑application dialogue meeting with Distribution Planning and DER Program Office',
        'Status': 'Closed',
        'Closed Date': datetime.now().strftime('%Y-%m-%d')
    }
    write_case_tracking(CASE_TRACKING_PATH, case_data)
    print('Response status updated and case tracking written.')

if __name__ == '__main__':
    main()
