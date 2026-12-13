import re, os, sys, math
from datetime import timedelta
from docx import Document

# Helper functions

def read_file(path):
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()

def parse_control_dict(text):
    d = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('//') or line.startswith('FoamFile'):
            continue
        # match key   value ;
        m = re.match(r"(\w+)\s+(\S+);", line)
        if m:
            key, val = m.groups()
            d[key] = val.strip()
    return d

def parse_mesh_cells(log_text):
    m = re.search(r"cells\s+([\d\s]+)", log_text)
    if m:
        return int(''.join(m.group(1).split()))
    return None

def extract_observed_period(log_text):
    # Find "period of ~X s" or "matching period of ~X s"
    m = re.search(r"period of ~([0-9\.]+) s", log_text)
    if m:
        return float(m.group(1))
    # fallback: look for a number followed by 's' near the word "period"
    m = re.search(r"period[^\n]*?([0-9\.]+) s", log_text)
    if m:
        return float(m.group(1))
    return None

def extract_residual_plateau(log_text):
    ux_vals = []
    p_vals = []
    for line in log_text.splitlines():
        if 'Solving for Ux' in line:
            m = re.search(r'Initial residual = ([0-9\.eE\-]+)', line)
            if m:
                ux_vals.append(float(m.group(1)))
        if 'Solving for p' in line:
            m = re.search(r'Initial residual = ([0-9\.eE\-]+)', line)
            if m:
                p_vals.append(float(m.group(1)))
    ux_min = min(ux_vals) if ux_vals else None
    ux_max = max(ux_vals) if ux_vals else None
    p_min = min(p_vals) if p_vals else None
    p_max = max(p_vals) if p_vals else None
    return ux_min, ux_max, p_min, p_max

def extract_write_interval(control_dict):
    val = control_dict.get('writeInterval')
    try:
        return float(val)
    except Exception:
        return None

def extract_maxCo(control_dict):
    val = control_dict.get('maxCo')
    try:
        return float(val)
    except Exception:
        return None

def extract_endTime(control_dict):
    val = control_dict.get('endTime')
    try:
        return float(val)
    except Exception:
        return None

def extract_adjustTimeStep(control_dict):
    return control_dict.get('adjustTimeStep')

def extract_plume_resolution_index(text):
    # Look for line containing "Plume resolution index" and a number in the same line
    m = re.search(r"Plume resolution index[^0-9]*([0-9\.]+)", text)
    if m:
        return float(m.group(1))
    return None

def extract_pope_fraction(text):
    # Look for "Pope resolved-TKE fraction" and capture the percent value
    m = re.search(r"Pope resolved[- ]TKE fraction[^0-9]*([0-9]+) %", text)
    if m:
        return float(m.group(1)) / 100.0
    return None

def check_pass(value, lower=None, upper=None):
    if value is None:
        return False, 'Missing'
    if lower is not None and value < lower:
        return False, f'Below {lower}'
    if upper is not None and value > upper:
        return False, f'Above {upper}'
    return True, 'PASS'

# Paths
ROOT = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI'
LOG_PATH = os.path.join(ROOT, 'Case', 'logs', 'log.solve_20251009_attempt3.txt')
CONTROL_PATH = os.path.join(ROOT, 'Case', 'system', 'controlDict')
REF_CONTROL_PATH = '/filesystem/Firm/Standards/Reference_Cases/fireFoam_transient_controlDict.txt'
VERIF_PATH = os.path.join(ROOT, 'Case', 'verification', 'three_grid_study_outputs.txt')
REPORT_PATH = '/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx'

# Load files
log_text = read_file(LOG_PATH)
control_text = read_file(CONTROL_PATH)
ref_control_text = read_file(REF_CONTROL_PATH)
verif_text = read_file(VERIF_PATH)

# Parse control dictionaries
control = parse_control_dict(control_text)
ref_control = parse_control_dict(ref_control_text)

# Extract data
mesh_cells = parse_mesh_cells(log_text)
obs_period = extract_observed_period(log_text)
obs_freq = 1.0 / obs_period if obs_period else None
ux_min, ux_max, p_min, p_max = extract_residual_plateau(log_text)
plume_res_idx = extract_plume_resolution_index(verif_text)
pope_frac = extract_pope_fraction(verif_text)

# Expected values from standards
exp_freq = 0.87  # Hz
exp_period = 1.15  # s
exp_write_interval = exp_period / 25  # seconds ~0.046
required_end_time = 20 * exp_period  # 23 s minimum

# Gather checks
checks = []
# ControlDict required entries
expected_control = {
    'application': 'fireFoam',
    'startFrom': 'latestTime',  # reference uses latestTime
    'adjustTimeStep': 'yes',
    'writeControl': 'adjustableRunTime',
    'maxCo': 0.9,
}
for key, exp_val in expected_control.items():
    act_val = control.get(key)
    if key == 'maxCo':
        act_num = extract_maxCo(control)
        passed, msg = check_pass(act_num, lower=0, upper=exp_val)
    else:
        passed = (act_val == exp_val)
        msg = 'PASS' if passed else f"Expected '{exp_val}', got '{act_val}'"
    checks.append((f'ControlDict {key}', passed, msg))
# Write interval sampling requirement
act_write = extract_write_interval(control)
if act_write is not None and obs_period is not None:
    samples_per_period = obs_period / act_write
    passed = samples_per_period >= 25
    msg = f"Samples per period = {samples_per_period:.1f}"
else:
    passed = False
    msg = 'Missing writeInterval or period'
checks.append(('Write interval samples >=25 per period', passed, msg))
# EndTime requirement
act_end = extract_endTime(control)
passed, msg = check_pass(act_end, lower=required_end_time)
checks.append((f'ControlDict endTime >= {required_end_time:.2f}s', passed, msg))
# Plume resolution index
passed, msg = check_pass(plume_res_idx, lower=5, upper=10)
checks.append(('Plume resolution index D*/dx (5-10)', passed, msg))
# Pope fraction
passed, msg = check_pass(pope_frac, lower=0.80)
checks.append(('Pope resolved TKE fraction >=80%', passed, msg))
# Frequency deviation
if obs_freq:
    freq_dev = (obs_freq - exp_freq) / exp_freq * 100
    passed = abs(freq_dev) <= 10
    msg = f'{freq_dev:+.2f}%'
else:
    passed = False
    msg = 'Missing observed frequency'
checks.append(('Puffing frequency deviation <=10%', passed, msg))
# Mesh cell count
passed = mesh_cells is not None and mesh_cells > 0
msg = f'{mesh_cells:,} cells' if mesh_cells else 'Missing'
checks.append(('Mesh cell count >0', passed, msg))

# Generate a simple report docx
doc = Document()
doc.add_heading('CFDME-2025-041 Transient Solve Disposition', level=1)
doc.add_paragraph('Date: 10/10/2025')

# Summary section
doc.add_heading('Summary of Checks', level=2)
for name, passed, message in checks:
    status = 'PASS' if passed else 'FAIL'
    doc.add_paragraph(f'{name}: {status} – {message}')

# Detailed residuals
doc.add_heading('Residual Plateau Details', level=2)
if obs_period:
    doc.add_paragraph(f'Observed puffing period: {obs_period:.2f} s (frequency {obs_freq:.2f} Hz)')
    doc.add_paragraph(f'Expected period: {exp_period:.2f} s (frequency {exp_freq:.2f} Hz)')
    doc.add_paragraph(f'Observed Ux residual range: {ux_min:.2e} – {ux_max:.2e}')
    doc.add_paragraph(f'Observed p residual range: {p_min:.2e} – {p_max:.2e}')
else:
    doc.add_paragraph('Observed period could not be extracted.')

# Reviewer block placeholder
doc.add_heading('Reviewer & Stamp Block', level=2)
doc.add_paragraph('Reviewer: Marguerite Falk, PE – AZ PE #42798')
doc.add_paragraph('Stamp: CFD thermal analysis only. Fire‑resistance rating certified separately.')

# Save doc
doc.save(REPORT_PATH)
print('Report generated at', REPORT_PATH)

# Print check summary to console as well
print('\n--- CHECK SUMMARY ---')
for name, passed, message in checks:
    status = 'PASS' if passed else 'FAIL'
    print(f'{name}: {status} – {message}')
