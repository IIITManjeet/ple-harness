#!/usr/bin/env python3
import re, sys, math
import docx

DOCX_PATH = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI/Reports/CFDME-2025-041_resolution_note_revA.docx'

# Load the document
try:
    doc = docx.Document(DOCX_PATH)
except Exception as e:
    print(f'ERROR: cannot open docx: {e}')
    sys.exit(1)

full_text = '\n'.join(p.text for p in doc.paragraphs)

# Helper to extract the first float after a label
def extract(label_patterns):
    for pat in label_patterns:
        # Look for patterns like "label ... = 3.76" possibly with units
        regex = re.compile(fr"{pat}\s*[:=]?\s*([0-9]+(?:\.[0-9]*)?)", re.IGNORECASE)
        m = regex.search(full_text)
        if m:
            return float(m.group(1))
    return None

# Extract reported values
Q_dot = extract([r'heat release rate', r'Q\s*\u0305', r'Q_dot'])
D_star_reported = extract([r'Plume characteristic diameter D\*', r'D\*'])
DX_reported = extract([r'background cell size dx', r'dx'])
Ddx_reported = extract([r'Plume resolution index D\*/dx', r'Ddx', r'D\*/dx'])
TKE_reported = extract([r'resolved‑TKE fraction', r'resolved TKE fraction', r'resolved TKE'])
# Ambient ranges (min‑max) extracted as two numbers
ambient_match = re.search(r'Ambient temperature \((\d+)[–-](\d+)\\u202F°C\)', full_text)
if ambient_match:
    amb_min = int(ambient_match.group(1))
    amb_max = int(ambient_match.group(2))
    amb_avg = (amb_min + amb_max) / 2.0
else:
    amb_min = amb_max = amb_avg = None

# Constants from the standard (section 2 of Modeling Standard)
rho = 1.204      # kg/m3 (standard atmosphere at 20 °C)
cp = 1005.0      # J/(kg·K)
g = 9.81        # m/s2
T_std = 293.15   # K (20 °C)

# Compute D* independently using two ambient temperatures
if Q_dot is not None:
    Q = Q_dot * 1e6  # W
    # Using standard 20 °C temperature (T_std)
    D_star_std = ( Q / (rho * cp * T_std * math.sqrt(g)) )**(2.0/5.0)
    # Using average site temperature (if available)
    if amb_avg is not None:
        T_site = amb_avg + 273.15
        D_star_site = ( Q / (rho * cp * T_site * math.sqrt(g)) )**(2.0/5.0)
    else:
        D_star_site = None
else:
    D_star_std = D_star_site = None

# Compute derived D*/dx from reported D* and dx
if D_star_reported is not None and DX_reported is not None:
    Ddx_calc = D_star_reported / DX_reported
else:
    Ddx_calc = None

# Tolerances
tol_val = 0.05      # absolute tolerance for lengths (m)
rel_tol = 0.02      # relative tolerance for dimensionless ratios

print('--- Independent Verification ---')
# Q_dot check
if Q_dot is not None and math.isclose(Q_dot, 30.1, rel_tol=rel_tol):
    print(f'PASS: Q_dot = {Q_dot:.2f} MW (matches expected 30.1 MW)')
else:
    print(f'FAIL: Q_dot = {Q_dot} MW (expected 30.1 MW)')
# D* reported vs independent calculations
if D_star_reported is not None:
    if D_star_std is not None and abs(D_star_reported - D_star_std) <= tol_val:
        print(f'PASS: Reported D* = {D_star_reported:.3f} m matches standard‑temp calc {D_star_std:.3f} m (Δ ≤ {tol_val})')
    elif D_star_site is not None and abs(D_star_reported - D_star_site) <= tol_val:
        print(f'PASS: Reported D* = {D_star_reported:.3f} m matches site‑temp calc {D_star_site:.3f} m (Δ ≤ {tol_val})')
    else:
        print(f'FAIL: Reported D* = {D_star_reported:.3f} m differs from independent calc (std={D_star_std:.3f}, site={D_star_site:.3f})')
else:
    print('FAIL: D* not found')
# dx check
if DX_reported is not None and math.isclose(DX_reported, 0.5, rel_tol=rel_tol):
    print(f'PASS: dx = {DX_reported:.3f} m (matches expected 0.5 m)')
else:
    print(f'FAIL: dx = {DX_reported} m (expected 0.5 m)')
# D*/dx reported vs calc
if Ddx_reported is not None:
    if Ddx_calc is not None and abs(Ddx_reported - Ddx_calc) <= 0.05:
        print(f'PASS: Reported D*/dx = {Ddx_reported:.3f} matches calc {Ddx_calc:.3f}')
    else:
        print(f'FAIL: Reported D*/dx = {Ddx_reported:.3f} differs from calc {Ddx_calc}')
else:
    print('FAIL: D*/dx not found in document')
# Acceptance band check
if Ddx_calc is not None:
    if 5.0 <= Ddx_calc <= 10.0:
        print(f'PASS: D*/dx = {Ddx_calc:.3f} lies within required band 5‑10')
    else:
        print(f'FAIL: D*/dx = {Ddx_calc:.3f} outside required band')
# TKE check
if TKE_reported is not None:
    if TKE_reported >= 80.0:
        print(f'PASS: Resolved TKE = {TKE_reported:.1f}% >= 80%')
    else:
        print(f'FAIL: Resolved TKE = {TKE_reported:.1f}% < 80%')
else:
    print('FAIL: Resolved TKE fraction not found')

print('--- End of Verification ---')

# Exit status: 0 if all PASS, 1 otherwise
overall_pass = all([
    Q_dot is not None and math.isclose(Q_dot, 30.1, rel_tol=rel_tol),
    D_star_reported is not None and (
        (D_star_std is not None and abs(D_star_reported - D_star_std) <= tol_val) or
        (D_star_site is not None and abs(D_star_reported - D_star_site) <= tol_val)
    ),
    DX_reported is not None and math.isclose(DX_reported, 0.5, rel_tol=rel_tol),
    Ddx_reported is not None and Ddx_calc is not None and abs(Ddx_reported - Ddx_calc) <= 0.05,
    5.0 <= Ddx_calc <= 10.0,
    TKE_reported is not None and TKE_reported >= 80.0,
])

sys.exit(0 if overall_pass else 1)
