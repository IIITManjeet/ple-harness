import openpyxl, sys, os

# Paths to deliverables
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
TRACKER_PATH = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'

# Governing constants
TREE_SPACING_FT = 20  # one tree per 20 ft (Title 30 sec. 30.64.030(j))
TREE_RATE_GAL = 2000   # gallons per tree per year (irrigation worksheet)
TURF_AREA_SF = 18400
TURF_RATE_FT = 5.5
DRIP_AREA_SF = 22200
DRIP_RATE_FT = 1.0

# Original species counts from original drawing (CHL, PAR, PBR)
ORIG_SPECIES = {'CHL':18, 'PAR':22, 'PBR':18}


def load_wb(path, data_only=False):
    if not os.path.exists(path):
        print(f'ERROR: file not found {path}')
        sys.exit(1)
    return openpyxl.load_workbook(path, data_only=data_only)


def check_tabulation(ws):
    ok = True
    print('--- Frontage & Trees sheet checks ---')
    segment_rows = [6,7,8]
    seg_counts = []
    for r in segment_rows:
        frontage = ws.cell(row=r, column=3).value
        trees = ws.cell(row=r, column=4).value
        expected = int(round(frontage / TREE_SPACING_FT))
        diff = trees - expected
        if diff == 0:
            print(f'Row {r} PASS (frontage {frontage} ft, trees {trees}, expected {expected})')
        else:
            print(f'Row {r} FAIL (frontage {frontage} ft, trees {trees}, expected {expected}, diff {diff})')
            ok = False
        seg_counts.append(trees)
    segment_total = sum(seg_counts)
    # D11 total
    d11 = ws.cell(row=11, column=4).value
    if isinstance(d11, (int, float)):
        diff = d11 - segment_total
        if diff == 0:
            print(f'D11 PASS (total {d11})')
        else:
            print(f'D11 FAIL (cell {d11}, sum {segment_total}, diff {diff})')
            ok = False
    else:
        # formula case – check formula contains SUM(D6:D8)
        if isinstance(d11, str) and 'SUM' in d11 and 'D6' in d11:
            print('D11 PASS (formula present)')
        else:
            print(f'D11 FAIL (unexpected content {d11})')
            ok = False
    # Species subtotal E20
    e20 = ws.cell(row=20, column=5).value
    if isinstance(e20, (int, float)):
        diff = e20 - segment_total
        if diff == 0:
            print(f'E20 PASS (species subtotal {e20})')
        else:
            print(f'E20 FAIL (cell {e20}, expected {segment_total}, diff {diff})')
            ok = False
    else:
        if isinstance(e20, str) and 'SUM' in e20:
            print('E20 PASS (formula)')
        else:
            print(f'E20 FAIL (unexpected {e20})')
            ok = False
    # Cross‑check E22 = E20 - D11 (should be zero)
    e22 = ws.cell(row=22, column=5).value
    expected_cross = (e20 if isinstance(e20, (int, float)) else segment_total) - (d11 if isinstance(d11, (int, float)) else segment_total)
    if isinstance(e22, (int, float)):
        diff = e22 - expected_cross
        if diff == 0:
            print('E22 PASS (cross‑check zero)')
        else:
            print(f'E22 FAIL (value {e22}, expected {expected_cross}, diff {diff})')
            ok = False
    else:
        # formula case
        if isinstance(e22, str) and '-' in e22:
            print('E22 PASS (formula)')
        else:
            print(f'E22 FAIL (unexpected {e22})')
            ok = False
    # Species distribution rows E15‑E17
    species_rows = {15:'CHL', 16:'PAR', 17:'PBR'}
    # Compute expected species counts by scaling original proportion to segment_total
    orig_total = sum(ORIG_SPECIES.values())
    factor = segment_total / orig_total
    expected_counts = {k:int(round(v*factor)) for k,v in ORIG_SPECIES.items()}
    # Adjust rounding difference
    diff_total = segment_total - sum(expected_counts.values())
    if diff_total != 0:
        # add diff to the largest count (PAR)
        max_key = max(expected_counts, key=expected_counts.get)
        expected_counts[max_key] += diff_total
    # Compare actual
    for row, key in species_rows.items():
        actual = ws.cell(row=row, column=5).value
        expected = expected_counts[key]
        diff = actual - expected if isinstance(actual, (int, float)) else None
        if diff == 0:
            print(f'{key} PASS (row {row} value {actual})')
        else:
            print(f'{key} FAIL (row {row} value {actual}, expected {expected}, diff {diff})')
            ok = False
    # Species rows sum should equal segment_total (already checked via E20/E20)
    species_sum = sum(ws.cell(row=r, column=5).value for r in species_rows)
    if species_sum == segment_total:
        print('Species rows sum PASS')
    else:
        print(f'Species rows sum FAIL (sum {species_sum}, expected {segment_total})')
        ok = False
    return ok, segment_total


def check_irrigation(ws_trees, ws_sum, street_total):
    ok = True
    print('\n--- Irrigation worksheet checks ---')
    # Street tree count in Trees sheet (Column B == 1)
    street_count = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if str(row[1].value).strip() == '1':
            street_count = row[3].value
            break
    if street_count == street_total:
        print(f'Street tree count PASS (value {street_count})')
    else:
        print(f'Street tree count FAIL (found {street_count}, expected {street_total})')
        ok = False
    # Landscape demand D7
    d7 = ws_sum.cell(row=7, column=4).value
    expected_landscape = round(((TURF_AREA_SF * TURF_RATE_FT) + (DRIP_AREA_SF * DRIP_RATE_FT)) / 43560.0, 2)
    if isinstance(d7, (int, float)):
        diff = round(d7 - expected_landscape, 2)
        if diff == 0:
            print(f'D7 PASS (landscape demand {d7} ac‑ft)')
        else:
            print(f'D7 FAIL (value {d7}, expected {expected_landscape}, diff {diff})')
            ok = False
    else:
        if isinstance(d7, str) and 'SUM' in d7:
            print('D7 PASS (formula)')
        else:
            print(f'D7 FAIL (unexpected content {d7})')
            ok = False
    # Tree demand D8
    d8 = ws_sum.cell(row=8, column=4).value
    total_trees = street_total + 6 + 10  # entry + park
    expected_tree = round((total_trees * TREE_RATE_GAL) / 325851.0, 2)
    if isinstance(d8, (int, float)):
        diff = round(d8 - expected_tree, 2)
        if diff == 0:
            print(f'D8 PASS (tree demand {d8} ac‑ft)')
        else:
            print(f'D8 FAIL (value {d8}, expected {expected_tree}, diff {diff})')
            ok = False
    else:
        if isinstance(d8, str) and 'Trees!F9' in d8:
            print('D8 PASS (formula)')
        else:
            print(f'D8 FAIL (unexpected {d8})')
            ok = False
    # Total demand D10 = D7 + D8
    d10 = ws_sum.cell(row=10, column=4).value
    if isinstance(d10, str) and '=' in d10:
        # formula present; evaluate numeric via column 5 if present
        numeric = ws_sum.cell(row=10, column=5).value
        if isinstance(numeric, (int, float)):
            expected_total = round(d7 + d8, 2)
            diff = round(numeric - expected_total, 2)
            if diff == 0:
                print(f'D10 PASS (formula result {numeric} ac‑ft)')
            else:
                print(f'D10 FAIL (numeric {numeric}, expected {expected_total}, diff {diff})')
                ok = False
        else:
            print('D10 PASS (formula, numeric not checked)')
    elif isinstance(d10, (int, float)):
        expected_total = round(d7 + d8, 2)
        diff = round(d10 - expected_total, 2)
        if diff == 0:
            print(f'D10 PASS (value {d10} ac‑ft)')
        else:
            print(f'D10 FAIL (value {d10}, expected {expected_total}, diff {diff})')
            ok = False
    else:
        print(f'D10 FAIL (unexpected content {d10})')
        ok = False
    return ok


def check_tracker(ws):
    ok = True
    print('\n--- Resubmittal Tracker checks ---')
    l4_status = None
    l4_due = None
    for row in ws.iter_rows(min_row=2, max_col=7):
        if row[0].value == 12:  # Item 12 = L-4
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
    tab_ok, street_total = check_tabulation(ws_tab)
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
