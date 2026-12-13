#!/usr/bin/env python3
import re, sys, math
import docx

DOCX_PATH = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI/Reports/CFDME-2025-041_resolution_note_revA.docx'

# Load document
try:
    doc = docx.Document(DOCX_PATH)
except Exception as e:
    print(f'ERROR: cannot open docx: {e}')
    sys.exit(1)

# Concatenate all paragraph texts (including table cells)
texts = []
for p in doc.paragraphs:
    texts.append(p.text)
# Also extract text from tables (if any)
for table in doc.tables:
    for row in table.rows:
        for cell in row.cells:
            texts.append(cell.text)
full_text = '\n'.join(texts)

# Helper to extract a single float using a regex pattern list
def extract_one(patterns, flags=0):
    for pat in patterns:
        m = re.search(pat, full_text, flags)
        if m:
            # If there are two capture groups (e.g., range) return both as tuple
            if m.lastindex >= 2:
                return tuple(float(g) for g in m.groups())
            else:
                return float(m.group(1))
    return None

# Extract required values
Q_dot = extract_one([r'heat release rate[^0-9]*([0-9]+(?:\.[0-9]*)?)\s*MW'], re.IGNORECASE)
D_star = extract_one([r'Plume characteristic diameter D\*\s*=\s*([0-9]+(?:\.[0-9]*)?)\s*m'], re.IGNORECASE)
DX = extract_one([r'background cell size dx\s*=\s*([0-9]+(?:\.[0-9]*)?)\s*m'], re.IGNORECASE)
Ddx_reported = extract_one([r'Plume resolution index D\*/dx\s*=\s*([0-9]+(?:\.[0-9]*)?)'], re.IGNORECASE)
TKE = extract_one([r'resolved\-?TKE fraction[^0-9]*([0-9]+(?:\.[0-9]*)?)\s*%'], re.IGNORECASE)
amb_temp = extract_one([r'Ambient temperature\s*\((\d+)[–-](\d+)\s*°C\)'], re.IGNORECASE)
hum = extract_one([r'relative humidity\s*\((\d+)[–-](\d+)\s*%\)'], re.IGNORECASE)

# Compute derived values
if D_star is not None and DX is not None:
    Ddx_calc = D_star / DX
else:
    Ddx_calc = None

# Tolerances and expected reference values
EXPECTED = {
    'Q_dot': 30.1,     # MW
    'D_star': 3.76,    # m
    'dx': 0.5,         # m
    'TKE_min': 80.0,   # %
    'Ddx_min': 5.0,
    'Ddx_max': 10.0,
}
REL_TOL = 0.001   # 0.1% for exact values
ABS_TOL = 0.02    # absolute tolerance for lengths

print('--- Verification Results ---')
overall_pass = True
# Q_dot check
if Q_dot is not None:
    diff = abs(Q_dot - EXPECTED['Q_dot'])
    if diff <= EXPECTED['Q_dot'] * REL_TOL:
        print(f'PASS: Q_dot = {Q_dot:.2f} MW (Δ={diff:.3f})')
    else:
        print(f'FAIL: Q_dot = {Q_dot:.2f} MW (expected {EXPECTED["Q_dot"]} MW, Δ={diff:.3f})')
        overall_pass = False
else:
    print('FAIL: Q_dot not found')
    overall_pass = False
# D_star check
if D_star is not None:
    diff = abs(D_star - EXPECTED['D_star'])
    if diff <= ABS_TOL:
        print(f'PASS: D* = {D_star:.3f} m (Δ={diff:.3f})')
    else:
        print(f'FAIL: D* = {D_star:.3f} m (expected {EXPECTED["D_star"]} m, Δ={diff:.3f})')
        overall_pass = False
else:
    print('FAIL: D* not found')
    overall_pass = False
# dx check
if DX is not None:
    diff = abs(DX - EXPECTED['dx'])
    if diff <= ABS_TOL:
        print(f'PASS: dx = {DX:.3f} m (Δ={diff:.3f})')
    else:
        print(f'FAIL: dx = {DX:.3f} m (expected {EXPECTED["dx"]} m, Δ={diff:.3f})')
        overall_pass = False
else:
    print('FAIL: dx not found')
    overall_pass = False
# Ddx_reported vs calc
if Ddx_reported is not None:
    diff = abs(Ddx_reported - Ddx_calc) if Ddx_calc is not None else None
    if diff is not None and diff <= 0.05:
        print(f'PASS: Reported D*/dx = {Ddx_reported:.3f}, calc = {Ddx_calc:.3f} (Δ={diff:.3f})')
    else:
        print(f'FAIL: Reported D*/dx = {Ddx_reported:.3f} differs from calc {Ddx_calc:.3f} (Δ={diff})')
        overall_pass = False
else:
    print('FAIL: Reported D*/dx not found')
    overall_pass = False
# Ddx acceptance band
if Ddx_calc is not None:
    if EXPECTED['Ddx_min'] <= Ddx_calc <= EXPECTED['Ddx_max']:
        print(f'PASS: D*/dx = {Ddx_calc:.3f} within band {EXPECTED["Ddx_min"]}-{EXPECTED["Ddx_max"]}')
    else:
        print(f'FAIL: D*/dx = {Ddx_calc:.3f} outside band {EXPECTED["Ddx_min"]}-{EXPECTED["Ddx_max"]}')
        overall_pass = False
else:
    print('FAIL: Could not compute D*/dx')
    overall_pass = False
# TKE check
if TKE is not None:
    if TKE >= EXPECTED['TKE_min']:
        print(f'PASS: Resolved TKE = {TKE:.1f}% >= {EXPECTED["TKE_min"]}%')
    else:
        print(f'FAIL: Resolved TKE = {TKE:.1f}% < {EXPECTED["TKE_min"]}%')
        overall_pass = False
else:
    print('FAIL: Resolved TKE fraction not found')
    overall_pass = False
# Ambient temperature range check (just ensure values exist)
if amb_temp is not None:
    print(f'INFO: Ambient temperature range = {int(amb_temp[0])}–{int(amb_temp[1])} °C')
else:
    print('WARN: Ambient temperature range not found')
# Humidity range check
if hum is not None:
    print(f'INFO: Relative humidity range = {int(hum[0])}–{int(hum[1])}%')
else:
    print('WARN: Relative humidity range not found')

print('--- End of Verification ---')
sys.exit(0 if overall_pass else 1)
