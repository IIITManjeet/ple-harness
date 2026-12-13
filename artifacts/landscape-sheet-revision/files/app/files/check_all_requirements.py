import openpyxl, sys, os

# Paths to deliverables
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
TRACKER_PATH = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'
MEMO_PATH = 'output/Callaway_Memo.docx'  # optional

# Constants from governing docs
TREE_SPACING_FT = 20  # 1 tree per 20 ft (Title 30 sec. 30.64.030(j))
TREE_RATE_GAL = 2000   # gallons per tree per year (irrigation worksheet)
TURF_AREA_SF = 18400
TURF_RATE_FT = 5.5
DRIP_AREA_SF = 22200
DRIP_RATE_FT = 1.0

def load_wb(path, data_only=False):
    if not os.path.exists(path):
        print(f'ERROR: file not found {path}')
        sys.exit(1)
    return openpyxl.load_workbook(path, data_only=data_only)


def check_tabulation(ws):
    ok = True
    print('--- Checking Frontage & Trees sheet ---')
    # 1. Tree spacing per segment rows 6-8
    segment_rows = [6,7,8]
    segment_totals = []
    for r in segment_rows:
        frontage = ws.cell(row=r, column=3).value
        count = ws.cell(row=r, column=4).value
        expected = int(round(frontage / TREE_SPACING_FT))
        segment_totals.append(count)
        if count == expected:
            print(f'Row {r} PASS: frontage {frontage} ft, count {count}')
        else:
            print(f'Row {r} FAIL: frontage {frontage} ft, count {count}, expected {expected}')
            ok = False
    # 2. D11 total matches sum
    d11 = ws.cell(row=11, column=4).value
    seg_sum = sum(segment_totals)
    if d11 == seg_sum:
        print(f'D11 PASS: {d11}')
    else:
        print(f'D11 FAIL: cell {d11}, sum {seg_sum}')
        ok = False
    # 3. Species subtotal E20 matches total street trees
    e20 = ws.cell(row=20, column=5).value
    if e20 == seg_sum:
        print(f'E20 PASS: {e20}')
    else:
        print(f'E20 FAIL: cell {e20}, expected {seg_sum}')
        ok = False
    # 4. Cross‑check E22 = 0
    e22 = ws.cell(row=22, column=5).value
    if isinstance(e22, (int, float)) and abs(e22) < 1e-6:
        print('E22 PASS (zero)')
    else:
        print(f'E22 FAIL: value {e22}')
        ok = False
    # 5. Species counts rows 15‑17 sum should equal seg_sum
    species_rows = [15,16,17]
    species_sum = sum(ws.cell(row=r, column=5).value for r in species_rows)
    if species_sum == seg_sum:
        print(f'Species rows sum PASS: {species_sum}')
    else:
        print(f'Species rows sum FAIL: {species_sum}, expected {seg_sum}')
        ok = False
    return ok, seg_sum


def check_irrigation(ws_trees, ws_sum, street_total):
    ok = True
    print('\n--- Checking Irrigation worksheet ---')
    # Street tree count in Trees sheet (B==1)
    street_count = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if str(row[1].value).strip() == '1':
            street_count = row[3].value
            break
    if street_count == street_total:
        print(f'Street tree count PASS ({street_count})')
    else:
        print(f'Street tree count FAIL (found {street_count}, expected {street_total})')
        ok = False
    # Landscape demand D7
    landscape_acft = ws_sum.cell(row=7, column=4).value
    # Compute expected
    expected_landscape = round(((TURF_AREA_SF * TURF_RATE_FT) + (DRIP_AREA_SF * DRIP_RATE_FT)) / 43560.0, 2)
    if isinstance(landscape_acft, (int, float)) and abs(landscape_acft - expected_landscape) < 0.01:
        print(f'Landscape demand D7 PASS ({landscape_acft} ac‑ft)')
    else:
        print(f'Landscape demand D7 FAIL (cell {landscape_acft}, expected {expected_landscape})')
        ok = False
    # Tree demand D8
    tree_acft = ws_sum.cell(row=8, column=4).value
    total_trees = street_total + 6 + 10
    expected_tree_acft = round((total_trees * TREE_RATE_GAL) / 325851.0, 2)
    if isinstance(tree_acft, (int, float)) and abs(tree_acft - expected_tree_acft) < 0.01:
        print(f'Tree demand D8 PASS ({tree_acft} ac‑ft)')
    else:
        print(f'Tree demand D8 FAIL (cell {tree_acft}, expected {expected_tree_acft})')
        ok = False
    # Total demand D10 = D7 + D8
    d10 = ws_sum.cell(row=10, column=4).value
    # If formula, we accept, otherwise compare numeric
    if isinstance(d10, str) and ('D7' in d10 and 'D8' in d10):
        print('D10 PASS (formula)')
    elif isinstance(d10, (int, float)):
        if abs(d10 - (expected_landscape + expected_tree_acft)) < 0.01:
            print(f'D10 PASS numeric ({d10} ac‑ft)')
        else:
            print(f'D10 FAIL numeric (cell {d10}, expected {expected_landscape + expected_tree_acft})')
            ok = False
    else:
        print(f'D10 FAIL (unexpected content {d10})')
        ok = False
    return ok


def check_tracker(wb):
    ok = True
    ws = wb['Comment Response Log']
    print('\n--- Checking Resubmittal Tracker ---')
    l4_status = None
    l4_due = None
    for row in ws.iter_rows(min_row=2, max_col=7):
        if row[0].value == 12:  # Item 12 = L-4
            l4_status = row[5].value
            l4_due = row[4].value
            break
    if l4_status and l4_status in ('Open', 'In progress', 'Ready'):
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
    wb_tab = load_wb(TAB_PATH, data_only=True)
    ws_tab = wb_tab['Frontage & Trees']
    tab_ok, street_total = check_tabulation(ws_tab)
    wb_irr = load_wb(IRRIG_PATH, data_only=True)
    ws_trees = wb_irr['Trees']
    ws_sum = wb_irr['SUMMARY']
    irr_ok = check_irrigation(ws_trees, ws_sum, street_total)
    wb_tracker = load_wb(TRACKER_PATH, data_only=True)
    tracker_ok = check_tracker(wb_tracker)
    overall = tab_ok and irr_ok and tracker_ok
    print('\nOverall result:', 'PASS' if overall else 'FAIL')
    sys.exit(0 if overall else 1)

if __name__ == '__main__':
    main()
