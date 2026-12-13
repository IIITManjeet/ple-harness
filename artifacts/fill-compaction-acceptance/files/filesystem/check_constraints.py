import re, json, sys, math
from pathlib import Path

# Helper to read file as text (decoded)
def read_text(path):
    with open(path, 'rb') as f:
        data = f.read()
    try:
        return data.decode('utf-8')
    except UnicodeDecodeError:
        return data.decode('latin-1')

# Paths to key documents (relative to root /filesystem)
proctor_path = '/filesystem/Birchwood/PackageA/04_Materials/Proctor_D1557_PackageA_Structural_Fill.pdf'
field_path = '/filesystem/Birchwood/PackageA/04_Materials/Field_Density_Report_SF-26-0708.pdf'
spec_path = '/filesystem/Birchwood/PackageA/03_Specifications/Spec_312000_Earth_Moving_Rev3.pdf'
fill_excel_path = '/filesystem/Birchwood/PackageA/05_Field/Fill_Placement_Records_BlockA_SlabOnGrade.xlsx'
accept_path = '/filesystem/Thelbridge_Materials_Acceptance_Fill_Compaction_2026-0708.docx'

# 1. Load Proctor report and extract max dry density & optimum moisture
proctor_text = read_text(proctor_path)
max_dd = None
opt_moist = None
lines = proctor_text.splitlines()
for i, line in enumerate(lines):
    if 'Maximum dry density' in line:
        # Try to find value on same line
        m = re.search(r'([0-9]+\.?[0-9]*)\s*pcf', line, re.I)
        if m:
            max_dd = float(m.group(1))
        else:
            # Look at next line for value
            if i+1 < len(lines):
                nxt = lines[i+1]
                m2 = re.search(r'([0-9]+\.?[0-9]*)\s*pcf', nxt)
                if m2:
                    max_dd = float(m2.group(1))
    if 'Optimum moisture' in line:
        # Try to find value on same line
        m = re.search(r'([0-9]+\.?[0-9]*)\s*%?', line)
        if m:
            opt_moist = float(m.group(1))
        else:
            if i+1 < len(lines):
                nxt = lines[i+1]
                m2 = re.search(r'([0-9]+\.?[0-9]*)', nxt)
                if m2:
                    opt_moist = float(m2.group(1))
if max_dd is None or opt_moist is None:
    sys.exit('ERROR: Could not parse Proctor values')

# 2. Load Field Density report and parse test rows (FD-xx)
field_text = read_text(field_path)
# Each line containing FD- has pattern: FD-xx Elevation ... Lift N Dry Moisture ...
field_tests = []
for line in field_text.splitlines():
    line = line.strip()
    if not line.startswith('FD-'):
        continue
    # split tokens; find index of 'Lift'
    tokens = line.split()
    try:
        lift_idx = tokens.index('Lift')
        dry = float(tokens[lift_idx+2])
        moist = float(tokens[lift_idx+3])
        test_id = tokens[0]
        field_tests.append({'id': test_id, 'dry': dry, 'moist': moist})
    except Exception:
        continue

# 3. Compute compliance per test
results = []
for t in field_tests:
    pct = t['dry'] / max_dd * 100.0
    density_ok = pct >= 95.0
    moisture_ok = (opt_moist - 1.0) <= t['moist'] <= (opt_moist + 2.0)
    results.append({
        'id': t['id'],
        'dry': t['dry'],
        'moist': t['moist'],
        'pct_of_max': round(pct,1),
        'density_ok': density_ok,
        'moisture_ok': moisture_ok
    })

# 4. Verify test frequency (Spec 31 20 00 Art 3.7): at least 1 test per 5,000 sf and minimum 3 tests per lift
pad_area = 11400.0  # sf from placement records
required_by_area = math.ceil(pad_area / 5000.0)
required_by_lift = 3
actual_tests = len(field_tests)
freq_ok = actual_tests >= required_by_area and actual_tests >= required_by_lift

# 5. Verify acceptance record references Item 054 and required fields
accept_text = read_text(accept_path)
item_ok = bool(re.search(r'Item\s*054', accept_text))
spec_ok = bool(re.search(r'31\s*20\s*00', accept_text))
article_ok = bool(re.search(r'3\.4\.B', accept_text))

# 6. Verify spec section contains Article 3.4.B (as sanity check)
spec_text = read_text(spec_path)
spec_contains_article = bool(re.search(r'Article\s*3\.4\.B', spec_text))

# 7. Load fill placement Excel to confirm that each lift has at least 3 density tests (per spec) and total tests
import openpyxl
wb = openpyxl.load_workbook(fill_excel_path, data_only=True)
# The sheet named 'Daily Placement Log' contains test identifiers in column 11 (zero‑based index 10)
ws = wb['Daily Placement Log']
lift_test_counts = {}
for row in ws.iter_rows(min_row=2, values_only=True):
    lift = row[0]
    tests_col = row[11]
    if tests_col:
        # extract number of tests via regex
        m = re.search(r'(\d+)\s*tests', tests_col)
        if m:
            cnt = int(m.group(1))
        else:
            cnt = 0
        lift_test_counts[lift] = lift_test_counts.get(lift, 0) + cnt

# 8. Compile summary
summary = {
    'proctor': {'max_dd_pcf': max_dd, 'opt_moist_%': opt_moist},
    'field_tests': results,
    'test_frequency': {'required_by_area': required_by_area, 'required_by_lift': required_by_lift, 'actual': actual_tests, 'pass': freq_ok},
    'acceptance_record': {'item_054_present': item_ok, 'spec_31_20_00_present': spec_ok, 'article_3_4_B_present': article_ok},
    'spec_contains_article_3_4_B': spec_contains_article,
    'lift_test_counts': lift_test_counts,
    'lift_test_counts_pass': all(cnt >= 3 for cnt in lift_test_counts.values())
}
print(json.dumps(summary, indent=2))
