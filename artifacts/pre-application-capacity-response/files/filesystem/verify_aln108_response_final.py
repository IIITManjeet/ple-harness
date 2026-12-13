import sys
import re
from openpyxl import load_workbook
from docx import Document

def parse_capacity(value_str):
    if value_str is None:
        return 0.0
    s = str(value_str).strip().replace(',', '')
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
    return num / 1000.0 if unit.startswith('k') else num

def load_hosting_capacity(path):
    wb = load_workbook(path, data_only=True)
    sheet = None
    for ws in wb.worksheets:
        if ws.title.lower().startswith('feeder'):
            sheet = ws
            break
    if sheet is None:
        raise ValueError('Feeder Capacity sheet not found')
    # Find the header row with 'Feeder ID'
    header_row = None
    for row in sheet.iter_rows(min_row=1, max_row=20, values_only=True):
        if row[0] and isinstance(row[0], str) and 'Feeder ID' in row[0]:
            header_row = row
            break
    if header_row is None:
        raise ValueError('Header row not found')
    # Determine column indexes
    idx_id = idx_cap = None
    for i, h in enumerate(header_row):
        if h and isinstance(h, str):
            low = h.lower()
            if 'feeder' in low:
                idx_id = i
            if 'available' in low or 'capacity' in low:
                idx_cap = i
    if idx_id is None or idx_cap is None:
        raise ValueError('Column indexes not found')
    cap_dict = {}
    # Data starts after header row
    data_started = False
    for row in sheet.iter_rows(min_row=sheet.min_row, values_only=True):
        if not data_started:
            # Skip rows until we pass the header row
            if row[0] == header_row[0]:
                data_started = True
            continue
        fid = row[idx_id]
        cap_val = row[idx_cap]
        if fid:
            cap_dict[str(fid).strip()] = parse_capacity(cap_val)
    return cap_dict

def load_active_queue(path):
    wb = load_workbook(path, data_only=True)
    sheet = wb.worksheets[1]  # second sheet is Active Queue
    # Identify header row
    header = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    idx_feeder = idx_capacity = None
    for i, h in enumerate(header):
        if h and isinstance(h, str) and 'feeder' in h.lower():
            idx_feeder = i
        if h and isinstance(h, str) and 'capacity' in h.lower():
            idx_capacity = i
    if idx_feeder is None or idx_capacity is None:
        raise ValueError('Feeder or Capacity column not found')
    caps = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        feeder = row[idx_feeder]
        cap_raw = row[idx_capacity]
        if feeder and str(feeder).strip().upper().startswith('ALN-108'):
            caps.append(parse_capacity(cap_raw))
    return caps

def load_response_docx(path):
    doc = Document(path)
    # Find the first table (capacity table)
    if not doc.tables:
        raise ValueError('No tables in response document')
    table = doc.tables[0]
    data = {}
    for row in table.rows:
        label = row.cells[0].text.strip().lower()
        value = row.cells[1].text.strip()
        if 'published available capacity' in label:
            data['published'] = parse_capacity(value)
        elif 'allocated capacity' in label:
            data['allocated'] = parse_capacity(value)
        elif 'remaining capacity' in label:
            data['remaining'] = parse_capacity(value)
        elif 'requested project capacity' in label:
            data['requested'] = parse_capacity(value)
        elif 'determination' in label:
            if 'pass' in value.lower():
                data['determination'] = 'PASS'
            elif 'fail' in value.lower():
                data['determination'] = 'FAIL'
    return data

def check(name, expected, actual):
    if abs(expected - actual) < 1e-3:
        print(f"{name}: PASS (expected={expected:.3f}, actual={actual:.3f})")
    else:
        diff = actual - expected
        print(f"{name}: FAIL (expected={expected:.3f}, actual={actual:.3f}, diff={diff:+.3f})")

def main():
    hosting_path = '/filesystem/Planning/Hosting_Capacity_Map_Export_2024-05-15.xlsx'
    queue_path = '/filesystem/Queue/2025-07-14_Active_Queue_Report.xlsx'
    doc_path = '/filesystem/ALN-108_PreApplication_Response.docx'
    hosting = load_hosting_capacity(hosting_path)
    published = hosting.get('ALN-108')
    if published is None:
        print('ERROR: ALN-108 not found in hosting map')
        sys.exit(1)
    allocated_list = load_active_queue(queue_path)
    allocated = sum(allocated_list)
    remaining = published - allocated
    doc_vals = load_response_docx(doc_path)
    print('--- Verification Results ---')
    check('Published Capacity (MW)', published, doc_vals.get('published', 0))
    check('Allocated Capacity (MW)', allocated, doc_vals.get('allocated', 0))
    check('Remaining Capacity (MW)', remaining, doc_vals.get('remaining', 0))
    check('Requested Project Capacity (MW)', 3.0, doc_vals.get('requested', 0))
    sufficiency = 'PASS' if remaining >= 3.0 else 'FAIL'
    print(f'Capacity Sufficiency: {sufficiency} (remaining={remaining:.3f} MW vs requested=3.0 MW)')
    det = doc_vals.get('determination')
    if det:
        print(f'Determination in doc: {det}')
        print('Determination matches calculation: ' + ('PASS' if det == sufficiency else 'FAIL'))
    else:
        print('No determination found')

if __name__ == '__main__':
    main()
