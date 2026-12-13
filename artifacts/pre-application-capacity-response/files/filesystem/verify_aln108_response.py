import os
import re
import sys
from openpyxl import load_workbook
from docx import Document

def parse_capacity(value_str):
    # value can be e.g., '1.1 MW', '690 kW', '1.4 MW', '940 kW'
    value_str = str(value_str).strip()
    if not value_str:
        return 0.0
    # Extract numeric part and unit
    m = re.match(r"([\d.,]+)\s*([kKmMwW]*)", value_str)
    if not m:
        # try raw number
        try:
            return float(value_str)
        except:
            return 0.0
    num = m.group(1).replace(',', '')
    unit = m.group(2).lower()
    try:
        num = float(num)
    except:
        num = 0.0
    # Convert to MW
    if unit.startswith('k'):
        return num / 1000.0
    else:
        return num

def load_hosting_capacity_map(path):
    wb = load_workbook(path, data_only=True)
    # Find sheet named 'Feeder Capacity'
    sheet = None
    for ws in wb.worksheets:
        if ws.title.lower().startswith('feeder'):
            sheet = ws
            break
    if sheet is None:
        raise ValueError('Feeder Capacity sheet not found')
    capacity = {}
    # Assuming header row contains 'Feeder ID' and 'Published Available Capacity (MW)'
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    # Find column indices
    try:
        idx_id = headers.index('Feeder ID')
        idx_cap = headers.index('Published Available Capacity (MW)')
    except ValueError:
        # Try alternative header names
        idx_id = None
        idx_cap = None
        for i, h in enumerate(headers):
            if h and 'feeder' in str(h).lower():
                idx_id = i
            if h and ('available' in str(h).lower() or 'capacity' in str(h).lower()):
                idx_cap = i
        if idx_id is None or idx_cap is None:
            raise ValueError('Required columns not found')
    for row in sheet.iter_rows(min_row=2, values_only=True):
        fid = row[idx_id]
        cap = row[idx_cap]
        if fid:
            capacity[str(fid).strip()] = float(cap) if isinstance(cap, (int, float)) else parse_capacity(cap)
    return capacity

def load_active_queue(path):
    wb = load_workbook(path, data_only=True)
    sheet = wb.worksheets[1]  # Assuming second sheet is 'Active Queue'
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    # Find indices for Feeder, Capacity
    try:
        idx_feeder = headers.index('Feeder')
        idx_capacity = headers.index('Capacity')
    except ValueError:
        # fallback search
        idx_feeder = None
        idx_capacity = None
        for i, h in enumerate(headers):
            if h and 'feeder' in str(h).lower():
                idx_feeder = i
            if h and 'capacity' in str(h).lower():
                idx_capacity = i
        if idx_feeder is None or idx_capacity is None:
            raise ValueError('Feeder or Capacity column not found')
    projects = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        feeder = row[idx_feeder]
        cap_str = row[idx_capacity]
        if feeder and str(feeder).strip().upper().startswith('ALN-108'):
            cap = parse_capacity(cap_str)
            projects.append({'feeder': feeder, 'capacity_mw': cap})
    return projects

def load_response_docx(path):
    doc = Document(path)
    # Extract lines that contain the key fields
    fields = {}
    for para in doc.paragraphs:
        txt = para.text.strip()
        if not txt:
            continue
        # Look for patterns like 'Published Available Capacity (MW)\t3.00'
        if 'Published Available Capacity' in txt:
            m = re.search(r'([\d.,]+)', txt)
            if m:
                fields['published'] = float(m.group(1))
        elif 'Allocated Capacity' in txt:
            m = re.search(r'([\d.,]+)', txt)
            if m:
                fields['allocated'] = float(m.group(1))
        elif 'Remaining Capacity' in txt:
            m = re.search(r'([\-\d.,]+)', txt)
            if m:
                fields['remaining'] = float(m.group(1))
        elif 'Requested Project Capacity' in txt:
            m = re.search(r'([\d.,]+)', txt)
            if m:
                fields['requested'] = float(m.group(1))
        elif 'Determination' in txt:
            # Capture PASS/FAIL word
            if 'PASS' in txt.upper():
                fields['determination'] = 'PASS'
            elif 'FAIL' in txt.upper():
                fields['determination'] = 'FAIL'
    return fields

def main():
    # Paths (relative to container root)
    capacity_map_path = '/filesystem/Planning/Hosting_Capacity_Map_Export_2024-05-15.xlsx'
    active_queue_path = '/filesystem/Queue/2025-07-14_Active_Queue_Report.xlsx'
    response_docx_path = '/filesystem/ALN-108_PreApplication_Response.docx'

    # Load data
    hosting = load_hosting_capacity_map(capacity_map_path)
    published_capacity = hosting.get('ALN-108')
    if published_capacity is None:
        print('ERROR: ALN-108 not found in hosting map')
        sys.exit(1)
    projects = load_active_queue(active_queue_path)
    allocated = sum(p['capacity_mw'] for p in projects)
    remaining = published_capacity - allocated
    # Load response values
    fields = load_response_docx(response_docx_path)
    # Checks
    def check(name, expected, actual):
        if abs(expected - actual) < 1e-3:
            print(f'{name}: PASS (expected={expected:.3f}, actual={actual:.3f})')
        else:
            diff = actual - expected
            print(f'{name}: FAIL (expected={expected:.3f}, actual={actual:.3f}, diff={diff:+.3f})')
    print('--- Verification Results ---')
    check('Published Capacity (MW)', published_capacity, fields.get('published', 0))
    check('Allocated Capacity (MW)', allocated, fields.get('allocated', 0))
    check('Remaining Capacity (MW)', remaining, fields.get('remaining', 0))
    check('Requested Project Capacity (MW)', 3.0, fields.get('requested', 0))
    # Capacity sufficiency
    sufficiency = 'PASS' if remaining >= 3.0 else 'FAIL'
    print(f'Capacity Sufficiency: {sufficiency} (remaining={remaining:.3f} MW vs requested=3.000 MW)')
    # Compare to determination in doc
    doc_det = fields.get('determination')
    if doc_det:
        print(f'Determination in document: {doc_det}')
        if doc_det == sufficiency:
            print('Determination matches calculation: PASS')
        else:
            print('Determination matches calculation: FAIL')
    else:
        print('No determination found in document')

if __name__ == '__main__':
    main()
