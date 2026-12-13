import os
import re
import sys
from openpyxl import load_workbook
from docx import Document

def parse_capacity(value_str):
    # Convert capacity string to MW (float)
    value_str = str(value_str).strip()
    if not value_str:
        return 0.0
    # Extract numeric part and unit (kW or MW)
    m = re.search(r"([\d.,]+)\s*([kKmMwW]*)", value_str)
    if not m:
        # try plain number
        try:
            return float(value_str.replace(',', ''))
        except:
            return 0.0
    num = m.group(1).replace(',', '')
    unit = m.group(2).lower()
    try:
        num = float(num)
    except:
        return 0.0
    if unit.startswith('k'):
        return num / 1000.0
    else:
        return num

def load_hosting_capacity_map(path):
    wb = load_workbook(path, data_only=True)
    sheet = None
    for ws in wb.worksheets:
        if ws.title.lower().startswith('feeder'):
            sheet = ws
            break
    if sheet is None:
        raise ValueError('Feeder Capacity sheet not found')
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    # locate columns
    idx_id = idx_cap = None
    for i, h in enumerate(headers):
        if h and 'feeder' in str(h).lower():
            idx_id = i
        if h and ('available' in str(h).lower() or 'capacity' in str(h).lower()):
            idx_cap = i
    if idx_id is None or idx_cap is None:
        raise ValueError('Required columns not found')
    capacity = {}
    for row in sheet.iter_rows(min_row=2, values_only=True):
        fid = row[idx_id]
        cap = row[idx_cap]
        if fid:
            capacity[str(fid).strip()] = parse_capacity(cap)
    return capacity

def load_active_queue(path):
    wb = load_workbook(path, data_only=True)
    # Assume second sheet holds Active Queue data
    sheet = wb.worksheets[1]
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    idx_feeder = idx_capacity = None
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
        cap_raw = row[idx_capacity]
        if feeder and str(feeder).strip().upper().startswith('ALN-108'):
            projects.append({'feeder': feeder, 'capacity_mw': parse_capacity(cap_raw)})
    return projects

def load_response_docx(path):
    doc = Document(path)
    fields = {}
    for para in doc.paragraphs:
        txt = para.text.strip()
        if not txt:
            continue
        if 'Published Available Capacity' in txt:
            m = re.search(r"([\d.,]+)", txt)
            if m:
                fields['published'] = float(m.group(1).replace(',', ''))
        elif 'Allocated Capacity' in txt:
            m = re.search(r"([\d.,]+)", txt)
            if m:
                fields['allocated'] = float(m.group(1).replace(',', ''))
        elif 'Remaining Capacity' in txt:
            m = re.search(r"([\-\d.,]+)", txt)
            if m:
                fields['remaining'] = float(m.group(1).replace(',', ''))
        elif 'Requested Project Capacity' in txt:
            m = re.search(r"([\d.,]+)", txt)
            if m:
                fields['requested'] = float(m.group(1).replace(',', ''))
        elif 'Determination' in txt:
            if 'PASS' in txt.upper():
                fields['determination'] = 'PASS'
            elif 'FAIL' in txt.upper():
                fields['determination'] = 'FAIL'
    return fields

def check(name, expected, actual):
    if abs(expected - actual) < 1e-3:
        print(f"{name}: PASS (expected={expected:.3f}, actual={actual:.3f})")
    else:
        diff = actual - expected
        print(f"{name}: FAIL (expected={expected:.3f}, actual={actual:.3f}, diff={diff:+.3f})")

def main():
    capacity_map_path = '/filesystem/Planning/Hosting_Capacity_Map_Export_2024-05-15.xlsx'
    active_queue_path = '/filesystem/Queue/2025-07-14_Active_Queue_Report.xlsx'
    response_docx_path = '/filesystem/ALN-108_PreApplication_Response.docx'

    hosting = load_hosting_capacity_map(capacity_map_path)
    published_capacity = hosting.get('ALN-108')
    if published_capacity is None:
        print('ERROR: ALN-108 not found in hosting map')
        sys.exit(1)
    projects = load_active_queue(active_queue_path)
    allocated = sum(p['capacity_mw'] for p in projects)
    remaining = published_capacity - allocated
    fields = load_response_docx(response_docx_path)
    print('--- Verification Results ---')
    check('Published Capacity (MW)', published_capacity, fields.get('published', 0))
    check('Allocated Capacity (MW)', allocated, fields.get('allocated', 0))
    check('Remaining Capacity (MW)', remaining, fields.get('remaining', 0))
    check('Requested Project Capacity (MW)', 3.0, fields.get('requested', 0))
    sufficiency = 'PASS' if remaining >= 3.0 else 'FAIL'
    print(f'Capacity Sufficiency: {sufficiency} (remaining={remaining:.3f} MW vs requested=3.000 MW)')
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
