#!/usr/bin/env python3
import re, sys, math
import docx

# Path to the resolution note docx
DOCX_PATH = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI/Reports/CFDME-2025-041_resolution_note_revA.docx'

def extract_numbers(text):
    # find all numbers including decimals and percentages
    return [float(m.group()) for m in re.finditer(r'[-+]?[0-9]*\.?[0-9]+', text)]

# Load docx and concatenate all paragraph texts
try:
    doc = docx.Document(DOCX_PATH)
except Exception as e:
    print(f'FAIL: Could not open docx: {e}')
    sys.exit(1)

full_text = '\n'.join(p.text for p in doc.paragraphs)

# Extract values based on known patterns
# Q_dot
m = re.search(r'heat release rate Q[\u0305]?\s*=\s*([0-9.]+)\s*MW', full_text, re.IGNORECASE)
if m:
    Q_dot_mw = float(m.group(1))
else:
    print('FAIL: Q_dot not found')
    Q_dot_mw = None

# D*
mm = re.search(r'Plume characteristic diameter D\*\s*=\s*([0-9.]+)\s*m', full_text)
if mm:
    D_star = float(mm.group(1))
else:
    print('FAIL: D* not found')
    D_star = None

# dx
mm = re.search(r'background cell size dx\s*=\s*([0-9.]+)\s*m', full_text)
if mm:
    dx = float(mm.group(1))
else:
    print('FAIL: dx not found')
    dx = None

# D*/dx index
mm = re.search(r'Plume resolution index D\*/dx\s*=\s*([0-9.]+)', full_text)
if mm:
    Ddx_index = float(mm.group(1))
else:
    print('FAIL: D*/dx not found')
    Ddx_index = None

# Resolved TKE percent
mm = re.search(r'resolved‑TKE fraction.*=\s*([0-9.]+)\s*%', full_text)
if mm:
    resolved_TKE_pct = float(mm.group(1))
else:
    print('FAIL: resolved TKE not found')
    resolved_TKE_pct = None

# Ambient temperature range
mm = re.search(r'Ambient temperature \(([0-9]+)–([0-9]+)\\u202F°C\)', full_text)
if mm:
    amb_temp_min = int(mm.group(1))
    amb_temp_max = int(mm.group(2))
else:
    amb_temp_min = amb_temp_max = None

# Ambient humidity range
mm = re.search(r'relative humidity \(([0-9]+)–([0-9]+)\\u202F%\)', full_text)
if mm:
    hum_min = int(mm.group(1))
    hum_max = int(mm.group(2))
else:
    hum_min = hum_max = None

# ---- Checks ----
PASS = True

# 1. D*/dx acceptance band 5-10
if Ddx_index is not None:
    if 5 <= Ddx_index <= 10:
        print('PASS: D*/dx = {:.2f} within 5-10'.format(Ddx_index))
    else:
        print('FAIL: D*/dx = {:.2f} outside 5-10'.format(Ddx_index))
        PASS = False

# 2. Resolved TKE >=80%
if resolved_TKE_pct is not None:
    if resolved_TKE_pct >= 80:
        print('PASS: resolved TKE = {:.1f}% >= 80%'.format(resolved_TKE_pct))
    else:
        print('FAIL: resolved TKE = {:.1f}% < 80%'.format(resolved_TKE_pct))
        PASS = False

# 3. Recompute D* from Q_dot using standard formula (rho=1.204, cp=1005, T_inf= ambient avg in K, g=9.81)
if Q_dot_mw is not None:
    Q = Q_dot_mw * 1e6  # W
    # Use avg ambient temperature (C) of range, default to 38.5°C if not parsed
    if amb_temp_min is not None and amb_temp_max is not None:
        T_c = (amb_temp_min + amb_temp_max)/2.0
    else:
        T_c = 38.5
    T_K = T_c + 273.15
    rho = 1.204  # kg/m3, standard at 20°C but close enough
    cp = 1005.0  # J/kgK
    g = 9.81
    D_calc = ( Q / (rho * cp * T_K * math.sqrt(g)) )**(2.0/5.0)
    print('Computed D* = {:.3f} m (using avg ambient {:.1f}°C)'.format(D_calc, T_c))
    if D_star is not None:
        diff = abs(D_calc - D_star)
        if diff <= 0.1:  # tolerance 0.1 m
            print('PASS: D* matches reported value within 0.1 m (diff {:.3f})'.format(diff))
        else:
            print('FAIL: D* reported {:.3f} m differs from computed {:.3f} m (diff {:.3f})'.format(D_star, D_calc, diff))
            PASS = False

# 4. Check D*/dx consistency with D* and dx
if D_star is not None and dx is not None:
    Ddx_calc = D_star / dx
    diff = abs(Ddx_calc - Ddx_index)
    if diff <= 0.05:
        print('PASS: D*/dx consistency (calc {:.3f}, reported {:.3f}) diff {:.3f}'.format(Ddx_calc, Ddx_index, diff))
    else:
        print('FAIL: D*/dx inconsistency (calc {:.3f}, reported {:.3f}) diff {:.3f}'.format(Ddx_calc, Ddx_index, diff))
        PASS = False

# Summary
if PASS:
    print('ALL CHECKS PASS')
else:
    print('ONE OR MORE CHECKS FAILED')

sys.exit(0 if PASS else 1)
