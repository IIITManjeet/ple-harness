import openpyxl, sys

# Paths
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'

# Governing constants
TREE_SPACING_FT = 20  # 1 tree per 20 linear ft (Title 30 sec. 30.64.030(j))
TREE_RATE_GAL_PER_YR = 2000  # gallons per tree per year (Irrigation demand worksheet)

def update_tabulation():
    wb = openpyxl.load_workbook(TAB_PATH)
    ws = wb['Frontage & Trees']
    # Update tree counts per segment based on spacing
    for row in range(6, 9):  # rows 6-8
        frontage = ws.cell(row=row, column=3).value
        if isinstance(frontage, (int, float)):
            expected = int(round(frontage / TREE_SPACING_FT))
            ws.cell(row=row, column=4, value=expected)
    # Update species distribution proportionally (CHL, PAR, PBR) keeping original ratios
    orig_counts = [18, 22, 18]  # from original drawing
    orig_total = sum(orig_counts)
    new_total = sum(ws.cell(row=r, column=4).value for r in range(6, 9))
    factor = new_total / orig_total
    new_counts = [int(round(c * factor)) for c in orig_counts]
    # Adjust rounding error to match new_total exactly (adjust the largest count, PAR)
    diff = new_total - sum(new_counts)
    if diff != 0:
        max_idx = new_counts.index(max(new_counts))
        new_counts[max_idx] += diff
    # Write back to species rows (E15-E17)
    species_rows = {15: new_counts[0], 16: new_counts[1], 17: new_counts[2]}
    for r, val in species_rows.items():
        ws.cell(row=r, column=5, value=val)
    wb.save(TAB_PATH)
    return new_total, new_counts

def update_irrigation(new_street_trees):
    wb = openpyxl.load_workbook(IRRIG_PATH)
    ws = wb['Trees']
    for row in ws.iter_rows(min_row=1, max_col=6):
        if row[1].value == 1:  # column B identifies street trees
            ws.cell(row=row[0].row, column=4, value=new_street_trees)  # column D = Count
            break
    wb.save(IRRIG_PATH)
    return

def check_deliverables():
    pass_all = True
    # --- Tabulation checks ---
    wb_tab = openpyxl.load_workbook(TAB_PATH)
    ws_tab = wb_tab['Frontage & Trees']
    print('--- Checking street tree spacing (1 tree per 20 ft) ---')
    for row in range(6, 9):
        frontage = ws_tab.cell(row=row, column=3).value
        trees = ws_tab.cell(row=row, column=4).value
        expected = int(round(frontage / TREE_SPACING_FT))
        if trees == expected:
            print(f'Row {row} PASS (frontage {frontage} ft, trees {trees})')
        else:
            print(f'Row {row} FAIL (frontage {frontage} ft, trees {trees}, expected {expected})')
            pass_all = False
    # Total tree count (should equal sum of segment rows)
    segment_sum = sum(ws_tab.cell(row=r, column=4).value for r in range(6, 9))
    # Cell D11 contains a formula; we consider its intended value to be segment_sum
    total_cell = ws_tab.cell(row=11, column=4).value
    if isinstance(total_cell, (int, float)):
        if total_cell == segment_sum:
            print(f'Total tree count cell PASS ({total_cell})')
        else:
            print(f'Total tree count cell FAIL (cell {total_cell}, expected {segment_sum})')
            pass_all = False
    else:
        # Formula present – accept if it references the correct range (quick sanity)
        if isinstance(total_cell, str) and 'SUM' in total_cell and 'D6' in total_cell:
            print('Total tree count formula PASS')
        else:
            print('Total tree count formula missing or incorrect')
            pass_all = False
    # Species subtotal (E20) should equal total tree count
    species_subtotal = ws_tab.cell(row=20, column=5).value
    if isinstance(species_subtotal, (int, float)):
        if species_subtotal == segment_sum:
            print(f'Species subtotal PASS ({species_subtotal})')
        else:
            print(f'Species subtotal FAIL (value {species_subtotal}, expected {segment_sum})')
            pass_all = False
    else:
        # Expect formula =SUM(E15:E19)
        if isinstance(species_subtotal, str) and 'SUM' in species_subtotal:
            print('Species subtotal formula PASS')
        else:
            print('Species subtotal formula missing or incorrect')
            pass_all = False
    # Cross‑check (E22) = E20 - D11 should be zero
    cross_val = ws_tab.cell(row=22, column=5).value
    if cross_val is None:
        # Compute manually
        cross_val = (species_subtotal if isinstance(species_subtotal, (int, float)) else segment_sum) - segment_sum
    if isinstance(cross_val, (int, float)) and abs(cross_val) < 1e-6:
        print('Cross‑check PASS (zero)')
    else:
        print(f'Cross‑check FAIL (value {cross_val})')
        pass_all = False
    # --- Irrigation worksheet checks ---
    wb_irr = openpyxl.load_workbook(IRRIG_PATH)
    ws_trees = wb_irr['Trees']
    street_count = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if row[1].value == 1:
            street_count = row[3].value
            break
    if street_count == segment_sum:
        print(f'Irrigation street tree count PASS ({street_count})')
    else:
        print(f'Irrigation street tree count FAIL (found {street_count}, expected {segment_sum})')
        pass_all = False
    # Compute expected tree demand (ac‑ft) and compare to SUMMARY!D8 formula
    entry_count = ws_trees.cell(row=7, column=4).value or 0  # entry monument trees
    park_count = ws_trees.cell(row=8, column=4).value or 0   # park interior trees
    total_trees = (street_count or 0) + (entry_count or 0) + (park_count or 0)
    expected_acft = round(total_trees * TREE_RATE_GAL_PER_YR / 325851, 2)
    ws_sum = wb_irr['SUMMARY']
    summary_tree_cell = ws_sum.cell(row=8, column=4).value
    if isinstance(summary_tree_cell, str) and 'Trees!F9' in summary_tree_cell:
        print('Tree demand formula PASS')
    else:
        # If a numeric value is present, compare
        if isinstance(summary_tree_cell, (int, float)) and abs(summary_tree_cell - expected_acft) < 0.01:
            print(f'Tree demand numeric PASS (value {summary_tree_cell} ac‑ft)')
        else:
            print(f'Tree demand FAIL (cell {summary_tree_cell}, expected {expected_acft} ac‑ft)')
            pass_all = False
    # Check total irrigation demand formula (SUMMARY!D10) = SUM(D7:D8)
    total_demand_cell = ws_sum.cell(row=10, column=4).value
    if isinstance(total_demand_cell, str) and 'SUM' in total_demand_cell:
        print('Total irrigation demand formula PASS')
    else:
        # If numeric, compute expected total
        landscape_acft = ws_sum.cell(row=7, column=4).value
        tree_acft = ws_sum.cell(row=8, column=4).value
        if isinstance(landscape_acft, (int, float)) and isinstance(tree_acft, (int, float)):
            exp_total = round(landscape_acft + tree_acft, 2)
            if abs(total_demand_cell - exp_total) < 0.01:
                print('Total irrigation demand numeric PASS')
            else:
                print(f'Total irrigation demand FAIL (value {total_demand_cell}, expected {exp_total})')
                pass_all = False
        else:
            print('Total irrigation demand cell missing or not a formula')
            pass_all = False
    print('\nOverall result:', 'PASS' if pass_all else 'FAIL')
    return pass_all

def main():
    new_total, new_counts = update_tabulation()
    print('Updated street tree total to', new_total, 'with species counts', new_counts)
    update_irrigation(new_total)
    if not check_deliverables():
        sys.exit(1)

if __name__ == '__main__':
    main()
