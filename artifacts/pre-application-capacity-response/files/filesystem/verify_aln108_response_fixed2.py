import sys
import re
from openpyxl import load_workbook
from docx import Document

def parse_capacity(value_str):
    """Parse a capacity string (e.g., "1.1 MW", "690 kW"). Return MW as float."""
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
    val = float(m.group(1))
    unit = m.group(2).lower()
    return val / 1000.0 if unit.startswith('k') else val

def load_hosting_capacity_map(path):
    wb = load_workbook(path, data_only=True)
    # Find sheet with "Feeder Capacity" title (or starts with "Feeder")
    sheet = None
    for ws in wb.worksheets:
        if ws.title.lower().startswith('feeder'):
            sheet = ws
            break
    if sheet is None:
        raise ValueError('Feeder Capacity sheet not found')
    # Identify columns by header names
    header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    idx_id = idx_cap = None
    for i, h in enumerate(header_row):
        if h and 'feeder' in str(h).lower():
            idx_id = i
        if h and ('available' in str(h).lower() or 'capacity' in str(h).lower()):
            idx_cap = i
    if idx_id is None or idx_cap is None:
        raise ValueError('Required columns not found in hosting map')
    cap_dict = {}
    for row in sheet.iter_rows(min_row=2, values_only=True):
        fid = row[idx_id]
        cap_val = row[idx_cap]
        if fid:
            cap_dict[str(fid).strip()] = parse_capacity(cap_val)
    return cap_dict

def load_active_queue(path):
    wb = load_workbook(path, data_only=True)
    # Assume second sheet holds Active Queue data
    sheet = wb.worksheets[1]
    header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    idx_feeder = idx_capacity = None
    for i, h in enumerate(header_row):
        if h and 'feeder' in str(h).lower():
            idx_feeder = i
        if h and 'capacity' in str(h).lower():
            idx_capacity = i
    if idx_feeder is None or idx_capacity is None:
        raise ValueError('Feeder or Capacity column not found in active queue')
    projects = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        feeder = row[idx_feeder]
        cap_raw = row[idx_capacity]
        if feeder and str(feeder).strip().upper().startswith('ALN-108'):
            projects.append(parse_capacity(cap_raw))
    return projects

def load_response_docx(path):
    doc = Document(path)
    # Extract the capacity table (first table)
    if not doc.tables:
        raise ValueError('No tables found in response document')
    table = doc.tables[0]
    # Expect two columns: label and value
    data = {}
    for row in table.rows:
        label = row.cells[0].text.strip()
        value_text = row.cells[1].text.strip()
        # Clean label for matching
        if 'published available capacity' in label.lower():
            data['published'] = parse_capacity(value_text)
        elif 'allocated capacity' in label.lower():
            data['allocated'] = parse_capacity(value_text)
        elif 'remaining capacity' in label.lower():
            data['remaining'] = parse_capacity(value_text)
        elif 'requested project capacity' in label.lower():
            data['requested'] = parse_capacity(value_text)
        elif 'determination' in label.lower():
            # Capture PASS/FAIL keyword
            if 'pass' in value_text.lower():
                data['determination'] = 'PASS'
            elif 'fail' in value_text.lower():
                data['determination'] = 'FAIL'
    return data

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

    # Load data sources
    hosting = load_hosting_capacity_map(capacity_map_path)
    published_capacity = hosting.get('ALN-108')
    if published_capacity is None:
        print('ERROR: ALN-108 not found in hosting capacity map')
        sys.exit(1)

    allocated_list = load_active_queue(active_queue_path)
    allocated_capacity = sum(allocated_list)
    remaining_capacity = published_capacity - allocated_capacity

    # Load values from response doc
    doc_values = load_response_docx(response_docx_path)

    # Perform checks
    print('--- Verification Results ---')
    check('Published Capacity (MW)', published_capacity, doc_values.get('published', 0))
    check('Allocated Capacity (MW)', allocated_capacity, doc_values.get('allocated', 0))
    check('Remaining Capacity (MW)', remaining_capacity, doc_values.get('remaining', 0))
    check('Requested Project Capacity (MW)', 3.0, doc_values.get('requested', 0))

    # Capacity sufficiency
    sufficiency = 'PASS' if remaining_capacity >= 3.0 else 'FAIL'
    print(f'Capacity Sufficiency: {sufficiency} (remaining={remaining_capacity:.3f} MW vs requested=3.000 MW)')
    det = doc_values.get('determination')
    if det:
        print(f'Determination in document: {det}')
        print('Determination matches calculation: ' + ('PASS' if det == sufficiency else 'FAIL'))
    else:
        print('No determination found in document')

if __name__ == '__main__':
    main()
