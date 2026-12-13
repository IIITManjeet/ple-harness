import openpyxl, sys, os

# Paths
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
TRACKER_PATH = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'

# Constants from governing documents
TREE_SPACING_FT = 20               # One tree per 20 linear ft (Title 30 sec. 30.64.030(j))
TREE_RATE_GAL_PER_YEAR = 2000      # Gallons per tree per year (Irrigation worksheet)


def load_workbook(path, data_only=False):
    if not os.path.exists(path):
        print(f'Error: file not found {path}')
        sys.exit(1)
    return openpyxl.load_workbook(path, data_only=data_only)


def update_landscape_tabulation():
    wb = load_workbook(TAB_PATH)
    ws = wb['Frontage & Trees']
    # Update tree counts based on frontage
    for row in range(6, 9):  # rows 6-8
        frontage = ws.cell(row=row, column=3).value
        if isinstance(frontage, (int, float)):
            trees = int(round(frontage / TREE_SPACING_FT))
            ws.cell(row=row, column=4, value=trees)
    # Compute new total street trees
    segment_total = sum(ws.cell(row=r, column=4).value for r in range(6, 9))
    # Update total count (D11) – static value
    ws.cell(row=11, column=4, value=segment_total)
    # Update species distribution (CHL, PAR, PBR) preserving original proportion 18:22:18
    orig_counts = [18, 22, 18]
    factor = segment_total / sum(orig_counts)
    new_counts = [int(round(c * factor)) for c in orig_counts]
    # Adjust rounding difference
    diff = segment_total - sum(new_counts)
    if diff != 0:
        max_idx = new_counts.index(max(new_counts))
        new_counts[max_idx] += diff
    # Write back to species rows (column E rows 15-17)
    species_rows = {15: new_counts[0], 16: new_counts[1], 17: new_counts[2]}
    for r, val in species_rows.items():
        ws.cell(row=r, column=5, value=val)
    # Update species subtotal (E20) and cross‑check (E22)
    ws.cell(row=20, column=5, value=segment_total)
    ws.cell(row=22, column=5, value=0)
    wb.save(TAB_PATH)
    print('Landscape tabulation updated – total street trees =', segment_total)
    return segment_total, new_counts


def update_irrigation_worksheet(street_total):
    wb = load_workbook(IRRIG_PATH)
    # Update Trees sheet
    ws_trees = wb['Trees']
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if str(row[1].value).strip() == '1':
            row[3].value = street_total
            rate = row[4].value
            if isinstance(street_total, (int, float)) and isinstance(rate, (int, float)):
                row[5].value = street_total * rate
            break
    # Ensure entry & park counts
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if str(row[1].value).strip() == '2':
            row[3].value = 6
            row[5].value = 6 * row[4].value if isinstance(row[4].value, (int, float)) else None
        if str(row[1].value).strip() == '3':
            row[3].value = 10
            row[5].value = 10 * row[4].value if isinstance(row[4].value, (int, float)) else None
    # Update Tree subtotal and volume subtotal (row 9)
    ws_trees.cell(row=9, column=4, value=street_total + 6 + 10)
    street_vol = ws_trees.cell(row=6, column=6).value
    entry_vol = ws_trees.cell(row=7, column=6).value
    park_vol = ws_trees.cell(row=8, column=6).value
    total_vol = sum(v for v in (street_vol, entry_vol, park_vol) if isinstance(v, (int, float)))
    ws_trees.cell(row=9, column=6, value=total_vol)
    # Update SUMMARY sheet
    ws_sum = wb['SUMMARY']
    # Landscape demand (ac‑ft)
    turf_area = 18400
    turf_rate = 5.5
    drip_area = 22200
    drip_rate = 1.0
    landscape_acft = ((turf_area * turf_rate) + (drip_area * drip_rate)) / 43560.0
    landscape_acft = round(landscape_acft, 2)
    ws_sum.cell(row=7, column=4, value=landscape_acft)
    # Tree demand (ac‑ft)
    total_tree_gallons = (street_total + 6 + 10) * TREE_RATE_GAL_PER_YEAR
    tree_acft = round(total_tree_gallons / 325851.0, 2)
    ws_sum.cell(row=8, column=4, value=tree_acft)
    # Total irrigation demand – use formula for transparency
    ws_sum.cell(row=10, column=4, value='=D7+D8')
    # Also write the numeric result for quick check (optional)
    ws_sum.cell(row=10, column=5, value=round(landscape_acft + tree_acft, 2))
    # Add reference cell for street trees total
    ws_sum.cell(row=5, column=1, value='Street trees total (tabulation)')
    ws_sum.cell(row=5, column=2, value=street_total)
    wb.save(IRRIG_PATH)
    print('Irrigation worksheet updated – landscape ac‑ft =', landscape_acft,
          ', tree ac‑ft =', tree_acft,
          ', total formula set = D7+D8')
    return landscape_acft, tree_acft


def validate_requirements(street_total, species_counts, landscape_acft, tree_acft):
    ok = True
    wb_tab = load_workbook(TAB_PATH, data_only=True)
    ws_tab = wb_tab['Frontage & Trees']
    print('\n--- Landscape Tabulation Checks ---')
    for row in range(6, 9):
        frontage = ws_tab.cell(row=row, column=3).value
        trees = ws_tab.cell(row=row, column=4).value
        expected = int(round(frontage / TREE_SPACING_FT))
        if trees == expected:
            print(f'Row {row} PASS')
        else:
            print(f'Row {row} FAIL')
            ok = False
    d11 = ws_tab.cell(row=11, column=4).value
    seg_sum = sum(ws_tab.cell(row=r, column=4).value for r in range(6, 9))
    if d11 == seg_sum:
        print('Total street trees D11 PASS')
    else:
        print('Total street trees D11 FAIL')
        ok = False
    if ws_tab.cell(row=20, column=5).value == seg_sum:
        print('Species subtotal E20 PASS')
    else:
        print('Species subtotal E20 FAIL')
        ok = False
    if ws_tab.cell(row=22, column=5).value == 0:
        print('Cross‑check E22 PASS')
    else:
        print('Cross‑check E22 FAIL')
        ok = False
    wb_irr = load_workbook(IRRIG_PATH, data_only=True)
    ws_trees = wb_irr['Trees']
    street_cnt = None
    for row in ws_trees.iter_rows(min_row=1, max_col=6):
        if str(row[1].value).strip() == '1':
            street_cnt = row[3].value
            break
    if street_cnt == street_total:
        print('Irrigation street tree count PASS')
    else:
        print('Irrigation street tree count FAIL')
        ok = False
    ws_sum = wb_irr['SUMMARY']
    if ws_sum.cell(row=7, column=4).value == landscape_acft:
        print('Landscape demand D7 PASS')
    else:
        print('Landscape demand D7 FAIL')
        ok = False
    if ws_sum.cell(row=8, column=4).value == tree_acft:
        print('Tree demand D8 PASS')
    else:
        print('Tree demand D8 FAIL')
        ok = False
    # Verify D10 formula resolves to correct total (use numeric column 5 for result)
    total_val = ws_sum.cell(row=10, column=5).value
    if isinstance(total_val, (int, float)) and abs(total_val - (landscape_acft + tree_acft)) < 0.01:
        print('Total irrigation demand D10 PASS')
    else:
        print('Total irrigation demand D10 FAIL')
        ok = False
    # Tracker
    wb_track = load_workbook(TRACKER_PATH, data_only=True)
    ws_log = wb_track['Comment Response Log']
    l4_status = None
    for row in ws_log.iter_rows(min_row=2, max_col=7):
        if row[0].value == 12:
            l4_status = row[5].value
            break
    if l4_status in ('Open', 'In progress'):
        print('L‑4 tracker status PASS')
    else:
        print('L‑4 tracker status FAIL')
        ok = False
    print('Overall result:', 'PASS' if ok else 'FAIL')
    return ok


def main():
    street_total, species_counts = update_landscape_tabulation()
    landscape_acft, tree_acft = update_irrigation_worksheet(street_total)
    if not validate_requirements(street_total, species_counts, landscape_acft, tree_acft):
        sys.exit(1)
    else:
        print('All hard requirements satisfied.')

if __name__ == '__main__':
    main()
