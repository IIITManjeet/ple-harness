import re, sys, os
from pathlib import Path

# Load Certified Equipment List (CEL) inverter models
try:
    import openpyxl
except ImportError:
    print('ERROR: openpyxl not available')
    sys.exit(1)

cel_path = Path('Standards/CEL-2025-Q2_Certified_Equipment_List.xlsx')
wb = openpyxl.load_workbook(cel_path, data_only=True, read_only=True)
if 'Inverters' not in wb.sheetnames:
    print('ERROR: Inverters sheet missing in CEL')
    sys.exit(1)
inv_sheet = wb['Inverters']
cel_models = set()
# Expect columns: Manufacturer, Model, ...
for row in inv_sheet.iter_rows(min_row=2, values_only=True):
    # row[0] manufacturer, row[1] model
    if row[0] and row[1]:
        cel_models.add(str(row[1]).strip().lower())

# Helper to extract array info from a checklist PDF (text extracted via read_file)
def parse_checklist(text):
    # Find array name (Site name or Facility)
    name_match = re.search(r'(?i)(Site name|Facility|Facility:|\n)\s*[:]?\s*(.+)', text)
    # More robust: look for 'Site name' line
    name = None
    for line in text.splitlines():
        if 'Site name' in line:
            parts = line.split('Site name')
            if len(parts) > 1:
                name = parts[1].strip().strip(':').strip()
                break
        if line.startswith('Facility:'):
            name = line.split('Facility:')[1].strip()
            break
    # Find inverter model line
    inv_model = None
    for line in text.splitlines():
        if 'Inverter model' in line.lower():
            # Get text after ':'
            parts = line.split(':')
            if len(parts) > 1:
                inv_model = parts[1].strip()
                # Remove footnote markers like '¹'
                inv_model = inv_model.split(' ')[0]
                break
    # Determine if waiver eligibility marked
    waiver = None
    if 'Witness test: waiver eligible' in text:
        waiver = True
    elif 'Witness test: required' in text or 'Witness test: scheduled' in text:
        waiver = False
    # Determine RTU telemetry status (Section 5) by searching for 'Utility-owned RTU' and 'Pass'
    telemetry = None
    if re.search(r'Utility-owned RTU.*Pass', text, re.I):
        telemetry = True
    elif re.search(r'Utility-owned RTU.*Pending', text, re.I):
        telemetry = False

    return {
        'array_name': name or 'UNKNOWN',
        'inverter_model': inv_model or 'UNKNOWN',
        'waiver_marked': waiver,
        'telemetry_ready': telemetry,
    }

# Process all municipal checklists
results = []
checklist_dir = Path('Commissioning/Municipal')
for pdf_file in checklist_dir.glob('Checklist_*.pdf'):
    # use the container's read_file tool via a subprocess call to get text
    # Since we cannot import the container's read_file here, we will read from the file directly.
    # The PDF content is stored as plain text in the repository, so opening the file gives the extracted text.
    try:
        with open(pdf_file, 'r', encoding='utf-8') as f:
            text = f.read()
    except Exception as e:
        print(f'Could not read {pdf_file}: {e}')
        continue
    info = parse_checklist(text)
    model_key = info['inverter_model'].lower()
    listed = model_key in cel_models
    info['listed_on_cel'] = listed
    # Expected waiver eligibility per procedure
    expected_waiver = listed
    info['expected_waiver'] = expected_waiver
    # Compare to checklist marking
    if info['waiver_marked'] is None:
        info['waiver_check'] = 'UNKNOWN'
    else:
        info['waiver_check'] = 'PASS' if info['waiver_marked'] == expected_waiver else 'FAIL'
    # Telemetry requirement: must have RTU Pass
    if info['telemetry_ready'] is None:
        info['telemetry_check'] = 'UNKNOWN'
    else:
        # Per TCS-02 §5, telemetry must be live before PTO; pending is FAIL for release
        info['telemetry_check'] = 'PASS' if info['telemetry_ready'] else 'FAIL'
    results.append(info)

# Print summary table
print('Array Name | Inverter Model | Listed on CEL | Waiver Marked | Waiver Check | Telemetry Ready | Telemetry Check')
print('-'*100)
for r in results:
    print(f"{r['array_name']:<30} | {r['inverter_model']:<15} | {str(r['listed_on_cel']):<13} | {str(r['waiver_marked']):<13} | {r['waiver_check']:<12} | {str(r['telemetry_ready']):<15} | {r['telemetry_check']}")
