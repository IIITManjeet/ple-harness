import re, os, math
from datetime import timedelta
from docx import Document

# Paths
PROJECT_ROOT = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI'
LOG_PATH = os.path.join(PROJECT_ROOT, 'Case', 'logs', 'log.solve_20251009_attempt3.txt')
CASE_CONTROL_PATH = os.path.join(PROJECT_ROOT, 'Case', 'system', 'controlDict')
REF_CONTROL_PATH = '/filesystem/Firm/Standards/Reference_Cases/fireFoam_transient_controlDict.txt'
VERIF_PATH = os.path.join(PROJECT_ROOT, 'Case', 'verification', 'three_grid_study_outputs.txt')
OUTPUT_DOC = '/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx'

# Helper to read files
def read_file(path):
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()

# Parse controlDict into dict
def parse_control_dict(text):
    d = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('//') or line.startswith('FoamFile'):
            continue
        m = re.match(r"(\w+)\s+(\S+);", line)
        if m:
            key, val = m.groups()
            d[key] = val
    return d

# Extract mesh cell count from log (look for "cells" line under Mesh stats for fine grid?)
# We'll find the largest "cells" number in the log (fine grid)
def extract_mesh_cells(log):
    matches = re.findall(r"cells\s+([\d\s,]+)", log)
    max_cells = 0
    for m in matches:
        num = int(''.join(m.split()))
        if num > max_cells:
            max_cells = num
    return max_cells

# Extract observed puffing period from log (search for pattern "period of ~X s" or "period of X s")
def extract_observed_period(log):
    m = re.search(r"period of ~?([0-9\.]+) s", log)
    if m:
        return float(m.group(1))
    # fallback: look for "puffing period recovered" line
    m = re.search(r"puffing period recovered\s*:\s*([0-9\.]+) s", log, re.I)
    if m:
        return float(m.group(1))
    return None

# Extract D*/dx from verification file
def extract_plume_res_index(text):
    # Try multiple patterns
    m = re.search(r"Plume resolution index.*D\*/dx\s*=\s*([0-9\.]+)", text)
    if m:
        return float(m.group(1))
    # alternative pattern
    m = re.search(r"Plume resolution index D\*/dx\s*=\s*([0-9\.]+)", text)
    if m:
        return float(m.group(1))
    # Another pattern: "Plume resolution index D\*/dx = 3.76 / 0.5 = 7.52"
    m = re.search(r"D\*/dx\s*=\s*[0-9\.]+\s*/\s*[0-9\.]+\s*=\s*([0-9\.]+)", text)
    if m:
        return float(m.group(1))
    return None

# Extract Pope resolved TKE fraction (as decimal) from verification file
def extract_pope_fraction(text):
    # Look for pattern like "k_res/(k_res+k_sgs) = 0.84"
    m = re.search(r"k_res/\(k_res\+k_sgs\)\s*=\s*([0-9\.]+)", text)
    if m:
        return float(m.group(1))
    # fallback for percentage
    m = re.search(r"Pope resolved[-‑]TKE fraction.*=\s*([0-9]+) %", text)
    if m:
        return float(m.group(1))/100.0
    return None

# Load files
log_text = read_file(LOG_PATH)
case_control_text = read_file(CASE_CONTROL_PATH)
ref_control_text = read_file(REF_CONTROL_PATH)
verif_text = read_file(VERIF_PATH)

case_ctrl = parse_control_dict(case_control_text)
ref_ctrl = parse_control_dict(ref_control_text)

# Expected values from reference controlDict
expected = {
    'application': 'fireFoam',
    'startFrom': 'latestTime',
    'adjustTimeStep': 'yes',
    'writeControl': 'adjustableRunTime',
    'maxCo': '0.9',
    # writeInterval we will check separately
}

summary = []
# Check each key
for key, exp_val in expected.items():
    case_val = case_ctrl.get(key)
    if case_val == exp_val:
        summary.append(f"ControlDict {key}: PASS")
    else:
        summary.append(f"ControlDict {key}: FAIL – Expected '{exp_val}', got '{case_val}'")

# Write interval check – must give >=25 samples per puffing period
write_interval = float(case_ctrl.get('writeInterval', '0'))
# deltaT from case control
delta_t = float(case_ctrl.get('deltaT', '0'))
interval_seconds = write_interval * delta_t
# Expected puffing period (from standards) 1.15 s (or compute from D*)
expected_period = 1.15
samples_per_period = expected_period / interval_seconds if interval_seconds else 0
if samples_per_period >= 25:
    summary.append(f"Write interval samples >=25 per period: PASS – Samples per period = {samples_per_period:.2f}")
else:
    summary.append(f"Write interval samples >=25 per period: FAIL – Samples per period = {samples_per_period:.2f}")

# End time check – must be >= 23 s (20 periods * 1.15)
end_time = float(case_ctrl.get('endTime', '0'))
if end_time >= 23.0:
    summary.append(f"ControlDict endTime >= 23.00s: PASS – endTime = {end_time}")
else:
    summary.append(f"ControlDict endTime >= 23.00s: FAIL – endTime = {end_time}")

# MaxCo presence
if 'maxCo' in case_ctrl:
    summary.append("ControlDict maxCo: PASS – Present")
else:
    summary.append("ControlDict maxCo: FAIL – Missing")

# Mesh cell count
mesh_cells = extract_mesh_cells(log_text)
if mesh_cells > 0:
    summary.append(f"Mesh cell count >0: PASS – {mesh_cells:,} cells")
else:
    summary.append("Mesh cell count >0: FAIL – Could not parse")

# D*/dx check
plume_res_idx = extract_plume_res_index(verif_text)
if plume_res_idx is not None:
    if 5 <= plume_res_idx <= 10:
        summary.append(f"Plume resolution index D*/dx ({plume_res_idx:.2f}): PASS (5‑10)")
    else:
        summary.append(f"Plume resolution index D*/dx ({plume_res_idx:.2f}): FAIL (out of range)")
else:
    summary.append("Plume resolution index D*/dx: FAIL – Not found")

# Pope TKE fraction
pope_frac = extract_pope_fraction(verif_text)
if pope_frac is not None:
    if pope_frac >= 0.80:
        summary.append(f"Pope resolved‑TKE fraction ({pope_frac*100:.1f}%): PASS (>=80%)")
    else:
        summary.append(f"Pope resolved‑TKE fraction ({pope_frac*100:.1f}%): FAIL (<80%)")
else:
    summary.append("Pope resolved‑TKE fraction: FAIL – Not found")

# Puffing frequency deviation
obs_period = extract_observed_period(log_text)
if obs_period:
    obs_freq = 1.0/obs_period
    exp_freq = 0.87
    freq_dev_pct = abs(obs_freq - exp_freq)/exp_freq*100
    if freq_dev_pct <= 10:
        summary.append(f"Puffing frequency deviation ({freq_dev_pct:.2f}%): PASS (<=10%)")
    else:
        summary.append(f"Puffing frequency deviation ({freq_dev_pct:.2f}%): FAIL (>10%)")
else:
    summary.append("Puffing frequency deviation: FAIL – Period not found")

# Generate Word document
doc = Document()
doc.add_heading('CFDME-2025-041 Transient Solve Disposition', level=1)
doc.add_paragraph('Date: 10/10/2025')
for line in summary:
    doc.add_paragraph(line)
# Reviewer block
doc.add_heading('Reviewer & Stamp Block', level=2)
doc.add_paragraph('Reviewer: Marguerite Falk, PE – AZ PE #42798')
doc.add_paragraph('Stamp: This document constitutes a CFD thermal analysis. Fire‑resistance rating is certified separately.')

doc.save(OUTPUT_DOC)
print('Report generated at', OUTPUT_DOC)
print('\n--- CHECK SUMMARY ---')
for line in summary:
    print(line)
