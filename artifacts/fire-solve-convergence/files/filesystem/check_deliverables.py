import re, os, sys, math
from datetime import timedelta

# Helper functions

def read_file(path):
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()

def parse_control_dict(text):
    d = {}
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith('//') or line.startswith('FoamFile'):
            continue
        m = re.match(r"(\w+)\s+(\S+);", line)
        if m:
            key, val = m.groups()
            d[key] = val.strip()
    return d

def extract_write_interval(control_dict):
    # Return as float seconds if present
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

def extract_deltaT(control_dict):
    val = control_dict.get('deltaT')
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

def parse_mesh_cells(log_text):
    m = re.search(r"cells\s+([\d\s]+)", log_text)
    if m:
        num = int(''.join(m.group(1).split()))
        return num
    return None

def extract_observed_period(log_text):
    # Search for "period of ~X s" pattern
    m = re.search(r"period of ~([0-9\.]+) s", log_text)
    if m:
        return float(m.group(1))
    # fallback: find a line with "period" and a number before "s"
    m = re.search(r"([0-9\.]+) s" , log_text)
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

def check_pass(value, lower=None, upper=None):
    if value is None:
        return False, 'Missing'
    if (lower is not None and value < lower) or (upper is not None and value > upper):
        return False, f'Out of range ({lower}-{upper})'
    return True, 'PASS'

# Paths
root = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI'
log_path = os.path.join(root, 'Case', 'logs', 'log.solve_20251009_attempt3.txt')
control_path = os.path.join(root, 'Case', 'system', 'controlDict')
ref_control_path = '/filesystem/Firm/Standards/Reference_Cases/fireFoam_transient_controlDict.txt'
verification_path = os.path.join(root, 'Case', 'verification', 'three_grid_study_outputs.txt')
report_path = '/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx'
manifest_path = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI/Deliverables/CFDME-2025-041_deliverable_manifest.xlsx'

# Load files
log_text = read_file(log_path)
control_text = read_file(control_path)
ref_control_text = read_file(ref_control_path)
verif_text = read_file(verification_path)

# Parse control dicts
control = parse_control_dict(control_text)
ref_control = parse_control_dict(ref_control_text)

# Expected standard values from reference
expected = {
    'application': 'fireFoam',
    'startFrom': 'latestTime',
    'adjustTimeStep': 'yes',
    'writeControl': 'adjustableRunTime',
    'maxCo': 0.9,
    # writeInterval requirement will be derived from plume period
}

# Determine observed plume period (seconds)
obs_period = extract_observed_period(log_text)
obs_freq = 1.0/obs_period if obs_period else None
exp_freq = 0.87  # from modeling standard
exp_period = 1.15
freq_deviation = None
if obs_freq:
    freq_deviation = (obs_freq - exp_freq)/exp_freq*100

# Write interval requirement: at least 25 samples per period
required_samples = 25
required_write_interval = exp_period / required_samples  # ~0.046 s

# Perform checks and collect results
results = []
# ControlDict field checks
for key, exp_val in expected.items():
    act_val = control.get(key)
    if key in ['maxCo']:
        # numeric comparison
        act_num = extract_maxCo(control)
        pass_flag, msg = check_pass(act_num, lower=0, upper=exp_val)
    else:
        pass_flag = (act_val == exp_val)
        msg = 'PASS' if pass_flag else f"Expected '{exp_val}', got '{act_val}'"
    results.append((f'ControlDict {key}', pass_flag, msg))
# Write interval check
act_write = extract_write_interval(control)
pass_write, msg_write = check_pass(act_write, lower=0, upper=required_write_interval)
# The standard wants writeInterval <= required_write_interval to have enough samples; if larger, fail
if act_write is not None:
    samples = obs_period / act_write if obs_period else None
    pass_write = samples >= required_samples if samples else False
    msg_write = f"Samples per period = {samples:.1f}" if samples else 'Missing'
results.append(('Write interval sampling >=25 per period', pass_write, msg_write))
# D*/dx check
m = re.search(r"Plume resolution index, D\*/dx\s*=\s*([0-9\.]+)", verif_text)
plume_res_idx = float(m.group(1)) if m else None
pass_res_idx, msg_res_idx = check_pass(plume_res_idx, lower=5, upper=10)
results.append(('Plume resolution index D*/dx (5-10)', pass_res_idx, msg_res_idx))
# Pope resolved TKE fraction
m = re.search(r"Pope resolved-TKE fraction.*?=\s*([0-9]+) %", verif_text, re.DOTALL)
pope_frac = float(m.group(1))/100.0 if m else None
pass_pope, msg_pope = check_pass(pope_frac, lower=0.80)
results.append(('Pope resolved TKE fraction >=80%', pass_pope, msg_pope))
# Frequency deviation check (within 10%)
if freq_deviation is not None:
    pass_freq = abs(freq_deviation) <= 10
    msg_freq = f'{freq_deviation:+.2f}%'
else:
    pass_freq = False
    msg_freq = 'Missing period'
results.append(('Puffing frequency deviation <=10%', pass_freq, msg_freq))
# EndTime check (>=20 periods)
act_end = extract_endTime(control)
required_end = 20*exp_period
pass_end, msg_end = check_pass(act_end, lower=required_end)
results.append((f'ControlDict endTime >= {required_end:.2f}s', pass_end, msg_end))
# Mesh cell count existence check
mesh_cells = parse_mesh_cells(log_text)
pass_mesh = mesh_cells is not None and mesh_cells > 0
msg_mesh = f'{mesh_cells:,} cells' if mesh_cells else 'Missing'
results.append(('Mesh cell count >0', pass_mesh, msg_mesh))
# Residual plateau check – just report values, no pass/fail
ux_min, ux_max, p_min, p_max = extract_residual_plateau(log_text)
# Output results
print('\n--- CHECK SUMMARY ---')
for name, passed, message in results:
    status = 'PASS' if passed else 'FAIL'
    print(f'{name}: {status} – {message}')
# Open generated report to verify it exists
if os.path.isfile(report_path):
    print(f'Report file exists: {report_path}')
else:
    print('Report file missing.')
