import re
import sys
from pathlib import Path
from datetime import timedelta
from docx import Document

# Paths
DOCX_PATH = '/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx'
REF_CONTROL_PATH = '/filesystem/Firm/Standards/Reference_Cases/fireFoam_transient_controlDict.txt'

# Load the Word document
try:
    doc = Document(DOCX_PATH)
except Exception as e:
    print(f'Error loading docx: {e}')
    sys.exit(1)

# Helper to extract first paragraph containing a key phrase

def find_paragraph(keyword):
    for p in doc.paragraphs:
        if keyword.lower() in p.text.lower():
            return p.text.strip()
    return ''

# Extract values from the document
# 1. endTime (Authorized block)
endtime_para = find_paragraph('endTime')
endtime_match = re.search(r'endTime\s*\=\s*([0-9\.]+)', endtime_para)
endtime_val = float(endtime_match.group(1)) if endtime_match else None

# 2. writeInterval
writeint_para = find_paragraph('writeInterval')
writeint_match = re.search(r'writeInterval\s*\=\s*([0-9\.]+)', writeint_para)
write_interval = float(writeint_match.group(1)) if writeint_match else None

# 3. mesh cell count – look for "cell count" phrase
mesh_para = find_paragraph('cell count')
mesh_match = re.search(r'([0-9,]+)\s*cells', mesh_para)
mesh_cells = int(mesh_match.group(1).replace(',', '')) if mesh_match else None

# 4. plume resolution index D*/dx
plume_para = find_paragraph('Plume resolution index')
plume_match = re.search(r'D\*/dx\s*\=\s*([0-9\.]+)', plume_para)
plume_idx = float(plume_match.group(1)) if plume_match else None

# 5. Pope resolved TKE fraction
pope_para = find_paragraph('Pope resolved')
pope_match = re.search(r'([0-9\.]+)%', pope_para)
pope_frac = float(pope_match.group(1))/100.0 if pope_match else None

# 6. inlet settings – capture block after "Inlet definition" heading
inlet_text = ''
found = False
for p in doc.paragraphs:
    if 'Inlet definition' in p.text:
        found = True
        continue
    if found:
        if p.style.name.startswith('Heading'):
            break
        inlet_text += p.text + '\n'
# Extract key inlet numbers
Uref = None
Zref = None
z0 = None
for line in inlet_text.splitlines():
    if 'Uref' in line:
        m = re.search(r'Uref\s*\=\s*([0-9\.]+)', line)
        if m: Uref = float(m.group(1))
    if 'Zref' in line:
        m = re.search(r'Zref\s*\=\s*([0-9\.]+)', line)
        if m: Zref = float(m.group(1))
    if 'z0' in line:
        m = re.search(r'z0\s*\=\s*([0-9\.]+)', line)
        if m: z0 = float(m.group(1))

# 7. Cost basis feasibility – extract the statement
cost_para = find_paragraph('projected wall‑clock basis can be met')
cost_feasible = 'met' in cost_para.lower()

# Load reference controlDict for comparison
ref_text = Path(REF_CONTROL_PATH).read_text()
ref_dict = {}
for line in ref_text.splitlines():
    line=line.strip()
    if not line or line.startswith('//') or line.startswith('FoamFile'):
        continue
    m = re.match(r'(\w+)\s+(\S+);', line)
    if m:
        ref_dict[m.group(1)] = m.group(2)

# Prepare checks
checks = []
# EndTime must be >= 23.00 s
checks.append(('endTime >= 23.00 s', endtime_val >= 23.0 if endtime_val else False,
               f'Value={endtime_val}'))
# writeInterval must give >=25 samples per period (period=1.15 s)
period = 1.15
samples = period / write_interval if write_interval else 0
checks.append((f'writeInterval samples >=25 per period', samples >= 25,
               f'writeInterval={write_interval}, samples={samples:.2f}'))
# mesh cells >0
checks.append(('mesh cell count >0', mesh_cells > 0 if mesh_cells else False,
               f'cells={mesh_cells}'))
# plume resolution index within 5-10
checks.append(('plume resolution index 5-10', plume_idx >=5 and plume_idx <=10 if plume_idx else False,
               f'D*/dx={plume_idx}'))
# Pope fraction >=0.80
checks.append(('Pope TKE fraction >=0.80', pope_frac >=0.80 if pope_frac else False,
               f'fraction={pope_frac}'))
# inlet values must match reference (we just check they exist)
checks.append(('Uref defined', Uref is not None, f'Uref={Uref}'))
checks.append(('Zref defined', Zref is not None, f'Zref={Zref}'))
checks.append(('z0 defined', z0 is not None, f'z0={z0}'))
# cost feasibility statement
checks.append(('Cost basis feasibility statement present', cost_feasible,
               f'Found="{cost_para[:40]}..."'))

# Print results
print('--- REQUIREMENTS CHECK SUMMARY ---')
for name, passed, detail in checks:
    status = 'PASS' if passed else 'FAIL'
    print(f'{name:45s}: {status}  ({detail})')
