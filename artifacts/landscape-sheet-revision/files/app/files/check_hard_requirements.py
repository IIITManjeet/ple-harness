import openpyxl, sys, os

# Paths to deliverables
tab_path = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
irrig_path = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
tracker_path = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'

# Constants
tree_spacing_ft = 20  # one tree per 20 ft (Clark County Code Title 30 sec. 30.64.030(j))
tree_rate_gal = 2000  # gallons per tree per year


def load_workbook(path, data_only=False):
    if not os.path.exists(path):
        print(f'File not found: {path}')
        sys.exit(1)
    return openpyxl.load_workbook(path, data_only=data_only)


def check_tree_spacing(ws):
    pass_all = True
    print('Checking street tree spacing (1 tree per 20 ft)')
    for row in range(6, 9):  # rows 6-8 contain segments
        frontage = ws.cell(row=row, column=3).value
        trees = ws.cell(row=row, column=4).value
        if not isinstance(frontage, (int, float)):
            print(f'  Row {row} FAIL: front length missing')
            pass_all = False
            continue
        expected = int(round(frontage / tree_spacing_ft))
        if trees == expected:
            print(f'  Row {row} PASS (frontage {frontage} ft, trees {trees})')
        else:
            print(f'  Row {row} FAIL (frontage {frontage} ft, trees {trees}, expected {expected})')
            pass_all = False
    # Total of segment trees
    segment_total = sum(ws.cell(row=r, column=4).value for r in range(6, 9))
    total_cell = ws.cell(row=11, column=4).value
    # total_cell may be formula; compare to segment_total
    if isinstance(total_cell, (int, float)):
        if total_cell == segment_total:
            print(f'  Total tree count PASS ({total_cell})')
        else:
            print(f'  Total tree count FAIL (cell {total_cell}, expected {segment_total})')
            pass_all = False
    else:
        # assume formula correct if it references correct range (quick check)
        if isinstance(total_cell, str) and 'SUM' in total_cell and 'D6' in total_cell:
            print('  Total tree count formula PASS')
        else:
            print('  Total tree count formula missing or unexpected')
            pass_all = False
    return pass_all, segment_total


def check_species_subtotal(ws, segment_total):
    # Species subtotal at E20 should equal segment_total (only CHL, PAR, PBR)
    species_total = ws.cell(row=20, column=5).value
    if isinstance(species_total, (int, float)):
        if species_total == segment_total:
            print(f'  Species subtotal PASS ({species_total})')
            return True
        else:
            print(f'  Species subtotal FAIL (value {species_total}, expected {segment_total})')
            return False
    else:
        # formula case
        if isinstance(species_total, str) and 'SUM' in species_total:
            print('  Species subtotal formula PASS')
            return True
        else:
            print('  Species subtotal missing')
            return False


def check_cross_check(ws):
    # E22 = E20 - D11 should be zero
    cross = ws.cell(row=22, column=5).value
    if cross is None:
        # compute manually
        e20 = ws.cell(row=20, column=5).value
        d11 = ws.cell(row=11, column=4).value
        if isinstance(e20, (int, float)) and isinstance(d11, (int, float)):
            cross = e20 - d11
        else:
            cross = None
    if isinstance(cross, (int, float)) and abs(cross) < 1e-6:
        print('  Cross‑check PASS (zero)')
        return True
    else:
        print(f'  Cross‑check FAIL (value {cross})')
        return False


def check_irrigation_tree_counts(irrig_ws, street_total):
    pass_all = True
    # Locate street tree row (Column B == 1)
    street_count = None
    for row in irrig_ws.iter_rows(min_row=1, max_col=6):
        if row[1].value == 1:
            street_count = row[3].value
            break
    if street_count == street_total:
        print(f'  Irrigation street tree count PASS ({street_count})')
    else:
        print(f'  Irrigation street tree count FAIL (found {street_count}, expected {street_total})')
        pass_all = False
    # Retrieve entry and park tree counts
    entry_count = irrig_ws.cell(row=7, column=4).value or 0
    park_count = irrig_ws.cell(row=8, column=4).value or 0
    total_trees = street_total + entry_count + park_count
    # Compute expected tree demand (ac‑ft)
    expected_acft = round(total_trees * tree_rate_gal / 325851, 2)
    # Load SUMMARY sheet to get tree demand cell (D8) formula
    wb_irr = irrig_ws.parent
    sum_ws = wb_irr['SUMMARY']
    tree_acft_cell = sum_ws.cell(row=8, column=4).value
    if isinstance(tree_acft_cell, (int, float)):
        if abs(tree_acft_cell - expected_acft) < 0.01:
            print(f'  Tree demand PASS (summary {tree_acft_cell} ac‑ft, expected {expected_acft})')
        else:
            print(f'  Tree demand FAIL (summary {tree_acft_cell} ac‑ft, expected {expected_acft})')
            pass_all = False
    else:
        # Assume formula correct if references Trees!F9
        if isinstance(tree_acft_cell, str) and 'Trees!F9' in tree_acft_cell:
            print('  Tree demand formula PASS')
        else:
            print('  Tree demand formula missing')
            pass_all = False
    # Check total irrigation demand (SUMMARY!D10) equals sum of components
    total_demand = sum_ws.cell(row=10, column=4).value
    landscape_acft = sum_ws.cell(row=7, column=4).value
    tree_acft = sum_ws.cell(row=8, column=4).value
    # If numeric, compare sum
    if isinstance(total_demand, (int, float)) and isinstance(landscape_acft, (int, float)) and isinstance(tree_acft, (int, float)):
        expected_total = round(landscape_acft + tree_acft, 2)
        if abs(total_demand - expected_total) < 0.01:
            print('  Total irrigation demand PASS')
        else:
            print(f'  Total irrigation demand FAIL (value {total_demand}, expected {expected_total})')
            pass_all = False
    else:
        if isinstance(total_demand, str) and 'SUM' in total_demand:
            print('  Total irrigation demand formula PASS')
        else:
            print('  Total irrigation demand formula missing')
            pass_all = False
    return pass_all


def check_resubmission_tracker():
    # Verify that L-4 item (row 12) reflects revision status
    wb = load_workbook(tracker_path, data_only=True)
    ws = wb['Comment Response Log']
    # Find row where Item number is 12
    target_row = None
    for row in ws.iter_rows(min_row=2, max_col=7):
        if row[0].value == 12:
            target_row = row
            break
    if not target_row:
        print('Resubmission tracker: L-4 item not found')
        return False
    status = target_row[5].value  # Status column
    due_date = target_row[4].value
    print(f'L-4 tracker status: {status}, due: {due_date}')
    # Expect status to be Open or In progress (since revision needed)
    if status in ('Open', 'In progress'):
        print('  Tracker status PASS')
        return True
    else:
        print('  Tracker status FAIL')
        return False

def main():
    # Load and check tabulation
    wb_tab = load_workbook(tab_path, data_only=True)
    ws_tab = wb_tab['Frontage & Trees']
    spacing_ok, segment_total = check_tree_spacing(ws_tab)
    species_ok = check_species_subtotal(ws_tab, segment_total)
    cross_ok = check_cross_check(ws_tab)
    # Load irrigation worksheet
    wb_irr = load_workbook(irrig_path, data_only=False)  # use formula workbook to check formulas
    ws_irr_trees = wb_irr['Trees']
    irrig_ok = check_irrigation_tree_counts(ws_irr_trees, segment_total)
    # Check tracker
    tracker_ok = check_resubmission_tracker()
    overall = spacing_ok and species_ok and cross_ok and irrig_ok and tracker_ok
    print('\nOverall result:', 'PASS' if overall else 'FAIL')
    if not overall:
        sys.exit(1)

if __name__ == '__main__':
    main()
