import re, os, math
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
        m = re.match(r"(\w+)\s+([\S]+);", line)
        if m:
            k, v = m.groups()
            d[k] = v
    return d

def parse_mesh_cells(log_text):
    m = re.search(r"cells\s+([\d\s]+)", log_text)
    if m:
        return int(''.join(m.group(1).split()))
    return None

def extract_write_interval(control_dict):
    wi = control_dict.get('writeInterval')
    if wi:
        try:
            return float(wi)
        except ValueError:
            return None
    return None

def extract_plume_resolution_idx(text):
    # Try to capture the reported value after "reported as" or after second '='
    m = re.search(r"reported as\s*([0-9\.]+)", text)
    if m:
        return float(m.group(1))
    # fallback: capture the final numeric after last '='
    m = re.search(r"=\s*([0-9\.]+)\s*(?:%|\))", text)
    if m:
        return float(m.group(1))
    return None

def extract_pope_fraction(text):
    # Look for a decimal after '=' on the Pope line
    m = re.search(r"Pope resolved[-]TKE fraction.*=\s*([0-9\.]+)", text, re.IGNORECASE)
    if m:
        return float(m.group(1))
    return None

# Paths
root = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI'
log_path = os.path.join(root, 'Case', 'logs', 'log.solve_20251009_attempt3.txt')
control_path = os.path.join(root, 'Case', 'system', 'controlDict')
ref_control_path = '/filesystem/Reference_Cases/fireFoam_transient_controlDict.txt'
verif_path = os.path.join(root, 'Case', 'verification', 'three_grid_study_outputs.txt')
output_path = '/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx'

# Load files
log_text = read_file(log_path)
control_text = read_file(control_path)
ref_control_text = read_file(ref_control_path)
verif_text = read_file(verif_path)

# Parse data
mesh_cells = parse_mesh_cells(log_text)
control = parse_control_dict(control_text)
ref_control = parse_control_dict(ref_control_text)

# Expected values from standards
exp_freq = 0.87  # Hz
exp_period = 1.15  # s
exp_write_samples = 25

# Comparison of controlDict entries
keys = ['application','startFrom','adjustTimeStep','writeControl','maxCo']
control_results = {}
for k in keys:
    control_results[k] = (control.get(k), ref_control.get(k))

# Write interval checks
write_interval = extract_write_interval(control)
if write_interval is None:
    samples_per_period = None
else:
    samples_per_period = exp_period / write_interval

# Verification criteria
plume_res_idx = extract_plume_resolution_idx(verif_text)
plume_res_pass = plume_res_idx is not None and 5 <= plume_res_idx <= 10
pope_frac = extract_pope_fraction(verif_text)
pope_pass = pope_frac is not None and pope_frac >= 0.80

# Frequency check from attempt log (use observed period from log if present)
# Search for "Puffing period recovered" lines
m = re.search(r"Puffing period recovered\s*:\s*([0-9\.]+)\s*s", log_text)
obs_period = float(m.group(1)) if m else None
if obs_period:
    obs_freq = 1.0 / obs_period
    freq_dev = (obs_freq - exp_freq) / exp_freq * 100.0
else:
    freq_dev = None

# Build report
doc = Document()
doc.add_heading('CFDME-2025-041 Transient Solve Disposition', level=1)
doc.add_paragraph('Date: 10/10/2025')

# ControlDict section
sec = doc.add_heading('ControlDict Conformance', level=2)
for k, (v, rv) in control_results.items():
    status = 'PASS' if v == rv else 'FAIL'
    doc.add_paragraph(f"{k}: {status} – Expected '{rv}', got '{v}'")

# Write interval sampling
sec = doc.add_heading('Write Interval Sampling Check', level=2)
if samples_per_period is None:
    doc.add_paragraph('Write interval not defined – FAIL')
else:
    status = 'PASS' if samples_per_period >= exp_write_samples else 'FAIL'
    doc.add_paragraph(f"Samples per puffing period: {samples_per_period:.2f} – {status} (required >= {exp_write_samples})")

# Frequency deviation
sec = doc.add_heading('Puffing Frequency Check', level=2)
if freq_dev is not None:
    status = 'PASS' if abs(freq_dev) <= 10 else 'FAIL'
    doc.add_paragraph(f"Observed frequency deviation: {freq_dev:+.2f}% – {status}")
else:
    doc.add_paragraph('Observed period not found – FAIL')

# LES verification criteria
sec = doc.add_heading('LES Verification Criteria', level=2)
if plume_res_idx is not None:
    doc.add_paragraph(f"Plume resolution index D*/dx = {plume_res_idx:.2f} – {'PASS' if plume_res_pass else 'FAIL'} (required 5‑10)")
else:
    doc.add_paragraph('Plume resolution index not found – FAIL')
if pope_frac is not None:
    doc.add_paragraph(f"Pope resolved‑TKE fraction = {pope_frac*100:.1f}% – {'PASS' if pope_pass else 'FAIL'} (required ≥80%)")
else:
    doc.add_paragraph('Pope resolved‑TKE fraction not found – FAIL')

# Mesh cell count
sec = doc.add_heading('Mesh Verification', level=2)
if mesh_cells:
    doc.add_paragraph(f"Mesh cell count: {mesh_cells:,} – PASS (must be >0)")
else:
    doc.add_paragraph('Unable to parse mesh cell count – FAIL')

# Save
doc.save(output_path)
print('Report generated at', output_path)

# Summary to console
print('\n--- CHECK SUMMARY ---')
print('ControlDict entries:')
for k, (v, rv) in control_results.items():
    print(f'  {k}: {"PASS" if v==rv else "FAIL"} (expected {rv}, got {v})')
print(f'Write interval samples per period: {samples_per_period:.2f} – {'PASS' if samples_per_period and samples_per_period>=exp_write_samples else 'FAIL'}')
print(f'Frequency deviation: {freq_dev:.2f}% – {'PASS' if freq_dev is not None and abs(freq_dev)<=10 else 'FAIL'}')
print(f'Plume resolution index: {plume_res_idx} – {'PASS' if plume_res_pass else 'FAIL'}')
print(f'Pope TKE fraction: {pope_frac} – {'PASS' if pope_pass else 'FAIL'}')
print(f'Mesh cells: {mesh_cells} – {'PASS' if mesh_cells else 'FAIL'}')
