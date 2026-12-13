import openpyxl, sys, os

# File paths
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'

# Governance constants
TREE_SPACING_FT = 20          # Title 30 sec. 30.64.030(j)
TREE_RATE_GAL_PER_YR = 2000   # Irrigation worksheet per-tree allowance
TURF_AREA_SF = 18400
TURF_RATE_FT = 5.5
DRIP_AREA_SF = 22200
DRIP_RATE_FT = 1.0

# Conversion factors
SF_TO_ACRE = 43560.0
GAL_TO_ACRE_FT = 325851.0   # gallons per acre-foot (approx)

def load_excel(path, data_only=False):
    if not os.path.exists(path):
        print(f'ERROR: {path} not found')
        sys.exit(1)
    return openpyxl.load_workbook(path, data_only=data_only)

def verify_tree_spacing(ws):
    ok = True
    print('Verifying tree spacing (1 per 20 ft)')
    seg_rows = [6,7,8]
    total = 0
    for r in seg_rows:
        frontage = ws.cell(row=r, column=3).value
        count = ws.cell(row=r, column=4).value
        expected = int(round(frontage / TREE_SPACING_FT))
        diff = count - expected
        if diff == 0:
            print(f'  Row {r}: PASS (frontage={frontage}, count={count})')
        else:
            print(f'  Row {r}: FAIL (frontage={frontage}, count={count}, expected={expected})')
            ok = False
        total += count
    # Check D11
    d11 = ws.cell(row=11, column=4).value
    if d11 == total:
        print(f'  D11 total PASS ({d11})')
    else:
        print(f'  D11 total FAIL (cell={d11}, sum={total})')
        ok = False
    # Species subtotal E20
    e20 = ws.cell(row=20, column=5).value
    if e20 == total:
        print(f'  E20 species subtotal PASS ({e20})')
    else:
        print(f'  E20 species subtotal FAIL (cell={e20}, expected={total})')
        ok = False
    # Cross‑check E22 = 0
    e22 = ws.cell(row=22, column=5).value
    if isinstance(e22, (int,float)) and abs(e22) < 1e-6:
        print('  E22 cross‑check PASS (zero)')
    else:
        print(f'  E22 cross‑check FAIL (value={e22})')
        ok = False
    return ok, total

def verify_species_distribution(ws, total_trees):
    ok = True
    print('Verifying species distribution (CHL, PAR, PBR)')
    # Original ratio from L‑4 sheet: CHL=18, PAR=22, PBR=18 (total=58)
    orig = {'CHL':18, 'PAR':22, 'PBR':18}
    factor = total_trees / sum(orig.values())
    expected = {k:int(round(v*factor)) for k,v in orig.items()}
    # Adjust rounding difference
    diff = total_trees - sum(expected.values())
    if diff != 0:
        max_key = max(expected, key=expected.get)
        expected[max_key] += diff
    # Compare to sheet values (rows 15‑17, column E)
    rows = {15:'CHL', 16:'PAR', 17:'PBR'}
    for r, key in rows.items():
        actual = ws.cell(row=r, column=5).value
        exp = expected[key]
        if actual == exp:
            print(f'  {key} PASS (row {r} value={actual})')
        else:
            print(f'  {key} FAIL (row {r} value={actual}, expected={exp})')
            ok = False
    return ok

def verify_irrigation(ws_trees, ws_sum, street_trees):
    ok = True
    print('Verifying irrigation worksheet values')
    # Street trees count
    street_cnt = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if str(row[1].value).strip() == '1':
            street_cnt = row[3].value
            break
    if street_cnt == street_trees:
        print(f'  Street tree count PASS ({street_cnt})')
    else:
        print(f'  Street tree count FAIL (found {street_cnt}, expected {street_trees})')
        ok = False
    # Landscape demand D7
    d7 = ws_sum.cell(row=7, column=4).value
    exp_landscape = round(((TURF_AREA_SF * TURF_RATE_FT) + (DRIP_AREA_SF * DRIP_RATE_FT)) / SF_TO_ACRE, 2)
    if isinstance(d7, (int,float)) and abs(d7 - exp_landscape) < 0.01:
        print(f'  D7 landscape demand PASS ({d7} ac‑ft)')
    else:
        print(f'  D7 landscape demand FAIL (cell {d7}, expected {exp_landscape})')
        ok = False
    # Tree demand D8
    d8 = ws_sum.cell(row=8, column=4).value
    total_trees = street_trees + 6 + 10  # entry + park
    exp_tree_acft = round((total_trees * TREE_RATE_GAL_PER_YR) / GAL_TO_ACRE_FT, 2)
    if isinstance(d8, (int,float)) and abs(d8 - exp_tree_acft) < 0.01:
        print(f'  D8 tree demand PASS ({d8} ac‑ft)')
    else:
        print(f'  D8 tree demand FAIL (cell {d8}, expected {exp_tree_acft})')
        ok = False
    # Total demand D10 = D7 + D8
    d10 = ws_sum.cell(row=10, column=4).value
    exp_total = round(exp_landscape + exp_tree_acft, 2)
    if isinstance(d10, (int,float)) and abs(d10 - exp_total) < 0.01:
        print(f'  D10 total demand PASS ({d10} ac‑ft)')
    else:
        print(f'  D10 total demand FAIL (cell {d10}, expected {exp_total})')
        ok = False
    return ok

def main():
    wb_tab = load_excel(TAB_PATH, data_only=True)
    ws_tab = wb_tab['Frontage & Trees']
    spacing_ok, street_total = verify_tree_spacing(ws_tab)
    species_ok = verify_species_distribution(ws_tab, street_total)
    wb_irr = load_excel(IRRIG_PATH, data_only=True)
    ws_trees = wb_irr['Trees']
    ws_sum = wb_irr['SUMMARY']
    irr_ok = verify_irrigation(ws_trees, ws_sum, street_total)
    overall = spacing_ok and species_ok and irr_ok
    print('\nOverall verification result:', 'PASS' if overall else 'FAIL')
    sys.exit(0 if overall else 1)

if __name__ == '__main__':
    main()
