import openpyxl, math, sys

# Load the estimate workbook
wb = openpyxl.load_workbook('Cost Estimates/DSR_Ph3_Engineers_Estimate.xlsx', data_only=True)
ws = wb['Estimate']

# Helper to get cell value by Excel address (e.g., 'F20')
def get(cell):
    return ws[cell].value

# Compute Section 2 expected pipe lengths from Pipe Schedule sheet
pipe_ws = wb['Pipe Schedule']
# Map diameters to item rows in estimate
# 36" -> item 2.04 (row 20), 48" -> 2.06 (row 21), 60" -> 2.08 (row 22)
# Sum lengths for each diameter
lengths = {36:0.0, 48:0.0, 60:0.0}
for row in range(5, 19):  # rows with data (R1 to R14) appears rows 5-18
    dia = pipe_ws[f'E{row}'].value
    length = pipe_ws[f'D{row}'].value
    if dia in lengths:
        lengths[dia] += length
# Round up to whole foot
rounded_lengths = {dia: math.ceil(l) for dia,l in lengths.items()}

# Compare to quantities in estimate
qty_map = {36: get('F20'), 48: get('F21'), 60: get('F22')}
passes = True
for dia in (36,48,60):
    est_qty = qty_map[dia]
    exp_qty = rounded_lengths[dia]
    if est_qty != exp_qty:
        print(f'FAIL: Diameter {dia}" qty {est_qty} != expected {exp_qty}')
        passes = False
    else:
        print(f'PASS: Diameter {dia}" qty {est_qty}')
# Verify Section 2 subtotal matches sum of extended costs (F20:F32)
subtotal = get('F33')
calc_sum = sum([get(cell) for cell in [f'F{i}' for i in range(20,33)] if get(f'F{i}') is not None])
if abs(subtotal - calc_sum) > 0.01:
    print(f'FAIL: Section2 subtotal {subtotal} != sum {calc_sum}')
    passes = False
else:
    print('PASS: Section2 subtotal matches')
# Verify final total rounding
construction_subtotal = get('F182')
allowances = get('F188')
grand_total = get('F191') + get('F192')
calc_total = construction_subtotal + allowances
if abs(grand_total - calc_total) > 0.01:
    print(f'FAIL: Grand total {grand_total} != calc {calc_total}')
    passes = False
else:
    print('PASS: Grand total matches sum')
# Verify rounding to next $1000
rounded = math.ceil(grand_total/1000)*1000
if rounded != get('F193'):
    print(f'FAIL: Rounded total {rounded} != cell {get('F193')}')
    passes = False
else:
    print('PASS: Rounded bond figure correct')

if passes:
    print('All checks PASS')
else:
    sys.exit(1)
