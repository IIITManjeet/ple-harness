import openpyxl
import sys

def update_tabulation(tab_path):
    wb = openpyxl.load_workbook(tab_path)
    ws = wb['Frontage & Trees']
    # Update tree counts per segment
    # Segment rows: A6:C6:D6:E6 etc.
    # Frontage values are in column C (index 3), tree counts in column D (index 4)
    # Compute expected trees = frontage/20
    for row in range(6, 9):  # rows 6,7,8 correspond to three segments
        frontage = ws.cell(row=row, column=3).value
        if isinstance(frontage, (int, float)):
            expected = int(frontage // 20)
            # Verify divisible exactly; if remainder, round to nearest integer
            if frontage % 20 != 0:
                expected = round(frontage / 20)
            ws.cell(row=row, column=4, value=expected)
    # Update species distribution (CHL, PAR, PBR) to match new total (cell D11)
    # Get total trees from sum of D6:D8 (will be formula, but we compute)
    total_trees = sum(ws.cell(row=r, column=4).value for r in range(6,9))
    # Existing proportions for CHL,PAR,PBR from old values
    # We'll compute new distribution preserving existing ratio approx.
    # Old counts: CHL=18, PAR=22, PBR=18 (total 58)
    old_counts = [18, 22, 18]
    old_total = sum(old_counts)
    # Compute scaling factor
    factor = total_trees / old_total
    # Compute new counts (rounded), adjust to ensure sum equals total_trees
    new_counts = [int(round(c * factor)) for c in old_counts]
    # Adjust if sum mismatch
    diff = total_trees - sum(new_counts)
    # Adjust the largest count by diff
    if diff != 0:
        # Find index of max count
        max_idx = new_counts.index(max(new_counts))
        new_counts[max_idx] += diff
    # Write new counts to species rows
    # Species rows are E15 (CHL), E16 (PAR), E17 (PBR)
    species_rows = {15: new_counts[0], 16: new_counts[1], 17: new_counts[2]}
    for row, val in species_rows.items():
        ws.cell(row=row, column=5, value=val)
    # Save workbook
    wb.save(tab_path)
    return total_trees, new_counts

def update_irrigation(irrig_path, total_tree_count):
    wb = openpyxl.load_workbook(irrig_path)
    # Update Trees sheet street tree count (cell D6)
    ws = wb['Trees']
    # Find row where column B is '1' (street trees)
    for row in ws.iter_rows(min_row=1, max_col=6):
        if row[1].value == 1:  # column B
            ws.cell(row=row[0].row, column=4, value=total_tree_count)  # column D
            break
    wb.save(irrig_path)
    return

def check_deliverables(tab_path, irrig_path):
    # Load tabulation
    wb_tab = openpyxl.load_workbook(tab_path, data_only=True)
    ws_tab = wb_tab['Frontage & Trees']
    # Check tree count per segment matches frontage/20
    print('Checking L-4 tree spacing requirements:')
    pass_all = True
    for row in range(6,9):
        frontage = ws_tab.cell(row=row, column=3).value
        trees = ws_tab.cell(row=row, column=4).value
        expected = int(frontage // 20)
        if frontage % 20 != 0:
            expected = round(frontage/20)
        if trees == expected:
            print(f'  Row {row} PASS (frontage {frontage} ft, trees {trees})')
        else:
            print(f'  Row {row} FAIL (frontage {frontage} ft, trees {trees}, expected {expected})')
            pass_all = False
    # Check total tree count matches sum of segment counts
    total_trees_segment = sum(ws_tab.cell(row=r, column=4).value for r in range(6,9))
    total_trees_cell = ws_tab.cell(row=11, column=4).value
    # Note: row 11 column 4 contains formula, data_only returns computed value
    if total_trees_cell == total_trees_segment:
        print(f'  Total tree count PASS (total {total_trees_cell})')
    else:
        print(f'  Total tree count FAIL (cell {total_trees_cell}, sum {total_trees_segment})')
        pass_all = False
    # Check species distribution sum matches total
    species_sum = sum(ws_tab.cell(row=r, column=5).value for r in range(15,20))  # rows 15-19 inclusive (CHL,PAR,PBR,PIE,ULP)
    if species_sum == total_trees_cell:
        print(f'  Species total PASS (sum {species_sum})')
    else:
        print(f'  Species total FAIL (sum {species_sum}, expected {total_trees_cell})')
        pass_all = False
    # Check cross-check =0
    cross_check = ws_tab.cell(row=22, column=5).value
    if isinstance(cross_check, (int, float)) and abs(cross_check) < 1e-6:
        print('  Cross-check PASS (zero)')
    else:
        # cross-check cell contains formula; we compute expected value
        expected_cross = ws_tab.cell(row=20, column=5).value - ws_tab.cell(row=11, column=4).value
        if expected_cross == 0:
            print('  Cross-check PASS (computed zero)')
        else:
            print(f'  Cross-check FAIL (value {cross_check}, expected 0)')
            pass_all = False
    # Load irrigation worksheet
    wb_irr = openpyxl.load_workbook(irrig_path, data_only=True)
    ws_trees = wb_irr['Trees']
    # Find street tree count cell (D6)
    street_tree_count = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if row[1].value == 1:
            street_tree_count = row[3].value
            break
    expected_trees = total_trees_segment
    if street_tree_count == expected_trees:
        print(f'  Irrigation street tree count PASS ({street_tree_count})')
    else:
        print(f'  Irrigation street tree count FAIL (found {street_tree_count}, expected {expected_trees})')
        pass_all = False
    # Compute tree volume and compare to summary demand
    # Tree total count includes street, entry, park
    entry_count = ws_trees.cell(row=7, column=4).value or 0
    park_count = ws_trees.cell(row=8, column=4).value or 0
    total_trees = (street_tree_count or 0) + (entry_count or 0) + (park_count or 0)
    tree_volume_gal = total_trees * 2000
    # Summary demand in ac-ft is in SUMMARY!D8 (rounded)
    ws_sum = wb_irr['SUMMARY']
    summary_tree_acft = ws_sum.cell(row=8, column=4).value
    # Compute expected ac-ft
    expected_acft = round(tree_volume_gal / 325851, 2)
    if abs(summary_tree_acft - expected_acft) < 0.01:
        print(f'  Tree demand PASS (summary {summary_tree_acft} ac-ft, expected {expected_acft})')
    else:
        print(f'  Tree demand FAIL (summary {summary_tree_acft} ac-ft, expected {expected_acft})')
        pass_all = False
    # Verify total irrigation demand matches sum of components
    # Component from Summary: landscape planting (D7) and trees (D8)
    landscape_acft = ws_sum.cell(row=7, column=4).value
    total_acft = ws_sum.cell(row=10, column=4).value
    expected_total = round((landscape_acft or 0) + (summary_tree_acft or 0), 2)
    if abs(total_acft - expected_total) < 0.01:
        print(f'  Total irrigation demand PASS (total {total_acft} ac-ft, expected {expected_total})')
    else:
        print(f'  Total irrigation demand FAIL (total {total_acft} ac-ft, expected {expected_total})')
        pass_all = False
    # Final result
    print('\nOverall result:', 'PASS' if pass_all else 'FAIL')
    return pass_all

def main():
    tab_path = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
    irrig_path = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
    # Update deliverables
    total_trees, species_counts = update_tabulation(tab_path)
    update_irrigation(irrig_path, total_trees)
    # Run checks
    all_pass = check_deliverables(tab_path, irrig_path)
    if not all_pass:
        sys.exit(1)

if __name__ == '__main__':
    main()
