import openpyxl, sys, os

# Paths
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
TRACKER_PATH = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'

# Constants per governing documents
TREE_SPACING_FT = 20           # Title 30 sec. 30.64.030(j): 1 tree per 20 ft
TREE_RATE_GALLON = 2000        # Irrigation worksheet per-tree allowance (gallons/year)
TURF_AREA_SF = 18400
TURF_RATE_FT = 5.5
DRIP_AREA_SF = 22200
DRIP_RATE_FT = 1.0
SF_TO_ACRE = 43560.0
GALLON_TO_ACREFT = 325851.0

ORIG_SPECIES = {'CHL': 18, 'PAR': 22, 'PBR': 18}


def load_wb(path, data_only=False):
    if not os.path.exists(path):
        print(f'ERROR: file not found {path}')
        sys.exit(1)
    return openpyxl.load_workbook(path, data_only=data_only)


def check_frontage_tab(ws):
    ok = True
    total = 0
    print('--- Frontage & Trees ---')
    for r in range(6,9):
        frontage = ws.cell(row=r, column=3).value
        count = ws.cell(row=r, column=4).value
        expected = int(round(frontage / TREE_SPACING_FT))
        diff = count - expected
        if diff == 0:
            print(f'Row {r} PASS (frontage {frontage} ft, count {count})')
        else:
            print(f'Row {r} FAIL (frontage {frontage} ft, count {count}, expected {expected}, diff {diff})')
            ok = False
        total += count
    # D11 total
    d11 = ws.cell(row=11, column=4).value
    d11_diff = d11 - total if isinstance(d11, (int,float)) else None
    if d11_diff == 0:
        print(f'D11 PASS (total {d11})')
    else:
        print(f'D11 FAIL (cell {d11}, expected {total}, diff {d11_diff})')
        ok = False
    # E20 species subtotal
    e20 = ws.cell(row=20, column=5).value
    e20_diff = e20 - total if isinstance(e20, (int,float)) else None
    if e20_diff == 0:
        print(f'E20 PASS (subtotal {e20})')
    else:
        print(f'E20 FAIL (cell {e20}, expected {total}, diff {e20_diff})')
        ok = False
    # E22 cross‑check
    e22 = ws.cell(row=22, column=5).value
    if isinstance(e22, (int,float)) and abs(e22) < 1e-6:
        print('E22 PASS (cross‑check zero)')
    else:
        print(f'E22 FAIL (value {e22})')
        ok = False
    # Species distribution rows E15‑E17
    species_rows = {15:'CHL',16:'PAR',17:'PBR'}
    orig_total = sum(ORIG_SPECIES.values())
    factor = total / orig_total
    expected_counts = {k:int(round(v*factor)) for k,v in ORIG_SPECIES.items()}
    # Fix rounding
    diff = total - sum(expected_counts.values())
    if diff != 0:
        max_key = max(expected_counts, key=expected_counts.get)
        expected_counts[max_key] += diff
    for r, key in species_rows.items():
        actual = ws.cell(row=r, column=5).value
        exp = expected_counts[key]
        if actual == exp:
            print(f'{key} PASS (row {r} value {actual})')
        else:
            print(f'{key} FAIL (row {r} value {actual}, expected {exp})')
            ok = False
    return ok, total


def check_irrigation(ws_trees, ws_sum, street_total):
    ok = True
    print('\n--- Irrigation Worksheet ---')
    # Street tree count in Trees sheet (col B == 1)
    street_cnt = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if str(row[1].value).strip() == '1':
            street_cnt = row[3].value
            break
    if street_cnt == street_total:
        print(f'Street tree count PASS ({street_cnt})')
    else:
        print(f'Street tree count FAIL (found {street_cnt}, expected {street_total})')
        ok = False
    # D7 landscape demand
    d7 = ws_sum.cell(row=7, column=4).value
    exp_landscape = round(((TURF_AREA_SF * TURF_RATE_FT) + (DRIP_AREA_SF * DRIP_RATE_FT)) / SF_TO_ACRE, 2)
    if isinstance(d7, (int,float)) and abs(d7 - exp_landscape) < 0.01:
        print(f'D7 PASS (landscape demand {d7} ac‑ft, expected {exp_landscape})')
    else:
        print(f'D7 FAIL (cell {d7}, expected {exp_landscape})')
        ok = False
    # D8 tree demand
    d8 = ws_sum.cell(row=8, column=4).value
    total_trees = street_total + 6 + 10  # entry + park trees from irrigation sheet
    exp_tree = round((total_trees * TREE_RATE_GALLON) / GALLON_TO_ACREFT, 2)
    if isinstance(d8, (int,float)) and abs(d8 - exp_tree) < 0.01:
        print(f'D8 PASS (tree demand {d8} ac‑ft, expected {exp_tree})')
    else:
        print(f'D8 FAIL (cell {d8}, expected {exp_tree})')
        ok = False
    # D10 total demand
    d10 = ws_sum.cell(row=10, column=4).value
    exp_total = round(exp_landscape + exp_tree, 2)
    if isinstance(d10, (int,float)) and abs(d10 - exp_total) < 0.01:
        print(f'D10 PASS (total demand {d10} ac‑ft, expected {exp_total})')
    else:
        print(f'D10 FAIL (cell {d10}, expected {exp_total})')
        ok = False
    return ok


def check_tracker(ws):
    ok = True
    print('\n--- Resubmittal Tracker ---')
    l4_status = None
    l4_due = None
    for row in ws.iter_rows(min_row=2, max_col=7):
        if row[0].value == 12:  # Item 12 = L‑4
            l4_status = row[5].value
            l4_due = row[4].value
            break
    if l4_status in ('Open', 'In progress', 'Ready'):
        print(f'L‑4 status PASS ({l4_status})')
    else:
        print(f'L‑4 status FAIL (found {l4_status})')
        ok = False
    if l4_due == '11/30/2026':
        print(f'L‑4 due date PASS ({l4_due})')
    else:
        print(f'L‑4 due date FAIL (found {l4_due})')
        ok = False
    return ok


def main():
    ws_tab = load_wb(TAB_PATH, data_only=True)['Frontage & Trees']
    tab_ok, street_total = check_frontage_tab(ws_tab)
    wb_irr = load_wb(IRRIG_PATH, data_only=True)
    ws_trees = wb_irr['Trees']
    ws_sum = wb_irr['SUMMARY']
    irr_ok = check_irrigation(ws_trees, ws_sum, street_total)
    ws_tracker = load_wb(TRACKER_PATH, data_only=True)['Comment Response Log']
    tr_ok = check_tracker(ws_tracker)
    overall = tab_ok and irr_ok and tr_ok
    print('\nOverall result:', 'PASS' if overall else 'FAIL')
    sys.exit(0 if overall else 1)

if __name__ == '__main__':
    main()
