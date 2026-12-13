import openpyxl, sys

# Paths to deliverables
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'

# Constants from governing documents
TREE_SPACING_FT = 20  # one tree per 20 linear feet (Title 30, sec. 30.64.030(j))
TREE_RATE_GAL_PER_YR = 2000  # per tree annual irrigation demand

def update_tabulation():
    wb = openpyxl.load_workbook(TAB_PATH)
    ws = wb['Frontage & Trees']
    # Update tree counts for each segment to meet spacing requirement
    for row in range(6, 9):  # rows 6,7,8 correspond to segments
        frontage = ws.cell(row=row, column=3).value
        if isinstance(frontage, (int, float)):
            expected = int(round(frontage / TREE_SPACING_FT))
            ws.cell(row=row, column=4, value=expected)
    # Update total tree count formula (already present) – no change needed
    # Update species distribution (CHL, PAR, PBR) to keep same proportion of total street trees
    # Original proportions: CHL 18, PAR 22, PBR 18 (total 58)
    orig_counts = [18, 22, 18]
    orig_total = sum(orig_counts)
    # Compute new total street trees after update
    new_total = sum(ws.cell(row=r, column=4).value for r in range(6, 9))
    factor = new_total / orig_total
    new_counts = [int(round(c * factor)) for c in orig_counts]
    # Adjust rounding errors to match new_total exactly
    diff = new_total - sum(new_counts)
    if diff != 0:
        # Adjust the largest count (PAR) by diff
        max_idx = new_counts.index(max(new_counts))
        new_counts[max_idx] += diff
    # Write back species counts (rows 15-17, column 5)
    species_rows = {15: new_counts[0], 16: new_counts[1], 17: new_counts[2]}
    for row, val in species_rows.items():
        ws.cell(row=row, column=5, value=val)
    # Save workbook
    wb.save(TAB_PATH)
    return new_total, new_counts

def update_irrigation(new_street_trees):
    wb = openpyxl.load_workbook(IRRIG_PATH)
    ws = wb['Trees']
    # Locate street tree row (Column B == 1)
    for row in ws.iter_rows(min_row=1, max_col=6):
        if row[1].value == 1:  # column B
            ws.cell(row=row[0].row, column=4, value=new_street_trees)  # column D (Count)
            break
    # The other tree rows (entry monument, park interior) stay unchanged
    wb.save(IRRIG_PATH)
    return

def check_deliverables():
    # Load Tabulation with formulas evaluated (data_only=True) to read computed values
    wb_tab = openpyxl.load_workbook(TAB_PATH, data_only=True)
    ws_tab = wb_tab['Frontage & Trees']
    # Check spacing per segment
    pass_all = True
    print('--- Checking street tree spacing (1 tree per 20 ft) ---')
    for row in range(6, 9):
        frontage = ws_tab.cell(row=row, column=3).value
        trees = ws_tab.cell(row=row, column=4).value
        expected = int(round(frontage / TREE_SPACING_FT))
        if trees == expected:
            print(f'Row {row}: PASS (frontage {frontage} ft, trees {trees})')
        else:
            print(f'Row {row}: FAIL (frontage {frontage} ft, trees {trees}, expected {expected})')
            pass_all = False
    # Total tree count vs sum of segment rows
    total_trees_cell = ws_tab.cell(row=11, column=4).value  # D11 contains formula result
    total_trees_sum = sum(ws_tab.cell(row=r, column=4).value for r in range(6, 9))
    if total_trees_cell == total_trees_sum:
        print(f'Total tree count: PASS ({total_trees_cell})')
    else:
        print(f'Total tree count: FAIL (cell {total_trees_cell}, sum {total_trees_sum})')
        pass_all = False
    # Species subtotal (E20) should equal total tree count
    species_subtotal = ws_tab.cell(row=20, column=5).value
    if species_subtotal == total_trees_cell:
        print(f'Species subtotal: PASS ({species_subtotal})')
    else:
        print(f'Species subtotal: FAIL (subtotal {species_subtotal}, expected {total_trees_cell})')
        pass_all = False
    # Cross‑check row (E22) = E20 - D11 should be zero
    cross_check = ws_tab.cell(row=22, column=5).value
    if cross_check is None:
        # Compute manually
        cross_check = species_subtotal - total_trees_cell
    if abs(cross_check) < 1e-6:
        print('Cross‑check (E20‑D11): PASS (zero)')
    else:
        print(f'Cross‑check (E20‑D11): FAIL (value {cross_check})')
        pass_all = False
    # Load Irrigation workbook with formulas evaluated
    wb_irr = openpyxl.load_workbook(IRRIG_PATH, data_only=True)
    ws_trees = wb_irr['Trees']
    # Find street tree count in irrigation worksheet
    street_count = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if row[1].value == 1:
            street_count = row[3].value
            break
    if street_count == total_trees_cell:
        print(f'Irrigation street tree count: PASS ({street_count})')
    else:
        print(f'Irrigation street tree count: FAIL (found {street_count}, expected {total_trees_cell})')
        pass_all = False
    # Compute expected tree demand ac‑ft and compare to SUMMARY!D8
    ws_sum = wb_irr['SUMMARY']
    summary_tree_acft = ws_sum.cell(row=8, column=4).value
    expected_acft = round((street_count + 6 + 10) * TREE_RATE_GAL_PER_YR / 325851, 2)
    if abs(summary_tree_acft - expected_acft) < 0.01:
        print(f'Tree demand summary: PASS (summary {summary_tree_acft} ac‑ft, expected {expected_acft})')
    else:
        print(f'Tree demand summary: FAIL (summary {summary_tree_acft} ac‑ft, expected {expected_acft})')
        pass_all = False
    # Check total irrigation demand (SUMMARY!D10) equals sum of components
    total_acft = ws_sum.cell(row=10, column=4).value
    landscape_acft = ws_sum.cell(row=7, column=4).value
    tree_acft = summary_tree_acft
    expected_total = round(landscape_acft + tree_acft, 2)
    if abs(total_acft - expected_total) < 0.01:
        print(f'Total irrigation demand: PASS (total {total_acft} ac‑ft, expected {expected_total})')
    else:
        print(f'Total irrigation demand: FAIL (total {total_acft} ac‑ft, expected {expected_total})')
        pass_all = False
    print('\nOverall result:', 'PASS' if pass_all else 'FAIL')
    return pass_all

def main():
    new_total, new_counts = update_tabulation()
    print('Updated street tree total to', new_total, 'with species', new_counts)
    update_irrigation(new_total)
    if not check_deliverables():
        sys.exit(1)

if __name__ == '__main__':
    main()
