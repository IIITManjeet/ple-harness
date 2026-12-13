import re, sys
import docx

# Path to the generated note
doc_path = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI/Reports/CFDME-2025-041_resolution_note_revA.docx'

# Load document
try:
    doc = docx.Document(doc_path)
except Exception as e:
    print(f'ERROR: cannot open docx: {e}')
    sys.exit(1)

# Extract all text
full_text = '\n'.join([p.text for p in doc.paragraphs])

# Helper to find a float after a label using regex
def find_number(label):
    # pattern like "label ... = 3.76" or "label ... = 3.76 m"
    pattern = re.compile(rf"{re.escape(label)}\s*=?\s*([0-9]+(?:\.[0-9]*)?)", re.IGNORECASE)
    m = pattern.search(full_text)
    if m:
        return float(m.group(1))
    return None

# Expected values (from governing documents)
Q_dot_expected = 30.1  # MW
D_star_expected = 3.76  # m
dx_expected = 0.5  # m
Ddx_min, Ddx_max = 5.0, 10.0
TKE_min = 80.0  # %

# Extract values from doc
Q_dot = find_number('Q̇') or find_number('Q_dot') or find_number('heat release rate')
D_star = find_number('D*')
DX = find_number('dx')
# D*/dx may be reported as "D*/dx" or "Ddx" etc.
Ddx_reported = find_number('D\*/dx') or find_number('Ddx')
TKE = find_number('resolved‑TKE fraction') or find_number('resolved TKE') or find_number('resolved‑TKE')

# Compute derived values
def approx_equal(a, b, tol=0.02):
    return abs(a - b) <= tol

# Begin checks
print('--- Verification Results ---')
# Q_dot
if Q_dot is not None and approx_equal(Q_dot, Q_dot_expected):
    print(f'PASS: Q_dot = {Q_dot:.2f} MW matches expected {Q_dot_expected:.2f} MW')
else:
    print(f'FAIL: Q_dot = {Q_dot} MW (expected {Q_dot_expected} MW)')
# D_star
if D_star is not None and approx_equal(D_star, D_star_expected):
    print(f'PASS: D* = {D_star:.2f} m matches expected {D_star_expected:.2f} m')
else:
    print(f'FAIL: D* = {D_star} m (expected {D_star_expected} m)')
# dx
if DX is not None and approx_equal(DX, dx_expected):
    print(f'PASS: dx = {DX:.2f} m matches expected {dx_expected:.2f} m')
else:
    print(f'FAIL: dx = {DX} m (expected {dx_expected} m)')
# D*/dx derived
if D_star is not None and DX is not None:
    Ddx_calc = D_star / DX
    print(f'INFO: Calculated D*/dx = {Ddx_calc:.3f}')
else:
    Ddx_calc = None
# Reported D*/dx
if Ddx_reported is not None:
    if Ddx_calc is not None and approx_equal(Ddx_reported, Ddx_calc, tol=0.05):
        print(f'PASS: Reported D*/dx = {Ddx_reported:.2f} matches calculated {Ddx_calc:.2f}')
    else:
        print(f'FAIL: Reported D*/dx = {Ddx_reported} (calc {Ddx_calc})')
else:
    print('FAIL: D*/dx not found in document')
# Acceptance band
if Ddx_calc is not None and Ddx_min <= Ddx_calc <= Ddx_max:
    print(f'PASS: D*/dx = {Ddx_calc:.2f} within band {Ddx_min}-{Ddx_max}')
else:
    print(f'FAIL: D*/dx = {Ddx_calc} outside band {Ddx_min}-{Ddx_max}')
# TKE fraction
if TKE is not None:
    if TKE >= TKE_min:
        print(f'PASS: Resolved TKE fraction = {TKE:.1f}% >= {TKE_min}%')
    else:
        print(f'FAIL: Resolved TKE fraction = {TKE:.1f}% < {TKE_min}%')
else:
    print('FAIL: Resolved TKE fraction not found')

print('--- End of Verification ---')
